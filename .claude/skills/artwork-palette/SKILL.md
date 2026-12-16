---
name: artwork-palette
description: Extract colour palettes and colour-adjacency rules from artwork, i.e. which colours an artist puts next to each other, how often, and whether more than chance. Turn them into a data-backed colour style guide, CSS tokens, new palettes and original compositions. Ships a ready-made analysis of Helen Beard's portraiture (40 paints, adjacency + co-occurrence model). Use this whenever someone wants a palette or style guide from paintings, illustrations, a portfolio URL or reference images; asks what colours an artist uses or pairs; wants "colours that go next to each other" computed rather than guessed; wants palettes or compositions in the spirit of a body of work; wants a photo or image rendered in an artist's flat-colour style; or mentions Helen Beard. Use it even if they never say "palette".
---

# Artwork palette + adjacency

Turns a body of artwork into a **colour system**: the palette, its proportions, which colours border
which (measured against a chance baseline), which colours share a canvas, and generative tools that
obey those rules. Everything is numpy + Pillow; scripts live in `scripts/`.

## Pick the mode

| The user wants… | Do |
|---|---|
| Anything about **Helen Beard**'s colours | Read `references/helen-beard-portraiture.md` (the style guide). Answer from it and from `data/helen-beard-portraiture/*.json`. Don't re-extract |
| "What goes next to X?" | `python scripts/generate.py neighbors --data <DATA> --color "<name or hex>"` |
| A new palette in that spirit | `python scripts/generate.py palette --data <DATA> [--n 8] [--era 2023] [--start lilac] --png out.png` |
| A visual sketch / poster / background using the rules | `python scripts/generate.py compose --data <DATA> --seed 3 [--era 2019] --out out/comp` → `.svg .png .json` |
| A **photo rendered in that style** | `python scripts/stylize.py PHOTO --data <DATA> --out out/render --seed 1` → `.png .json _swatches.png`. Render seeds 1–4 in `balanced` and `shifted` and show a contact sheet: the palette changes a lot by seed. See "Rendering a photo" |
| The same analysis for **another artist / image set** | Run the workflow below |
| Design tokens | Copy §10 of the style guide, or generate them from `palette.json` |

`<DATA>` for the bundled set is `data/helen-beard-portraiture` (62 oil works, 2010–2023). The
early acrylic and wallpaper works (1999–2009) are in `data/helen-beard-early`, a different
system that should not be mixed with the oils.

## Rendering a photo

`stylize.py` simplifies the photo into flat shapes, then paints each shape from the corpus palette.
Shapes come from superpixels merged across weak edges, so gradients become one field and real edges
survive. Each shape's paint is chosen by optimising the learned adjacency together with legibility.

- **`--mode balanced`** (default): colourful subjects keep their colour family (a red car stays red),
  neutrals take the artist's colours, and values move to the artist's key. **`shifted`** frees hue
  entirely. **`faithful`** is a posterised photo in her paints; it rarely looks like her work.
- **`--regions`**: 70 keeps a car or a figure legible; 30–40 is closer to her own simplicity (median 15).
- **Check the result by eye**, not just the JSON: look for the subject merging into a background
  field of the same paint. If it does, try another seed or more regions.
- **Low-key photos** (night, black backgrounds) are lifted to her key by value histogram matching. Expect
  dark areas to become coloured mid-tones; that is intended.
- **Coloured lighting** (stage light, neon): chroma counts only above the scene's colour cast, so a
  blue-lit background is treated as neutral and repainted, while the genuinely blue subject keeps its blue.
- **One-colour scenes:** no colour family may cover more of the frame than on 75% of her canvases (about
  half). Without that cap, her strong tonal ladders (cobalt, navy, cornflower) turn a blue photo
  monochrome.
- **Phone photos:** the EXIF rotation is applied, so portrait shots stay upright.
- **Rights and credit:** the output is a new image made from the user's photo. Keep the credit line from
  the JSON with anything shared, and remember that the source photo has its own rights holder.

## Workflow for a new corpus

1. **Gather images.** Use `python scripts/fetch_gallery.py <URL> --out work/img`. It handles
   generic `<img>`/srcset and Squarespace slideshows with captions, and writes `meta.json`. If the
   site's host or image CDN is blocked by the sandbox network, ask for it to be allowed. Don't route
   around it. Images the user supplies work too: write `meta.json` yourself (`file`, `title`,
   `year`, `group`).
2. **Curate the corpus before measuring it.** Look at a contact sheet. Give installation views,
   details and crops, and works in a different medium or period their own `group`. Mixed systems blur
   both. Here, wallpaper collages vs flat oils were separated.
3. **Extract with a visual check.**
   `python scripts/extract_palette.py --images work/img --meta work/img/meta.json --groups core --out work/out --debug \
   --artist "<name>" --artist-url <artist site> --source-url <gallery URL>`
   Open `work/out/debug/*.png` (original | quantised) and confirm that walls are gone, pale paint
   is kept and accents survive. Tune with `references/method.md`. Re-runs reuse the per-image cache.
