# STELLANTIS AI | INTELLIGENCE AMPLIFIED — film sources

Deterministic, procedural production of the 45 s film: approved A1 footage, then a
continuation built from vector geometry, a scripted camera and procedural animation.
No generative video is used for typography or identity-critical geometry.

> **Identity status:** `source/standin.svg` is a labelled placeholder that only exercises the
> pipeline. It is **not** the Stellantis logo. Final delivery requires the official
> Stellantis wordmark vector (SVG). Run `build.sh` with that file; nothing else changes.

## Timeline (film time)

| Time | Section | Implementation |
|---|---|---|
| 00:00–09.42 | A1, approved footage | Title tracked, inpainted and re-typeset as **GLOBAL AI DESIGN HUB** on the source motion path (`a1_retitle.py`) |
| 09.42–12.2 | Entering the network | Push into the hub cluster; the 3D space-frame grows out of it under an expanding reveal |
| 12.2–18.0 | Design AI Hub, then a pan left | Camera leaves the Design hub and travels through the truss |
| 18.5 / 21.5 / 24.5 | Engineering, Manufacturing and Finance AI Hubs | Hub rings, icons and environmental typography on the hub planes. Hub-to-hub pulses run in all directions |
| 27–32 | Central revelation | Accelerating pullback: the network's footprint **is** the master AI logo |
| 32–36 | Intelligence Amplified | Truss layers converge into the plane, cells close into the solid identity, **INTELLIGENCE AMPLIFIED** appears |
| 36–41 | Transformation | Gradient piece docks and drains to white. Solid geometry SDF-morphs into the exact A. Lattice nodes migrate to the constellation dots. Letters grow outward from the A |
| 41–45 | One Stellantis | Clean hold of the wordmark, with the musical resolution in C major |

A1 runs 9.42 s, not 15 s. It plays at native speed and the extra time goes into the
entry into the network, so every later cue keeps its timestamp.

## Files (`source/`)

- `build.sh`: rebuilds everything: `./build.sh A1.mp4 official_logo.svg out/ [1920 1080 | 3840 2160]`
- `render_cont.py`: continuation renderer (network, hubs, camera, consolidation, transformation)
- `logo_target.py`: loads any wordmark SVG. It classifies dots against letters geometrically and normalises the A to the AI symbol
- `logo_ai.json`: master AI logo geometry and gradient, fitted to the approved logo in B.mp4
- `a1_retitle.py`, `track_title.py`: the A1 title replacement
- `score.py`: procedural score (C minor, resolving to C major) mixed with A1's original audio
- `calib.py`: the fit used to produce `logo_ai.json`
- `fonts/`: Barlow (SIL Open Font License), a DIN-style face matching A1's labels

Outputs of a build: `master_1080p.mp4` (45 s, with audio), `master_1080p_no_audio.mp4`,
`continuation_1080p.mp4` (09.42–45 s), `stills/` (00:15, 00:27, 00:32, 00:36, 00:39, 00:42).
For 4K pass `3840 2160` (the A1 section is upscaled from its 1344×768 source).

Requirements: Python 3, numpy, scipy, skia-python, svgelements, opencv-python-headless, ffmpeg.
