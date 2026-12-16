# Method

How `scripts/extract.py` turns photographs of figure-on-ground paintings into the numbers in the style
guide. Read this when re-running the analysis, tuning a panel that fails, or explaining a figure.

## 1. Panels (`panels.json`)

One entry per painted panel. A photo can hold several panels (a diptych, a collection shot), so the
unit is the panel, not the file.

```json
{"id": "tulip-indigo-15", "file": "000.jpg", "box": [x0, y0, x1, y1],
 "title": "Tulip Indigo #15", "series": "Tulip", "ground": "indigo", "size": "100 x 150 cm",
 "cutout": false, "mask_black": false, "tol": null, "split": true}
```

- `box`: crop of the panel inside the photo, in pixels of the downloaded file. Crop tight to the painted
  surface: walls, frames and floor otherwise become "ground" or "paint".
- `ground`: a plain name for the backdrop colour; it labels the ground in every output.
- `cutout: true`: a shaped piece with no backdrop. The wall is marked ignore, and the piece is left out of
  ground statistics.
- `mask_black: true`: black glazing bars or frame lines in the crop are ignored.
- `tol`: override the ground colour tolerance (ΔE76) when the automatic split leaks into pale paint
  (lower it) or leaves ground behind (raise it).
- `split: false`: keep the panel's paints in the palette but leave it out of ground share, outline and
  ground-relation statistics. Use it when white or near-ground paint touches the silhouette and no
  tolerance separates them (white-on-white works).
- Remove duplicate shots of the same work: they double-count its pairs.

Check the split before trusting any number:
`python scripts/segment.py check --images IMG --panels panels.json --out masks.png` paints the ground
magenta. The ground should be one clean field around the head, with no magenta inside the head.

## 2. Ground and figure

`segment.py`. The ground is seeded from a border band on the top, left and right edges (not the bottom,
where the shoulders run off the panel) with a 4-cluster k-means; each edge segment keeps its own seed
colour so lighting drift across a photo doesn't break it. Candidate pixels must be within an adaptive
tolerance of their nearest seed (`clip(2 × p90 of seed spread, 7, 22)`, or `tol`) and smooth (low local
texture, which rejects impasto). The ground grows inward from the edges only across small steps (smoothed
ΔE under 2.2), then an erode/re-grow (radius 3) cuts thin channels that leaked into the head.

## 3. Paints per head

Figure pixels only, at 480 px on the long side. CIELAB k-means (k = 16), clusters within ΔE00 6 merged,
clusters under 0.4% of the head dropped, small clusters (under 3%) that mostly live along borders dropped
as anti-alias blends (`--edge-drop 0.55`), then a 5×5 majority filter. Finally, figure clusters within ΔE00 10 of the ground
that sit mostly (over 50%) within 10 px of it are moved back to the ground: these are remnants, not paint.

## 4. Corpus palette

Every panel's clusters are pooled and merged agglomeratively at ΔE00 10 into one palette (45 paints
here). Names and families come from `names.json` (curated by eye), applied with `apply_names.py`.
`role` in `palette.json` is mechanical: `base` if its median area when present is 15% or more of a head,
`daub` from 4%, `accent` below, with `-rare` for paints in fewer than 3 panels.

## 5. Adjacency

For every pair of pixels 3 px apart (right and down) that fall in different paints, count a border.
Each panel's borders are normalised to sum to 1, so every panel weighs the same, and summed over panels:
`share` is a pair's fraction of all borders. The **area null** is the share expected if the same paints, at
the same per-panel areas, were placed at random (the outer product of areas, normalised the same way).
**Placement lift** = (observed + 0.02) / (expected + 0.02). 90% intervals come from 300 bootstrap
resamples of panels (`--bootstrap`). A pair "touches" in a panel when it holds 1% or more of that panel's
borders; a paint is "present" at 0.5% or more of the head.

- **Signature**: lift interval entirely above 1 and touching in 3+ panels; ranked by
  log(lower bound) × √share, which favours pairs that are both strong and common.
- **Workhorse**: ranked by share of all borders, whatever the lift.
- **Avoided**: present together in 6+ heads and lift interval entirely below 1.
- **Co-occurrence lift**: heads holding both paints / heads expected from each paint's frequency.
  "Chosen together" has its interval above 1, "kept apart" below 1, each with 3+ heads expected.
- **Triads**: 2×2 pixel blocks at the same 3 px offset that hold exactly three paints.
- **Contrast buckets**: the border share split by hue difference, lightness difference and temperature,
  each against the same area null. Warm = chroma 12+ and hue under 105° or 330° and over; cool = chroma 12+
  otherwise; neutral = chroma under 12.

## 6. Ground and figure tests

Each test compares the real panels with 2,000 shuffles that give each head another panel's ground.
`pct_of_null` is the share of shuffles below the real value: near 0 or 1 means the ground and head were
chosen together. Tests: mean ΔE00 from ground to the head's paints, absolute lightness gap, share of head
colour within 30° of the ground's hue, share beyond 120°, share within ΔE00 12 of the ground.

**Outline lift** per paint = its share of a 5 px band next to the ground (excluding the 1 px ring touching
it) / its share of the head. Photographs blend the edge, so greyish in-between colours collect there;
treat outline figures as descriptive.

## 7. Composition

Per panel: ground share, paints covering 1%+ of the head, titanium white share, largest paint, top three,
connected regions, head mean chroma, ground chroma and lightness. Reported as p10/p25/median/p75/p90.

## Limits

- Photographs, not paint: lighting, white balance, glare and JPEG shift every hex by a few ΔE.
- The palette merges at ΔE00 10, so two close paints the artist mixed separately may be one entry.
- Lift is relative to area. A pair that is rare but always touching can have a high lift from few
  borders; check `images_adjacent` and the interval.
- 26 panels is a small corpus: series effects and ground effects are confounded.