4. **Choose the merge threshold deliberately.** Compare `--merge-de 9/11/13` and pick the coarsest
   setting that keeps paints the artist clearly treats as different (e.g. lemon vs golden yellow).
5. **Name the colours.** Auto names are rough. Write `names.json` (`{"#hex": {"name","family"}}`)
   from what you see in `report.png`, then run `python scripts/apply_names.py work/out names.json`
   and `python scripts/render_report.py work/out`.
6. **Write the style guide.** Use `references/helen-beard-portraiture.md` as the template:
   headline findings → palette table → proportions → value structure → adjacency (workhorse,
   signature, avoid, junctions) → palette selection → eras → generative recipe → tokens → caveats.
   Quote numbers from the JSON with their intervals.
7. **Build the visual guide.** Write `findings.json` (headline, lede, rules with colour chips, caveats;
   see `data/helen-beard-portraiture/findings.json`), make an original hero with `generate.py compose`,
   then `python scripts/build_page.py --data work/out --findings findings.json --hero comp.svg --out guide.html`.
   This gives a self-contained interactive page with palette, a next-to explorer, matrix, pairs, a
   null-model test, eras and tokens. Publish or share that page.

## Interpreting results: what makes the guide worth reading

- **Lead with what beats the null.** `adjacency.json → contrast` and `→ selection` compare the
  real work with random placement and random palettes. If a habit matches the null (the usual case
  for "she uses complementary colours"), say plainly that the palette, not placement, produces it.
  The Beard analysis found exactly that. The rules that survive (one dark anchor, cool tonal
  ladders, neutrals as a set) are the useful part.
- **Separate three questions.** Which borders are common (share), which pairs are placed together
  deliberately (placement lift with CI), and which paints are chosen together (co-occurrence).
  They give different answers.
- **Respect sparse evidence.** Only call a pair "signature" or "avoid" if its 90% CI excludes 1 and
  it appears in ≥3 works. Mention era confounds for co-occurrence.
- Photo colour is ±5 ΔE00. Say so once in caveats; don't hedge every number.

## Using the model generatively

- `palette` samples a real canvas's area profile and its dark-anchor and neutral counts, then draws
  paints by era-weighted frequency × co-occurrence lift. It forbids near-duplicates (ΔE00 < 12),
  so substitutes don't stack.
- `compose` builds original layered organic shapes and anneals paint→region assignments to maximise
  learned placement lift and hit the area profile. `same_colour_touches` > 0 means two shapes
  merged into one field, which is fine. Increase `--iters` for tighter area matching.
- Outputs are abstract and original. Don't use the tools, or the analysis, to recreate a specific
  artwork, its figures or its composition. If someone asks for a copy of a particular painting,
  offer an original piece that uses the colour system instead.

## Credit the artist

The palette is the artist's work, even when the output is just numbers, so every output that leaves the
session carries a credit. A good credit has four parts:

1. **The artist's name**, linked to their own site.
2. **A © line**: "Artworks © <artist>".
3. **The source**: the page the images came from.
4. **Independence**: "Independent study; not affiliated with or endorsed by the artist."

The scripts handle most of this:
- **Extraction:** pass `--artist`, `--artist-url` and `--source-url` to `extract_palette.py`. It writes a
  `credit` block into `palette.json` and `adjacency.json`.
- **Downstream:** `render_report.py`, `build_page.py`, `generate.py` and `stylize.py` read that block. They put it in the
  report footer, the page hero and footer, palette JSON, and a `<desc>` in every generated SVG.
- **Written guides:** for a guide written by hand, open it with a credit block like the one at the top of
  `references/helen-beard-portraiture.md`.
- **Bundled Helen Beard data:** keep `CREDITS.md` with it.

Generated compositions are original work. Describe them as "made with a colour model derived from <artist>'s
work". Never present them as the artist's work, or as endorsed by the artist. Keep downloaded images out of
repositories and published pages; share swatches, numbers and new work instead.

## Files

- `CREDITS.md`: credit for the bundled Helen Beard data; keep it with that data.
- `scripts/extract_palette.py`: full analysis (palette, adjacency, bootstrap, selection test).
  `--report` renders `report.png`.
- `scripts/generate.py`: `neighbors` · `palette` · `compose`.
- `scripts/stylize.py`: render a photo as flat fields in the corpus palette (imports `generate.py`).
- `scripts/build_page.py`: interactive HTML style guide from a dataset + `findings.json` + hero SVG.
- `scripts/fetch_gallery.py`, `scripts/apply_names.py`, `scripts/render_report.py`,
  `scripts/colorlib.py` (Lab, ΔE2000, k-means, mat detection).
- `references/method.md`: pipeline details, JSON fields, tuning table. Read it when extracting a
  new corpus.
- `references/helen-beard-portraiture.md`: the finished style guide; also the template for new ones.
- `data/helen-beard-portraiture/`: `palette.json`, `adjacency.json`, `per_image.json`,
  `names.json`, `findings.json`, `report.png`, `hero.svg` (generated, original) and
  `style-guide.html` (the built page). `data/helen-beard-early/` holds the same data files for the
  early works.
