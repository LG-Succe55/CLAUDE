#!/usr/bin/env python3
"""Use the figure/ground colour model generatively.

  neighbors  what to put next to a paint (ranked, with signature / avoid tags)
  palette    a ground + figure palette with area proportions, following the corpus rules
  compose    an ORIGINAL study: a flat ground and a featureless bust built from daub strokes,
             colours placed by annealing over the daub-adjacency graph (learned placement lift,
             avoided pairs kept apart, area targets met)

  python generate.py neighbors --data DIR --color "rose pink"
  python generate.py palette   --data DIR [--ground lilac|#hex] [--series Apricity] [--n 12] [--seed 3] [--png out.png]
  python generate.py compose   --data DIR [--ground ...] [--series ...] [--seed 3] --out STEM [--size 900x1200]

DIR holds palette.json, adjacency.json, per_panel.json from extract.py. Dependencies: numpy, Pillow.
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
from colorlib import delta_e2000, hex_of, lab_to_lch, lab_to_srgb, rgb_of_hex, srgb_to_lab  # noqa: E402


class Model:
    def __init__(self, d):
        self.pal = json.load(open(os.path.join(d, "palette.json")))
        self.adj = json.load(open(os.path.join(d, "adjacency.json")))
        pp = json.load(open(os.path.join(d, "per_panel.json")))
        self.per = pp["panels"] if isinstance(pp, dict) else pp
        self.C = self.pal["colors"]
        self.G = self.pal["grounds"]
        cr = self.pal.get("credit") or {}
        self.credit = (f"Original output from a colour model derived from analysis of {cr['artist']}'s published work "
                       f"({cr.get('artist_url') or cr.get('source_url') or ''}). Not a work by, or endorsed by, "
                       f"{cr['artist']}.") if cr.get("artist") else None
        self.K = len(self.C)
        self.lab = np.array([c["lab"] for c in self.C])
        self.lch = np.array([c["lch"] for c in self.C])
        self.lift = np.array(self.adj["placement_lift"])
        self.co = np.array(self.adj["cooccur_lift"])
        self.share = np.array(self.adj["boundary_share"])
        self.trans = np.array(self.adj["transition"])
        self.freq = np.array([c["image_frac"] for c in self.C]) + 1e-4
        self.support = np.array([min(1.0, c["image_count"] / 3.0) for c in self.C]) ** 2
        self.dE = delta_e2000(self.lab[:, None], self.lab[None])
        self.sig = {(r["a"], r["b"]) for r in self.adj.get("signature_pairs", [])}
        self.avoid = {(r["a"], r["b"]) for r in self.adj.get("avoided_pairs", [])}
        self.white = np.array([c["family"] == "white" for c in self.C])

    def find(self, q):
        q = q.strip().lower()
        for c in self.C:
            if c["hex"].lower() == q or c["name"].lower() == q:
                return c["id"]
        if q.startswith("#") and len(q) == 7:
            return int(np.argmin(delta_e2000(srgb_to_lab(rgb_of_hex(q))[None], self.lab)))
        cand = [c for c in self.C if q in c["name"].lower()]
        if cand:
            return max(cand, key=lambda c: c["image_count"])["id"]
        sys.exit(f"paint not found: {q}")

    def ground(self, q=None, series=None, rng=None):
        """A ground from the corpus (by name or series) or any hex. Returns dict(name, hex, lab)."""
        if q and q.startswith("#") and len(q) == 7:
            lab = srgb_to_lab(rgb_of_hex(q))
            return dict(name="custom", hex=q.lower(), lab=lab)
        pool = [g for g in self.G if (not q or q.lower() in g["name"].lower())
                and (not series or (g.get("series") or "").lower() == series.lower())]
        if not pool:
            sys.exit(f"ground not found: {q or series}. Known: {sorted({g['name'] for g in self.G})}")
        g = pool[(rng or np.random.default_rng()).integers(len(pool))]
        return dict(name=g["name"], hex=g["hex"], lab=np.array(g["lab"]), from_panel=g["title"])


def sample_palette(M, ground, n=None, series=None, seed=0, beta=0.7):
    """Figure palette for a given ground. Rules used: white base; colours chosen by frequency x
    co-occurrence; the ground's hue echoed more than chance; figure value keyed to the ground."""
    rng = np.random.default_rng([seed, int(ground["hex"][1:], 16)])  # different grounds, different draws
    tmpl = [p for p in M.per if not p.get("cutout") and (not series or p.get("series") == series)] or M.per
    n = n or 10
    if n:
        d = np.array([abs(sum(c["area"] >= 0.01 for c in p["colours"]) - n) for p in tmpl])
        tmpl = [p for p, x in zip(tmpl, d) if x == d.min()]
    t = tmpl[rng.integers(len(tmpl))]
    areas = np.array(sorted([c["area"] for c in t["colours"] if c["area"] >= 0.01], reverse=True))
    if n and len(areas) != n:
        areas = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(areas)), areas)
    areas /= areas.sum()
    n = len(areas)
    # shadow tones are photographed shading of white, not paints; greys are mostly shading too
    shade = np.array([("shadow" in c["name"]) for c in M.C])
    grey = np.array([c["family"] == "grey" for c in M.C])
    w = M.freq * M.support * np.where(shade, 0.0, 1.0) * np.where(grey, 0.35, 1.0)
    if series:
        s = np.array([c["by_series"].get(series, 0.0) for c in M.C])
        if s.sum() > 0:
            w = 0.15 * w / w.sum() + 0.85 * s / s.sum()
    gl = np.asarray(ground["lab"], float)
    gC, gh = math.hypot(gl[1], gl[2]), math.degrees(math.atan2(gl[2], gl[1])) % 360
    dh = np.abs((M.lch[:, 2] - gh + 180) % 360 - 180)
    if gC >= 12:  # echo the ground's hue in the figure (real 18% of chromatic area vs 12% by chance)
        w = w * np.where((dh < 30) & (M.lch[:, 1] >= 15), 1.6, 1.0)
    # value key: dark grounds carry deeper figures, pale grounds pastel ones
    target_L = 0.5 * gl[0] + 0.5 * 72
    w = w * np.exp(-np.abs(M.lab[:, 0] - target_L) / 35)
    w = w / w.sum() + 1e-6
    chosen = [int(np.argmax(np.where(M.white, M.freq, 0)))]  # titanium white is the base

    def pick():
        p = w.copy()
        for s_ in chosen:
            p = p * np.clip(M.co[:, s_], 0.05, 6) ** beta * (M.dE[:, s_] >= 9)
        p[chosen] = 0
        return int(rng.choice(M.K, p=p / p.sum())) if p.sum() > 0 else None

    while len(chosen) < n:
        c = pick()
        if c is None:
            break
        chosen.append(c)
    prop = np.array([M.C[c]["median_area_when_present"] for c in chosen]) * rng.lognormal(0, 0.4, len(chosen))
    prop[0] = 9  # white takes the largest share
    order = np.argsort(-prop)
    area_of = {chosen[o]: float(areas[k]) for k, o in enumerate(order)}
    pal = [dict(id=c, hex=M.C[c]["hex"], name=M.C[c]["name"], area=round(area_of[c], 3))
           for c in sorted(chosen, key=lambda c: -area_of[c])]
    return pal, t["title"]


