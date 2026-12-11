"""STELLANTIS AI | INTELLIGENCE AMPLIFIED -- V3 continuation renderer.
From functional intelligence to enterprise orchestration.

Renders film time [T_START, 50.0), the part after the approved A1 footage:
  A1 last frame -> push into the GLOBAL AI DESIGN HUB, which resolves into a technical hub
  (point-cloud core, irregular outer neural vertices, fine connections, translucent triangular
  membranes, halos, data packets) -> pull back beyond the planet while the connected hubs light up
  in the distance -> nine functional hubs revealed in three clusters -> the single STELLANTIS AI
  ORCHESTRATOR revealed and connected to every hub -> an orbital arc discovers that the whole
  network is the technical AI letter A -> consolidation into the master AI identity +
  INTELLIGENCE AMPLIFIED -> transformation into the official STELLANTIS wordmark -> 3 s hold.

The A is anamorphic: every hub, vertex and connection lies on a ray from one hero viewpoint
through the corresponding point of the master AI logo, at a different depth. From anywhere else
it is an open 3D ecosystem; from the hero viewpoint it is exactly the A. Nothing rearranges for
the reveal: the camera finds the viewpoint.

Everything is deterministic: geometry (seeded), camera path, packets, typography, identity.

usage: render_v3.py --svg LOGO.svg --plate A1_LAST.png --land LAND.npy --out OUT.mp4
                    [--w 1920 --h 1080] [--frames a,b] [--stills t1,t2 --stills-dir D] [--mblur N]
"""
import argparse, json, math, os, subprocess, sys
import numpy as np
import skia
from scipy import ndimage
from scipy.optimize import linear_sum_assignment, least_squares
from scipy.spatial import ConvexHull
from scipy.interpolate import CubicSpline, PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import logo_target

ap = argparse.ArgumentParser()
ap.add_argument('--svg', required=True)
ap.add_argument('--plate', required=True)
ap.add_argument('--land', default=os.path.join(HERE, 'land_05deg.npy'))
ap.add_argument('--out', default=None)
ap.add_argument('--w', type=int, default=1920)
ap.add_argument('--h', type=int, default=1080)
ap.add_argument('--frames', default=None, help='a,b film frame range')
ap.add_argument('--stills', default=None, help='comma list of film times to save as PNG')
ap.add_argument('--stills-dir', default='.')
ap.add_argument('--still-prefix', default='STELLANTIS_AI_V3_')
ap.add_argument('--mblur', type=int, default=1, help='sub-frames per frame (180 deg shutter)')
ap.add_argument('--logo-color', default='white')
ap.add_argument('--fonts', default=os.path.join(HERE, 'fonts') if os.path.isdir(os.path.join(HERE, 'fonts')) else os.path.join(HERE, '..', 'fonts'))
ap.add_argument('--cues-out', default=None)
ap.add_argument('--plan', default=None, help='write a top/side map of the network and camera path')
ap.add_argument('--crf', type=int, default=12)
args = ap.parse_args()

W, H = args.w, args.h
SS = W / 1920.0
FPS = 24
F_START = 226                       # A1 has 226 frames (9.417 s)
T_END = 50.0
F_END = int(T_END * FPS)            # 1200
T_START = F_START / FPS

def font(w):
    return skia.Typeface.MakeFromFile(os.path.join(args.fonts, f'Barlow-{w}.ttf'))
TF500, TF300, TF400 = font(500), font(300), font(400)

# ----------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def sstep(a, b, x):
    t = clamp((x - a) / (b - a)) if b != a else float(x >= b)
    return t * t * (3 - 2 * t)
def s5(t):
    t = clamp(t); return t * t * t * (t * (6 * t - 15) + 10)
def ease_out(t): t = clamp(t); return 1 - (1 - t) ** 3
def ease_in(t): t = clamp(t); return t ** 3
def lerp(a, b, t): return a + (b - a) * t
def mix(c0, c1, t): return tuple(lerp(np.array(c0, float), np.array(c1, float), t))
def c4(rgb, a=1.0): return skia.Color4f(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, clamp(a))
def nrm(v): v = np.asarray(v, float); return v / max(np.linalg.norm(v), 1e-9)
V = lambda *a: np.array(a, float)
WHITE = (250, 250, 250)
PLUS = skia.BlendMode.kPlus

# ----------------------------------------------------------------- master AI logo (local plane units, y down)
LOGO = json.load(open(os.path.join(HERE, 'logo_ai.json')))
def to_local(p): return np.array([(p[0] - 673.45) / 100.0, (p[1] - 386.15) / 100.0])
QUAD = {k: np.array([to_local(p) for p in LOGO[k]]) for k in 'LGR'}     # TL,TR,BR,BL
GRAD = (to_local(LOGO['grad']['p0']), LOGO['grad']['c0'], to_local(LOGO['grad']['p1']), LOGO['grad']['c1'])
APEX = np.array([(QUAD['L'][1][0] + QUAD['G'][0][0]) / 2, QUAD['L'][1][1]])

# ----------------------------------------------------------------- hero viewpoint
VFOV = math.radians(30.0)
FOC = (H / 2) / math.tan(VFOV / 2)
FRONT_D = 16.0
FRONT_T = np.array([0.0, -0.43, 0.0])
C_H = FRONT_T + np.array([0.0, 0.0, FRONT_D])          # the one viewpoint from which the network is the A
def w3(p2): return np.array([p2[0], -p2[1], 0.0])
def lift(p2, s): return C_H + s * (w3(p2) - C_H)       # point on the hero ray through p2, at depth factor s

# ----------------------------------------------------------------- the technical A (2D design, then lifted)
Q = QUAD
PT = {
    'L_TL': Q['L'][0], 'APEX': APEX, 'L_BR': Q['L'][2], 'L_BL': Q['L'][3],
    'LMID': Q['L'].mean(0), 'LOM': (Q['L'][0] + Q['L'][3]) / 2, 'LIM': (Q['L'][1] + Q['L'][2]) / 2,
    'G_TR': Q['G'][1], 'G_BR': Q['G'][2], 'G_BL': Q['G'][3], 'ORCH': Q['G'].mean(0),
    'R_TL': Q['R'][0], 'R_TR': Q['R'][1], 'R_BR': Q['R'][2], 'R_BL': Q['R'][3], 'RMID': Q['R'].mean(0),
}
# depth factors along the hero rays: three clusters at increasing distance from the hero viewpoint
DEPTH = {'L_BL': 0.56, 'L_BR': 0.80, 'LMID': 0.66,            # cluster 1 (near)
         'APEX': 1.00, 'L_TL': 0.90, 'R_TL': 1.08,             # cluster 2
         'R_TR': 1.30, 'R_BL': 1.22, 'R_BR': 1.40,             # cluster 3 (far)
         'LOM': 0.72, 'LIM': 0.86, 'G_TR': 1.16, 'G_BR': 1.20, 'G_BL': 1.05, 'ORCH': 1.12, 'RMID': 1.30}
P3 = {k: lift(PT[k], DEPTH[k]) for k in PT}

HUBS = [
    dict(key='design', name='AI DESIGN HUB', pt='L_BL', cl=0),
    dict(key='engineering', name='ENGINEERING HUB', pt='L_BR', cl=0),
    dict(key='manufacturing', name='MANUFACTURING HUB', pt='LMID', cl=0),
    dict(key='supply', name='SUPPLY CHAIN HUB', pt='APEX', cl=1),
    dict(key='procurement', name='PROCUREMENT HUB', pt='L_TL', cl=1),
    dict(key='operations', name='OPERATIONS HUB', pt='R_TL', cl=1),
    dict(key='finance', name='FINANCE HUB', pt='R_TR', cl=2),
    dict(key='hr', name='HR HUB', pt='R_BL', cl=2),
    dict(key='sales', name='SALES & MARKETING HUB', pt='R_BR', cl=2),
]
HKEY = {h['key']: i for i, h in enumerate(HUBS)}
PT_HUB = {h['pt']: i for i, h in enumerate(HUBS)}
# palettes: line, membrane, accent (cyan -> electric blue -> indigo -> violet -> magenta across the clusters)
PAL = {
    'design':        ((128, 212, 255), (226, 122, 214), (236, 84, 176)),   # A1's design identity: cyan + magenta
    'engineering':   ((110, 196, 255), (150, 172, 255), (92, 172, 255)),
    'manufacturing': ((100, 214, 248), (140, 192, 255), (84, 204, 244)),
    'supply':        ((116, 200, 255), (160, 164, 255), (110, 182, 255)),
    'procurement':   ((132, 182, 255), (178, 152, 255), (138, 146, 255)),
    'operations':    ((120, 192, 255), (168, 160, 255), (118, 164, 255)),
    'finance':       ((140, 176, 255), (196, 144, 255), (160, 132, 255)),
    'hr':            ((150, 170, 255), (212, 130, 246), (188, 112, 240)),
    'sales':         ((160, 164, 255), (228, 118, 226), (218, 100, 222)),
}
for h in HUBS:
    h['line'], h['memb'], h['acc'] = PAL[h['key']]
    h['P'] = P3[h['pt']]
ORCH_PAL = [(96, 214, 255), (100, 156, 255), (150, 112, 252), (226, 92, 206)]
SEC_PTS = ['LOM', 'LIM', 'G_TR', 'G_BR', 'G_BL', 'RMID']

# technical-A triangles (the membranes, and the cells of the consolidation)
TRIS = [('L_TL', 'APEX', 'LMID'), ('APEX', 'LIM', 'LMID'), ('LIM', 'L_BR', 'LMID'), ('L_BR', 'L_BL', 'LMID'),
        ('L_BL', 'LOM', 'LMID'), ('LOM', 'L_TL', 'LMID'),
        ('APEX', 'G_TR', 'ORCH'), ('G_TR', 'G_BR', 'ORCH'), ('G_BR', 'G_BL', 'ORCH'), ('G_BL', 'APEX', 'ORCH'),
        ('R_TL', 'R_TR', 'RMID'), ('R_TR', 'R_BR', 'RMID'), ('R_BR', 'R_BL', 'RMID'), ('R_BL', 'R_TL', 'RMID')]
TRI_PIECE = ['L'] * 6 + ['G'] * 4 + ['R'] * 4
MESH = set()
for tri in TRIS:
    for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[0], tri[2])):
        MESH.add(tuple(sorted((a, b))))
MESH |= {('G_BL', 'R_TL'), ('G_BR', 'R_TR')}
MESH = sorted(MESH)
# membranes visible during the journey (a selection; all of them come up for the A)
JOURNEY_MEMB = {0, 3, 5, 7, 9, 11, 12}

# hub-to-hub bundles (direct functional exchange). Every 2D route stays inside the A.
BUNDLES = [('L_BL', 'L_BR'), ('L_BL', 'LMID'), ('L_BR', 'LMID'), ('L_BL', 'L_TL'), ('L_BR', 'APEX'),
           ('LMID', 'L_TL'), ('LMID', 'APEX'), ('L_TL', 'APEX'), ('APEX', 'R_TL'),
           ('R_TL', 'R_TR'), ('R_TL', 'R_BL'), ('R_TL', 'R_BR'), ('R_TR', 'R_BR'), ('R_BL', 'R_BR'), ('R_TR', 'R_BL'),
           ('APEX', 'R_TR', 'G_BR')]                # supply chain <-> finance, routed through the G diagonal
# orchestrator spokes: straight into G/R, through the apex for the left leg
SPOKES = [('ORCH', h['pt'], 'APEX') if h['pt'] in ('L_TL', 'L_BL', 'L_BR', 'LMID') else ('ORCH', h['pt'])
          for h in HUBS]

# ----------------------------------------------------------------- procedural geometry
def fib_sphere(n, rng=None, jitter=0.0):
    k = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * k / n); th = math.pi * (1 + 5 ** 0.5) * k
    d = np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], 1)
    if jitter > 0: d = d + rng.normal(0, jitter, d.shape)
    return d / np.linalg.norm(d, axis=1, keepdims=True)

def rot_axis(axis, ang):
    x, y, z = nrm(axis); c, s = math.cos(ang), math.sin(ang); C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])

def dotted_globe(rows, R):
    pts = []
    for i in range(rows):
        lat = -math.pi / 2 + math.pi * (i + 0.5) / rows
        m = max(3, int(round(2 * rows * math.cos(lat))))
        for j in range(m):
            lon = 2 * math.pi * j / m + (i % 2) * math.pi / m
            pts.append((math.cos(lat) * math.cos(lon), math.sin(lat), math.cos(lat) * math.sin(lon)))
    return np.array(pts) * R

