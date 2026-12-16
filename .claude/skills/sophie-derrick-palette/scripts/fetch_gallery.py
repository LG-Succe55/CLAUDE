#!/usr/bin/env python3
"""Download the artwork images from a portfolio/gallery page and write meta.json.

  python fetch_gallery.py URL --out DIR [--min-px 400] [--width 1000] [--limit 200]

Best-effort, standard library + Pillow only:
  * collects <img> src / data-src / data-image / srcset (largest) URLs, de-duplicated in page order
  * Squarespace: requests ?format=<width>w and pairs slideshow captions ("Title | Year | Medium | Size")
  * everything else: uses alt text as title, tries to find a 4-digit year in it
  * drops images smaller than --min-px on the long side (icons, logos, thumbnails)

Always review the images afterwards: installation shots, details and duplicates either get a tight crop
box in panels.json or are left out of it (extract.py only reads what panels.json lists). Downloaded images are for
analysis only: don't commit or republish them.
"""
from __future__ import annotations

import argparse
import html
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request

from PIL import Image

UA = {"User-Agent": "Mozilla/5.0 (palette-analysis)"}


def get(url, binary=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "replace")


def collect(page, base):
    urls, alts = [], {}
    for tag in re.findall(r"<img\b[^>]*>", page, re.I | re.S):
        cand = []
        for attr in ("data-src", "data-image", "src"):
            m = re.search(fr'{attr}="([^"]+)"', tag)
            if m:
                cand.append(m.group(1))
        m = re.search(r'srcset="([^"]+)"', tag)
        if m:
            best = max((p.strip().split(" ") for p in m.group(1).split(",") if p.strip()),
                       key=lambda p: int(re.sub(r"\D", "", p[1]) or 0) if len(p) > 1 else 0)
            cand.insert(0, best[0])
        alt = re.search(r'alt="([^"]*)"', tag)
        for u in cand:
            if u.startswith("data:"):
                continue
            u = urllib.parse.urljoin(base, html.unescape(u)).split("?")[0]
            if u not in alts:
                urls.append(u)
                alts[u] = html.unescape(alt.group(1)) if alt else ""
            break
    return urls, alts


def squarespace_captions(page):
    k = page.find('id="imageData"')
    if k < 0:
        return None
    e = page.find("overlay-controls", k)
    parts = page[k:e].split('<div class="slide">')[1:]
    caps = []
    for p in parts:
        t = html.unescape(re.sub(r"<[^>]+>", " | ", p))
        t = re.sub(r"(\s*\|\s*)+", " | ", t).strip(" |\n")
        caps.append(re.sub(r"\s+", " ", t))
    return caps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-px", type=int, default=400)
    ap.add_argument("--width", type=int, default=1000)
    ap.add_argument("--limit", type=int, default=300)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    page = get(a.url)
    urls, alts = collect(page, a.url)
    caps = None
    if "squarespace" in page:
        slides = re.findall(r'<div class="slide" data-slide-id="[0-9a-f]+".*?data-src="([^"]+)"', page, re.S)
        c = squarespace_captions(page)
        if slides and c and len(slides) == len(c):
            urls = list(dict.fromkeys(u.split("?")[0] for u in slides))
            caps = dict(zip([u.split("?")[0] for u in slides], c))
    meta = []
    for u in urls[: a.limit]:
        fetch = u + (f"?format={a.width}w" if "squarespace-cdn" in u else "")
        try:
            data = get(fetch, binary=True)
            im = Image.open(io.BytesIO(data))
            im.load()
        except Exception as ex:  # noqa: BLE001
            print(f"skip {u}: {ex}", file=sys.stderr)
            continue
        if max(im.size) < a.min_px:
            continue
        fn = f"{len(meta):03d}.png" if im.mode in ("RGBA", "P") else f"{len(meta):03d}.jpg"
        im.convert("RGB").save(os.path.join(a.out, fn), quality=95)
        caption = (caps or {}).get(u, "") or alts.get(u, "")
        parts = [p.strip() for p in caption.split("|") if p.strip()]
        year = next((int(m) for p in parts for m in re.findall(r"\b(1[89]\d{2}|20\d{2})\b", p)), None)
        meta.append(dict(file=fn, url=u, title=parts[0] if parts else os.path.basename(u),
                         year=year, caption=caption, group="core"))
        print(f"{fn} {meta[-1]['title'][:50]}", file=sys.stderr)
    json.dump(meta, open(os.path.join(a.out, "meta.json"), "w"), indent=1)
    print(f"{len(meta)} images -> {a.out}/meta.json")


if __name__ == "__main__":
    main()