def pair_notes(M, ids):
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            x, y = min(a, b), max(a, b)
            tag = "signature" if (x, y) in M.sig else "avoid-touching" if (x, y) in M.avoid else ""
            if tag:
                out.append(dict(pair=[M.C[a]["name"], M.C[b]["name"]], lift=round(float(M.lift[a, b]), 2), tag=tag))
    return sorted(out, key=lambda r: -r["lift"])


def swatch_png(ground, pal, path, W=900, H=220):
    im = Image.new("RGB", (W, H), ground["hex"])
    d = ImageDraw.Draw(im)
    x0, x = 220, 220
    d.text((10, H - 30), f"ground: {ground['name']}", fill=(20, 20, 20) if ground["lab"][0] > 55 else (240, 240, 240))
    for c in pal:
        w = max(4, int(round(c["area"] * (W - x0 - 10))))
        d.rectangle([x, 10, x + w, H - 50], fill=c["hex"])
        d.text((x + 3, H - 44), c["name"][:12], fill=(20, 20, 20) if ground["lab"][0] > 55 else (240, 240, 240))
        x += w
    im.save(path)


# ---------------------------------------------------------------- composition
def bust(W, H):
    """Featureless head-and-shoulders silhouette as a polygon (no face, no likeness)."""
    cx, hw, hh = W / 2, W * 0.26, H * 0.27
    cy = H * 0.10 + hh
    phi = np.radians(np.linspace(-152, 152, 90))  # 0 = crown; clockwise from lower left
    jaw = 1 - 0.18 * np.clip(-np.cos(phi), 0, 1)
    head = np.stack([cx + hw * np.sin(phi) * jaw, cy - hh * np.cos(phi)], 1)
    ny, sy = cy + hh * 1.05, H * 0.78
    right = [(cx + W * 0.11, ny + H * 0.04), (cx + W * 0.16, sy - H * 0.03), (cx + W * 0.40, sy + H * 0.03),
             (cx + W * 0.50, H * 0.88), (cx + W * 0.52, H + 2)]
    left = [(cx - W * 0.52, H + 2), (cx - W * 0.50, H * 0.88), (cx - W * 0.40, sy + H * 0.03),
            (cx - W * 0.16, sy - H * 0.03), (cx - W * 0.11, ny + H * 0.04)]
    return np.concatenate([head, np.array(right), np.array(left)])


