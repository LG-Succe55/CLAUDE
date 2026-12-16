"""Color math + image helpers shared by the artwork-palette scripts.

Dependencies: numpy, Pillow. Nothing else (no scipy / sklearn / matplotlib),
so the skill runs in minimal sandboxes.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageOps

# ---------------------------------------------------------------- sRGB <-> Lab
_M_RGB2XYZ = np.array([[0.4124564, 0.3575761, 0.1804375],
                       [0.2126729, 0.7151522, 0.0721750],
                       [0.0193339, 0.1191920, 0.9503041]])
_M_XYZ2RGB = np.linalg.inv(_M_RGB2XYZ)
_WHITE = np.array([0.95047, 1.0, 1.08883])  # D65


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """rgb: (..., 3) uint8 or float 0-255 -> Lab (..., 3) float64."""
    c = np.asarray(rgb, dtype=np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = c @ _M_RGB2XYZ.T / _WHITE
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    L = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def lab_to_srgb(lab: np.ndarray) -> np.ndarray:
    """Lab (..., 3) -> sRGB uint8 (..., 3), gamut-clipped."""
    lab = np.asarray(lab, dtype=np.float64)
    fy = (lab[..., 0] + 16) / 116
    fx = fy + lab[..., 1] / 500
    fz = fy - lab[..., 2] / 200
    f = np.stack([fx, fy, fz], axis=-1)
    xyz = np.where(f > 6 / 29, f ** 3, 3 * (6 / 29) ** 2 * (f - 4 / 29)) * _WHITE
    c = xyz @ _M_XYZ2RGB.T
    c = np.clip(c, 0, 1)
    c = np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)
    return np.clip(np.round(c * 255), 0, 255).astype(np.uint8)


def lab_to_lch(lab: np.ndarray) -> np.ndarray:
    lab = np.asarray(lab, dtype=np.float64)
    C = np.hypot(lab[..., 1], lab[..., 2])
    h = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    return np.stack([lab[..., 0], C, h], axis=-1)


def hex_of(rgb) -> str:
    r, g, b = (int(v) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def rgb_of_hex(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.uint8)


# ---------------------------------------------------------------- CIEDE2000
def delta_e2000(lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
    """Vectorised CIEDE2000; broadcasts over leading dims."""
    lab1 = np.asarray(lab1, dtype=np.float64)
    lab2 = np.asarray(lab2, dtype=np.float64)
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]
    C1 = np.hypot(a1, b1)
    C2 = np.hypot(a2, b2)
    Cbar = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cbar ** 7 / (Cbar ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp = L2 - L1
    dCp = C2p - C1p
    dhp = h2p - h1p
    dhp = np.where(dhp > 180, dhp - 360, dhp)
    dhp = np.where(dhp < -180, dhp + 360, dhp)
    dhp = np.where(C1p * C2p == 0, 0, dhp)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp) / 2)
    Lbp = (L1 + L2) / 2
    Cbp = (C1p + C2p) / 2
    hsum = h1p + h2p
    hbp = np.where(np.abs(h1p - h2p) > 180,
                   np.where(hsum < 360, (hsum + 360) / 2, (hsum - 360) / 2), hsum / 2)
    hbp = np.where(C1p * C2p == 0, hsum, hbp)
    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dtheta = 30 * np.exp(-((hbp - 275) / 25) ** 2)
    Rc = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc = 1 + 0.045 * Cbp
    Sh = 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dtheta)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2
                   + Rt * (dCp / Sc) * (dHp / Sh))


def hue_diff(h1, h2):
    d = np.abs(np.asarray(h1) - np.asarray(h2)) % 360
    return np.minimum(d, 360 - d)


# ---------------------------------------------------------------- k-means
def kmeans(X: np.ndarray, k: int, w: np.ndarray | None = None, iters: int = 30,
           seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Weighted k-means (Euclidean). k-means++ init. Returns (centroids, labels)."""
    rng = np.random.default_rng(seed)
    n = len(X)
    w = np.ones(n) if w is None else np.asarray(w, dtype=np.float64)
    k = min(k, n)
    # k-means++ on a subsample for speed
    sub = rng.choice(n, size=min(n, 6000), replace=False, p=w / w.sum())
    S = X[sub]
    C = [S[rng.integers(len(S))]]
    d2 = ((S - C[0]) ** 2).sum(1)
    for _ in range(1, k):
        p = d2 / d2.sum() if d2.sum() > 0 else None
        C.append(S[rng.choice(len(S), p=p)])
        d2 = np.minimum(d2, ((S - C[-1]) ** 2).sum(1))
    C = np.array(C, dtype=np.float64)
    lab = None
    for _ in range(iters):
        D = ((X[:, None, :] - C[None, :, :]) ** 2).sum(-1)
        new = D.argmin(1)
        if lab is not None and np.array_equal(new, lab):
            break
        lab = new
        for j in range(k):
            m = lab == j
            if m.any():
                C[j] = (X[m] * w[m, None]).sum(0) / w[m].sum()
    return C, lab


