# Method, outputs and how to read them

## Pipeline

| Step | What happens | Why |
|---|---|---|
| Mat/wall removal | If ≥80% of a 3% border ring is one light, low-chroma colour, region-grow from the edge across pixel steps < 1.6 ΔE (3×3 smoothed), crop to the art's bounding box, and pull in 1.5% | Gallery photos sit on grey walls. Local-step growth follows wall lighting gradients but stops at the canvas edge, so pale paint touching the edge is kept |
| Per-image quantisation | CIELAB k-means (k=14) → merge clusters < 6 ΔE00 → drop clusters < 0.3% area or < 3% area with > 55% of pixels on edges → 5×5 majority filter | Flat-colour work has a small number of paints. Anti-alias bands between two paints form "fake" intermediate clusters that live on edges |
| Global palette | Pool all per-image clusters (each image weight 1), average-linkage agglomerate at ΔE00 < `--merge-de`, refine 8 rounds | One shared vocabulary across the corpus |
| Adjacency | Count unordered label pairs at a `--offset` px horizontal/vertical shift; normalise per image | Offset skips the residual 1–2 px transition band |
| Area null | Per image, expected pair share ∝ area_a·area_b | Big fields touch everything; lift corrects for that |
| Junctions | 2×2 windows (offset-spaced) containing exactly three paints | Three-colour knots |
| Co-occurrence | P(both ≥1% on a canvas) ÷ P(a)·P(b) | Palette selection, independent of placement |
| Bootstrap | 300 resamples of canvases → 90% intervals for lift and co-lift | Pair evidence is sparse in a corpus of 50–100 works |
| Selection test | Real canvases vs 2000 random canvases with the same colour counts and area profiles, drawn from the corpus palette by frequency | Tells you whether a contrast habit is a *choice* or just what the palette implies |

## Output files

- `palette.json`: `colors[]` with hex, rgb, lab, lch, name, family, `area_share` (mean canvas
  share), `image_count`, `image_frac`, `median_area_when_present`, role, `spread_de2000` (how
  tightly the member clusters agree), `by_year`, `largest_in`. Also `composition` quantiles and
  `order_by_area`.
- `adjacency.json`: K×K matrices indexed by colour id: `boundary_share`, `placement_lift`,
  `transition` (P(neighbour | colour), use it as a Markov chain), `cooccur_lift`,
  `images_adjacent`, `images_cooccur`. Ranked lists: `workhorse_pairs`, `signature_pairs`,
  `avoided_pairs`, `go_together`, `kept_apart`, `triads`. Also `contrast` (observed vs null) and
  `selection` (real vs random canvases).
- `credit` (top of `palette.json` and `adjacency.json`, written when `--artist` is given): artist,
  artist_url, source_url, copyright, statement. Every downstream output shows it.
- `per_image.json`: each work's metadata and its paints with areas.
- `report.png`: swatches, log2 lift heatmap (cell size ∝ boundary share), pair lists, credit footer.

## Reading the numbers (don't overclaim)

- **Share** answers "what borders are most common?" It is dominated by the most-used paints.
- **Lift** answers "does she put these two together more than their areas predict?" Only trust it
  when the 90% CI excludes 1 *and* `images_adjacent` ≥ 3. A lift of 3.0 from 3 of 3 works is a
  tendency, not a law.
- **Co-occurrence lift** is about palette choice and is confounded by era and series. Check
  `by_year` before calling a kept-apart pair a rule.
- **Selection test**: if `pct_of_null` is between about 0.3 and 0.7, the habit is just what the palette
  implies. Say so plainly; that is a finding, not a failure. Report what *does* beat the null.
- Hex values from photos carry about ±5 ΔE00 of photographer and lighting error. Metallic leaf reads
  as flat ochre or tan.

## Tuning

| Symptom | Fix |
|---|---|
| Two clearly different paints merged in the global palette | lower `--merge-de` (try 9–10) |
| Dozens of near-identical global colours | raise `--merge-de` (12–13) |
| Fake neighbours along every edge in debug previews | raise `--offset` to 4–5 or `--edge-drop` to 0.65 |
| Small real accents (eyes, nails) vanishing | lower `--min-area` to 0.002 |
| Painterly/gradient work (not flat colour) | adjacency still runs but means "zones"; use a lower `--max-side` (320) and raise `--local-merge` to 8 |
| Wall left in, or pale paint removed | check `--debug` previews; crop the images by hand if needed |

Always run once with `--debug` and look at `debug/*.png` (original vs quantised) before trusting
the statistics.
