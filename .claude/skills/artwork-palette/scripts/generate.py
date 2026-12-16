#!/usr/bin/env python3
"""Use an extracted palette/adjacency model generatively.

  neighbors  ranked neighbours for one colour (what to put next to X)
  palette    sample a new canvas palette (colours + area proportions) obeying the corpus rules
  compose    original abstract composition (layered organic blobs) coloured by annealing over the
             region adjacency graph to maximise learned placement lift + hit the area profile

  python generate.py neighbors --data DIR --color lilac
  python generate.py palette   --data DIR [--n 8] [--era 2023] [--start "#caa6c8"] [--seed 3] [--png out.png]
  python generate.py compose   --data DIR [--n 8] [--era 2019] [--seed 3] --out OUTSTEM [--size 1000x1200]

DIR holds palette.json, adjacency.json, per_image.json from extract_palette.py.
Dependencies: numpy, Pillow.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorlib import delta_e2000  # noqa: E402


# ---------------------------------------------------------------- model
class Model:
    def __init__(self, d):
        self.pal = json.load(open(os.path.join(d, "palette.json")))
        self.adj = json.load(open(os.path.join(d, "adjacency.json")))
        pi = os.path.join(d, "per_image.json")
        self.per = json.load(open(pi)) if os.path.exists(pi) else []
        self.C = self.pal["colors"]
        cr = self.pal.get("credit") or {}
        self.credit = (f"Original output from a colour model derived from analysis of {cr['artist']}'s published work "
                       f"({cr.get('artist_url') or cr.get('source_url') or ''}). Not a work by, or endorsed by, "
                       f"{cr['artist']}.") if cr.get("artist") else None
        self.K = len(self.C)
        self.lab = np.array([c["lab"] for c in self.C])
        self.L = self.lab[:, 0]
        self.chroma = np.array([c["lch"][1] for c in self.C])
        self.lift = np.array(self.adj["placement_lift"])
        self.co = np.array(self.adj["cooccur_lift"])
        self.share = np.array(self.adj["boundary_share"])
        self.trans = np.array(self.adj["transition"])
        self.freq = np.array([c["image_frac"] for c in self.C]) + 1e-4
        self.field = np.array([c["median_area_when_present"] for c in self.C]) + 1e-3
        self.dE = delta_e2000(self.lab[:, None], self.lab[None])
        self.sig = {(r["a"], r["b"]) for r in self.adj.get("signature_pairs", [])}
        self.avoid = {(r["a"], r["b"]) for r in self.adj.get("avoided_pairs", [])}
        self.is_dark = self.L < 28
        self.is_neutral = self.chroma < 10

    def find(self, q):
        q = q.strip().lower()
        for c in self.C:
            if c["hex"].lower() == q or c["name"].lower() == q:
                return c["id"]
        if q.startswith("#") and len(q) == 7:  # nearest colour to an arbitrary hex
            from colorlib import rgb_of_hex, srgb_to_lab
            lab = srgb_to_lab(rgb_of_hex(q))
            return int(np.argmin(delta_e2000(lab[None], self.lab)))
        cand = [c for c in self.C if q in c["name"].lower()]
        if cand:
            return max(cand, key=lambda c: c["image_count"])["id"]
        sys.exit(f"colour not found: {q}")

    def templates(self, era=None):
        """Empirical canvases: sorted area profile, dark count, neutral count."""
        out = []
        for im in self.per:
            if era and str(im.get("year")) != str(era):
                continue
            cols = [c for c in im["colours"] if c["area"] >= 0.01]
            if len(cols) < 3:
                continue
            ar = np.array(sorted([c["area"] for c in cols], reverse=True))
            ids = [c["id"] for c in cols]
            out.append(dict(areas=ar / ar.sum(),
                            dark=int(sum(self.is_dark[i] and c["area"] >= 0.02 for i, c in zip(ids, cols))),
                            neutral=int(sum(self.is_neutral[i] and c["area"] >= 0.02 for i, c in zip(ids, cols))),
                            title=im.get("title")))
        return out

    def weights(self, era=None):
        w = self.freq.copy()
        if era:
            e = np.array([c["by_year"].get(str(era), 0.0) for c in self.C])
            if e.sum() > 0:
                w = 0.1 * w / w.sum() + 0.9 * e / e.sum()
        # colours seen in only one or two canvases are outliers, not vocabulary
        support = np.array([min(1.0, c["image_count"] / 3.0) for c in self.C]) ** 2
        w = w * support
        return w / w.sum() + 1e-5


# ---------------------------------------------------------------- palette sampler
def sample_palette(M: Model, n=None, era=None, start=None, seed=0, beta=0.6):
    rng = np.random.default_rng(seed)
    T = M.templates(era) or M.templates()
    if n:
        dist = np.array([abs(len(t["areas"]) - n) for t in T])
        T = [t for t, dd in zip(T, dist) if dd == dist.min()]
    t = T[rng.integers(len(T))]
    areas = t["areas"]
    if n and len(areas) != n:  # stretch the profile to n entries
        x = np.linspace(0, 1, len(areas))
        areas = np.interp(np.linspace(0, 1, n), x, areas)
        areas /= areas.sum()
    n = len(areas)
    n_dark, n_neutral = min(t["dark"], 2), min(t["neutral"], 2)
    w = M.weights(era)
    chosen = []
    if start is not None:
        chosen.append(start)

    def pick(mask):
        p = w * mask
        for s in chosen:
            p = p * np.clip(M.co[:, s], 0.05, 6) ** beta
            p = p * (M.dE[:, s] >= 12)  # near-duplicates are substitutes: one per canvas
        p[chosen] = 0
        if p.sum() <= 0:
            return None
        return int(rng.choice(M.K, p=p / p.sum()))

    while sum(M.is_dark[c] for c in chosen) < n_dark and len(chosen) < n:
        c = pick(M.is_dark.astype(float))
        if c is None:
            break
        chosen.append(c)
    while sum(M.is_neutral[c] and not M.is_dark[c] for c in chosen) < n_neutral and len(chosen) < n:
        c = pick((M.is_neutral & ~M.is_dark).astype(float))
        if c is None:
            break
        chosen.append(c)
    rest = (~M.is_dark & ~M.is_neutral).astype(float)
    while len(chosen) < n:
        c = pick(rest)
        if c is None:
            c = pick(np.ones(M.K))
            if c is None:
                break
        chosen.append(c)
    # field propensity decides who gets the big areas
    prop = M.field[chosen] * rng.lognormal(0, 0.5, len(chosen))
    order = np.argsort(-prop)
    area_of = {chosen[o]: float(areas[k]) for k, o in enumerate(order)}
    pal = [dict(id=c, hex=M.C[c]["hex"], name=M.C[c]["name"], area=round(area_of[c], 3))
           for c in sorted(chosen, key=lambda c: -area_of[c])]
    return pal, t.get("title")


def pair_notes(M: Model, ids):
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            x, y = min(a, b), max(a, b)
            tag = "signature" if (x, y) in M.sig else "avoid-touching" if (x, y) in M.avoid else ""
            out.append(dict(pair=[M.C[a]["name"], M.C[b]["name"]], lift=round(float(M.lift[a, b]), 2), tag=tag))
    return sorted(out, key=lambda r: -r["lift"])


def swatch_png(pal, path, W=900, H=180):
    im = Image.new("RGB", (W, H), (248, 246, 242))
    d = ImageDraw.Draw(im)
    x = 0
    for c in pal:
        w = max(4, int(round(c["area"] * W)))
        d.rectangle([x, 0, x + w, H - 40], fill=c["hex"])
        d.text((x + 4, H - 34), c["name"][:14], fill=(30, 30, 30))
        d.text((x + 4, H - 20), f"{c['area'] * 100:.0f}%", fill=(110, 110, 110))
        x += w
    im.save(path)


# ---------------------------------------------------------------- composition geometry
def blob(rng, cx, cy, r, aspect=1.0, rot=0.0, n=9, wobble=0.22):
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(-0.25, 0.25, n)
    rad = r * (1 + wobble * rng.normal(0, 1, n))
    rad = np.convolve(np.r_[rad[-2:], rad, rad[:2]], [0.25, 0.5, 0.25], "same")[2:-2]
    pts = np.stack([np.cos(ang) * rad * aspect, np.sin(ang) * rad], 1)
    c, s = math.cos(rot), math.sin(rot)
    pts = pts @ np.array([[c, s], [-s, c]])
    return pts + [cx, cy]


def bezier_segments(P):
    n = len(P)
    segs = []
    for i in range(n):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % n], P[(i + 2) % n]
        segs.append((p1, p1 + (p2 - p0) / 6, p2 - (p3 - p1) / 6, p2))
    return segs


def sample_path(P, k=14):
    t = np.linspace(0, 1, k, endpoint=False)[:, None]
    out = []
    for a, b, c, d in bezier_segments(P):
        out.append((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d)
    return np.concatenate(out)


def svg_path(P):
    segs = bezier_segments(P)
    s = f"M{segs[0][0][0]:.1f},{segs[0][0][1]:.1f}"
    for _, b, c, d in segs:
        s += f" C{b[0]:.1f},{b[1]:.1f} {c[0]:.1f},{c[1]:.1f} {d[0]:.1f},{d[1]:.1f}"
    return s + "Z"


def make_layers(rng, W, H):
    m = min(W, H)
    layers = [None]  # background rect
    for _ in range(rng.integers(2, 4)):          # big fields, often running off the edge
        layers.append(blob(rng, rng.uniform(-0.1, 1.1) * W, rng.uniform(-0.1, 1.1) * H,
                           rng.uniform(0.35, 0.6) * m, rng.uniform(0.8, 1.8), rng.uniform(0, np.pi)))
    for _ in range(rng.integers(6, 10)):         # limb-like mid forms
        layers.append(blob(rng, rng.uniform(0.05, 0.95) * W, rng.uniform(0.05, 0.95) * H,
                           rng.uniform(0.12, 0.28) * m, rng.uniform(1.0, 2.6), rng.uniform(0, np.pi)))
    for _ in range(rng.integers(2, 5)):          # accents
        layers.append(blob(rng, rng.uniform(0.15, 0.85) * W, rng.uniform(0.15, 0.85) * H,
                           rng.uniform(0.03, 0.08) * m, rng.uniform(1.0, 1.8), rng.uniform(0, np.pi), wobble=0.15))
    return layers


def raster_layers(layers, W, H, scale):
    w, h = int(W * scale), int(H * scale)
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    for i, P in enumerate(layers[1:], 1):
        pts = sample_path(P) * scale
        d.polygon([tuple(p) for p in pts], fill=i)
    return np.asarray(im).astype(int)


def compose(M: Model, n=None, era=None, seed=0, W=1000, H=1200, iters=30000, start=None):
    rng = np.random.default_rng(seed)
    pal, template = sample_palette(M, n=n, era=era, seed=seed, start=start)
    layers = make_layers(rng, W, H)
    lab = raster_layers(layers, W, H, 300 / max(W, H))
    nl = len(layers)
    area = np.bincount(lab.ravel(), minlength=nl) / lab.size
    keep = [i for i in range(nl) if area[i] >= 0.003]
    remap = {o: k for k, o in enumerate(keep)}
    lab = np.vectorize(lambda v: remap.get(v, -1))(lab)
    layers = [layers[i] for i in keep]
    area = area[keep]
    nl = len(layers)
    E = np.zeros((nl, nl))
    for a, b in ((lab[:, :-1], lab[:, 1:]), (lab[:-1], lab[1:])):
        m = (a != b) & (a >= 0) & (b >= 0)
        np.add.at(E, (a[m], b[m]), 1)
    E = E + E.T
    E /= max(E.sum() / 2, 1)
    ei = [(i, j, E[i, j]) for i in range(nl) for j in range(i + 1, nl) if E[i, j] > 0]
    ids = [c["id"] for c in pal]
    target = np.array([c["area"] for c in pal])
    k = len(ids)
    S = np.clip(np.log(M.lift[np.ix_(ids, ids)]), -1.5, 1.5)

    def energy(x):
        e = 0.0
        for i, j, w in ei:
            e -= w * (S[x[i], x[j]] if x[i] != x[j] else -12.0)
        got = np.bincount(x, weights=area, minlength=k)
        e += 3.0 * np.abs(got - target).sum()
        e += 0.15 * (got == 0).sum()
        return e

    # init: biggest layers -> biggest target colours
    x = np.zeros(nl, int)
    for r, li in enumerate(np.argsort(-area)):
        x[li] = r % k
    cur = energy(x)
    best, best_e = x.copy(), cur
    for t in range(iters):
        T = 0.6 * (0.003 / 0.6) ** (t / iters)
        y = x.copy()
        if rng.random() < 0.7:
            y[rng.integers(nl)] = rng.integers(k)
        else:
            i, j = rng.integers(nl, size=2)
            y[i], y[j] = y[j], y[i]
        e = energy(y)
        if e < cur or rng.random() < math.exp((cur - e) / T):
            x, cur = y, e
            if e < best_e:
                best, best_e = y.copy(), e
    x = best
    got = np.bincount(x, weights=area, minlength=k)
    used = []
    for i, j, w in ei:
        if x[i] != x[j]:
            used.append((w, ids[x[i]], ids[x[j]]))
    agg = {}
    for w, a, b in used:
        key = tuple(sorted((a, b)))
        agg[key] = agg.get(key, 0) + w
    borders = [dict(pair=[M.C[a]["name"], M.C[b]["name"]], edge_share=round(v, 3),
                    corpus_lift=round(float(M.lift[a, b]), 2))
               for (a, b), v in sorted(agg.items(), key=lambda kv: -kv[1])]
    wl = sum(v * math.log(M.lift[a, b]) for (a, b), v in agg.items()) / max(sum(agg.values()), 1e-9)
    info = dict(seed=seed, era=era, template_canvas=template, credit=M.credit,
                palette=[dict(**c, achieved_area=round(float(got[i]), 3)) for i, c in enumerate(pal)],
                borders=borders, mean_log_lift=round(wl, 3), same_colour_touches=int(sum(
                    1 for i, j, w in ei if x[i] == x[j])))
    fills = [pal[x[i]]["hex"] for i in range(nl)]
    return layers, fills, info


def write_outputs(layers, fills, info, stem, W, H):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
    if info.get("credit"):
        parts.append(f"<desc>{html.escape(info['credit'])}</desc>")
    parts.append(f'<rect width="{W}" height="{H}" fill="{fills[0]}"/>')
    for P, f in zip(layers[1:], fills[1:]):
        parts.append(f'<path d="{svg_path(P)}" fill="{f}"/>')
    parts.append("</svg>")
    open(stem + ".svg", "w").write("\n".join(parts))
    s = 2
    im = Image.new("RGB", (W * s, H * s), fills[0])
    d = ImageDraw.Draw(im)
    for P, f in zip(layers[1:], fills[1:]):
        d.polygon([tuple(p) for p in sample_path(P, 24) * s], fill=f)
    im.resize((W, H), Image.LANCZOS).save(stem + ".png")
    json.dump(info, open(stem + ".json", "w"), indent=1)


# ---------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("neighbors", "palette", "compose"):
        p = sub.add_parser(name)
        p.add_argument("--data", required=True)
        p.add_argument("--seed", type=int, default=0)
        if name == "neighbors":
            p.add_argument("--color", required=True)
            p.add_argument("--top", type=int, default=10)
        else:
            p.add_argument("--n", type=int)
            p.add_argument("--era")
            p.add_argument("--start", help="colour name or hex to include")
        if name == "palette":
            p.add_argument("--png")
        if name == "compose":
            p.add_argument("--out", required=True, help="output stem (writes .svg .png .json)")
            p.add_argument("--size", default="1000x1200")
            p.add_argument("--iters", type=int, default=30000)
    a = ap.parse_args()
    M = Model(a.data)

    if a.cmd == "neighbors":
        c = M.find(a.color)
        row = []
        for b in range(M.K):
            if b == c or M.share[c, b] <= 0:
                continue
            x, y = min(b, c), max(b, c)
            row.append(dict(hex=M.C[b]["hex"], name=M.C[b]["name"],
                            p_neighbour=round(float(M.trans[c, b]), 3), lift=round(float(M.lift[c, b]), 2),
                            cooccur_lift=round(float(M.co[c, b]), 2),
                            tag="signature" if (x, y) in M.sig else "avoid-touching" if (x, y) in M.avoid else ""))
        row.sort(key=lambda r: -r["p_neighbour"])
        print(json.dumps(dict(colour=M.C[c]["name"], hex=M.C[c]["hex"], neighbours=row[:a.top],
                              most_overweighted=sorted(row, key=lambda r: -r["lift"])[:5], credit=M.credit), indent=1))
    elif a.cmd == "palette":
        start = M.find(a.start) if a.start else None
        pal, tmpl = sample_palette(M, n=a.n, era=a.era, start=start, seed=a.seed)
        out = dict(palette=pal, area_profile_from=tmpl, pairs=pair_notes(M, [c["id"] for c in pal]))
        if M.credit:
            out["credit"] = M.credit
        print(json.dumps(out, indent=1))
        if a.png:
            swatch_png(pal, a.png)
    else:
        W, H = (int(v) for v in a.size.lower().split("x"))
        start = M.find(a.start) if a.start else None
        layers, fills, info = compose(M, n=a.n, era=a.era, seed=a.seed, W=W, H=H, iters=a.iters, start=start)
        write_outputs(layers, fills, info, a.out, W, H)
        print(json.dumps({k: info[k] for k in ("palette", "mean_log_lift", "same_colour_touches", "credit")},
                         indent=1))


if __name__ == "__main__":
    main()
