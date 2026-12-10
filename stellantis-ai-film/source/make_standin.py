"""Generate a STAND-IN wordmark SVG with the same structure the pipeline expects
from the official Stellantis vector: ten letter outlines + a dot constellation.

This is NOT the official logo. It exists only so the render pipeline can be
built and previewed; replace it with the official SVG for the final render.
"""
import math, sys
import skia

out = sys.argv[1]
tf = skia.Typeface.MakeFromFile('/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf')
font = skia.Font(tf, 1000)
font.setEdging(skia.Font.Edging.kAntiAlias)

def glyph_path(ch):
    gid = font.textToGlyphs(ch)[0]
    p = font.getPath(gid)
    return p


def path_to_svg(p):
    out=[]; it=skia.Path.Iter(p, False)
    while True:
        verb, pts = it.next()
        if verb == skia.Path.Verb.kDone_Verb: break
        f=lambda q: f"{q.x():.2f} {q.y():.2f}"
        if verb == skia.Path.Verb.kMove_Verb: out.append('M'+f(pts[0]))
        elif verb == skia.Path.Verb.kLine_Verb: out.append('L'+f(pts[1]))
        elif verb == skia.Path.Verb.kQuad_Verb: out.append('Q'+f(pts[1])+' '+f(pts[2]))
        elif verb == skia.Path.Verb.kConic_Verb:
            # approximate conic by quads
            for q in skia.Path.ConvertConicToQuads(pts[0],pts[1],pts[2],it.conicWeight(),2)[1:]:
                pass
            out.append('Q'+f(pts[1])+' '+f(pts[2]))
        elif verb == skia.Path.Verb.kCubic_Verb: out.append('C'+f(pts[1])+' '+f(pts[2])+' '+f(pts[3]))
        elif verb == skia.Path.Verb.kClose_Verb: out.append('Z')
    return ' '.join(out)

capH = -glyph_path('I').getBounds().top()
stem = glyph_path('I').getBounds().width()
track = 0.30 * capH                     # wide tracking, as in the wordmark

parts = []          # (svg path string)
dots = []           # (cx, cy, r)
x = 0.0
for i, ch in enumerate('STELLANTIS'):
    if ch == 'A':
        w = 0.95 * capH                 # A width
        apex = (x + w / 2, -capH)
        # right leg: parallelogram from apex to baseline
        p = skia.Path()
        p.moveTo(apex[0] - stem * 0.55, -capH)
        p.lineTo(apex[0] + stem * 0.55, -capH)
        p.lineTo(x + w, 0)
        p.lineTo(x + w - stem * 1.1, 0)
        p.close()
        parts.append(p)
        # left leg as constellation: 3 rows of dots along the leg, growing toward base
        lx0, ly0 = apex[0] - stem * 0.1, -capH + stem * 0.35
        lx1, ly1 = x + stem * 0.45, -stem * 0.45
        n = 7
        for row, off in enumerate((-0.42, 0.0, 0.42)):
            for k in range(n - (row != 1)):
                t = (k + (0.5 if row != 1 else 0)) / (n - 1)
                px = lx0 + (lx1 - lx0) * t
                py = ly0 + (ly1 - ly0) * t
                # offset perpendicular to the leg, widening toward the base
                dx, dy = lx1 - lx0, ly1 - ly0
                L = math.hypot(dx, dy); nx, ny = -dy / L, dx / L
                spread = stem * (0.55 + 0.9 * t)
                px += nx * off * spread
                py += ny * off * spread
                r = stem * (0.14 + 0.20 * t) * (1.0 if row == 1 else 0.78)
                dots.append((px, py, r))
        x += w + track
        continue
    p = glyph_path(ch)
    b = p.getBounds()
    p.offset(x - b.left(), 0)
    parts.append(p)
    x += b.width() + track

W = x - track
pad = 0.2 * capH
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad:.1f} {-capH-pad:.1f} {W+2*pad:.1f} {capH+2*pad:.1f}">',
       '<!-- STAND-IN ONLY: not the official Stellantis logo. Replace with official vector. -->']
for p in parts:
    svg.append(f'<path fill="#ffffff" d="{path_to_svg(p)}"/>')
for cx, cy, r in dots:
    svg.append(f'<circle fill="#ffffff" cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}"/>')
svg.append('</svg>')
open(out, 'w').write('\n'.join(svg))
print('wrote', out, 'letters', len(parts), 'dots', len(dots), 'capH', capH, 'stem', stem)