def daubs(rng, W, H, n):
    """Broad, slightly curved horizontal-ish strokes on a jittered grid, larger near the crown."""
    out = []
    cols, rows = 4, int(math.ceil(n / 4))
    for r in range(rows):
        for c in range(cols):
            x = (c + rng.uniform(0.1, 0.9)) / cols * W
            y = (r + rng.uniform(0.0, 1.0)) / rows * H * 0.98
            L = rng.uniform(0.24, 0.44) * W
            wdt = rng.uniform(0.09, 0.16) * W
            ang = rng.normal(0, 0.45) + (0.5 if rng.random() < 0.2 else 0)
            bend = rng.normal(0, 0.18) * L
            out.append((x, y, L, wdt, ang, bend))
    rng.shuffle(out)
    return out[:n]


def stroke_poly(x, y, L, w, ang, bend, k=16):
    t = np.linspace(-0.5, 0.5, k)
    cx, cy = t * L, bend * (1 - 4 * t ** 2)
    taper = 0.75 + 0.25 * np.cos(np.pi * t)
    top = np.stack([cx, cy - w / 2 * taper], 1)
    bot = np.stack([cx, cy + w / 2 * taper], 1)[::-1]
    P = np.concatenate([top, bot])
    c, s = math.cos(ang), math.sin(ang)
    return P @ np.array([[c, s], [-s, c]]) + [x, y]


