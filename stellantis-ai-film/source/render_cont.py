"""STELLANTIS AI | INTELLIGENCE AMPLIFIED -- procedural continuation renderer.

Renders film time [T_START, 45.0) (the part after the approved A1 footage):
  A1 last frame -> push into GLOBAL AI DESIGN HUB -> organic neural network with
  four global hubs -> pullback reveals the network IS the master AI logo ->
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

# ----------------------------------------------------------------- organic neural network
# Every node has a home position inside the master AI logo (local plane units, y down).
# During the journey the nodes float on a smooth 3D displacement field (the network reads as
# a loose, living web); during the pullback the field relaxes to zero and the same nodes and
# strands settle into the logo plane: the network itself becomes the logo.
from scipy.spatial import Delaunay
def cross2(a, b): return a[0] * b[1] - a[1] * b[0]

def piece_point(piece, u, v):
    TL, TR, BR, BL = QUAD[piece]
    a = TL + (TR - TL) * u; b = BL + (BR - BL) * u
    return a + (b - a) * v

def quad_contains(q, p, eps=1e-9):
    s = [(q[(i + 1) % 4][0] - q[i][0]) * (p[1] - q[i][1]) - (q[(i + 1) % 4][1] - q[i][1]) * (p[0] - q[i][0]) for i in range(4)]
    return all(v >= -eps for v in s) or all(v <= eps for v in s)

HUBS = [
    dict(key='design', title='GLOBAL AI DESIGN HUB', col=(236, 78, 172), piece='L', uv=(0.5, 0.80), R=0.20, z=0.55, reveal=11.9, leave=15.0),
    dict(key='supply', title='GLOBAL SUPPLY CHAIN HUB', col=(104, 196, 255), piece='L', uv=(0.5, 0.25), R=0.135, z=-0.30, reveal=16.8, leave=19.3),
    dict(key='manufacturing', title='GLOBAL MANUFACTURING HUB', col=(160, 140, 255), piece='R', uv=(0.30, 0.82), R=0.135, z=0.40, reveal=20.6, leave=23.2),
    dict(key='hr', title='GLOBAL HR HUB', col=(112, 226, 214), piece='R', uv=(0.70, 0.18), R=0.135, z=-0.40, reveal=23.8, leave=27.6),
]

rng = np.random.default_rng(11)
NLOC, NPIECES, NBND, NKIND = [], [], [], []      # kind: 0 node, 1 big node, 2 hub
def add_node(p, piece, bnd, kind=0):
    for i, q in enumerate(NLOC):
        if np.linalg.norm(q - p) < 0.05:
            NPIECES[i].add(piece); NBND[i] = NBND[i] or bnd; return i
    NLOC.append(np.array(p, float)); NPIECES.append({piece}); NBND.append(bnd); NKIND.append(kind)
    return len(NLOC) - 1

for h in HUBS:
    h['loc'] = piece_point(h['piece'], *h['uv'])
DENS = {'L': 2.5, 'G': 4.8, 'R': 2.6}
for piece in 'LGR':
    q = QUAD[piece]
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        n = max(1, int(round(np.linalg.norm(b - a) / 0.72)))
        for k in range(n):
            add_node(a + (b - a) * k / n, piece, True)
    for h in HUBS:
        if h['piece'] == piece:
            h['node'] = add_node(h['loc'], piece, False, 2)
    area = 0.5 * abs(sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4)))
    want = int(area * DENS[piece]); got = 0
    rmin = 0.42 if piece != 'G' else 0.34
    for _ in range(6000):
        if got >= want: break
        p = piece_point(piece, rng.uniform(0.08, 0.92), rng.uniform(0.05, 0.95))
        ok = True
        for i, qn in enumerate(NLOC):
            if piece not in NPIECES[i]: continue
            dmin = rmin if NKIND[i] != 2 else max(rmin, 0.62)
            if np.linalg.norm(qn - p) < dmin: ok = False; break
        if ok:
            add_node(p, piece, False, 1 if rng.random() < (0.22 if piece == 'G' else 0.08) else 0); got += 1
NLOC = np.array(NLOC); NN = len(NLOC)
HUB_NODES = {h['node'] for h in HUBS}

# per-piece Delaunay: cells (exactly tile each quad -> consolidation) and candidate strands
cells, edges_set = [], set()
on_edge = lambda i, j, q: any(
    abs(cross2(q[(k + 1) % 4] - q[k], NLOC[i] - q[k])) < 1e-6 and abs(cross2(q[(k + 1) % 4] - q[k], NLOC[j] - q[k])) < 1e-6
    for k in range(4))
for piece in 'LGR':
    ids = [i for i in range(NN) if piece in NPIECES[i]]
    tri = Delaunay(NLOC[ids])
    for s in tri.simplices:
        g = [ids[k] for k in s]
        T = NLOC[g]
        if abs(cross2(T[1] - T[0], T[2] - T[0])) < 1e-6: continue
        cells.append({'piece': piece, 'tri': T.copy(), 'ids': g})
        for a, b in ((g[0], g[1]), (g[1], g[2]), (g[0], g[2])):
            e = tuple(sorted((a, b)))
            if e in edges_set: continue
            bnd = NBND[a] and NBND[b] and on_edge(a, b, QUAD[piece])
            hub = a in HUB_NODES or b in HUB_NODES
            if bnd or hub or rng.random() < 0.6:
                edges_set.add(e)
edges = sorted(edges_set)
deg = np.zeros(NN, int)
for a, b in edges: deg[a] += 1; deg[b] += 1
# bridging strands between the pieces (they dissolve as the logo resolves)
BRIDGES = []
Gb = [i for i in range(NN) if 'G' in NPIECES[i] and abs(NLOC[i][1] - QUAD['G'][2][1]) < 1e-6]
Rt = [i for i in range(NN) if 'R' in NPIECES[i] and abs(NLOC[i][1] - QUAD['R'][0][1]) < 1e-6]
for g in Gb:
    r = min(Rt, key=lambda r: np.linalg.norm(NLOC[r] - NLOC[g])); BRIDGES.append((g, r))
Lr = [i for i in range(NN) if 'L' in NPIECES[i] and NLOC[i][0] > -2.9 and 'G' not in NPIECES[i]]
Rl = [i for i in range(NN) if 'R' in NPIECES[i]]
cand = sorted(((np.linalg.norm(NLOC[a] - NLOC[b]), a, b) for a in Lr for b in Rl if np.linalg.norm(NLOC[a] - NLOC[b]) < 3.6))
used = set()
for d, a, b in cand:
    if a in used or b in used: continue
    BRIDGES.append((a, b)); used.update((a, b))
    if len(used) >= 10: break
NB_EDGE = len(edges)
edges = edges + [tuple(sorted(b)) for b in BRIDGES]
EA = np.array([e[0] for e in edges]); EB = np.array([e[1] for e in edges])
IS_BRIDGE = np.arange(len(edges)) >= NB_EDGE
NE = len(edges)
adj = [[] for _ in range(NN)]
for ei, (a, b) in enumerate(edges):
    adj[a].append((b, ei)); adj[b].append((a, ei))

# smooth 3D displacement field (journey state)
def zfield(x, y):
    return 0.95 * np.sin(0.62 * x + 0.9) * np.cos(0.45 * y - 0.3) + 0.45 * np.sin(1.25 * y + 0.55 * x + 1.7)
X, Y = NLOC[:, 0], NLOC[:, 1]
Z = zfield(X, Y)
GC_LOC = piece_point('G', 0.6, 0.5)
Z += -0.75 * np.exp(-np.sum((NLOC - GC_LOC) ** 2, 1) / 1.3 ** 2)          # the far cluster recedes
for h in HUBS:
    corr = h['z'] - Z[h['node']]
    Z += corr * np.exp(-np.sum((NLOC - h['loc']) ** 2, 1) / 0.9 ** 2)
interior = ~np.array(NBND)
Z += interior * rng.normal(0, 0.24, NN) * np.array([k != 2 for k in NKIND])
JXY = rng.normal(0, 0.11, (NN, 2)) * (interior & np.array([k != 2 for k in NKIND]))[:, None]
OFF = np.stack([JXY[:, 0], -JXY[:, 1], Z], 1)                  # world offset (x, y up, z)
P_LOGO = np.stack([X, -Y, np.zeros(NN)], 1)
PHASE = rng.uniform(0, 2 * np.pi, NN)
GC_NODE = int(np.argmin(np.linalg.norm(NLOC - GC_LOC, axis=1)))
NODE_R = np.where(np.array(NKIND) == 1, 0.05, 0.026)
NODE_COL = [((150, 175, 255) if rng.random() < 0.55 else (186, 150, 255)) for _ in range(NN)]
for h in HUBS: NODE_COL[h['node']] = h['col']
# strand bow: mostly out of plane, a little sideways
BOW = np.zeros((NE, 3))
for ei in range(NE):
    d = P_LOGO[EB[ei]] - P_LOGO[EA[ei]]; L_ = np.linalg.norm(d)
    side = np.array([-d[1], d[0], 0]) / max(L_, 1e-6)
    BOW[ei] = side * rng.normal(0, 0.10) * L_ + np.array([0, 0, rng.normal(0, 0.16) * L_])
E_PHASE = rng.uniform(0, 2 * np.pi, NE)
E_COL = np.array([mix(NODE_COL[EA[i]], NODE_COL[EB[i]], 0.5) for i in range(NE)])

# hub-to-hub intelligence threads: bundles of three strands (sketch), multidirectional exchange
THREAD_PAIRS = [(0, 1), (0, 2), (1, 2), (2, 3), (1, 3), (0, 3), (1, 'gc'), (3, 'gc')]
THREADS = []
for a, b in THREAD_PAIRS:
    na = HUBS[a]['node']; nb = GC_NODE if b == 'gc' else HUBS[b]['node']
    d = P_LOGO[nb] - P_LOGO[na]; L_ = np.linalg.norm(d)
    side = np.array([-d[1], d[0], 0]) / L_
    lift = rng.uniform(0.6, 1.05) * (1 if len(THREADS) % 2 == 0 else -1)
    strands = []
    for k in range(3):
        strands.append(np.array([0, 0, lift]) + side * (0.16 * L_ * rng.uniform(-0.3, 0.3) + 0.07 * (k - 1))
                       + np.array([0, 0, 0.06 * (k - 1)]))
    ca = HUBS[a]['col']; cb = (186, 150, 255) if b == 'gc' else HUBS[b]['col']
    THREADS.append(dict(a=na, b=nb, bows=strands, ca=ca, cb=cb, ph=rng.uniform(0, 6.28)))
print(f'organic network: {NN} nodes, {NE} strands, {len(THREADS)} hub threads, {len(cells)} cells', file=sys.stderr)

def settle_of(t):
    return s5((t - 28.0) / 3.8)

def node_positions(t):
    s = settle_of(t)
    P = P_LOGO + OFF * (1 - s)
    P[:, 2] += 0.05 * np.sin(0.8 * t + PHASE) * (1 - s)
    return P, s

NSEG = 8
_U = np.linspace(0, 1, NSEG + 1)[:, None]
def edge_curves(P, t, s):
    A, B = P[EA], P[EB]
    und = np.sin(0.9 * t + E_PHASE)[:, None] * np.array([0, 0, 0.035])
    C = (A + B) / 2 + (BOW + und) * (1 - s)
    u = _U[None]
    return (1 - u) ** 2 * A[:, None] + 2 * u * (1 - u) * C[:, None] + u ** 2 * B[:, None]     # NE x 9 x 3

TSEG = 16
_TU = np.linspace(0, 1, TSEG + 1)[:, None]
def thread_curves(P, t, s):
    out = []
    for th in THREADS:
        A, B = P[th['a']], P[th['b']]
        cs = []
        for k, bw in enumerate(th['bows']):
            C = (A + B) / 2 + bw * (1 - s) + np.array([0, 0, 0.04 * math.sin(0.7 * t + th['ph'] + k)])
            u = _TU
            cs.append((1 - u) ** 2 * A + 2 * u * (1 - u) * C + u ** 2 * B)
        out.append(cs)
    return out

# pulses: (t0, kind, ref, direction, speed, colour, size)
PULSES = []
for ti, th in enumerate(THREADS):
    for direction in (1, -1):                    # both ways along every thread
        t = T_START + rng.uniform(0.3, 2.0)
        while t < 31.5:
            col = th['ca'] if direction == 1 else th['cb']
            PULSES.append((t, 'thread', (ti, int(rng.integers(3))), direction, rng.uniform(1.6, 2.2), col, 1.0))
            t += rng.uniform(1.1, 2.0)
for _ in range(520):                            # ambient exchange: short walks across the web
    t = rng.uniform(T_START, 31.5)
    u = int(rng.integers(NN)); path = [u]; eids = []
    for _s in range(int(rng.integers(3, 7))):
        nxt = [(v, e) for v, e in adj[u] if v not in path]
        if not nxt: break
        v, e = nxt[int(rng.integers(len(nxt)))]
        path.append(v); eids.append(e); u = v
    if len(eids) >= 2:
        col = [(120, 196, 255), (176, 140, 255), (230, 110, 196)][int(rng.integers(3))]
        PULSES.append((t, 'walk', (path, eids), 1, rng.uniform(1.0, 1.5), col, 0.6))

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
# constellation particles: network nodes lift off their home positions -> official dots
src = NLOC.copy()
dst = np.array([[d['x'], d['y']] for d in DOTS]) if DOTS else np.zeros((0, 2))
PART = []
if len(dst):
    reps = int(math.ceil(len(dst) / len(src)))
    srcR = np.repeat(np.arange(len(src)), reps)
    cost = np.linalg.norm(src[srcR][:, None, :] - dst[None, :, :], axis=2)
    ri, ci = linear_sum_assignment(cost)
    for r_, c_ in zip(ri, ci):
        PART.append(dict(s=int(srcR[r_]), d=int(c_), primary=True))
for k_, p in enumerate(PART):
    a, b = src[p['s']], dst[p['d']]
    v = b - a; nrm = np.array([-v[1], v[0]])
    p['a'] = a; p['b'] = b; p['ctrl'] = (a + b) / 2 + nrm * (0.18 + 0.08 * math.sin(k_ * 1.7))
    rank = np.linalg.norm(a - APEX)
    p['t0'] = 36.95 + 0.85 * rank / 6.0 + 0.05 * ((k_ * 7) % 5)
    p['dur'] = 1.4 + 0.15 * ((k_ * 3) % 4) / 3
    p['tint'] = NODE_COL[p['s']]

# ----------------------------------------------------------------- camera
VFOV = math.radians(30.0)
FOC = (H / 2) / math.tan(VFOV / 2)
HW = P_LOGO + OFF
DES, SUP, MAN, HRH = (HW[h['node']] for h in HUBS)
GCW = HW[GC_NODE]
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
def L3(a, b, u): return a + (b - a) * u
# (time, camera position, look-at target, principal point offset px @1080p)
KEYS = [
    (T_START, DES + V(0.42, 0.06, 4.6), DES, (601, -6)),
    (10.6,    DES + V(0.30, -0.06, 3.2), DES + V(0.05, 0.0, 0), (180, -2)),
    (12.3,    DES + V(-0.30, -0.50, 2.6), DES + V(0.55, 0.02, 0), (0, 0)),
    (14.3,    DES + V(0.10, -0.62, 2.35), DES + V(0.85, 0.20, 0), (0, 0)),
    (15.9,    L3(DES, SUP, 0.55) + V(-0.55, -0.35, 1.45), SUP + V(0.2, 0.0, 0), (0, 0)),
    (17.4,    SUP + V(-0.30, -0.45, 2.45), SUP + V(0.55, 0.02, 0), (0, 0)),
    (18.9,    SUP + V(0.25, -0.55, 2.45), SUP + V(1.15, -0.25, 0), (0, 0)),
    (20.25,   L3(SUP, MAN, 0.55) + V(-0.55, 0.25, 3.2), L3(SUP, MAN, 0.88), (0, 0)),
    (21.5,    MAN + V(-0.45, 0.05, 2.55), MAN + V(0.55, -0.05, 0), (0, 0)),
    (22.8,    MAN + V(0.05, -0.35, 2.35), MAN + V(0.90, 0.25, 0), (0, 0)),
    (23.6,    L3(MAN, HRH, 0.5) + V(-0.6, -0.15, 1.7), HRH + V(0.2, 0.0, 0), (0, 0)),
    (24.5,    HRH + V(-0.30, -0.45, 2.45), HRH + V(0.55, 0.02, 0), (0, 0)),
    (26.2,    HRH + V(0.10, -0.62, 2.35), HRH + V(0.65, 0.35, 0), (0, 0)),
    (27.2,    HRH + V(-0.15, -0.95, 3.3), L3(HRH, GCW, 0.6), (0, 0)),
    (29.6,    V(4.6, -3.2, 8.2), V(0.6, -0.3, 0), (0, 0)),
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


def hub_state(h, t):
    return clamp((t - h['reveal']) / 1.1)

def _arc_param(pts):
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    return seg, np.concatenate([[0], np.cumsum(seg)])

def _at(pts, seg, cum, sv):
    sv = clamp(sv, 0, cum[-1]); k = int(np.clip(np.searchsorted(cum, sv) - 1, 0, len(seg) - 1))
    return pts[k] + (pts[k + 1] - pts[k]) * ((sv - cum[k]) / max(seg[k], 1e-6))

def render(t):
    surf = skia.Surface(W, H)
    canvas = surf.getCanvas()
    canvas.clear(skia.Color4f(0, 0, 0, 1))
    cam = Cam(t)
    net_in = sstep(9.55, 10.9, t)                  # 3D world fades in under the push
    net_vis = 1.0 - sstep(34.6, 35.6, t)           # strands embed into the surfaces
    P, s = node_positions(t)

    # --- background: deep navy volume, fades to pure black for the identity
    bg_a = net_in * (1.0 - sstep(31.5, 34.0, t))
    if bg_a > 0:
        sh = skia.GradientShader.MakeRadial(skia.Point(W * 0.5, H * 0.52), W * 0.75,
                                            [skia.Color4f(0.035, 0.05, 0.11, bg_a), skia.Color4f(0.008, 0.012, 0.03, bg_a), skia.Color4f(0, 0, 0, bg_a)],
                                            [0.0, 0.55, 1.0])
        canvas.drawPaint(skia.Paint(Shader=sh))
        for h in HUBS:                              # volumetric light behind the hubs
            rv = 1.0 if h['key'] == 'design' else hub_state(h, t)
            if rv <= 0: continue
            (sx, sy), z = cam.project(P[h['node']] - V(0, 0, 0.6))
            if z <= 0.2: continue
            rad = FOC * 1.5 / z
            a = 0.15 * rv * bg_a
            sh = skia.GradientShader.MakeRadial(skia.Point(sx, sy), rad,
                                                [c4(h['col'], a), c4(h['col'], a * 0.3), c4(h['col'], 0)], [0, 0.45, 1])
            canvas.drawPaint(skia.Paint(Shader=sh, BlendMode=skia.BlendMode.kPlus))

    draw_plate(canvas, t)

    layers = [[] for _ in NBINS]
    zf = None
    if t < 31.0:
        _, T_, _ = camera(t)
        zf = float(np.linalg.norm(T_ - cam.C))
    dof_k = 1.0 - sstep(27.0, 30.5, t)
    depth_fade = lambda z: math.exp(-max(0.0, z - 4.5) / 10.0) if t < 30 else 1.0
    near_fade = lambda z: sstep(0.14, 0.55, z)

    if net_in > 0 and net_vis > 0 and t < 37.5:
        Cv = edge_curves(P, t, s)
        S, Zc = cam.project(Cv.reshape(-1, 3))
        S = S.reshape(NE, NSEG + 1, 2); Zc = Zc.reshape(NE, NSEG + 1)
        zmin = Zc.min(1); zm = Zc.mean(1)
        plane_boost = 0.25 * sstep(30.0, 32.0, t)
        for ei in range(NE):
            if zmin[ei] < 0.14: continue
            z = zm[ei]
            w = FOC * 0.0055 / z
            al = net_in * net_vis * (0.5 + plane_boost) * near_fade(zmin[ei]) * depth_fade(z)
            if IS_BRIDGE[ei]: al *= 1.0 - sstep(29.8, 31.8, t)
            if al <= 0.004: continue
            if w < 0.9 * SS: al *= w / (0.9 * SS); w = 0.9 * SS
            sig = coc_sigma(z, zf) * dof_k
            layers[bin_of(sig)].append((z, 'fil', (S[ei], w, E_COL[ei], al)))
        # hub threads (bundled strands)
        TC = thread_curves(P, t, s)
        th_a = net_in * (1.0 - sstep(29.4, 31.6, t))
        if th_a > 0:
            for ti, th in enumerate(THREADS):
                for k, cw in enumerate(TC[ti]):
                    Sp, Zp = cam.project(cw)
                    if Zp.min() < 0.14: continue
                    z = Zp.mean()
                    w = max(0.8 * SS, FOC * 0.0035 / z)
                    al = th_a * 0.40 * near_fade(Zp.min()) * depth_fade(z)
                    sig = coc_sigma(z, zf) * dof_k
                    layers[bin_of(sig)].append((z, 'thread', (Sp, w, th['ca'], th['cb'], al)))
        # nodes
        Sn, Zn = cam.project(P)
        for ni in range(NN):
            if NKIND[ni] == 2: continue
            z = Zn[ni]
            if z <= 0.14: continue
            r = FOC * NODE_R[ni] / z
            al = net_in * net_vis * near_fade(z) * depth_fade(z) * (0.85 if NKIND[ni] == 0 else 1.0)
            sig = coc_sigma(z, zf) * dof_k
            layers[bin_of(sig)].append((z, 'node', (Sn[ni], max(r, 0.9 * SS), NODE_COL[ni], al, NKIND[ni] == 1)))
        # pulses
        pf = net_in * (1 - sstep(31.0, 33.0, t))
        if pf > 0:
            for (t0, kind, ref, direction, speed, col, size) in PULSES:
                if t < t0: continue
                if kind == 'thread':
                    ti, k = ref; pts = TC[ti][k]
                    if direction < 0: pts = pts[::-1]
                else:
                    path, eids = ref
                    if t - t0 > 6.0: continue
                    parts = []
                    for i_, e in enumerate(eids):
                        c_ = Cv[e] if EA[e] == path[i_] else Cv[e][::-1]
                        parts.append(c_ if i_ == 0 else c_[1:])
                    pts = np.concatenate(parts)
                seg, cum = _arc_param(pts)
                s_ = (t - t0) * speed
                if s_ > cum[-1] + 0.3: continue
                head = _at(pts, seg, cum, s_); tail = _at(pts, seg, cum, s_ - 0.3)
                (hs, hz), (ts, tz) = cam.project(head), cam.project(tail)
                if hz < 0.2 or tz < 0.2: continue
                fade = min(1.0, s_ / 0.2, (cum[-1] + 0.3 - s_) / 0.3) * pf * near_fade(hz) * depth_fade(hz)
                sig = coc_sigma(hz, zf) * dof_k
                layers[bin_of(sig)].append((hz - 0.01, 'pulse', (hs, ts, FOC * 0.010 * size / hz, col, fade)))
        # hubs: luminous intelligence centres + environmental labels
        hub_fade = 1.0 - sstep(31.4, 33.0, t)
        for h in HUBS:
            rv = hub_state(h, t)
            grow = lerp(0.2, 1.0, s5((t - 10.3) / 1.5)) if h['key'] == 'design' else lerp(0.32, 1.0, ease_out(rv))
            Pn = P[h['node']]
            (sx, sy), z = cam.project(Pn)
            if z <= 0.2: continue
            sig = coc_sigma(z, zf) * dof_k
            k = hub_fade * net_in * near_fade(z) * depth_fade(z)
            layers[bin_of(sig)].append((z, 'hub', (h, Pn, (sx, sy), z, grow, rv, k, t)))
            la = sstep(0.3, 1.0, rv) * (1 - sstep(h['leave'] - 0.8, h['leave'], t)) * k
            if la > 0.003:
                cap_px = FOC * 0.055 / z
                la *= sstep(6.0 * SS, 14.0 * SS, cap_px)
                layers[bin_of(sig)].append((z - 0.03, 'label', (h, Pn, rv, la)))

    def draw_item(c, kind, d):
        if kind == 'fil':
            pts, w, col, al = d
            p = skia.Path(); p.moveTo(*pts[0])
            for q in pts[1:]: p.lineTo(*q)
            if w > 1.6 * SS:
                c.drawPath(p, paint(col, 0.10 * al, width=w * 3.2, blur=w))
            c.drawPath(p, paint(mix(col, (255, 255, 255), 0.25), al, width=w))
        elif kind == 'thread':
            pts, w, ca, cb, al = d
            p = skia.Path(); p.moveTo(*pts[0])
            for q in pts[1:]: p.lineTo(*q)
            sh = skia.GradientShader.MakeLinear([skia.Point(*pts[0]), skia.Point(*pts[-1])], [c4(ca, al), c4(cb, al)])
            c.drawPath(p, skia.Paint(AntiAlias=True, Shader=sh, Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                                     StrokeCap=skia.Paint.kRound_Cap, BlendMode=skia.BlendMode.kPlus))
        elif kind == 'node':
            p, r, col, al, big = d
            sh = skia.GradientShader.MakeRadial(skia.Point(*p), r * 3.2, [c4(col, 0.30 * al), c4(col, 0)], [0, 1])
            c.drawCircle(p[0], p[1], r * 3.2, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=skia.BlendMode.kPlus))
            sh = skia.GradientShader.MakeRadial(skia.Point(p[0] - 0.25 * r, p[1] - 0.3 * r), r * 1.2,
                                                [c4((255, 255, 255), al), c4(mix(col, (255, 255, 255), 0.45), al), c4(col, 0.7 * al)],
                                                [0, 0.45, 1])
            c.drawCircle(p[0], p[1], r, skia.Paint(AntiAlias=True, Shader=sh))
            if big:
                c.drawCircle(p[0], p[1], r * 1.9, paint(col, 0.35 * al, width=max(0.7 * SS, r * 0.08)))
        elif kind == 'pulse':
            hs, ts, r, col, fade = d
            sh = skia.GradientShader.MakeLinear([skia.Point(*ts), skia.Point(*hs)], [c4(col, 0), c4(col, 0.85 * fade)])
            pp = skia.Paint(AntiAlias=True, Shader=sh, StrokeWidth=max(1.0 * SS, 1.3 * r), Style=skia.Paint.kStroke_Style,
                            StrokeCap=skia.Paint.kRound_Cap, BlendMode=skia.BlendMode.kPlus)
            c.drawLine(ts[0], ts[1], hs[0], hs[1], pp)
            c.drawCircle(hs[0], hs[1], max(1.2 * SS, 2.2 * r), paint(col, 0.3 * fade, blur=max(1.0, 2.0 * r), blend=skia.BlendMode.kPlus))
            c.drawCircle(hs[0], hs[1], max(0.8 * SS, 0.85 * r), paint((255, 255, 255), fade, blend=skia.BlendMode.kPlus))
        elif kind == 'hub':
            h, Pn, (sx, sy), z, grow, rv, k, tt = d
            col = h['col']; R = h['R'] * grow
            r = FOC * R / z
            sh = skia.GradientShader.MakeRadial(skia.Point(sx, sy), r * 5.0, [c4(col, 0.30 * k), c4(col, 0.08 * k), c4(col, 0)], [0, 0.35, 1])
            c.drawCircle(sx, sy, r * 5.0, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=skia.BlendMode.kPlus))
            sh = skia.GradientShader.MakeRadial(skia.Point(sx - 0.22 * r, sy - 0.28 * r), r * 1.25,
                                                [c4((255, 255, 255), 0.97 * k), c4(mix(col, (255, 255, 255), 0.45), 0.92 * k),
                                                 c4(col, 0.75 * k), c4(col, 0.0)], [0, 0.3, 0.78, 1])
            c.drawCircle(sx, sy, r * 1.25, skia.Paint(AntiAlias=True, Shader=sh))
            # two slow orbital rings in tilted planes (the hub's synaptic field)
            for j, (rr, tilt, spd) in enumerate(((1.65, 1.15, 0.35), (2.1, -0.9, -0.25))):
                th = spd * tt + j * 1.3
                U = np.array([math.cos(th), 0, math.sin(th)])
                Vv = np.array([-math.sin(th) * math.sin(tilt), math.cos(tilt), math.cos(th) * math.sin(tilt)])
                M, zz = cam.plane_matrix(Pn, U, Vv)
                if zz <= 0.2: continue
                c.save(); c.concat(M)
                sweep = 300 * ease_out(max(rv, 0.0) if h['key'] != 'design' else 1.0)
                arc = skia.Path(); arc.addArc(skia.Rect.MakeLTRB(-rr * R, -rr * R, rr * R, rr * R), 20 + 40 * j, sweep)
                c.drawPath(arc, paint(mix(col, (255, 255, 255), 0.3), 0.42 * k, width=0.0045))
                c.restore()
        elif kind == 'label':
            h, Pn, rv, la = d
            U = 0.45 * np.array([1.0, 0, 0]) + 0.55 * cam.R[0]; U /= np.linalg.norm(U)
            Up = 0.45 * np.array([0, 1.0, 0]) + 0.55 * cam.R[1]; Up /= np.linalg.norm(Up)
            M, zz = cam.plane_matrix(Pn, U, -Up)
            if zz <= 0.2: return
            c.save(); c.concat(M)
            size = 0.080 if h['key'] == 'design' else 0.070
            f, g, xs, width, kk = text_blob(h['title'], TF400, size, 0.07, center=False)
            width *= kk
            x0 = h['R'] * 1.85 + 0.06
            base = 0.35 * size
            prog = sstep(0.3, 1.0, rv)
            lead = ease_out((rv - 0.15) / 0.5)
            c.drawLine(h['R'] * 1.25, 0, h['R'] * 1.25 + (x0 - 0.035 - h['R'] * 1.25) * lead, 0, paint(h['col'], 0.7 * la, width=0.0035))
            draw_glyphs(c, f, g, xs, kk, x0, base, paint(h['col'], 0.35 * la, blur=0.012 / kk))
            c.save()
            c.clipRect(skia.Rect.MakeLTRB(x0 - 0.05, -10, x0 + (width + 0.1) * prog, 10))
            draw_glyphs(c, f, g, xs, kk, x0, base, paint((238, 241, 252), la))
            c.restore()
            rule_w = width * ease_out((rv - 0.45) / 0.55)
            if rule_w > 0:
                c.drawLine(x0, base + 0.032, x0 + rule_w, base + 0.032, paint(h['col'], 0.85 * la, width=0.0035))
            c.restore()

    grow = sstep(9.45, 11.3, t)
    masked = grow < 1.0
    if masked:
        canvas.saveLayer(None, None)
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
    for phase in ('behind', 'front', 'label'):
        rng_bins = range(len(NBINS) - 1, -1, -1) if phase == 'behind' else range(len(NBINS))
        for bi in rng_bins:
            sel = []
            for it in layers[bi]:
                is_lab = it[1] == 'label'
                if phase == 'label' and is_lab: sel.append(it)
                elif phase == 'behind' and not is_lab and it[0] >= zf_: sel.append(it)
                elif phase == 'front' and not is_lab and it[0] < zf_: sel.append(it)
            flush(sel, NBINS[bi] * SS)
    if masked:
        (hx, hy), hz = cam.project(P[HUBS[0]['node']])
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
        if t < 34.86:
            done = skia.Path()
            for ci, cell in enumerate(cells):
                if cell['piece'] != piece: continue
                cen = cell['tri'].mean(0)
                stag = 0.55 * ((cen[0] - QUAD['L'][3][0]) / 9.4 + (cen[1] + 2.5) / 5.0) / 2
                k = s5((t - 33.0 - stag) / 1.3)
                if k <= 0: continue
                if k >= 1.0:
                    done.addPath(tri_path(cell['tri'], 1.0)); continue
                pnt = skia.Paint(AntiAlias=True, Shader=grad_shader(1.0)) if is_g else paint(WHITE, 1.0)
                c.drawPath(tri_path(cell['tri'], k), pnt)
            if not done.isEmpty():          # closed cells drawn as one path: no anti-aliasing seams
                done.setFillType(skia.PathFillType.kWinding)
                c.drawPath(done, skia.Paint(AntiAlias=True, Shader=grad_shader(1.0)) if is_g else paint(WHITE, 1.0))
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
    """neural nodes light up on the solid, detach (tethered for a moment) and migrate to the constellation."""
    if not PART or t < 36.0 or t > 41.5: return
    M = cam.logo_matrix()
    canvas.save(); canvas.concat(M)
    wake = s5((t - 36.05) / 0.7)
    for k_, p in enumerate(PART):
        u = clamp((t - p['t0']) / p['dur'])
        if u >= 1: continue
        e = s5(u)
        q = bez(p, e)
        rt = DOTS[p['d']]['r']
        r = lerp(0.045, rt, e)
        tint = p['tint']
        moving = math.sin(math.pi * u)
        # tether: the strand that held the node stretches and lets go
        if 0 < u < 0.45:
            ta = wake * (1 - u / 0.45) ** 1.5
            canvas.drawLine(p['a'][0], p['a'][1], q[0], q[1], paint(mix(tint, (255, 255, 255), 0.3), 0.7 * ta, width=0.014))
        for s_ in range(1, 6):
            uu = clamp(u - s_ * 0.025)
            qq = bez(p, s5(uu))
            canvas.drawCircle(qq[0], qq[1], r * (1 - s_ * 0.13), paint(tint, 0.10 * moving * wake * (1 - s_ / 6), blend=skia.BlendMode.kPlus))
        canvas.drawCircle(q[0], q[1], r * 2.4, paint(tint, (0.30 * moving + 0.25 * (1 - e)) * wake, blur=r, blend=skia.BlendMode.kPlus))
        core = mix(tint, logo_rgb(DOTS[p['d']]['color']), sstep(0.35, 1.0, u))
        canvas.drawCircle(q[0], q[1], r, paint(core, wake))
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