class TechHub:
    """Reference 01: irregular spatial network of intelligence around a digital point-cloud core."""
    def __init__(self, seed, R, nv, line, memb, acc, orch=False):
        rng = np.random.default_rng(seed)
        self.R, self.line, self.memb, self.acc, self.orch = R, line, memb, acc, orch
        dirs = fib_sphere(nv, rng, 0.16 if not orch else 0.06)
        tris = ConvexHull(dirs).simplices
        n_ext = int(round(nv * (0.42 if not orch else 0.5)))
        ext = np.zeros(nv, bool); ext[rng.choice(nv, n_ext, replace=False)] = True
        rad = np.where(ext, rng.uniform(1.48, 1.95, nv), rng.uniform(0.96, 1.20, nv))
        if orch: rad = np.where(ext, rng.uniform(1.55, 1.75, nv), rng.uniform(1.12, 1.22, nv))
        self.V = dirs * rad[:, None] * R
        self.ext, self.rad, self.dirs = ext, rad, dirs
        E = set()
        for a, b, c in tris: E |= {tuple(sorted(e)) for e in ((a, b), (b, c), (a, c))}
        self.E = np.array(sorted(E))
        ch = set(); tries = 0
        while len(ch) < nv // 2 and tries < 2000:
            a, b = rng.choice(nv, 2, replace=False); tries += 1
            if np.dot(dirs[a], dirs[b]) < -0.05: ch.add(tuple(sorted((int(a), int(b)))))
        self.CH = np.array(sorted(ch))
        ni = 9 if not orch else 14
        self.I = fib_sphere(ni, rng, 0.3) * R * rng.uniform(0.50, 0.70, ni)[:, None]
        ie = []
        for i in range(nv):
            d = np.linalg.norm(self.I - self.V[i], axis=1)
            for j in np.argsort(d)[:2 if ext[i] else 1]: ie.append((i, int(j)))
        self.IE = np.array(ie)
        ii = set()
        for i in range(ni):
            d = np.linalg.norm(self.I - self.I[i], axis=1)
            for j in np.argsort(d)[1:3]: ii.add(tuple(sorted((i, int(j)))))
        self.II = np.array(sorted(ii))
        M = []
        for (a, b, c) in tris:
            tri = [int(a), int(b), int(c)]
            ne = ext[tri].sum()
            if (ne >= 1 and rng.random() < 0.55) or rng.random() < 0.06:
                ap_ = tri[int(np.argmax(rad[tri]))]
                o = [v for v in tri if v != ap_]
                M.append((ap_, o[0], o[1], rng.uniform(0.55, 1.0)))
        rng.shuffle(M)
        self.M = M[:max(6, int(nv * (0.55 if not orch else 0.7)))]
        self.core = dotted_globe(18 if not orch else 26, 0.60 * R)
        self.halos = []
        for k in range(2 if not orch else 3):
            ax = nrm(rng.normal(0, 1, 3)); segs = []; a0 = rng.uniform(0, 360)
            for _ in range(3):
                L_ = rng.uniform(45, 105); segs.append((a0, L_)); a0 += L_ + rng.uniform(15, 40)
            rr = [rng.uniform(1.32, 1.55), rng.uniform(2.0, 2.25), rng.uniform(2.4, 2.6)][k]
            self.halos.append((rr, ax, segs, rng.uniform(0.15, 0.35) * rng.choice([-1, 1])))
        self.ringed = set(np.nonzero(ext)[0][: max(2, int(ext.sum() * 0.6))].tolist())
        self.core_axis = nrm(rng.normal(0, 1, 3) + V(0, 2.5, 0)); self.core_spin = rng.uniform(0.16, 0.26) * rng.choice([-1, 1])
        self.sway_axis = nrm(rng.normal(0, 1, 3)); self.sway_amp = rng.uniform(0.10, 0.16); self.sway_f = rng.uniform(0.05, 0.08)
        self.sway_ph = rng.uniform(0, 2 * math.pi)
        self.base = rot_axis(nrm(rng.normal(0, 1, 3)), rng.uniform(0, 2 * math.pi))
        self.pk = []                                           # internal data packets on the vertex net
        allE = np.vstack([self.E, self.CH]) if len(self.CH) else self.E
        for k in range(10 if not orch else 22):
            e = int(rng.integers(len(allE)))
            self.pk.append((allE[e], rng.uniform(0, 3.0), rng.uniform(0.9, 1.6), rng.uniform(2.0, 3.4)))
        self.vcol = None
        if orch:                                               # the full palette, distributed around the core
            ang = np.arctan2(self.dirs[:, 2], self.dirs[:, 0])
            self.vcol = [ORCH_PAL[int(((a + math.pi) / (2 * math.pi)) * 4) % 4] for a in ang]

    def outer_R(self, t):
        return rot_axis(self.sway_axis, self.sway_amp * math.sin(2 * math.pi * self.sway_f * t + self.sway_ph)) @ self.base

    def core_R(self, t):
        return rot_axis(self.core_axis, self.core_spin * t)

    def attach(self, direction, used):
        """outer vertex best facing a direction (for connections to terminate on)."""
        sc = self.dirs @ self.base.T @ nrm(direction) + 0.25 * self.ext - 0.6 * np.isin(np.arange(len(self.dirs)), list(used))
        return int(np.argmax(sc))

HUB_R = 0.30
ORCH_R = 0.72
for i, h in enumerate(HUBS):
    h['geo'] = TechHub(100 + 17 * i, HUB_R, [20, 18, 22, 19, 21, 17, 23, 18, 22][i], h['line'], h['memb'], h['acc'])
ORCH = dict(key='orch', P=P3['ORCH'], geo=TechHub(7, ORCH_R, 26, ORCH_PAL[1], ORCH_PAL[2], ORCH_PAL[3], orch=True))
ORCH['ico'] = None
def icosphere(level):
    t_ = (1 + 5 ** 0.5) / 2
    v = [(-1, t_, 0), (1, t_, 0), (-1, -t_, 0), (1, -t_, 0), (0, -1, t_), (0, 1, t_), (0, -1, -t_), (0, 1, -t_),
         (t_, 0, -1), (t_, 0, 1), (-t_, 0, -1), (-t_, 0, 1)]
    v = [nrm(p) for p in v]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        cache = {}; nf = []
        def mid(a, b):
            k = tuple(sorted((a, b)))
            if k not in cache: v.append(nrm((v[a] + v[b]) / 2)); cache[k] = len(v) - 1
            return cache[k]
        for a, b, c in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = nf
    E = set()
    for a, b, c in f: E |= {tuple(sorted(e)) for e in ((a, b), (b, c), (a, c))}
    return np.array(v), np.array(sorted(E)), np.array(f)
_iv, _ie, _if = icosphere(2)
_rng = np.random.default_rng(5)
ORCH['ico'] = (_iv * ORCH_R * 0.92, _ie, _if[_rng.random(len(_if)) < 0.16])
ORCH['ico_col'] = [ORCH_PAL[int(((math.atan2(p[2], p[0]) + math.pi) / (2 * math.pi)) * 4) % 4] for p in _iv]

# ----------------------------------------------------------------- connections (anamorphic curves)
NSAMP = 72
def _hermite_s(keys_u, keys_s, u):
    if len(keys_u) == 2:
        return lerp(keys_s[0], keys_s[1], u)
    return PchipInterpolator(keys_u, keys_s)(u)

def route(names, bow, s_override=None):
    """3D centreline for a 2D route through the named points. Lateral motion eases to rest at a via point,
    where the curve travels along the hero ray (invisible from the hero view), so the 3D curve stays smooth."""
    pts2 = [PT[n] for n in names]
    ss = [DEPTH[n] for n in names] if s_override is None else s_override
    segL = [np.linalg.norm(pts2[i + 1] - pts2[i]) for i in range(len(pts2) - 1)]
    cum = np.concatenate([[0], np.cumsum(segL)]); ku = cum / cum[-1]
    u = np.linspace(0, 1, NSAMP)
    c2 = np.zeros((NSAMP, 2))
    for i, uu in enumerate(u):
        k = min(int(np.searchsorted(ku, uu, side='right') - 1), len(segL) - 1)
        lu = (uu - ku[k]) / max(ku[k + 1] - ku[k], 1e-9)
        if len(pts2) > 2:
            e0 = 'in' if k > 0 else None; e1 = 'out' if k < len(segL) - 1 else None
            if e0 and e1: lu = s5(lu)
            elif e1: lu = _ease_end(lu)                  # first segment: comes to rest at the via ray
            elif e0: lu = 1 - _ease_end(1 - lu)          # last segment: leaves it from rest
        c2[i] = pts2[k] + (pts2[k + 1] - pts2[k]) * lu
    s = _hermite_s(list(ku), ss, u) + bow * np.sin(math.pi * u)
    P = np.array([C_H + s[i] * (w3(c2[i]) - C_H) for i in range(NSAMP)])
    return P, c2, s

def _ease_end(x):                 # zero velocity at x=1, unit velocity at x=0 (cubic)
    x = clamp(x); return x + x * x - x * x * x

def arclen(P):
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); return np.concatenate([[0], np.cumsum(seg)])

def frames_along(P):
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.zeros_like(P); B = np.zeros_like(P)
    n0 = np.cross(T[0], V(0.3, 1, 0.2)); n0 = nrm(n0)
    N[0] = n0
    for i in range(1, len(P)):                         # parallel transport
        v = N[i - 1] - T[i] * np.dot(N[i - 1], T[i]); N[i] = nrm(v)
    B = np.cross(T, N)
    return T, N, B

rng = np.random.default_rng(23)
CONN = []           # every connection: dict(kind, a, b, P, N, B, cum, ...)
def node_P(name):
    if name in PT_HUB: return HUBS[PT_HUB[name]]
    if name == 'ORCH': return ORCH
    return None
_used = {i: set() for i in range(len(HUBS))}; _used['orch'] = set()
for kind, lst in (('bundle', BUNDLES), ('spoke', SPOKES)):
    for item in lst:
        a, b = item[0], item[1]; via = list(item[2:])
        names = [a] + via + [b]
        bow = rng.uniform(0.045, 0.085) * rng.choice([-1, 1]) if kind == 'bundle' else rng.uniform(-0.05, 0.05)
        sov = None
        if via:                                           # cross the via ray well clear of the hub that sits on it
            sv = DEPTH[via[0]] + (0.13 if kind == 'spoke' else -0.12) * (1 if rng.random() < 0.5 else -1)
            sov = [DEPTH[a], sv, DEPTH[b]]
        P, c2, s = route(names, bow, sov)
        T, N, B = frames_along(P)
        cn = dict(kind=kind, a=a, b=b, names=names, P=P, c2=c2, s=s, T=T, N=N, B=B, cum=arclen(P),
                  phase=rng.uniform(0, 2 * math.pi), twist=rng.uniform(3.5, 5.5) * rng.choice([-1, 1]),
                  rad=rng.uniform(0.055, 0.075) if kind == 'bundle' else 0.035)
        for end, nm, idx in (('ea', a, 0), ('eb', b, -1)):
            node = node_P(nm)
            if node is None: cn[end] = None; continue
            key = PT_HUB[nm] if nm in PT_HUB else 'orch'
            d = P[5 if idx == 0 else -6] - P[idx]
            vi = node['geo'].attach(d, _used[key]); _used[key].add(vi)
            cn[end] = (node, vi)
        CONN.append(cn)
NB_ = sum(1 for c in CONN if c['kind'] == 'bundle')

# graph for the ignition cascade (from the Design hub, along the bundles)
def _ign_times():
    import heapq
    dist = {h['pt']: 1e9 for h in HUBS}; dist['L_BL'] = 0.0
    adj = {}
    for c in CONN:
        if c['kind'] != 'bundle': continue
        L_ = c['cum'][-1]
        adj.setdefault(c['a'], []).append((c['b'], L_)); adj.setdefault(c['b'], []).append((c['a'], L_))
    pq = [(0.0, 'L_BL')]
    while pq:
        d, n = heapq.heappop(pq)
        if d > dist[n]: continue
        for m, L_ in adj.get(n, []):
            if d + L_ < dist[m]: dist[m] = d + L_; heapq.heappush(pq, (dist[m], m))
    return dist
_d = _ign_times()
IGN0, IGN_V = 15.35, 4.2            # light leaves the Design hub at 15.35 s and travels 4.2 units/s
for h in HUBS:
    h['ign'] = IGN0 + _d[h['pt']] / IGN_V if h['key'] != 'design' else 9.0
for c in CONN:
    if c['kind'] != 'bundle': continue
    ia, ib = HUBS[PT_HUB[c['a']]]['ign'], HUBS[PT_HUB[c['b']]]['ign']
    c['fwd'] = ia <= ib
    c['t0'] = max(min(ia, ib), IGN0)
    c['dur'] = c['cum'][-1] / IGN_V
print('ignition:', {h['key']: round(h['ign'], 2) for h in HUBS}, file=sys.stderr)

# label reveal schedule (clusters of three, then all nine in the wide view)
REVEAL = {'design': 12.3, 'engineering': 19.9, 'manufacturing': 20.4, 'supply': 21.5, 'procurement': 21.8,
          'operations': 22.0, 'finance': 23.75, 'hr': 24.1, 'sales': 24.45}
RECEDE = 32.9                       # labels recede in turn from here
ORCH_IN = 28.3                      # the orchestrator assembles
ORCH_LABEL = 29.7
WAVES = [29.75, 31.35, 32.95, 34.55, 36.15, 37.75]   # coordinated orchestration waves
WAVE_V = 5.0
SPOKE_T = 1.15                      # every spoke delivers in the same time: synchronised arrival
FLAT = (39.05, 40.05)               # depth flattening into the logo plane (invisible from the hero view)
CONS0 = 39.55                       # consolidation start

# packets on the bundles (multidirectional exchange)
PK = []
for ci, c in enumerate(CONN):
    if c['kind'] != 'bundle': continue
    t = c['t0'] + c['dur'] + rng.uniform(0.1, 0.9)
    while t < 41.0:
        PK.append((ci, t, rng.choice([1, -1]), rng.uniform(1.6, 2.4), int(rng.integers(4))))
        t += rng.uniform(0.45, 1.0)

# ----------------------------------------------------------------- the planet (A1's planetary context)
LAND = np.load(args.land).astype(np.float32) / 255.0          # 360 x 720, lat 90..-90, lon -180..180
def land_at(lat, lon):
    i = np.clip(((90 - lat) / 0.5).astype(int), 0, 359); j = np.clip(((lon + 180) / 0.5).astype(int), 0, 719)
    return LAND[i, j]
_pd = fib_sphere(16000)
_lat = np.degrees(np.arcsin(_pd[:, 1])); _lon = np.degrees(np.arctan2(_pd[:, 2], _pd[:, 0]))
_land = land_at(_lat, _lon) > 0.5
PLANET_LAND = _pd[_land]
PLANET_SEA = _pd[~_land][::13]
_gr = []
for la in (-60, -30, 0, 30, 60):
    for lo in np.linspace(-180, 180, 140, endpoint=False):
        _gr.append((math.cos(math.radians(la)) * math.cos(math.radians(lo)), math.sin(math.radians(la)), math.cos(math.radians(la)) * math.sin(math.radians(lo))))
