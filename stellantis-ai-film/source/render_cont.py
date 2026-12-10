"""STELLANTIS AI | INTELLIGENCE AMPLIFIED -- procedural continuation renderer.

Renders film time [T_START, 45.0) (the part after the approved A1 footage):
  A1 last frame -> push into GLOBAL AI DESIGN HUB -> 3D space-frame network with
  four AI hubs -> pullback reveals the network IS the master AI logo ->
  consolidation into the solid identity + INTELLIGENCE AMPLIFIED ->
  geometric transformation into the STELLANTIS wordmark (official SVG target) -> hold.

Everything is deterministic: geometry, camera path, pulses (seeded), typography.

usage: render_cont.py --svg LOGO.svg --plate A1_LAST.png --out OUT.mp4
                      [--w 1920 --h 1080] [--frames a,b] [--stills DIR] [--logo-color white|svg]
"""
import argparse, json, math, os, subprocess, sys, heapq
import numpy as np
import skia
from scipy import ndimage
from scipy.optimize import linear_sum_assignment

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import logo_target

ap = argparse.ArgumentParser()
ap.add_argument('--svg', required=True)
ap.add_argument('--plate', required=True)
ap.add_argument('--out', default=None)
ap.add_argument('--w', type=int, default=1920)
ap.add_argument('--h', type=int, default=1080)
ap.add_argument('--frames', default=None, help='a,b frame range (film frames)')
ap.add_argument('--stills', default=None, help='comma list of film times to save as PNG')
ap.add_argument('--stills-dir', default='.')
ap.add_argument('--logo-color', default='white')
ap.add_argument('--fonts', default=os.path.join(HERE, '..', 'fonts'))
args = ap.parse_args()

W, H = args.w, args.h
SS = W / 1920.0                     # resolution scale relative to 1080p design
FPS = 24
F_START = 226                       # first film frame after A1 (A1 has 226 frames)
F_END = 45 * FPS                    # 1080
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

# ----------------------------------------------------------------- master AI logo (local plane units, y down)
# Fitted to the approved logo in B.mp4's final frame (1344x768 px, 100 px = 1 unit)
LOGO = json.load(open(os.path.join(HERE, 'logo_ai.json')))
def to_local(p): return np.array([(p[0] - 673.45) / 100.0, (p[1] - 386.15) / 100.0])
QUAD = {k: np.array([to_local(p) for p in LOGO[k]]) for k in 'LGR'}     # TL,TR,BR,BL
GRAD = (to_local(LOGO['grad']['p0']), LOGO['grad']['c0'], to_local(LOGO['grad']['p1']), LOGO['grad']['c1'])
WHITE = (250, 250, 250)
NM = {'L': (4, 11), 'G': (4, 3), 'R': (4, 7)}
DIAG = {'L': 'main', 'G': 'anti', 'R': 'anti'}
APEX = np.array([(QUAD['L'][1][0] + QUAD['G'][0][0]) / 2, QUAD['L'][1][1]])

# ----------------------------------------------------------------- network graph (world: x right, y up, z toward camera)
LAYERS = [-0.45, 0.0, 0.45]
nodes = []          # dict(p0=world xyz, piece, i, j, k, local=(x,y))
node_idx = {}
def add_node(piece, i, j, k, loc):
    key = (piece, i, j, k)
    p = np.array([loc[0], -loc[1], LAYERS[k]])
    # merge coincident nodes (G/L share the apex)
    for kk, idx in node_idx.items():
        if kk[3] == k and np.linalg.norm(nodes[idx]['p0'] - p) < 0.06:
            node_idx[key] = idx; return idx
    node_idx[key] = len(nodes)
    nodes.append({'p0': p, 'piece': piece, 'i': i, 'j': j, 'k': k, 'loc': np.array(loc)})
    return node_idx[key]

def lattice_point(q, n, m, i, j):
    TL, TR, BR, BL = q
    a = TL + (TR - TL) * i / n; b = BL + (BR - BL) * i / n
    return a + (b - a) * j / m

edges = set()
cells = []          # (piece, local triangle 3x2, node ids front-layer)
for piece in 'LGR':
    n, m = NM[piece]; q = QUAD[piece]
    for k in range(3):
        for i in range(n + 1):
            for j in range(m + 1):
                add_node(piece, i, j, k, lattice_point(q, n, m, i, j))
    for k in range(3):
        I = lambda i, j: node_idx[(piece, i, j, k)]
        for i in range(n + 1):
            for j in range(m + 1):
                if i < n: edges.add(tuple(sorted((I(i, j), I(i + 1, j)))))
                if j < m: edges.add(tuple(sorted((I(i, j), I(i, j + 1)))))
                if i < n and j < m:
                    if DIAG[piece] == 'main': edges.add(tuple(sorted((I(i, j), I(i + 1, j + 1)))))
                    else: edges.add(tuple(sorted((I(i + 1, j), I(i, j + 1)))))
    for k in range(2):
        for i in range(n + 1):
            for j in range(m + 1):
                a = node_idx[(piece, i, j, k)]; b = node_idx[(piece, i, j, k + 1)]
                edges.add(tuple(sorted((a, b))))
                if (i + j + k) % 2 == 0 and i < n:
                    edges.add(tuple(sorted((a, node_idx[(piece, i + 1, j, k + 1)]))))
    # cells (front layer ids, used for consolidation fill & L dissolve)
    for i in range(n):
        for j in range(m):
            P = lambda a, b: lattice_point(q, n, m, a, b)
            F = lambda a, b: node_idx[(piece, a, b, 2)]
            if DIAG[piece] == 'main':
                tris = [((i, j), (i + 1, j), (i + 1, j + 1)), ((i, j), (i + 1, j + 1), (i, j + 1))]
            else:
                tris = [((i, j), (i + 1, j), (i, j + 1)), ((i + 1, j), (i + 1, j + 1), (i, j + 1))]
            for t in tris:
                cells.append({'piece': piece, 'tri': np.array([P(*v) for v in t]), 'ids': [F(*v) for v in t]})
# bridges G -> R across the gap (fade away during consolidation)
bridges = set()
for k in (1, 2):
    for i in range(NM['G'][0] + 1):
        g = node_idx[('G', i, NM['G'][1], k)]
        gp = nodes[g]['p0']
        best = min((np.linalg.norm(nodes[node_idx[('R', ii, 0, k)]]['p0'] - gp), node_idx[('R', ii, 0, k)])
                   for ii in range(NM['R'][0] + 1))
        e = tuple(sorted((g, best[1]))); edges.add(e); bridges.add(e)
edges = sorted(edges)
EDGE_A = np.array([e[0] for e in edges]); EDGE_B = np.array([e[1] for e in edges])
IS_BRIDGE = np.array([e in bridges for e in edges])
P0 = np.array([nd['p0'] for nd in nodes])
NN = len(nodes)
adj = [[] for _ in range(NN)]
for ei, (a, b) in enumerate(edges):
    adj[a].append((b, ei)); adj[b].append((a, ei))
