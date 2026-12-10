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
| 09.42–12 | Entering the network | Push into the GLOBAL AI DESIGN HUB cluster. The organic network grows out of it, and the Design hub becomes the large magenta origin node |
| 12–16.5 | GLOBAL AI DESIGN HUB | The camera leaves the Design hub and drifts along luminous strands into the web (sketch direction: looking up and to the right) |
| 16.8 / 20.6 / 23.8 | GLOBAL SUPPLY CHAIN, MANUFACTURING and HR HUBS | Glowing hub nodes with orbital rings, and environmental labels that sit in the 3D scene with depth of field. Bundled strands link every hub, and pulses run in both directions |
| 27–32 | Central revelation | Arc and pullback. The network relaxes out of its 3D field into one plane, and its nodes and strands turn out to sit inside the master AI logo: the network **is** the logo |
| 32–36 | Intelligence Amplified | Strands straighten, the cells between them close into the solid identity, **INTELLIGENCE AMPLIFIED** appears |
| 36–41 | Transformation | Gradient piece docks and drains to white. Solid geometry SDF-morphs into the exact A. Network nodes light up, detach and migrate to the 60 official constellation dots. Letters grow outward from the A |
| 41–45 | One Stellantis | Clean hold of the wordmark, with the musical resolution in C major |

A1 runs 9.42 s, not 15 s. It plays at native speed and the extra time goes into the
entry into the network, so every later cue keeps its timestamp.

## Files (`source/`)

- `build.sh`: rebuilds everything: `./build.sh A1.mp4 source/stellantis_logo.svg out/ [1920 1080 | 3840 2160]`
- `render_cont.py`: continuation renderer (organic network, hubs, camera, consolidation, transformation)
- `vectorize_logo.py`: turns the supplied logo image into `stellantis_logo.svg`
- `logo_target.py`: loads any wordmark SVG. It classifies dots against letters geometrically and normalises the A to the AI symbol
- `logo_ai.json`: master AI logo geometry and gradient, fitted to the approved logo in B.mp4
- `a1_retitle.py`, `track_title.py`: the A1 title replacement
- `score.py`: procedural score (C minor, resolving to C major) mixed with A1's original audio
- `calib.py`: the fit used to produce `logo_ai.json`
- `fonts/`: Barlow (SIL Open Font License), a DIN-style face matching A1's labels

Outputs of a build: `master_1080p.mp4` (45 s, with audio), `master_1080p_no_audio.mp4`,
`continuation_1080p.mp4` (09.42–45 s), `stills/` (00:15, 00:27, 00:32, 00:36, 00:39, 00:42).
For 4K pass `3840 2160` (the A1 section is upscaled from its 1344×768 source).

Requirements: Python 3, numpy, scipy, skia-python, svgelements, opencv-python-headless, pillow, potrace (for re-vectorising only), ffmpeg.