for lo in range(-180, 180, 30):
    for la in np.linspace(-85, 85, 70):
        _gr.append((math.cos(math.radians(la)) * math.cos(math.radians(lo)), math.sin(math.radians(la)), math.cos(math.radians(la)) * math.sin(math.radians(lo))))
PLANET_GRID = np.array(_gr)
CITIES = [(42.33, -83.05), (48.86, 2.35), (50.11, 8.68), (45.07, 7.69), (31.23, 121.47), (-19.97, -44.20)]
CITY_V = np.array([(math.cos(math.radians(a)) * math.cos(math.radians(o)), math.sin(math.radians(a)),
                    math.cos(math.radians(a)) * math.sin(math.radians(o))) for a, o in CITIES])

# ----------------------------------------------------------------- layout frame for the camera
DES = HUBS[0]['P']
C1c = np.mean([h['P'] for h in HUBS if h['cl'] == 0], 0)
C2c = np.mean([h['P'] for h in HUBS if h['cl'] == 1], 0)
C3c = np.mean([h['P'] for h in HUBS if h['cl'] == 2], 0)
AX = nrm((C3c - C1c) * V(1, 0, 1))                 # network axis (horizontal)
SD = np.array([-AX[2], 0.0, AX[0]])                # side direction (towards the hero half-space)
if SD[2] < 0: SD = -SD
UP = V(0, 1, 0)
MC = np.mean([h['P'] for h in HUBS], 0)
PLANET_C = DES - SD * 3.9 + AX * 0.9 + UP * 0.9
PLANET_R = 2.25
PLANET_ROT0 = rot_axis(UP, math.radians(-118))     # Atlantic facing the opening camera (as in A1)

# 3D dust (deterministic, sparse): depth cues only
_dr = np.random.default_rng(3)
DUST = _dr.uniform([-16, -9, -14], [18, 10, 18], (1500, 3))
DUST_A = _dr.uniform(0.25, 1.0, 1500)

# ----------------------------------------------------------------- camera
class Cam:
    def __init__(self, pos, tgt, off=(0.0, 0.0), up=(0.0, 1.0, 0.0)):
        self.C = np.asarray(pos, float); self.T = np.asarray(tgt, float)
        f = nrm(self.T - self.C)
        r = nrm(np.cross(f, up)); u = np.cross(r, f)
        self.R = np.stack([r, u, f])
        self.cx, self.cy = W / 2 + off[0], H / 2 + off[1]
        self.zf = float(np.linalg.norm(self.T - self.C))
    def to_cam(self, P):
        return (np.asarray(P) - self.C) @ self.R.T
    def project(self, P):
        c = self.to_cam(P); z = c[..., 2]
        zs = np.maximum(z, 1e-3)
        return np.stack([self.cx + FOC * c[..., 0] / zs, self.cy - FOC * c[..., 1] / zs], -1), z
    def plane_matrix(self, O, U, Vv):
        r, u, f = self.R
        d = np.asarray(O) - self.C
        Uv, Vw = np.asarray(U), np.asarray(Vv)
        rz = [Uv @ f, Vw @ f, d @ f]
        rx = [FOC * (Uv @ r) + self.cx * rz[0], FOC * (Vw @ r) + self.cx * rz[1], FOC * (d @ r) + self.cx * rz[2]]
        ry = [-FOC * (Uv @ u) + self.cy * rz[0], -FOC * (Vw @ u) + self.cy * rz[1], -FOC * (d @ u) + self.cy * rz[2]]
        return skia.Matrix.MakeAll(*rx, *ry, *rz), rz[2]
    def logo_matrix(self):
        return self.plane_matrix([0, 0, 0], [1, 0, 0], [0, -1, 0])[0]

# opening: from A1's last frame, a push into the Design hub cluster (principal-point offset keeps it on the plate's cluster)
PLATE_C = np.array([1561.0, 534.0])
OPEN_T1 = 11.9
F0 = nrm(AX + 0.20 * SD - 0.05 * UP)
OPEN_Z0, OPEN_Z1 = 9.6, 2.35
def _open_cam(t):
    u = s5((t - T_START) / (OPEN_T1 - T_START))
    z = OPEN_Z0 * math.exp(math.log(OPEN_Z1 / OPEN_Z0) * u)
    f = nrm(lerp(F0, nrm(AX + 0.42 * SD - 0.02 * UP), u))
    pos = DES - f * z
    off = np.array([601.0, -6.0]) * (1 - u)
    return pos, DES.copy(), off, z

# journey keyframes (time, position, look-at) -- built from the hub layout
def _hub(k): return HUBS[HKEY[k]]['P']
def WP(a, s_, y): return a * AX + s_ * SD + y * UP          # wall coordinates: along the network, out to the hero side, up
_FX, _FY = (FOC / W), (FOC / H)
def _fdir(yaw, pitch): return np.array([math.cos(pitch) * math.sin(yaw), math.sin(pitch), math.cos(pitch) * math.cos(yaw)])
def frame(anchors, guess, dist=None, height=None, focus=None):
    """Solve a camera (position + look direction, no roll) that puts world anchors at chosen normalised
    screen positions -- compositions are authored as 'this hub here, that hub there'."""
    gp, gt = guess
    f0 = nrm(gt - gp)
    x0 = np.r_[gp, math.atan2(f0[0], f0[2]), math.asin(f0[1])]
    def res(x):
        p, f = x[:3], _fdir(x[3], x[4])
        r = nrm(np.cross(f, UP)); u = np.cross(r, f)
        out = []
        for P, (sx, sy) in anchors:
            d = np.asarray(P) - p; z = d @ f
            out += [(0.5 + _FX * (d @ r) / z) - sx, (0.5 - _FY * (d @ u) / z) - sy]
        if dist is not None: out.append(0.03 * (np.linalg.norm(np.asarray(dist[0]) - p) - dist[1]))
        out.append(0.3 * (p[1] - (gp[1] if height is None else height)))   # camera height as authored
        out += list(0.004 * (p - gp))                      # weak prior: stay near the authored position
        return out
    x = least_squares(res, x0).x
    p, f = x[:3], _fdir(x[3], x[4])
    fp = anchors[0][0] if focus is None else focus
    return p, p + f * max((np.asarray(fp) - p) @ f, 0.5)
def _H(k): return HUBS[HKEY[k]]['P']
def aim(pos, P, at, focus=None):
    """Camera at an authored position; solve yaw/pitch so world point P lands at normalised screen point `at`."""
    f0 = nrm(np.asarray(P) - pos)
    x0 = [math.atan2(f0[0], f0[2]), math.asin(f0[1])]
    def res(x):
        f = _fdir(*x); r = nrm(np.cross(f, UP)); u = np.cross(r, f)
        d = np.asarray(P) - pos; z = d @ f
        return [(0.5 + _FX * (d @ r) / z) - at[0], (0.5 - _FY * (d @ u) / z) - at[1]]
    f = _fdir(*least_squares(res, x0).x)
    fp = P if focus is None else focus
    return pos, pos + f * max((np.asarray(fp) - pos) @ f, 0.5)
def _journey_keys():
    K = []
    p, g, _, _ = _open_cam(OPEN_T1)
    K.append((OPEN_T1, p, g))
    f1 = nrm(DES - p)
    # close study of the Design hub: a slow arc around it (Reference 01 framing)
    for t, ang, dist, lift_ in ((13.4, 0.42, 1.85, 0.18), (15.0, 0.80, 1.30, 0.28)):
        f = rot_axis(UP, ang) @ f1
        K.append((t, DES - f * dist + UP * lift_, DES + SD * 0.04 * (t - 12)))
    D, EN, MA, PR, SU, OP_, FI, HR, SA = (_H(k) for k in ('design', 'engineering', 'manufacturing', 'procurement', 'supply',
                                                          'operations', 'finance', 'hr', 'sales'))
    C1 = (D + EN + MA) / 3; C2 = (PR + SU + OP_) / 3; C3 = (FI + HR + SA) / 3
    # leave the Design hub: back out past its vertices, the planet behind it, the network waking ahead
    K.append((16.0,) + aim(WP(-9.0, 3.0, -1.2), D, (0.42, 0.60)))
    K.append((17.0,) + aim(WP(-9.6, 4.2, -0.75), D, (0.30, 0.66)))
    K.append((18.5,) + aim(WP(-9.3, 6.0, -0.4), lerp(D, C1, 0.6), (0.40, 0.62), focus=D))
    # cluster 1 (Design, Engineering, Manufacturing), seen obliquely from the Design end
    K.append((20.0,) + aim(WP(-8.0, 8.0, -0.1), C1, (0.46, 0.57), focus=MA))
    K.append((21.3,) + aim(WP(-5.8, 9.0, 0.6), lerp(C1, C2, 0.45), (0.46, 0.52), focus=MA))
    # cluster 2 (Procurement, Supply Chain, Operations): lateral tracking
    K.append((22.4,) + aim(WP(-3.6, 9.4, 1.3), C2, (0.50, 0.46), focus=SU))
    K.append((23.5,) + aim(WP(-1.4, 9.6, 1.5), C2, (0.40, 0.46), focus=SU))
    # cluster 3 (HR, Finance, Sales & Marketing)
    K.append((24.6,) + aim(WP(1.8, 12.0, 0.4), lerp(C2, C3, 0.65), (0.50, 0.50), focus=HR))
    K.append((25.6,) + aim(WP(4.0, 14.6, -0.2), C3, (0.55, 0.50), focus=FI))
    # the complete functional ecosystem, then the crane up that reveals the orchestrator
    K.append((27.0,) + aim(WP(4.0, 22.5, 1.6), MC, (0.47, 0.50)))
    K.append((28.6,) + aim(WP(4.1, 23.3, 4.2), MC, (0.47, 0.50)))
    K.append((30.6,) + aim(WP(4.2, 23.6, 8.4), MC, (0.47, 0.52), focus=ORCH['P']))
    K.append((32.4,) + aim(WP(4.2, 23.6, 9.6), MC, (0.47, 0.53), focus=ORCH['P']))
    return K
JK = _journey_keys()

# the orbit: wide ecosystem view -> overarching orchestrator view -> hero viewpoint
def _sph(theta, phi, r, tgt):
    return tgt + r * np.array([math.sin(theta) * math.cos(phi), math.sin(phi), math.cos(theta) * math.cos(phi)])
_side_theta = math.atan2(SD[0], SD[2])
def _to_sph(p, tg):
    d = p - tg; r = np.linalg.norm(d)
    return math.atan2(d[0], d[2]), math.asin(d[1] / r), r
_t0, _p0, _g0 = JK[-1]
_th0, _ph0, _r0 = _to_sph(_p0, _g0)
OT = [_t0, 35.6, 38.6]
OTH = [_th0, 0.40, 0.0]
OPH = [_ph0, math.radians(11), 0.0]
OR_ = [_r0, 17.2, FRONT_D]
OTG = [_g0, lerp(_g0, FRONT_T, 0.62), FRONT_T.copy()]
_cs = dict(bc_type=((1, 0.0), (1, 0.0)))
OT.append(OT[-1] + 1.0); OTH.append(OTH[-1]); OPH.append(OPH[-1]); OR_.append(OR_[-1]); OTG.append(OTG[-1])
_oth = PchipInterpolator(OT, OTH); _oph = PchipInterpolator(OT, OPH); _or = PchipInterpolator(OT, OR_)
_otg = [PchipInterpolator(OT, [g[k] for g in OTG]) for k in range(3)]
def _orbit(t):
    t = clamp(t, OT[0], OT[-1])
    tg = np.array([f(t) for f in _otg])
    return _sph(float(_oth(t)), float(_oph(t)), float(_or(t)), tg), tg

# dense track: journey keys (Catmull-Rom) blended into the orbit, then smoothed
FT = np.arange(T_START, 38.6 + 1e-6, 1 / 96)
_kt = np.array([k[0] for k in JK]); _kp = np.array([k[1] for k in JK]); _kg = np.array([k[2] for k in JK])
# extend the journey keys into the orbit so the spline arrives on it
for tt in (OT[0] + 0.5,):
    p_, g_ = _orbit(tt); _kt = np.append(_kt, tt); _kp = np.vstack([_kp, p_]); _kg = np.vstack([_kg, g_])
_spP = CubicSpline(_kt, _kp, bc_type='clamped'); _spG = CubicSpline(_kt, _kg, bc_type='clamped')
RP = np.zeros((len(FT), 3)); RG = np.zeros((len(FT), 3))
for i, t in enumerate(FT):
    if t <= OPEN_T1:
        p, g, _, _ = _open_cam(t)
    elif t < OT[0] + 0.5:
        p, g = _spP(t), _spG(t)
    else:
        p, g = _orbit(t)
    wb = sstep(OT[0], OT[0] + 0.5, t)
    if OPEN_T1 < t < OT[0] + 0.5 and wb > 0:
        po, go = _orbit(t); p = lerp(p, po, wb); g = lerp(g, go, wb)
    RP[i], RG[i] = p, g
SIG = 0.32 * 96
SP = ndimage.gaussian_filter1d(RP, SIG, axis=0, mode='nearest')
SG = ndimage.gaussian_filter1d(RG, SIG, axis=0, mode='nearest')
wsm = np.array([sstep(OPEN_T1 - 0.4, OPEN_T1 + 0.6, t) * (1 - sstep(35.5, 37.5, t)) for t in FT])[:, None]
CP = RP * (1 - wsm) + SP * wsm
CG = RG * (1 - wsm) + SG * wsm

def old_time(t):
    """V2 identity clock: new 43-47 s -> old 36-41 s, then 1:1."""
    if t < 43.0: return 36.0 + (t - 43.0)
    if t < 47.0: return 36.0 + (t - 43.0) * 1.25
    return 41.0 + (t - 47.0)

def id_camera(ot):
    u = s5((ot - 36.2) / (40.6 - 36.2))
    d0 = FRONT_D * 1.02
    D = math.exp(lerp(math.log(d0), math.log(WM_D), u))
    tgt = FRONT_T + (WM_T - FRONT_T) * u
    if ot > 40.6: D *= 1.0 - 0.004 * sstep(40.6, 45.0, ot)
    return tgt + V(0, 0, D), tgt

