---
name: sophie-derrick-palette
description: Colour style guide and generative colour model for Sophie Derrick's figure-on-ground portraits (heads built from impasto daubs on one flat ground colour), measured from 26 panels of her 2020-26 work. Answers which paints she sets next to each other and how often versus chance, which grounds she uses and how the head's key follows the ground, series palettes (Tulip, Apricity, Laid Bare, Colour Me Happy, Earthly Origin…), CSS tokens; generates new ground + head palettes and original daub-built bust studies that follow those rules; and re-runs the same figure/ground analysis on another artist's portraits set against a plain backdrop. Use it whenever someone mentions Sophie Derrick, asks for colours "in the style of" her work, wants a palette for a figure on a flat coloured ground, asks what goes next to a colour in her paintings, or wants this kind of ground-vs-figure colour study for a different painter, even if they never say "palette".
---

# Sophie Derrick: figure/ground colour model

A measured colour system for Sophie Derrick's portraits: a head and shoulders built from impasto daubs,
set against one flat ground. The model separates the **ground** from the **figure** in every panel,
so it can say both which paints border which inside the head and how the head relates to its ground.
Everything is numpy + Pillow; scripts are in `scripts/`, data in `data/sophie-derrick-selected/`.

Read `CREDITS.md` before sharing anything from this skill.

## Pick the mode

| The user wants… | Do |
|---|---|
| Anything about **her colours**: rules, grounds, series, proportions | Read `references/sophie-derrick-selected.md` and answer from it. Quote the numbers with their intervals. Don't re-extract |
| "What goes next to X?" | `python scripts/generate.py neighbors --data data/sophie-derrick-selected --color "<name or #hex>"` |
| A **new palette** in that spirit | `python scripts/generate.py palette --data data/sophie-derrick-selected [--ground lilac\|#hex] [--series Apricity] [--n 10] [--seed 3] [--png out.png]` |
| A **visual study** (poster, background, sketch) | `python scripts/generate.py compose --data data/sophie-derrick-selected [--ground mint] [--series Tulip] --seed 3 --out out/study` → `.svg .png .json` |
| **Design tokens** | The "Tokens" section of `data/sophie-derrick-selected/style-guide.html`, or build them from `palette.json` |
| To **see** the guide | Open or publish `data/sophie-derrick-selected/style-guide.html` (self-contained; fonts load from Google Fonts with a system fallback) |
| The same study for **another painter's portraits** | Follow "New corpus" below |

`--color` takes a paint name from the guide (or part of one, e.g. `rose`) or any hex, which snaps to the
nearest paint. `--ground` takes a ground name from the corpus (`lilac`, `indigo`, `mint`, `neon green`…)
or any hex, used as given. `--series` takes a series name (`Apricity`, `Laid Bare`…).

## What the model knows (short version)

- One flat ground, a median 30% of the panel; 15 of 24 grounds are pale pastels, 4 are deep.
- About 13 paints per head on a white base that makes up about a fifth of it.
- 71% of borders between daubs are within 45° of hue (29% by chance). Signature pairs are ladders:
  one hue, a lighter and darker version side by side. Complementary borders are a quarter of chance.
- Warm touches warm; warm and cool meet through white.
- Contrasting paints share a head but are kept apart (lemon + blush: together in 13 heads, touching at 0.14× chance).
- The ground sets the key: heads are closer in lightness and colour to their own ground than to anyone
  else's (strong, by shuffling grounds 2,000 times).

## Using the generator well

- **`palette`** always starts from titanium white as the base, picks the ground (named, hex, or drawn
  from the corpus), then draws paints by frequency × co-occurrence lift, favours the ground's hue a
  little, and moves the head's lightness toward the ground's key. It reports the signature and avoided
  pairs inside the palette it made, so you can tell the user which paints to put side by side and which
  to keep apart.
- **`compose`** makes an original, featureless bust on the ground, built from about 70 daub strokes,
  and anneals the paint on each stroke to maximise learned placement lift, keep avoided pairs apart and
  hit the area profile. `avoided_pairs_touching` in the JSON should be 0–2. Raise `--iters` for tighter
  results; change `--seed` for a different arrangement.
