#!/usr/bin/env python3
"""Split a photographed panel into ground (the flat backdrop colour) and figure (the painted head).

The works this skill was built on are head-and-shoulders figures, built from impasto daubs, set
against one flat ground colour.
Ground = smooth pixels close to the backdrop colour, region-grown inward from the top/left/right
edges. Lighting drifts across a photographed panel, so the ground colour is sampled per edge
segment. Thin leak channels are cut by an erosion/re-grow step. Cut-out works (no panel)
use the same grow to mark the wall as ignored.

  python segment.py check --images DIR --panels panels.json --out masks.png   # visual check sheet

Known limit: white or near-ground paint touching the silhouette is indistinguishable from the
ground (e.g. white-on-white works). Mark those panels "split": false in panels.json so they stay
out of the ground-share and silhouette statistics.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from colorlib import box_sum, kmeans, srgb_to_lab  # noqa: E402


def load_panel(images, p, max_side):
    im = ImageOps.exif_transpose(Image.open(os.path.join(images, p["file"]))).convert("RGB")
    if p.get("box"):
        im = im.crop(tuple(p["box"]))
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    return np.asarray(im)


def _blur(lab, r):
    n = (2 * r + 1) ** 2
    return np.stack([box_sum(lab[..., c], r) / n for c in range(3)], -1)


def _grow(seed, cand, step_v, step_h, maxit):
    cur = seed & cand
    for _ in range(maxit):
        g = cur.copy()
        g[1:] |= cur[:-1] & step_v
        g[:-1] |= cur[1:] & step_v
        g[:, 1:] |= cur[:, :-1] & step_h
        g[:, :-1] |= cur[:, 1:] & step_h
        g &= cand
        if (g == cur).all():
            break
        cur = g
    return cur


def segment(rgb, cutout=False, mask_black=False, tol=None, max_tol=22.0, step=2.2, seed_reach=22.0):
    """Returns dict(ground, ignore, ground_seed_lab, tol). ground/ignore are HxW bool masks."""
    H, W, _ = rgb.shape
    lab = srgb_to_lab(rgb)
    sm = _blur(lab, 2)
    s1 = _blur(lab, 1)
    gy, gx = np.zeros((H, W)), np.zeros((H, W))
    gy[1:] = np.sqrt(((s1[1:] - s1[:-1]) ** 2).sum(-1))
    gx[:, 1:] = np.sqrt(((s1[:, 1:] - s1[:, :-1]) ** 2).sum(-1))
    tex = box_sum(gy + gx, 3) / 49
    step_v = np.sqrt(((sm[1:] - sm[:-1]) ** 2).sum(-1)) < step
    step_h = np.sqrt(((sm[:, 1:] - sm[:, :-1]) ** 2).sum(-1)) < step
    ignore = np.zeros((H, W), bool)
    if mask_black:  # black glazing bars / frame lines laid over the work
        C = np.hypot(lab[..., 1], lab[..., 2])
        ignore |= box_sum(((lab[..., 0] < 30) & (C < 14)).astype(float), 2) > 0
    t = max(3, int(min(H, W) * 0.03))
    band = np.zeros((H, W), bool)
    band[:t] = band[:, :t] = band[:, -t:] = True  # not the bottom: shoulders sit there
    band &= ~ignore
    B = sm[band]
    Cb, _ = kmeans(B, 4, seed=0)
    a = ((B[:, None] - Cb[None]) ** 2).sum(-1).argmin(1)
    cnt = np.bincount(a, minlength=len(Cb))
    seedc, seed_frac = Cb[cnt.argmax()], cnt.max() / len(B)
    d0 = np.sqrt(((sm - seedc) ** 2).sum(-1))
    mem = band & (d0 < np.quantile(d0[band], seed_frac * 0.9))
    p90 = np.quantile(d0[mem], 0.9) if mem.any() else 6.0
    tex_lim = max(np.quantile(tex[mem], 0.95) * 1.4, 3.0) if mem.any() else 99.0
    seeds = [seedc]
    for k in range(3):
        for sy, sx in ((slice(0, t), slice(k * W // 3, (k + 1) * W // 3)),
                       (slice(k * H // 3, (k + 1) * H // 3), slice(0, t)),
                       (slice(k * H // 3, (k + 1) * H // 3), slice(W - t, W))):
            P = sm[sy, sx].reshape(-1, 3)
            P = P[(tex[sy, sx].ravel() < tex_lim) & ~ignore[sy, sx].ravel()]
            if len(P) < 20:
                continue
            Cs, _ = kmeans(P, 3, seed=1)
            c = Cs[np.bincount(((P[:, None] - Cs[None]) ** 2).sum(-1).argmin(1), minlength=3).argmax()]
            if np.sqrt(((c - seedc) ** 2).sum()) < seed_reach:
                seeds.append(c)
    seeds = np.array(seeds)
    d = np.min(np.sqrt(((sm[:, :, None, :] - seeds[None, None]) ** 2).sum(-1)), -1)
    tol = float(np.clip(2.0 * p90, 7, max_tol)) if tol is None else float(tol)
    cand = (d < tol) & ~ignore & (tex < tex_lim)
    g = _grow(band & (d < tol * 0.8), cand, step_v, step_h, 3 * max(H, W))
    r = 3  # cut leak channels narrower than ~2r px
    er = box_sum(g.astype(float), r) >= (2 * r + 1) ** 2 - 0.5
    er = _grow(band & er, er, np.ones_like(step_v), np.ones_like(step_h), 3 * max(H, W))
    g = (box_sum(er.astype(float), r) > 0) & g
    if cutout:
        return dict(ground=np.zeros((H, W), bool), ignore=ignore | g, ground_seed_lab=seedc, tol=tol)
    return dict(ground=g, ignore=ignore, ground_seed_lab=seedc, tol=tol)


def check_sheet(images, panels, out, max_side=360, cols=7):
    tiles = []
    for p in panels:
        rgb = load_panel(images, p, max_side)
        r = segment(rgb, p.get("cutout", False), p.get("mask_black", False), p.get("tol"))
        v = rgb.astype(float).copy()
        v[r["ground"]] = v[r["ground"]] * 0.2 + np.array([255, 0, 255]) * 0.8
        v[r["ignore"]] = v[r["ignore"]] * 0.3 + np.array([255, 0, 0]) * 0.7
        tiles.append(Image.fromarray(v.astype(np.uint8)))
        print(f"{p['id']:24s} tol={r['tol']:5.1f} ground={r['ground'].mean():.2f} "
              f"ignore={r['ignore'].mean():.2f} split={p.get('split', True)}")
    tw, th = max(t.width for t in tiles), max(t.height for t in tiles)
    S = Image.new("RGB", (cols * (tw + 6), ((len(tiles) + cols - 1) // cols) * (th + 6)), "white")
    for i, t in enumerate(tiles):
        S.paste(t, ((i % cols) * (tw + 6), (i // cols) * (th + 6)))
    S.save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check"])
    ap.add_argument("--images", required=True)
    ap.add_argument("--panels", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    check_sheet(a.images, json.load(open(a.panels)), a.out)
