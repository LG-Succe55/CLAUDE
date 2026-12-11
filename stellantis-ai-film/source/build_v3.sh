#!/usr/bin/env bash
# Rebuild the V3 film (50 s): approved A1 + the enterprise-orchestration continuation.
#
#   ./build_v3.sh <A1.mp4> <logo.svg> <out_dir> [width height] [preview]
#
# With "preview" as the 6th argument it renders the low-resolution camera choreography
# preview only (640x360 continuation, A1 downscaled in front, with the score).
set -euo pipefail
A1=$1; SVG=$2; OUT=$3; W=${4:-1920}; H=${5:-1080}; MODE=${6:-full}
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$(mktemp -d)
mkdir -p "$OUT"
[ "$MODE" = preview ] && { PW=640; PH=360; } || { PW=$W; PH=$H; }

# 1) A1 frames -> track title -> inpaint + re-typeset GLOBAL AI DESIGN HUB, upscale
ffmpeg -v error -y -i "$A1" "$WORK/a1_%04d.png"
mkdir -p "$WORK/a1f" && mv "$WORK"/a1_*.png "$WORK/a1f/"
python3 "$HERE/track_title.py" "$WORK/a1f" "$WORK/title_track.json" > /dev/null
python3 "$HERE/a1_retitle.py" "$WORK/a1f" "$WORK/title_track.json" "$WORK/a1.mp4" "$PW" "$PH" "$HERE/fonts/Barlow-400.ttf"

# 2) procedural continuation (09.42 s -> 50 s), rendered in four parallel chunks
R=(python3 "$HERE/render_v3.py" --svg "$SVG" --plate "$WORK/a1_last.png" --w "$PW" --h "$PH"
   --fonts "$HERE/fonts" --land "$HERE/land_05deg.npy")
[ "$MODE" = preview ] || R+=(--mblur 3)
"${R[@]}" --cues-out "$WORK/cues.json"
for r in 226,470 470,714 714,958 958,1200; do
  "${R[@]}" --frames "$r" --out "$WORK/c_${r%,*}.mp4" &
done
wait
printf "file '%s'\n" "$WORK"/c_226.mp4 "$WORK"/c_470.mp4 "$WORK"/c_714.mp4 "$WORK"/c_958.mp4 > "$WORK/list.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$WORK/list.txt" -c copy "$WORK/cont.mp4"

# 3) score: A1's original audio + procedural continuation score, cued by the renderer
ffmpeg -v error -y -i "$A1" -ac 2 -ar 32000 -f f32le "$WORK/a1.raw"
python3 "$HERE/score_v3.py" "$WORK/a1.raw" "$WORK/score" "$WORK/cues.json"
cp "$WORK/score_full.wav" "$OUT/soundtrack_v3.wav"

# 4) masters (H.264 High, yuv420p, AAC 48 kHz, faststart: PowerPoint-safe)
ENC=(-c:v libx264 -profile:v high -pix_fmt yuv420p -crf 16 -preset slow -movflags +faststart)
TAG=${PH}p; [ "$MODE" = preview ] && TAG=choreography_preview
ffmpeg -v error -y -i "$WORK/a1.mp4" -i "$WORK/cont.mp4" -i "$WORK/score_full.wav" \
  -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0[v]" -map "[v]" -map 2:a "${ENC[@]}" \
  -c:a aac -b:a 256k -ar 48000 -t 50 "$OUT/V3_master_${TAG}.mp4"
if [ "$MODE" != preview ]; then
  ffmpeg -v error -y -i "$OUT/V3_master_${TAG}.mp4" -f lavfi -i anullsrc=r=48000:cl=stereo \
    -map 0:v -map 1:a -c:v copy -c:a aac -b:a 128k -shortest -movflags +faststart "$OUT/V3_master_${TAG}_no_audio.mp4"
  ffmpeg -v error -y -ss 9.4167 -i "$OUT/V3_master_${TAG}.mp4" -t 40.5833 "${ENC[@]}" -c:a aac -b:a 256k "$OUT/V3_continuation_${TAG}.mp4"
  # the seven gate keyframes
  python3 "$HERE/render_v3.py" --svg "$SVG" --plate "$WORK/a1_last.png" --w "$PW" --h "$PH" --fonts "$HERE/fonts" \
    --land "$HERE/land_05deg.npy" --mblur 3 --stills 17,23,27,31,37,42,47 --stills-dir "$OUT/keyframes"
fi
echo "done -> $OUT"; rm -rf "$WORK"