print(f'network: {NN} nodes, {len(edges)} members, {len(cells)} cells', file=sys.stderr)

# ----------------------------------------------------------------- hubs
def nearest_front(piece, loc):
    best = None
    for (pc, i, j, k), idx in node_idx.items():
        if pc == piece and k == 2:
            d = np.linalg.norm(nodes[idx]['loc'] - loc)
            if best is None or d < best[0]: best = (d, idx)
    return best[1]
def piece_point(piece, u, v):
    q = QUAD[piece]; return lattice_point(q, 1, 1, u, v)

HUBS = [
    dict(key='design', title='DESIGN AI HUB', sub='DESIGN AMPLIFIED', col=(196, 120, 255),
         node=nearest_front('G', piece_point('G', 0.5, 0.45)), reveal=12.2, icon='design'),
    dict(key='engineering', title='ENGINEERING AI HUB', sub='ENGINEERING AMPLIFIED', col=(96, 206, 255),
         node=nearest_front('L', piece_point('L', 0.5, 0.27)), reveal=18.5, icon='gear'),
    dict(key='manufacturing', title='MANUFACTURING AI HUB', sub='MANUFACTURING AMPLIFIED', col=(255, 168, 104),
         node=nearest_front('L', piece_point('L', 0.5, 0.80)), reveal=21.8, icon='factory'),
    dict(key='finance', title='FINANCE AI HUB', sub='FINANCE AMPLIFIED', col=(112, 232, 196),
         node=nearest_front('R', piece_point('R', 0.5, 0.70)), reveal=24.5, icon='finance'),
]
HUB_Z = 0.62
for h in HUBS:
    p = P0[h['node']].copy(); h['c0'] = np.array([p[0], p[1], HUB_Z])

# hub-to-hub routes (Dijkstra over members; excluding back layer for clarity)
def route(a, b):
    dist = {a: 0.0}; prev = {}; pq = [(0.0, a)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == b: break
        if d > dist[u]: continue
        for v, ei in adj[u]:
            if nodes[v]['k'] == 0: continue
            w = np.linalg.norm(P0[u] - P0[v]) * (1.0 if nodes[v]['k'] == 2 else 1.15)
            if d + w < dist.get(v, 1e9):
                dist[v] = d + w; prev[v] = u; heapq.heappush(pq, (d + w, v))
    path = [b]
    while path[-1] != a: path.append(prev[path[-1]])
    return path[::-1]
ROUTES = []
for ia in range(4):
    for ib in range(4):
        if ia != ib:
            ROUTES.append((ia, ib, route(HUBS[ia]['node'], HUBS[ib]['node'])))

rng = np.random.default_rng(7)
PULSES = []       # (t_start, path node list, speed, color, size)
for ia, ib, path in ROUTES:
    t = T_START + rng.uniform(0, 1.2)
    while t < 33.0:
        PULSES.append((t, path, rng.uniform(1.7, 2.3), HUBS[ia]['col'], 1.0))
        t += rng.uniform(0.9, 1.6)
for _ in range(420):           # ambient exchange: short random walks across the structure
    t = rng.uniform(T_START, 33.0)
    u = int(rng.integers(NN)); path = [u]
    for _s in range(int(rng.integers(3, 8))):
        nxt = [v for v, _e in adj[u] if v not in path]
        if not nxt: break
        u = int(rng.choice(nxt)); path.append(u)
    if len(path) > 2:
        col = [(120, 200, 255), (170, 130, 255), (225, 120, 220)][int(rng.integers(3))]
        PULSES.append((t, path, rng.uniform(1.0, 1.6), col, 0.6))

# ----------------------------------------------------------------- Stellantis target (local plane units)
A_HEIGHT = QUAD['L'][2][1] - QUAD['L'][0][1]     # = 5.0
TGT = logo_target.load(args.svg, A_HEIGHT, (APEX[0], QUAD['L'][0][1]))
LET = TGT['letters']; DOTS = TGT['dots']; AI_ = TGT['a_index']
def logo_rgb(col):
    if args.logo_color == 'svg' and col is not None: return (col[0], col[1], col[2])
    return WHITE
WM_BOX = [min(L['bbox'][0] for L in LET), min([L['bbox'][1] for L in LET] + [d['y'] - d['r'] for d in DOTS]),
          max(L['bbox'][2] for L in LET), max([L['bbox'][3] for L in LET] + [d['y'] + d['r'] for d in DOTS])]

# raster helpers ------------------------------------------------------------
def raster_path(path, box, res, fill_type=None):
    l, t, r, b = box
    w, h = int(math.ceil((r - l) * res)), int(math.ceil((b - t) * res))
    s = skia.Surface(w, h); c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT)
    c.scale(res, res); c.translate(-l, -t)
    c.drawPath(path, skia.Paint(AntiAlias=True, Color=skia.ColorWHITE))
    return s.makeImageSnapshot().toarray()[:, :, 3].astype(np.float32) / 255.0

def sdf_from_cov(cov, res):
    inside = cov >= 0.5
    d_out = ndimage.distance_transform_edt(~inside)
    d_in = ndimage.distance_transform_edt(inside)
    return ((d_out - d_in) / res).astype(np.float32)     # local units, + outside

def quad_path(q):
    p = skia.Path(); p.moveTo(*q[0]); [p.lineTo(*v) for v in q[1:]]; p.close(); return p

# A morph region
MRES = 220.0 * SS
A_path = LET[AI_]['path']
A_box = LET[AI_]['bbox']
src_box = (min(QUAD['L'][:, 0].min(), A_box[0]) - 0.3, min(QUAD['L'][:, 1].min(), A_box[1]) - 0.3,
           max(QUAD['R'][:, 0].max(), A_box[2]) + 0.3, max(QUAD['R'][:, 1].max(), A_box[3]) + 0.3)
A_cov = raster_path(A_path, src_box, MRES)
A_sdf = sdf_from_cov(A_cov, MRES)
L_cov = raster_path(quad_path(QUAD['L']), src_box, MRES)
keep_left = (A_cov * L_cov).sum() / max(L_cov.sum(), 1) > 0.25
GAP = QUAD['R'][0] - QUAD['G'][3]                      # docking: G slides onto R
GAP = (QUAD['G'][2] - QUAD['G'][1]) / np.linalg.norm(QUAD['G'][2] - QUAD['G'][1]) * \
      np.dot(QUAD['R'][0] - QUAD['G'][3], (QUAD['G'][2] - QUAD['G'][1]) / np.linalg.norm(QUAD['G'][2] - QUAD['G'][1]))
