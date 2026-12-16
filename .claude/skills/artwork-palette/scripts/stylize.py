#!/usr/bin/env python3
"""Render a photograph as flat colour fields in an artist's palette, using the adjacency model.

  python stylize.py PHOTO --data DIR --out STEM [--mode faithful|balanced|shifted] [--regions 60]
                    [--paints 9] [--era 2019] [--start "crimson"] [--seed 0] [--width 1920]

Modes (how far colour may move from the photo; value structure is always kept):
  faithful  nearest paints to the photo's colours; values stay close to the photo's own
  balanced  colourful things keep their colour family, neutrals take the artist's colours, and values
            move to the artist's key (default)
  shifted   hue is free: the artist's palette logic decides; values set legibility only
Different --seed values give different palettes; render several and pick.

Pipeline
  1. Simplify. SLIC superpixels, then merge adjacent regions cheapest-first until --regions remain.
     Merge cost is size-weighted and uses the smaller of the two regions' colour difference and the
     colour step along their shared border, so smooth gradients merge and real edges survive.
  2. Values. Region L* is histogram-matched to the corpus's area-weighted value distribution: a
     low-key photo is lifted to the artist's key.
  3. Candidate palettes from the corpus sampler (real canvases' dark/neutral quotas, co-occurrence,
     one of each near-duplicate); the nearest-paint palette in faithful mode.
  4. Assign a paint to every region, minimising
       value error and value order across photo edges (legibility),
       hue error, weighted by the region's chroma above the scene's colour cast (mode-dependent),
       one paint across a strong photo edge (it would merge two shapes),
       minus learned placement lift on every shared border,
       minus a bonus for near-identical photo colours sharing a paint,
       plus a penalty when one colour family covers more of the frame than on her canvases.
     ICM plus whole-palette swap moves for every candidate; restarts and annealing for the best five.
  5. Render. Per-paint masks upsampled, blurred and arg-maxed at 2x, then downsampled: flat fields with
     smooth anti-aliased edges.
Writes STEM.png, STEM.json (paints, areas, borders, signature/avoided pairs touching, credit) and
STEM_swatches.png. Dependencies: numpy, Pillow.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorlib import delta_e2000, lab_to_lch, srgb_to_lab  # noqa: E402
from generate import Model, sample_palette  # noqa: E402

MODES = {
    # hue: weight on photo colour for every region; hue_chroma: extra weight scaled by the region's
    # chroma (colourful things keep their colour, neutrals are free); remap: how far photo values move
    # to the corpus value distribution; sigma: value tolerance; unity: one photo tone -> one paint;
    # same: penalty for flattening a strong photo edge into one paint; adj: weight of the learned
    # placement lift on borders; fam: penalty on any colour family covering more of the frame than the
    # artist's canvases do (cap = 75th percentile of her largest-family share)
    "faithful": dict(hue=1.0, hue_chroma=0.0, remap=0.25, sigma=11.0, unity=1.0, same=8.0, adj=0.3, fam=0.0),
    "balanced": dict(hue=0.0, hue_chroma=2.5, remap=0.8, sigma=13.0, unity=0.8, same=12.0, adj=0.6, fam=25.0),
    "shifted": dict(hue=0.0, hue_chroma=0.0, remap=1.0, sigma=15.0, unity=0.6, same=12.0, adj=1.0, fam=25.0),
}


# ---------------------------------------------------------------- segmentation
def components(tone: np.ndarray) -> np.ndarray:
    """4-connected components of equal tone. Returns labels 0..R-1."""
    H, W = tone.shape
    comp = np.arange(H * W).reshape(H, W)
    while True:
        new = comp.copy()
        same = tone[:, 1:] == tone[:, :-1]
        np.minimum(new[:, 1:], np.where(same, comp[:, :-1], new[:, 1:]), out=new[:, 1:])
        np.minimum(new[:, :-1], np.where(same, comp[:, 1:], new[:, :-1]), out=new[:, :-1])
        same = tone[1:] == tone[:-1]
        np.minimum(new[1:], np.where(same, comp[:-1], new[1:]), out=new[1:])
        np.minimum(new[:-1], np.where(same, comp[1:], new[:-1]), out=new[:-1])
        flat = new.ravel()
        for _ in range(6):  # pointer jumping
            flat = flat[flat]
        new = flat.reshape(H, W)
        if np.array_equal(new, comp):
            break
        comp = new
    _, lab = np.unique(comp, return_inverse=True)
    return lab.reshape(H, W)


def border_counts(lab: np.ndarray, R: int) -> np.ndarray:
    B = np.zeros((R, R))
    for a, b in ((lab[:, :-1], lab[:, 1:]), (lab[:-1], lab[1:])):
        m = a != b
        np.add.at(B, (a[m], b[m]), 1)
    return B + B.T


def slic(lab: np.ndarray, n_seg: int, m: float = 10.0, iters: int = 8) -> np.ndarray:
    """SLIC superpixels on a Lab image: compact cells that snap to colour edges."""
    H, W, _ = lab.shape
    S = max(4, int(math.sqrt(H * W / n_seg)))
    yy, xx = np.meshgrid(np.arange(S // 2, H, S), np.arange(S // 2, W, S), indexing="ij")
    cen = np.concatenate([lab[yy.ravel(), xx.ravel()], np.stack([yy.ravel(), xx.ravel()], 1)], 1).astype(float)
    feat = np.concatenate([lab.reshape(-1, 3), np.stack(np.mgrid[0:H, 0:W], -1).reshape(-1, 2)], 1)
    label = np.zeros((H, W), int)
    k2 = (m / S) ** 2
    for _ in range(iters):
        dist = np.full((H, W), np.inf)
        for k, (L, A, Bb, y, x) in enumerate(cen):
            y0, y1 = max(int(y) - S, 0), min(int(y) + S + 1, H)
            x0, x1 = max(int(x) - S, 0), min(int(x) + S + 1, W)
            p = lab[y0:y1, x0:x1]
            D = (p[..., 0] - L) ** 2 + (p[..., 1] - A) ** 2 + (p[..., 2] - Bb) ** 2
            D += k2 * (((np.arange(y0, y1) - y) ** 2)[:, None] + ((np.arange(x0, x1) - x) ** 2)[None])
            sub = dist[y0:y1, x0:x1]
            msk = D < sub
            sub[msk] = D[msk]
            label[y0:y1, x0:x1][msk] = k
        cnt = np.bincount(label.ravel(), minlength=len(cen))
        for c in range(5):
            tot = np.bincount(label.ravel(), weights=feat[:, c], minlength=len(cen))
            cen[cnt > 0, c] = tot[cnt > 0] / cnt[cnt > 0]
    return components(label)


def ward_merge(reg: np.ndarray, X: np.ndarray, target: int, min_px: int, k_edge: float = 2.5) -> np.ndarray:
    """Merge adjacent regions, cheapest first, until `target` remain; then fold anything under `min_px`
    into its cheapest neighbour. Cost = n_i n_j / (n_i + n_j) * min(|mean_i - mean_j|, k_edge * e_ij)^2,
    where e_ij is the mean pixel-to-pixel colour step along the shared border: a smooth gradient has a
    small step, so it merges even when the two means differ; a real edge has a large one and survives."""
    import heapq
    R = reg.max() + 1
    n = np.bincount(reg.ravel(), minlength=R).astype(float)
    s = np.stack([np.bincount(reg.ravel(), weights=X[:, k], minlength=R) for k in range(3)], 1)
    H, W = reg.shape
    Xi = X.reshape(H, W, 3)
    nb = [dict() for _ in range(R)]   # neighbour -> [border pixels, summed colour step]
    for a, b, xa, xb in ((reg[:, :-1], reg[:, 1:], Xi[:, :-1], Xi[:, 1:]), (reg[:-1], reg[1:], Xi[:-1], Xi[1:])):
        msk = a != b
        step = np.sqrt(((xa[msk] - xb[msk]) ** 2).sum(-1))
        lo, hi = np.minimum(a[msk], b[msk]), np.maximum(a[msk], b[msk])
        u, inv = np.unique(lo * R + hi, return_inverse=True)
        cnt = np.bincount(inv)
        tot = np.bincount(inv, weights=step)
        for code, c, t in zip(u.tolist(), cnt.tolist(), tot.tolist()):
            i, j = divmod(code, R)
            for x, y in ((i, j), (j, i)):
                e = nb[x].setdefault(y, [0, 0.0])
                e[0] += c
                e[1] += t
    parent = np.arange(R)
    alive = np.ones(R, bool)
    ver = np.zeros(R, int)

    def cost(i, j):
        d = s[i] / n[i] - s[j] / n[j]
        c, t = nb[i][j]
        g = min(math.sqrt(float(d @ d)), k_edge * t / c)
        return n[i] * n[j] / (n[i] + n[j]) * g * g

    heap = [(cost(i, j), i, j, 0, 0) for i in range(R) for j in nb[i] if j > i]
    heapq.heapify(heap)

    def merge(i, j):  # j into i
        n[i] += n[j]
        s[i] += s[j]
        alive[j] = False
        parent[j] = i
        ver[i] += 1
        for k, (c, t) in nb[j].items():
            if k == i:
                continue
            e = nb[i].setdefault(k, [0, 0.0])
            e[0] += c
            e[1] += t
            nb[k][i] = [e[0], e[1]]
            del nb[k][j]
        nb[i].pop(j, None)
        nb[j] = {}
        for k in nb[i]:
            heapq.heappush(heap, (cost(i, k), i, k, ver[i], ver[k]))

    count = R
    while count > target and heap:
        _, i, j, vi, vj = heapq.heappop(heap)
        if not (alive[i] and alive[j]) or ver[i] != vi or ver[j] != vj:
            continue
        merge(i, j) if n[i] >= n[j] else merge(j, i)
        count -= 1
    for i in np.argsort(n):
        if alive[i] and n[i] < min_px and nb[i]:
            j = min(nb[i], key=lambda k: cost(i, k))
            merge(j, i)
    for i in range(R):  # path compression
        r = i
        while parent[r] != r:
            r = parent[r]
        parent[i] = r
    _, lab = np.unique(parent[reg], return_inverse=True)
    return lab.reshape(reg.shape)


def segment(rgb: np.ndarray, regions: int, detail: float, superpixels: int = 1800):
    im = Image.fromarray(rgb).filter(ImageFilter.MedianFilter(3))
    lab_px = srgb_to_lab(np.asarray(im))
    H, W = lab_px.shape[:2]
    X = lab_px.reshape(-1, 3)
    sp = slic(lab_px, superpixels)
    Xw = X * np.array([1.4, 1.0, 1.0])  # value edges matter most for legibility
    reg = ward_merge(sp, Xw, regions, max(4, int(detail * H * W)))
    R = reg.max() + 1
    area = np.bincount(reg.ravel(), minlength=R).astype(float)
    mean = np.stack([np.bincount(reg.ravel(), weights=X[:, k], minlength=R) for k in range(3)], 1) / area[:, None]
    return reg, mean, area / area.sum()


# ---------------------------------------------------------------- assignment
class Problem:
    def __init__(self, M: Model, reg, mean, area, mode):
        self.M, self.mode = M, MODES[mode]
        R = len(area)
        self.R, self.area, self.mean = R, area, mean
        fams = sorted({c.get("family", "") for c in M.C})
        self.fam_idx = np.array([fams.index(c.get("family", "")) for c in M.C])
        self.n_fam = len(fams)
        self.fam_cap = family_cap(M)
        # fidelity weight grows sub-linearly with area: a small subject still has to read
        self.uw_area = area ** 0.7 / (area ** 0.7).sum()
        B = border_counts(reg, R)
        self.B = B / max(B.sum() / 2, 1)
        # photo value -> the corpus's value distribution (area-weighted histogram matching, so a
        # low-key photo is lifted to the artist's key), blended with the photo's own value by `remap`
        L = mean[:, 0]
        o = np.argsort(L)
        q = (np.cumsum(area[o]) - area[o] / 2)            # mid-rank quantile of each region
        cw_c = np.array([c["area_share"] for c in M.C])
        oc = np.argsort(M.L)
        cc = (np.cumsum(cw_c[oc]) - cw_c[oc] / 2) / cw_c.sum()
        Lq = np.empty(R)
        Lq[o] = np.interp(q, cc, M.L[oc])
        k = self.mode["remap"]
        self.Lt = k * Lq + (1 - k) * L
        # chroma counts only where it beats the scene's colour cast (area-weighted median a*, b*): under
        # coloured stage light the background is tinted, not colourful, and should be free to change
        C = lab_to_lch(mean)[:, 1]
        cast = [np.interp(0.5, np.cumsum(area[np.argsort(mean[:, k])]), np.sort(mean[:, k])) for k in (1, 2)]
        Crel = np.hypot(mean[:, 1] - cast[0], mean[:, 2] - cast[1])
        self.hue_w = self.mode["hue"] + self.mode["hue_chroma"] * np.clip(np.minimum(C - 6, Crel - 8) / 25.0, 0, 1)
        self.mean_t = np.c_[self.Lt, mean[:, 1:]]          # photo colour at its target value
        self.dE_src = delta_e2000(mean[:, None], mean[None])
        self.dL_src = L[:, None] - L[None]
        self.nb = [np.where(self.B[r] > 0)[0] for r in range(R)]
        ei, ej = np.where(np.triu(self.B, 1) > 0)
        self.ei, self.ej, self.ew = ei, ej, self.B[ei, ej]
        self.econ = np.clip((self.dE_src[ei, ej] - 12.0) / 20.0, 0, 1)
        self.edl = self.dL_src[ei, ej]
        close = (self.dE_src < 8.0) & ~np.eye(R, dtype=bool)
        self.same_tone = [np.where(close[r])[0] for r in range(R)]
        self.tone_w = [np.sqrt(area[r] * area[st]) * (1 - self.dE_src[r, st] / 8.0)
                       for r, st in enumerate(self.same_tone)]
        ui, uj = np.where(np.triu(close, 1))
        self.ui, self.uj = ui, uj
        self.uw = np.sqrt(area[ui] * area[uj]) * (1 - self.dE_src[ui, uj] / 8.0)

    def setup(self, ids):
        M, md = self.M, self.mode
        ids = list(ids)
        n = len(ids)
        Lp = M.L[ids]
        U = ((Lp[None] - self.Lt[:, None]) / md["sigma"]) ** 2
        if self.hue_w.any():
            U = U + self.hue_w[:, None] * delta_e2000(self.mean_t[:, None], M.lab[ids][None]) / 20.0
        self.U = U * self.uw_area[:, None]
        self.S = md["adj"] * np.clip(np.log(np.maximum(M.lift[np.ix_(ids, ids)], 1e-3)), -1.5, 1.5)
        self.Lp, self.ids, self.n = Lp, ids, n
        self.pf = self.fam_idx[ids]                         # family of each candidate paint

    def pair(self, r, j, p, q):
        """Cost of region r painted p (vector ok) next to region j painted q."""
        w = self.B[r, j]
        contrast = min(max(self.dE_src[r, j] - 12.0, 0.0) / 20.0, 1.0)
        c = np.where(p == q, self.mode["same"] * contrast, -self.S[p, q])
        dl = self.dL_src[r, j]
        if abs(dl) > 8:
            d = np.sign(dl) * (self.Lp[p] - self.Lp[q])
            c = c + 2.0 / (1 + np.exp((d - 4) / 3.0))
        return w * c

    def fam_pen(self, tot):
        """tot: (..., n_fam) area per family -> penalty for families above the artist's cap."""
        return self.mode["fam"] * (np.clip(tot - self.fam_cap, 0, None) ** 2).sum(-1)

    def local(self, x, r):
        P = np.arange(self.n)
        c = self.U[r].copy()
        if self.mode["fam"]:
            tot = np.bincount(self.pf[x], weights=self.area, minlength=self.n_fam)
            tot[self.pf[x[r]]] -= self.area[r]
            alt = np.repeat(tot[None], self.n, 0)
            alt[P, self.pf] += self.area[r]
            c += self.fam_pen(alt)
        for j in self.nb[r]:
            c += self.pair(r, j, P, x[j])
        st = self.same_tone[r]
        if len(st):
            c -= self.mode["unity"] * np.bincount(x[st], weights=self.tone_w[r], minlength=self.n)
        return c

    def energy(self, x):
        p, q = x[self.ei], x[self.ej]
        c = np.where(p == q, self.mode["same"] * self.econ, -self.S[p, q])
        d = np.sign(self.edl) * (self.Lp[p] - self.Lp[q])
        c = c + (np.abs(self.edl) > 8) * 2.0 / (1 + np.exp((d - 4) / 3.0))
        e = self.U[np.arange(self.R), x].sum() + (self.ew * c).sum()
        e -= self.mode["unity"] * (self.uw * (x[self.ui] == x[self.uj])).sum()
        if self.mode["fam"]:
            e += self.fam_pen(np.bincount(self.pf[x], weights=self.area, minlength=self.n_fam))
        return float(e)

    def polish(self, x):
        """Whole-palette moves single-region steps can't make: swap two paints everywhere, or repaint
        every region of one paint with another; then ICM. Repeat until nothing improves."""
        e = self.energy(x)
        while True:
            best = None
            for p in range(self.n):
                for q in range(self.n):
                    if p == q:
                        continue
                    for kind in ("swap", "move"):
                        if kind == "swap" and q < p:
                            continue
                        y = x.copy()
                        if kind == "swap":
                            y[x == p], y[x == q] = q, p
                        else:
                            y[x == p] = q
                        ey = self.energy(y)
                        if ey < e - 1e-9 and (best is None or ey < best[0]):
                            best = (ey, y)
            if best is None:
                return x, e
            x = self.icm(best[1])
            e = self.energy(x)

    def icm(self, x, sweeps=25, rng=None):
        order = np.argsort(-self.area)
        for _ in range(sweeps):
            changed = 0
            if rng is not None:
                order = rng.permutation(self.R)
            for r in order:
                b = int(np.argmin(self.local(x, r)))
                if b != x[r]:
                    x[r] = b
                    changed += 1
            if not changed:
                break
        return x

    def anneal(self, x, iters, rng):
        cur = self.energy(x)
        best, best_e = x.copy(), cur
        for t in range(iters):
            T = 0.05 * (0.0005 / 0.05) ** (t / iters)
            r = rng.integers(self.R)
            c = self.local(x, r)
            p = rng.integers(self.n)
            d = c[p] - c[x[r]]
            if d < 0 or rng.random() < math.exp(-d / T):
                x[r] = p
                cur += d
                if cur < best_e - 1e-12:
                    best, best_e = x.copy(), cur
        return self.polish(self.icm(best))


