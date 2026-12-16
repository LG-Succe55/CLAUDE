# Helen Beard — Portraiture: colour style guide (derived)

> **Credit.** All paintings analysed here are by **Helen Beard** (<https://www.helenbeard.art>).
> Artworks © Helen Beard. The colour data was measured from photographs she published at
> <https://www.helenbeard.art/portraiture-1>. This is an independent study: it is not affiliated with or
> endorsed by the artist, and it contains none of her images. Keep this credit with any part of this guide
> you share or publish.

Derived by `scripts/extract_palette.py` from the 69 images on helenbeard.art/portraiture-1. The **core
model is built from 62 oil works (2010–2023)**. The 7 acrylic-and-wallpaper works (1999–2009) follow a
different system and are kept as their own dataset (`data/helen-beard-early/`), summarised in §9.

This is an analysis of published photographs, not the artist's own specification. Colour names are
descriptive labels added during curation. Use it to understand the colour system and to make original
work; don't use it to reproduce specific paintings.

Contents: 1 Headline findings · 2 Palette · 3 Proportions · 4 Value structure · 5 Adjacency ·
6 Palette selection · 7 Era profiles · 8 Generative recipe · 9 Early works · 10 Tokens · 11 Caveats

---

## 1. Headline findings (read these first)

1. **The palette carries the style; placement statistics mostly don't.** Once a canvas's palette is
   fixed, boundary contrast matches random placement almost exactly: median neighbour ΔE00 is 38.9
   observed against 38.8 under the area null, and the ΔL and hue-angle distributions are within 1–3
   points. Palette-level metrics also sit at the 39th–62nd percentile of random canvases drawn from the
   same 40 paints, including iso-luminant share, complementary share, value range and hue-family count.
   **The 40 paints are pre-harmonised, and almost any 8-paint draw at her proportions "looks right".**
   The distinctive decisions are the few rules below.
2. **One dark anchor per canvas.** Exactly one dark field (L\* < 28, ≥2% area) appears in 50% of
   canvases against 39% for random palettes. Three or more appear in 6% against 13%. The near-blacks
   (mulberry black, warm black, midnight, slate navy) and navy are substitutes: they almost never
   share a canvas (co-occurrence lift 0.11–0.14).
3. **Lilac is the hub.** It is in 40 of 62 works and is involved in 15% of all edge length, the most
   of any paint. Its main neighbours are ochre, golden yellow, magenta plum, crimson, lemon and mauve.
   Ochre is the second hub (31 works, 13% of edges).
4. **Cool families form tonal ladders; warm families don't.** Two or three values of one cool hue are
   placed touching at 2–3× chance (mauve│lilac, teal│spruce, cornflower│cobalt│navy). Same-hue warm
   pairs are avoided or substituted (ochre│lemon lift 0.79, crimson│vermilion 0.83; ochre/biscuit and
   vermilion/blush rarely share a canvas). The exception is terracotta│vermilion.
5. **Neutrals arrive as a set, not a sprinkle.** 64% of canvases have no light or mid neutral field
   (bone, grey, slate; ≥2% area) at all, against 52% for random palettes. When neutrals appear, bone│warm black is the single most common border in the
   corpus (1.6% of all edges, lift 4.4): a linework/pattern device (stripes, stockings, teeth, nails).
6. **Mid-chroma, not neon.** Mean canvas chroma is 37 (IQR 31–41) and mean lightness 52. The
   saturated poles (vermilion C67, golden yellow C71, lemon C68, grass green C62) are always set against
   dusty pastels (lilac C23, mint C16, cornflower C25).

---

## 2. Palette — 40 paints in 7 families

Area = mean share of canvas across the 62 works (each work weighted equally). Works = canvases where
the paint covers ≥0.5%. Role comes from the median area when present: field ≥12%, secondary 4–12%,
accent <4%. Treat `-rare` paints (in only 1–2 works) as outliers, not vocabulary.

| Family | Colour | Hex | L / C / h° | Canvas area | Works (of 62) | Role |
|---|---|---|---|---|---|---|
| **violet-magenta** (18%) | lilac | `#caa6c8` | 72 / 23 / 328 | 7.0% | 40 | secondary |
|  | mauve | `#a46b9e` | 53 / 36 / 329 | 5.2% | 22 | secondary |
|  | magenta plum | `#90417b` | 40 / 44 / 337 | 3.6% | 25 | secondary |
|  | aubergine | `#502b54` | 24 / 30 / 324 | 2.6% | 11 | secondary |
| **yellow-earth** (17%) | ochre | `#ab812b` | 57 / 51 / 81 | 6.4% | 31 | secondary |
|  | lemon | `#e4ce44` | 82 / 68 / 96 | 4.8% | 26 | secondary |
|  | golden yellow | `#daab1b` | 72 / 71 / 86 | 4.3% | 27 | secondary |
|  | biscuit | `#d2af7a` | 73 / 32 / 80 | 1.3% | 9 | secondary |
|  | raw umber | `#564427` | 30 / 21 / 80 | 0.0% | 1 | accent-rare |
|  | khaki | `#9b947d` | 61 / 13 / 95 | 0.0% | 1 | accent-rare |
| **red-pink** (21%) | crimson | `#9c2029` | 34 / 57 / 29 | 5.5% | 24 | field |
|  | vermilion | `#c84b26` | 49 / 67 / 44 | 5.3% | 26 | secondary |
|  | raspberry | `#c4485b` | 48 / 53 / 17 | 2.5% | 15 | secondary |
|  | blush | `#e6bcac` | 79 / 19 / 47 | 2.1% | 11 | secondary |
|  | salmon | `#eb9691` | 70 / 35 / 27 | 2.0% | 5 | field |
|  | dusty rose | `#be9d94` | 67 / 15 / 40 | 1.5% | 10 | secondary |
|  | terracotta | `#8c5041` | 41 / 31 / 40 | 1.5% | 6 | field |
|  | claret | `#721d3c` | 26 / 39 / 3 | 0.6% | 5 | secondary |
| **teal-green** (17%) | mint | `#a3cec3` | 80 / 16 / 177 | 4.7% | 23 | secondary |
|  | teal | `#4e9b98` | 59 / 25 / 192 | 3.0% | 15 | secondary |
|  | grass green | `#368a27` | 51 / 62 / 136 | 1.9% | 6 | field |
|  | spruce | `#144239` | 25 / 18 / 177 | 1.6% | 9 | secondary |
|  | leaf green | `#629e5f` | 60 / 42 / 140 | 1.4% | 7 | secondary |
|  | bottle green | `#2f6c4f` | 41 / 29 / 159 | 1.2% | 9 | secondary |
|  | petrol | `#1f5e6c` | 37 / 20 / 223 | 1.2% | 6 | secondary |
|  | turquoise | `#60b7bc` | 69 / 27 / 202 | 1.0% | 9 | accent |
|  | pea green | `#a7bf5a` | 74 / 53 / 116 | 0.7% | 5 | secondary |
|  | olive | `#415729` | 34 / 30 / 126 | 0.6% | 7 | accent |
| **blue** (12%) | cerulean | `#3987b0` | 53 / 30 / 249 | 4.6% | 15 | field |
|  | cornflower | `#87a7d1` | 68 / 25 / 268 | 3.3% | 17 | secondary |
|  | cobalt | `#2f56a1` | 38 / 46 / 286 | 2.1% | 11 | secondary |
|  | navy | `#172e6c` | 21 / 42 / 292 | 1.8% | 13 | secondary |
| **dark-anchor** (10%) | mulberry black | `#421f2a` | 17 / 18 / 2 | 3.7% | 19 | field |
|  | warm black | `#261e20` | 12 / 4 / 8 | 2.3% | 19 | secondary |
|  | midnight | `#171d33` | 11 / 16 / 287 | 2.3% | 12 | secondary |
|  | slate navy | `#243744` | 22 / 11 / 253 | 1.9% | 11 | secondary |
| **neutral** (4%) | bone | `#d8d3c5` | 85 / 8 / 96 | 2.5% | 24 | accent |
|  | concrete grey | `#8e8d90` | 59 / 1 / 305 | 1.5% | 14 | secondary |
|  | slate | `#6e7686` | 49 / 10 / 275 | 0.1% | 2 | secondary |
|  | charcoal | `#595159` | 36 / 5 / 326 | 0.0% | 1 | accent-rare |

**Backbone 14** (ranked by √(area × frequency)): lilac, ochre, vermilion, crimson, lemon, golden
yellow, mauve, mint, magenta plum, mulberry black, cerulean, bone, cornflower, teal. These alone
reconstruct most canvases.

---

## 3. Proportions (per canvas, p10 / p25 / **p50** / p75 / p90)

| Measure | Value |
|---|---|
| Paints covering ≥1% | 7 / 7 / **8** / 9 / 10 |
| Largest field | 22% / 25% / **28%** / 35% / 40% |
| Top-3 fields combined | 55% / 59% / **68%** / 80% / 84% |
| Connected regions (≥0.2% area) | 10 / 13 / **15** / 20 / 25 |
| Mean lightness L\* | 44 / 49 / **52** / 58 / 63 |
| Mean chroma C\* | 29 / 31 / **37** / 41 / 45 |

So a typical canvas has 8 paints and about 15 shapes. One paint takes roughly a quarter to a third of
the surface, three paints take two-thirds, and the remaining five share the last third, with 1–3 of
them as small accents (<3%).

---

## 4. Value structure

- **Dark anchor**: at least one in 89% of works; dark area per canvas median 15% (IQR 7–24%).
- **Light field** (L\* > 76): median 10% of canvas (IQR 1–24%); 32% of works have none.
- Border lightness contrast: 15% of edge length is near-iso-luminant (ΔL < 8). Examples include lilac│golden
  yellow (ΔL 0.1), cornflower│dusty rose (ΔL 0.1), mauve│ochre (ΔL 3.7) and ochre│raspberry
  (ΔL 8.2). These "vibrating" equal-value edges are a visible signature. They occur at the rate the
  palette implies, so the pull comes from *which paints* she mixes, not from placement.

---

## 5. Adjacency — what sits next to what

Method: each canvas becomes a label map of global paints. Boundary pixel pairs are counted at a 3 px
offset after a majority filter, so anti-alias bands don't create false neighbours. **Lift** =
observed boundary share ÷ the share expected if the canvas's paints were placed at random given their
areas. Each work counts once. The 90% intervals are bootstrapped over canvases (300 resamples). A
pair is listed only if it borders in ≥3 works.

### 5a. Workhorse borders (the most edge length in the corpus)

| Pair | Share of all edges | Lift |
|---|---|---|
| bone │ warm black | 1.56% | 4.38 |
| ochre │ lilac | 1.36% | 1.10 |
| cobalt │ ochre | 1.12% | 1.95 |
| lilac │ golden yellow | 1.10% | 1.66 |
| magenta plum │ lilac | 1.10% | 1.02 |
| crimson │ lilac | 1.05% | 0.96 |
| ochre │ magenta plum | 1.01% | 0.84 |
| lilac │ lemon | 1.00% | 1.58 |
| mauve │ lilac | 0.86% | 2.11 |
| lilac │ vermilion | 0.84% | 0.79 |

### 5b. Signature neighbours (lift CI lower bound > 1)

| Pair | Lift [90% CI] | Works touching / sharing | ΔL | Δh° |
|---|---|---|---|---|
| mauve │ lilac | 2.11 [1.56–3.03] | 9 / 13 | 19 | 2 |
| cobalt │ turquoise | 3.05 [2.04–4.28] | 3 / 3 | 32 | 83 |
| crimson │ golden yellow | 2.00 [1.45–3.59] | 6 / 7 | 38 | 57 |
| ochre │ claret | 2.37 [1.70–2.85] | 4 / 4 | 31 | 78 |
| teal │ spruce | 3.22 [1.69–4.25] | 3 / 3 | 35 | 15 |
| mulberry black │ bone | 2.74 [1.46–5.02] | 5 / 7 | 68 | 94 |
| bone │ warm black | 4.38 [1.16–9.08] | 5 / 13 | 72 | 89 |
| cobalt │ ochre | 1.95 [1.15–5.14] | 5 / 6 | 19 | 156 |
| cornflower │ dusty rose | 1.78 [1.23–4.12] | 3 / 4 | 0 | 132 |
| cornflower │ magenta plum | 1.58 [1.16–2.78] | 8 / 10 | 28 | 69 |
| olive │ lemon | 2.27 [1.33–4.15] | 3 / 3 | 48 | 30 |
| ochre │ raspberry | 2.05 [1.21–3.09] | 6 / 8 | 8 | 64 |
| cornflower │ cobalt | 2.30 [1.17–3.51] | 5 / 9 | 30 | 17 |
| mint │ concrete grey | 1.84 [1.15–2.76] | 7 / 7 | 21 | 128 |
| lilac │ lemon | 1.58 [1.10–2.43] | 8 / 14 | 10 | 128 |
| terracotta │ vermilion | 1.57 [1.21–2.01] | 3 / 4 | 8 | 4 |
| crimson │ warm black | 1.98 [1.10–2.70] | 5 / 5 | 22 | 21 |
| golden yellow │ raspberry | 2.19 [1.04–3.88] | 4 / 7 | 24 | 68 |
| ochre │ bone | 1.71 [1.06–2.73] | 9 / 13 | 28 | 15 |

The strongest-evidence signatures combine an effect size well above 1 with many works: **mauve│lilac,
crimson│golden yellow, cornflower│magenta plum, ochre│raspberry, lilac│lemon, ochre│bone,
mint│concrete grey**. Treat the 3-work pairs as tendencies.

### 5c. Share a canvas, avoid touching (lift CI upper bound < 1)

| Pair | Lift [90% CI] | Works touching / sharing |
|---|---|---|
| cerulean │ lilac | 0.40 [0.17–0.74] | 3 / 12 |
| teal │ magenta plum | 0.41 [0.17–0.95] | 1 / 7 |
| cerulean │ golden yellow | 0.60 [0.28–0.97] | 2 / 6 |
| ochre │ lemon | 0.79 [0.60–0.93] | 6 / 11 |

Cerulean is used as a *field* that frames rather than meets the pastel and yellow passages. Separate
it from lilac or golden yellow with a third paint.

### 5d. Three-colour junctions (seen in ≥3 works)

ochre · magenta plum · lilac — ochre · bone · warm black — mauve · warm black · lemon —
crimson · ochre · lilac — mulberry black · lilac · vermilion — mauve · mulberry black · lilac —
cornflower · golden yellow · vermilion — mulberry black · magenta plum · lilac —
aubergine · bone · vermilion — **mauve · ochre · lilac (5 works)** — magenta plum · lilac · warm black —
mulberry black · lilac · lemon

Pattern: a pastel (lilac) plus a warm earth or yellow plus a dark or saturated plum is the recurring
knot.

---

## 6. Palette selection — which paints share a canvas

Co-occurrence lift = P(both on the canvas) ÷ (P(a)·P(b)), bootstrapped.

**Go together (CI > 1)**: salmon + teal (3.2) and salmon + mauve (2.4), the 2023 dusk triad ·
cornflower + cobalt (2.5) + navy (2.2), the blue ladder · spruce + grass green (3.3) · blush +
grass green (2.9) · golden yellow + bottle green (2.0) · cobalt + midnight (2.7) · midnight +
turquoise (2.6) · slate navy + cerulean (2.2) · bone + warm black (1.7).

**Kept apart (CI < 1)**:
- *Dark anchors exclude each other*: mulberry black / navy (0.11), midnight / warm black (0.14), slate
  navy / warm black (0.14), mulberry black / warm black (0.44).
- *Same-hue warm substitutes*: ochre / biscuit (0.30, Δh 1°), vermilion / blush (0.30, Δh 3°), magenta
  plum / raspberry (0.34). When they do meet, they touch (lift 2.8), so they are rarely together but
  adjacent when they are.
- Some pairs reflect **era drift** rather than a rule, e.g. mauve / dusty rose (mauve peaks in 2023, dusty rose in 2017). Check
  §7 before treating a kept-apart pair as a prohibition.

---

## 7. Era profiles (mean canvas share of the top paints)

| Year (works) | Dominant paints |
|---|---|
| 2010 (2) | lilac 31% · crimson 24% · magenta plum 15% · mulberry black 12% |
| 2011 (1) | magenta plum 27% · vermilion 16% · terracotta 15% · lemon 13% · cornflower 12% |
| 2017 (11) | vermilion · golden yellow · cerulean · mint · crimson · teal (warm primaries + aqua) |
| 2018 (11) | ochre · lilac · lemon · crimson · magenta plum · leaf green · concrete grey |
| 2019 (14) | lilac · vermilion · lemon · cornflower · bone · golden yellow · mauve |
| 2020 (13) | ochre · crimson · cerulean · mauve · cobalt · lilac · mint |
| 2023 (10, untitled) | mauve 13% · salmon 12% · mulberry black 9% · teal · aubergine · ochre · terracotta |

The 2023 works are the clearest shift. They are the darkest and lowest-chroma year (mean L\* 49,
C\* 34, against 52–56 and 36–39 for 2017–2020), organised around salmon, teal and mauve with a
mulberry-black anchor. The year for the 10 untitled works is inferred from their
upload date.

---

## 8. Generative recipe (what `generate.py` implements)

```
1  pick an area profile from a real canvas (optionally one era)  → n paints, sorted areas
2  dark quota  = that canvas's dark-anchor count (usually 1)      → draw from dark paints
   neutral quota = its neutral count (usually 0)                  → draw bone/grey only if >0
3  fill the rest: P(paint) ∝ era-weighted frequency
                  × Π co_lift(paint, chosen)^0.6      (keeps sub-palettes coherent)
                  × [ΔE00 to every chosen ≥ 12]       (no near-duplicate substitutes)
4  give the big areas to paints with high field propensity (median area when present)
5  partition the canvas into ~15 organic regions; build the region adjacency graph
6  anneal paint→region: maximise Σ edge_len · clip(log placement_lift, ±1.5),
   match target areas, forbid same-paint neighbours (merge instead)
```

Hand rules, in order of evidence:

1. Choose 8 paints, with lilac or ochre as the hub.
2. Use exactly one dark anchor at 10–25% of the canvas.
3. Make one field 25–35%.
4. Pair a saturated pole with a dusty pastel.
5. Ladder cool hues; don't ladder warm ones.
6. Keep cerulean off lilac and golden yellow.
7. If neutrals appear, use bone and warm black together as linework or pattern.

---

## 9. Early works (1999–2009, acrylic + wallpaper, 7 works)

This is a different system, with no shared rule set. Paints include pale grey `#c6c2cb`, blue `#5388c4`,
black `#292c2f` (outlines, in 6/7), hot pink `#e27ebc`, aqua `#5ecabb`, dusty lilac `#c6a9c4`, white
`#ebf1f2` and oxblood `#901821`. Mean chroma is 22 against 37 in the oils, and region count is about 29
against 15 because of black contouring and wallpaper pattern. The carry-over to the oil period is
lilac and oxblood/crimson. The hot pink and aqua disappear.

---

## 10. Tokens (paints in ≥2 works)

```css
:root {
  /* violet-magenta */
  --hb-lilac: #caa6c8;
  --hb-mauve: #a46b9e;
  --hb-magenta-plum: #90417b;
  --hb-aubergine: #502b54;
  /* yellow-earth */
  --hb-ochre: #ab812b;
  --hb-lemon: #e4ce44;
  --hb-golden-yellow: #daab1b;
  --hb-biscuit: #d2af7a;
  /* red-pink */
  --hb-crimson: #9c2029;
  --hb-vermilion: #c84b26;
  --hb-raspberry: #c4485b;
  --hb-blush: #e6bcac;
  --hb-salmon: #eb9691;
  --hb-dusty-rose: #be9d94;
  --hb-terracotta: #8c5041;
  --hb-claret: #721d3c;
  /* teal-green */
  --hb-mint: #a3cec3;
  --hb-teal: #4e9b98;
  --hb-grass-green: #368a27;
  --hb-spruce: #144239;
  --hb-leaf-green: #629e5f;
  --hb-bottle-green: #2f6c4f;
  --hb-petrol: #1f5e6c;
  --hb-turquoise: #60b7bc;
  --hb-pea-green: #a7bf5a;
  --hb-olive: #415729;
  /* blue */
  --hb-cerulean: #3987b0;
  --hb-cornflower: #87a7d1;
  --hb-cobalt: #2f56a1;
  --hb-navy: #172e6c;
  /* dark-anchor */
  --hb-mulberry-black: #421f2a;
  --hb-warm-black: #261e20;
  --hb-midnight: #171d33;
  --hb-slate-navy: #243744;
  /* neutral */
  --hb-bone: #d8d3c5;
  --hb-concrete-grey: #8e8d90;
  --hb-slate: #6e7686;
}
```

---

## 11. Caveats

- **Photo, not paint.** Values come from published JPEG/WebP photos taken by several photographers
  under different lighting, so treat any hex as ±5 ΔE00. Gold leaf (Deep Stack, Inside Straight,
  Royal Flush) reads as flat tan or ochre.
- **n = 62.** Pair statistics are sparse; use the confidence intervals. "Works touching / sharing"
  of 3/3 means a strong effect from little evidence.
- **Merge threshold.** Paints were merged at ΔE00 < 11. At 13, lemon and golden yellow collapse,
  which is wrong for this artist, so 11 was chosen. Close paints (e.g. warm black vs mulberry black)
  are separate on purpose.
- **Era confound.** Co-occurrence mixes deliberate choice with period palettes. Filter by era to
  separate them.