G_DOCK = np.array([QUAD['G'][0] + GAP, QUAD['G'][1] + GAP, QUAD['R'][1], QUAD['R'][0]])
docked = quad_path(np.array([G_DOCK[0], G_DOCK[1], QUAD['R'][2], QUAD['R'][3]]))
docked.setFillType(skia.PathFillType.kWinding)
src_path = skia.Path(); src_path.addPath(docked)
if keep_left: src_path.addPath(quad_path(QUAD['L']))
DOCKED_UNION = docked
S_sdf = sdf_from_cov(raster_path(src_path, src_box, MRES), MRES)
print('keep_left solid:', keep_left, file=sys.stderr)

# letters SDF (per-letter crops)
LRES = 150.0 * SS
for i, L in enumerate(LET):
    if i == AI_: continue
    l, t, r, b = L['bbox']; pad = 0.15
    box = (l - pad, t - pad, r + pad, b + pad)
    cov = raster_path(L['path'], box, LRES)
    L['sdf'] = sdf_from_cov(cov, LRES); L['box'] = box; L['dmax'] = float(-L['sdf'].min())
order = sorted([i for i in range(len(LET)) if i != AI_], key=lambda i: (abs(i - AI_), i))
REVEAL0, REVEAL_STEP, REVEAL_DUR = 38.45, 0.26, 1.2
for rank, i in enumerate(order):
    LET[i]['t0'] = REVEAL0 + (abs(i - AI_) - 1) * REVEAL_STEP * 1.6 + (0.08 if i > AI_ else 0.0)
    LET[i]['side'] = -1 if i < AI_ else 1

# constellation particles: L-piece front-layer nodes -> dots
L_nodes = sorted({node_idx[('L', i, j, 2)] for i in range(NM['L'][0] + 1) for j in range(NM['L'][1] + 1)})
src = np.array([nodes[n]['loc'] for n in L_nodes])
dst = np.array([[d['x'], d['y']] for d in DOTS]) if DOTS else np.zeros((0, 2))
PART = []
if len(dst):
    reps = int(math.ceil(len(dst) / len(src)))
    srcR = np.repeat(np.arange(len(src)), reps)
    cost = np.linalg.norm(src[srcR][:, None, :] - dst[None, :, :], axis=2)
    ri, ci = linear_sum_assignment(cost)
    used = set()
    for r_, c_ in zip(ri, ci):
        s_ = srcR[r_]; PART.append(dict(s=s_, d=c_, primary=True)); used.add(s_)
    for s_ in range(len(src)):
        if s_ not in used:
            c_ = int(np.argmin(np.linalg.norm(dst - src[s_], axis=1)))
            PART.append(dict(s=s_, d=c_, primary=False))
for k_, p in enumerate(PART):
    a, b = src[p['s']], dst[p['d']]
    v = b - a; nrm = np.array([-v[1], v[0]])
    p['a'] = a; p['b'] = b; p['ctrl'] = (a + b) / 2 + nrm * (0.22 + 0.1 * math.sin(k_ * 1.7))
    rank = np.linalg.norm(a - APEX)
    p['t0'] = 37.05 + 0.9 * rank / 6.0 + 0.05 * ((k_ * 7) % 5)
    p['dur'] = 1.35 + 0.15 * ((k_ * 3) % 4) / 3

# ----------------------------------------------------------------- camera
VFOV = math.radians(30.0)
FOC = (H / 2) / math.tan(VFOV / 2)
DES, ENG, MAN, FIN = (h['c0'] for h in HUBS)
FRONT_D = 16.0
FRONT_T = np.array([0.0, -0.43, 0.0])
def wm_framing():
    l, t, r, b = WM_BOX
    cx, cy = (l + r) / 2, -(t + b) / 2
    hfov_t = math.tan(VFOV / 2) * W / H
    D = max((r - l) / 0.66 / 2 / hfov_t, (b - t) / 0.5 / 2 / math.tan(VFOV / 2))
    return np.array([cx, cy, 0.0]), D
WM_T, WM_D = wm_framing()
V = lambda *a: np.array(a, float)
# (time, camera position, look-at target, principal point offset px @1080p)
KEYS = [
    (T_START, DES + V(0.42, 0.06, 4.6), DES + V(0.0, 0.0, 0), (601, -6)),
    (10.6,    DES + V(0.30, -0.06, 3.1), DES + V(-0.02, -0.02, 0), (180, -2)),
    (12.4,    DES + V(0.12, -0.30, 2.95), DES + V(-0.02, -0.26, 0), (0, 0)),
    (14.4,    DES + V(-0.30, -0.36, 2.75), DES + V(-0.12, -0.28, 0), (0, 0)),
    (16.4,    DES + V(-1.10, -0.35, 3.3), DES + V(-1.5, -0.35, -0.1), (0, 0)),
    (17.9,    ENG + V(0.90, 0.00, 3.0), ENG + V(0.15, -0.15, 0), (0, 0)),
    (19.3,    ENG + V(0.25, -0.26, 2.9), ENG + V(0.02, -0.27, 0), (0, 0)),
    (20.6,    ENG + V(-0.25, -0.42, 2.7), ENG + V(-0.08, -0.29, 0), (0, 0)),
    (21.9,    MAN + V(0.70, 0.70, 3.4), MAN + V(0.10, 0.0, 0), (0, 0)),
    (22.9,    MAN + V(0.22, -0.20, 2.9), MAN + V(0.02, -0.27, 0), (0, 0)),
    (23.8,    MAN + V(-0.12, -0.40, 2.8), MAN + V(-0.03, -0.29, 0), (0, 0)),
    (24.7,    (MAN + FIN) / 2 + V(-0.6, -0.1, 3.9), (MAN + FIN) / 2 + V(0.9, -0.2, 0), (0, 0)),
    (25.4,    FIN + V(-0.28, -0.18, 2.95), FIN + V(-0.02, -0.26, 0), (0, 0)),
    (27.0,    FIN + V(0.22, -0.40, 2.75), FIN + V(0.06, -0.29, 0), (0, 0)),
    (29.3,    V(1.6, -1.2, 6.2), V(0.9, -0.9, 0), (0, 0)),
    (32.0,    FRONT_T + V(0, 0, FRONT_D), FRONT_T, (0, 0)),
    (36.0,    FRONT_T + V(0, 0, FRONT_D * 1.02), FRONT_T, (0, 0)),
]
KT = np.array([k[0] for k in KEYS])
def hermite(vals, t):
    vals = np.array(vals, float)
    i = int(np.clip(np.searchsorted(KT, t) - 1, 0, len(KT) - 2))
    t0, t1 = KT[i], KT[i + 1]; u = clamp((t - t0) / (t1 - t0))
    def tan(j):
        if j == 0 or j == len(KT) - 1: return np.zeros_like(vals[0])
        return (vals[j + 1] - vals[j - 1]) / (KT[j + 1] - KT[j - 1])
    m0, m1 = tan(i) * (t1 - t0), tan(i + 1) * (t1 - t0)
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
    return h00 * vals[i] + h10 * m0 + h01 * vals[i + 1] + h11 * m1

