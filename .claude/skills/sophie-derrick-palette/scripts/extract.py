#!/usr/bin/env python3
"""Figure/ground colour analysis of painted portraits set on a flat ground colour.

For each panel listed in panels.json:
  1. crop the work out of the photo, split ground (flat backdrop) from figure (painted head),
     see segment.py
  2. figure only: CIELAB k-means -> merge near-duplicates (dE2000) -> drop anti-alias clusters
     -> majority filter
Across the corpus:
  3. pool every panel's figure clusters and agglomerate into one paint palette (dE2000)
  4. figure adjacency: boundary pixel-pairs between paints, area-null expectation, placement lift
     with bootstrap intervals, co-occurrence lift, triads (same method as a flat-colour study)
  5. silhouette: which paints sit on the figure's outline, against the ground (edge lift)
  6. ground <-> figure: distance from the ground colour to the figure's paints, echo share,
     hue relation; each tested against the same panels with their grounds shuffled
  7. composition: ground share, paints per figure, white share, largest daub, chroma contrast

  python extract.py --images DIR --panels panels.json --out OUTDIR \
      --artist "Name" --artist-url URL --source-url URL [--report] [--debug]

panels.json: [{"id", "file", "box": [x0,y0,x1,y1], "title", "series", "ground": "name",
               "cutout": bool, "mask_black": bool, "tol": float, "split": bool}, ...]
Dependencies: numpy, Pillow.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorlib import (box_sum, delta_e2000, hex_of, hue_diff, kmeans, lab_to_lch,  # noqa: E402
                      lab_to_srgb, mode_filter, srgb_to_lab)
from segment import load_panel, segment  # noqa: E402


# ---------------------------------------------------------------- naming
def auto_name(L, C, h):
    """Rough descriptive name from LCh(ab). Curate by hand (names.json) for a published guide."""
    if C < 9:
        if L > 80 and C >= 4:
            return "bone" if (h < 110 or h > 330) else "pale grey"
        return ("white" if L > 92 else "pale grey" if L > 78 else "grey" if L > 52
                else "charcoal" if L > 25 else "black")
    fam = [(15, "raspberry", "pink", "maroon"), (38, "crimson", "salmon", "oxblood"),
           (55, "vermilion", "peach", "rust"), (68, "orange", "apricot", "rust"),
           (80, "amber", "sand", "brown"), (88, "golden yellow", "sand", "ochre-brown"),
           (100, "yellow", "cream", "olive"), (128, "chartreuse", "pale lime", "olive green"),
           (165, "green", "mint", "forest green"), (205, "teal", "aqua", "deep teal"),
           (245, "cerulean", "sky blue", "petrol"), (295, "blue", "periwinkle", "navy"),
           (330, "violet", "lilac", "aubergine"), (350, "magenta", "orchid", "plum"),
           (361, "raspberry", "pink", "maroon")]
    for lim, mid, light, dark in fam:
        if h < lim:
            base = dark if L < 32 else light if (L >= 68 and C < 45) else (
                "ochre" if (70 <= h < 100 and L < 62) else mid)
            break
    if C < 20 and base not in ("cream", "sand", "bone"):
        base = "dusty " + base
    return base


def family_of(L, C, h):
    if C < 10:
        return "neutral"
    for lim, fam in ((15, "red-pink"), (55, "red-pink"), (80, "orange-earth"), (110, "yellow"),
                     (165, "green"), (225, "teal-aqua"), (295, "blue"), (350, "violet-magenta"),
                     (361, "red-pink")):
        if h < lim:
            return fam


# ---------------------------------------------------------------- per panel
def analyse_panel(images, p, max_side, k, local_merge, min_area, edge_drop, seed=0, remnant_de=10.0):
    rgb = load_panel(images, p, max_side)
    seg = segment(rgb, p.get("cutout", False), p.get("mask_black", False), p.get("tol"))
    ground, ignore = seg["ground"], seg["ignore"]
    H, W, _ = rgb.shape
    lab = srgb_to_lab(rgb)
    fig = ~ground & ~ignore
    X = lab[fig]
    rng = np.random.default_rng(seed)
    C, _ = kmeans(X[rng.choice(len(X), size=min(len(X), 40000), replace=False)], k, seed=seed)

    def assign(C):
        return ((X[:, None, :] - C[None]) ** 2).sum(-1).argmin(1)

    lv = assign(C)
    while True:  # merge near-identical clusters
        areas = np.bincount(lv, minlength=len(C)).astype(float)
        keep = areas > 0
        C, areas = C[keep], areas[keep]
        lv = assign(C)
        D = delta_e2000(C[:, None], C[None])
        np.fill_diagonal(D, np.inf)
        i, j = np.unravel_index(D.argmin(), D.shape)
        if D[i, j] >= local_merge:
            break
        C[i] = (C[i] * areas[i] + C[j] * areas[j]) / (areas[i] + areas[j])
        C = np.delete(C, j, axis=0)
        lv = assign(C)
    for _ in range(4):  # drop tiny clusters and anti-alias clusters that live on edges
        L = np.full((H, W), -1)
        L[fig] = lv
        n = len(C)
        same = np.ones((H, W), bool)
        for dy, dx in ((0, 1), (1, 0)):
            a, b = L[: H - dy, : W - dx], L[dy:, dx:]
            diff = (a != b) & (a >= 0) & (b >= 0)
            same[: H - dy, : W - dx] &= ~diff
            same[dy:, dx:] &= ~diff
        areas = np.bincount(lv, minlength=n) / len(lv)
        efrac = np.array([(~same)[L == c].mean() if (L == c).any() else 1 for c in range(n)])
        drop = (areas < min_area) | ((areas < 0.03) & (efrac > edge_drop))
        if not drop.any() or drop.all():
            break
        C = C[~drop]
        lv = assign(C)
        for c in range(len(C)):
            m = lv == c
            if m.any():
                C[c] = X[m].mean(0)
        lv = assign(C)
    L = np.full((H, W), -1)
    L[fig] = lv
    L = mode_filter(L, len(C), r=2)
    L[~fig] = -1
    areas = np.array([(L == c).sum() for c in range(len(C))], float)
    for c in range(len(C)):
        if areas[c]:
            C[c] = lab[L == c].mean(0)
    areas /= max(areas.sum(), 1)
    gl = np.median(lab[ground], 0) if ground.sum() > 50 else seg["ground_seed_lab"]
    # ground remnants: clusters that match the ground colour and hug the ground region are
    # unsegmented backdrop (lighting drift, reflections), not paint. Echo paint inside the head stays.
    if ground.sum() > 50 and not p.get("cutout"):
        near = box_sum(ground.astype(float), 10) > 0
        moved = False
        for c in range(len(C)):
            m = L == c
            if m.sum() and delta_e2000(C[c], gl) < remnant_de and near[m].mean() > 0.5:
                ground |= m
                L[m] = -1
                moved = True
        if moved:
            keep = [c for c in range(len(C)) if (L == c).any()]
            remap = np.full(len(C), -1)
            remap[keep] = np.arange(len(keep))
            L = np.where(L >= 0, remap[np.clip(L, 0, None)], -1)
            C = C[keep]
            areas = np.array([(L == c).sum() for c in range(len(C))], float)
            areas /= max(areas.sum(), 1)
    valid = (~ignore).sum()
    return dict(lab=C, area=areas, labels=L, ground=ground, ignore=ignore, ground_lab=gl,
                ground_share=float(ground.sum() / max(valid, 1)), rgb=rgb, tol=seg["tol"])


# ---------------------------------------------------------------- corpus helpers
def agglomerate(labs, weights, thresh):
    labs, w = labs.astype(float).copy(), weights.astype(float).copy()
    alive = np.ones(len(labs), bool)
    D = delta_e2000(labs[:, None], labs[None])
    np.fill_diagonal(D, np.inf)
    while True:
        Dm = np.where(alive[:, None] & alive[None], D, np.inf)
        i, j = np.unravel_index(Dm.argmin(), Dm.shape)
        if Dm[i, j] >= thresh:
            break
        labs[i] = (labs[i] * w[i] + labs[j] * w[j]) / (w[i] + w[j])
        w[i] += w[j]
        alive[j] = False
        d = delta_e2000(labs[i][None], labs)
        D[i, :] = D[:, i] = d
        D[i, i] = np.inf
    return labs[alive], w[alive]


def refine(labs_local, w_local, G, iters=8):
    for _ in range(iters):
        a = delta_e2000(labs_local[:, None], G[None]).argmin(1)
        G = np.array([(labs_local[a == g] * w_local[a == g, None]).sum(0) / w_local[a == g].sum()
                      for g in range(len(G)) if (a == g).any()])
    D = delta_e2000(labs_local[:, None], G[None])
    return G, D.argmin(1), D.min(1)


def pair_counts(G, K, d):
    codes = []
    for a, b in ((G[:, :-d], G[:, d:]), (G[:-d], G[d:])):
        m = (a >= 0) & (b >= 0) & (a != b)
        codes.append(np.minimum(a[m], b[m]) * K + np.maximum(a[m], b[m]))
    c = np.bincount(np.concatenate(codes), minlength=K * K).reshape(K, K).astype(float)
    return c + c.T


def junction_counts(G, d):
    q = np.stack([G[:-d, :-d], G[:-d, d:], G[d:, :-d], G[d:, d:]], -1).reshape(-1, 4)
    q = q[(q >= 0).all(1)]
    s = np.sort(q, 1)
    nu = 1 + (s[:, 1] != s[:, 0]) + (s[:, 2] != s[:, 1]) + (s[:, 3] != s[:, 2])
    out = defaultdict(int)
    for row in s[nu == 3]:
        out[tuple(sorted(set(row.tolist())))] += 1
    return out


def region_count(G, min_frac=0.002, side=160):
    H, W = G.shape
    s = max(1, int(max(H, W) / side))
    g = G[::s, ::s]
    h, w = g.shape
    lab = np.arange(h * w).reshape(h, w).astype(np.int64)
    big = h * w + 1
    lab[g < 0] = big
    for _ in range(h + w):
        prev = lab
        nb = lab.copy()
        for sa, sb in (((slice(1, None), slice(None)), (slice(None, -1), slice(None))),
                       ((slice(None, -1), slice(None)), (slice(1, None), slice(None))),
                       ((slice(None), slice(1, None)), (slice(None), slice(None, -1))),
                       ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))):
            nb[sa] = np.minimum(nb[sa], np.where(g[sa] == g[sb], lab[sb], big))
        lab = np.where(g >= 0, np.minimum(lab, nb), big)
        if np.array_equal(lab, prev):
            break
    _, counts = np.unique(lab[g >= 0], return_counts=True)
    return int((counts >= min_frac * (g >= 0).sum()).sum())


def wquantile(x, w, qs):
    x, w = np.asarray(x, float), np.asarray(w, float)
    o = np.argsort(x)
    cw = np.cumsum(w[o]) / w.sum()
    return [round(float(np.interp(q, cw, x[o])), 2) for q in qs]


def bucket_share(x, w, edges, labels):
    x, w = np.asarray(x, float), np.asarray(w, float)
    return {lab: round(float(w[(x >= lo) & (x < hi)].sum() / w.sum()), 4) if w.sum() else 0.0
            for lo, hi, lab in zip(edges[:-1], edges[1:], labels)}


def is_warm(h, C):
    return (C >= 12) & ((h < 105) | (h >= 330))


def make_credit(a):
    if not a.artist:
        return None
    where = a.source_url or a.artist_url or "the artist's published images"
    return dict(artist=a.artist, artist_url=a.artist_url, source_url=a.source_url,
                copyright=f"Artworks © {a.artist}",
                statement=a.credit or (f"Colour data derived from photographs of {a.artist}'s work published "
                                       f"at {where}. Independent study; not affiliated with or endorsed by "
                                       "the artist. No artwork images are included."))


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--panels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-side", type=int, default=480)
    ap.add_argument("--k", type=int, default=16)
    ap.add_argument("--local-merge", type=float, default=6.0)
    ap.add_argument("--merge-de", type=float, default=10.0)
    ap.add_argument("--min-area", type=float, default=0.004)
    ap.add_argument("--edge-drop", type=float, default=0.55)
    ap.add_argument("--offset", type=int, default=3)
    ap.add_argument("--edge-px", type=int, default=5, help="silhouette band width in px")
    ap.add_argument("--remnant-de", type=float, default=10.0,
                    help="figure clusters this close to the ground and hugging it are moved to the ground")
    ap.add_argument("--min-support", type=int, default=3)
    ap.add_argument("--bootstrap", type=int, default=300)
    ap.add_argument("--artist")
    ap.add_argument("--artist-url")
    ap.add_argument("--source-url")
    ap.add_argument("--credit")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    panels = json.load(open(a.panels))
    rng = np.random.default_rng(7)

    per = []
    for i, p in enumerate(panels):
        r = analyse_panel(a.images, p, a.max_side, a.k, a.local_merge, a.min_area, a.edge_drop, seed=i,
                          remnant_de=a.remnant_de)
        r["meta"] = p
        per.append(r)
        print(f"[{i + 1}/{len(panels)}] {p['id']:24s} paints={len(r['lab']):2d} ground={r['ground_share']:.2f}",
              file=sys.stderr)
    N = len(per)

    # ---- global figure palette (each panel weighs 1)
    labs_local = np.concatenate([r["lab"] for r in per])
    w_local = np.concatenate([r["area"] for r in per])
    G, _ = agglomerate(labs_local, w_local, a.merge_de)
    G, assign_local, dist_local = refine(labs_local, w_local, G)
    K = len(G)
    area = np.zeros((N, K))
    off = 0
    for i, r in enumerate(per):
        n = len(r["lab"])
        gm = assign_local[off:off + n]
        r["G"] = np.where(r["labels"] >= 0, gm[np.clip(r["labels"], 0, None)], -1)
        for c in range(n):
            area[i, gm[c]] += r["area"][c]
        off += n
    rgb = lab_to_srgb(G)
    lch = lab_to_lch(G)
    hexes = [hex_of(c) for c in rgb]

    # ---- figure adjacency
    A, E = np.zeros((K, K)), np.zeros((K, K))
    NA, NC = np.zeros((K, K), int), np.zeros((K, K), int)
    S_st, E_st = np.zeros((N, K, K), np.float32), np.zeros((N, K, K), np.float32)
    tri, tri_n = defaultdict(float), defaultdict(int)
    for i, r in enumerate(per):
        cnt = pair_counts(r["G"], K, a.offset)
        tot = np.triu(cnt, 1).sum()
        if tot == 0:
            continue
        S = cnt / tot
        e = np.outer(area[i], area[i])
        np.fill_diagonal(e, 0)
        e /= np.triu(e, 1).sum()
        A += S
        E += e
        S_st[i], E_st[i] = S, e
        NA += (S >= 0.01).astype(int)
        pres = area[i] >= 0.005
        NC += np.outer(pres, pres).astype(int)
        jc = junction_counts(r["G"], a.offset)
        jt = sum(jc.values()) or 1
        for t_, v in jc.items():
            tri[t_] += v / jt
            tri_n[t_] += int(v / jt >= 0.01)
        r["regions"] = region_count(r["G"])
    np.fill_diagonal(NC, 0)
    alpha = 0.02
    lift = (A + alpha) / (E + alpha)
    presm = (area >= 0.01).astype(float)
    pa = presm.mean(0)
    co = presm.T @ presm / N
    co_lift = (co + 0.5 / N) / (np.outer(pa, pa) + 0.5 / N)
    B = a.bootstrap
    lb, cb = np.zeros((B, K, K), np.float32), np.zeros((B, K, K), np.float32)
    for bi in range(B):
        idx = rng.integers(N, size=N)
        lb[bi] = (S_st[idx].sum(0) + alpha) / (E_st[idx].sum(0) + alpha)
        pb = presm[idx]
        pab = pb.mean(0)
        cb[bi] = (pb.T @ pb / N + 0.5 / N) / (np.outer(pab, pab) + 0.5 / N)
    lift_lo, lift_hi = np.quantile(lb, 0.05, 0), np.quantile(lb, 0.95, 0)
    co_lo, co_hi = np.quantile(cb, 0.05, 0), np.quantile(cb, 0.95, 0)
    del lb, cb
    rs = A.sum(1, keepdims=True)
    trans = np.divide(A, rs, out=np.zeros_like(A), where=rs > 0)
    share = A / np.triu(A, 1).sum()

    # ---- silhouette: paints on the outline against the ground
    split_ok = [i for i, r in enumerate(per) if r["meta"].get("split", True) and not r["meta"].get("cutout")]
    edge_area = np.zeros((N, K))
    for i in split_ok:
        r = per[i]
        near = box_sum(r["ground"].astype(float), a.edge_px) > 0
        ring = box_sum(r["ground"].astype(float), 1) > 0
        band = near & ~ring & (r["G"] >= 0)
        if band.sum() < 30:
            continue
        edge_area[i] = np.bincount(r["G"][band], minlength=K) / band.sum()
    ok = [i for i in split_ok if edge_area[i].sum() > 0]
    fig_mean = area[ok].mean(0) if ok else np.zeros(K)
    edge_mean = edge_area[ok].mean(0) if ok else np.zeros(K)
    edge_lift = (edge_mean + 0.005) / (fig_mean + 0.005)
    eb = np.zeros((B, K))
    for bi in range(B):
        idx = rng.choice(ok, size=len(ok))
        eb[bi] = (edge_area[idx].mean(0) + 0.005) / (area[idx].mean(0) + 0.005)
    e_lo, e_hi = np.quantile(eb, 0.05, 0), np.quantile(eb, 0.95, 0)

    # ---- colours
    present = area >= 0.005
    series_of = [r["meta"].get("series", "") for r in per]
    colors = []
    for g in range(K):
        mem = assign_local == g
        pv = area[:, g][present[:, g]]
        by_series = defaultdict(list)
        for i, s in enumerate(series_of):
            by_series[s].append(area[i, g])
        colors.append(dict(
            id=g, hex=hexes[g], rgb=[int(v) for v in rgb[g]], lab=[round(float(v), 2) for v in G[g]],
            lch=[round(float(v), 2) for v in lch[g]], name=auto_name(*lch[g]), family=family_of(*lch[g]),
            area_share=round(float(area[:, g].mean()), 5), image_count=int(present[:, g].sum()),
            image_frac=round(float(present[:, g].mean()), 4),
            median_area_when_present=round(float(np.median(pv)), 4) if len(pv) else 0.0,
            max_area=round(float(area[:, g].max()), 4),
            spread_de2000=round(float(np.average(dist_local[mem], weights=w_local[mem])) if mem.any() else 0, 2),
            by_series={s: round(float(np.mean(v)), 4) for s, v in sorted(by_series.items())},
            edge_lift=round(float(edge_lift[g]), 3),
            edge_lift_ci90=[round(float(e_lo[g]), 2), round(float(e_hi[g]), 2)],
            largest_in=[per[i]["meta"]["title"] for i in np.argsort(-area[:, g])[:3] if area[i, g] > 0.005]))
    for c in colors:
        m = c["median_area_when_present"]
        c["role"] = "base" if m >= 0.15 else "daub" if m >= 0.04 else "accent"
        if c["image_count"] < max(2, int(0.08 * N)):
            c["role"] += "-rare"

    # ---- grounds
    GL = np.array([r["ground_lab"] for r in per])
    Glch = lab_to_lch(GL)
    grounds = []
    for i, r in enumerate(per):
        if r["meta"].get("cutout"):
            continue
        gi = int(np.argmin(delta_e2000(GL[i][None], G)))
        grounds.append(dict(panel=r["meta"]["id"], title=r["meta"]["title"], series=r["meta"].get("series"),
                            name=r["meta"].get("ground") or auto_name(*Glch[i]),
                            hex=hex_of(lab_to_srgb(GL[i][None])[0]),
                            lab=[round(float(v), 2) for v in GL[i]], lch=[round(float(v), 2) for v in Glch[i]],
                            share=round(r["ground_share"], 3) if i in split_ok else None,
                            nearest_paint=gi,
                            nearest_paint_dE=round(float(delta_e2000(GL[i], G[gi])), 1)))

    # ---- ground <-> figure relation, tested by shuffling grounds between panels
    rel_ids = [i for i, r in enumerate(per) if not r["meta"].get("cutout")]
    chrom_paint = lch[:, 1] >= 15

    def relation(gl_rows, ids):
        out = defaultdict(list)
        for gl, i in zip(gl_rows, ids):
            w = area[i]
            d = delta_e2000(gl[None], G)
            out["mean_dE_ground_to_figure"].append(float((w * d).sum() / w.sum()))
            out["echo_share_dE_lt_12"].append(float(w[d < 12].sum() / w.sum()))
            gC, gh = np.hypot(gl[1], gl[2]), np.degrees(np.arctan2(gl[2], gl[1])) % 360
            if gC >= 12:
                wc = w * chrom_paint
                if wc.sum() > 0:
                    dh = hue_diff(gh, lch[:, 2])
                    out["same_hue_lt30_share"].append(float(wc[dh < 30].sum() / wc.sum()))
                    out["opposite_hue_gt120_share"].append(float(wc[dh > 120].sum() / wc.sum()))
            fL = (w * G[:, 0]).sum() / w.sum()
            out["abs_lightness_gap"].append(float(abs(fL - gl[0])))
        return {k: float(np.mean(v)) for k, v in out.items()}

    real_rel = relation(GL[rel_ids], rel_ids)
    null_rel = defaultdict(list)
    for _ in range(2000):
        perm = rng.permutation(rel_ids)
        for k_, v in relation(GL[perm], rel_ids).items():
            null_rel[k_].append(v)
    ground_relation = {"note": ("real panels vs 2000 shuffles that give each figure another panel's ground; "
                                "pct_of_null = share of shuffles below the real value "
                                "(near 0 or 1 = a deliberate ground/figure choice)")}
    for k_, v in real_rel.items():
        nv = np.array(null_rel[k_])
        ground_relation[k_] = dict(real=round(v, 3), null_median=round(float(np.median(nv)), 3),
                                   null_p05=round(float(np.quantile(nv, 0.05)), 3),
                                   null_p95=round(float(np.quantile(nv, 0.95)), 3),
                                   pct_of_null=round(float((nv < v).mean()), 3))
    # silhouette contrast: ground vs outline paints, compared with ground vs whole figure
    sil = []
    for i in ok:
        d = delta_e2000(GL[i][None], G)
        sil.append(((edge_area[i] * d).sum(), (area[i] * d).sum()))
    if sil:
        sil = np.array(sil)
        ground_relation["silhouette_dE"] = dict(
            outline_mean=round(float(sil[:, 0].mean()), 1), figure_mean=round(float(sil[:, 1].mean()), 1),
            panels_outline_higher=int((sil[:, 0] > sil[:, 1]).sum()), panels=len(sil))

    # ---- pair tables
    def pair_row(x, y):
        return dict(a=int(x), b=int(y), hex=[hexes[x], hexes[y]],
                    names=[colors[x]["name"], colors[y]["name"]],
                    share=round(float(share[x, y]), 5), lift=round(float(lift[x, y]), 3),
                    lift_ci90=[round(float(lift_lo[x, y]), 2), round(float(lift_hi[x, y]), 2)],
                    cooccur_lift=round(float(co_lift[x, y]), 3),
                    cooccur_ci90=[round(float(co_lo[x, y]), 2), round(float(co_hi[x, y]), 2)],
                    images_adjacent=int(NA[x, y]), images_cooccur=int(NC[x, y]),
                    adjacency_rate=round(float(NA[x, y] / NC[x, y]), 3) if NC[x, y] else None,
                    dE2000=round(float(delta_e2000(G[x], G[y])), 1), dL=round(float(abs(G[x, 0] - G[y, 0])), 1),
                    dHue=round(float(hue_diff(lch[x, 2], lch[y, 2])), 1))

    iu = [(x, y) for x in range(K) for y in range(x + 1, K)]
    workhorse = [pair_row(*p) for p in sorted(iu, key=lambda p: -share[p])[:40] if share[p] > 0]
    sig = [p for p in iu if NA[p] >= a.min_support and lift_lo[p] > 1.0]
    signature = [pair_row(*p) for p in sorted(sig, key=lambda p: -(np.log(lift_lo[p]) * np.sqrt(share[p])))[:40]]
    avoid = [p for p in iu if NC[p] >= max(a.min_support * 2, 6) and lift_hi[p] < 1.0]
    avoided = [pair_row(*p) for p in sorted(avoid, key=lambda p: lift_hi[p])[:25]]
    cop = [p for p in iu if co[p] * N >= a.min_support and co_lo[p] > 1.0]
    go_together = [pair_row(*p) for p in sorted(cop, key=lambda p: -co_lo[p])[:30]]
    apart = [p for p in iu if pa[p[0]] * pa[p[1]] * N >= 3 and co_hi[p] < 1.0]
    kept_apart = [pair_row(*p) for p in sorted(apart, key=lambda p: co_hi[p])[:25]]
    triads = [dict(ids=list(t_), hex=[hexes[c] for c in t_], names=[colors[c]["name"] for c in t_],
                   share=round(v / N, 5), images=tri_n[t_])
              for t_, v in sorted(tri.items(), key=lambda kv: -kv[1])[:30]]

    # ---- contrast between touching paints, observed vs area-null
    pairs = np.array(iu)
    w_obs, w_exp = np.array([A[p] for p in iu]), np.array([E[p] for p in iu])
    dL = np.abs(G[pairs[:, 0], 0] - G[pairs[:, 1], 0])
    dE = delta_e2000(G[pairs[:, 0]], G[pairs[:, 1]])
    chrom = (lch[pairs[:, 0], 1] >= 15) & (lch[pairs[:, 1], 1] >= 15)
    dh = hue_diff(lch[pairs[:, 0], 2], lch[pairs[:, 1], 2])
    warm = is_warm(lch[:, 2], lch[:, 1])
    cool = (lch[:, 1] >= 12) & ~warm
    temp = np.where(warm[pairs[:, 0]] & warm[pairs[:, 1]], 0,
                    np.where(cool[pairs[:, 0]] & cool[pairs[:, 1]], 1,
                             np.where((warm[pairs[:, 0]] & cool[pairs[:, 1]]) |
                                      (cool[pairs[:, 0]] & warm[pairs[:, 1]]), 2, 3)))
    Le, Ll = [0, 8, 20, 40, 101], ["<8 (iso-luminant)", "8-20", "20-40", ">40"]
    He = [0, 15, 45, 100, 150, 181]
    Hl = ["same hue <15", "analogous 15-45", "mid 45-100", "triadic 100-150", "complementary 150-180"]
    tk = ["warm-warm", "cool-cool", "warm-cool", "involves neutral"]
    contrast = dict(
        note="observed = boundary share between touching paints; expected = random placement given areas",
        dE2000_quantiles_obs=wquantile(dE, w_obs, [.1, .25, .5, .75, .9]),
        dE2000_quantiles_exp=wquantile(dE, w_exp, [.1, .25, .5, .75, .9]),
        dL_buckets_obs=bucket_share(dL, w_obs, Le, Ll), dL_buckets_exp=bucket_share(dL, w_exp, Le, Ll),
        hue_buckets_obs=bucket_share(dh[chrom], w_obs[chrom], He, Hl),
        hue_buckets_exp=bucket_share(dh[chrom], w_exp[chrom], He, Hl),
        temperature_obs={k_: round(float(w_obs[temp == i].sum() / w_obs.sum()), 4) for i, k_ in enumerate(tk)},
        temperature_exp={k_: round(float(w_exp[temp == i].sum() / w_exp.sum()), 4) for i, k_ in enumerate(tk)})

    # ---- composition
    q = lambda v: [round(float(x), 3) for x in np.quantile(v, [.1, .25, .5, .75, .9])] if len(v) else []  # noqa
    white = (G[:, 0] >= 85) & (lch[:, 1] < 10)
    topf = np.sort(area, 1)[:, ::-1]
    figC = np.array([(area[i] * lch[:, 1]).sum() for i in range(N)])
    figL = np.array([(area[i] * G[:, 0]).sum() for i in range(N)])
    gidx = [i for i in rel_ids]
    composition = dict(
        quantiles="p10,p25,p50,p75,p90",
        ground_share=q([per[i]["ground_share"] for i in split_ok]),
        paints_ge_1pct_of_figure=q((area >= 0.01).sum(1)),
        white_share_of_figure=q(area[:, white].sum(1)),
        largest_paint_share=q(topf[:, 0]), top3_share=q(topf[:, :3].sum(1)),
        regions=q([r.get("regions", 0) for r in per]),
        figure_mean_chroma=q(figC), figure_mean_lightness=q(figL),
        ground_chroma=q(Glch[gidx, 1]), ground_lightness=q(Glch[gidx, 0]),
        ground_darker_than_figure=int(sum(GL[i, 0] < figL[i] for i in gidx)), ground_panels=len(gidx))

    # ---- series palettes
    series = {}
    for s in sorted(set(series_of)):
        ids = [i for i, x in enumerate(series_of) if x == s]
        m = area[ids].mean(0)
        top = [int(g) for g in np.argsort(-m) if m[g] >= 0.02][:10]
        series[s] = dict(panels=[per[i]["meta"]["id"] for i in ids],
                         grounds=[g["name"] for g in grounds if g["series"] == s],
                         ground_hex=[g["hex"] for g in grounds if g["series"] == s],
                         paints=[dict(id=g, hex=hexes[g], area=round(float(m[g]), 4)) for g in top],
                         mean_chroma=round(float(figC[ids].mean()), 1))

    per_panel = []
    for i, r in enumerate(per):
        o = np.argsort(-area[i])
        per_panel.append(dict(**r["meta"], ground_hex=hex_of(lab_to_srgb(GL[i][None])[0]),
                              ground_share=round(r["ground_share"], 3), seg_tol=round(r["tol"], 1),
                              regions=int(r.get("regions", 0)),
                              colours=[dict(id=int(g), hex=hexes[g], area=round(float(area[i, g]), 4))
                                       for g in o if area[i, g] >= 0.005],
                              outline=[dict(id=int(g), hex=hexes[g], share=round(float(edge_area[i, g]), 4))
                                       for g in np.argsort(-edge_area[i]) if edge_area[i, g] >= 0.03]))

    credit = make_credit(a)
    params = {k_: getattr(a, k_) for k_ in ("max_side", "k", "local_merge", "merge_de", "min_area",
                                            "edge_drop", "offset", "edge_px", "min_support")}
    palette = dict(n_panels=N, n_split=len(ok), params=params, colors=colors, grounds=grounds,
                   composition=composition, series=series,
                   order_by_area=sorted(range(K), key=lambda g: -colors[g]["area_share"]))
    adjacency = dict(
        hex=hexes, note=("figure paints only. boundary_share sums to 1 over the upper triangle; placement_lift = "
                         "observed / area-null; transition[a][b] = P(neighbour b | paint a)"),
        boundary_share=np.round(share, 6).tolist(), placement_lift=np.round(lift, 4).tolist(),
        images_adjacent=NA.tolist(), images_cooccur=NC.tolist(), transition=np.round(trans, 5).tolist(),
        cooccur_lift=np.round(co_lift, 4).tolist(),
        workhorse_pairs=workhorse, signature_pairs=signature, avoided_pairs=avoided,
        go_together=go_together, kept_apart=kept_apart, triads=triads, contrast=contrast,
        ground_relation=ground_relation)
    if credit:
        palette = {"credit": credit, **palette}
        adjacency = {"credit": credit, **adjacency}
        per_panel = {"credit": credit, "panels": per_panel}
    json.dump(palette, open(os.path.join(a.out, "palette.json"), "w"), indent=1)
    json.dump(adjacency, open(os.path.join(a.out, "adjacency.json"), "w"))
    json.dump(per_panel, open(os.path.join(a.out, "per_panel.json"), "w"), indent=1)

    if a.debug:  # quantised previews; for checking only, never publish (they reproduce the work)
        from PIL import Image
        dd = os.path.join(a.out, "debug")
        os.makedirs(dd, exist_ok=True)
        for i, r in enumerate(per):
            qi = np.where(r["G"][..., None] >= 0, rgb[np.clip(r["G"], 0, None)], 255).astype(np.uint8)
            qi[r["ground"]] = lab_to_srgb(GL[i][None])[0]
            Image.fromarray(np.concatenate([r["rgb"], qi], 1)).save(os.path.join(dd, f"{i:02d}.png"))
    if a.report:
        from render_report import render
        render(a.out)
    print(f"paints: {K}  panels: {N}  split: {len(ok)} -> {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
