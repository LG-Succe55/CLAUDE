#!/usr/bin/env python3
"""One-page PNG summary of a figure/ground study (Pillow only).

  python render_report.py OUTDIR [--title "..."] [--min-images 3]
Reads OUTDIR/palette.json + adjacency.json, writes OUTDIR/report.png.
"""
from __future__ import annotations

import argparse
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

FAMS = ["white", "pink-red", "orange-earth", "yellow", "green", "teal-aqua", "blue", "violet", "dark", "grey",
        "neutral", "red-pink", "violet-magenta"]


def _font(size, bold=False):
    for p in (f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
              "/System/Library/Fonts/Supplemental/Arial.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _ink(h):
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return (20, 20, 20) if 0.299 * r + 0.587 * g + 0.114 * b > 150 else (250, 250, 250)


def render(out, title=None, min_images=3):
    P = json.load(open(os.path.join(out, "palette.json")))
    A = json.load(open(os.path.join(out, "adjacency.json")))
    C = P["colors"]
    cr = P.get("credit") or {}
    title = title or (f"{cr['artist']}: figure/ground colour study" if cr.get("artist") else "Colour study")
    W, H = 1800, 2250
    im = Image.new("RGB", (W, H), (250, 249, 252))
    d = ImageDraw.Draw(im)
    f12, f14, f16, f20, f28 = _font(13), _font(15), _font(17), _font(21, True), _font(34, True)
    d.text((40, 30), title, font=f28, fill=(25, 22, 40))
    cmp = P["composition"]
    d.text((40, 76), f"{P['n_panels']} panels ({P['n_split']} with a clean figure/ground split) · {len(C)} paints · "
           f"ground ≈ {cmp['ground_share'][2] * 100:.0f}% of the panel · {cmp['paints_ge_1pct_of_figure'][2]:.0f} paints "
           "per figure (median)", font=f16, fill=(80, 75, 95))
    # grounds
    y = 120
    d.text((40, y), "Grounds, one per panel", font=f20, fill=(25, 22, 40))
    y += 34
    G = sorted(P["grounds"], key=lambda g: g["lch"][0])
    gw = (W - 80) / len(G)
    for i, g in enumerate(G):
        x = 40 + i * gw
        d.rectangle([x, y, x + gw - 4, y + 110], fill=g["hex"])
        d.text((x + 3, y + 114), g["name"][:9], font=f12, fill=(60, 55, 70))
    # figure palette by family
    y += 150
    d.text((40, y), f"Figure paints (in {min_images}+ panels), by family", font=f20, fill=(25, 22, 40))
    y += 34
    shown = [c for c in C if c["image_count"] >= min_images]
    fams = [f for f in FAMS if any(c["family"] == f for c in shown)] + sorted(
        {c["family"] for c in shown} - set(FAMS))
    x = 40
    for f in fams:
        cs = sorted([c for c in shown if c["family"] == f], key=lambda c: -c["area_share"])
        for c in cs:
            if x + 128 > W - 40:
                x, y = 40, y + 150
            d.rectangle([x, y, x + 120, y + 96], fill=c["hex"])
            d.text((x + 6, y + 6), f"{c['area_share'] * 100:.1f}%", font=f12, fill=_ink(c["hex"]))
            d.text((x, y + 100), c["name"][:16], font=f14, fill=(30, 28, 40))
            d.text((x, y + 120), f"{c['hex']} · {c['image_count']}", font=f12, fill=(110, 105, 120))
            x += 128
        x += 18
    # heatmap
    y += 175
    order = [c for f in fams for c in sorted([c for c in shown if c["family"] == f], key=lambda c: -c["area_share"])]
    n = len(order)
    cell = min(26, (900 - 60) // max(n, 1))
    d.text((40, y), "Placement lift between touching paints", font=f20, fill=(25, 22, 40))
    y0, x0 = y + 40, 40 + cell
    lift, share = A["placement_lift"], A["boundary_share"]
    mx = max(share[a["id"]][b["id"]] for a in order for b in order if a["id"] != b["id"]) or 1
    for i, a in enumerate(order):
        d.rectangle([40, y0 + cell * (i + 1), 40 + cell - 2, y0 + cell * (i + 2) - 2], fill=a["hex"])
        d.rectangle([x0 + cell * i, y0, x0 + cell * (i + 1) - 2, y0 + cell - 2], fill=a["hex"])
        for j, b in enumerate(order):
            box = [x0 + cell * j, y0 + cell * (i + 1), x0 + cell * (j + 1) - 2, y0 + cell * (i + 2) - 2]
            if i == j:
                d.rectangle(box, fill=(235, 233, 240))
                continue
            s = share[a["id"]][b["id"]]
            if s <= 0:
                d.rectangle(box, fill=(238, 236, 242))
                continue
            l = math.log2(lift[a["id"]][b["id"]])
            t = min(abs(l) / 1.6, 1) * (0.3 + 0.7 * math.sqrt(s / mx))
            base = (196, 53, 77) if l > 0 else (57, 73, 111)
            d.rectangle(box, fill=tuple(int(250 - (250 - c) * t) for c in base))
    # pairs
    px = x0 + cell * n + 40
    yy = y

    def pairs(title_, rows, fmt):
        nonlocal yy
        d.text((px, yy), title_, font=f20, fill=(25, 22, 40))
        yy += 32
        for r in rows:
            d.rectangle([px, yy, px + 34, yy + 26], fill=r["hex"][0])
            d.rectangle([px + 34, yy, px + 68, yy + 26], fill=r["hex"][1])
            d.text((px + 80, yy + 4), f"{r['names'][0]} + {r['names'][1]}  {fmt(r)}", font=f14, fill=(40, 38, 50))
            yy += 32
        yy += 16

    pairs("Signature neighbours", A["signature_pairs"][:10],
          lambda r: f"{r['lift']:.1f}× · {r['images_adjacent']} panels")
    pairs("Share a head, avoid touching", A["avoided_pairs"][:8],
          lambda r: f"{r['lift']:.2f}× · together in {r['images_cooccur']}")
    # contrast bars
    y = max(y0 + cell * (n + 1), yy) + 30
    ct = A["contrast"]
    d.text((40, y), "Touching chromatic paints: hue difference, observed (dark) vs random placement (light)",
           font=f20, fill=(25, 22, 40))
    y += 36
    for k, v in ct["hue_buckets_obs"].items():
        e = ct["hue_buckets_exp"][k]
        d.text((40, y + 2), k, font=f14, fill=(40, 38, 50))
        d.rectangle([300, y, 300 + 900 * v, y + 12], fill=(57, 73, 111))
        d.rectangle([300, y + 14, 300 + 900 * e, y + 26], fill=(190, 196, 220))
        d.text((310 + 900 * max(v, e), y + 4), f"{v * 100:.0f}% vs {e * 100:.0f}%", font=f14, fill=(40, 38, 50))
        y += 36
    gr = A.get("ground_relation", {})
    if "abs_lightness_gap" in gr:
        y += 10
        a_, b_ = gr["abs_lightness_gap"], gr["mean_dE_ground_to_figure"]
        d.text((40, y), (f"Ground sets the key: figure–ground lightness gap {a_['real']:.1f} vs {a_['null_median']:.1f} "
                         f"with grounds shuffled; figure paints ΔE00 {b_['real']:.1f} from their own ground vs "
                         f"{b_['null_median']:.1f}."), font=f16, fill=(40, 38, 50))
        y += 30
    H = int(y + 110)
    im = im.crop((0, 0, W, H))
    d = ImageDraw.Draw(im)
    if cr:
        d.rectangle([0, H - 64, W, H], fill=(28, 22, 52))
        d.text((40, H - 50), f"Paintings by {cr['artist']} ({cr.get('artist_url') or ''}). {cr.get('copyright', '')}. "
               "Colour data measured from published photographs; independent study, not affiliated with or endorsed "
               "by the artist.", font=f14, fill=(236, 232, 246))
    im.save(os.path.join(out, "report.png"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--title")
    ap.add_argument("--min-images", type=int, default=3)
    a = ap.parse_args()
    render(a.out, a.title, a.min_images)