def camera(t):
    if t <= 36.0:
        if 27.0 <= t <= 32.0:
            # accelerating, controlled pullback: re-time the spline
            u = (t - 27.0) / 5.0
            u = 0.5 * (ease_in(u * 1.0) * 0.55 + s5(u) * 1.45)
            t = 27.0 + 5.0 * clamp(u)
        pos = hermite([k[1] for k in KEYS], t)
        tgt = hermite([k[2] for k in KEYS], t)
        off = hermite([k[3] for k in KEYS], t)
    else:
        u = s5((t - 36.2) / (40.6 - 36.2))
        d0 = FRONT_D * 1.02
        D = math.exp(lerp(math.log(d0), math.log(WM_D), u))
        tgt = FRONT_T + (WM_T - FRONT_T) * u
        if t > 40.6: D *= 1.0 - 0.004 * sstep(40.6, 45.0, t)
        pos = tgt + V(0, 0, D); off = np.zeros(2)
    return pos, tgt, np.array(off) * SS

class Cam:
    def __init__(self, t):
        self.C, T, off = camera(t)
        f = T - self.C; f /= np.linalg.norm(f)
        r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r)
        u = np.cross(r, f)
        self.R = np.stack([r, u, f])
        self.cx, self.cy = W / 2 + off[0], H / 2 + off[1]
    def to_cam(self, P):
        return (np.asarray(P) - self.C) @ self.R.T
    def project(self, P):
        c = self.to_cam(P); z = c[..., 2]
        zs = np.maximum(z, 1e-3)
        return np.stack([self.cx + FOC * c[..., 0] / zs, self.cy - FOC * c[..., 1] / zs], -1), z
    def plane_matrix(self, O, U, Vv):
        """local (a,b) -> screen for the plane O + a*U + b*V (perspective-correct)."""
        r, u, f = self.R
        d = np.asarray(O) - self.C
        Uv, Vw = np.asarray(U), np.asarray(Vv)
        rz = [Uv @ f, Vw @ f, d @ f]
        rx = [FOC * (Uv @ r) + self.cx * rz[0], FOC * (Vw @ r) + self.cx * rz[1], FOC * (d @ r) + self.cx * rz[2]]
        ry = [-FOC * (Uv @ u) + self.cy * rz[0], -FOC * (Vw @ u) + self.cy * rz[1], -FOC * (d @ u) + self.cy * rz[2]]
        return skia.Matrix.MakeAll(*rx, *ry, *rz), rz[2]
    def logo_matrix(self):
        """local logo coords (x right, y down, plane z=0) -> screen."""
        return self.plane_matrix([0, 0, 0], [1, 0, 0], [0, -1, 0])[0]

# ----------------------------------------------------------------- drawing primitives
def paint(col, a, width=None, blur=0.0, aa=True, blend=None):
    p = skia.Paint(AntiAlias=aa, Color4f=c4(col, a))
    if width is not None:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(width); p.setStrokeCap(skia.Paint.kRound_Cap)
    if blur > 0.05: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if blend is not None: p.setBlendMode(blend)
    return p

NBINS = [0.0, 1.4, 3.0, 5.5, 9.0]
def coc_sigma(z, zf):
    if zf is None: return 0.0
    return min(9.0, 26.0 * abs(1.0 / max(z, 0.2) - 1.0 / zf)) * SS
def bin_of(sig):
    return int(np.argmin([abs(sig - b * SS) for b in NBINS]))

# icon paths in hub-local units (ring radius = 1, y down)
def icon_path(kind):
    p = skia.Path()
    if kind == 'gear':
        p.addCircle(0, 0, 0.17)
        for k in range(8):
            a = k * math.pi / 4
            pts = [(0.25, -0.055), (0.36, -0.045), (0.36, 0.045), (0.25, 0.055)]
            for n_, (x, y) in enumerate(pts):
                X = x * math.cos(a) - y * math.sin(a); Y = x * math.sin(a) + y * math.cos(a)
                (p.moveTo if n_ == 0 else p.lineTo)(X, Y)
        p.addCircle(0, 0, 0.26)
    elif kind == 'factory':
        p.moveTo(-0.38, 0.26); p.lineTo(-0.38, -0.02); p.lineTo(-0.2, 0.08); p.lineTo(-0.2, -0.02)
        p.lineTo(-0.02, 0.08); p.lineTo(-0.02, -0.02); p.lineTo(0.16, 0.08); p.lineTo(0.16, -0.30)
        p.lineTo(0.27, -0.30); p.lineTo(0.27, 0.08); p.lineTo(0.38, 0.08); p.lineTo(0.38, 0.26); p.close()
        for x in (-0.28, -0.1, 0.08):
            p.addRect(skia.Rect.MakeXYWH(x, 0.13, 0.08, 0.06))
    elif kind == 'finance':
        for x, h in ((-0.3, 0.2), (-0.1, 0.32), (0.1, 0.44)):
            p.addRect(skia.Rect.MakeLTRB(x, 0.28 - h, x + 0.12, 0.28))
        p.moveTo(-0.36, 0.0); p.lineTo(-0.08, -0.2); p.lineTo(0.08, -0.1); p.lineTo(0.34, -0.34)
        p.moveTo(0.22, -0.34); p.lineTo(0.34, -0.34); p.lineTo(0.34, -0.22)
    elif kind == 'design':
        # pen nib
        p.moveTo(0, 0.36); p.lineTo(-0.2, 0.0); p.lineTo(-0.12, -0.3); p.lineTo(0.12, -0.3); p.lineTo(0.2, 0.0); p.close()
        p.moveTo(0, 0.36); p.lineTo(0, 0.02); p.addCircle(0, -0.02, 0.05)
        p.moveTo(-0.16, -0.3); p.lineTo(0.16, -0.3)
    return p
ICONS = {h['icon']: icon_path(h['icon']) for h in HUBS}
RING_R = 0.36

TXT_PT = 100.0
def text_blob(text, tf, size, track_em, center=True):
    """glyph layout at 100pt, returned in 'size' units (k = size/100 canvas scale)."""
    f = skia.Font(tf, TXT_PT); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias)
    f.setHinting(skia.FontHinting.kNone); f.setLinearMetrics(True)
    g = f.textToGlyphs(text); w = np.array(f.getWidths(g))
    xs = np.concatenate([[0], np.cumsum(w + track_em * TXT_PT)[:-1]])
    width = xs[-1] + w[-1]
    if center: xs = xs - width / 2
    k = size / TXT_PT
    return f, g, xs, width, k

def draw_glyphs(c, f, g, xs, k, x0, y0, pnt):
    tb = skia.TextBlobBuilder(); tb.allocRunPos(f, list(g), [skia.Point(float(x), 0.0) for x in xs])
    c.save(); c.translate(x0, y0); c.scale(k, k); c.drawTextBlob(tb.make(), 0, 0, pnt); c.restore()

