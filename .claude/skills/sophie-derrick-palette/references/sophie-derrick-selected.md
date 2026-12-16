# Sophie Derrick: colour style guide

> **Credit.** Paintings by **Sophie Derrick** (<https://www.sophiederrickart.com>). Artworks © Sophie Derrick.
> Colour data measured from photographs published at
> <https://www.sophiederrickart.com/selected-works/project-one-ephnc-pzphe> ("Recent Work 2020-26").
> Independent study; not affiliated with or endorsed by the artist. No images of her work are included.
> Paint names are descriptive labels added during the analysis, not hers.

**Corpus:** 26 panels in 9 series (Tulip, Colour Me Happy, Laid Bare, Free'd Feint, Sheer Nothingness, Space
Girl, Earthly Origin, Apricity, The Space Between). Each is a head and shoulders built from impasto daubs, set
against one flat ground colour. 20 panels split cleanly into ground and head; 2 are cut-outs with no ground;
4 near-white ones could not be split (see Caveats). The 45 paints below are measured from the heads only.

Data: `data/sophie-derrick-selected/` (`palette.json`, `adjacency.json`, `per_panel.json`, `panels.json`).
Interactive version: `data/sophie-derrick-selected/style-guide.html`. One-page summary: `report.png`.

## Contents
1. The rules in one paragraph
2. Rules that beat chance
3. Grounds
4. Paints by family
5. What goes next to what
6. Avoided borders and kept-apart paints
7. Series palettes
8. Proportions of a typical panel
9. Recipe
10. Caveats
11. How the numbers were made

## 1. The rules in one paragraph

One flat ground, about 30% of the panel. A head built from about 13 paints, with a white base making up about a
fifth of it. Neighbouring daubs are tints and shades of one hue: 71% of borders are within 45° of hue,
against 29% by chance. Contrast comes from a moderate value step (8–20 L*), not from a hue jump. Warm touches
warm; warm and cool meet through white. Contrasting paints share a head but are kept apart. The ground sets
the key: heads on pale grounds are pale, heads on deep grounds are darker and earthier.

## 2. Rules that beat chance

"Chance" means the same paints, at the same areas, placed at random. Each figure is a share of all
borders between paints in the heads.

| Rule | Observed | By chance |
|---|---|---|
| Borders within 45° of hue (same hue or analogous) | 71% | 29% |
| Complementary borders (150–180°) | 2.4% | 10.9% |
| Lightness step 8–20 L* | 47% | 35% |
| Lightness step above 40 L* | 4.5% | 9.5% |
| Warm–cool borders | 9% | 20% |
| Warm–warm borders | 30% | 23% |
| Median ΔE00 across a border | 16.3 | 27.6 |

**The ground sets the key.** Each head was given another panel's ground 2,000 times:

| Test | Real | Shuffled grounds (median, 90% range) | Verdict |
|---|---|---|---|
| Lightness gap between head and ground (L*) | 16.1 | 19.8 (17.8–21.8) | Real is lower than 99.8% of shuffles: strong |
| Mean ΔE00 from ground to the head's paints | 29.9 | 32.3 (30.9–33.6) | Lower than 99.6%: strong |
| Share of the head's colour within 30° of the ground's hue | 17.5% | 12.2% (8.1–16.8%) | Higher than 97%: weaker |
| Share of the head's colour opposite the ground (>120°) | 40.9% | 39.2% | No effect |
| Head paints within ΔE00 12 of the ground | 7.3% | 7.8% | No effect |

So the head echoes the ground's **value and overall colour distance**, and to a lesser degree its hue. It
doesn't use the ground's complement as a foil, and it doesn't repeat the ground colour itself.

## 3. Grounds

24 grounds over 24 panels (cut-outs have none). 15 are pale, L* 77 or above (lilac, pink, sky blue, mint,
neon green, aqua, cornflower blue, salmon, blush, white); 5 are mid, L* 54–68 (rose, salmon, blue-grey,
blue, dusk blue); 4 are deep, L* below 40 (indigo ×2, forest green, olive). Ground share is measured on the
20 cleanly split panels.

| Work | Series | Ground | Hex | Share of panel |
|---|---|---|---|---|
| Tulip Indigo #15 | Tulip | indigo | `#1a1436` | 30% |
| Tulip - Lilac | Tulip | lilac | `#e6e5fd` | 28% |
| Tulip - Lilac & Olive (lilac panel) | Tulip | lilac | `#e5e9fd` | 26% |
| Tulip - Lilac & Olive (olive panel) | Tulip | olive | `#485543` | 21% |
| Colour Me Happy - Cornflower Blue | Colour Me Happy | cornflower blue | `#95c2fd` | 26% |
| Colour Me Happy - Mint | Colour Me Happy | mint | `#98c7bd` | 30% |
| Colour Me Happy Collection (salmon) | Colour Me Happy | salmon | `#fdb7b0` | 18% |
| Colour Me Happy Collection (blue) | Colour Me Happy | blue | `#7789b7` | 28% |
| Laid Bare pair (blue-grey) | Laid Bare | blue-grey | `#6a959e` | 31% |
| Laid Bare pair (salmon) | Laid Bare | salmon | `#d0888c` | 31% |
| Sheer Nothingness (1) | Sheer Nothingness | white | `#d0d3e2` | – |
| Sheer Nothingness (2) | Sheer Nothingness | white | `#d0d8e1` | – |
| Sheer Nothingness (3) | Sheer Nothingness | white | `#c7d0df` | – |
| Laid Bare Collection (salmon) | Laid Bare | salmon | `#e3b1b2` | 26% |
| Laid Bare Collection (pale aqua) | Laid Bare | pale aqua | `#9dc9d5` | 25% |
| Laid Bare Collection (blush) | Laid Bare | blush | `#dfdde1` | – |
| Earthly Origin - Dusk Blue | Earthly Origin | dusk blue | `#608694` | 30% |
| Earthly Origin - Forest Green | Earthly Origin | forest green | `#282f2d` | 35% |
| Earthly Origin - Rose | Earthly Origin | rose | `#da968d` | 32% |
| Tulip - Indigo | Tulip | indigo | `#2a2838` | 37% |
| Apricity Pink | Apricity | pink | `#ffc5d3` | 31% |
| Apricity Blue | Apricity | sky blue | `#a4f9ff` | 35% |
| Apricity Neon | Apricity | neon green | `#99e9b1` | 41% |
| The Space Between - Slip | The Space Between | aqua | `#84d8d0` | 40% |

## 4. Paints by family

Share of all heads = area of that paint over all head area in the corpus. **Outline lift** = how much more
often the paint sits on the head's outline (5 px band next to the ground) than its area predicts. Greyed
and dark paints score high (dusty teal, mauve grey, powder blue, green-black, navy) and lemon, coral, crimson
and gold ochre low. Treat this column with care: a photographed edge blends figure into ground, which
creates greyish in-between colours, so part of the high scores is the camera, not the painter. Hexes are
photographed colour: treat as ±5 ΔE00.

| Family | Paint | Hex | Share of all heads | Panels (of 26) | Outline lift |
|---|---|---|---|---|---|
| white | titanium white | `#d6d7e1` | 15.1% | 21 | 1.09 |
| white | warm shadow | `#bba7a2` | 6.5% | 11 | 0.97 |
| white | cream | `#e1dbc5` | 5.8% | 11 | 0.75 |
| white | cool shadow | `#aeb1b0` | 1.2% | 6 | 1.06 |
| pink-red | blush | `#e6bbce` | 8.6% | 18 | 0.84 |
| pink-red | rose pink | `#d594a0` | 5.0% | 14 | 1.27 |
| pink-red | raspberry | `#c85f8a` | 1.3% | 5 | 0.67 |
| pink-red | terracotta | `#b36a61` | 1.1% | 3 | 0.98 |
| pink-red | crimson | `#c5354d` | 1.1% | 4 | 0.48 |
| pink-red | brick | `#804944` | 0.5% | 3 | 1.15 |
| pink-red | mulberry | `#894562` | 0.1% | 1 | 1.00 |
| orange-earth | gold ochre | `#cb9053` | 3.6% | 14 | 0.48 |
| orange-earth | salmon | `#d78e79` | 2.8% | 12 | 1.24 |
| orange-earth | burnt umber | `#7d5942` | 2.7% | 12 | 0.97 |
| orange-earth | tan | `#9f7d63` | 2.5% | 7 | 0.72 |
| orange-earth | biscuit | `#debfa5` | 1.9% | 8 | 0.57 |
| orange-earth | coral | `#d46747` | 0.8% | 4 | 0.44 |
| orange-earth | vermilion | `#ad4628` | 0.7% | 3 | 0.51 |
| orange-earth | dark ochre | `#916023` | 0.2% | 1 | 0.81 |
| yellow | lemon | `#edd57d` | 6.5% | 18 | 0.35 |
| yellow | straw | `#c8b183` | 3.5% | 17 | 0.65 |
| yellow | golden yellow | `#e5ab27` | 0.4% | 2 | 0.62 |
| yellow | olive ochre | `#655a27` | 0.3% | 1 | 0.71 |
| green | forest green | `#455a3f` | 2.1% | 9 | 1.29 |
| green | sap green | `#6d865b` | 1.0% | 4 | 0.66 |
| green | sage | `#89a478` | 0.6% | 3 | 0.61 |
| teal-aqua | aqua | `#8ed3d5` | 4.1% | 12 | 1.29 |
| teal-aqua | dusty teal | `#7ba39d` | 1.1% | 6 | 2.06 |
| blue | powder blue | `#99bde1` | 3.8% | 9 | 1.76 |
| blue | cobalt | `#5e84c1` | 1.9% | 11 | 1.10 |
| blue | navy | `#39496f` | 1.0% | 6 | 1.62 |
| blue | slate blue | `#778297` | 0.6% | 3 | 1.29 |
| violet | orchid | `#df93c5` | 2.5% | 8 | 0.64 |
| violet | lilac | `#bfb6d9` | 2.5% | 8 | 0.80 |
| violet | dusty mauve | `#a3869b` | 0.7% | 3 | 1.42 |
| violet | magenta | `#ce69c8` | 0.3% | 2 | 0.82 |
| violet | plum | `#614e65` | 0.1% | 1 | 1.00 |
| dark | green-black | `#242b21` | 1.1% | 6 | 1.70 |
| dark | oxblood | `#4e332f` | 1.1% | 6 | 1.07 |
| dark | ink black | `#2c2c33` | 0.3% | 2 | 0.96 |
| grey | stone grey | `#8d9083` | 1.0% | 7 | 1.39 |
| grey | mauve grey | `#847074` | 0.5% | 3 | 1.95 |
| grey | charcoal | `#494c4f` | 0.5% | 3 | 1.29 |
| grey | graphite | `#686b73` | 0.5% | 4 | 1.41 |
| grey | grey teal | `#657b77` | 0.4% | 2 | 1.29 |

**White family** (titanium white, cream, warm and cool shadow) is a median 21% of a head, and a white-family
paint is the largest in 14 of 26 heads. Titanium white is in 21 of 26. "Warm shadow" and "cool shadow" are
mostly white in shadow on the impasto ridges, not separate paints: count them with white when planning.

## 5. What goes next to what

**Placement lift** = how often two paints touch, divided by how often they would if every daub were placed at
random given its area. Above 1: she puts them together. The 90% range comes from resampling panels.

### Signature neighbours (high lift, seen in at least 4 panels)

| Pair | Placement lift [90% CI] | Share of borders | Panels touching / together | ΔE00 · ΔL · Δhue |
|---|---|---|---|---|
| burnt umber + tan | 4.56× [3.62–5.55] | 1.97% | 6 / 6 | 14.1 · 14.0 · 6.2 |
| warm shadow + tan | 2.77× [2.27–3.37] | 2.60% | 6 / 6 | 15.9 · 14.9 · 27.3 |
| rose pink + blush | 3.20× [2.27–4.03] | 2.49% | 8 / 9 | 10.9 · 11.9 · 20.2 |
| straw + lemon | 3.51× [2.81–4.22] | 1.45% | 10 / 12 | 11.8 · 12.4 · 7.1 |
| green-black + forest green | 4.30× [2.99–5.02] | 0.90% | 6 / 6 | 16.3 · 19.1 · 0.9 |
| gold ochre + straw | 3.70× [2.57–4.71] | 1.09% | 8 / 9 | 12.8 · 8.8 · 18.4 |
| coral + salmon | 5.04× [2.94–6.23] | 0.80% | 4 / 4 | 11.0 · 9.6 · 1.3 |
| blush + orchid | 3.46× [1.67–4.11] | 3.01% | 5 / 5 | 11.6 · 10.0 · 9.4 |
| cobalt + powder blue | 3.15× [2.3–4.11] | 0.92% | 6 / 6 | 17.5 · 20.5 · 16.8 |
| lemon + cream | 2.20× [1.47–3.79] | 2.83% | 8 / 9 | 15.3 · 1.8 · 3.2 |
| aqua + dusty teal | 2.90× [2.08–3.54] | 0.73% | 4 / 4 | 13.6 · 16.3 · 15.2 |
| lilac + titanium white | 2.26× [1.46–2.59] | 2.53% | 8 / 8 | 12.7 · 10.4 · 14.7 |
| forest green + stone grey | 3.36× [2.1–4.19] | 0.57% | 5 / 6 | 25.1 · 23.5 · 18.3 |
| navy + cobalt | 4.69× [1.86–6.13] | 0.66% | 4 / 4 | 22.8 · 23.6 · 5.7 |

Almost every signature pair is a **ladder**: one hue, a lighter and a darker version (ΔL 9–24, Δhue under
30°). The exceptions are lemon + cream (same lightness, a hue-free step to white) and forest green + stone
grey (a green into its own grey).

### Most common borders (by share of all borders)

| Pair | Placement lift [90% CI] | Share of borders | Panels touching / together | ΔE00 · ΔL · Δhue |
|---|---|---|---|---|
| titanium white + warm shadow | 1.34× [1.16–1.63] | 3.48% | 8 / 8 | 15.4 · 16.1 · 109.8 |
| blush + orchid | 3.46× [1.67–4.11] | 3.01% | 5 / 5 | 11.6 · 10.0 · 9.4 |
| lemon + cream | 2.20× [1.47–3.79] | 2.83% | 8 / 9 | 15.3 · 1.8 · 3.2 |
| titanium white + cream | 0.84× [0.68–1.33] | 2.77% | 7 / 7 | 14.9 · 1.2 · 169.8 |
| warm shadow + tan | 2.77× [2.27–3.37] | 2.60% | 6 / 6 | 15.9 · 14.9 · 27.3 |
| titanium white + blush | 1.33× [1.07–1.81] | 2.59% | 13 / 13 | 16.1 · 6.1 · 60.6 |
| lilac + titanium white | 2.26× [1.46–2.59] | 2.53% | 8 / 8 | 12.7 · 10.4 · 14.7 |
| rose pink + blush | 3.20× [2.27–4.03] | 2.49% | 8 / 9 | 10.9 · 11.9 · 20.2 |
| burnt umber + tan | 4.56× [3.62–5.55] | 1.97% | 6 / 6 | 14.1 · 14.0 · 6.2 |
| rose pink + warm shadow | 1.40× [0.83–2.21] | 1.46% | 5 / 6 | 13.8 · 2.0 · 28.9 |

### Three-paint junctions (places where three paints meet)

| Three-paint junction | Panels |
|---|---|
| burnt umber · warm shadow · tan | 5 |
| lilac · titanium white · orchid | 2 |
| lemon · cream · biscuit | 4 |
| titanium white · warm shadow · tan | 6 |
| cream · warm shadow · biscuit | 2 |
| titanium white · lemon · cream | 3 |
| titanium white · cream · cool shadow | 2 |
| blush · warm shadow · orchid | 1 |
| rose pink · titanium white · blush | 5 |
| burnt umber · titanium white · warm shadow | 4 |

## 6. Avoided borders and kept-apart paints

### Share a head, avoid touching

These pairs are in the same head often, but touch far less than chance. White or a bridging tint sits between
them. Most are hue jumps over 85° at similar lightness.

| Pair | Placement lift [90% CI] | Share of borders | Panels touching / together | ΔE00 · ΔL · Δhue |
|---|---|---|---|---|
| lemon + blush | 0.14× [0.07–0.3] | 0.15% | 0 / 13 | 37.5 · 5.5 · 106.0 |
| lemon + powder blue | 0.24× [0.17–0.32] | 0.11% | 1 / 9 | 43.5 · 10.3 · 166.1 |
| rose pink + lemon | 0.23× [0.16–0.38] | 0.07% | 0 / 8 | 38.2 · 17.5 · 85.8 |
| titanium white + gold ochre | 0.28× [0.18–0.4] | 0.18% | 1 / 10 | 31.0 · 21.8 · 141.1 |
| lemon + warm shadow | 0.23× [0.14–0.4] | 0.10% | 0 / 7 | 25.7 · 15.5 · 56.8 |
| lemon + orchid | 0.19× [0.1–0.41] | 0.03% | 0 / 6 | 49.8 · 15.5 · 115.4 |
| gold ochre + cobalt | 0.26× [0.19–0.41] | 0.01% | 0 / 8 | 42.8 · 9.5 · 151.6 |
| titanium white + tan | 0.33× [0.27–0.43] | 0.48% | 4 / 7 | 30.3 · 30.9 · 137.1 |
| burnt umber + blush | 0.33× [0.24–0.44] | 0.11% | 0 / 9 | 38.6 · 38.8 · 70.2 |
| powder blue + salmon | 0.30× [0.19–0.44] | 0.12% | 1 / 7 | 35.4 · 9.4 · 141.8 |

### Chosen together (share heads more than chance, placement aside)

| Pair | Co-occurrence lift [90% CI] | Panels together |
|---|---|---|
| raspberry + crimson | 3.54× [2.4–4.14] | 4 |
| green-black + brick | 2.94× [2.05–3.55] | 3 |
| navy + sage | 2.94× [1.95–3.55] | 3 |
| green-black + sage | 2.94× [1.95–3.64] | 3 |
| oxblood + brick | 2.94× [1.95–3.55] | 3 |
| dusty teal + charcoal | 2.94× [1.95–3.64] | 3 |
| green-black + graphite | 2.94× [1.9–3.64] | 3 |
| green-black + forest green | 2.52× [1.9–3.25] | 6 |

### Kept apart (rarely in the same head)

Mostly paints that belong to different series (aqua is Colour Me Happy and Apricity; tan and burnt umber are
Laid Bare and Earthly Origin). Read them as "different keys", not as a ban.

| Pair | Co-occurrence lift [90% CI] | Panels together |
|---|---|---|
| aqua + tan | 0.13× [0.1–0.21] | 0 |
| burnt umber + aqua | 0.25× [0.08–0.53] | 1 |
| cobalt + warm shadow | 0.29× [0.09–0.62] | 1 |
| forest green + aqua | 0.32× [0.11–0.7] | 1 |
| forest green + warm shadow | 0.35× [0.11–0.72] | 1 |
| burnt umber + orchid | 0.36× [0.11–0.72] | 1 |
| gold ochre + dusty teal | 0.40× [0.12–0.84] | 1 |
| green-black + lemon | 0.54× [0.14–0.87] | 2 |

## 7. Series palettes

| Series | Panels | Grounds | Leading paints (mean share of the head) | Mean chroma |
|---|---|---|---|---|
| Apricity | 3 | pink, sky blue, neon green | lemon 12%, aqua 8%, crimson 8%, blush 8%, gold ochre 7%, lilac 7% | 33.2 |
| Colour Me Happy | 4 | cornflower blue, mint, salmon, blue | powder blue 16%, titanium white 11%, aqua 10%, salmon 8%, blush 7%, lemon 6% | 22.3 |
| Earthly Origin | 3 | dusk blue, forest green, rose | titanium white 16%, blush 9%, forest green 8%, rose pink 7%, burnt umber 6%, terracotta 6% | 19.4 |
| Free'd Feint | 1 | cut-out | aqua 14%, blush 12%, lilac 11%, lemon 8%, dusty mauve 8%, warm shadow 8% | 19.4 |
| Laid Bare | 5 | blue-grey, salmon, salmon, pale aqua, blush | titanium white 29%, warm shadow 19%, tan 10%, blush 8%, rose pink 8%, burnt umber 6% | 15.8 |
| Sheer Nothingness | 3 | white, white, white | blush 23%, warm shadow 18%, lemon 11%, orchid 10%, cream 9%, aqua 8% | 24.5 |
| Space Girl | 1 | cut-out | cream 48%, titanium white 27%, lemon 11%, biscuit 9%, cool shadow 5% | 13.7 |
| The Space Between | 1 | aqua | titanium white 53%, cream 21%, orchid 13%, lilac 9%, aqua 4% | 12.8 |
| Tulip | 5 | indigo, lilac, lilac, olive, indigo | titanium white 10%, rose pink 9%, lemon 9%, gold ochre 7%, cream 6%, blush 5% | 25.7 |

Apricity is the most saturated: lemon, aqua and crimson on bright pastel grounds. Laid Bare is the quietest:
white, warm shadow, tan and blush on salmon and pale aqua. Earthly Origin sets forest green and burnt umber
against blush and rose pink on darker grounds. Tulip has the widest range of grounds, from indigo to lilac.

## 8. Proportions of a typical panel

| Per panel | p10 | p25 | median | p75 | p90 |
|---|---|---|---|---|---|
| Ground share of panel | 24% | 26% | 30% | 33% | 38% |
| Paints covering ≥1% of the head | 8 | 9 | 13 | 15 | 15 |
| Titanium white share of the head | 0% | 9% | 12% | 19% | 31% |
| Largest paint, share of the head | 13% | 15% | 19% | 29% | 42% |
| Top three paints | 33% | 34% | 45% | 58% | 69% |
| Connected daub regions | 41 | 54 | 70 | 74 | 79 |
| Head mean chroma (C*) | 15 | 18 | 22 | 26 | 30 |
| Ground chroma (C*) | 6 | 11 | 17 | 27 | 29 |
| Ground lightness (L*) | 23 | 58 | 78 | 85 | 91 |

No paint dominates: the largest covers a median 19% of the head, and the top three under half.

## 9. Recipe

1. Pick one flat ground and give it about 30% of the panel; pale pastel or deep, never patterned.
2. Key the head to it: pastel heads on pale grounds, deeper earths and greens on dark ones. Repeat the
   ground's hue in about a fifth of the head's colour, but don't repeat the ground colour itself.
3. Lay a white base, about a fifth of the head, and build on it with 10–15 paints.
4. Set daubs in ladders: the same hue a value step lighter or darker (blush beside rose pink, straw beside
   lemon, powder blue beside cobalt).
5. Keep warm against warm and cool against cool; let white carry the change between them.
6. Use contrasting pairs in the same head but don't let them touch: lemon and blush, gold ochre and cobalt,
   aqua and orchid.
7. Avoid complementary borders; they are a quarter as common as chance.

## 10. Caveats

- Colours are measured from photographs taken in different light, several of them installation shots with
  walls, reflections and glare. Treat each hex as approximate (±5 ΔE00). Metallic gold reads as amber or
  straw.
- White paint photographs as pale grey, and white in shadow as grey or warm grey.
- 26 panels from one page of the artist's site (two duplicate collection shots removed). Many pairs appear in
  only 3–6 panels: tendencies with 90% bootstrap intervals, not laws.
- The ground/figure split is automatic. It failed on the three white Sheer Nothingness panels and one blush
  Laid Bare panel, where white paint matches the ground; those four are left out of ground-share and outline
  figures but kept in the paint palette. Cut-out pieces (Free'd Feint, Space Girl) have no ground.
- Paints along the outline sit closer to the ground's colour than the rest of the head (ΔE00 24 against 32,
  in all 20 split panels). Part of this is the photograph blending the edge, so it is not offered as a rule.
- Shuffling grounds tests whether ground and head were chosen together. With 24 grounds it detects strong
  habits only, and it cannot separate her choice of ground from the lighting of each photo.

## 11. How the numbers were made

See `references/method.md`.