# ---------------------------------------------------------------- image helpers
def load_rgb(path: str, max_side: int) -> np.ndarray:
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    return np.asarray(im)


def box_sum(a: np.ndarray, r: int) -> np.ndarray:
    """Sum over a (2r+1)^2 window, edge-clamped, via integral image."""
    p = np.pad(a.astype(np.int32), r, mode="edge")
    ii = np.pad(p.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    s = 2 * r + 1
    return ii[s:, s:] - ii[:-s, s:] - ii[s:, :-s] + ii[:-s, :-s]


def mode_filter(labels: np.ndarray, n: int, r: int = 2) -> np.ndarray:
    """Majority filter on a label map (labels >= 0; -1 = ignore, kept as-is)."""
    best = np.full(labels.shape, -1)
    bestc = np.zeros(labels.shape, dtype=np.int32)
    for k in range(n):
        c = box_sum(labels == k, r)
        m = c > bestc
        best[m] = k
        bestc[m] = c[m]
    best[labels < 0] = -1
    return best


def detect_mat(rgb: np.ndarray, ring: float = 0.03, tol: float = 9.0, step: float = 1.6):
    """Detect a light neutral wall/mat/border around a photographed artwork.

    Returns (crop_box or None, ignore_mask). The mask marks wall pixels that are
    connected to the image border so they are excluded from all statistics.
    """
    H, W, _ = rgb.shape
    lab = srgb_to_lab(rgb)
    t = max(2, int(min(H, W) * ring))
    border = np.concatenate([lab[:t].reshape(-1, 3), lab[-t:].reshape(-1, 3),
                             lab[:, :t].reshape(-1, 3), lab[:, -t:].reshape(-1, 3)])
    med = np.median(border, axis=0)
    close = np.sqrt(((border - med) ** 2).sum(1)) < tol
    chroma = np.hypot(med[1], med[2])
    ignore = np.zeros((H, W), dtype=bool)
    if close.mean() < 0.80 or med[0] < 60 or chroma > 10:
        return None, ignore
    cand = np.sqrt(((lab - med) ** 2).sum(-1)) < tol * 1.4
    # Region-grow from the border inside the candidate mask, but only across small
    # pixel-to-pixel steps: this follows smooth lighting gradients on a wall yet stops
    # at the canvas edge, so pale paint touching the edge is not mistaken for wall.
    sm = lab.copy()
    sm[1:-1, 1:-1] = sum(lab[1 + dy:H - 1 + dy, 1 + dx:W - 1 + dx]
                         for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9.0
    step_v = np.sqrt(((sm[1:] - sm[:-1]) ** 2).sum(-1)) < step   # between (y,x) and (y+1,x)
    step_h = np.sqrt(((sm[:, 1:] - sm[:, :-1]) ** 2).sum(-1)) < step
    seed = np.zeros_like(cand)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    cur = seed & cand
    for _ in range(4 * max(H, W)):
        grown = cur.copy()
        grown[1:] |= cur[:-1] & step_v
        grown[:-1] |= cur[1:] & step_v
        grown[:, 1:] |= cur[:, :-1] & step_h
        grown[:, :-1] |= cur[:, 1:] & step_h
        grown &= cand
        if (grown == cur).all():
            break
        cur = grown
    art = ~cur
    rows = np.where(art.mean(1) > 0.5)[0]
    cols = np.where(art.mean(0) > 0.5)[0]
    if len(rows) < H * 0.2 or len(cols) < W * 0.2:
        return None, np.zeros((H, W), dtype=bool)
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    # pull in 1.5% to drop canvas edge / frame / cast shadow
    my, mx = int((y1 - y0) * 0.015) + 1, int((x1 - x0) * 0.015) + 1
    box = (y0 + my, y1 - my, x0 + mx, x1 - mx)
    return box, cur
