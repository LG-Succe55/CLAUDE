"""Vectorise the supplied Stellantis logo raster into an SVG for the morph target.

- constellation dots: fitted as exact circles (ink-weighted centroid, radius from AA ink mass)
- letters: potrace on an 8x supersampled ink field, corners kept sharp
Output colour is irrelevant to the pipeline (the film renders the reversed, white logo).
"""
import subprocess, sys, os, re, tempfile
import numpy as np
from PIL import Image
from scipy import ndimage

src, out = sys.argv[1], sys.argv[2]
im = np.asarray(Image.open(src).convert('RGB')).astype(np.float64) / 255.0
# ink = coverage of the logo colour over white (use luminance; logo is a single flat blue)
lum = im @ [0.2126, 0.7152, 0.0722]
ink_col = np.median(im[lum < 0.35], axis=0)
lum_ink = ink_col @ [0.2126, 0.7152, 0.0722]
ink = np.clip((1.0 - lum) / (1.0 - lum_ink), 0, 1)
ink[ink < 0.02] = 0
print('logo colour (sRGB):', np.round(ink_col * 255).astype(int), file=sys.stderr)

lab, n = ndimage.label(ink > 0.08)
objs = ndimage.find_objects(lab)
heights = [s[0].stop - s[0].start for s in objs]
cap = max(heights)
dots, letter_ids = [], []
for i, sl in enumerate(objs, 1):
    h = sl[0].stop - sl[0].start; w = sl[1].stop - sl[1].start
    m = (lab[sl] == i)
    mass = (ink[sl] * m).sum()
    if max(h, w) < 0.3 * cap and 0.7 < w / h < 1.4:
        # pad region to capture AA fringe
        y0, y1 = max(sl[0].start - 2, 0), sl[0].stop + 2
        x0, x1 = max(sl[1].start - 2, 0), sl[1].stop + 2
        sub = ink[y0:y1, x0:x1] * ndimage.binary_dilation(lab[y0:y1, x0:x1] == i, iterations=2)
        M = sub.sum()
        yy, xx = np.mgrid[y0:y1, x0:x1]
        cx = (sub * (xx + 0.5)).sum() / M; cy = (sub * (yy + 0.5)).sum() / M
        r = np.sqrt(M / np.pi)
        dots.append((cx, cy, r))
    else:
        letter_ids.append(i)
print(f'{len(dots)} dots, {len(letter_ids)} letter components, cap {cap}px', file=sys.stderr)

# letters: supersample the ink field, threshold, potrace
S = 8
mask = np.isin(lab, letter_ids)
mask = ndimage.binary_dilation(mask, iterations=2)
field = ink * mask
big = np.asarray(Image.fromarray((field * 255).astype(np.uint8)).resize(
    (field.shape[1] * S, field.shape[0] * S), Image.BICUBIC)).astype(np.float32) / 255
bw = (big > 0.5)
tmp = tempfile.mkdtemp()
Image.fromarray(((~bw) * 255).astype(np.uint8)).save(os.path.join(tmp, 'l.pbm'))
subprocess.run(['potrace', os.path.join(tmp, 'l.pbm'), '-s', '-o', os.path.join(tmp, 'l.svg'),
                '-a', '0.55', '-O', '0.2', '-t', '20', '--flat'], check=True)
svg = open(os.path.join(tmp, 'l.svg')).read()
gtr = re.search(r'<g transform="([^"]+)"', svg).group(1)
paths = re.findall(r'<path d="([^"]+)"', svg, re.S)
H, W = ink.shape
body = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        f'<!-- Vectorised from the supplied Stellantis logo ({W}x{H} raster): dots fitted as circles, letters traced. -->',
        f'<g transform="scale({1/S}) {gtr}" fill="#ffffff" fill-rule="nonzero">']
for d in paths:
    body.append(f'<path d="{" ".join(d.split())}"/>')
body.append('</g>')
for cx, cy, r in dots:
    body.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" fill="#ffffff"/>')
body.append('</svg>')
open(out, 'w').write('\n'.join(body))
np.save(out + '.ink.npy', ink.astype(np.float32))
print('wrote', out, file=sys.stderr)
