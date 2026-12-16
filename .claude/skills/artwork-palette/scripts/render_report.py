#!/usr/bin/env python3
"""Render a one-page PNG report from palette.json + adjacency.json (Pillow only).

  python render_report.py OUTDIR            # reads OUTDIR/palette.json, adjacency.json
  python render_report.py OUTDIR --min-images 5
"""
from __future__ import annotations

import argparse
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont


def _font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans.ttf",
              "/System/Library/Fonts/Supplemental/Arial.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _ink(h):
    r, g, b = _rgb(h)
    return (20, 20, 20) if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else (250, 250, 250)


def hue_order(colors):
    """Neutrals first (by lightness), then chromatic by hue, light to dark within a family."""
    def key(c):
        L, C, h = c["lch"]
        if C < 10:
            return (0, -L, 0)
        return (1, int(((h + 15) % 360) // 30), -L)
    return sorted(colors, key=key)


def render(palette, adjacency, out_png, min_images=5, title=None):
    colors = palette["colors"]
    lift = adjacency["placement_lift"]
    share = adjacency["boundary_share"]
    main = [c for c in hue_order(colors) if c["image_count"] >= min_images]
    f_s, f_m, f_l = _font(12), _font(15), _font(24)

    W = 1500
    sw = 120
    per_row = (W - 80) // (sw + 12)
    rows = math.ceil(len(main) / per_row)
    n = len(main)
    cell = max(14, min(26, (W - 260) // max(n, 1)))
    heat_h = n * cell + 140
    pair_h = 520
    credit = palette.get("credit") or {}
    H = 110 + rows * (sw + 70) + heat_h + pair_h + (70 if credit else 0)
    im = Image.new("RGB", (W, H), (248, 246, 242))
    d = ImageDraw.Draw(im)
    d.text((40, 30), title or palette.get("title", "Palette + adjacency report"), fill=(20, 20, 20), font=f_l)
    d.text((40, 64), f"{palette['n_images']} artworks · {len(colors)} global colours "
                     f"({n} shown: in ≥{min_images} works) · ordered by hue family",
           fill=(90, 90, 90), font=f_m)

    # swatches
    y0 = 110
    for i, c in enumerate(main):
        x = 40 + (i % per_row) * (sw + 12)
        y = y0 + (i // per_row) * (sw + 70)
        d.rectangle([x, y, x + sw, y + sw], fill=_rgb(c["hex"]))
        d.text((x + 6, y + 6), c["hex"], fill=_ink(c["hex"]), font=f_s)
        d.text((x, y + sw + 4), c.get("name", "")[:18], fill=(20, 20, 20), font=f_s)
        d.text((x, y + sw + 20), f"{c['area_share'] * 100:.1f}% · {c['image_count']} works",
               fill=(90, 90, 90), font=f_s)
        d.text((x, y + sw + 36), c["role"], fill=(120, 120, 120), font=f_s)

    # heatmap of log2 placement lift
    hy = y0 + rows * (sw + 70) + 20
    d.text((40, hy), "Placement lift (log2): red = touch more than their areas predict, blue = less. "
                     "Cell size ∝ boundary share.", fill=(20, 20, 20), font=f_m)
    hx, hy = 200, hy + 40
    ids = [c["id"] for c in main]
    maxs = max(share[a][b] for a in ids for b in ids if a != b) or 1
    for i, a in enumerate(ids):
        d.rectangle([hx - 26, hy + i * cell, hx - 4, hy + (i + 1) * cell - 2], fill=_rgb(colors[a]["hex"]))
        d.rectangle([hx + i * cell, hy - 26, hx + (i + 1) * cell - 2, hy - 4], fill=_rgb(colors[a]["hex"]))
        d.text((40, hy + i * cell + 1), colors[a].get("name", "")[:16], fill=(60, 60, 60), font=f_s)
        for j, b in enumerate(ids):
            x, y = hx + j * cell, hy + i * cell
            if a == b:
                d.rectangle([x, y, x + cell - 2, y + cell - 2], fill=(225, 222, 216))
                continue
            v = max(-2, min(2, math.log2(max(lift[a][b], 1e-3))))
            t = abs(v) / 2
            col = (int(248 - 40 * t), int(246 - 170 * t), int(242 - 170 * t)) if v > 0 else \
                  (int(248 - 170 * t), int(246 - 120 * t), int(242 - 20 * t))
            s = math.sqrt(share[a][b] / maxs)
            pad = int((cell - 2) * (1 - max(s, 0.15)) / 2)
            d.rectangle([x, y, x + cell - 2, y + cell - 2], fill=(238, 236, 232))
            d.rectangle([x + pad, y + pad, x + cell - 2 - pad, y + cell - 2 - pad], fill=col)

    # pair lists
    py = hy + n * cell + 40

    def pair_block(x, y, title, rows_, key):
        d.text((x, y), title, fill=(20, 20, 20), font=f_m)
        for k, r in enumerate(rows_[:12]):
            yy = y + 30 + k * 36
            d.rectangle([x, yy, x + 60, yy + 30], fill=_rgb(r["hex"][0]))
            d.rectangle([x + 60, yy, x + 120, yy + 30], fill=_rgb(r["hex"][1]))
            d.text((x + 130, yy + 2), f"{r['names'][0]} + {r['names'][1]}"[:34], fill=(30, 30, 30), font=f_s)
            d.text((x + 130, yy + 16), key(r), fill=(110, 110, 110), font=f_s)

    pair_block(40, py, "Signature neighbours (lift CI > 1)", adjacency.get("signature_pairs", []),
               lambda r: f"lift {r['lift']:.2f} [{r['lift_ci90'][0]}–{r['lift_ci90'][1]}] · {r['images_adjacent']} works")
    pair_block(530, py, "Most common borders", adjacency.get("workhorse_pairs", []),
               lambda r: f"{r['share'] * 100:.2f}% of all edges · lift {r['lift']:.2f}")
    pair_block(1020, py, "Share a canvas, avoid touching", adjacency.get("avoided_pairs", []),
               lambda r: f"lift {r['lift']:.2f} [{r['lift_ci90'][0]}–{r['lift_ci90'][1]}] · co {r['images_cooccur']}")
    if credit:
        d.line([(40, H - 64), (W - 40, H - 64)], fill=(200, 196, 190), width=1)
        d.text((40, H - 54), f"{credit.get('copyright', '')} · "
               f"{credit.get('artist_url') or credit.get('source_url') or ''}", fill=(20, 20, 20), font=f_m)
        d.text((40, H - 28), credit.get("statement", ""), fill=(90, 90, 90), font=f_s)
    im.save(out_png)
    return out_png


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir")
    ap.add_argument("--min-images", type=int, default=5)
    ap.add_argument("--title")
    a = ap.parse_args()
    p = json.load(open(os.path.join(a.outdir, "palette.json")))
    adj = json.load(open(os.path.join(a.outdir, "adjacency.json")))
    print(render(p, adj, os.path.join(a.outdir, "report.png"), a.min_images, a.title))