def family_cap(M: Model, q=75):
    """The artist's limit on one colour family: q-th percentile, over canvases, of the largest
    family's share of the canvas."""
    fam = {c["id"]: c.get("family", "") for c in M.C}
    shares = []
    for im in M.per:
        t = {}
        for c in im["colours"]:
            t[fam[c["id"]]] = t.get(fam[c["id"]], 0) + c["area"]
        if t:
            shares.append(max(t.values()) / sum(t.values()))
    return float(np.percentile(shares, q)) if shares else 1.0


def nearest_palette(M: Model, mean, area, n):
    ok = np.array([c["image_count"] >= 3 for c in M.C])
    d = delta_e2000(mean[:, None], M.lab[None]) + np.where(ok, 0, 1e3)[None]
    near = d.argmin(1)
    score = np.bincount(near, weights=area, minlength=M.K)
    ids = [int(i) for i in np.argsort(-score) if score[i] > 0][:n]
    return ids


# ---------------------------------------------------------------- render
def render(reg, paint_of_region, hexes, W_out, H_in, W_in, blur):
    H_out = round(W_out * H_in / W_in)
    s = 2
    Wr, Hr = W_out * s, H_out * s
    pm = paint_of_region[reg]
    best = np.full((Hr, Wr), -1.0, dtype=np.float32)
    out = np.zeros((Hr, Wr), dtype=np.int16)
    for p in np.unique(pm):
        m = Image.fromarray(((pm == p) * 255).astype(np.uint8)).resize((Wr, Hr), Image.BILINEAR)
        m = np.asarray(m.filter(ImageFilter.GaussianBlur(blur * Wr / W_in)), dtype=np.float32)
        upd = m > best
        out[upd] = p
        best[upd] = m[upd]
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in hexes], dtype=np.uint8)
    im = Image.fromarray(rgb[out])
    return im.resize((W_out, H_out), Image.LANCZOS), out


