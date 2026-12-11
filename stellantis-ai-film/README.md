# STELLANTIS AI | INTELLIGENCE AMPLIFIED — film sources

Deterministic, procedural production of the 45 s film: approved A1 footage, then a
continuation built from vector geometry, a scripted camera and procedural animation.
No generative video is used for typography or identity-critical geometry.

**Identity:** the final wordmark is built from `source/stellantis_logo.svg`. That file was
vectorised by `vectorize_logo.py` from the official logo image supplied for this project
(`stellantis_logo_supplied.webp`). Re-rasterised, it matches the supplied artwork at 99.3% IoU.
The 60 constellation dots are fitted as exact circles; the letters are traced. The film renders
the logo white on black. If an original vector file from Stellantis brand services is
available, pass it to `build.sh` instead: nothing else changes.

## Timeline (film time)

| Time | Section | Implementation |
|---|---|---|
| 00:00–09.42 | A1, approved footage | Title tracked, inpainted and re-typeset as **GLOBAL AI DESIGN HUB** on the source motion path (`a1_retitle.py`) |
| 09.42–12.4 | Entering the network | Push into the GLOBAL AI DESIGN HUB cluster. A structured neural lattice grows out of it, and the Design hub becomes the large magenta origin node |
| 12.4–26 | Hub-to-hub journey | Ordered lattice of nodes on a gently curved sheet. Six "highways" (bundles of five twisting strands) link every pair of hubs. The camera holds at a hub while its label reads, then travels along the highway to the next hub, with pulses running ahead of it. Route: **Design (12.4) → Manufacturing (16.5) → Planning (19.9) → Supply Chain (24.2)**. The other eleven functional hubs sit in the lattice as dormant, ringed nodes. That order keeps every camera turn at or under about 42°/s |
| 26–29.6 | All hubs, interconnected | Wide shot of the whole ecosystem with all four labels. Three exchange ripples (from Design, Supply Chain, Planning) run down the highways; each receiving hub flashes and passes the exchange on to the others, so every hub feeds every other one |
| 29.2–33.2 | Central revelation + all fifteen hubs | Pullback to a wide frontal view. The sheet relaxes into one plane and the highways fade into the lattice, which turns out to be the master AI logo: the network **is** the logo. The four journey hubs are spotlit in turn (Design 29.85, Manufacturing 30.10, Planning 30.35, Supply Chain 30.60). Light then travels along the lattice from them to the other eleven hubs, lighting each in turn (30.55–31.20): Purchasing, CX & Aftermarket, HR, Prod Dev & Technology, ICT, Finance, Finco, Corp Affairs & Comms, Quality, General Counsel, Audit & Compliance. Every hub is named just outside the edge of the A (left leg left, gradient piece and right leg right), and all fifteen hold together under the one AI-logo structure |
| 33–36 | Intelligence Amplified | The camera pushes in as the lattice cells close into the solid identity, outward from all fifteen hubs; **INTELLIGENCE AMPLIFIED** appears |
| 36–41 | Transformation | Gradient piece docks and drains to white. Solid geometry SDF-morphs into the exact A. Network nodes light up, detach and migrate to the 60 official constellation dots. Letters grow outward from the A |
| 41–45 | One Stellantis | Clean hold of the wordmark, with the musical resolution in C major |

A1 runs 9.42 s, not 15 s. It plays at native speed and the extra time goes into the
entry into the network, so every later cue keeps its timestamp.

## Files (`source/`)

- `build.sh`: rebuilds everything: `./build.sh A1.mp4 source/stellantis_logo.svg out/ [1920 1080 | 3840 2160]`
- `render_cont.py`: continuation renderer (structured network, hub highways, camera track, exchange ripples, consolidation, transformation). `--cues-out` writes the hub reveal and exchange times for the score
- `vectorize_logo.py`: turns the supplied logo image into `stellantis_logo.svg`
- `logo_target.py`: loads any wordmark SVG. It classifies dots against letters geometrically and normalises the A to the AI symbol
- `logo_ai.json`: master AI logo geometry and gradient, fitted to the approved logo in B.mp4
- `a1_retitle.py`, `track_title.py`: the A1 title replacement
- `score.py`: procedural score (C minor, resolving to C major) mixed with A1's original audio; bells land on the hub reveals and on each spotlight, a rising sparkle as the other eleven hubs light, soft chimes on each exchange, all from the renderer's cue file
- `calib.py`: the fit used to produce `logo_ai.json`
- `fonts/`: Barlow (SIL Open Font License), a DIN-style face matching A1's labels

Outputs of a build: `master_1080p.mp4` (45 s, with audio), `master_1080p_no_audio.mp4`,
`continuation_1080p.mp4` (09.42–45 s), `stills/` (00:15, 00:27, 00:32, 00:36, 00:39, 00:42).
For 4K pass `3840 2160` (the A1 section is upscaled from its 1344×768 source).

Requirements: Python 3, numpy, scipy, skia-python, svgelements, opencv-python-headless, pillow, potrace (for re-vectorising only), ffmpeg.
