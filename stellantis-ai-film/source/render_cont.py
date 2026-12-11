"""STELLANTIS AI | INTELLIGENCE AMPLIFIED -- procedural continuation renderer.

Renders film time [T_START, 45.0) (the part after the approved A1 footage):
  A1 last frame -> push into GLOBAL AI DESIGN HUB -> structured neural network with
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
ap.add_argument('--cues-out', default=None, help='write hub reveal / exchange cue times (JSON) for the score')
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

# ----------------------------------------------------------------- structured neural network
# A regular, softly curved lattice of neurons whose home positions tile the master AI logo,
# plus four labelled hubs joined pairwise by clear "highways" (bundles of parallel strands).
# During the journey the lattice floats on a gentle 3D wave and the highways arc above it; the
# camera travels along the highways from hub to hub. On the pullback the wave relaxes into the
# logo plane: the network itself becomes the logo.
def cross2(a, b): return a[0] * b[1] - a[1] * b[0]

def lattice_point(q, n, m, i, j):
    TL, TR, BR, BL = q
    a = TL + (TR - TL) * i / n; b = BL + (BR - BL) * i / n
    return a + (b - a) * j / m

NMG = {'L': (4, 9), 'G': (4, 3), 'R': (4, 6)}
HUBS = [
    dict(key='design', title='GLOBAL AI DESIGN HUB', col=(236, 78, 172), piece='L', ij=(2, 7), R=0.20, z=0.50),
    dict(key='supply', title='GLOBAL SUPPLY CHAIN HUB', col=(104, 196, 255), piece='L', ij=(2, 2), R=0.14, z=-0.20),
    dict(key='manufacturing', title='GLOBAL MANUFACTURING HUB', col=(160, 140, 255), piece='R', ij=(1, 5), R=0.14, z=0.30),
    dict(key='planning', title='GLOBAL PLANNING HUB', col=(112, 226, 214), piece='R', ij=(3, 1), R=0.14, z=-0.30),
]
# the other functional AI hubs (Stellantis AI Hub reference), placed on the lattice so that every
# global hub sits inside the one AI-logo structure; labels hug the outside of the A
SEC = [dict(key=f'sec{k}', title=tt, piece=pc, ij=ij, R=0.085) for k, (tt, pc, ij) in enumerate([
    ('GLOBAL PURCHASING HUB', 'L', (2, 0)),
    ('GLOBAL CX & AFTERMARKET HUB', 'L', (1, 4)),
    ('GLOBAL HR HUB', 'L', (3, 5)),
    ('GLOBAL PROD DEV & TECHNOLOGY HUB', 'L', (1, 9)),
    ('GLOBAL ICT HUB', 'G', (2, 0)),
    ('GLOBAL FINANCE HUB', 'G', (1, 1)),
    ('GLOBAL FINCO HUB', 'G', (3, 2)),
    ('GLOBAL CORP AFFAIRS & COMMS HUB', 'R', (2, 0)),
    ('GLOBAL QUALITY HUB', 'R', (1, 3)),
    ('GLOBAL GENERAL COUNSEL HUB', 'R', (3, 4)),
    ('GLOBAL AUDIT & COMPLIANCE HUB', 'R', (3, 6)),
])]

NLOC, NPIECES, NKIND, GRID = [], [], [], {}
def add_node(p, piece, kind=0):
    for i, q in enumerate(NLOC):
        if np.linalg.norm(q - p) < 0.05:
            NPIECES[i].add(piece); return i
    NLOC.append(np.array(p, float)); NPIECES.append({piece}); NKIND.append(kind)
    return len(NLOC) - 1
for piece in 'LGR':
    n, m = NMG[piece]
    for i in range(n + 1):
        for j in range(m + 1):
            GRID[(piece, i, j)] = add_node(lattice_point(QUAD[piece], n, m, i, j), piece)
for h in HUBS:
    h['node'] = GRID[(h['piece'],) + h['ij']]; NKIND[h['node']] = 2
    h['loc'] = NLOC[h['node']]
for h in HUBS + SEC:
    if h in SEC:
        h['node'] = GRID[(h['piece'],) + h['ij']]; NKIND[h['node']] = 3     # dormant hub until it is lit
    n_, _m = NMG[h['piece']]
    h['edge'] = GRID[(h['piece'], 0 if h['piece'] == 'L' else n_, h['ij'][1])]   # outer edge of the A on its row
    h['side'] = -1 if h['piece'] == 'L' else 1
NLOC = np.array(NLOC); NN = len(NLOC)

edges_set, cells = set(), []
for piece in 'LGR':
    n, m = NMG[piece]
    for i in range(n + 1):
        for j in range(m + 1):
            a = GRID[(piece, i, j)]
            if i < n: edges_set.add(tuple(sorted((a, GRID[(piece, i + 1, j)]))))
            if j < m: edges_set.add(tuple(sorted((a, GRID[(piece, i, j + 1)]))))
            if i < n and j < m:
                ids = [GRID[(piece, i, j)], GRID[(piece, i + 1, j)], GRID[(piece, i + 1, j + 1)], GRID[(piece, i, j + 1)]]
                cells.append({'piece': piece, 'tri': NLOC[ids].copy(), 'ids': ids})
edges = sorted(edges_set)
NB_EDGE = len(edges)
# short bridges G -> R across the gap (dissolve as the logo resolves)
nG, mG = NMG['G']; nR, mR = NMG['R']
for i in range(nG + 1):
    g = GRID[('G', i, mG)]
    r = min((GRID[('R', ii, 0)] for ii in range(nR + 1)), key=lambda r: np.linalg.norm(NLOC[r] - NLOC[g]))
    edges.append(tuple(sorted((g, r))))
EA = np.array([e[0] for e in edges]); EB = np.array([e[1] for e in edges])
IS_BRIDGE = np.arange(len(edges)) >= NB_EDGE
NE = len(edges)
adj = [[] for _ in range(NN)]
for ei, (a, b) in enumerate(edges):
    adj[a].append((b, ei)); adj[b].append((a, ei))

rng = np.random.default_rng(11)
X, Y = NLOC[:, 0], NLOC[:, 1]
Z = 0.70 * np.sin(0.5 * X + 0.9) * np.cos(0.4 * Y - 0.3) + 0.30 * np.sin(1.0 * Y + 0.45 * X + 1.7)
GC_LOC = lattice_point(QUAD['G'], 1, 1, 0.6, 0.5)
Z += -0.5 * np.exp(-np.sum((NLOC - GC_LOC) ** 2, 1) / 1.3 ** 2)
for h in HUBS:
    Z += (h['z'] - Z[h['node']]) * np.exp(-np.sum((NLOC - h['loc']) ** 2, 1) / 1.0 ** 2)
OFF = np.stack([np.zeros(NN), np.zeros(NN), Z], 1)
P_LOGO = np.stack([X, -Y, np.zeros(NN)], 1)
PHASE = rng.uniform(0, 2 * np.pi, NN)
NODE_R = np.full(NN, 0.020)
NODE_COL = [(168, 182, 255)] * NN
for h in HUBS: NODE_COL[h['node']] = h['col']
BOW = np.zeros((NE, 3))
for ei in range(NE):
    d = P_LOGO[EB[ei]] - P_LOGO[EA[ei]]; L_ = np.linalg.norm(d)
    side = np.array([-d[1], d[0], 0]) / max(L_, 1e-6)
    BOW[ei] = side * 0.05 * L_ * (1 if (EA[ei] + EB[ei]) % 2 else -1) + np.array([0, 0, 0.06 * L_])
E_PHASE = rng.uniform(0, 2 * np.pi, NE)
E_COL = np.array([(140, 162, 236)] * NE, float)

def settle_of(t):
    return s5((t - 29.0) / 2.9)

def node_positions(t):
    s = settle_of(t)
    P = P_LOGO + OFF * (1 - s)
    P[:, 2] += 0.035 * np.sin(0.8 * t + PHASE) * (1 - s)
    return P, s

NSEG = 8
_U = np.linspace(0, 1, NSEG + 1)[:, None]
def edge_curves(P, t, s):
    A, B = P[EA], P[EB]
    und = np.sin(0.9 * t + E_PHASE)[:, None] * np.array([0, 0, 0.02])
    C = (A + B) / 2 + (BOW + und) * (1 - s)
    u = _U[None]
    return (1 - u) ** 2 * A[:, None] + 2 * u * (1 - u) * C[:, None] + u ** 2 * B[:, None]

# ---- highways: every pair of hubs, a bundle of five parallel strands arcing above the lattice
HWY_PAIRS = [(0, 1), (1, 2), (2, 3), (0, 2), (1, 3), (0, 3)]
HWY_LIFT = {(0, 1): 0.65, (1, 2): 0.70, (2, 3): 0.55, (0, 2): 0.45, (1, 3): 0.75, (0, 3): 0.95}
NSTR, HSEG = 5, 28
_HU = np.linspace(0, 1, HSEG + 1)
def hwy_index(a, b):
    for k, (x, y) in enumerate(HWY_PAIRS):
        if (x, y) == (a, b): return k, 1
        if (x, y) == (b, a): return k, -1
    raise KeyError((a, b))

def hwy_centre(P, k, s, u=_HU):
    a, b = HWY_PAIRS[k]
    A, B = P[HUBS[a]['node']], P[HUBS[b]['node']]
    C = (A + B) / 2 + np.array([0, 0, HWY_LIFT[(a, b)]]) * (1 - s)
    u = np.asarray(u)[:, None]
    return (1 - u) ** 2 * A + 2 * u * (1 - u) * C + u ** 2 * B, A, B, C

def hwy_strands(P, t, s):
    """6 x NSTR x (HSEG+1) x 3 world points."""
    out = np.zeros((len(HWY_PAIRS), NSTR, HSEG + 1, 3))
    for k in range(len(HWY_PAIRS)):
        c, A, B, C = hwy_centre(P, k, s)
        tan = np.gradient(c, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
        n1 = np.cross(tan, [0, 0, 1.0]); n1 /= np.maximum(np.linalg.norm(n1, axis=1, keepdims=True), 1e-6)
        n2 = np.cross(n1, tan)
        r = (0.012 + 0.07 * np.sin(np.pi * _HU) ** 0.8) * (1 - 0.6 * s)
        for j in range(NSTR):
            ph = 2 * np.pi * j / NSTR + 1.4 * _HU + 0.15 * t
            out[k, j] = c + (r * np.cos(ph))[:, None] * n1 + (r * np.sin(ph))[:, None] * n2
    return out

# ---- journey timeline: hold at a hub, travel along a highway to the next
ROUTE = [  # (hub, arrive, depart)
    (0, 12.4, 13.9), (2, 16.5, 18.6), (3, 19.9, 22.0), (1, 24.2, 26.0)]
for hi, (h, ta, td) in enumerate(ROUTE):
    HUBS[h]['reveal'] = 11.9 if h == 0 else ta + 0.15
    HUBS[h]['leave'] = td + 0.45 if hi + 1 < len(ROUTE) else 28.0
WIDE_ON, WIDE_OFF = (26.7, 27.5), (29.0, 29.6)       # all-hub ecosystem shot: labels return
# spotlights: as the network settles into the AI mark, each hub is lit in turn (route order),
# named on the outer side of the A, and all four hold lit until the surface closes from them
SPOT_ORDER = [0, 2, 3, 1]                           # design, manufacturing, planning, supply
SPOT_T = {hi: 29.85 + 0.25 * k for k, hi in enumerate(SPOT_ORDER)}
SPOT_OFF = (33.0, 34.0)                             # pools pour into the closing surface
SPOT_LABEL_OFF = (33.2, 33.75)
SPOT_RW = 1.05                                      # pool radius (logo units, ~1.5 lattice cells)
SPOT_SIDE = {0: -1, 1: -1, 2: 1, 3: 1}              # labels outside the A: left leg left, right leg right
def spot_of(hi, t):
    return s5((t - SPOT_T[hi]) / 0.55) * (1.0 - s5((t - SPOT_OFF[0]) / (SPOT_OFF[1] - SPOT_OFF[0])))

# pulses: (t0, kind, ref, direction, speed, colour, size)
PULSES = []
for k, (a, b) in enumerate(HWY_PAIRS):
    for direction in (1, -1):                        # steady exchange both ways on every highway
        t = T_START + rng.uniform(0.3, 1.6)
        while t < 31.0:
            col = HUBS[a]['col'] if direction == 1 else HUBS[b]['col']
            PULSES.append((t, 'hwy', (k, int(rng.integers(NSTR))), direction, 2.2, col, 0.9))
            t += rng.uniform(1.0, 1.8)
for i in range(len(ROUTE) - 1):                       # data streams ahead of the travelling camera
    h0, _, td = ROUTE[i]; h1 = ROUTE[i + 1][0]
    k, d = hwy_index(h0, h1)
    for j, dt in enumerate((-0.25, 0.15, 0.55, 0.95)):
        PULSES.append((td + dt, 'hwy', (k, (2 * j) % NSTR), d, 3.0, HUBS[h0]['col'], 1.1))
# co-dependence: three ripples of exchange in the wide shot. A hub that receives passes it on.
ARRIVALS = [[] for _ in HUBS]
EMITS = []
def _hwy_len(k):
    c, *_ = hwy_centre(P_LOGO + OFF, k, 0.0, np.linspace(0, 1, 64))
    return float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum())
HWY_LEN = [_hwy_len(k) for k in range(len(HWY_PAIRS))]
CAS_SPEED = 3.2
for start_t, origin in ((26.75, 0), (27.75, 1), (28.65, 3)):
    emitted = {origin}
    queue = [(start_t, origin, None)]
    while queue:
        queue.sort(); te, h, sender = queue.pop(0)
        EMITS.append((te, h))
        for o in range(len(HUBS)):
            if o == h or o == sender: continue
            k, d = hwy_index(h, o)
            PULSES.append((te, 'hwy', (k, (o + h) % NSTR), d, CAS_SPEED, HUBS[h]['col'], 1.25))
            ta = te + HWY_LEN[k] / CAS_SPEED
            ARRIVALS[o].append(ta)
            if o not in emitted:
                emitted.add(o); queue.append((ta + 0.08, o, h))
for _ in range(220):                                 # faint ambient activity on the lattice
    t = rng.uniform(T_START, 31.0)
    u = int(rng.integers(NN)); path = [u]; eids = []
    for _s in range(int(rng.integers(3, 6))):
        nxt = [(v, e) for v, e in adj[u] if v not in path]
        if not nxt: break
        v, e = nxt[int(rng.integers(len(nxt)))]
        path.append(v); eids.append(e); u = v
    if len(eids) >= 2:
        PULSES.append((t, 'walk', (path, eids), 1, 1.2, (150, 175, 255), 0.5))
def _bfs(src):
    prev = {src: None}; q = [src]
    while q:
        u = q.pop(0)
        for v, e in adj[u]:
            if v not in prev: prev[v] = (u, e); q.append(v)
    return prev
_BFS = {hi: _bfs(h['node']) for hi, h in enumerate(HUBS)}
def _path(hi, tgt):
    prev = _BFS[hi]; nodes, eids = [tgt], []
    while prev[nodes[-1]] is not None:
        u, e = prev[nodes[-1]]; nodes.append(u); eids.append(e)
    return nodes[::-1], eids[::-1]
_raw = []
for k, sh in enumerate(SEC):
    best = min(range(len(HUBS)), key=lambda hi: SPOT_T[hi] + 0.1 * len(_path(hi, sh['node'])[1]))
    _raw.append((SPOT_T[best] + 0.1 * len(_path(best, sh['node'])[1]), k, best))
SEC_T = {}
for rank, (_, k, best) in enumerate(sorted(_raw)):
    sh = SEC[k]; sh['src'] = best
    sh['col'] = tuple(int(v) for v in mix((196, 206, 255), HUBS[best]['col'], 0.35))
    SEC_T[k] = 30.55 + 0.065 * rank
    nodes, eids = _path(best, sh['node'])
    plen = float(sum(np.linalg.norm(P_LOGO[EA[e]] - P_LOGO[EB[e]]) for e in eids))
    t0 = max(SPOT_T[best] + 0.05, SEC_T[k] - 0.55)
    PULSES.append((t0, 'walk', (nodes, eids), 1, plen / max(SEC_T[k] - t0, 0.15), HUBS[best]['col'], 1.0))
def sec_spot_of(k, t):
    return s5((t - SEC_T[k]) / 0.45) * (1.0 - s5((t - SPOT_OFF[0]) / (SPOT_OFF[1] - SPOT_OFF[0])))
ALLCOL = [h['col'] for h in HUBS] + [sh['col'] for sh in SEC]
SEC_NODE = {sh['node']: k for k, sh in enumerate(SEC)}
# spotlight geometry: node-to-hub distances (logo units) and the hub-out closing order of the cells
_HLOC = np.array([NLOC[h['node']] for h in HUBS])
SPOT_DD = np.linalg.norm(NLOC[:, None, :] - _HLOC[None], axis=2)
SPOT_SC = 0.64                                      # spotlight labels: fifteen names must fit around the A
SEC_SC = 0.50
SEC_RW = 0.6
_SLOC = np.array([NLOC[sh['node']] for sh in SEC])
SEC_DD = np.linalg.norm(NLOC[:, None, :] - _SLOC[None], axis=2)
_cd = np.array([np.linalg.norm(np.vstack([_HLOC, _SLOC]) - c_['tri'].mean(0), axis=1).min() for c_ in cells])
CELL_STAG = (_cd - _cd.min()) / max(_cd.max() - _cd.min(), 1e-6)
print(f'structured network: {NN} nodes, {NE} strands, {len(HWY_PAIRS)} highways, {len(cells)} cells, '
      f'{len(EMITS)} cascade emissions', file=sys.stderr)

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
DES = HW[HUBS[0]['node']]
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

def up_of(t):
    """y-up for the frontal shots, sheet-normal (z) up while travelling over the network."""
    w = sstep(10.7, 12.4, t) * (1 - sstep(26.0, 30.2, t))
    u = np.array([0.0, 1.0 - w, w]); return u / np.linalg.norm(u)

HOLD_R, HOLD_Z = 2.5, 1.5
def _behind_angle(d):
    return math.atan2(-d[1], -d[0])
def _hold_pose(hub, ang, t, aim=1.0):
    pos = hub + np.array([math.cos(ang) * HOLD_R, math.sin(ang) * HOLD_R, HOLD_Z])
    f = hub - pos; up = up_of(t)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    # shift the aim right in proportion to the label length so long names stay in frame
    k = min(range(len(HUBS)), key=lambda j: np.linalg.norm(HW[HUBS[j]['node']] - hub))
    return pos, hub + r * aim * max(0.62, 0.78 + 0.13 * (len(HUBS[k]['title']) - 20))

# dense waypoint track: (t, pos, target)
TRACK = []
def _push(t, p, g): TRACK.append((t, np.array(p, float), np.array(g, float)))
# 1) handoff from A1: push into the Design hub (principal-point offset keeps it on the plate's cluster)
OPEN_KEYS = [(T_START, DES + V(0.42, 0.06, 4.6), DES, (601, -6)), (10.6, DES + V(0.30, -0.06, 3.2), DES + V(0.05, 0, 0), (180, -2))]
_push(*OPEN_KEYS[0][:3]); _push(*OPEN_KEYS[1][:3])
hub_w = lambda h: HW[HUBS[h]['node']]
# angles: arrive behind the incoming direction, leave behind the outgoing one
legs = []
for i in range(len(ROUTE) - 1):
    h0, h1 = ROUTE[i][0], ROUTE[i + 1][0]
    k, d = hwy_index(h0, h1)
    uu = np.linspace(0, 1, 400) if d == 1 else np.linspace(1, 0, 400)
    c, *_ = hwy_centre(HW, k, 0.0, uu)
    legs.append((h0, h1, c))
for i, (h, ta, td) in enumerate(ROUTE):
    hub = hub_w(h)
    if i + 1 < len(ROUTE):
        c_out = legs[i][2]; a_out = _behind_angle(c_out[40] - c_out[0])
    if i > 0:
        c_in = legs[i - 1][2]; a_in = _behind_angle(c_in[-1] - c_in[-40])
    else:
        a_in = a_out - 0.45
    if i + 1 == len(ROUTE):
        a_out = -math.pi / 2 + 0.15          # end facing the way the ecosystem shot looks
    da = (a_out - a_in + math.pi) % (2 * math.pi) - math.pi
    part = 1.0 if i + 1 == len(ROUTE) else 0.72   # the rest of the turn happens on the way out
    a_leave = a_in + da * part
    for tt in np.arange(ta, td + 1e-6, 0.1):
        q = sstep(ta, td, tt)
        aim = 1.0 if i + 1 == len(ROUTE) else 1.0 - 0.6 * sstep(td - 0.7, td, tt)   # aim eases back as the label leaves
        _push(tt, *_hold_pose(hub, a_in + da * part * q, tt, aim))
    if i + 1 < len(ROUTE):
        h1 = ROUTE[i + 1][0]; tb = ROUTE[i + 1][1]
        c = legs[i][2]
        seg = np.linalg.norm(np.diff(c, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
        hub1 = hub_w(h1)
        dist_end = np.linalg.norm((c - hub1)[:, :2], axis=1)
        thr = min(HOLD_R * 0.95, 0.55 * np.linalg.norm((hub1 - hub)[:2]))
        u_end = max(int(np.nonzero(dist_end > thr)[0].max()), 60)
        u_beg = 12
        a_in_next = _behind_angle(c[-1] - c[-40])
        p_dep, g_dep = _hold_pose(hub, a_leave, td, 0.4)
        p_arr, g_arr = _hold_pose(hub1, a_in_next, tb)
        for tau in np.linspace(0, 1, 40)[1:-1]:
            frac = s5(tau)
            target_len = cum[u_beg] + frac * (cum[u_end] - cum[u_beg])
            ui = int(np.clip(np.searchsorted(cum, target_len), 0, len(c) - 1))
            n1 = np.cross(c[min(ui + 1, len(c) - 1)] - c[max(ui - 1, 0)], [0, 0, 1.0]); n1 /= max(np.linalg.norm(n1), 1e-6)
            p_on = c[ui] + np.array([0, 0, 0.62]) + n1 * 0.22
            look = 0.5 * c[min(ui + 70, len(c) - 1)] + 0.5 * hub1
            w0 = 1 - sstep(0.0, 0.32, tau); w1 = sstep(0.68, 1.0, tau)
            p = p_on * (1 - w0 - w1) + p_dep * w0 + p_arr * w1
            g = look * (1 - w0 - w1) + g_dep * w0 + g_arr * w1
            _push(td + tau * (tb - td), p, g)
# 2) the ecosystem: pull back to see all four hubs and their connections, then the logo frontal
CENT = np.mean([hub_w(h) for h in range(4)], axis=0) * np.array([1, 1, 0])
W1 = (CENT + V(0.9, -6.6, 11.6), CENT + V(1.75, 0.3, 0))
W2 = (CENT + V(1.0, -5.1, 12.9), CENT + V(1.6, 0.2, 0))
FR = (FRONT_T + V(0, 0, FRONT_D), FRONT_T)
p_last, g_last = TRACK[-1][1], TRACK[-1][2]; t_last = TRACK[-1][0]
for tt in np.arange(t_last + 0.1, 27.8, 0.1):
    q = s5((tt - t_last) / (27.8 - t_last))
    _push(tt, lerp(p_last, W1[0], q), lerp(g_last, W1[1], q))
for tt in np.arange(27.8, 29.2, 0.1):
    q = (tt - 27.8) / 1.4
    _push(tt, lerp(W1[0], W2[0], q), lerp(W1[1], W2[1], q))
ALLV = (FRONT_T + V(0, 0, FRONT_D * 1.38), FRONT_T)   # every hub named around the AI mark
for tt in np.arange(29.2, 31.41, 0.1):
    q = clamp((tt - 29.2) / 2.2); q = 0.5 * (ease_in(q) * 0.5 + s5(q) * 1.5)
    qa = s5((tt - 29.2) / 1.4)                      # aim centres first, so every spotlit label has room
    cen_shift = (ALLV[1] - W2[1]) * (qa - q)
    _push(tt, lerp(W2[0], ALLV[0], q) + cen_shift, lerp(W2[1], ALLV[1], q) + cen_shift)
for tt in np.arange(31.5, 33.11, 0.1):              # slow drift in while the names are read
    _push(tt, FRONT_T + V(0, 0, FRONT_D * lerp(1.38, 1.34, (tt - 31.4) / 1.7)), FRONT_T)
for tt in np.arange(33.2, 34.71, 0.1):              # push in as the surface closes from the hubs
    _push(tt, FRONT_T + V(0, 0, FRONT_D * lerp(1.34, 1.0, s5((tt - 33.1) / 1.6))), FRONT_T)
_push(36.0, FRONT_T + V(0, 0, FRONT_D * 1.02), FRONT_T)

# resample to a fine grid and smooth (Gaussian, 0.3 s) everywhere except the A1 handoff
TT = np.array([w[0] for w in TRACK]); order = np.argsort(TT, kind='stable')
TT = TT[order]; PP = np.array([TRACK[i][1] for i in order]); GG = np.array([TRACK[i][2] for i in order])
FT = np.arange(T_START, 36.0 + 1e-6, 1 / 96)
def _interp(arr, ts):
    out = np.zeros((len(ts), 3))
    for k in range(3): out[:, k] = np.interp(ts, TT, arr[:, k])
    return out
RP, RG = _interp(PP, FT), _interp(GG, FT)
def _herm_open(t):
    (t0, p0, g0, o0), (t1, p1, g1, o1) = OPEN_KEYS
    h = s5((t - t0) / (t1 - t0))
    return p0 + (p1 - p0) * h, g0 + (g1 - g0) * h
for i, t in enumerate(FT):
    if t <= 10.6: RP[i], RG[i] = _herm_open(t)
SIG = 0.40 * 96
SP = ndimage.gaussian_filter1d(RP, SIG, axis=0, mode='nearest')
SG = ndimage.gaussian_filter1d(RG, SIG, axis=0, mode='nearest')
wsm = np.array([sstep(10.2, 11.2, t) for t in FT])[:, None]
CP = RP * (1 - wsm) + SP * wsm
CG = RG * (1 - wsm) + SG * wsm

def camera(t):
    if t <= 36.0:
        x = (t - T_START) * 96; i = int(np.clip(math.floor(x), 0, len(FT) - 2)); f = clamp(x - i)
        pos = CP[i] * (1 - f) + CP[i + 1] * f
        tgt = CG[i] * (1 - f) + CG[i + 1] * f
        if t < 10.6:
            hh = s5((t - T_START) / (10.6 - T_START))   # quintic: zero velocity and acceleration at the A1 handoff
            off = np.array(OPEN_KEYS[0][3], float) * (1 - hh) + np.array(OPEN_KEYS[1][3], float) * hh
        else:
            uu = clamp((t - 10.6) / (12.4 - 10.6)); hh = uu * uu * (3 - 2 * uu)
            off = np.array(OPEN_KEYS[1][3], float) * (1 - hh)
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
        r = np.cross(f, up_of(t)); r /= np.linalg.norm(r)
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
    for hi, h in enumerate(HUBS):                   # spotlight pools falling on the lattice
        sp_ = spot_of(hi, t) * net_in
        if sp_ <= 0.003: continue
        M, zz = cam.plane_matrix(P[h['node']], V(1, 0, 0), V(0, 1, 0))
        if zz <= 0.2: continue
        canvas.save(); canvas.concat(M)
        rr = SPOT_RW * 1.35
        sh = skia.GradientShader.MakeRadial(skia.Point(0, 0), rr, [c4(mix(h['col'], (255, 255, 255), 0.35), 0.16 * sp_),
                                            c4(h['col'], 0.075 * sp_), c4(h['col'], 0.02 * sp_), c4(h['col'], 0)], [0, 0.3, 0.7, 1])
        canvas.drawCircle(0, 0, rr, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=skia.BlendMode.kPlus))
        canvas.restore()
    for k_, sh_ in enumerate(SEC):                  # smaller pools on the secondary hubs
        sp_ = sec_spot_of(k_, t) * net_in
        if sp_ <= 0.003: continue
        M, zz = cam.plane_matrix(P[sh_['node']], V(1, 0, 0), V(0, 1, 0))
        if zz <= 0.2: continue
        canvas.save(); canvas.concat(M)
        rr = SEC_RW * 1.35
        sh = skia.GradientShader.MakeRadial(skia.Point(0, 0), rr, [c4(mix(sh_['col'], (255, 255, 255), 0.35), 0.11 * sp_),
                                            c4(sh_['col'], 0.05 * sp_), c4(sh_['col'], 0)], [0, 0.4, 1])
        canvas.drawCircle(0, 0, rr, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=skia.BlendMode.kPlus))
        canvas.restore()

    layers = [[] for _ in NBINS]
    zf = None
    if t < 31.0:
        _, T_, _ = camera(t)
        zf = float(np.linalg.norm(T_ - cam.C))
    dof_k = 1.0 - sstep(25.8, 27.6, t)
    dfa = 1.0 - sstep(25.8, 27.6, t)
    depth_fade = lambda z: math.exp(-max(0.0, z - 4.5) / 10.0 * dfa)
    near_fade = lambda z: sstep(0.14, 0.55, z)

    if net_in > 0 and net_vis > 0 and t < 37.5:
        Cv = edge_curves(P, t, s)
        S, Zc = cam.project(Cv.reshape(-1, 3))
        S = S.reshape(NE, NSEG + 1, 2); Zc = Zc.reshape(NE, NSEG + 1)
        zmin = Zc.min(1); zm = Zc.mean(1)
        plane_boost = 0.25 * sstep(30.0, 32.0, t)
        spots = np.array([spot_of(hi, t) for hi in range(len(HUBS))])
        sspots = np.array([sec_spot_of(k_, t) for k_ in range(len(SEC))])
        if spots.max() > 0 or sspots.max() > 0:
            NB = np.hstack([spots[None] * np.exp(-(SPOT_DD / SPOT_RW) ** 2),          # node x hub illumination
                            0.7 * sspots[None] * np.exp(-(SEC_DD / SEC_RW) ** 2)])
            nboost = NB.sum(1); ndom = NB.argmax(1)
        else:
            nboost = np.zeros(NN); ndom = np.zeros(NN, int)
        spot_any = float(max(spots.max(), sspots.max()))
        def lit_col(base, b, hi):
            return mix(base, ALLCOL[hi], 0.55 * min(b, 1.0)) if b > 0.01 else base
        for ei in range(NE):
            if zmin[ei] < 0.14: continue
            z = zm[ei]
            w = FOC * 0.0055 / z
            al = net_in * net_vis * (0.30 + plane_boost * 1.6) * near_fade(zmin[ei]) * depth_fade(z)
            if IS_BRIDGE[ei]: al *= 1.0 - sstep(29.8, 31.8, t)
            eb = 0.5 * (nboost[EA[ei]] + nboost[EB[ei]])
            if spot_any > 0:                         # lit inside a pool, gently dimmed outside
                al *= (1.0 + 1.7 * eb) * (1.0 - 0.32 * spot_any * (1.0 - min(eb, 1.0)))
            if al <= 0.004: continue
            if w < 0.9 * SS: al *= w / (0.9 * SS); w = 0.9 * SS
            sig = coc_sigma(z, zf) * dof_k
            ecol = lit_col(E_COL[ei], eb, ndom[EA[ei]] if nboost[EA[ei]] >= nboost[EB[ei]] else ndom[EB[ei]])
            layers[bin_of(sig)].append((z, 'fil', (S[ei], w, ecol, al)))
        # highways between every pair of hubs
        HS = hwy_strands(P, t, s)
        hw_fade = net_in * (1.0 - sstep(29.8, 31.6, t))
        hw_a = hw_fade * (0.62 + 0.3 * sstep(*WIDE_ON, t))
        if hw_a > 0:
            for k, (ha, hb) in enumerate(HWY_PAIRS):
                for j in range(NSTR):
                    Sp, Zp = cam.project(HS[k, j])
                    ca, cb = HUBS[ha]['col'], HUBS[hb]['col']
                    if Zp.min() > 0.6:
                        z = Zp.mean()
                        w = max(0.8 * SS, FOC * 0.005 / z)
                        sig = coc_sigma(z, zf) * dof_k
                        layers[bin_of(sig)].append((z, 'thread', (Sp, w, ca, cb, hw_a * depth_fade(z))))
                        continue
                    for i_ in range(HSEG):          # camera is among the strands: draw per segment
                        z0, z1 = Zp[i_], Zp[i_ + 1]
                        if min(z0, z1) < 0.15: continue
                        z = 0.5 * (z0 + z1)
                        al = hw_a * near_fade(min(z0, z1)) * depth_fade(z)
                        if al < 0.004: continue
                        w = max(0.8 * SS, FOC * 0.005 / z)
                        sig = coc_sigma(z, zf) * dof_k
                        layers[bin_of(sig)].append((z, 'seg', (Sp[i_], Sp[i_ + 1], w, mix(ca, cb, (i_ + 0.5) / HSEG), al)))
        # nodes
        Sn, Zn = cam.project(P)
        for ni in range(NN):
            if NKIND[ni] == 2: continue
            z = Zn[ni]
            if z <= 0.14: continue
            b = nboost[ni]
            r = FOC * NODE_R[ni] / z * (1.0 + 0.6 * min(b, 1.0))
            if NKIND[ni] == 3:                       # a dormant hub: a slightly larger ringed node until lit
                ks = SEC_NODE[ni]; r *= 1.6
                if sspots[ks] > 0.98: continue
            al = net_in * net_vis * near_fade(z) * depth_fade(z) * (0.85 if NKIND[ni] == 0 else 1.0)
            if spot_any > 0: al *= (1.0 + 1.2 * b) * (1.0 - 0.32 * spot_any * (1.0 - min(b, 1.0)))
            sig = coc_sigma(z, zf) * dof_k
            if NKIND[ni] == 3: al *= 1.0 - sspots[SEC_NODE[ni]]
            layers[bin_of(sig)].append((z, 'node', (Sn[ni], max(r, 0.9 * SS), lit_col(NODE_COL[ni], b, ndom[ni]), min(al, 1.0), NKIND[ni] in (1, 3))))
        # pulses
        pf = net_in * (1 - sstep(31.8, 33.2, t))
        if pf > 0:
            for (t0, kind, ref, direction, speed, col, size) in PULSES:
                if t < t0: continue
                if kind == 'hwy':
                    if hw_fade <= 0: continue
                    k, j = ref; pts = HS[k, j]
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
                if kind == 'hwy': fade *= hw_fade
                sig = coc_sigma(hz, zf) * dof_k
                layers[bin_of(sig)].append((hz - 0.01, 'pulse', (hs, ts, FOC * 0.010 * size / hz, col, fade)))
        # hubs: luminous intelligence centres + environmental labels
        hub_fade = 1.0 - sstep(33.2, 34.3, t)
        for hi, h in enumerate(HUBS):
            rv = hub_state(h, t)
            grow = lerp(0.2, 1.0, s5((t - 10.3) / 1.5)) if h['key'] == 'design' else lerp(0.35, 1.0, s5((t - h['reveal'] + 1.8) / 1.8))
            grow *= 1.0 + 0.45 * spots[hi]
            Pn = P[h['node']]
            (sx, sy), z = cam.project(Pn)
            if z <= 0.2: continue
            sig = coc_sigma(z, zf) * dof_k
            k = hub_fade * net_in * near_fade(z) * depth_fade(z)
            layers[bin_of(sig)].append((z, 'hub', (h, Pn, (sx, sy), z, grow, rv, k, t)))
            near = sstep(0.3, 1.0, rv) * (1 - sstep(h['leave'] - 0.8, h['leave'], t))
            wide = sstep(*WIDE_ON, t) * (1 - sstep(*WIDE_OFF, t))
            la = max(near, wide) * k
            if la > 0.003:
                cap_px = FOC * 0.055 * max(1.0, z / 3.2) ** 0.9 / z
                la *= sstep(6.0 * SS, 14.0 * SS, cap_px)
                layers[bin_of(sig)].append((z - 0.03, 'label', (h, Pn, rv, la)))
            rs = clamp((t - SPOT_T[hi]) / 1.1)
            ls = sstep(0.05, 0.4, rs) * (1.0 - sstep(*SPOT_LABEL_OFF, t)) * k
            if ls > 0.003:
                layers[bin_of(sig)].append((z - 0.03, 'spotlabel', (h, Pn, rs, ls, h['side'], SPOT_SC, h['R'] * grow, P[h['edge']])))
        for k_, sh_ in enumerate(SEC):               # the other global hubs, lit by the spreading light
            sp_ = sspots[k_]
            if sp_ <= 0.003: continue
            Pn = P[sh_['node']]
            (sx, sy), z = cam.project(Pn)
            if z <= 0.2: continue
            sig = coc_sigma(z, zf) * dof_k
            k = sp_ * hub_fade * net_in * near_fade(z) * depth_fade(z)
            layers[bin_of(sig)].append((z, 'hub2', (sh_, (sx, sy), FOC * sh_['R'] * (0.55 + 0.45 * sp_) / z, k, t - SEC_T[k_])))
            rs = clamp((t - SEC_T[k_]) / 0.9)
            ls = sstep(0.05, 0.4, rs) * (1.0 - sstep(*SPOT_LABEL_OFF, t)) * hub_fade * net_in
            if ls > 0.003:
                layers[bin_of(sig)].append((z - 0.03, 'spotlabel', (sh_, Pn, rs, ls, sh_['side'], SEC_SC, sh_['R'], P[sh_['edge']])))

    def draw_item(c, kind, d):
        if kind == 'fil':
            pts, w, col, al = d
            p = skia.Path(); p.moveTo(*pts[0])
            for q in pts[1:]: p.lineTo(*q)
            if w > 1.6 * SS:
                c.drawPath(p, paint(col, 0.10 * al, width=w * 3.2, blur=w))
            c.drawPath(p, paint(mix(col, (255, 255, 255), 0.25), al, width=w))
        elif kind == 'seg':
            a, b, w, col, al = d
            c.drawLine(a[0], a[1], b[0], b[1], paint(col, al, width=w, blend=skia.BlendMode.kPlus))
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
        elif kind == 'hub2':
            sh_, (sx, sy), r, k, q = d
            col = sh_['col']
            if 0 <= q < 0.9:
                e = q / 0.9
                c.drawCircle(sx, sy, r * (1.3 + 3.0 * e), paint(mix(col, (255, 255, 255), 0.4), 0.5 * (1 - e) ** 1.5 * k, width=max(1.0 * SS, r * 0.07)))
            fk = k * (1 + 0.7 * math.exp(-max(q, 0) / 0.3))
            sh = skia.GradientShader.MakeRadial(skia.Point(sx, sy), r * 4.5, [c4(col, 0.28 * fk), c4(col, 0.07 * fk), c4(col, 0)], [0, 0.35, 1])
            c.drawCircle(sx, sy, r * 4.5, skia.Paint(AntiAlias=True, Shader=sh, BlendMode=skia.BlendMode.kPlus))
            sh = skia.GradientShader.MakeRadial(skia.Point(sx - 0.22 * r, sy - 0.28 * r), r * 1.25,
                                                [c4((255, 255, 255), 0.95 * fk), c4(mix(col, (255, 255, 255), 0.45), 0.9 * fk),
                                                 c4(col, 0.7 * fk), c4(col, 0.0)], [0, 0.3, 0.78, 1])
            c.drawCircle(sx, sy, r * 1.25, skia.Paint(AntiAlias=True, Shader=sh))
        elif kind == 'hub':
            h, Pn, (sx, sy), z, grow, rv, k, tt = d
            col = h['col']; R = h['R'] * grow
            r = FOC * R / z
            hi = HUBS.index(h)
            for ta in ARRIVALS[hi] + [SPOT_T[hi]]:
                q = tt - ta
                if 0 <= q < 0.9:
                    e = q / 0.9
                    c.drawCircle(sx, sy, r * (1.3 + 2.6 * e), paint(mix(col, (255, 255, 255), 0.4), 0.55 * (1 - e) ** 1.5 * k,
                                                                width=max(1.0 * SS, r * 0.06)))
            fl = sum(math.exp(-(tt - ta) / 0.3) for ta in ARRIVALS[hi] + [SPOT_T[hi]] if 0 <= tt - ta < 1.5)
            k = k * (1 + 0.6 * min(fl, 1.5))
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
        elif kind in ('label', 'spotlabel'):
            anchor = None
            if kind == 'label':
                h, Pn, rv, la = d; side, smul, Rh = 1, 1.0, h['R']
            else:
                h, Pn, rv, la, side, smul, Rh, anchor = d
            M, zz = cam.plane_matrix(Pn, cam.R[0], -cam.R[1])
            if zz <= 0.2: return
            c.save(); c.concat(M)
            sc = max(1.0, zz / 3.2) ** 0.9
            size = (0.080 if h['key'] == 'design' else 0.070) * sc * smul
            f, g, xs, width, kk = text_blob(h['title'], TF400, size, 0.07, center=False)
            width *= kk
            x0 = Rh * 1.85 + 0.06 * sc
            if anchor is not None:                        # names line up just outside the edge of the A
                (ex, _), ez = cam.project(anchor); (hx, _), hz = cam.project(Pn)
                if ez > 0.2 and hz > 0.2:
                    x0 = max(x0, (max(0.0, side * (ex - hx)) + 0.012 * W) * zz / FOC)
            base = 0.35 * size
            # a label never sits cut off at the frame edge: it fades as any corner nears the border
            ends = np.array([Pn + cam.R[0] * side * ax + cam.R[1] * ay for ax in (Rh * 1.25, x0 + width + 0.05) for ay in (-1.2 * size, 1.2 * size)])
            sp, sz = cam.project(ends)
            if (sz <= 0.05).any(): c.restore(); return
            marg = min(sp[:, 0].min(), W - sp[:, 0].max(), sp[:, 1].min(), H - sp[:, 1].max())
            la = la * sstep(0.0, 0.035 * W, marg)
            if la <= 0.004: c.restore(); return
            prog = sstep(0.3, 1.0, rv)
            lead = ease_out((rv - 0.15) / 0.5)
            lw = 0.0035 * sc * max(smul, 0.8)
            a0 = Rh * 1.25; a1 = a0 + (x0 - 0.035 - a0) * lead
            c.drawLine(side * a0, 0, side * a1, 0, paint(h['col'], 0.7 * la, width=lw))
            xt = x0 if side > 0 else -(x0 + width)        # text always reads left to right
            if kind == 'spotlabel':                       # soft dark backing keeps the name clear of the lattice
                bx0 = xt - 0.05 if side > 0 else -x0 + 0.05 - (width + 0.1) * prog
                bx1 = xt + 0.05 + (width + 0.1) * prog if side > 0 else -x0 + 0.05
                c.drawRect(skia.Rect.MakeLTRB(min(bx0, bx1), base - 1.05 * size, max(bx0, bx1), base + 0.55 * size),
                           paint((2, 4, 10), 0.62 * la, blur=0.35 * size))
            draw_glyphs(c, f, g, xs, kk, xt, base, paint(h['col'], 0.35 * la, blur=0.012 * sc / kk))
            c.save()
            if side > 0:
                c.clipRect(skia.Rect.MakeLTRB(x0 - 0.05, -10, x0 + (width + 0.1) * prog, 10))
            else:                                         # wipe outward, away from the hub
                c.clipRect(skia.Rect.MakeLTRB(-x0 + 0.05 - (width + 0.1) * prog, -10, -x0 + 0.05, 10))
            draw_glyphs(c, f, g, xs, kk, xt, base, paint((238, 241, 252), la))
            c.restore()
            rule_w = width * ease_out((rv - 0.45) / 0.55)
            if rule_w > 0:
                c.drawLine(side * x0, base + 0.032 * sc, side * (x0 + rule_w), base + 0.032 * sc, paint(h['col'], 0.85 * la, width=lw))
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
    p = skia.Path(); p.moveTo(*q[0])
    for v in q[1:]: p.lineTo(*v)
    p.close(); return p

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
                stag = 0.55 * CELL_STAG[ci]               # the surface closes outward from the lit hubs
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
if args.cues_out:
    json.dump({'reveals': [[HUBS.index(h), h['reveal']] for h in HUBS],
               'emits': [[float(te), int(h)] for te, h in EMITS],
               'spots': [[float(SPOT_T[hi]), hi] for hi in SPOT_ORDER],
               'ignites': sorted([[float(SEC_T[k]), k] for k in SEC_T])}, open(args.cues_out, 'w'), indent=1)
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
