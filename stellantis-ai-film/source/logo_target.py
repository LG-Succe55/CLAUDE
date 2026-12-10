"""Load a wordmark SVG (official Stellantis vector, or the stand-in) as morph targets.

Returns letters (skia paths) and constellation dots in *local plane units*
(x right, y down), scaled so the A has the given height and its apex sits at
the given point.

Classification is geometric, so it works on an arbitrary official SVG:
  - small, near-circular closed subpaths (or <circle>/<ellipse>) -> dots
  - remaining subpaths clustered by horizontal overlap -> letters (expects 10)
"""
import math
import numpy as np
import skia
import svgelements as se


def _subpath_to_skia(sub, fill_type):
    p = skia.Path()
    p.setFillType(fill_type)
    for seg in sub:
        if isinstance(seg, se.Move):
            p.moveTo(seg.end.x, seg.end.y)
        elif isinstance(seg, se.Close):
            p.close()
        elif isinstance(seg, se.Line):
            p.lineTo(seg.end.x, seg.end.y)
        elif isinstance(seg, se.QuadraticBezier):
            p.quadTo(seg.control.x, seg.control.y, seg.end.x, seg.end.y)
        elif isinstance(seg, se.CubicBezier):
            p.cubicTo(seg.control1.x, seg.control1.y, seg.control2.x, seg.control2.y, seg.end.x, seg.end.y)
        elif isinstance(seg, se.Arc):
            for c in seg.as_cubic_curves():
                p.cubicTo(c.control1.x, c.control1.y, c.control2.x, c.control2.y, c.end.x, c.end.y)
    return p


def _color(el):
    f = el.fill
    if f is None or f.value is None:
        return None
    return (f.red, f.green, f.blue, f.alpha)


def load(svg_file, a_height, apex_xy, a_index=None):
    svg = se.SVG.parse(svg_file, reify=True)
    vb = svg.viewbox
    vb_area = (vb.width * vb.height) if vb is not None else None
    subs = []      # (skia path, bbox(l,t,r,b), area, color)
    for el in svg.elements():
        if not isinstance(el, se.Shape) or isinstance(el, se.Text):
            continue
        col = _color(el)
        if col is None or col[3] == 0:
            continue
        path = se.Path(el)
        if len(path) == 0:
            continue
        rule = el.values.get('fill-rule', 'nonzero')
        ft = skia.PathFillType.kEvenOdd if rule == 'evenodd' else skia.PathFillType.kWinding
        for sub in path.as_subpaths():
            sp = _subpath_to_skia(list(sub), ft)
            b = sp.computeTightBounds()
            if b.isEmpty():
                continue
            if vb_area and b.width() * b.height() > 0.85 * vb_area:
                continue      # background rectangle
            pts = [sp.getPoint(i) for i in range(sp.countPoints())]
            subs.append([sp, (b.left(), b.top(), b.right(), b.bottom()), col, ft])
    if not subs:
        raise SystemExit('no filled shapes in ' + svg_file)
    hmax = max(s[1][3] - s[1][1] for s in subs)
    dots, glyph_parts = [], []
    for sp, (l, t, r, b), col, ft in subs:
        w, h = r - l, b - t
        is_round = 0.8 < w / max(h, 1e-9) < 1.25 and max(w, h) < 0.4 * hmax
        if is_round:
            # area via raster estimate: circle fills pi/4 of its box
            s = skia.Surface(64, 64)
            c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT)
            c.scale(64 / w, 64 / h); c.translate(-l, -t)
            c.drawPath(sp, skia.Paint(AntiAlias=True, Color=skia.ColorWHITE))
            fill = s.makeImageSnapshot().toarray()[:, :, 3].mean() / 255.0
            is_round = abs(fill - math.pi / 4) < 0.08
        if is_round:
            dots.append(((l + r) / 2, (t + b) / 2, (w + h) / 4, col))
        else:
            glyph_parts.append([sp, (l, t, r, b), col, ft])
    # cluster glyph parts into letters by horizontal overlap
    glyph_parts.sort(key=lambda g: g[1][0])
    letters = []
    for g in glyph_parts:
        if letters and g[1][0] < letters[-1]['r'] - 1e-6 * hmax:
            L = letters[-1]
            L['parts'].append(g); L['r'] = max(L['r'], g[1][2])
        else:
            letters.append({'parts': [g], 'r': g[1][2]})
    # merge glyph pieces separated by a hairline gap (e.g. an A drawn as two
    # separate legs, as in the official Stellantis wordmark)
    if len(letters) > 2:
        lb = [min(g[1][0] for g in L['parts']) for L in letters]
        gaps = [lb[i + 1] - letters[i]['r'] for i in range(len(letters) - 1)]
        med = float(np.median(gaps))
        merged = [letters[0]]
        for i in range(1, len(letters)):
            if gaps[i - 1] < 0.25 * med:
                merged[-1]['parts'] += letters[i]['parts']
                merged[-1]['r'] = max(merged[-1]['r'], letters[i]['r'])
            else:
                merged.append(letters[i])
        letters = merged
    if a_index is None:
        a_index = 5 if len(letters) == 10 else len(letters) // 2
    out_letters = []
    for L in letters:
        p = skia.Path()
        ft = L['parts'][0][3]
        p.setFillType(ft)
        for g in L['parts']:
            p.addPath(g[0])
        out_letters.append({'path': p, 'color': L['parts'][0][2]})
    # normalise: A height -> a_height, A apex -> apex_xy (local, y down)
    A = out_letters[a_index]['path']
    ab = A.computeTightBounds()
    k = a_height / ab.height()
    # apex x: centre of the top 2% band of the A
    s = skia.Surface(400, 400); c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT)
    c.scale(400 / ab.width(), 400 / ab.height()); c.translate(-ab.left(), -ab.top())
    c.drawPath(A, skia.Paint(AntiAlias=True, Color=skia.ColorWHITE))
    m = s.makeImageSnapshot().toarray()[:, :, 3] > 127
    top_rows = np.nonzero(m.any(1))[0][:6]
    xs = np.nonzero(m[top_rows].any(0))[0]
    apex_x_src = ab.left() + (xs.mean() + 0.5) / 400 * ab.width()
    M = skia.Matrix()
    M.setScaleTranslate(k, k, apex_xy[0] - k * apex_x_src, apex_xy[1] - k * ab.top())
    for L in out_letters:
        L['path'].transform(M)
        b = L['path'].computeTightBounds()
        L['bbox'] = (b.left(), b.top(), b.right(), b.bottom())
    out_dots = []
    for cx, cy, r, col in dots:
        p = M.mapXY(cx, cy)
        out_dots.append({'x': p.x(), 'y': p.y(), 'r': r * k, 'color': col})
    return {'letters': out_letters, 'dots': out_dots, 'a_index': a_index}


if __name__ == '__main__':
    import sys
    d = load(sys.argv[1], 5.0, (0.0, -2.5))
    print(len(d['letters']), 'letters;', len(d['dots']), 'dots; A index', d['a_index'])
    for i, L in enumerate(d['letters']):
        print(i, [round(v, 2) for v in L['bbox']])