# ----------------------------------------------------------------- frame renderer
plate = skia.Image.open(args.plate)
if plate.width() != W:
    plate = plate.resize(W, H)
PLATE_C = np.array([1561.0, 534.0]) * SS        # GLOBAL AI DESIGN HUB cluster centre in the plate

def draw_plate(canvas, t):
    a = 1.0 - sstep(10.05, 11.15, t)
    if a <= 0: return
    # carry A1's own slow pull-back (~0.15%/frame) for one beat, then an accelerating push-in
    dt = t - T_START + 1.0 / FPS
    u = dt / (11.2 - T_START)
    drift = -0.0015 * FPS * 0.3 * (1 - math.exp(-dt / 0.3))
    s = math.exp(drift + 1.9 * ease_in(clamp(u)))
    _, _, off = camera(t)
    target = np.array([W / 2 + off[0], H / 2 + off[1]])
    canvas.save()
    canvas.translate(*target); canvas.scale(s, s); canvas.translate(*(-PLATE_C))
    p = skia.Paint(AntiAlias=True)
    blur = 6.0 * SS * sstep(9.9, 11.0, t)
    if blur > 0.1: p.setImageFilter(skia.ImageFilters.Blur(blur / s, blur / s))
    p.setAlphaf(a)
    canvas.drawImage(plate, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), p)
    canvas.restore()

def network_state(t):
    """per-node world positions & global fades for the 3D network."""
    conv = s5((t - 32.0) / 1.6)                   # layers converge into the logo plane
    P = P0.copy(); P[:, 2] *= (1 - conv)
    alpha_net = 1.0
    return P, conv

def hub_state(h, t):
    rev = clamp((t - h['reveal']) / 1.1)
    return rev

