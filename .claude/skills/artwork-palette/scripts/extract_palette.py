#!/usr/bin/env python3
"""Extract a palette + color-adjacency model from a set of artwork images.

Pipeline (per image)
  1. downsample, auto-crop a light neutral wall/mat if the artwork was photographed on one
  2. CIELAB k-means -> merge near-duplicates (dE2000) -> drop anti-alias clusters
     (small clusters that live almost entirely on region edges)
  3. majority-filter the label map so 1-2px transition bands don't create fake neighbours
Pipeline (corpus)
  4. pool every image's clusters, agglomerate by dE2000 into a global palette
  5. per image, count boundary pixel-pairs between global colours (offset d px),
     3-colour junctions, and the area-only null expectation
  6. aggregate: boundary share, placement lift (observed / area-null), support counts,
     Markov transition P(neighbour | colour), contrast statistics, composition stats

Usage
  python extract_palette.py --images DIR --out OUTDIR [--meta meta.json]
         [--groups core] [--merge-de 10] [--max-side 480] [--report]

meta.json (optional): [{"file": "00.jpg", "title": "...", "year": 2020, "group": "core"}, ...]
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
from colorlib import (box_sum, delta_e2000, detect_mat, hex_of, hue_diff, kmeans,  # noqa: E402
                      lab_to_lch, lab_to_srgb, load_rgb, mode_filter, srgb_to_lab)

IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp")


# ---------------------------------------------------------------- naming
def auto_name(L: float, C: float, h: float) -> str:
    """Rough descriptive name from LCh(ab). Curate by hand for a published guide."""
    if C < 9:
        if L > 80 and C >= 4:
            return "bone" if (h < 110 or h > 330) else "pale grey"
        return ("white" if L > 92 else "pale grey" if L > 78 else "grey" if L > 52
                else "charcoal" if L > 25 else "black")
    # (hue upper bound, saturated-mid, pastel-light, dark)
    fam = [(15, "raspberry", "pink", "maroon"), (38, "crimson", "salmon", "oxblood"),
           (55, "vermilion", "peach", "rust"), (68, "orange", "apricot", "rust"),
           (80, "amber", "sand", "brown"),
           (88, "golden yellow", "sand", "ochre-brown"), (100, "yellow", "cream", "olive"),
           (128, "chartreuse", "pale lime", "olive green"), (165, "green", "mint", "forest green"),
           (205, "teal", "aqua", "deep teal"), (245, "cerulean", "sky blue", "petrol"),
           (295, "blue", "periwinkle", "navy"), (330, "violet", "lilac", "aubergine"),
           (350, "magenta", "orchid", "plum"), (361, "raspberry", "pink", "maroon")]
    for lim, mid, light, dark in fam:
        if h < lim:
            if L < 32:
                base = dark
            elif L >= 68 and C < 45:
                base = light
            elif 70 <= h < 100 and L < 62:
                base = "ochre"
            else:
                base = mid
            break
    if C < 20 and base not in ("cream", "sand", "bone"):
        base = "dusty " + base
    return base


def family_of(L: float, C: float, h: float) -> str:
    if C < 10:
        return "neutral"
    for lim, fam in ((15, "red-pink"), (55, "red-pink"), (80, "orange-earth"), (110, "yellow"),
                     (165, "green"), (225, "teal-aqua"), (295, "blue"), (350, "violet-magenta"),
                     (361, "red-pink")):
        if h < lim:
            return fam


# ---------------------------------------------------------------- per image
def analyse_image(path, max_side, k, local_merge, min_area, edge_frac_drop, seed=0):
    rgb = load_rgb(path, max_side)
    box, ignore = detect_mat(rgb)
    if box is not None:
        y0, y1, x0, x1 = box
        rgb, ignore = rgb[y0:y1, x0:x1], ignore[y0:y1, x0:x1]
    H, W, _ = rgb.shape
    lab = srgb_to_lab(rgb)
    valid = ~ignore
    X = lab[valid]
    rng = np.random.default_rng(seed)
    fit = X[rng.choice(len(X), size=min(len(X), 40000), replace=False)]
    C, _ = kmeans(fit, k, seed=seed)

    def assign(C):
        D = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        return D.argmin(1)

    lab_v = assign(C)
    # --- merge near-identical clusters (dE2000 < local_merge)
    while True:
        areas = np.bincount(lab_v, minlength=len(C)).astype(float)
        keep = areas > 0
        C, areas = C[keep], areas[keep]
        lab_v = assign(C)
        D = delta_e2000(C[:, None], C[None])
        np.fill_diagonal(D, np.inf)
        i, j = np.unravel_index(D.argmin(), D.shape)
        if D[i, j] >= local_merge:
            break
        C[i] = (C[i] * areas[i] + C[j] * areas[j]) / (areas[i] + areas[j])
        C = np.delete(C, j, axis=0)
        lab_v = assign(C)
    # --- drop tiny clusters and anti-alias clusters (mostly on edges)
    for _ in range(4):
        L = np.full((H, W), -1)
        L[valid] = lab_v
        n = len(C)
        same = np.ones((H, W), bool)
        for dy, dx in ((0, 1), (1, 0)):
            a = L[: H - dy, : W - dx]
            b = L[dy:, dx:]
            diff = (a != b) & (a >= 0) & (b >= 0)
            same[: H - dy, : W - dx] &= ~diff
            same[dy:, dx:] &= ~diff
        edge = ~same
        areas = np.bincount(lab_v, minlength=n) / len(lab_v)
        efrac = np.array([edge[L == c].mean() if (L == c).any() else 1 for c in range(n)])
        drop = (areas < min_area) | ((areas < 0.03) & (efrac > edge_frac_drop))
        if not drop.any() or drop.all():
            break
        C = C[~drop]
        lab_v = assign(C)
        # one Lloyd refinement
        for c in range(len(C)):
            m = lab_v == c
            if m.any():
                C[c] = X[m].mean(0)
        lab_v = assign(C)
    L = np.full((H, W), -1)
    L[valid] = lab_v
    L = mode_filter(L, len(C), r=2)
    # recompute centroids on filtered map
    areas = np.array([(L == c).sum() for c in range(len(C))], float)
    for c in range(len(C)):
        m = L == c
        if m.any():
            C[c] = lab[m].mean(0)
    areas /= max(areas.sum(), 1)
    return dict(lab=C, area=areas, labels=L, cropped=box is not None, shape=(H, W), rgb=rgb)


# ---------------------------------------------------------------- global palette
def agglomerate(labs, weights, thresh):
    labs = labs.astype(float).copy()
    w = weights.astype(float).copy()
    members = [[i] for i in range(len(labs))]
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
        members[i] += members[j]
        alive[j] = False
        d = delta_e2000(labs[i][None], labs)
        D[i, :] = d
        D[:, i] = d
        D[i, i] = np.inf
    return labs[alive], w[alive]


def refine(labs_local, w_local, G, iters=8):
    for _ in range(iters):
        D = delta_e2000(labs_local[:, None], G[None])
        a = D.argmin(1)
        newG = []
        for g in range(len(G)):
            m = a == g
            if m.any():
                newG.append((labs_local[m] * w_local[m, None]).sum(0) / w_local[m].sum())
        G = np.array(newG)
    D = delta_e2000(labs_local[:, None], G[None])
    return G, D.argmin(1), D.min(1)


# ---------------------------------------------------------------- adjacency
def pair_counts(G, K, d):
    codes = []
    for a, b in ((G[:, :-d], G[:, d:]), (G[:-d], G[d:])):
        m = (a >= 0) & (b >= 0) & (a != b)
        lo, hi = np.minimum(a[m], b[m]), np.maximum(a[m], b[m])
        codes.append(lo * K + hi)
    c = np.bincount(np.concatenate(codes), minlength=K * K).reshape(K, K).astype(float)
    return c + c.T  # symmetric


def junction_counts(G, d):
    q = np.stack([G[:-d, :-d], G[:-d, d:], G[d:, :-d], G[d:, d:]], -1).reshape(-1, 4)
    q = q[(q >= 0).all(1)]
    s = np.sort(q, 1)
    nuniq = 1 + (s[:, 1] != s[:, 0]) + (s[:, 2] != s[:, 1]) + (s[:, 3] != s[:, 2])
    s = s[nuniq == 3]
    out = defaultdict(int)
    for row in s:
        u = tuple(sorted(set(row.tolist())))
        out[u] += 1
    return out


def region_count(G, min_frac=0.002, side=160):
    """Connected regions (4-neighbour) per label on a downsampled map; numpy label-propagation."""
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
        for sl_a, sl_b in (((slice(1, None), slice(None)), (slice(None, -1), slice(None))),
                           ((slice(None, -1), slice(None)), (slice(1, None), slice(None))),
                           ((slice(None), slice(1, None)), (slice(None), slice(None, -1))),
                           ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))):
            same = g[sl_a] == g[sl_b]
            cand = np.where(same, lab[sl_b], big)
            nb[sl_a] = np.minimum(nb[sl_a], cand)
        lab = np.where(g >= 0, np.minimum(lab, nb), big)
        if np.array_equal(lab, prev):
            break
    ids, counts = np.unique(lab[g >= 0], return_counts=True)
    return int((counts >= min_frac * (g >= 0).sum()).sum())


# ---------------------------------------------------------------- stats helpers
def wquantile(x, w, qs):
    x, w = np.asarray(x, float), np.asarray(w, float)
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w) / w.sum()
    return [float(np.interp(q, cw, x)) for q in qs]


def bucket_share(x, w, edges, labels):
    x, w = np.asarray(x, float), np.asarray(w, float)
    out = {}
    for lo, hi, lab in zip(edges[:-1], edges[1:], labels):
        m = (x >= lo) & (x < hi)
        out[lab] = float(w[m].sum() / w.sum()) if w.sum() else 0.0
    return out


def is_warm(h, C):
    return (C >= 12) & ((h < 105) | (h >= 330))


# ---------------------------------------------------------------- main
def make_credit(a):
    """Credit block carried by every output: who made the work, where the images came from, and that
    this is an independent study. Returns None if no artist was given."""
    if not a.artist:
        return None
    where = a.source_url or a.artist_url or "the artist's published images"
    return dict(
        artist=a.artist, artist_url=a.artist_url, source_url=a.source_url,
        copyright=f"Artworks \u00a9 {a.artist}",
        statement=a.credit or (f"Colour data derived from photographs of {a.artist}'s work published at "
                               f"{where}. Independent study; not affiliated with or endorsed by the artist. "
                               "No artwork images are included."))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--meta", help="JSON list of {file,title,year,group}")
    ap.add_argument("--groups", nargs="*", help="only include these meta groups")
    ap.add_argument("--max-side", type=int, default=480)
    ap.add_argument("--k", type=int, default=14, help="initial clusters per image")
    ap.add_argument("--local-merge", type=float, default=6.0, help="dE2000 merge within an image")
    ap.add_argument("--merge-de", type=float, default=10.0, help="dE2000 merge across corpus")
    ap.add_argument("--min-area", type=float, default=0.003)
    ap.add_argument("--edge-drop", type=float, default=0.55)
    ap.add_argument("--offset", type=int, default=3, help="pixel offset for neighbour pairs")
    ap.add_argument("--min-support", type=int, default=3, help="images needed to list a pair")
    ap.add_argument("--bootstrap", type=int, default=300, help="bootstrap resamples over canvases")
    ap.add_argument("--report", action="store_true", help="also render report.png")
    ap.add_argument("--artist", help="artist's name; written into a credit block in every output")
    ap.add_argument("--artist-url", help="artist's own site")
    ap.add_argument("--source-url", help="page the images were downloaded from")
    ap.add_argument("--credit", help="override the credit statement")
    ap.add_argument("--debug", action="store_true", help="save per-image quantised previews")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    if a.meta:
        meta = json.load(open(a.meta))
    else:
        meta = [{"file": f, "title": os.path.splitext(f)[0]} for f in sorted(os.listdir(a.images))
                if f.lower().endswith(IMG_EXT)]
    if a.groups:
        meta = [m for m in meta if m.get("group") in a.groups]
    if not meta:
        sys.exit("no images")

    per = []
    cache_dir = os.path.join(a.out, ".cache")
    os.makedirs(cache_dir, exist_ok=True)
    sig_p = f"{a.max_side}-{a.k}-{a.local_merge}-{a.min_area}-{a.edge_drop}"
    for i, m in enumerate(meta):
        cp = os.path.join(cache_dir, f"{m['file']}.{sig_p}.npz")
        if os.path.exists(cp) and not a.debug:
            z = np.load(cp)
            r = dict(lab=z["lab"], area=z["area"], labels=z["labels"], cropped=bool(z["cropped"]))
        else:
            r = analyse_image(os.path.join(a.images, m["file"]), a.max_side, a.k, a.local_merge,
                              a.min_area, a.edge_drop, seed=i)
            np.savez_compressed(cp, lab=r["lab"], area=r["area"], labels=r["labels"].astype(np.int16),
                                cropped=r["cropped"])
        r["meta"] = m
        per.append(r)
        print(f"[{i + 1}/{len(meta)}] {m.get('title', m['file'])[:40]:40s} colours={len(r['lab']):2d}"
              f" cropped={r['cropped']}", file=sys.stderr)

    # ---- global palette (each image weighs 1 in total)
    labs_local = np.concatenate([r["lab"] for r in per])
    w_local = np.concatenate([r["area"] for r in per])
    img_of = np.concatenate([[i] * len(r["lab"]) for i, r in enumerate(per)])
    G, _ = agglomerate(labs_local, w_local, a.merge_de)
    G, assign_local, dist_local = refine(labs_local, w_local, G)
    K = len(G)
    N = len(per)

    # per-image global areas + label maps
    area_img = np.zeros((N, K))
    off = 0
    for i, r in enumerate(per):
        n = len(r["lab"])
        gmap = assign_local[off:off + n]
        r["gmap"] = gmap
        Lg = np.where(r["labels"] >= 0, gmap[np.clip(r["labels"], 0, None)], -1)
        r["G"] = Lg
        for c in range(n):
            area_img[i, gmap[c]] += r["area"][c]
        off += n

    # ---- adjacency aggregation
    A = np.zeros((K, K))       # observed boundary share (each image sums to 1)
    E = np.zeros((K, K))       # area-null expectation (each image sums to 1)
    NA = np.zeros((K, K), int)  # images where pair is a real border (>= 1% of that image's border)
    NC = np.zeros((K, K), int)  # images where both colours present (>= 0.5% area)
    tri = defaultdict(float)
    tri_n = defaultdict(int)
    S_stack = np.zeros((N, K, K), np.float32)
    E_stack = np.zeros((N, K, K), np.float32)
    for i, r in enumerate(per):
        cnt = pair_counts(r["G"], K, a.offset)
        tot = np.triu(cnt, 1).sum()
        if tot == 0:
            continue
        S = cnt / tot  # unordered pair (a<b) shares sum to 1 across upper triangle
        A += S
        S_stack[i] = S
        p = area_img[i]
        e = np.outer(p, p)
        np.fill_diagonal(e, 0)
        E += e / np.triu(e, 1).sum()
        E_stack[i] = e / np.triu(e, 1).sum()
        NA += (S >= 0.01).astype(int)
        present = p >= 0.005
        NC += np.outer(present, present).astype(int)
        jc = junction_counts(r["G"], a.offset)
        jt = sum(jc.values())
        for t, v in jc.items():
            tri[t] += v / jt
            if v / jt >= 0.01:
                tri_n[t] += 1
        r["regions"] = region_count(r["G"])
    np.fill_diagonal(NC, 0)

    alpha = 0.02
    lift = (A + alpha) / (E + alpha)
    # ---- co-occurrence (palette selection): do two colours share canvases more than chance?
    pres = (area_img >= 0.01).astype(float)
    pa = pres.mean(0)
    co = (pres.T @ pres) / N
    co_lift = (co + 0.5 / N) / (np.outer(pa, pa) + 0.5 / N)
    # ---- bootstrap over canvases (pair statistics are sparse; report intervals)
    rng = np.random.default_rng(7)
    B = a.bootstrap
    lift_bs = np.zeros((B, K, K), np.float32)
    co_bs = np.zeros((B, K, K), np.float32)
    for bi in range(B):
        idx = rng.integers(N, size=N)
        Ab, Eb = S_stack[idx].sum(0), E_stack[idx].sum(0)
        lift_bs[bi] = (Ab + alpha) / (Eb + alpha)
        pb = pres[idx]
        pab = pb.mean(0)
        co_bs[bi] = ((pb.T @ pb) / N + 0.5 / N) / (np.outer(pab, pab) + 0.5 / N)
    lift_lo, lift_hi = np.quantile(lift_bs, 0.05, 0), np.quantile(lift_bs, 0.95, 0)
    co_lo, co_hi = np.quantile(co_bs, 0.05, 0), np.quantile(co_bs, 0.95, 0)
    del lift_bs, co_bs
    rowsum = A.sum(1, keepdims=True)
    trans = np.divide(A, rowsum, out=np.zeros_like(A), where=rowsum > 0)
    share = A / np.triu(A, 1).sum()  # pair share of all boundary in corpus

    rgb = lab_to_srgb(G)
    lch = lab_to_lch(G)
    hexes = [hex_of(c) for c in rgb]

    # ---- colour table
    present = area_img >= 0.005
    years = [r["meta"].get("year") for r in per]
    colors = []
    for g in range(K):
        mem = assign_local == g
        pres = area_img[:, g][present[:, g]]
        by_year = defaultdict(list)
        for i, y in enumerate(years):
            by_year[str(y)].append(area_img[i, g])
        top_imgs = np.argsort(-area_img[:, g])[:3]
        colors.append(dict(
            id=g, hex=hexes[g], rgb=[int(v) for v in rgb[g]],
            lab=[round(float(v), 2) for v in G[g]],
            lch=[round(float(v), 2) for v in lch[g]],
            name=auto_name(*lch[g]), family=family_of(*lch[g]),
            area_share=round(float(area_img[:, g].mean()), 5),
            image_count=int(present[:, g].sum()),
            image_frac=round(float(present[:, g].mean()), 4),
            median_area_when_present=round(float(np.median(pres)), 4) if len(pres) else 0.0,
            max_area=round(float(area_img[:, g].max()), 4),
            spread_de2000=round(float(np.average(dist_local[mem], weights=w_local[mem]))
                                if mem.any() else 0.0, 2),
            by_year={y: round(float(np.mean(v)), 4) for y, v in sorted(by_year.items())},
            largest_in=[per[i]["meta"].get("title", per[i]["meta"]["file"]) for i in top_imgs
                        if area_img[i, g] > 0.005],
        ))
    for c in colors:
        m = c["median_area_when_present"]
        c["role"] = ("field" if m >= 0.12 else "secondary" if m >= 0.04 else "accent")
        if c["image_count"] < max(2, int(0.04 * N)):
            c["role"] += "-rare"

    # ---- pair tables
    def pair_row(x, y):
        dl = abs(G[x, 0] - G[y, 0])
        return dict(a=int(x), b=int(y), hex=[hexes[x], hexes[y]],
                    names=[colors[x]["name"], colors[y]["name"]],
                    share=round(float(share[x, y]), 5), lift=round(float(lift[x, y]), 3),
                    lift_ci90=[round(float(lift_lo[x, y]), 2), round(float(lift_hi[x, y]), 2)],
                    cooccur_lift=round(float(co_lift[x, y]), 3),
                    cooccur_ci90=[round(float(co_lo[x, y]), 2), round(float(co_hi[x, y]), 2)],
                    images_adjacent=int(NA[x, y]), images_cooccur=int(NC[x, y]),
                    adjacency_rate=round(float(NA[x, y] / NC[x, y]), 3) if NC[x, y] else None,
                    dE2000=round(float(delta_e2000(G[x], G[y])), 1), dL=round(float(dl), 1),
                    dHue=round(float(hue_diff(lch[x, 2], lch[y, 2])), 1))

    iu = [(x, y) for x in range(K) for y in range(x + 1, K)]
    by_share = sorted(iu, key=lambda p: -share[p])
    workhorse = [pair_row(*p) for p in by_share[:40] if share[p] > 0]
    # signature = placed together more than area predicts, and the 90% bootstrap interval clears 1
    sig = [p for p in iu if NA[p] >= a.min_support and lift_lo[p] > 1.0]
    signature = [pair_row(*p) for p in sorted(sig, key=lambda p: -(np.log(lift_lo[p]) * np.sqrt(share[p])))[:40]]
    # avoided = share canvases often but rarely touch; interval entirely below 1
    avoid = [p for p in iu if NC[p] >= max(a.min_support * 2, 6) and lift_hi[p] < 1.0]
    avoided = [pair_row(*p) for p in sorted(avoid, key=lambda p: lift_hi[p])[:25]]
    # palette-selection pairs (same canvas, adjacency irrelevant)
    co_pairs = [p for p in iu if co[p] * N >= a.min_support and co_lo[p] > 1.0]
    go_together = [pair_row(*p) for p in sorted(co_pairs, key=lambda p: -co_lo[p])[:30]]
    apart = [p for p in iu if pa[p[0]] * pa[p[1]] * N >= 3 and co_hi[p] < 1.0]
    kept_apart = [pair_row(*p) for p in sorted(apart, key=lambda p: co_hi[p])[:25]]
    triads = sorted(tri.items(), key=lambda kv: -kv[1])[:30]
    triads = [dict(ids=list(t), hex=[hexes[c] for c in t], names=[colors[c]["name"] for c in t],
                   share=round(v / N, 5), images=tri_n[t]) for t, v in triads]

    # ---- contrast statistics: observed vs area-null
    pairs = np.array(iu)
    w_obs = np.array([A[p] for p in iu])
    w_exp = np.array([E[p] for p in iu])
    dL = np.abs(G[pairs[:, 0], 0] - G[pairs[:, 1], 0])
    dC = np.abs(lch[pairs[:, 0], 1] - lch[pairs[:, 1], 1])
    dE = delta_e2000(G[pairs[:, 0]], G[pairs[:, 1]])
    chrom = (lch[pairs[:, 0], 1] >= 15) & (lch[pairs[:, 1], 1] >= 15)
    dh = hue_diff(lch[pairs[:, 0], 2], lch[pairs[:, 1], 2])
    warm = is_warm(lch[:, 2], lch[:, 1])
    cool = (lch[:, 1] >= 12) & ~warm
    temp = np.where(warm[pairs[:, 0]] & warm[pairs[:, 1]], 0,
                    np.where(cool[pairs[:, 0]] & cool[pairs[:, 1]], 1,
                             np.where((warm[pairs[:, 0]] & cool[pairs[:, 1]]) |
                                      (cool[pairs[:, 0]] & warm[pairs[:, 1]]), 2, 3)))
    Ledges, Llab = [0, 8, 20, 40, 101], ["<8 (iso-luminant)", "8-20", "20-40", ">40"]
    Hedges = [0, 15, 45, 100, 150, 181]
    Hlab = ["same hue <15", "analogous 15-45", "mid 45-100", "triadic 100-150", "complementary 150-180"]
    contrast = dict(
        note="weights: observed = boundary share; expected = random placement given each canvas's colour areas",
        dE2000_quantiles_obs=wquantile(dE, w_obs, [.1, .25, .5, .75, .9]),
        dE2000_quantiles_exp=wquantile(dE, w_exp, [.1, .25, .5, .75, .9]),
        dL_quantiles_obs=wquantile(dL, w_obs, [.1, .25, .5, .75, .9]),
        dL_quantiles_exp=wquantile(dL, w_exp, [.1, .25, .5, .75, .9]),
        dL_buckets_obs=bucket_share(dL, w_obs, Ledges, Llab),
        dL_buckets_exp=bucket_share(dL, w_exp, Ledges, Llab),
        dC_median_obs=wquantile(dC, w_obs, [.5])[0], dC_median_exp=wquantile(dC, w_exp, [.5])[0],
        hue_buckets_obs=bucket_share(dh[chrom], w_obs[chrom], Hedges, Hlab),
        hue_buckets_exp=bucket_share(dh[chrom], w_exp[chrom], Hedges, Hlab),
        temperature_obs={k: float(w_obs[temp == i].sum() / w_obs.sum()) for i, k in
                         enumerate(["warm-warm", "cool-cool", "warm-cool", "involves neutral"])},
        temperature_exp={k: float(w_exp[temp == i].sum() / w_exp.sum()) for i, k in
                         enumerate(["warm-warm", "cool-cool", "warm-cool", "involves neutral"])},
    )

    # ---- composition statistics
    ncol = (area_img >= 0.01).sum(1)
    top = np.sort(area_img, 1)[:, ::-1]
    regions = np.array([r.get("regions", 0) for r in per])
    meanL = np.array([np.average(G[:, 0], weights=area_img[i] + 1e-9) for i in range(N)])
    meanC = np.array([np.average(lch[:, 1], weights=area_img[i] + 1e-9) for i in range(N)])
    q = lambda v: [round(float(x), 3) for x in np.quantile(v, [.1, .25, .5, .75, .9])]  # noqa: E731
    composition = dict(quantiles="p10,p25,p50,p75,p90",
                       colours_ge_1pct=q(ncol), largest_field=q(top[:, 0]), top3_fields=q(top[:, :3].sum(1)),
                       regions=q(regions), mean_lightness=q(meanL), mean_chroma=q(meanC))

    # ---- palette-selection test: real canvases vs random canvases drawn from the same palette
    warm_all = is_warm(lch[:, 2], lch[:, 1])
    dEmat = delta_e2000(G[:, None], G[None])

    def canvas_metrics(ids, ar):
        ar = ar / ar.sum()
        Ls, Cs, hs = lch[ids, 0], lch[ids, 1], lch[ids, 2]
        w = np.outer(ar, ar)
        np.fill_diagonal(w, 0)
        dl = np.abs(Ls[:, None] - Ls[None])
        chrom = (Cs[:, None] >= 15) & (Cs[None] >= 15)
        dh = hue_diff(hs[:, None], hs[None])
        fams = len(set((hs[Cs >= 15] // 30).astype(int).tolist()))
        return dict(
            iso_luminant_pair_share=float((w * (dl < 8)).sum() / w.sum()),
            complementary_pair_share=float((w * chrom * (dh >= 150)).sum() / max((w * chrom).sum(), 1e-9)),
            analogous_pair_share=float((w * chrom * (dh < 45)).sum() / max((w * chrom).sum(), 1e-9)),
            mean_pair_dE2000=float((w * dEmat[np.ix_(ids, ids)]).sum() / w.sum()),
            lightness_range=float(Ls.max() - Ls.min()),
            has_dark_anchor=float(((Ls < 25) & (ar >= 0.03)).any()),
            has_light_field=float(((Ls > 78) & (ar >= 0.03)).any()),
            hue_families=float(fams),
            warm_area=float(ar[warm_all[ids]].sum()),
        )

    def counts(ids, ar):
        return (int(((lch[ids, 0] < 28) & (ar >= 0.02)).sum()),
                int(((lch[ids, 1] < 10) & (lch[ids, 0] >= 28) & (ar >= 0.02)).sum()))

    real_m = defaultdict(list)
    real_c, null_c = [], []
    for i in range(N):
        ids = np.where(area_img[i] >= 0.01)[0]
        if len(ids) < 2:
            continue
        real_c.append(counts(ids, area_img[i, ids]))
        for k_, v in canvas_metrics(ids, area_img[i, ids]).items():
            real_m[k_].append(v)
    null_m = defaultdict(list)
    freq = pa / pa.sum()
    for s in range(2000):
        i = rng.integers(N)
        ids_real = np.where(area_img[i] >= 0.01)[0]
        n = len(ids_real)
        if n < 2:
            continue
        ids = rng.choice(K, size=n, replace=False, p=freq)
        ar = rng.permutation(area_img[i, ids_real])
        null_c.append(counts(ids, ar))
        for k_, v in canvas_metrics(ids, ar).items():
            null_m[k_].append(v)
    selection = {"note": ("real canvases vs 2000 random canvases with the same colour counts and area "
                          "profiles, colours drawn from the corpus palette by frequency. "
                          "pct_of_null = where the real median falls in the null distribution.")}
    for k_ in real_m:
        rv, nv = np.array(real_m[k_]), np.array(null_m[k_])
        selection[k_] = dict(real_median=round(float(np.median(rv)), 3), real_mean=round(float(rv.mean()), 3),
                             null_median=round(float(np.median(nv)), 3), null_mean=round(float(nv.mean()), 3),
                             pct_of_null=round(float((nv < np.median(rv)).mean()), 3))

    def dist(v, j):
        b = np.bincount(np.minimum([x[j] for x in v], 4), minlength=5)
        return [round(float(x), 3) for x in b / max(len(v), 1)]
    selection["count_distributions"] = {
        "bins": ["0", "1", "2", "3", "4+"],
        "dark_fields_L_lt_28": {"real": dist(real_c, 0), "null": dist(null_c, 0)},
        "neutral_fields_C_lt_10": {"real": dist(real_c, 1), "null": dist(null_c, 1)}}

    per_image = []
    for i, r in enumerate(per):
        order = np.argsort(-area_img[i])
        per_image.append(dict(**{k: v for k, v in r["meta"].items()}, cropped=r["cropped"],
                              regions=int(regions[i]),
                              colours=[dict(id=int(g), hex=hexes[g], area=round(float(area_img[i, g]), 4))
                                       for g in order if area_img[i, g] >= 0.005]))

    params = {k: getattr(a, k) for k in ("max_side", "k", "local_merge", "merge_de", "min_area",
                                         "edge_drop", "offset", "min_support", "groups")}
    credit = make_credit(a)
    palette = dict(n_images=N, params=params, colors=colors, composition=composition)
    if credit:
        palette = {"credit": credit, **palette}
    order = sorted(range(K), key=lambda g: -colors[g]["area_share"])
    palette["order_by_area"] = order
    adjacency = dict(
        hex=hexes, note=("matrices are indexed by colour id; boundary_share sums to 1 over the upper "
                         "triangle; placement_lift = observed / area-null (>1 = placed together more "
                         "than their areas predict); transition[a][b] = P(neighbour b | colour a)"),
        boundary_share=np.round(share, 6).tolist(), placement_lift=np.round(lift, 4).tolist(),
        images_adjacent=NA.tolist(), images_cooccur=NC.tolist(), transition=np.round(trans, 5).tolist(),
        cooccur_lift=np.round(co_lift, 4).tolist(),
        workhorse_pairs=workhorse, signature_pairs=signature, avoided_pairs=avoided,
        go_together=go_together, kept_apart=kept_apart, triads=triads,
        contrast=contrast, selection=selection)
    if credit:
        adjacency = {"credit": credit, **adjacency}
    json.dump(palette, open(os.path.join(a.out, "palette.json"), "w"), indent=1)
    json.dump(adjacency, open(os.path.join(a.out, "adjacency.json"), "w"))
    json.dump(per_image, open(os.path.join(a.out, "per_image.json"), "w"), indent=1)

    if a.debug:
        from PIL import Image
        dd = os.path.join(a.out, "debug")
        os.makedirs(dd, exist_ok=True)
        for i, r in enumerate(per):
            q_img = np.where(r["G"][..., None] >= 0, rgb[np.clip(r["G"], 0, None)], 255).astype(np.uint8)
            both = np.concatenate([r["rgb"], q_img], 1)
            Image.fromarray(both).save(os.path.join(dd, f"{i:02d}.png"))
    if a.report:
        from render_report import render
        render(palette, adjacency, os.path.join(a.out, "report.png"))
    print(f"global colours: {K}  images: {N}  -> {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