- White reads grey in photographs, so `compose` lightens white-family fills. Expect cleaner whites than
  the raw hexes suggest.
- Outputs are original. Never use the skill to recreate a particular painting, its figure, pose or
  composition, or to make work that passes as hers. If asked for a copy of a specific work, offer an
  original study that uses the colour system instead. No face or likeness is generated.

## New corpus (another painter, same kind of work)

The pipeline assumes a figure on a flat, smooth backdrop. Painted or patterned backgrounds won't split.

1. **Gather images**: `python scripts/fetch_gallery.py <URL> --out work/img --width 1500`. If the
   site's host or image CDN is blocked by the network, ask for it to be allowed; don't route around it.
   Downloaded images are for analysis only: keep them out of repositories and published pages.
2. **Write `panels.json`**: one entry per painted panel with a tight crop box, title, series and a
   ground name. Split collection shots into panels; drop duplicate shots. Fields and overrides are in
   `references/method.md` §1; `data/sophie-derrick-selected/panels.json` is a worked example.
3. **Check the split** before measuring anything:
   `python scripts/segment.py check --images work/img --panels panels.json --out masks.png`.
   Ground is painted magenta. Fix leaks with `tol`, use `cutout` for shaped pieces, and mark
   white-on-white panels `"split": false`.
4. **Extract**:
   `python scripts/extract.py --images work/img --panels panels.json --out work/out --artist "<name>" --artist-url <site> --source-url <gallery URL> --report --debug`
5. **Name the paints**: write `names.json` (`{"#hex": {"name", "family"}}`) by looking at
   `report.png`, then `python scripts/apply_names.py work/out names.json` and
   `python scripts/render_report.py work/out`.
6. **Write the guide**: follow `references/sophie-derrick-selected.md` section by section. Lead with what
   beats chance; say plainly when a habit is no different from chance.
7. **Build the page**: write `findings.json` (see the bundled one), make a hero with
   `generate.py compose`, then
   `python scripts/build_page.py --data work/out --findings findings.json --hero hero.svg --out guide.html`.
   The hero must be generated, never one of the artist's images.

## Reading the numbers honestly

- Three different questions give different answers: which borders are common (share), which pairs are
  placed together on purpose (placement lift), and which paints are chosen for the same head
  (co-occurrence). Say which one you mean.
- Only call a pair "signature" or "avoided" when its 90% interval excludes 1. Many pairs rest on 3–6
  panels: tendencies, not laws.
- Hexes come from photographs (±5 ΔE00). White photographs as pale grey; "warm shadow" and "cool shadow"
  are mostly white in shadow.
- Outline statistics are partly a photographic artifact (edges blend into the ground). Don't offer them
  as a rule.

## Credit the artist

Everything here derives from Sophie Derrick's paintings. Anything that leaves the session carries a
credit with four parts: her name linked to <https://www.sophiederrickart.com>; "Artworks © Sophie
Derrick"; the source page; and "Independent study; not affiliated with or endorsed by the artist."
The JSON, report, page and every generated SVG already carry it (from the `credit` block that
`extract.py --artist …` writes). Describe generated work as "made with a colour model derived from
Sophie Derrick's work", never as hers.

## Files

- `CREDITS.md`: credit and what is (and isn't) included. Keep it with the data.
- `references/sophie-derrick-selected.md`: the written style guide.
- `references/method.md`: how every number is made, `panels.json` fields, tuning.
- `data/sophie-derrick-selected/`: `palette.json`, `adjacency.json`, `per_panel.json`,
  `panels.json`, `names.json`, `findings.json`, `report.png`, `hero.svg`/`hero.json` (generated,
  original) and `style-guide.html` (the built page).
- `scripts/extract.py`: figure/ground analysis. `scripts/segment.py`: ground split + check sheet.
- `scripts/generate.py`: `neighbors` · `palette` · `compose`.
- `scripts/build_page.py`, `scripts/render_report.py`, `scripts/apply_names.py`,
  `scripts/fetch_gallery.py`, `scripts/colorlib.py` (Lab, ΔE2000, k-means).