def render(t):
    surf = skia.Surface(W, H)
    canvas = surf.getCanvas()
    canvas.clear(skia.Color4f(0, 0, 0, 1))
    cam = Cam(t)
    net_in = sstep(9.55, 10.9, t)                  # 3D world fades in under the push
    solid = s5((t - 33.0) / 2.0)                   # cells close
    net_vis = 1.0 - sstep(34.6, 35.6, t)           # lattice lines embed into the surfaces

    # --- background: deep navy volume, fades to pure black for the identity
    bg_a = net_in * (1.0 - sstep(31.5, 34.0, t))
    if bg_a > 0:
        sh = skia.GradientShader.MakeRadial(skia.Point(W * 0.5, H * 0.52), W * 0.75,
                                            [skia.Color4f(0.035, 0.05, 0.11, bg_a), skia.Color4f(0.008, 0.012, 0.03, bg_a), skia.Color4f(0, 0, 0, bg_a)],
                                            [0.0, 0.55, 1.0])
        canvas.drawPaint(skia.Paint(Shader=sh))
        # volumetric light behind revealed hubs
        for h in HUBS:
            rv = hub_state(h, t)
            if rv <= 0: continue
            (sx, sy), z = cam.project(h['c0'] - V(0, 0, 0.8))
            if z <= 0.2: continue
            rad = FOC * 1.6 / z
            a = 0.16 * rv * bg_a
            sh = skia.GradientShader.MakeRadial(skia.Point(sx, sy), rad,
                                                [c4(h['col'], a), c4(h['col'], a * 0.35), c4(h['col'], 0)], [0, 0.45, 1])
            canvas.drawPaint(skia.Paint(Shader=sh, BlendMode=skia.BlendMode.kPlus))

    draw_plate(canvas, t)

    # --- 3D network
    layers = [[] for _ in NBINS]       # per DOF bin: list of (z, draw fn)
    zf = None
    if t < 31.0:
        # focus on the hub nearest the look-at point
        _, T_, _ = camera(t)
        zf = float(np.linalg.norm(T_ - cam.C))
        zf = lerp(zf, None or zf, 0)
    dof_k = 1.0 - sstep(27.0, 30.5, t)

    P, conv = network_state(t)
    if net_in > 0 and net_vis > 0 and t < 37.5:
        S, Z = cam.project(P)
        mem_w_world = 0.0042 * (1 - 0.35 * conv)
        node_r_world = 0.017
        # members
        za, zb = Z[EDGE_A], Z[EDGE_B]
        vis = (za > 0.15) & (zb > 0.15)
        zm = 0.5 * (za + zb)
        # base tone
        for ei in np.nonzero(vis)[0]:
            a_, b_ = EDGE_A[ei], EDGE_B[ei]
            z = zm[ei]
            w = max(0.7 * SS, FOC * mem_w_world * 2 / z)
            depth_fade = math.exp(-max(0.0, z - 3.0) / 14.0) if t < 30 else 1.0
            al = net_in * net_vis * depth_fade * (0.55 if nodes[a_]['k'] != 2 or nodes[b_]['k'] != 2 else 0.8)
            if IS_BRIDGE[ei]: al *= 1.0 - sstep(32.0, 33.2, t)
            if nodes[a_]['k'] == 0 and nodes[b_]['k'] == 0: al *= 0.75
            if w < 1.0 * SS: al *= w / (1.0 * SS)
            col = mix((150, 175, 235), (210, 214, 245), 0.4 if nodes[a_]['k'] == 2 else 0.0)
            sig = coc_sigma(z, zf) * dof_k
            layers[bin_of(sig)].append((z, 'line', (S[a_], S[b_], w, col, al)))
        # nodes
        for ni in range(NN):
            z = Z[ni]
            if z <= 0.15: continue
            r = FOC * node_r_world / z
            depth_fade = math.exp(-max(0.0, z - 3.0) / 14.0) if t < 30 else 1.0
            al = net_in * net_vis * depth_fade * (1.0 if nodes[ni]['k'] == 2 else 0.6)
            sig = coc_sigma(z, zf) * dof_k
            layers[bin_of(sig)].append((z, 'node', (S[ni], max(r, 0.8 * SS), al)))
        # pulses
        for (t0, path, speed, col, size) in PULSES:
            if t < t0: continue
            pts = P[path]
            seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
            cum = np.concatenate([[0], np.cumsum(seg)])
            s_ = (t - t0) * speed
            if s_ > cum[-1] + 0.3: continue
            def at(sv):
                sv = clamp(sv, 0, cum[-1]); k = int(np.clip(np.searchsorted(cum, sv) - 1, 0, len(seg) - 1))
                return pts[k] + (pts[k + 1] - pts[k]) * ((sv - cum[k]) / max(seg[k], 1e-6))
            head = at(s_); tail = at(s_ - 0.28)
            (hs, hz), (ts, tz) = cam.project(head), cam.project(tail)
            if hz < 0.2 or tz < 0.2: continue
            fade = min(1.0, s_ / 0.2, (cum[-1] + 0.3 - s_) / 0.3) * net_in * (1 - sstep(31.5, 33.5, t))
            sig = coc_sigma(hz, zf) * dof_k
            layers[bin_of(sig)].append((hz - 0.01, 'pulse', (hs, ts, FOC * 0.011 * size / hz, col, fade)))
        # hubs
        for h in HUBS:
            rv = hub_state(h, t)
            if rv <= 0: continue
            O = h['c0'].copy(); O[2] *= (1 - conv)
            hub_fade = 1.0 - sstep(31.6, 33.2, t)
            M, z = cam.plane_matrix(O, [1, 0, 0], [0, -1, 0])
            if z <= 0.3: continue
            sig = coc_sigma(z, zf) * dof_k
            cap_px = FOC * 0.085 / z
            label_a = sstep(5.0 * SS, 16.0 * SS, cap_px) * (1 - sstep(28.0, 30.5, t))
            layers[bin_of(sig)].append((z - 0.02, 'hub', (h, M, rv, hub_fade, label_a, t)))

    def draw_item(c, kind, d):
        if kind == 'line':
            a, b, w, col, al = d
            c.drawLine(a[0], a[1], b[0], b[1], paint(col, al, width=w))
        elif kind == 'node':
            p, r, al = d
            sh = skia.GradientShader.MakeRadial(skia.Point(p[0] - 0.3 * r, p[1] - 0.35 * r), r * 1.25,
                                                [c4((255, 255, 255), al), c4((205, 210, 245), al), c4((120, 130, 200), al * 0.85)],
                                                [0, 0.5, 1])
            c.drawCircle(p[0], p[1], r, skia.Paint(AntiAlias=True, Shader=sh))
        elif kind == 'pulse':
            hs, ts, r, col, fade = d
            sh = skia.GradientShader.MakeLinear([skia.Point(*ts), skia.Point(*hs)], [c4(col, 0), c4(col, 0.9 * fade)])
            pp = skia.Paint(AntiAlias=True, Shader=sh, StrokeWidth=max(1.0 * SS, 1.4 * r), Style=skia.Paint.kStroke_Style,
                            StrokeCap=skia.Paint.kRound_Cap, BlendMode=skia.BlendMode.kPlus)
            c.drawLine(ts[0], ts[1], hs[0], hs[1], pp)
            c.drawCircle(hs[0], hs[1], max(1.2 * SS, 2.2 * r), paint(col, 0.35 * fade, blur=max(1.0, 2.0 * r), blend=skia.BlendMode.kPlus))
            c.drawCircle(hs[0], hs[1], max(0.8 * SS, 0.9 * r), paint((255, 255, 255), fade, blend=skia.BlendMode.kPlus))
        elif kind == 'hub':
            h, M, rv, hub_fade, label_a, tt = d
            c.save(); c.concat(M)
            # ring draw-on + inner ring + ticks
            sweep = 360 * ease_out(rv)
            k = hub_fade
            ring = skia.Path(); ring.addArc(skia.Rect.MakeLTRB(-RING_R, -RING_R, RING_R, RING_R), -90, sweep)
            c.drawPath(ring, paint(h['col'], 0.35 * k, width=0.05, blur=0.03))
            c.drawPath(ring, paint(mix(h['col'], (255, 255, 255), 0.55), 0.95 * k, width=0.010))
            inner = skia.Path(); inner.addArc(skia.Rect.MakeLTRB(-RING_R * 0.84, -RING_R * 0.84, RING_R * 0.84, RING_R * 0.84), 90, sweep * 0.9)
            c.drawPath(inner, paint(h['col'], 0.55 * k, width=0.004))
            for q in range(24):
                if q / 24 > ease_out(rv): break
                a = q / 24 * 2 * math.pi
                r0, r1 = RING_R * 1.06, RING_R * (1.12 if q % 6 == 0 else 1.09)
                c.drawLine(r0 * math.sin(a), -r0 * math.cos(a), r1 * math.sin(a), -r1 * math.cos(a), paint(h['col'], 0.6 * k, width=0.004))
            # icon
            ia = sstep(0.3, 0.8, rv) * k
            if ia > 0:
                c.save(); c.scale(RING_R * 0.95, RING_R * 0.95)
                c.drawPath(ICONS[h['icon']], paint((235, 238, 250), ia, width=0.035))
                c.restore()
            # environmental typography on the hub plane
            la = label_a * k * sstep(0.35, 1.0, rv)
            if la > 0:
                f, g, xs, width, kk = text_blob(h['title'], TF500, 0.118, 0.06)
                width *= kk
                y0 = RING_R + 0.24
                draw_glyphs(c, f, g, xs, kk, 0, y0, paint(h['col'], 0.32 * la, blur=0.02 / kk))
                # letter-by-letter reveal via a moving clip
                prog = sstep(0.35, 1.0, rv)
                c.save()
                c.clipRect(skia.Rect.MakeLTRB(-width / 2 - 0.1, -10, -width / 2 + (width + 0.2) * prog, 10))
                draw_glyphs(c, f, g, xs, kk, 0, y0, paint((236, 240, 252), la))
                c.restore()
                # rule (A1 label language)
                rule_w = width * ease_out((rv - 0.4) / 0.6)
                c.drawLine(-width / 2, y0 + 0.045, -width / 2 + rule_w, y0 + 0.045, paint(h['col'], 0.9 * la, width=0.006))
                f2, g2, xs2, w2, k2 = text_blob(h['sub'], TF300, 0.062, 0.32)
                draw_glyphs(c, f2, g2, xs2, k2, 0, y0 + 0.15, paint(mix(h['col'], (255, 255, 255), 0.45), la * sstep(0.6, 1.0, rv)))
            c.restore()

    # reveal mask: during the push-in the network emerges from the Design Hub cluster outward
    grow = sstep(9.45, 11.3, t)
    masked = grow < 1.0
    if masked:
        canvas.saveLayer(None, None)
    # depth-correct compositing: truss behind focus (most blurred first), in-focus, truss in front,
    # then hub planes (they sit in front of the whole truss) last.
    def flush(items, sig):
        if not items: return
        items.sort(key=lambda it: -it[0])
        if sig > 0.3:
            canvas.saveLayer(None, skia.Paint(ImageFilter=skia.ImageFilters.Blur(sig, sig)))
        for _, kind, d in items:
            draw_item(canvas, kind, d)
        if sig > 0.3:
            canvas.restore()
    zf_ = zf if zf is not None else 1e9
    for phase in ('behind', 'front', 'hub'):
        rng_bins = range(len(NBINS) - 1, -1, -1) if phase == 'behind' else range(len(NBINS))
        for bi in rng_bins:
            sel = []
            for it in layers[bi]:
                is_hub = it[1] == 'hub'
                if phase == 'hub' and is_hub: sel.append(it)
                elif phase == 'behind' and not is_hub and it[0] >= zf_: sel.append(it)
                elif phase == 'front' and not is_hub and it[0] < zf_: sel.append(it)
            flush(sel, NBINS[bi] * SS)
    if masked:
        (hx, hy), hz = cam.project(DES)
        rad = lerp(110 * SS, 2.4 * W, ease_in(grow) * 0.7 + 0.3 * grow)
        sh = skia.GradientShader.MakeRadial(skia.Point(hx, hy), max(rad, 1.0),
                                            [skia.Color4f(0, 0, 0, 1), skia.Color4f(0, 0, 0, 1), skia.Color4f(0, 0, 0, 0)], [0, 0.55, 1])
        canvas.drawPaint(skia.Paint(Shader=sh, BlendMode=skia.BlendMode.kDstIn))
        canvas.restore()

    # --- planar identity layer (logo plane z=0)
    if t >= 32.6:
        M = cam.logo_matrix()
        canvas.save(); canvas.concat(M)
        draw_identity(canvas, t, cam)
        canvas.restore()
        draw_particles(canvas, t, cam)

    # --- bloom (restrained) + grade
    img = surf.makeImageSnapshot()
    fx = sstep(9.45, 10.6, t)                     # grade ramps in so frame 1 == A1's last frame
    bloom_a = (0.22 * (1 - sstep(33.5, 35.5, t)) + 0.05) * fx
    small = skia.Surface(W // 4, H // 4)
    sc = small.getCanvas(); sc.clear(skia.ColorBLACK)
    sc.drawImageRect(img, skia.Rect.MakeWH(W // 4, H // 4), skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
    bl = small.makeImageSnapshot()
    p = skia.Paint(ImageFilter=skia.ImageFilters.Blur(5.0, 5.0), BlendMode=skia.BlendMode.kScreen)
    p.setAlphaf(bloom_a)
    canvas.save(); canvas.scale(4, 4)
    canvas.drawImage(bl, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear), p)
    canvas.restore()
    # vignette (fades out for the pure-black identity frames)
    va = 0.55 * (1 - sstep(33.0, 35.0, t)) * fx
    if va > 0:
        sh = skia.GradientShader.MakeRadial(skia.Point(W / 2, H / 2), W * 0.72, [c4((0, 0, 0), 0), c4((0, 0, 0), 0), c4((0, 0, 0), va)], [0, 0.6, 1])
        canvas.drawPaint(skia.Paint(Shader=sh))
    arr = surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    # fine film grain on the network sections (matches A1 texture), none on the final identity
    g_a = 1.6 * (1 - sstep(33.0, 35.0, t)) * fx
    if g_a > 0.05:
        noise = np.random.default_rng(int(t * 1000)).normal(0, g_a, arr.shape[:2]).astype(np.float32)
        rgb = arr[:, :, :3].astype(np.float32) + noise[:, :, None]
        arr[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return arr

# ----------------------------------------------------------------- identity phases
def grad_shader(alpha=1.0, drain=0.0, offset=(0, 0)):
    p0, c0, p1, c1 = GRAD
    p0 = p0 + offset; p1 = p1 + offset
    if drain <= 0:
        cols = [c4(c0, alpha), c4(c1, alpha)]; pos = [0.0, 1.0]
    else:
        f = lerp(-0.2, 1.2, drain)
        def at(x):
            base = mix(c0, c1, clamp(x))
            w = 1 - sstep(f - 0.18, f + 0.18, x)
            return c4(mix(base, WHITE, w), alpha)
        pos = list(np.linspace(0, 1, 9)); cols = [at(x) for x in pos]
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], cols, pos)

def tri_path(tri, k=1.0):
    c = tri.mean(0); q = c + (tri - c) * k
    p = skia.Path(); p.moveTo(*q[0]); p.lineTo(*q[1]); p.lineTo(*q[2]); p.close(); return p

INT_TEXT = 'INTELLIGENCE AMPLIFIED'
def draw_identity(c, t, cam):
    # 1) consolidation: cells close (33.0-35.0); afterwards exact solid quads
    dissolveL = 0.0
    if t >= 36.15 and not keep_left:
        dissolveL = 1.0
    dock = s5((t - 36.1) / 1.2)
    drain = s5((t - 36.0) / 1.3)
    morph = s5((t - 37.15) / 1.45)
    for piece in 'LGR':
        q = QUAD[piece]
        is_g = piece == 'G'
        if t < 35.05:
            for ci, cell in enumerate(cells):
                if cell['piece'] != piece: continue
                cen = cell['tri'].mean(0)
                stag = 0.55 * ((cen[0] - QUAD['L'][3][0]) / 9.4 + (cen[1] + 2.5) / 5.0) / 2
                k = s5((t - 33.0 - stag) / 1.3)
                if k <= 0: continue
                pnt = skia.Paint(AntiAlias=True, Shader=grad_shader(1.0)) if is_g else paint(WHITE, 1.0)
                c.drawPath(tri_path(cell['tri'], min(1.0, k * 1.002)), pnt)
            continue
        if piece == 'L':
            if t < 36.15 or keep_left:
                if morph <= 0 or not keep_left:
                    c.drawPath(quad_path(q), paint(WHITE, 1.0))
            else:
                # L re-opens into its lattice: cells contract about their centroids (mirror of B)
                for cell in cells:
                    if cell['piece'] != 'L': continue
                    cen = cell['tri'].mean(0)
                    stag = 0.5 * np.linalg.norm(cen - APEX) / 5.6
                    k = 1 - s5((t - 36.2 - stag) / 0.75)
                    if k <= 0.002: continue
                    c.drawPath(tri_path(cell['tri'], k), paint(WHITE, 1.0))
            continue
        if morph > 0: continue          # G+R handed to the SDF morph
        if is_g:
            off = GAP * dock
            qd = q + (G_DOCK - q) * dock
            if dock > 0.999 and drain > 0.999:
                c.drawPath(DOCKED_UNION, paint(WHITE, 1.0))
            else:
                c.drawPath(quad_path(qd), skia.Paint(AntiAlias=True, Shader=grad_shader(1.0, drain, off)))
        elif not (dock > 0.999 and drain > 0.999):
            c.drawPath(quad_path(q), paint(WHITE, 1.0))

    # 2) SDF morph of the solid geometry into the exact A
    if 0 < morph < 1:
        d = (1 - morph) * S_sdf + morph * A_sdf
        px = 1.0 / MRES
        cov = np.clip(0.5 - d / (1.2 * px), 0, 1)
        rgba = np.zeros(cov.shape + (4,), np.uint8)
        col = logo_rgb(LET[AI_]['color']) if morph > 0.5 else WHITE
        a8 = (cov * 255).astype(np.uint8)
        for ch in range(3): rgba[:, :, ch] = (cov * col[ch]).astype(np.uint8)
        rgba[:, :, 3] = a8
        img = skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kPremul_AlphaType)
        c.save(); c.translate(src_box[0], src_box[1]); c.scale(px, px)
        c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
        c.restore()
    elif morph >= 1:
        c.drawPath(A_path, paint(logo_rgb(LET[AI_]['color']), 1.0))

    # 3) INTELLIGENCE AMPLIFIED (in the logo plane, under the symbol)
    ia_in = s5((t - 33.9) / 1.3); ia_out = s5((t - 36.4) / 1.2)
    if ia_in > 0 and ia_out < 1:
        trk = lerp(0.62, 0.36, ease_out((t - 33.9) / 1.6)) + 0.25 * ia_out
        f, g, xs, width, kk = text_blob(INT_TEXT, TF300, 0.40, trk)
        cx = (QUAD['L'][3][0] + QUAD['R'][2][0]) / 2
        base_y = 3.25
        n_ = len(g)
        for k_ in range(n_):
            # letters resolve from the centre outward
            dk = abs(k_ - (n_ - 1) / 2) / ((n_ - 1) / 2)
            a = s5((t - 33.9 - 0.45 * dk) / 0.8) * (1 - ia_out)
            if a <= 0: continue
            draw_glyphs(c, f, [g[k_]], [xs[k_]], kk, cx, base_y + 0.06 * (1 - a), paint((228, 230, 242), a))

    # 4) remaining letters materialise outward from the A
    for i, L in enumerate(LET):
        if i == AI_: continue
        tl = (t - L['t0']) / REVEAL_DUR
        if tl <= 0: continue
        col = logo_rgb(L['color'])
        if tl >= 1:
            c.drawPath(L['path'], paint(col, 1.0)); continue
        g_ = ease_out(tl)
        l, tp, r, b = L['box']
        hh, ww = L['sdf'].shape
        xs = np.linspace(0, 1, ww, dtype=np.float32)
        face = xs if L['side'] > 0 else 1 - xs          # growth front starts on the side facing the A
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
        c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear))
        c.restore()

    # 5) resolved constellation dots
    for di, dd in enumerate(DOTS):
        if t >= dot_settle[di]:
            c.drawCircle(dd['x'], dd['y'], dd['r'], paint(logo_rgb(dd['color']), 1.0))

