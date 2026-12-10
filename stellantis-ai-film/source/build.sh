#!/usr/bin/env bash
# Rebuild the complete STELLANTIS AI | INTELLIGENCE AMPLIFIED film from sources.
#
#   ./build.sh <A1.mp4> <logo.svg> <out_dir> [width height]
#
# <logo.svg> must be the OFFICIAL Stellantis wordmark vector for final delivery.
# (source/standin.svg is a labelled placeholder used only for previews.)
set -euo pipefail
A1=$1; SVG=$2; OUT=$3; W=${4:-1920}; H=${5:-1080}
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$(mktemp -d)
mkdir -p "$OUT"

# 1) A1 frames -> track title -> inpaint + re-typeset GLOBAL AI DESIGN HUB, upscale
ffmpeg -v error -y -i "$A1" "$WORK/a1_%04d.png"
mkdir -p "$WORK/a1f" && mv "$WORK"/a1_*.png "$WORK/a1f/"
python3 "$HERE/track_title.py" "$WORK/a1f" "$WORK/title_track.json" > /dev/null
python3 "$HERE/a1_retitle.py" "$WORK/a1f" "$WORK/title_track.json" "$WORK/a1.mp4" "$W" "$H" "$HERE/fonts/Barlow-400.ttf"

# 2) procedural continuation (09.42 s -> 45 s) + the six critical stills
python3 "$HERE/render_cont.py" --svg "$SVG" --plate "$WORK/a1_last.png" --w "$W" --h "$H" \
        --fonts "$HERE/fonts" --out "$WORK/cont.mp4" \
        --stills 15,27,32,36,39,42 --stills-dir "$OUT/stills"

# 3) score: A1's original audio + procedural continuation score
ffmpeg -v error -y -i "$A1" -ac 2 -ar 32000 -f f32le "$WORK/a1.raw"
python3 "$HERE/score.py" "$WORK/a1.raw" "$WORK/score"

# 4) masters (H.264 High, yuv420p, AAC 48 kHz, faststart: PowerPoint-safe)
ENC=(-c:v libx264 -profile:v high -pix_fmt yuv420p -crf 16 -preset slow -movflags +faststart)
ffmpeg -v error -y -i "$WORK/a1.mp4" -i "$WORK/cont.mp4" -i "$WORK/score_full.wav" \
  -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0[v]" -map "[v]" -map 2:a "${ENC[@]}" \
  -c:a aac -b:a 256k -ar 48000 -t 45 "$OUT/master_${H}p.mp4"
ffmpeg -v error -y -i "$OUT/master_${H}p.mp4" -f lavfi -i anullsrc=r=48000:cl=stereo \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 128k -shortest -movflags +faststart "$OUT/master_${H}p_no_audio.mp4"
ffmpeg -v error -y -ss 9.4167 -i "$OUT/master_${H}p.mp4" -t 35.5833 "${ENC[@]}" -c:a aac -b:a 256k "$OUT/continuation_${H}p.mp4"
echo "done -> $OUT"; rm -rf "$WORK"