def camera(t):
    """returns pos, target, principal-point offset (px)"""
    if t < OPEN_T1 - 0.4:
        p, g, off, _ = _open_cam(t); return p, g, off * SS
    if t < 38.6:
        x = (t - T_START) * 96; i = int(np.clip(math.floor(x), 0, len(FT) - 2)); f = clamp(x - i)
        p = CP[i] * (1 - f) + CP[i + 1] * f; g = CG[i] * (1 - f) + CG[i + 1] * f
        off = np.zeros(2)
        if t < OPEN_T1:
            _, _, off, _ = _open_cam(t)
        return p, g, off * SS
    if t < 43.0:
        u = s5((t - 40.3) / 2.7)
        D = lerp(FRONT_D, FRONT_D * 1.02, u)
        return FRONT_T + V(0, 0, D), FRONT_T.copy(), np.zeros(2)
    p, g = id_camera(old_time(t))
    return p, g, np.zeros(2)

def make_cam(t):
    p, g, off = camera(t)
    return Cam(p, g, off)

# ----------------------------------------------------------------- Stellantis target (V2 identity, official vectors)
A_HEIGHT = QUAD['L'][2][1] - QUAD['L'][0][1]
TGT = logo_target.load(args.svg, A_HEIGHT, (APEX[0], QUAD['L'][0][1]))
LET = TGT['letters']; DOTS = TGT['dots']; AI_ = TGT['a_index']
def logo_rgb(col):
    if args.logo_color == 'svg' and col is not None: return (col[0], col[1], col[2])
    return WHITE
WM_BOX = [min(L['bbox'][0] for L in LET), min([L['bbox'][1] for L in LET] + [d['y'] - d['r'] for d in DOTS]),
          max(L['bbox'][2] for L in LET), max([L['bbox'][3] for L in LET] + [d['y'] + d['r'] for d in DOTS])]
def wm_framing():
    l, t, r, b = WM_BOX
    cx, cy = (l + r) / 2, -(t + b) / 2
    hfov_t = math.tan(VFOV / 2) * W / H
    D = max((r - l) / 0.66 / 2 / hfov_t, (b - t) / 0.5 / 2 / math.tan(VFOV / 2))
    return np.array([cx, cy, 0.0]), D
WM_T, WM_D = wm_framing()

def raster_path(path, box, res):
    l, t, r, b = box
    w, h = int(math.ceil((r - l) * res)), int(math.ceil((b - t) * res))
    s = skia.Surface(w, h); c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT)
    c.scale(res, res); c.translate(-l, -t)
    c.drawPath(path, skia.Paint(AntiAlias=True, Color=skia.ColorWHITE))
    return s.makeImageSnapshot().toarray()[:, :, 3].astype(np.float32) / 255.0
def sdf_from_cov(cov, res):
    inside = cov >= 0.5
    return ((ndimage.distance_transform_edt(~inside) - ndimage.distance_transform_edt(inside)) / res).astype(np.float32)
def quad_path(q):
    p = skia.Path(); p.moveTo(*q[0]); [p.lineTo(*v) for v in q[1:]]; p.close(); return p

MRES = 220.0 * SS
A_path = LET[AI_]['path']; A_box = LET[AI_]['bbox']
src_box = (min(QUAD['L'][:, 0].min(), A_box[0]) - 0.3, min(QUAD['L'][:, 1].min(), A_box[1]) - 0.3,
           max(QUAD['R'][:, 0].max(), A_box[2]) + 0.3, max(QUAD['R'][:, 1].max(), A_box[3]) + 0.3)
A_cov = raster_path(A_path, src_box, MRES); A_sdf = sdf_from_cov(A_cov, MRES)
L_cov = raster_path(quad_path(QUAD['L']), src_box, MRES)
keep_left = (A_cov * L_cov).sum() / max(L_cov.sum(), 1) > 0.25
_gd = (QUAD['G'][2] - QUAD['G'][1]) / np.linalg.norm(QUAD['G'][2] - QUAD['G'][1])
GAP = _gd * np.dot(QUAD['R'][0] - QUAD['G'][3], _gd)
G_DOCK = np.array([QUAD['G'][0] + GAP, QUAD['G'][1] + GAP, QUAD['R'][1], QUAD['R'][0]])
docked = quad_path(np.array([G_DOCK[0], G_DOCK[1], QUAD['R'][2], QUAD['R'][3]]))
docked.setFillType(skia.PathFillType.kWinding)
src_path = skia.Path(); src_path.addPath(docked)
if keep_left: src_path.addPath(quad_path(QUAD['L']))
DOCKED_UNION = docked
S_sdf = sdf_from_cov(raster_path(src_path, src_box, MRES), MRES)
LRES = 150.0 * SS
for i, L in enumerate(LET):
    if i == AI_: continue
    l, t, r, b = L['bbox']; pad = 0.15
    box = (l - pad, t - pad, r + pad, b + pad)
    L['sdf'] = sdf_from_cov(raster_path(L['path'], box, LRES), LRES); L['box'] = box; L['dmax'] = float(-L['sdf'].min())
REVEAL0, REVEAL_STEP, REVEAL_DUR = 38.45, 0.26, 1.2
for i, L in enumerate(LET):
    if i == AI_: continue
    L['t0'] = REVEAL0 + (abs(i - AI_) - 1) * REVEAL_STEP * 1.6 + (0.08 if i > AI_ else 0.0)
    L['side'] = -1 if i < AI_ else 1

# constellation particles: the neural points of the technical A (hubs, orchestrator, vertices) -> official dots
SRC_NAMES = [h['pt'] for h in HUBS] + ['ORCH'] + SEC_PTS
SRC = np.array([PT[n] for n in SRC_NAMES])
SRC_COL = [h['acc'] for h in HUBS] + [ORCH_PAL[2]] + [(168, 182, 255)] * len(SEC_PTS)
dst = np.array([[d['x'], d['y']] for d in DOTS]) if DOTS else np.zeros((0, 2))
PART = []
if len(dst):
    reps = int(math.ceil(len(dst) / len(SRC)))
    srcR = np.repeat(np.arange(len(SRC)), reps)
    cost = np.linalg.norm(SRC[srcR][:, None, :] - dst[None, :, :], axis=2)
    ri, ci = linear_sum_assignment(cost)
    for r_, c_ in zip(ri, ci): PART.append(dict(s=int(srcR[r_]), d=int(c_)))
for k_, p in enumerate(PART):
    a, b = SRC[p['s']], dst[p['d']]
    v = b - a; nr_ = np.array([-v[1], v[0]])
    p['a'] = a; p['b'] = b; p['ctrl'] = (a + b) / 2 + nr_ * (0.18 + 0.08 * math.sin(k_ * 1.7))
    rank = np.linalg.norm(a - APEX)
    p['t0'] = 36.95 + 0.85 * rank / 6.0 + 0.05 * ((k_ * 7) % 5)
    p['dur'] = 1.4 + 0.15 * ((k_ * 3) % 4) / 3
    p['tint'] = SRC_COL[p['s']]
dot_settle = [1e9] * len(DOTS)
for p in PART: dot_settle[p['d']] = p['t0'] + p['dur']

def _resolve_letter_times():
    for i, L in enumerate(LET):
        if i == AI_: continue
        l, tp, r, b = L['bbox']; tt = L['t0']
        while tt < 42.0:
            p, g = id_camera(tt); cam = Cam(p, g)
            pts, z = cam.project(np.array([[l, -tp, 0], [r, -b, 0]]))
            if pts[:, 0].min() > 0.04 * W and pts[:, 0].max() < 0.96 * W: break
            tt += 1 / FPS
        L['t0'] = tt
_resolve_letter_times()

# consolidation cells: the technical-A triangles (exact pieces), subdivided once
def _exact(name, piece):
    if name == 'APEX': return QUAD['L'][1] if piece == 'L' else QUAD['G'][0]
    return PT[name]
CELLS = []
for ti, (tri, pc) in enumerate(zip(TRIS, TRI_PIECE)):
    A_, B_, C_ = [_exact(n, pc) for n in tri]
    ab, bc, ca = (A_ + B_) / 2, (B_ + C_) / 2, (C_ + A_) / 2
    for sub in ((A_, ab, ca), (ab, B_, bc), (ca, bc, C_), (ab, bc, ca)):
        CELLS.append(dict(piece=pc, tri=np.array(sub), parent=ti))
_srcpts = np.array([PT[h['pt']] for h in HUBS] + [PT['ORCH']])
for c in CELLS:
    c['stag'] = float(np.min(np.linalg.norm(_srcpts - c['tri'].mean(0), axis=1)))
_sm = max(c['stag'] for c in CELLS)
for c in CELLS: c['stag'] /= _sm
CONS_R = 1.6 * _sm                  # growth radius that closes every surface

# ----------------------------------------------------------------- drawing primitives
def paint(col, a, width=None, blur=0.0, blend=None):
    p = skia.Paint(AntiAlias=True, Color4f=c4(col, a))
    if width is not None:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(width); p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur > 0.05: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if blend is not None: p.setBlendMode(blend)
    return p

NBINS = [0.0, 1.4, 3.0, 5.5, 9.0]
DOF_K = 30.0
def coc_sigma(z, zf, k=1.0):
    return min(9.0, DOF_K * k * abs(1.0 / max(z, 0.15) - 1.0 / zf)) * SS
def bin_of(sig):
    return int(np.argmin([abs(sig - b * SS) for b in NBINS]))
def bins_of(sig):
    return np.argmin(np.abs(sig[:, None] - np.array(NBINS)[None, :] * SS), axis=1)

TXT_PT = 100.0
def text_blob(text, tf, size, track_em):
    f = skia.Font(tf, TXT_PT); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias)
    f.setHinting(skia.FontHinting.kNone); f.setLinearMetrics(True)
    g = f.textToGlyphs(text); w = np.array(f.getWidths(g))
    xs = np.concatenate([[0], np.cumsum(w + track_em * TXT_PT)[:-1]])
    width = xs[-1] + w[-1]
    k = size / TXT_PT
    return f, g, xs, width * k, k
def draw_glyphs(c, f, g, xs, k, x0, y0, pnt):
    tb = skia.TextBlobBuilder(); tb.allocRunPos(f, list(g), [skia.Point(float(x), 0.0) for x in xs])
    c.save(); c.translate(x0, y0); c.scale(k, k); c.drawTextBlob(tb.make(), 0, 0, pnt); c.restore()

plate = skia.Image.open(args.plate)
if plate.width() != W: plate = plate.resize(W, H)
PLATE_CS = PLATE_C * SS

# ----------------------------------------------------------------- frame
class Bins:
    def __init__(self): self.b = [[] for _ in NBINS]
    def add(self, sig, fn): self.b[bin_of(sig)].append(fn)

def to_pts(S):
    return [skia.Point(float(x), float(y)) for x, y in S]

def poly_fn(S, w, col, a, col2=None):
    def fn(c):
        p = skia.Path(); p.addPoly(to_pts(S), False)
        if col2 is not None:
            sh = skia.GradientShader.MakeLinear([skia.Point(*S[0]), skia.Point(*S[-1])], [c4(col, a), c4(col2, a)])
            pt = skia.Paint(AntiAlias=True, Shader=sh, Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                            StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join, BlendMode=PLUS)
        else:
            pt = paint(col, a, width=w, blend=PLUS)
        c.drawPath(p, pt)
    return fn

def lines_fn(segs, w, col, a):
    def fn(c):
        p = skia.Path()
        for x0, y0, x1, y1 in segs: p.moveTo(x0, y0); p.lineTo(x1, y1)
        c.drawPath(p, paint(col, a, width=w, blend=PLUS))
    return fn

def dots_fn(S, r, col, a):
    def fn(c):
        pt = skia.Paint(AntiAlias=True, Color4f=c4(col, a), StrokeWidth=2 * r, StrokeCap=skia.Paint.kRound_Cap, BlendMode=PLUS)
        c.drawPoints(skia.Canvas.kPoints_PointMode, to_pts(S), pt)
    return fn

def glow_fn(x, y, r, col, a, core=None):
    def fn(c):
        sh = skia.GradientShader.MakeRadial(skia.Point(x, y), r, [c4(col, a), c4(col, a * 0.28), c4(col, 0)], [0, 0.35, 1])
        c.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
    return fn