dot_settle = [1e9] * len(DOTS)
for p in PART:
    if p['primary']: dot_settle[p['d']] = p['t0'] + p['dur']

def _resolve_letter_times():
    for i, L in enumerate(LET):
        if i == AI_: continue
        l, tp, r, b = L['bbox']
        t0 = L['t0']
        tt = t0
        while tt < 42.0:
            cam = Cam(tt)
            (pts, z) = cam.project(np.array([[l, -tp, 0], [r, -b, 0]]))
            if pts[:, 0].min() > 0.04 * W and pts[:, 0].max() < 0.96 * W: break
            tt += 1 / FPS
        L['t0'] = tt
        L['t_nominal'] = t0
_resolve_letter_times()
print('letter reveal starts:', [round(L.get('t0', 0), 2) for L in LET], file=sys.stderr)

def bez(p, u):
    return (1 - u) ** 2 * p['a'] + 2 * (1 - u) * u * p['ctrl'] + u ** 2 * p['b']

def draw_particles(canvas, t, cam):
    """lattice nodes + members of the re-opened L, then node migration to the constellation."""
    if keep_left and not PART: return
    if t < 36.15 or t > 41.0: return
    M = cam.logo_matrix()
    canvas.save(); canvas.concat(M)
    open_a = s5((t - 36.2) / 0.6)
    node_r0 = 0.03
    pos = {}
    for k_, p in enumerate(PART):
        u = clamp((t - p['t0']) / p['dur'])
        e = s5(u)
        pos[p['s']] = pos.get(p['s'], bez(p, e)) if not p['primary'] else bez(p, e)
    # members between L nodes stretch & fade as nodes depart
    for ei in range(len(edges)):
        a_, b_ = EDGE_A[ei], EDGE_B[ei]
        if a_ not in L_nodes or b_ not in L_nodes: continue
        if nodes[a_]['k'] != 2 or nodes[b_]['k'] != 2: continue
        sa, sb = L_nodes.index(a_), L_nodes.index(b_)
        if sa not in pos or sb not in pos: continue
        prog = max(clamp((t - min(p['t0'] for p in PART if p['s'] == sa)) / 0.9),
                   clamp((t - min(p['t0'] for p in PART if p['s'] == sb)) / 0.9))
        al = open_a * (1 - prog) ** 1.5
        if al <= 0.01: continue
        A_, B_ = pos[sa], pos[sb]
        canvas.drawLine(A_[0], A_[1], B_[0], B_[1], paint((200, 205, 240), 0.85 * al, width=0.012))
    for k_, p in enumerate(PART):
        u = clamp((t - p['t0']) / p['dur'])
        if u >= 1: continue
        e = s5(u)
        q = bez(p, e)
        rt = DOTS[p['d']]['r']
        if p['primary']:
            r = lerp(node_r0, rt, e); al = open_a
        else:
            r = lerp(node_r0, rt * 0.6, e); al = open_a * (1 - sstep(0.75, 1.0, u))
        moving = math.sin(math.pi * u)
        col = mix((205, 210, 245), (255, 255, 255), e)
        tint = [(150, 120, 255), (225, 95, 190), (110, 190, 255)][k_ % 3]
        # short trail
        for s_ in range(1, 6):
            uu = clamp(u - s_ * 0.025)
            qq = bez(p, s5(uu))
            canvas.drawCircle(qq[0], qq[1], r * (1 - s_ * 0.13), paint(tint, 0.10 * moving * al * (1 - s_ / 6), blend=skia.BlendMode.kPlus))
        canvas.drawCircle(q[0], q[1], r * 2.2, paint(tint, 0.22 * moving * al, blur=r, blend=skia.BlendMode.kPlus))
        canvas.drawCircle(q[0], q[1], r, paint(col, al))
    canvas.restore()

# ----------------------------------------------------------------- main
if args.frames:
    fa, fb = (int(v) for v in args.frames.split(','))
else:
    fa, fb = F_START, F_END
if args.stills:
    os.makedirs(args.stills_dir, exist_ok=True)
    for tt in args.stills.split(','):
        tt = float(tt)
        arr = render(min(tt, 44.99))
        name = os.path.join(args.stills_dir, f'still_{tt:05.2f}s.png')
        skia.Image.fromarray(arr, colorType=skia.kRGBA_8888_ColorType).save(name)
        print('still', name, file=sys.stderr)
if args.out:
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', '-pix_fmt', 'yuv420p', args.out],
                           stdin=subprocess.PIPE)
    for fi in range(fa, fb):
        arr = render(fi / FPS)
        enc.stdin.write(arr.tobytes())
        if fi % 48 == 0: print('frame', fi, file=sys.stderr, flush=True)
    enc.stdin.close(); enc.wait()
    print('wrote', args.out, file=sys.stderr)