def compose(M, ground, n=None, series=None, seed=0, W=900, H=1200, iters=20000):
    rng = np.random.default_rng(seed)
    pal, template = sample_palette(M, ground, n=n, series=series, seed=seed)
    sil = bust(W, H)
    strokes = [stroke_poly(*s) for s in daubs(rng, W, H, 72)]
    sc = 300 / max(W, H)
    w, h = int(W * sc), int(H * sc)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon([tuple(p) for p in sil * sc], fill=1)
    mask = np.asarray(mask).astype(bool)
    lab_im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(lab_im)
    for i, P in enumerate(strokes, 1):
        d.polygon([tuple(p) for p in P * sc], fill=i)
    lab = np.asarray(lab_im).astype(int)
    lab = np.where(mask, lab, -1)  # 0 = white base showing through
    nl = len(strokes) + 1
    area = np.bincount(lab[lab >= 0].ravel(), minlength=nl) / max(mask.sum(), 1)
    E = np.zeros((nl, nl))
    for a_, b_ in ((lab[:, :-1], lab[:, 1:]), (lab[:-1], lab[1:])):
        m = (a_ != b_) & (a_ >= 0) & (b_ >= 0)
        np.add.at(E, (a_[m], b_[m]), 1)
    E = E + E.T
    E /= max(E.sum() / 2, 1)
    ei = [(i, j, E[i, j]) for i in range(nl) for j in range(i + 1, nl) if E[i, j] > 0]
    ids = [c["id"] for c in pal]
    target = np.array([c["area"] for c in pal])
    k = len(ids)
    S = np.clip(np.log(M.lift[np.ix_(ids, ids)]), -1.5, 1.5)
    for i_, a_ in enumerate(ids):
        for j_, b_ in enumerate(ids):
            if (min(a_, b_), max(a_, b_)) in M.avoid:
                S[i_, j_] = -3.0

    def energy(x):
        e = -sum(wt * (S[x[i], x[j]] if x[i] != x[j] else -2.0) for i, j, wt in ei)
        got = np.bincount(x, weights=area, minlength=k)
        return e + 3.0 * np.abs(got - target).sum() + 0.2 * (got == 0).sum()

    x = np.array([0] + [int(v) for v in rng.integers(1, k, nl - 1)])
    cur = energy(x)
    best, best_e = x.copy(), cur
    for t_ in range(iters):
        T = 0.5 * (0.003 / 0.5) ** (t_ / iters)
        y = x.copy()
        i = int(rng.integers(1, nl))
        y[i] = rng.integers(k)
        e = energy(y)
        if e < cur or rng.random() < math.exp((cur - e) / T):
            x, cur = y, e
            if e < best_e:
                best, best_e = y.copy(), e
    x = best
    got = np.bincount(x, weights=area, minlength=k)
    agg = {}
    for i, j, wt in ei:
        if x[i] != x[j]:
            key = tuple(sorted((ids[x[i]], ids[x[j]])))
            agg[key] = agg.get(key, 0) + wt
    info = dict(seed=seed, ground=dict(name=ground["name"], hex=ground["hex"]), series=series,
                area_profile_from=template, credit=M.credit,
                palette=[dict(**c, achieved_share_of_figure=round(float(got[i]), 3)) for i, c in enumerate(pal)],
                borders=[dict(pair=[M.C[a]["name"], M.C[b]["name"]], edge_share=round(v, 3),
                              corpus_lift=round(float(M.lift[a, b]), 2))
                         for (a, b), v in sorted(agg.items(), key=lambda kv: -kv[1])[:15]],
                avoided_pairs_touching=int(sum(1 for (a, b) in agg if (a, b) in M.avoid)))
    fills = [pal[x[i]]["hex"] for i in range(nl)]
    # whites were measured from photographs and read grey; paint them as paint
    fills = [_tint(f, 0.55) if M.C[pal[x[i]]["id"]]["family"] == "white" and "shadow" not in pal[x[i]]["name"]
             else f for i, f in enumerate(fills)]
    info["note"] = "white paints are drawn 55% lighter than measured: photographs grey them"
    return sil, strokes, fills, info