def node_fn(x, y, r, col, a, ring=0.0, ringcol=None):
    def fn(c):
        sh = skia.GradientShader.MakeRadial(skia.Point(x, y), r * 4.2, [c4(col, 0.34 * a), c4(col, 0.09 * a), c4(col, 0)], [0, 0.3, 1])
        c.drawCircle(x, y, r * 4.2, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
        sh = skia.GradientShader.MakeRadial(skia.Point(x, y), r * 1.25, [c4((255, 255, 255), a), c4(mix(col, (255, 255, 255), 0.5), a), c4(col, 0)], [0, 0.55, 1])
        c.drawCircle(x, y, r * 1.25, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
        if ring > 0:
            c.drawCircle(x, y, r * 2.6, paint(ringcol or col, 0.55 * a * ring, width=max(0.8 * SS, r * 0.16), blend=PLUS))
    return fn

def tri_fn(S, col, a_apex, a_base, col2=None):
    def fn(c):
        p = skia.Path(); p.moveTo(*S[0]); p.lineTo(*S[1]); p.lineTo(*S[2]); p.close()
        mid = (S[1] + S[2]) / 2
        sh = skia.GradientShader.MakeLinear([skia.Point(*S[0]), skia.Point(*mid)], [c4(col, a_apex), c4(col2 or col, a_base)])
        c.drawPath(p, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
    return fn

def tri_grad_fn(S, shader_pts, cols):
    def fn(c):
        p = skia.Path(); p.moveTo(*S[0]); p.lineTo(*S[1]); p.lineTo(*S[2]); p.close()
        sh = skia.GradientShader.MakeLinear([skia.Point(*shader_pts[0]), skia.Point(*shader_pts[1])], cols)
        c.drawPath(p, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
    return fn

def packet_fn(hs, ts, w, col, a):
    def fn(c):
        sh = skia.GradientShader.MakeLinear([skia.Point(*ts), skia.Point(*hs)], [c4(col, 0), c4(col, 0.9 * a)])
        c.drawLine(ts[0], ts[1], hs[0], hs[1], skia.Paint(AntiAlias=True, Shader=sh, StrokeWidth=w, Style=skia.Paint.kStroke_Style,
                                                         StrokeCap=skia.Paint.kButt_Cap, BlendMode=PLUS))
        c.drawCircle(hs[0], hs[1], w * 1.6, paint(col, 0.35 * a, blur=w, blend=PLUS))
        c.drawCircle(hs[0], hs[1], w * 0.55, paint((255, 255, 255), a, blend=PLUS))
    return fn

def arc_fn(M, rr, a0, sweep, col, a, w):
    def fn(c):
        c.save(); c.concat(M)
        arc = skia.Path(); arc.addArc(skia.Rect.MakeLTRB(-rr, -rr, rr, rr), a0, sweep)
        c.drawPath(arc, paint(col, a, width=w, blend=PLUS)); c.restore()
    return fn

ZN = 0.10
def split_runs(S, Z, zmin=ZN):
    ok = Z > zmin
    if ok.all(): return [(S, Z)]
    runs = []; i = 0; n = len(Z)
    while i < n:
        if not ok[i]: i += 1; continue
        j = i
        while j < n and ok[j]: j += 1
        if j - i >= 2: runs.append((S[i:j], Z[i:j]))
        i = j
    return runs

def near_fade(z): return sstep(0.12, 0.6, z)

def wave_boost(t, P, src):
    """coordinated orchestration wave: a shell of light expanding from the orchestrator."""
    if t < WAVES[0]: return 0.0 if np.ndim(P) == 1 else np.zeros(len(P))
    d = np.linalg.norm(np.atleast_2d(P) - src, axis=-1)
    b = np.zeros(len(d))
    for w0 in WAVES:
        if t < w0: break
        r = (t - w0) * WAVE_V
        b += 0.55 * np.exp(-((d - r) / 1.1) ** 2) * math.exp(-(t - w0) / 3.5)
    return b if np.ndim(P) > 1 else float(b[0])

def emit_hub(B, cam, geo, Pc, k, t, vis, wave, zf, dofk, ignite=0.0, dormant=0.0, palette_shift=None):
    """Reference-01 technical hub into the depth bins."""
    if vis <= 0.004 or k <= 0: return
    Ro = geo.outer_R(t); Rc = geo.core_R(t)
    Vw = Pc + k * (geo.V @ Ro.T)
    Iw = Pc + k * (geo.I @ Ro.T)
    S, Z = cam.project(Vw); SI, ZI = cam.project(Iw)
    (cx, cy), cz = cam.project(Pc)
    if cz < -2.5 * geo.R * k: return
    lw = lambda z: max(0.8 * SS, min(3.2 * SS, FOC * 0.0030 * (1.0 if not geo.orch else 1.1) / max(z, 0.2)))
    bright = vis * (1.0 + wave + 0.8 * ignite)
    lcol = mix(geo.line, (255, 255, 255), 0.12 + 0.35 * min(wave + ignite, 1.0))
    # membranes (translucent spike facets)
    for (ap_, b_, c_, f_) in geo.M:
        zz = np.array([Z[ap_], Z[b_], Z[c_]])
        if zz.min() <= ZN: continue
        tri = np.array([S[ap_], S[b_], S[c_]])
        mc = geo.vcol[ap_] if geo.vcol else geo.memb
        a0 = 0.40 * f_ * bright * near_fade(zz.min())
        B.add(coc_sigma(zz.mean(), zf, dofk), tri_fn(tri, mix(mc, (255, 255, 255), 0.30), a0, 0.09 * f_ * bright, mc))
    # vertex net: hull edges, chords, inner connections -- grouped per depth bin
    groups = {}
    def addseg(p0, p1, z0, z1, kind):
        if min(z0, z1) <= ZN: return
        zm = 0.5 * (z0 + z1)
        b_ = bin_of(coc_sigma(zm, zf, dofk))
        groups.setdefault((b_, kind), []).append((p0[0], p0[1], p1[0], p1[1], zm, min(z0, z1)))
    for a, b in geo.E: addseg(S[a], S[b], Z[a], Z[b], 'e')
    for a, b in geo.CH: addseg(S[a], S[b], Z[a], Z[b], 'c')
    for a, b in geo.IE: addseg(S[a], SI[b], Z[a], ZI[b], 'i')
    for a, b in geo.II: addseg(SI[a], SI[b], ZI[a], ZI[b], 'i')
    for (b_, kind), segs in groups.items():
        zm = np.mean([s[4] for s in segs]); nf = near_fade(min(s[5] for s in segs))
        al = {'e': 0.78, 'c': 0.30, 'i': 0.42}[kind] * bright * nf
        w = lw(zm) * {'e': 1.0, 'c': 0.75, 'i': 0.8}[kind]
        col = lcol if kind == 'e' else mix(lcol, geo.memb, 0.35)
        B.b[b_].append(lines_fn([s[:4] for s in segs], w, col, al))
    # point-cloud core
    Cw = Pc + k * (geo.core @ Rc.T)
    SC, ZC = cam.project(Cw)
    ok = ZC > ZN
    if ok.any():
        front = ((Cw - Pc) @ nrm(cam.C - Pc)) > 0
        dr = max(0.6 * SS, FOC * 0.0060 * k * geo.R / max(cz, 0.2))
        sig = coc_sigma(max(cz, 0.2), zf, dofk)
        if cz > 0.25:                                  # the core reads as a dark glass sphere carrying the dots
            rc = FOC * 0.60 * geo.R * k / cz
            def glass(c, cx=cx, cy=cy, rc=rc, col=geo.line, a=bright * near_fade(cz)):
                sh = skia.GradientShader.MakeRadial(skia.Point(cx - 0.25 * rc, cy - 0.3 * rc), rc * 1.25,
                                                    [c4(mix(col, (20, 40, 90), 0.7), 0.20 * a), c4((10, 20, 50), 0.10 * a), c4(col, 0.0)], [0, 0.7, 1])
                c.drawCircle(cx, cy, rc * 1.02, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
                c.drawCircle(cx, cy, rc, paint(col, 0.22 * a, width=max(0.6 * SS, rc * 0.012), blend=PLUS))
            B.add(sig, glass)
        for msk, aa in ((ok & front, 0.88), (ok & ~front, 0.30)):
            if msk.any():
                B.add(sig, dots_fn(SC[msk], min(dr, 3.0 * SS), mix(geo.line, (255, 255, 255), 0.45), aa * bright * near_fade(cz)))
    # halos: partial rings in slowly turning planes
    for (rr, ax, segs, spd) in geo.halos:
        Rh = rot_axis(ax, spd * t) @ Ro
        U, Vv = Rh[:, 0], Rh[:, 1]
        M, zz = cam.plane_matrix(Pc, U, Vv)
        if zz <= 0.3: continue
        w = max(0.6 * SS, lw(zz) * 0.9) * zz / FOC
        for a0, L_ in segs:
            B.add(coc_sigma(zz, zf, dofk), arc_fn(M, rr * geo.R * k, a0, L_, mix(geo.line, geo.memb, 0.4), 0.42 * bright * near_fade(zz), w))
    # vertices
    for i in range(len(geo.V)):
        z = Z[i]
        if z <= ZN: continue
        r = max(1.2 * SS, FOC * 0.0125 * k * geo.R / z * (1.4 if geo.ext[i] else 1.0))
        r = min(r, 10 * SS)
        col = geo.vcol[i] if geo.vcol else (mix(geo.line, geo.acc, 0.5) if geo.ext[i] else geo.line)
        B.add(coc_sigma(z, zf, dofk), node_fn(S[i][0], S[i][1], r, col, min(1.0, 0.95 * bright) * near_fade(z),
                                              ring=1.0 if i in geo.ringed else 0.0))
    for i in range(len(geo.I)):
        z = ZI[i]
        if z <= ZN: continue
        r = max(0.9 * SS, FOC * 0.006 * k * geo.R / z)
        B.add(coc_sigma(z, zf, dofk), node_fn(SI[i][0], SI[i][1], min(r, 6 * SS), geo.line, 0.7 * bright * near_fade(z)))
    # internal packets
    allE = np.vstack([geo.E, geo.CH]) if len(geo.CH) else geo.E
    for (e, t0, per, spd) in geo.pk:
        q = ((t - t0) % per) / per * spd
        if q > 1: continue
        a, b = e
        pa, pb = Vw[a], Vw[b]
        head = pa + (pb - pa) * q; tail = pa + (pb - pa) * max(q - 0.22, 0)
        (hs, hz), (ts, tz) = cam.project(head), cam.project(tail)
        if min(hz, tz) <= ZN: continue
        B.add(coc_sigma(hz, zf, dofk), packet_fn(hs, ts, max(1.0 * SS, FOC * 0.008 * k * geo.R / hz), (235, 245, 255), 0.85 * bright * near_fade(hz)))
    # core glow + soft volumetric light
    if cz > 0.2:
        rg = FOC * geo.R * k * (0.95 if not geo.orch else 1.2) / cz
        cc = geo.acc if not geo.orch else ORCH_PAL[2]
        B.add(coc_sigma(cz, zf, dofk), glow_fn(cx, cy, rg * 3.4, mix(cc, geo.line, 0.5), (0.10 + 0.12 * ignite + 0.10 * wave) * vis))
        B.add(coc_sigma(cz, zf, dofk), glow_fn(cx, cy, rg, mix(cc, (255, 255, 255), 0.35), (0.24 + 0.5 * ignite + 0.4 * wave) * vis))
        B.add(coc_sigma(cz, zf, dofk), glow_fn(cx, cy, rg * 0.28, (255, 255, 255), (0.30 + 0.5 * ignite) * vis))

def strand_points(cn, j, t, hel, kscale):
    """DNA-like intertwined strands around the connection centreline; they converge on the end vertices."""
    P, N, Bv = cn['P'], cn['N'], cn['B']
    u = np.linspace(0, 1, len(P))
    taper = np.sin(np.pi * u) ** 0.55
    nstr = 6 if cn['kind'] == 'bundle' else 3
    r0 = cn['rad'] * hel * [1.0, 1.0, 0.62, 0.62, 1.35, 1.35][j % 6]
    tw = cn['twist'] * [1.0, 1.0, 1.6, 1.6, 0.55, 0.55][j % 6]
    ph = cn['phase'] + (math.pi if j % 2 else 0.0) + [0, 0, 0.9, 0.9, 2.1, 2.1][j % 6] + 0.6 * t * (1 if j % 2 else -1) * 0.25
    ang = ph + tw * u * 2 * math.pi
    off = (r0 * taper)[:, None] * (np.cos(ang)[:, None] * N + np.sin(ang)[:, None] * Bv)
    Q_ = P + off
    # endpoints attach to the hub's outer vertices
    for end, sl in (('ea', 0), ('eb', 1)):
        e = cn[end]
        if e is None: continue
        node, vi = e
        geo = node['geo']
        Vw = node['P'] + kscale[node['key']] * (geo.outer_R(t) @ geo.V[vi])
        w_ = (1 - u / 0.22).clip(0, 1) ** 2 if sl == 0 else (1 - (1 - u) / 0.22).clip(0, 1) ** 2
        Q_ += w_[:, None] * (Vw - (P[0] if sl == 0 else P[-1]))[None, :]
    return Q_

LABEL_SIDE = {'design': (-1, 1), 'engineering': (1, -1), 'manufacturing': (-1, 1), 'supply': (1, 1),
              'procurement': (-1, 1), 'operations': (1, -1), 'finance': (1, 1), 'hr': (-1, -1), 'sales': (-1, -1)}

def render(t):
    surf = skia.Surface(W, H); canvas = surf.getCanvas()
    canvas.clear(skia.Color4f(0, 0, 0, 1))
    cam = make_cam(t)
    zf = max(cam.zf, 0.5)
    net_in = sstep(9.55, 10.9, t)
    idk = sstep(41.0, 42.3, t)                         # network embeds into the identity
    net_vis = 1.0 - idk
    flat = s5((t - FLAT[0]) / (FLAT[1] - FLAT[0]))
    dofk = (1.0 - 0.65 * sstep(33.0, 37.5, t)) * (1 - flat)

    # background: deep navy volume, to pure black for the identity
    bg_a = net_in * (1.0 - sstep(38.0, 41.0, t))
    if bg_a > 0:
        sh = skia.GradientShader.MakeRadial(skia.Point(W * 0.5, H * 0.5), W * 0.8,
                                            [skia.Color4f(0.028, 0.045, 0.10, bg_a), skia.Color4f(0.010, 0.016, 0.040, bg_a), skia.Color4f(0, 0, 0, bg_a)],
                                            [0.0, 0.55, 1.0])
        canvas.drawPaint(skia.Paint(Shader=sh))

    # plate (A1 last frame) during the push-in
    pa = 1.0 - sstep(10.1, 11.25, t)
    if pa > 0:
        _, _, _, z = _open_cam(t)
        s = OPEN_Z0 / z
        dt = t - T_START + 1.0 / FPS
        s *= math.exp(-0.0015 * FPS * 0.3 * (1 - math.exp(-dt / 0.3)))       # carry A1's own slow pull-back for a beat
        (hx, hy), _ = cam.project(DES)
        canvas.save(); canvas.translate(hx, hy); canvas.scale(s, s); canvas.translate(*(-PLATE_CS))
        p = skia.Paint(AntiAlias=True)
        blur = 6.0 * SS * sstep(9.9, 11.0, t)
        if blur > 0.1: p.setImageFilter(skia.ImageFilters.Blur(blur / s, blur / s))
        p.setAlphaf(pa)
        canvas.drawImage(plate, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), p)
        canvas.restore()

    B = Bins()
    labels = []
    hub_k = lerp(1.0, 0.27, s5((t - 34.0) / 3.6))           # hubs become neural points for the A
    hel = lerp(1.0, 0.10, s5((t - 33.4) / 4.4))              # bundles tighten into lines
    kscale = {h['key']: hub_k for h in HUBS}; kscale['orch'] = hub_k * lerp(1, 0.85, s5((t - 34.0) / 3.6))
    orch_in = s5((t - ORCH_IN) / 1.5)
    hero_mesh = sstep(34.5, 37.8, t)
    OP = ORCH['P']

    def pos3(name):
        P = P3[name]
        return lerp(P, w3(PT[name]), flat) if flat > 0 else P

    if net_in > 0 and net_vis > 0:
        # dust
        da = net_in * (1 - sstep(33.0, 37.0, t)) * 0.5
        if da > 0.01:
            SD_, ZD = cam.project(DUST)
            ok = (ZD > 0.3) & (SD_[:, 0] > -50) & (SD_[:, 0] < W + 50) & (SD_[:, 1] > -50) & (SD_[:, 1] < H + 50)
            if ok.any():
                sig = np.array([coc_sigma(z, zf, dofk) for z in ZD[ok]])
                bb = bins_of(sig)
                for bi in np.unique(bb):
                    m = bb == bi
                    B.b[bi].append(dots_fn(SD_[ok][m], 0.9 * SS, (150, 180, 255), da * 0.35))

        # planet: dotted continents, graticule, city links to the Design hub
        pv = net_in * (1 - sstep(22.0, 25.5, t))
        if pv > 0.01:
            Rp = PLANET_ROT0 @ rot_axis(UP, 0.035 * (t - T_START))
            for pts, rr, aa, col in ((PLANET_LAND, 1.0, 1.0, (130, 210, 255)), (PLANET_SEA, 1.0, 0.16, (90, 140, 230)),
                                     (PLANET_GRID, 1.004, 0.14, (110, 160, 240))):
                Pw = PLANET_C + PLANET_R * rr * (pts @ Rp.T)
                Sp, Zp = cam.project(Pw)
                ok = Zp > 0.3
                front = ((Pw - PLANET_C) @ nrm(cam.C - PLANET_C)) > -0.05 * PLANET_R
                (pcx, pcy), pcz = cam.project(PLANET_C)
                sig = coc_sigma(max(pcz, 0.3), zf, dofk)
                dr = max(0.6 * SS, FOC * 0.0085 / max(pcz, 0.3))
                for msk, ka in ((ok & front, 1.0), (ok & ~front, 0.16)):
                    if msk.any():
                        B.add(sig, dots_fn(Sp[msk], min(dr, 2.2 * SS), col, aa * ka * pv))
            (pcx, pcy), pcz = cam.project(PLANET_C)
            if pcz > 0.5:
                rr = FOC * PLANET_R / pcz
                def rim(c, pcx=pcx, pcy=pcy, rr=rr, pv=pv):
                    sh = skia.GradientShader.MakeRadial(skia.Point(pcx, pcy), rr * 1.06,
                                                        [c4((40, 90, 200), 0.0), c4((40, 90, 200), 0.0), c4((90, 170, 255), 0.15 * pv), c4((90, 170, 255), 0)],
                                                        [0, 0.88, 0.945, 1.0])
                    c.drawCircle(pcx, pcy, rr * 1.06, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
                B.add(coc_sigma(pcz, zf, dofk), rim)
            for ci_, cv in enumerate(CITY_V):           # A1's city links, now arriving at the Design hub
                Pc_ = PLANET_C + PLANET_R * (Rp @ cv)
                if ((Pc_ - PLANET_C) @ nrm(cam.C - PLANET_C)) < 0: continue
                Pd = DES + 0.05 * V(math.sin(ci_), math.cos(ci_ * 1.3), 0)
                mid = (Pc_ + Pd) / 2 + nrm(Pc_ - PLANET_C) * 1.2 + UP * 0.4
                u = np.linspace(0, 1, 40)[:, None]
                arc = (1 - u) ** 2 * Pc_ + 2 * u * (1 - u) * mid + u ** 2 * Pd
                Sa, Za = cam.project(arc)
                for Sr, Zr in split_runs(Sa, Za):
                    zm = Zr.mean()
                    B.add(coc_sigma(zm, zf, dofk), poly_fn(Sr, max(0.8 * SS, FOC * 0.0022 / zm), (120, 200, 255), 0.35 * pv * near_fade(Zr.min()), (226, 122, 214)))
                (sx, sy), sz = cam.project(Pc_)
                if sz > 0.3: B.add(coc_sigma(sz, zf, dofk), node_fn(sx, sy, max(1.2 * SS, FOC * 0.012 / sz), (150, 215, 255), 0.9 * pv, ring=1.0))

        # membranes of the technical A (large translucent triangles spanning between hubs)
        for ti, tri in enumerate(TRIS):
            base = (0.032 if ti in JOURNEY_MEMB else 0.0)
            ign_ = min(HUBS[PT_HUB[n]]['ign'] if n in PT_HUB else 99 for n in tri)
            jv = sstep(ign_ + 0.6, ign_ + 2.2, t) * (1 - sstep(27.5, 30.0, t) * 0.4)
            a_m = base * jv + 0.075 * hero_mesh
            a_m *= net_vis * net_in
            if a_m <= 0.003: continue
            Pw = np.array([pos3(n) for n in tri]); Sm, Zm = cam.project(Pw)
            if Zm.min() <= 0.3: continue
            sig = coc_sigma(Zm.mean(), zf, dofk)
            if TRI_PIECE[ti] == 'G':
                sg_ = lerp(DEPTH['ORCH'], 1.0, flat)
                g0, g1 = cam.project(lift(GRAD[0], sg_))[0], cam.project(lift(GRAD[2], sg_))[0]
                B.add(sig, tri_grad_fn(Sm, (g0, g1), [c4(GRAD[1], a_m * 1.3), c4(GRAD[3], a_m * 1.3)]))
            else:
                B.add(sig, tri_fn(Sm, (200, 206, 255), a_m * 1.15, a_m * 0.7))

        # fine mesh filaments (secondary vertices and edges of the technical A)
        for a, b in MESH:
            ia = min([HUBS[PT_HUB[n]]['ign'] for n in (a, b) if n in PT_HUB] or [20.0])
            mv = (0.16 * sstep(ia + 0.5, ia + 2.0, t) + 0.38 * hero_mesh) * net_in * net_vis
            if mv <= 0.004: continue
            P0, P1 = pos3(a), pos3(b)
            u = np.linspace(0, 1, 12)[:, None]
            Pm = P0 + (P1 - P0) * u
            Sm, Zm = cam.project(Pm)
            for Sr, Zr in split_runs(Sm, Zm):
                zm = Zr.mean()
                B.add(coc_sigma(zm, zf, dofk), poly_fn(Sr, max(0.7 * SS, FOC * 0.0016 / zm), (150, 172, 245), mv * near_fade(Zr.min())))
        for n in SEC_PTS:                                  # intermediate neural points (not hubs)
            ia = 18.0 if n in ('LOM', 'LIM') else 19.5
            sv = (0.55 * sstep(ia, ia + 1.5, t) + 0.45 * hero_mesh) * net_in * net_vis
            if sv <= 0.01: continue
            Pn = pos3(n)
            (sx, sy), z = cam.project(Pn)
            if z <= 0.2: continue
            wb = wave_boost(t, Pn, OP)
            B.add(coc_sigma(z, zf, dofk), node_fn(sx, sy, max(1.1 * SS, FOC * 0.007 / z), (170, 186, 255), min(1, sv * (0.8 + wb)), ring=0.6))

        # connections: hub bundles and orchestrator spokes
        for ci, cn in enumerate(CONN):
            if cn['kind'] == 'bundle':
                prog = clamp((t - cn['t0']) / max(cn['dur'], 0.1))
                if prog <= 0: continue
                cv = net_in * net_vis
                lo, hi = (0.0, prog) if cn['fwd'] else (1.0 - prog, 1.0)
                col_a = HUBS[PT_HUB[cn['a']]]['line']; col_b = HUBS[PT_HUB[cn['b']]]['line']
                base_a = 0.66
            else:
                hi_ = HUBS[PT_HUB[cn['b']]] if cn['b'] in PT_HUB else None
                sp = clamp((t - (ORCH_IN + 0.5 + 0.06 * (ci - NB_))) / 1.1)
                if sp <= 0: continue
                cv = net_in * net_vis
                lo, hi = 0.0, s5(sp)
                col_a = ORCH_PAL[((ci - NB_) * 3) % 4]; col_b = hi_['line'] if hi_ else ORCH_PAL[0]
                base_a = 0.58
            nstr = 6 if cn['kind'] == 'bundle' else 3
            P = cn['P']
            if flat > 0:
                cn_flat = dict(cn)
                Pf = np.array([w3(c) for c in cn['c2']])
                cn_flat['P'] = lerp(P, Pf, flat)
                cnu = cn_flat
            else:
                cnu = cn
            wb = wave_boost(t, cnu['P'][len(P) // 2], OP)
            n0_ = int(lo * (len(P) - 1)); n1_ = int(math.ceil(hi * (len(P) - 1)))
            if n1_ - n0_ >= 1:                              # soft luminous sheath around the bundle
                Sg, Zg = cam.project(cnu['P'][n0_:n1_ + 1])
                for Sr, Zr in split_runs(Sg, Zg, 0.3):
                    for k0 in range(0, len(Sr) - 1, 12):
                        Sc = Sr[k0:k0 + 13]; Zc = Zr[k0:k0 + 13]
                        if len(Sc) < 2: continue
                        zm = Zc.mean()
                        w = min(60 * SS, FOC * cn['rad'] * hel * 2.6 / zm)
                        B.add(min(9.0, coc_sigma(zm, zf, dofk) + 3.0) * SS if False else coc_sigma(zm, zf, dofk) + 3.0 * SS,
                              poly_fn(Sc, max(w, 1.5 * SS), mix(col_a, col_b, 0.5), 0.07 * cv * (1 + wb) * near_fade(Zc.min())))
            for j in range(nstr):
                Qs = strand_points(cnu, j, t, hel, kscale)
                n0 = int(lo * (len(Qs) - 1)); n1 = int(math.ceil(hi * (len(Qs) - 1)))
                if n1 - n0 < 1: continue
                Qs = Qs[n0:n1 + 1]
                Sq, Zq = cam.project(Qs)
                strength = [1.0, 1.0, 0.65, 0.65, 0.38, 0.38][j % 6]
                for Sr, Zr in split_runs(Sq, Zq):
                    for k0 in range(0, len(Sr) - 1, 9):     # chunks: own width, depth bin
                        Sc = Sr[k0:k0 + 10]; Zc = Zr[k0:k0 + 10]
                        if len(Sc) < 2: continue
                        zm = Zc.mean()
                        w = max(0.8 * SS, min(3.5 * SS, FOC * (0.0046 if cn['kind'] == 'bundle' else 0.0036) * strength / zm))
                        al = base_a * strength * cv * (1 + 0.9 * wb) * near_fade(Zc.min())
                        u0 = (n0 + k0) / (len(P) - 1); u1 = min((n0 + k0 + len(Sc) - 1) / (len(P) - 1), 1)
                        B.add(coc_sigma(zm, zf, dofk), poly_fn(Sc, w, mix(col_a, col_b, u0), al, mix(col_a, col_b, u1)))
            # ignition front: a bright head while the bundle is being drawn
            if cn['kind'] == 'bundle' and 0 < prog < 1:
                uh = hi if cn['fwd'] else lo
                ih = int(uh * (len(P) - 1)); head = cnu['P'][ih]
                (hs, hz) = cam.project(head)
                if hz > 0.2:
                    B.add(coc_sigma(hz, zf, dofk), node_fn(hs[0], hs[1], max(1.5 * SS, FOC * 0.012 / hz), (210, 235, 255), 0.95 * cv))
        # packets on bundles
        pf = net_in * net_vis * (1 - sstep(39.6, 40.8, t))
        for (ci, t0, dirn, spd, j) in PK:
            if t < t0: continue
            cn = CONN[ci]
            L_ = cn['cum'][-1]
            sv = (t - t0) * spd
            if sv > L_ + 0.4: continue
            cnu = cn if flat <= 0 else dict(cn, P=lerp(cn['P'], np.array([w3(c) for c in cn['c2']]), flat))
            Qs = strand_points(cnu, j, t, hel, kscale)
            if dirn < 0: Qs = Qs[::-1]
            cum = arclen(Qs)
            def at(sv_):
                sv_ = clamp(sv_, 0, cum[-1]); i_ = int(np.clip(np.searchsorted(cum, sv_) - 1, 0, len(cum) - 2))
                return Qs[i_] + (Qs[i_ + 1] - Qs[i_]) * ((sv_ - cum[i_]) / max(cum[i_ + 1] - cum[i_], 1e-6))
            head, tail = at(sv), at(sv - 0.32)
            (hs, hz), (ts_, tz) = cam.project(head), cam.project(tail)
            if min(hz, tz) <= 0.15: continue
            fade = min(1.0, sv / 0.3, (L_ + 0.4 - sv) / 0.4) * pf * near_fade(hz)
            a_col = HUBS[PT_HUB[cn['a'] if dirn > 0 else cn['b']]]['acc']
            B.add(coc_sigma(hz, zf, dofk), packet_fn(hs, ts_, max(1.3 * SS, min(5 * SS, FOC * 0.011 / hz)), mix(a_col, (220, 240, 255), 0.45), fade))
        # orchestration pulses: leave the orchestrator together, arrive at every hub together
        for w0 in WAVES:
            for back in (0, 1):
                tw_ = t - w0 - back * 0.75
                if tw_ < 0 or tw_ > SPOKE_T + 0.3: continue
                for cn in CONN:
                    if cn['kind'] != 'spoke': continue
                    q = clamp(tw_ / SPOKE_T)
                    q = q if not back else 1 - q
                    Pq = lerp(cn['P'], np.array([w3(c) for c in cn['c2']]), flat) if flat > 0 else cn['P']
                    i_ = q * (len(Pq) - 1); i0 = int(min(i_, len(Pq) - 2)); f_ = i_ - i0
                    head = Pq[i0] + (Pq[i0 + 1] - Pq[i0]) * f_
                    i2 = clamp(i_ - (6 if not back else -6), 0, len(Pq) - 1)
                    tail = Pq[int(i2)]
                    (hs, hz), (ts_, tz) = cam.project(head), cam.project(tail)
                    if min(hz, tz) <= 0.15: continue
                    fa = net_in * net_vis * min(1, tw_ / 0.15, (SPOKE_T + 0.3 - tw_) / 0.3) * (0.55 if back else 1.0) * orch_in
                    B.add(coc_sigma(hz, zf, dofk), packet_fn(hs, ts_, max(1.3 * SS, FOC * 0.010 / hz), ORCH_PAL[2] if not back else ORCH_PAL[0], fa))

        # hubs
        for hi, h in enumerate(HUBS):
            ig = h['ign']
            dorm = 0.38 * sstep(12.6, 14.6, t)               # the rest of the ecosystem is there, dormant, before the light reaches it
            vis = (1.0 if h['key'] == 'design' else max(dorm, sstep(ig - 0.1, ig + 0.9, t))) * net_in * net_vis
            if vis <= 0.004: continue
            grow = lerp(0.55, 1.0, s5((t - ig + 0.2) / 1.2)) if h['key'] != 'design' else 1.0
            flash = math.exp(-max(t - ig, 0) / 0.5) if t >= ig and h['key'] != 'design' else 0.0
            arr = [w0 + SPOKE_T for w0 in WAVES if 0 <= t - w0 - SPOKE_T < 1.5]
            flash += sum(0.8 * math.exp(-(t - ta) / 0.35) for ta in arr) * orch_in
            Pn = pos3(h['pt'])
            wb = wave_boost(t, Pn, OP)
            emit_hub(B, cam, h['geo'], Pn, kscale[h['key']] * grow, t, vis, wb, zf, dofk, ignite=min(flash, 1.0))
            # label
            rv = REVEAL[h['key']]
            la = sstep(rv, rv + 0.4, t) * (1 - sstep(RECEDE + 0.22 * hi, RECEDE + 0.22 * hi + 1.0, t)) * net_in
            la *= lerp(1.0, 0.55, sstep(ORCH_LABEL - 0.3, ORCH_LABEL + 0.5, t))   # step back while the orchestrator is introduced
            if la > 0.004:
                labels.append(('hub', h, Pn, clamp((t - rv) / 1.0), la, kscale[h['key']] * grow))
        # orchestrator
        if orch_in > 0 and net_vis > 0:
            Po = pos3('ORCH')
            wb = wave_boost(t, Po, OP)
            arr = [w0 for w0 in WAVES if 0 <= t - w0 < 1.0]
            fl = sum(math.exp(-(t - w0) / 0.3) for w0 in arr)
            ko = kscale['orch'] * lerp(0.35, 1.0, orch_in)
            emit_hub(B, cam, ORCH['geo'], Po, ko, t, orch_in * net_in * net_vis, 0.5 * wb, zf, dofk, ignite=min(fl, 1.0))
            # geodesic shell (the enterprise layer): full-palette edges and a few facets
            iv, ie, ifc = ORCH['ico']
            Rg = rot_axis(V(0.2, 1, 0.1), 0.10 * t)
            Iw = Po + ko * (iv @ Rg.T)
            Si, Zi = cam.project(Iw)
            if Zi.min() > ZN:
                sig = coc_sigma(Zi.mean(), zf, dofk)
                grp = {}
                for a, b in ie:
                    grp.setdefault(ORCH['ico_col'][a], []).append((Si[a][0], Si[a][1], Si[b][0], Si[b][1]))
                w = max(0.6 * SS, FOC * 0.0016 / Zi.mean())
                for col, segs in grp.items():
                    B.add(sig, lines_fn(segs, w, col, 0.42 * orch_in * net_vis * (1 + wb)))
                (ox, oy), oz = cam.project(Po)
                if oz > 0.3:
                    ra = FOC * ORCH_R * ko * 4.0 / oz
                    def aura(c, ox=ox, oy=oy, ra=ra, a=orch_in * net_vis * (1 + 0.5 * wb)):
                        sh = skia.GradientShader.MakeRadial(skia.Point(ox, oy), ra, [c4(ORCH_PAL[2], 0.20 * a), c4(ORCH_PAL[1], 0.08 * a), c4(ORCH_PAL[0], 0.0)], [0, 0.4, 1])
                        c.drawCircle(ox, oy, ra, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=PLUS))
                    B.add(sig, aura)
                for a, b, c in ifc:
                    B.add(sig, tri_fn(np.array([Si[a], Si[b], Si[c]]), ORCH['ico_col'][a], 0.16 * orch_in * net_vis, 0.05 * orch_in * net_vis))
            # gyroscopic coordination rings
            for j, (rr, ax, spd) in enumerate(((1.95, V(1, 0.2, 0), 0.45), (2.25, V(0, 0.3, 1), -0.35), (2.6, V(0.6, 1, 0.3), 0.25))):
                Rr = rot_axis(ax, spd * t)
                M, zz = cam.plane_matrix(Po, Rr[:, 0], Rr[:, 1])
                if zz <= 0.3: continue
                w = max(0.7 * SS, FOC * 0.0024 / zz) * zz / FOC
                sweep = 360 * s5((t - ORCH_IN - 0.2 * j) / 1.4)
                B.add(coc_sigma(zz, zf, dofk), arc_fn(M, rr * ORCH_R * ko, 90 * j, max(sweep - 8, 0), ORCH_PAL[j + 1], 0.75 * orch_in * net_vis * (1 + wb), w * 1.3))
            ol = sstep(ORCH_LABEL, ORCH_LABEL + 0.5, t) * (1 - sstep(34.6, 35.8, t)) * net_in
            if ol > 0.004: labels.append(('orch', ORCH, Po, clamp((t - ORCH_LABEL) / 1.1), ol, ko))

    # flush depth bins (additive light: order-free)
    grow_mask = sstep(9.45, 11.3, t)
    masked = grow_mask < 1.0
    if masked: canvas.saveLayer(None, None)
    for bi, items in enumerate(B.b):
        if not items: continue
        sig = NBINS[bi] * SS
        if sig > 0.3: canvas.saveLayer(None, skia.Paint(ImageFilter=skia.ImageFilters.Blur(sig, sig)))
        for fn in items: fn(canvas)
        if sig > 0.3: canvas.restore()
    if masked:
        (hx, hy), _ = cam.project(DES)
        rad = lerp(110 * SS, 2.4 * W, ease_in(grow_mask) * 0.7 + 0.3 * grow_mask)
        sh = skia.GradientShader.MakeRadial(skia.Point(hx, hy), max(rad, 1.0),
                                            [skia.Color4f(0, 0, 0, 1), skia.Color4f(0, 0, 0, 1), skia.Color4f(0, 0, 0, 0)], [0, 0.55, 1])
        canvas.drawPaint(skia.Paint(Shader=sh, BlendMode=skia.BlendMode.kDstIn))
        canvas.restore()

    # environmental typography (kept sharp)
    placed = []
    for lab in sorted(labels, key=lambda L: 0 if L[0] == 'orch' else 1):
        draw_label(canvas, cam, t, *lab, placed)

    # planar identity layer
    if t >= CONS0 - 0.6:
        canvas.save(); canvas.concat(cam.logo_matrix())
        draw_identity(canvas, t)
        canvas.restore()
        if t >= 43.0: draw_particles(canvas, old_time(t), cam)

    # bloom + grade
    img = surf.makeImageSnapshot()
    fx = sstep(9.45, 10.6, t)
    bloom_a = (0.40 * (1 - sstep(39.0, 41.5, t)) + 0.05) * fx
    small = skia.Surface(W // 4, H // 4)
    sc = small.getCanvas(); sc.clear(skia.ColorBLACK)
    sc.drawImageRect(img, skia.Rect.MakeWH(W // 4, H // 4), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
    bl = small.makeImageSnapshot()
    p = skia.Paint(ImageFilter=skia.ImageFilters.Blur(5.0 * SS, 5.0 * SS), BlendMode=skia.BlendMode.kScreen)
    p.setAlphaf(bloom_a)
    canvas.save(); canvas.scale(4, 4); canvas.drawImage(bl, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear), p); canvas.restore()
    va = 0.55 * (1 - sstep(39.0, 41.0, t)) * fx
    if va > 0:
        sh = skia.GradientShader.MakeRadial(skia.Point(W / 2, H / 2), W * 0.72, [c4((0, 0, 0), 0), c4((0, 0, 0), 0), c4((0, 0, 0), va)], [0, 0.6, 1])
        canvas.drawPaint(skia.Paint(Shader=sh))
    arr = surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    g_a = 1.6 * (1 - sstep(39.0, 41.0, t)) * fx
    if g_a > 0.05:
        noise = np.random.default_rng(int(t * 1000)).normal(0, g_a, arr.shape[:2]).astype(np.float32)
        arr[:, :, :3] = np.clip(arr[:, :, :3].astype(np.float32) + noise[:, :, None], 0, 255).astype(np.uint8)
    return arr

def _overlap(b, boxes):
    a = max(1.0, (b[2] - b[0]) * (b[3] - b[1])); o = 0.0
    for q in boxes:
        w_ = min(b[2], q[2]) - max(b[0], q[0]); h_ = min(b[3], q[3]) - max(b[1], q[1])
        if w_ > 0 and h_ > 0: o += w_ * h_ / a
    return o

def draw_label(c, cam, t, kind, h, Pn, prog, la, ks, placed):
    (sx, sy), z = cam.project(Pn)
    if z <= 0.3: return
    if kind == 'orch':
        lines = [('STELLANTIS', TF500, 0.62, 0.30), ('AI ORCHESTRATOR', TF500, 1.0, 0.06)]
        col = mix(ORCH_PAL[2], ORCH_PAL[0], 0.25); size = clamp(FOC * 0.16 / z, 27, 40) * SS
        hub_r = FOC * ORCH_R * ks * 1.8 / z
        side, vdir, lead_k = 1, 1, 2.4
    else:
        lines = [('GLOBAL', TF300, 0.64, 0.22), (h['name'], TF500, 1.0, 0.06)]
        col = h['line']; size = clamp(FOC * 0.12 / z, 21, 34) * SS
        hub_r = FOC * HUB_R * ks * 1.7 / z
        (side, vdir), lead_k = LABEL_SIDE[h['key']], 0.9
    blobs = [(text_blob(s, tf, size * sc, tr), sc) for s, tf, sc, tr in lines]
    width = max(b[0][3] for b in blobs)
    lh = [size * sc * 1.12 for _, _, sc, _ in lines]
    if True:
        d = nrm(np.array([side * 0.78, -vdir * 0.62]))
        anchor = np.array([sx, sy]) + d * hub_r
        elbow = anchor + d * (lead_k * size + 0.25 * hub_r)
        ul_y = elbow[1]
        x0 = elbow[0] + (0.0 if side > 0 else -width)
        top = ul_y - (lh[0] + lh[1]) - 0.18 * size
        box = (min(x0, anchor[0]) - 0.2 * size, top - 0.2 * size, max(x0 + width, anchor[0]) + 0.2 * size, max(ul_y, anchor[1]) + 0.3 * size)
    m_ = 0.025 * W
    dx = max(0.0, m_ - box[0]) - max(0.0, box[2] - (W - m_))
    dy = max(0.0, m_ - box[1]) - max(0.0, box[3] - (H - m_))
    if dx or dy:
        x0 += dx; top += dy; ul_y += dy
        if anchor is not None: elbow = elbow + np.array([dx, dy])
    la *= sstep(-0.01 * W, 0.04 * W, min(sx, W - sx, sy, H - sy))
    tb = (x0 - 0.2 * size, top - 0.2 * size, x0 + width + 0.2 * size, ul_y + 0.3 * size)
    la *= 1.0 - sstep(0.02, 0.25, _overlap(tb, placed))      # never stack typography: a covered label steps back
    if la <= 0.004: return
    placed.append(tb)
    lw = max(1.0 * SS, size * 0.055)
    if anchor is not None:
        lead = ease_out(prog / 0.35)
        e2 = anchor + (elbow - anchor) * lead
        c.drawLine(anchor[0], anchor[1], e2[0], e2[1], paint(mix(col, (255, 255, 255), 0.3), 0.8 * la, width=lw))
    ulp = ease_out((prog - 0.2) / 0.55)
    if ulp > 0:
        if side > 0:
            xa, xb = x0, x0 + width * ulp
        else:
            xa, xb = x0 + width * (1 - ulp), x0 + width
        sh = skia.GradientShader.MakeLinear([skia.Point(xa, ul_y), skia.Point(xb, ul_y)],
                                            [c4(col, 0.15 * la), c4(mix(col, (255, 255, 255), 0.4), 0.95 * la), c4(col, 0.15 * la)], [0, 0.5, 1])
        c.drawLine(xa, ul_y, xb, ul_y, skia.Paint(AntiAlias=True, Shader=sh, StrokeWidth=lw * 1.2, Style=skia.Paint.kStroke_Style))
        c.drawLine(xa, ul_y, xb, ul_y, skia.Paint(AntiAlias=True, Shader=sh, StrokeWidth=lw * 5, Style=skia.Paint.kStroke_Style,
                                                   MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, lw * 2.5), BlendMode=PLUS))
    tp = clamp((prog - 0.3) / 0.7)
    if tp <= 0: return
    y = top
    for (blob, sc), (s, tf, _, _), lhh in zip(blobs, lines, lh):
        f, g, xs, wdt, kk = blob
        y += lhh
        xl = x0
        if side < 0: xl = x0 + width - wdt
        cc = (238, 242, 252) if tf is TF500 else mix(col, (255, 255, 255), 0.55)
        c.save()
        c.clipRect(skia.Rect.MakeLTRB(xl - 2, y - lhh * 1.2, xl + (wdt + 4) * ease_out(tp), y + lhh * 0.4))
        draw_glyphs(c, f, g, xs, kk, xl, y - 0.16 * lhh, paint(col, 0.35 * la, blur=size * 0.06))
        draw_glyphs(c, f, g, xs, kk, xl, y - 0.16 * lhh, paint(cc, la))
        c.restore()

# ----------------------------------------------------------------- identity phases
def grad_shader(alpha=1.0, drain=0.0, offset=(0, 0)):
    p0, c0, p1, c1 = GRAD
    p0 = p0 + offset; p1 = p1 + offset
    if drain <= 0:
        cols = [c4(c0, alpha), c4(c1, alpha)]; pos = [0.0, 1.0]
    else:
        f = lerp(-0.2, 1.2, drain)
        def at(x):
            base = mix(c0, c1, clamp(x)); w = 1 - sstep(f - 0.18, f + 0.18, x)
            return c4(mix(base, WHITE, w), alpha)
        pos = list(np.linspace(0, 1, 9)); cols = [at(x) for x in pos]
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], cols, pos)

def tri_path(tri, k=1.0):
    cc = tri.mean(0); q = cc + (tri - cc) * k
    p = skia.Path(); p.moveTo(*q[0])
    for v in q[1:]: p.lineTo(*v)
    p.close(); return p

INT_TEXT = 'INTELLIGENCE AMPLIFIED'
def draw_identity(c, t):
    ot = old_time(t)
    if t < 42.4:
        # consolidation: the solid surfaces of the master identity grow out of the hubs, inside the A's own geometry
        base = 0.085 * sstep(CONS0 - 0.6, CONS0, t)
        u = s5((t - CONS0) / 1.9)
        rr = 1.9 * CONS_R * u
        for pc in 'LGR':
            path = quad_path(QUAD[pc])
            c.save(); c.clipPath(path, skia.ClipOp.kIntersect, True)
            if base > 0 and u < 1:
                c.drawPath(path, skia.Paint(AntiAlias=True, Shader=grad_shader(base * (1 - u))) if pc == 'G' else paint((200, 206, 255), base * (1 - u)))
            if rr > 0:
                c.saveLayer(None, None)
                for P in _srcpts:                       # light pools out of every hub and saturates into the surface
                    sh = skia.GradientShader.MakeRadial(skia.Point(*P), rr, [c4(WHITE, 1.0), c4(WHITE, 1.0), c4(WHITE, 0.35), c4(WHITE, 0.0)],
                                                        [0.0, 0.42, 0.75, 1.0])
                    c.drawCircle(P[0], P[1], rr, skia.Paint(AntiAlias=True, Shader=sh))
                fin = sstep(0.78, 1.0, u)
                if fin > 0: c.drawPath(path, paint(WHITE, fin))
                if pc == 'G':
                    c.drawPaint(skia.Paint(Shader=grad_shader(1.0), BlendMode=skia.BlendMode.kSrcIn))
                else:
                    c.drawPaint(skia.Paint(Color4f=c4(mix((205, 212, 255), WHITE, u), 1.0), BlendMode=skia.BlendMode.kSrcIn))
                c.restore()
            c.restore()
    else:
        dock = s5((ot - 36.1) / 1.2); drain = s5((ot - 36.0) / 1.3); morph = s5((ot - 37.15) / 1.45)
        for piece in 'LGR':
            q = QUAD[piece]
            if piece == 'L':
                if ot < 36.15 or keep_left:
                    if morph <= 0 or not keep_left: c.drawPath(quad_path(q), paint(WHITE, 1.0))
                continue
            if morph > 0: continue
            if piece == 'G':
                off = GAP * dock; qd = q + (G_DOCK - q) * dock
                if dock > 0.999 and drain > 0.999: c.drawPath(DOCKED_UNION, paint(WHITE, 1.0))
                else: c.drawPath(quad_path(qd), skia.Paint(AntiAlias=True, Shader=grad_shader(1.0, drain, off)))
            elif not (dock > 0.999 and drain > 0.999):
                c.drawPath(quad_path(q), paint(WHITE, 1.0))
        if 0 < morph < 1:
            d = (1 - morph) * S_sdf + morph * A_sdf
            px = 1.0 / MRES
            cov = np.clip(0.5 - d / (1.2 * px), 0, 1)
            rgba = np.zeros(cov.shape + (4,), np.uint8)
            col = logo_rgb(LET[AI_]['color']) if morph > 0.5 else WHITE
            for ch in range(3): rgba[:, :, ch] = (cov * col[ch]).astype(np.uint8)
            rgba[:, :, 3] = (cov * 255).astype(np.uint8)
            img = skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
            c.save(); c.translate(src_box[0], src_box[1]); c.scale(px, px)
            c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)); c.restore()
        elif morph >= 1:
            c.drawPath(A_path, paint(logo_rgb(LET[AI_]['color']), 1.0))

    # INTELLIGENCE AMPLIFIED
    ia_in = s5((t - 40.5) / 1.3); ia_out = s5((ot - 36.4) / 1.2) if t >= 43 else 0.0
    if ia_in > 0 and ia_out < 1:
        trk = lerp(0.62, 0.36, ease_out((t - 40.5) / 1.6)) + 0.25 * ia_out
        f, g, xs, width, kk = text_blob(INT_TEXT, TF300, 0.40, trk)
        cx = (QUAD['L'][3][0] + QUAD['R'][2][0]) / 2 - width / 2
        n_ = len(g)
        for k_ in range(n_):
            dk = abs(k_ - (n_ - 1) / 2) / ((n_ - 1) / 2)
            a = s5((t - 40.5 - 0.45 * dk) / 0.8) * (1 - ia_out)
            if a <= 0: continue
            draw_glyphs(c, f, [g[k_]], [xs[k_]], kk, cx, 3.25 + 0.06 * (1 - a), paint((228, 230, 242), a))

    if t < 43.0: return
    for i, L in enumerate(LET):
        if i == AI_: continue
        tl = (ot - L['t0']) / REVEAL_DUR
        if tl <= 0: continue
        col = logo_rgb(L['color'])
        if tl >= 1: c.drawPath(L['path'], paint(col, 1.0)); continue
        g_ = ease_out(tl)
        l, tp, r, b = L['box']
        hh, ww = L['sdf'].shape
        xs = np.linspace(0, 1, ww, dtype=np.float32)
        face = xs if L['side'] > 0 else 1 - xs
        local = np.clip((tl - 0.32 * face[None, :]) / 0.68, 0, 1)
        r_t = -L['dmax'] * (1 - (1 - (1 - local) ** 3))
        px = 1.0 / LRES
        cov = np.clip(0.5 - (L['sdf'] - r_t) / (1.2 * px), 0, 1) * min(1.0, tl / 0.15)
        tint = mix((190, 195, 245), col, g_)
        rgba = np.zeros(cov.shape + (4,), np.uint8)
        for ch in range(3): rgba[:, :, ch] = (cov * tint[ch]).astype(np.uint8)
        rgba[:, :, 3] = (cov * 255).astype(np.uint8)
        img = skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
        slide = -L['side'] * 0.55 * (1 - g_)
        c.save(); c.translate(l + slide, tp); c.scale(px, px)
        c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)); c.restore()
    for di, dd in enumerate(DOTS):
        if ot >= dot_settle[di]: c.drawCircle(dd['x'], dd['y'], dd['r'], paint(logo_rgb(dd['color']), 1.0))

def bez(p, u): return (1 - u) ** 2 * p['a'] + 2 * (1 - u) * u * p['ctrl'] + u ** 2 * p['b']

def draw_particles(canvas, ot, cam):
    if not PART or ot < 36.0 or ot > 41.5: return
    canvas.save(); canvas.concat(cam.logo_matrix())
    wake = s5((ot - 36.05) / 0.7)
    for k_, p in enumerate(PART):
        u = clamp((ot - p['t0']) / p['dur'])
        if u >= 1: continue
        e = s5(u); q = bez(p, e)
        rt = DOTS[p['d']]['r']; r = lerp(0.045, rt, e)
        tint = p['tint']; moving = math.sin(math.pi * u)
        if 0 < u < 0.45:
            ta = wake * (1 - u / 0.45) ** 1.5
            canvas.drawLine(p['a'][0], p['a'][1], q[0], q[1], paint(mix(tint, (255, 255, 255), 0.3), 0.7 * ta, width=0.014))
        for s_ in range(1, 6):
            qq = bez(p, s5(clamp(u - s_ * 0.025)))
            canvas.drawCircle(qq[0], qq[1], r * (1 - s_ * 0.13), paint(tint, 0.10 * moving * wake * (1 - s_ / 6), blend=PLUS))
        canvas.drawCircle(q[0], q[1], r * 2.4, paint(tint, (0.30 * moving + 0.25 * (1 - e)) * wake, blur=r, blend=PLUS))
        canvas.drawCircle(q[0], q[1], r, paint(mix(tint, logo_rgb(DOTS[p['d']]['color']), sstep(0.35, 1.0, u)), wake))
    canvas.restore()

def render_mb(t):
    if args.mblur <= 1: return render(t)
    acc = None
    for k in range(args.mblur):
        tt = t + (k / (args.mblur - 1) - 0.5) * (0.5 / FPS)
        a = render(min(max(tt, T_START), T_END - 1e-3)).astype(np.float32)
        acc = a if acc is None else acc + a
    return (acc / args.mblur).astype(np.uint8)

# ----------------------------------------------------------------- planning map
def write_plan(path):
    S_ = 900
    s = skia.Surface(S_ * 2, S_); c = s.getCanvas(); c.clear(skia.ColorBLACK)
    def tv(p, view):
        if view == 0: return (S_ / 2 + p[0] * 28, S_ / 2 - p[2] * 28 + 120)       # top (x right, -z up)
        return (S_ + S_ / 2 + p[2] * -28 + 0, S_ / 2 - p[1] * 28)                 # side: looking -x (z left->right flipped)
    for view in (0, 1):
        for cn in CONN:
            pts = [tv(p, view) for p in cn['P']]
            pp = skia.Path(); pp.addPoly([skia.Point(*q) for q in pts], False)
            c.drawPath(pp, paint((80, 120, 220) if cn['kind'] == 'bundle' else (200, 90, 200), 0.6, width=1))
        for h in HUBS:
            x, y = tv(h['P'], view); c.drawCircle(x, y, 6, paint(h['acc'], 1))
            c.drawString(h['key'][:5], x + 7, y, skia.Font(None, 13), paint((255, 255, 255), 0.9))
        x, y = tv(ORCH['P'], view); c.drawCircle(x, y, 9, paint(ORCH_PAL[2], 1))
        x, y = tv(PLANET_C, view); c.drawCircle(x, y, PLANET_R * 28, paint((60, 120, 200), 0.8, width=1))
        tv_ = np.arange(T_START, 43, 0.1)
        for i, tt in enumerate(tv_):
            p, g, _ = camera(tt)
            x, y = tv(p, view)
            col = (255, int(255 * (1 - (tt - T_START) / 34)), 60)
            c.drawCircle(x, y, 1.6, paint(col, 1))
            if abs(tt - round(tt)) < 0.05:
                c.drawString(f'{tt:.0f}', x + 3, y - 3, skia.Font(None, 11), paint((255, 255, 200), 0.8))
                gx, gy = tv(g, view); c.drawLine(x, y, gx, gy, paint((255, 255, 255), 0.15, width=1))
        x, y = tv(C_H, view); c.drawCircle(x, y, 5, paint((255, 255, 255), 1, width=1))
    s.makeImageSnapshot().save(path)

# ----------------------------------------------------------------- main
if args.plan:
    write_plan(args.plan)
    print('hub positions:', {h['key']: np.round(h['P'], 2).tolist() for h in HUBS}, file=sys.stderr)
    print('orch', np.round(ORCH['P'], 2), 'planet', np.round(PLANET_C, 2), file=sys.stderr)
    d = [(HUBS[i]['key'], HUBS[j]['key'], round(float(np.linalg.norm(HUBS[i]['P'] - HUBS[j]['P'])), 2))
         for i in range(9) for j in range(i + 1, 9)]
    print('closest pairs:', sorted(d, key=lambda x: x[2])[:6], file=sys.stderr)
if args.cues_out:
    json.dump({'ignite': [[float(h['ign']), i] for i, h in enumerate(HUBS)],
               'reveals': [[float(REVEAL[h['key']]), i] for i, h in enumerate(HUBS)],
               'orch': ORCH_IN, 'waves': WAVES, 'spoke_t': SPOKE_T}, open(args.cues_out, 'w'), indent=1)
if args.stills:
    os.makedirs(args.stills_dir, exist_ok=True)
    for tt in args.stills.split(','):
        tt = float(tt)
        arr = render_mb(min(tt, T_END - 0.01))
        name = os.path.join(args.stills_dir, f'{args.still_prefix}{tt:05.2f}s.png')
        skia.Image.fromarray(arr, colorType=skia.kRGBA_8888_ColorType).save(name)
        print('still', name, file=sys.stderr, flush=True)
if args.out:
    fa, fb = (int(v) for v in args.frames.split(',')) if args.frames else (F_START, F_END)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-crf', str(args.crf), '-preset', 'medium', '-pix_fmt', 'yuv420p', args.out],
                           stdin=subprocess.PIPE)
    for fi in range(fa, fb):
        arr = render_mb(fi / FPS)
        enc.stdin.write(arr.tobytes())
        if fi % 48 == 0: print('frame', fi, file=sys.stderr, flush=True)
    enc.stdin.close(); enc.wait()
    print('wrote', args.out, file=sys.stderr)
