"""Fit the AI logo's three quads (sub-pixel) and the gradient model from B's last frame."""
import json, sys
import numpy as np
from PIL import Image

a = np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(np.float64)
H, W, _ = a.shape
lum = a.mean(2)
sat = a.max(2) - a.min(2)
cov = np.clip(a.max(2) / 250.0, 0, 1)
cov[cov < 0.12] = 0

def comp_mask(name):
    yy, xx = np.mgrid[0:H, 0:W]
    colored = sat > 60
    if name == 'G':
        return colored | ((yy < 300) & (xx > 671) & (cov > 0.3))
    white = ~colored
    if name == 'L':
        return white & (xx < 671) & (cov > 0.3) | (white & (xx < 700) & (yy < 300) & (xx < 671))
    if name == 'R':
        return white & (yy > 300) & (xx > 700) & (cov > 0.3)

def fit_quad(name):
    m = comp_mask(name)
    ys = np.nonzero(m.any(1))[0]
    y0, y1 = ys.min(), ys.max()
    # sub-pixel top/bottom: coverage of the boundary rows
    rows = range(y0 + 4, y1 - 3)
    lx, rx, ry = [], [], []
    for r in rows:
        c = cov[r] * m[r]
        xs = np.nonzero(c > 0.5)[0]
        if len(xs) < 3: continue
        # left edge: first full pixel minus partial coverage before it
        xl = xs.min(); xr = xs.max()
        left = xl - c[xl - 1] if xl > 0 else xl
        right = xr + 1 + c[xr + 1] if xr + 1 < W else xr + 1
        lx.append(left); rx.append(right); ry.append(r + 0.5)
    ry = np.array(ry)
    pl = np.polyfit(ry, lx, 1); pr = np.polyfit(ry, rx, 1)
    colsum = (cov * m).sum(1)
    full = np.median(colsum[y0 + 5:y1 - 5])
    full = max(full,1)
    top = y0 + 1 - colsum[y0] / full if colsum[y0] < full else y0
    bot = y1 + colsum[y1] / full if colsum[y1] < full else y1 + 1
    # refine: if partial rows above y0
    q = [[np.polyval(pl, top), top], [np.polyval(pr, top), top],
         [np.polyval(pr, bot), bot], [np.polyval(pl, bot), bot]]
    return q, m

out = {}
for n in 'LGR':
    q, m = fit_quad(n)
    out[n] = q
    print(n, np.round(q, 2).tolist())

# gradient: least squares c = c0 + gx*x + gy*y on fully-covered G pixels
m = comp_mask('G') & (sat > 60) & (cov > 0.7)
yy, xx = np.nonzero(m)
A = np.stack([np.ones_like(xx), xx, yy], 1).astype(float)
coef = {}
for ch in range(3):
    c, *_ = np.linalg.lstsq(A, a[yy, xx, ch], rcond=None)
    coef[ch] = c
G = np.array([[coef[ch][1], coef[ch][2]] for ch in range(3)])     # 3x2
# dominant direction
u, s, vt = np.linalg.svd(G)
d = vt[0]
if d[0] < 0: d = -d
q = np.array(out['G'])
proj = q @ d
p0 = q[np.argmin(proj)]; p1 = q[np.argmax(proj)]
c_at = lambda p: [float(coef[ch][0] + coef[ch][1] * p[0] + coef[ch][2] * p[1]) for ch in range(3)]
pred = np.stack([coef[ch][0] + coef[ch][1] * xx + coef[ch][2] * yy for ch in range(3)], 1)
print('gradient dir', d, 'p0', p0, c_at(p0), 'p1', p1, c_at(p1), 'resid', np.abs(pred - a[yy, xx]).mean())
out['grad'] = {'p0': p0.tolist(), 'p1': p1.tolist(), 'c0': c_at(p0), 'c1': c_at(p1)}
wm = (sat < 30) & (cov > 0.98)
out['white'] = float(a[wm].mean())
print('white', out['white'])
json.dump(out, open(sys.argv[2], 'w'), indent=1)