def _tint(hx, f):
    r, g, b = (int(hx[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(v + (255 - v) * f) if f > 0 else int(v * (1 + f)) for v in (r, g, b))


def write_outputs(sil, strokes, fills, info, ground, stem, W, H, seed=0):
    rng = np.random.default_rng(seed + 99)
    pts = lambda P: " ".join(f"{p[0]:.1f},{p[1]:.1f}" for p in P)  # noqa: E731
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
    if info.get("credit"):
        parts.append(f"<desc>{html.escape(info['credit'])}</desc>")
    parts.append(f'<defs><clipPath id="b"><polygon points="{pts(sil)}"/></clipPath></defs>')
    parts.append(f'<rect width="{W}" height="{H}" fill="{ground["hex"]}"/>')
    parts.append(f'<g clip-path="url(#b)"><rect width="{W}" height="{H}" fill="{fills[0]}"/>')
    streaks = []
    for P, f in zip(strokes, fills[1:]):
        parts.append(f'<polygon points="{pts(P)}" fill="{f}"/>')
        k = len(P) // 2
        top, bot = P[:k], P[k:][::-1]
        for s in rng.uniform(0.2, 0.8, 2):  # impasto ridges: light and dark tints of the same paint
            line = (top * (1 - s) + bot * s)[2:-2]
            col = _tint(f, 0.35) if rng.random() < 0.6 else _tint(f, -0.18)
            streaks.append((line, col))
            parts.append(f'<polyline points="{pts(line)}" fill="none" stroke="{col}" stroke-width="2.2" '
                         'stroke-linecap="round" opacity=".55"/>')
    parts.append("</g></svg>")
    open(stem + ".svg", "w").write("\n".join(parts))
    s = 2
    im = Image.new("RGB", (W * s, H * s), ground["hex"])
    body = Image.new("RGB", (W * s, H * s), fills[0])
    d = ImageDraw.Draw(body)
    for P, f in zip(strokes, fills[1:]):
        d.polygon([tuple(p) for p in P * s], fill=f)
    for line, col in streaks:
        d.line([tuple(p) for p in line * s], fill=col, width=4)
    m = Image.new("L", (W * s, H * s), 0)
    ImageDraw.Draw(m).polygon([tuple(p) for p in sil * s], fill=255)
    im.paste(body, (0, 0), m)
    im.resize((W, H), Image.LANCZOS).save(stem + ".png")
    json.dump(info, open(stem + ".json", "w"), indent=1)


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
            p.add_argument("--ground", help="corpus ground name (e.g. lilac, indigo) or any #hex")
            p.add_argument("--series", help="bias paints and areas to one series, e.g. Apricity")
            p.add_argument("--n", type=int, help="paints in the figure (incl. white)")
        if name == "palette":
            p.add_argument("--png")
        if name == "compose":
            p.add_argument("--out", required=True, help="output stem (.svg .png .json)")
            p.add_argument("--size", default="900x1200")
            p.add_argument("--iters", type=int, default=20000)
    a = ap.parse_args()
    M = Model(a.data)
    if a.cmd == "neighbors":
        c = M.find(a.color)
        row = []
        for b in range(M.K):
            if b == c or M.share[c, b] <= 0:
                continue
            x, y = min(b, c), max(b, c)
            row.append(dict(hex=M.C[b]["hex"], name=M.C[b]["name"], p_neighbour=round(float(M.trans[c, b]), 3),
                            lift=round(float(M.lift[c, b]), 2), cooccur_lift=round(float(M.co[c, b]), 2),
                            tag="signature" if (x, y) in M.sig else "avoid-touching" if (x, y) in M.avoid else ""))
        row.sort(key=lambda r: -r["p_neighbour"])
        print(json.dumps(dict(paint=M.C[c]["name"], hex=M.C[c]["hex"], outline_lift=M.C[c].get("edge_lift"),
                              neighbours=row[:a.top], most_overweighted=sorted(row, key=lambda r: -r["lift"])[:5],
                              credit=M.credit), indent=1))
        return
    rng = np.random.default_rng(a.seed)
    g = M.ground(a.ground, a.series, rng)
    if a.cmd == "palette":
        pal, tmpl = sample_palette(M, g, n=a.n, series=a.series, seed=a.seed)
        out = dict(ground=dict(name=g["name"], hex=g["hex"]), figure=pal, area_profile_from=tmpl,
                   ground_share="about 30% of the panel (corpus p25-p75: 26-33%)",
                   pairs=pair_notes(M, [c["id"] for c in pal]), credit=M.credit)
        print(json.dumps(out, indent=1))
        if a.png:
            swatch_png(g, pal, a.png)
    else:
        W, H = (int(v) for v in a.size.lower().split("x"))
        sil, strokes, fills, info = compose(M, g, n=a.n, series=a.series, seed=a.seed, W=W, H=H, iters=a.iters)
        write_outputs(sil, strokes, fills, info, g, a.out, W, H, seed=a.seed)
        print(json.dumps({k: info[k] for k in ("ground", "palette", "avoided_pairs_touching", "credit")}, indent=1))


if __name__ == "__main__":
    main()
