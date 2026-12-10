"""Replace A1's 'GLOBAL AI NETWORK' title with 'GLOBAL AI DESIGN HUB'.

- fits smooth motion (left edge, baseline, cap height) to the tracked title
- inpaints the original title per frame at source resolution
- upscales to the output resolution and re-typesets the new title on the same
  motion path, with the source's fade-in and soft halo.
Writes an intermediate video (no audio).
"""
import json, sys, subprocess, glob
import numpy as np, cv2, skia

SRC_DIR, TRACK, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
OW, OH = int(sys.argv[4]), int(sys.argv[5])
FONT = sys.argv[6]
NEW = 'GLOBAL AI DESIGN HUB'
OLD = 'GLOBAL AI NETWORK'

frames = sorted(glob.glob(SRC_DIR + '/*.png'))
tr = json.load(open(TRACK))
# ---- motion fit on reliable detections
I, L, Bl, C = [], [], [], []
for r in tr:
    b = r['box']
    if b and r['i'] >= 150 and b[2] > 200 and 22 <= b[3] <= 42:
        I.append(r['i']); L.append(b[0]); Bl.append(b[1] + b[3]); C.append(b[3])
I = np.array(I, float)
pL, pB, pC = (np.polyfit(I, v, 3) for v in (L, Bl, C))
RATIO = 349.0 / 27.0           # original width / cap height (measured on last frame)

# ---- opacity: brightness of text core in predicted box vs. final
def box_at(i, pad=6):
    l, b, c = np.polyval(pL, i), np.polyval(pB, i), np.polyval(pC, i)
    return l, b, c

def text_mask(img, i):
    l, b, c = box_at(i)
    x0, x1 = int(l - 8), int(l + RATIO * c + 10)
    y0, y1 = int(b - c - 8), int(b + 8)
    H, W = img.shape[:2]
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W), min(y1, H)
    m = np.zeros(img.shape[:2], np.uint8)
    if x1 <= x0 or y1 <= y0: return m, 0.0
    mn = img[y0:y1, x0:x1].min(2).astype(np.float32)
    bg = cv2.medianBlur(mn.astype(np.uint8), 21).astype(np.float32)
    t = (mn - bg) > 14
    m[y0:y1, x0:x1] = t.astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    strength = float(np.percentile(mn - bg, 99)) if t.any() else 0.0
    return m, strength

first_i = 128
imgs = [cv2.imread(f) for f in frames]
strength = np.zeros(len(frames))
masks = {}
for i in range(first_i, len(frames)):
    m, s = text_mask(imgs[i], i)
    masks[i] = m; strength[i] = s
ref = np.median(strength[-20:])
alpha = np.clip(strength / ref, 0, 1)
# monotone, smoothed fade-in
alpha[:first_i] = 0
alpha = np.maximum.accumulate(np.convolve(np.pad(alpha, 3, mode='edge'), np.ones(7) / 7, 'valid'))
alpha[alpha < 0.06] = 0
# lock the fade to the source's own ramp (text first appears ~f136, full by ~f150)
ii = np.arange(len(alpha), dtype=float)
u = np.clip((ii - 136) / 14.0, 0, 1)
alpha = u * u * (3 - 2 * u)
print('fade-in frames:', [(i, round(alpha[i], 2)) for i in range(130, 176, 3)])

# ---- typesetting
tf = skia.Typeface.MakeFromFile(FONT)
def make_blob(cap_px):
    f = skia.Font(tf, 100)
    cap100 = -f.getPath(f.textToGlyphs('H')[0]).getBounds().top()
    size = 100 * cap_px / cap100
    f = skia.Font(tf, size); f.setEdging(skia.Font.Edging.kSubpixelAntiAlias); f.setSubpixel(True)
    # tracking so the old string would match the source width exactly
    nat_old = f.measureText(OLD)
    track = (RATIO * cap_px - nat_old) / (len(OLD) - 1)
    glyphs = f.textToGlyphs(NEW)
    widths = f.getWidths(glyphs)
    xs = np.concatenate([[0], np.cumsum(np.array(widths) + track)[:-1]])
    width = xs[-1] + widths[-1]
    return f, glyphs, xs, width

sx, sy = OW / 1344.0, None
scale = OW / 1344.0
yoff = (768 * scale - OH) / 2.0
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{OW}x{OH}',
                        '-r', '24', '-i', '-', '-c:v', 'libx264', '-crf', '10', '-preset', 'medium',
                        '-pix_fmt', 'yuv420p', OUT], stdin=subprocess.PIPE)
for i, img in enumerate(imgs):
    if i in masks and alpha[i] > 0 or (i in masks and masks[i].any()):
        img = cv2.inpaint(img, masks[i], 6, cv2.INPAINT_TELEA)
    up = cv2.resize(img, (OW, int(round(768 * scale))), interpolation=cv2.INTER_LANCZOS4)
    y0 = int(round(yoff)); up = up[y0:y0 + OH]
    rgba = np.dstack([up[:, :, ::-1], np.full(up.shape[:2], 255, np.uint8)]).copy()
    surf = skia.Surface(rgba)
    with surf as canvas:
        if alpha[i] > 0:
            l, b, c = box_at(i)
            cap = c * scale
            f, g, xs, width = make_blob(cap)
            cx = (l + RATIO * c / 2) * scale
            x0 = cx - width / 2
            by = b * scale - yoff
            blob_b = skia.TextBlobBuilder()
            blob_b.allocRunPos(f, g, [skia.Point(x0 + x, by) for x in xs])
            blob = blob_b.make()
            a = float(alpha[i])
            halo = skia.Paint(Color=skia.Color4f(0.62, 0.68, 0.95, 0.38 * a), AntiAlias=True,
                              MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 0.16 * cap))
            canvas.drawTextBlob(blob, 0, 0, halo)
            core = skia.Paint(Color=skia.Color4f(212 / 255, 218 / 255, 232 / 255, 0.97 * a), AntiAlias=True,
                              MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 0.45))
            canvas.drawTextBlob(blob, 0, 0, core)
    enc.stdin.write(rgba.tobytes())
    if i == len(imgs) - 1:
        cv2.imwrite(OUT.rsplit('.', 1)[0] + '_last.png', rgba[:, :, 2::-1])
enc.stdin.close(); enc.wait()
json.dump({'pL': pL.tolist(), 'pB': pB.tolist(), 'pC': pC.tolist(), 'ratio': RATIO, 'scale': scale, 'yoff': yoff,
           'n': len(imgs)}, open(OUT.rsplit('.', 1)[0] + '_title.json', 'w'))
print('done', OUT)
