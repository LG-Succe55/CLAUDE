#!/usr/bin/env python3
"""Build a self-contained, interactive HTML colour style guide for a figure/ground study.

  python build_page.py --data DIR --findings DIR/findings.json --hero DIR/hero.svg --out guide.html

findings.json: {"title","headline","lede","source":{"label","url"},"hero_caption",
                "rules":[{"title","body","chips":[paint names]}],"caveats":[...]}
The hero must be an ORIGINAL composition (generate.py compose), never the artist's images.
The credit comes from palette.json (written by extract.py --artist ...).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--findings", required=True)
    ap.add_argument("--hero", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-images", type=int, default=3, help="paints shown in the matrix")
    a = ap.parse_args()
    P = json.load(open(os.path.join(a.data, "palette.json")))
    A = json.load(open(os.path.join(a.data, "adjacency.json")))
    F = json.load(open(a.findings))
    svg = open(a.hero).read()
    svg = re.sub(r'<svg([^>]*?) width="[\d.]+" height="[\d.]+"',
                 r'<svg\1 role="img" aria-label="Generated study: daub strokes in a featureless bust on a flat ground"',
                 svg, count=1)
    cols = [{k: c[k] for k in ("id", "hex", "name", "family", "area_share", "image_count", "edge_lift",
                               "median_area_when_present", "role", "lch", "by_series")} for c in P["colors"]]
    r4 = lambda m: [[round(v, 4) for v in row] for row in m]  # noqa: E731
    data = dict(n=P["n_panels"], nsplit=P["n_split"], colors=cols, grounds=P["grounds"], comp=P["composition"],
                series=P["series"], lift=r4(A["placement_lift"]), share=r4(A["boundary_share"]),
                trans=r4(A["transition"]), co=r4(A["cooccur_lift"]), nadj=A["images_adjacent"],
                sig=A["signature_pairs"], avoid=A["avoided_pairs"], work=A["workhorse_pairs"][:12],
                together=A["go_together"][:10], apart=A["kept_apart"][:10],
                triads=[t for t in A["triads"] if t["images"] >= 3][:10], contrast=A["contrast"],
                rel=A["ground_relation"], minimg=a.min_images, rules=F.get("rules", []),
                caveats=F.get("caveats", []))
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    e = html.escape
    cr = P.get("credit") or {}
    src = F.get("source", {})
    src_url, src_label = src.get("url") or cr.get("source_url") or "#", src.get("label") or src.get("url") or ""
    who = (f'<a href="{e(cr["artist_url"])}">{e(cr["artist"])}</a>' if cr.get("artist_url")
           else e(cr.get("artist", "the artist")))
    credit_short = (f"Paintings by {who}. {e(cr.get('copyright', ''))}. Independent study, not affiliated with "
                    "or endorsed by the artist." if cr.get("artist") else "")
    credit_full = (f'<h3>Credit</h3><p>Every painting analysed here is by {who} and remains © '
                   f'{e(cr.get("artist", "the artist"))}. The colour data was measured from photographs published at '
                   f'<a href="{e(src_url)}">{e(src_label)}</a>. This is an independent study: it is not affiliated '
                   "with or endorsed by the artist, and it reproduces none of the paintings. To see the work, visit "
                   f"{who}'s site.</p>")
    hue = A["contrast"]
    within45 = hue["hue_buckets_obs"]["same hue <15"] + hue["hue_buckets_obs"]["analogous 15-45"]
    page = TEMPLATE
    for k, v in {
        "{{TITLE}}": e(F.get("title", "Colour study")),
        "{{HEADLINE}}": e(F.get("headline", "")),
        "{{LEDE}}": e(F.get("lede", "")),
        "{{CREDIT_SHORT}}": credit_short,
        "{{CREDIT_FULL}}": credit_full,
        "{{CAPTION}}": e(F.get("hero_caption", "")),
        "{{N}}": str(P["n_panels"]),
        "{{GROUND}}": f"{P['composition']['ground_share'][2] * 100:.0f}%",
        "{{PER}}": f"{P['composition']['paints_ge_1pct_of_figure'][2]:.0f}",
        "{{HUE}}": f"{within45 * 100:.0f}%",
        "{{SVG}}": svg,
        "{{DATA}}": js,
        "{{SEARCH}}": e(f"An interactive colour style guide measured from {P['n_panels']} painted portraits"
                        f"{' by ' + cr['artist'] if cr.get('artist') else ''}: flat ground colours, a figure palette "
                        "of impasto paints by family, a what-touches-what explorer, an adjacency heatmap, "
                        "ground-to-figure tests, series palettes and CSS tokens. Like a palette study or colour "
                        "field guide, on candy-coloured flat grounds."),
    }.items():
        page = page.replace(k, v)
    open(a.out, "w").write(page)
    print(a.out, f"{len(page) / 1024:.0f} KB")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{TITLE}}</title>
<meta name="claude:search" content="{{SEARCH}}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@600;700;800&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;
--bg:light-dark(#ffffff,#12101f);--ink:light-dark(#1c1830,#efeaf7);--mute:light-dark(#5b5570,#b8b0cc);
--line:light-dark(#e6e3ee,#2d2943);--hero:light-dark(#e6e5fd,#1a1436);--heroink:light-dark(#1c1830,#f2eefa);
--acc:light-dark(#c5354d,#f08aa2);--card:light-dark(#f4f2fb,#1b1830);--deep:#1a1436;--deepink:#efeaf7;
--obs:light-dark(#c5354d,#f08aa2);--exp:light-dark(#bdbad6,#4a4566)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}
h1,h2,h3{font-family:Syne,Inter,sans-serif;line-height:1.05;margin:0}
h1{font-size:clamp(30px,4.2vw,46px);font-weight:700}
h2{font-size:clamp(26px,3.4vw,38px);font-weight:700;margin-bottom:10px}
h3{font-size:19px;font-weight:700;line-height:1.25}
p{margin:0 0 12px;max-width:70ch}
a{color:inherit}
.band{padding-block:clamp(28px,4vw,64px);padding-left:max(5vw,16px,env(safe-area-inset-left,0px));padding-right:max(5vw,16px,env(safe-area-inset-right,0px))}
.wrap{max-width:1240px;margin:0 auto}
.hero{background:var(--hero);color:var(--heroink);padding-bottom:0}
.hero .wrap{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,5fr);gap:clamp(20px,4vw,56px);align-items:end}
.hero .txt{padding-bottom:clamp(28px,4vw,64px)}
.lede{font-size:18px;margin-top:16px}
.credit{font-size:14px;margin-top:10px;opacity:.85}.credit:empty{display:none}
.figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:26px}
.figs b{display:block;font:700 clamp(24px,2.8vw,34px)/1 Syne,sans-serif}
.figs span{font-size:14px}
.art{margin:0}.art svg{display:block;width:100%;height:auto;max-height:66vh;overflow:hidden}
.art figcaption{font-size:13px;padding:8px 0 12px;opacity:.85}
nav.scroll{display:flex;gap:18px;border-bottom:1px solid var(--line);padding:12px max(5vw,16px);font-size:15px;white-space:nowrap;position:sticky;top:0;background:var(--bg);z-index:5}
nav a{text-decoration:none;color:var(--mute)}nav a:hover{color:var(--ink)}
@media(max-width:900px){nav.scroll{position:static}.hero .wrap{grid-template-columns:1fr}.art svg{max-height:none}.figs{grid-template-columns:repeat(2,minmax(0,1fr))}}
.rules{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:28px 36px;margin-top:20px}
.rule p{color:var(--mute);margin-top:8px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chip{display:inline-flex;align-items:center;gap:6px;font:13px Inter,sans-serif;border:1px solid var(--line);border-radius:99px;padding:3px 10px 3px 4px;background:none;color:inherit;cursor:pointer;min-height:32px}
.chip i{width:22px;height:22px;border-radius:50%;display:block}
.grounds{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,108px),1fr));gap:10px;margin-top:18px}
.grounds div{font-size:13px}.grounds i{display:block;height:84px;border-radius:6px;margin-bottom:6px}
.grounds small{display:block;color:var(--mute)}
.fam{display:grid;grid-template-columns:150px minmax(0,1fr);gap:16px;align-items:start;padding:14px 0;border-top:1px solid var(--line)}
.fam h3{font-size:16px}.fam small{color:var(--mute);display:block}
.sw{display:flex;flex-wrap:wrap;gap:8px}
.sw button{all:unset;cursor:pointer;display:flex;flex-direction:column;width:clamp(88px,10vw,124px);border-radius:6px;outline-offset:3px}
.sw button:focus-visible,.chip:focus-visible,.copy:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.sw .c{height:76px;border-radius:6px}
.sw .n{font-size:14px;font-weight:600;margin-top:6px}.sw .m{font-size:13px;color:var(--mute)}
.sw button[aria-pressed=true] .c{box-shadow:0 0 0 3px var(--bg),0 0 0 6px var(--acc)}
.explore{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:clamp(20px,4vw,48px);margin-top:16px}
.sel{border-radius:8px;padding:22px;min-height:180px;display:flex;flex-direction:column;justify-content:flex-end}
.sel b{font:700 32px/1 Syne,sans-serif}.sel span{font-size:14px}
select{font:16px Inter,sans-serif;padding:10px;border-radius:6px;border:1px solid var(--line);background:var(--bg);color:var(--ink);min-height:44px;margin:12px 0;width:100%}
.rows{display:grid;gap:6px}
.row{display:grid;grid-template-columns:34px minmax(0,9em) minmax(0,1fr) 7.5em;gap:10px;align-items:center;font-size:14px}
.row i{height:26px;border-radius:4px;display:block}
.bar{height:12px;border-radius:3px;background:var(--line);overflow:hidden}.bar u{display:block;height:100%;background:var(--ink);opacity:.75}
.tag{font-size:12px;border-radius:99px;padding:1px 8px;white-space:nowrap}
.tag.s{background:var(--acc);color:var(--bg)}.tag.a{border:1px solid var(--mute);color:var(--mute)}
.cmp{display:grid;gap:12px;margin-top:14px}
.cmp .r{display:grid;grid-template-columns:minmax(0,13em) minmax(0,1fr) 7.5em;gap:12px;align-items:center;font-size:14px}
.cmp .b{display:grid;gap:3px}.cmp .b u{display:block;height:11px;border-radius:2px}
.cmp .b u.o{background:var(--obs)}.cmp .b u.e{background:var(--exp)}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--mute);margin-top:6px}.legend i{display:inline-block;width:14px;height:14px;border-radius:2px;vertical-align:-2px;margin-right:6px}
.cols3{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:28px 40px;margin-top:14px}
.deep{background:var(--deep);color:var(--deepink)}
.deep p,.deep small,.deep .legend{color:#c9c2dc}
.deep .cmp .b u.o{background:#f08aa2}.deep .cmp .b u.e{background:#5a5480}
.tests{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:24px 36px;margin-top:22px}
.test b{display:block;font:800 clamp(30px,4vw,44px)/1 Syne,sans-serif;color:#f08aa2}
.test .vs{font-size:15px;margin:6px 0 10px}
.test .track{position:relative;height:26px;border-radius:4px;background:#2a2450}
.test .track u{position:absolute;top:4px;bottom:4px;background:#5a5480;border-radius:3px}
.test .track s{position:absolute;top:0;bottom:0;width:4px;margin-left:-2px;background:#f08aa2;border-radius:2px}
.mx-wrap{overflow-x:auto;margin-top:18px}
.mx{display:grid;gap:1px;min-width:560px}
.mx div{aspect-ratio:1;border-radius:1px}
.readout{font-size:14px;color:var(--mute);min-height:2.6em;margin-top:8px}
.pair{display:grid;grid-template-columns:64px minmax(0,1fr);gap:12px;align-items:center;padding:7px 0;border-bottom:1px solid var(--line);font-size:14px}
.pair .p{display:flex;height:32px;border-radius:4px;overflow:hidden}.pair .p i{flex:1}
.pair small{display:block;color:var(--mute)}
.ser{display:grid;grid-template-columns:minmax(0,11em) minmax(0,1fr);gap:14px;align-items:center;padding:12px 0;border-top:1px solid var(--line)}
.ser small{display:block;color:var(--mute);font-size:13px}
.ser .pan{display:flex;height:58px;border-radius:6px;overflow:hidden}
.ser .pan>i{display:block;height:100%}
.ser .gr{display:flex;flex-direction:column;width:22%;min-width:56px}.ser .gr i{flex:1;display:block}
table{border-collapse:collapse;font-size:14px;width:100%}td,th{padding:7px 10px 7px 0;text-align:left;border-bottom:1px solid var(--line)}th{font-weight:600}
.scroll{overflow-x:auto}.scroll a{flex:none}
pre{background:var(--card);padding:16px;border-radius:6px;font-size:13px;line-height:1.5;max-height:360px;overflow:auto}
.copy{font:600 15px Inter,sans-serif;background:var(--ink);color:var(--bg);border:0;border-radius:6px;padding:10px 18px;min-height:44px;cursor:pointer}
.recipe{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:clamp(20px,4vw,48px)}
.recipe ol{padding-left:1.2em;margin:0}.recipe li{margin-bottom:8px}
footer{font-size:14px;color:var(--mute)}footer ul{padding-left:1.1em}footer h3{color:var(--ink)}footer h3+p{margin-bottom:22px}
@media(max-width:760px){.explore,.recipe{grid-template-columns:1fr}.fam,.ser{grid-template-columns:1fr}.cmp .r{grid-template-columns:minmax(0,1fr) 6.5em}.cmp .r .b{grid-column:1/-1;grid-row:2}.row{grid-template-columns:28px minmax(0,7em) minmax(0,1fr) 6.5em}}
@media(prefers-reduced-motion:no-preference){.sel{transition:background .2s}}
@media(max-width:600px){table{font-size:13px}}
</style>
</head>
<body>
<header class="band hero">
 <div class="wrap">
  <div class="txt">
   <h1>{{HEADLINE}}</h1>
   <p class="lede">{{LEDE}}</p>
   <p class="credit">{{CREDIT_SHORT}}</p>
   <div class="figs">
    <div><b>{{N}}</b><span>panels analysed</span></div>
    <div><b>{{GROUND}}</b><span>of the panel is flat ground</span></div>
    <div><b>{{PER}}</b><span>paints in a typical head</span></div>
    <div><b>{{HUE}}</b><span>of daub borders within 45° of hue</span></div>
   </div>
  </div>
  <figure class="art">{{SVG}}<figcaption>{{CAPTION}}</figcaption></figure>
 </div>
</header>
<nav class="scroll" aria-label="Sections"><a href="#rules">Rules</a><a href="#grounds">Grounds</a><a href="#palette">Palette</a><a href="#next-to">Next to what</a><a href="#contrast">Contrast</a><a href="#key">Ground and head</a><a href="#matrix">Matrix</a><a href="#pairs">Pairs</a><a href="#series">Series</a><a href="#recipe">Recipe &amp; tokens</a></nav>

<section class="band" id="rules"><div class="wrap">
 <h2>The rules that beat chance</h2>
 <p>Each rule is tested against random placement of the same paints at the same proportions, or against the same heads with their grounds shuffled. Habits the palette produces on its own are left out.</p>
 <div class="rules" id="rulelist"></div>
</div></section>

<section class="band" id="grounds" style="background:var(--card)"><div class="wrap">
 <h2>Grounds: one flat colour per panel</h2>
 <p id="groundtext"></p>
 <div class="grounds" id="groundlist"></div>
</div></section>

<section class="band" id="palette"><div class="wrap">
 <h2>The head's palette, by family</h2>
 <p>Swatch = the paint's mean colour as photographed; figures = mean share of the head and the number of panels using it. Pick any swatch to see its neighbours.</p>
 <div id="fams"></div>
</div></section>

<section class="band" id="next-to" style="background:var(--card)"><div class="wrap">
 <h2>What goes next to what</h2>
 <p>Neighbours are ranked by how much of this paint's edge they take. <span class="tag s">signature</span> = touches more than the two paints' areas predict (90% interval above 1, in 3+ panels). <span class="tag a">avoid</span> = shares heads but rarely touches.</p>
 <div class="explore">
  <div><label for="pick" style="font-size:14px">Paint</label><select id="pick"></select><div class="sel" id="selbox"></div></div>
  <div><h3>Most frequent neighbours</h3><div class="rows" id="nbrs" style="margin-top:10px"></div>
   <h3 style="margin-top:22px">Over-represented neighbours (lift)</h3><div class="rows" id="lifts" style="margin-top:10px"></div></div>
 </div>
</div></section>

<section class="band" id="contrast"><div class="wrap">
 <h2>Borders are made of value steps within a hue</h2>
 <p>Every border between two daubs, weighted by length (accent), against the same paints placed at random (grey).</p>
 <div class="legend"><span><i style="background:var(--obs)"></i>her borders</span><span><i style="background:var(--exp)"></i>random placement</span></div>
 <div class="cols3">
  <div><h3>Hue difference</h3><div class="cmp" id="c-hue"></div></div>
  <div><h3>Lightness step (L*)</h3><div class="cmp" id="c-val"></div></div>
  <div><h3>Temperature</h3><div class="cmp" id="c-temp"></div></div>
 </div>
</div></section>

<section class="band deep" id="key"><div class="wrap">
 <h2>The ground sets the head's key</h2>
 <p>Each figure measured against its own ground (pink mark), and against 2,000 shuffles that hand it another panel's ground (the bar spans the middle 90% of shuffles).</p>
 <div class="tests" id="tests"></div>
</div></section>

<section class="band" id="matrix"><div class="wrap">
 <h2>Adjacency matrix</h2>
 <p id="mxtext"></p>
 <div class="legend"><span><i style="background:#c5354d"></i>touch more than chance</span><span><i style="background:#39496f"></i>touch less than chance</span><span><i style="background:var(--line)"></i>never touch</span></div>
 <div class="mx-wrap"><div class="mx" id="mx"></div></div>
 <div class="readout" id="readout">Tap a cell for the pair's numbers.</div>
</div></section>

<section class="band" id="pairs" style="padding-top:0"><div class="wrap">
 <h2>Signature, workhorse and avoided borders</h2>
 <div class="cols3">
  <div><h3>Signature neighbours</h3><div id="sig"></div></div>
  <div><h3>Most common borders</h3><div id="work"></div></div>
  <div><h3>Share a head, avoid touching</h3><div id="avoid"></div>
   <h3 style="margin-top:24px">Three-paint junctions</h3><div id="tri"></div></div>
 </div>
 <div class="cols3" style="margin-top:28px">
  <div><h3>Chosen together</h3><p style="font-size:14px;color:var(--mute)">Share heads more than chance, placement aside.</p><div id="tog"></div></div>
  <div><h3>Kept apart</h3><p style="font-size:14px;color:var(--mute)">Rarely in the same head: substitutes or different series.</p><div id="apart"></div></div>
 </div>
</div></section>

<section class="band" id="series" style="background:var(--card)"><div class="wrap">
 <h2>Series palettes</h2>
 <p>Each series' grounds (left) and its leading paints by mean share of the head.</p>
 <div id="serlist"></div>
 <h3 style="margin-top:28px">Proportions of a typical panel</h3>
 <div class="scroll" style="margin-top:10px"><table id="comp"></table></div>
</div></section>

<section class="band" id="recipe"><div class="wrap recipe">
 <div><h2>Recipe</h2>
  <ol>
   <li>Pick one flat ground and give it about 30% of the panel; pale pastel or deep, never patterned.</li>
   <li>Key the head to it: pastel heads on pale grounds, deeper earths and greens on dark ones; repeat the ground's hue in about a fifth of the head's colour.</li>
   <li>Lay a white base, about a fifth of the head, and build on it with 10-15 paints.</li>
   <li>Set daubs in ladders: the same hue a value step lighter or darker (blush beside rose pink, straw beside lemon, powder blue beside cobalt).</li>
   <li>Keep warm against warm and cool against cool; let white carry the change between them.</li>
   <li>Use contrasting pairs in the same head but don't let them touch: lemon and blush, gold ochre and cobalt, aqua and orchid.</li>
   <li>Avoid complementary borders; they are a quarter as common as chance.</li>
  </ol>
 </div>
 <div><h2>Tokens</h2><p style="font-size:14px;color:var(--mute)">Grounds, plus paints seen in 3 or more panels, as CSS custom properties.</p>
  <button class="copy" id="copy" type="button">Copy CSS</button> <span id="copied" style="font-size:14px;color:var(--mute)"></span>
  <pre id="tokens"></pre></div>
</div></section>

<footer class="band" style="background:var(--card)"><div class="wrap">
 {{CREDIT_FULL}}
 <h3>Method and caveats</h3>
 <ul id="cav"></ul>
 <p>Pipeline: each work cropped from its photo; ground split from figure by edge-seeded region growing on smooth, ground-coloured pixels; CIELAB k-means per head, merged across panels by ΔE2000; border counts at a 3 px offset against an area-only null; bootstrap intervals over panels; ground tests by shuffling grounds between panels. This page shows derived colour data and an original generated study only.</p>
</div></footer>

<script>
{
const D={{DATA}};
const C=D.colors;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const byName=Object.fromEntries(C.map(c=>[c.name,c]));
const pct=v=>(v*100).toFixed(v<0.1?1:0)+'%';
const famOrder=['white','pink-red','orange-earth','yellow','green','teal-aqua','blue','violet','dark','grey'];
const famLabel={'white':'White & shadow','pink-red':'Pink & red','orange-earth':'Orange & earth','yellow':'Yellow','green':'Green','teal-aqua':'Teal & aqua','blue':'Blue','violet':'Violet & lilac','dark':'Dark anchors','grey':'Greys'};
const fams=[...new Set([...famOrder,...C.map(c=>c.family)])].filter(f=>C.some(c=>c.family===f));
const ordered=fams.flatMap(f=>C.filter(c=>c.family===f).sort((a,b)=>b.area_share-a.area_share));
const ink=h=>{const n=parseInt(h.slice(1),16),r=n>>16,g=n>>8&255,b=n&255;return (0.299*r+0.587*g+0.114*b)>150?'#1c1830':'#ffffff'};
const key=(a,b)=>Math.min(a,b)+'-'+Math.max(a,b);
const sigSet=new Set(D.sig.map(r=>key(r.a,r.b))), avSet=new Set(D.avoid.map(r=>key(r.a,r.b)));
const tag=(a,b)=>sigSet.has(key(a,b))?'<span class="tag s">signature</span>':avSet.has(key(a,b))?'<span class="tag a">avoid</span>':'';
const $=id=>document.getElementById(id);

$('rulelist').innerHTML=D.rules.map(r=>`<div class="rule"><h3>${esc(r.title)}</h3><p>${esc(r.body)}</p><div class="chips">${(r.chips||[]).filter(n=>byName[n]).map(n=>`<button class="chip" data-id="${byName[n].id}" type="button"><i style="background:${byName[n].hex}"></i>${esc(n)}</button>`).join('')}</div></div>`).join('');

const G=[...D.grounds].sort((a,b)=>a.lch[0]-b.lch[0]);
const gs=D.comp.ground_share;
$('groundtext').textContent=`${G.length} grounds, darkest to palest. The ground covers a median ${pct(gs[2])} of the panel (middle half ${pct(gs[1])}–${pct(gs[3])}, ${D.nsplit} panels with a clean split). Names are the artist's own where the title gives one.`;
$('groundlist').innerHTML=G.map(g=>`<div><i style="background:${g.hex}"></i><b>${esc(g.name)}</b><small>${g.hex}${g.share?' · '+pct(g.share):''}</small><small>${esc(g.series||'')}</small></div>`).join('');

$('fams').innerHTML=fams.map(f=>{const cs=C.filter(c=>c.family===f).sort((a,b)=>b.area_share-a.area_share);const tot=cs.reduce((s,c)=>s+c.area_share,0);
 return `<div class="fam"><div><h3>${esc(famLabel[f]||f)}</h3><small>${pct(tot)} of all heads</small></div><div class="sw">${cs.map(c=>`<button type="button" data-id="${c.id}" aria-pressed="false" title="${esc(c.name)} ${c.hex}"><span class="c" style="background:${c.hex}"></span><span class="n">${esc(c.name)}</span><span class="m">${c.hex} · ${pct(c.area_share)} · ${c.image_count} panels</span></button>`).join('')}</div></div>`}).join('');

const pick=$('pick');
pick.innerHTML=ordered.map(c=>`<option value="${c.id}">${esc(c.name)} (${c.hex})</option>`).join('');
function select(id,scroll){
 id=+id;const c=C[id];pick.value=id;
 document.querySelectorAll('.sw button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.id===id));
 const sb=$('selbox');sb.style.background=c.hex;sb.style.color=ink(c.hex);
 sb.innerHTML=`<b>${esc(c.name)}</b><span>${c.hex} · L* ${c.lch[0].toFixed(0)} C* ${c.lch[1].toFixed(0)} h ${c.lch[2].toFixed(0)}° · in ${c.image_count} of ${D.n} panels · ${esc(c.role)}</span>`;
 const row=D.trans[id].map((p,j)=>({j,p})).filter(o=>o.j!==id&&o.p>0).sort((a,b)=>b.p-a.p).slice(0,10);
 const mx=row.length?row[0].p:1;
 $('nbrs').innerHTML=row.map(o=>`<div class="row"><i style="background:${C[o.j].hex}"></i><span>${esc(C[o.j].name)}</span><span class="bar"><u style="width:${o.p/mx*100}%"></u></span><span>${pct(o.p)} ${tag(id,o.j)}</span></div>`).join('');
 const lf=C.map((_,j)=>j).filter(j=>j!==id&&D.nadj[id][j]>=3).map(j=>({j,l:D.lift[id][j]})).sort((a,b)=>b.l-a.l).slice(0,6);
 const ml=Math.max(...lf.map(o=>o.l),1);
 $('lifts').innerHTML=lf.length?lf.map(o=>`<div class="row"><i style="background:${C[o.j].hex}"></i><span>${esc(C[o.j].name)}</span><span class="bar"><u style="width:${Math.min(o.l/ml,1)*100}%"></u></span><span>${o.l.toFixed(2)}× ${tag(id,o.j)}</span></div>`).join(''):'<p style="font-size:14px">Too few panels to say.</p>';
 if(scroll)$('next-to').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
}
pick.addEventListener('change',()=>select(pick.value));
document.addEventListener('click',ev=>{const b=ev.target.closest('.sw button,.chip');if(b)select(b.dataset.id,true)});

const ct=D.contrast;
const bars=(obs,exp,lab)=>{const ks=Object.keys(obs);const mx=Math.max(...ks.map(k=>Math.max(obs[k],exp[k])));
 return ks.map(k=>`<div class="r"><span>${esc(lab[k]||k)}</span><span class="b"><u class="o" style="width:${obs[k]/mx*100}%"></u><u class="e" style="width:${exp[k]/mx*100}%"></u></span><span>${pct(obs[k])} vs ${pct(exp[k])}</span></div>`).join('')};
$('c-hue').innerHTML=bars(ct.hue_buckets_obs,ct.hue_buckets_exp,{'same hue <15':'Same hue (<15°)','analogous 15-45':'Analogous (15–45°)','mid 45-100':'45–100°','triadic 100-150':'100–150°','complementary 150-180':'Complementary (>150°)'});
$('c-val').innerHTML=bars(ct.dL_buckets_obs,ct.dL_buckets_exp,{'<8 (iso-luminant)':'Under 8 (equal value)','8-20':'8–20','20-40':'20–40','>40':'Over 40'});
$('c-temp').innerHTML=bars(ct.temperature_obs,ct.temperature_exp,{'warm-warm':'Warm + warm','cool-cool':'Cool + cool','warm-cool':'Warm + cool','involves neutral':'With white or grey'});

const R=D.rel, T=[['abs_lightness_gap','Lightness gap, head vs ground (L*)',v=>v.toFixed(1)],['mean_dE_ground_to_figure','Colour distance, head paints to ground (ΔE00)',v=>v.toFixed(1)],['same_hue_lt30_share','Head colour in the ground\'s hue (±30°)',v=>pct(v)],['opposite_hue_gt120_share','Head colour opposite the ground (>120°)',v=>pct(v)]].filter(t=>R[t[0]]);
$('tests').innerHTML=T.map(([k,l,f])=>{const r=R[k];const lo=Math.min(r.real,r.null_p05),hi=Math.max(r.real,r.null_p95),pad=(hi-lo)*0.25||1,a=lo-pad,b=hi+pad,x=v=>(v-a)/(b-a)*100;
 const p=r.pct_of_null,verdict=p<=0.05||p>=0.95?(p<=0.05?'lower than shuffled grounds':'higher than shuffled grounds'):'within the shuffles: no clear habit';
 return `<div class="test"><h3>${l}</h3><b>${f(r.real)}</b><div class="vs">vs ${f(r.null_median)} shuffled · ${verdict}</div><div class="track"><u style="left:${x(r.null_p05)}%;width:${x(r.null_p95)-x(r.null_p05)}%"></u><s style="left:${x(r.real)}%"></s></div></div>`}).join('');

const M=ordered.filter(c=>c.image_count>=D.minimg);
$('mxtext').textContent=`Every pair of the ${M.length} paints used in at least ${D.minimg} panels. Colour shows placement lift: red means they touch more than their areas predict, blue less. Stronger tone means a larger share of all borders. Tap a cell.`;
const mxEl=$('mx');
mxEl.style.gridTemplateColumns=`repeat(${M.length+1},minmax(0,1fr))`;
let maxS=0;M.forEach(a=>M.forEach(b=>{if(a.id!==b.id)maxS=Math.max(maxS,D.share[a.id][b.id])}));
const cell=(a,b)=>{if(a.id===b.id)return `<div style="background:${a.hex};opacity:.35"></div>`;
 const s=D.share[a.id][b.id];if(s<=0)return `<div data-a="${a.id}" data-b="${b.id}" style="background:var(--line)"></div>`;
 const l=Math.log2(D.lift[a.id][b.id]),t=Math.min(Math.abs(l)/1.6,1),w=0.25+0.75*Math.sqrt(s/maxS);
 const rgb=l>0?'197,53,77':'57,73,111';return `<div data-a="${a.id}" data-b="${b.id}" style="background:rgba(${rgb},${(0.12+0.88*t*w).toFixed(2)})"></div>`};
mxEl.innerHTML='<div></div>'+M.map(c=>`<div style="background:${c.hex}" title="${esc(c.name)}"></div>`).join('')+M.map(a=>`<div style="background:${a.hex}" title="${esc(a.name)}"></div>`+M.map(b=>cell(a,b)).join('')).join('');
mxEl.addEventListener('click',ev=>{const d=ev.target.closest('[data-a]');if(!d)return;const a=+d.dataset.a,b=+d.dataset.b;
 $('readout').innerHTML=`<b style="color:var(--ink)">${esc(C[a].name)} + ${esc(C[b].name)}</b>: ${(D.share[a][b]*100).toFixed(2)}% of all borders · placement lift ${D.lift[a][b].toFixed(2)}× · co-occurrence lift ${D.co[a][b].toFixed(2)}× · touch in ${D.nadj[a][b]} panels ${tag(a,b)}`});

const pairRow=(r,txt)=>`<div class="pair"><span class="p"><i style="background:${r.hex[0]}"></i><i style="background:${r.hex[1]}"></i></span><span>${esc(r.names[0])} + ${esc(r.names[1])}<small>${txt(r)}</small></span></div>`;
$('sig').innerHTML=D.sig.slice(0,12).map(r=>pairRow(r,r=>`${r.lift.toFixed(2)}× [${r.lift_ci90[0]}–${r.lift_ci90[1]}] · ${r.images_adjacent} panels`)).join('');
$('work').innerHTML=D.work.slice(0,12).map(r=>pairRow(r,r=>`${(r.share*100).toFixed(2)}% of borders · ${r.lift.toFixed(2)}×`)).join('');
$('avoid').innerHTML=D.avoid.slice(0,10).map(r=>pairRow(r,r=>`${r.lift.toFixed(2)}× [${r.lift_ci90[0]}–${r.lift_ci90[1]}] · together in ${r.images_cooccur} panels`)).join('')||'<p>None with enough evidence.</p>';
$('tri').innerHTML=D.triads.map(t=>`<div class="pair"><span class="p">${t.hex.map(h=>`<i style="background:${h}"></i>`).join('')}</span><span>${t.names.map(esc).join(' · ')}<small>${t.images} panels</small></span></div>`).join('');
$('tog').innerHTML=D.together.slice(0,8).map(r=>pairRow(r,r=>`co-occurrence ${r.cooccur_lift.toFixed(2)}× [${r.cooccur_ci90[0]}–${r.cooccur_ci90[1]}]`)).join('');
$('apart').innerHTML=D.apart.slice(0,8).map(r=>pairRow(r,r=>`co-occurrence ${r.cooccur_lift.toFixed(2)}× [${r.cooccur_ci90[0]}–${r.cooccur_ci90[1]}]`)).join('');

$('serlist').innerHTML=Object.entries(D.series).filter(([,s])=>s.paints.length).map(([n,s])=>{const tot=s.paints.reduce((t,p)=>t+p.area,0);
 return `<div class="ser"><div><b>${esc(n)}</b><small>${s.panels.length} panel${s.panels.length>1?'s':''} · mean chroma ${s.mean_chroma}</small><small>${esc(s.grounds.join(', ')||'cut-out, no ground')}</small></div><div class="pan">${s.ground_hex.length?`<span class="gr">${s.ground_hex.map(h=>`<i style="background:${h}"></i>`).join('')}</span>`:''}${s.paints.map(p=>`<i title="${esc(C[p.id].name)} ${pct(p.area)}" style="width:${p.area/tot*(s.ground_hex.length?78:100)}%;background:${p.hex}"></i>`).join('')}</div></div>`}).join('');

const cp=D.comp,q=v=>v.map(x=>x<1.5?pct(x):(+x).toFixed(0)).join(' · ');
$('comp').innerHTML='<tr><th>Per panel</th><th>p10 · p25 · median · p75 · p90</th></tr>'+[['Ground share of panel','ground_share'],['Paints covering ≥1% of the head','paints_ge_1pct_of_figure'],['Titanium white share of the head','white_share_of_figure'],['Largest paint, share of the head','largest_paint_share'],['Top three paints','top3_share'],['Connected daub regions','regions'],['Head mean chroma (C*)','figure_mean_chroma'],['Ground chroma (C*)','ground_chroma'],['Ground lightness (L*)','ground_lightness']].filter(([,k])=>cp[k]&&cp[k].length).map(([l,k])=>`<tr><td>${l}</td><td>${q(cp[k])}</td></tr>`).join('');

const slug=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,'-');
const seen=new Set();
const tok=':root {\n  /* grounds */\n'+G.filter(g=>{const k=slug(g.name);if(seen.has(k))return false;seen.add(k);return true}).map(g=>`  --ground-${slug(g.name)}: ${g.hex};`).join('\n')+'\n'+fams.map(f=>`  /* ${famLabel[f]||f} */\n`+C.filter(c=>c.family===f&&c.image_count>=3).sort((a,b)=>b.area_share-a.area_share).map(c=>`  --${slug(c.name)}: ${c.hex};`).join('\n')).filter(s=>s.includes('--')).join('\n')+'\n}';
$('tokens').textContent=tok;
$('copy').addEventListener('click',()=>{navigator.clipboard.writeText(tok).then(()=>$('copied').textContent='Copied',()=>$('copied').textContent='Copy blocked here: select the text below')});
$('cav').innerHTML=D.caveats.map(c=>`<li>${esc(c)}</li>`).join('');
select((byName['rose pink']||ordered[0]).id);
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