def swatches(pal, path, W=1200, H=200):
    im = Image.new("RGB", (W, H), (248, 246, 242))
    d = ImageDraw.Draw(im)
    x = 0
    for c in pal:
        w = max(6, int(round(c["area"] * W)))
        d.rectangle([x, 0, x + w, H - 44], fill=c["hex"])
        if w > 50:
            d.text((x + 4, H - 38), c["name"][:16], fill=(30, 30, 30))
            d.text((x + 4, H - 22), f"{c['area'] * 100:.0f}%", fill=(110, 110, 110))
        x += w
    im.save(path)


# ---------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photo")
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True, help="output stem")
    ap.add_argument("--mode", choices=list(MODES), default="balanced")
    ap.add_argument("--paints", type=int, default=9, help="paints per candidate palette")
    ap.add_argument("--regions", type=int, default=70, help="flat shapes to keep (the artist's median is 15)")
    ap.add_argument("--detail", type=float, default=0.0006, help="smallest shape, fraction of frame")
    ap.add_argument("--smooth", type=float, default=1.6, help="edge smoothing, px at work size")
    ap.add_argument("--work", type=int, default=800, help="work size (long side)")
    ap.add_argument("--width", type=int, default=1920, help="output width")
    ap.add_argument("--era", help="bias candidate palettes to one year")
    ap.add_argument("--start", help="force a paint into every candidate (name or hex)")
    ap.add_argument("--candidates", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    M = Model(a.data)
    src = ImageOps.exif_transpose(Image.open(a.photo)).convert("RGB")  # phone photos are often rotated
    W_in, H_in = src.size
    work = src.copy()
    work.thumbnail((a.work, a.work), Image.LANCZOS)
    rgb = np.asarray(work)
    reg, mean, area = segment(rgb, a.regions, a.detail)
    R = len(area)

    start = M.find(a.start) if a.start else None
    if start is None and a.mode == "balanced":  # the most salient photo colour keeps its paint
        ch = lab_to_lch(mean)[:, 1]
        r = int(np.argmax(area * np.maximum(ch - 15, 0)))
        ok = np.array([c["image_count"] >= 3 for c in M.C])
        start = int(np.argmin(delta_e2000(mean[r][None], M.lab) + np.where(ok, 0, 1e3)))
    prob = Problem(M, reg, mean, area, a.mode)

    near = nearest_palette(M, mean, area, a.paints)
    if a.mode == "faithful":
        cands = [near]  # the sampler's quotas would only pull colour away from the photo
    else:
        cands = [[c["id"] for c in sample_palette(M, n=a.paints, era=a.era, start=start,
                                                  seed=a.seed * 10007 + s)[0]] for s in range(a.candidates)]

    scored = []
    for ids in cands:
        prob.setup(ids)
        x, e = prob.polish(prob.icm(np.argmin(prob.U, 1)))
        scored.append((e, ids, x))
    scored.sort(key=lambda t: t[0])
    rng = np.random.default_rng(a.seed)
    best = None
    for e0, ids, x0 in scored[:5]:
        prob.setup(ids)
        for k in range(6):
            x = x0.copy() if k == 0 else prob.icm(rng.integers(prob.n, size=R), rng=rng)
            x, _ = prob.anneal(x, 4000, rng)
            e = prob.energy(x)
            if best is None or e < best[0]:
                best = (e, ids, x.copy())
    e, ids, x = best
    prob.setup(ids)

    hexes = [M.C[i]["hex"] for i in ids]
    im, painted = render(reg, x, hexes, a.width, rgb.shape[0], rgb.shape[1], a.smooth)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    im.save(a.out + ".png")

    got = np.bincount(painted.ravel(), minlength=len(ids)) / painted.size
    used = [k for k in np.argsort(-got) if got[k] > 0.001]
    pal = [dict(id=int(ids[k]), hex=hexes[k], name=M.C[ids[k]]["name"], area=round(float(got[k]), 3))
           for k in used]
    border = {}
    for r in range(R):
        for j in prob.nb[r]:
            if j > r and x[r] != x[j]:
                key = tuple(sorted((ids[x[r]], ids[x[j]])))
                border[key] = border.get(key, 0) + prob.B[r, j]
    tot = sum(border.values()) or 1
    rows = []
    for (p, q), w in sorted(border.items(), key=lambda kv: -kv[1]):
        tag = "signature" if (p, q) in M.sig else "avoid-touching" if (p, q) in M.avoid else ""
        rows.append(dict(pair=[M.C[p]["name"], M.C[q]["name"]], edge_share=round(w / tot, 3),
                         lift=round(float(M.lift[p, q]), 2), tag=tag))
    mll = sum(w / tot * math.log(max(M.lift[p, q], 1e-3)) for (p, q), w in border.items())
    info = dict(photo=os.path.basename(a.photo), mode=a.mode, regions=R, paints_used=len(pal),
                dark_paints=int(sum(M.is_dark[c["id"]] for c in pal)), palette=pal,
                edge_weighted_mean_log_lift=round(mll, 3),
                signature_pairs_touching=[r["pair"] for r in rows if r["tag"] == "signature"],
                avoided_pairs_touching=[r["pair"] for r in rows if r["tag"] == "avoid-touching"],
                borders=rows[:20], energy=round(e, 4), credit=M.credit)
    json.dump(info, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    swatches(pal, a.out + "_swatches.png")
    print(json.dumps({k: info[k] for k in ("mode", "regions", "paints_used", "dark_paints",
                                           "edge_weighted_mean_log_lift", "signature_pairs_touching",
                                           "avoided_pairs_touching")}, ensure_ascii=False))
    print("palette:", ", ".join(f"{c['name']} {c['area'] * 100:.0f}%" for c in pal))


if __name__ == "__main__":
    main()
