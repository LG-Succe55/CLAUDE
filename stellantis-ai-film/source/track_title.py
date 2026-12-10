"""Track the 'GLOBAL AI NETWORK' title in A1: per-frame left edge, baseline, cap height, opacity."""
import json, glob, sys
import numpy as np, cv2

frames = sorted(glob.glob(sys.argv[1] + '/*.png'))
res = []
for i, f in enumerate(frames):
    a = cv2.imread(f).astype(np.int16)[:, :, ::-1]
    mn = a.min(2); mx = a.max(2)
    cand = ((mn > 120) & (mx - mn < 55)).astype(np.uint8)
    cand[:280] = 0; cand[470:] = 0; cand[:, :560] = 0
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (19, 3))
    clo = cv2.morphologyEx(cand, cv2.MORPH_CLOSE, k)
    n, lab, st, cen = cv2.connectedComponentsWithStats(clo)
    best = None
    for j in range(1, n):
        x, y, w, h, area = st[j]
        if 16 <= h <= 48 and w > 3.0 * h and area > 0.25 * w * h:
            if best is None or w > best[2]: best = (int(x), int(y), int(w), int(h))
    res.append({'i': i, 'box': best})
json.dump(res, open(sys.argv[2], 'w'))
for r in res[::8]: print(r)
