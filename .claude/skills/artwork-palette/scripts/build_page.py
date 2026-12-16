#!/usr/bin/env python3
"""Build a self-contained, interactive HTML colour style guide from an extracted dataset.

  python build_page.py --data DIR --findings DIR/findings.json --hero comp.svg --out guide.html

findings.json: {"title","headline","lede","source":{"label","url"},
                "credit":{"artist","artist_url","copyright","statement"},"hero_caption",
                "rules":[{"title","body","chips":[colour names]}],"caveats":[...]}
The hero should be an ORIGINAL composition (generate.py compose), never the artist's images.
The credit (findings.json, else palette.json) is shown under the lede and in the footer.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--findings", required=True)
    ap.add_argument("--hero", required=True, help="SVG file")
    ap.add_argument("--out", required=True)
    ap.add_argument("--min-images", type=int, default=5, help="colours shown in the matrix")
    a = ap.parse_args()

    P = json.load(open(os.path.join(a.data, "palette.json")))
    A = json.load(open(os.path.join(a.data, "adjacency.json")))
    I = json.load(open(os.path.join(a.data, "per_image.json")))
    F = json.load(open(a.findings))
    svg = open(a.hero).read()
    svg = re.sub(r'<svg([^>]*?) width="[\d.]+" height="[\d.]+"',
                 r'<svg\1 role="img" aria-label="Generated composition" preserveAspectRatio="xMidYMid slice"',
                 svg, count=1)

    K = len(P["colors"])
    ranks = np.zeros((len(I), 12))
    for i, im in enumerate(I):
        ar = sorted([c["area"] for c in im["colours"]], reverse=True)[:12]
        ranks[i, :len(ar)] = ar
    profile = [round(float(v), 4) for v in np.median(ranks, 0) if v > 0.004]
    cols = [{k: c[k] for k in ("id", "hex", "name", "family", "area_share", "image_count",
                               "median_area_when_present", "role", "lch", "by_year")} for c in P["colors"]]
    r4 = lambda m: [[round(v, 4) for v in row] for row in m]  # noqa: E731
    data = dict(
        n=P["n_images"], colors=cols, profile=profile, comp=P["composition"],
        lift=r4(A["placement_lift"]), share=r4(A["boundary_share"]), trans=r4(A["transition"]),
        co=r4(A["cooccur_lift"]), nadj=A["images_adjacent"],
        sig=A["signature_pairs"], avoid=A["avoided_pairs"], work=A["workhorse_pairs"][:12],
        together=A["go_together"][:12], apart=A["kept_apart"][:12],
        triads=[t for t in A["triads"] if t["images"] >= 3][:12],
        sel=A["selection"], contrast=A["contrast"], minimg=a.min_images,
        rules=F.get("rules", []), caveats=F.get("caveats", []),
    )
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    e = html.escape
    src = F.get("source", {})
    cr = F.get("credit") or P.get("credit") or {}
    src_url = src.get("url") or cr.get("source_url") or "#"
    src_label = src.get("label") or src_url
    if cr.get("artist"):
        who = (f'<a href="{e(cr["artist_url"])}">{e(cr["artist"])}</a>' if cr.get("artist_url")
               else e(cr["artist"]))
        credit_short = (f'Paintings by {who}. {e(cr.get("copyright", ""))}. '
                        "Independent study, not affiliated with or endorsed by the artist.")
        credit_full = (f'<h3>Credit</h3><p>Every painting analysed here is by {who} and remains '
                       f'\u00a9 {e(cr["artist"])}. The colour data was measured from photographs '
                       f'published at <a href="{e(src_url)}">{e(src_label)}</a>. '
                       "This is an independent study: it is not affiliated with or endorsed by the artist, "
                       "and it reproduces none of the paintings. To see the work, visit "
                       f"{who}'s site.</p>")
    else:
        credit_short = ""
        credit_full = f'<p>Source images: <a href="{e(src_url)}">{e(src_label)}</a>.</p>'
    page = TEMPLATE
    for k, v in {
        "{{TITLE}}": e(F.get("title", "Palette study")),
        "{{HEADLINE}}": e(F.get("headline", "")),
        "{{LEDE}}": e(F.get("lede", "")),
        "{{CREDIT_SHORT}}": credit_short,
        "{{CREDIT_FULL}}": credit_full,
        "{{CAPTION}}": e(F.get("hero_caption", "")),
        "{{N}}": str(P["n_images"]),
        "{{K}}": str(K),
        "{{PER}}": f"{P['composition']['colours_ge_1pct'][2]:.0f}",
        "{{FIELD}}": f"{P['composition']['largest_field'][2] * 100:.0f}%",
        "{{SVG}}": svg,
        "{{DATA}}": js,
        "{{SEARCH}}": e(f"An interactive colour style guide derived from {P['n_images']} artworks"
                        f"{' by ' + cr['artist'] if cr.get('artist') else ''}: "
                        f"{K} paints grouped by family, a what-goes-next-to-what explorer, an adjacency "
                        "heatmap, signature and avoided pairs, era profiles and CSS tokens. "
                        "Like a palette study or colour field guide, in flat colour blocks."),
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
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@500;600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;
--bg:light-dark(#ffffff,#171d33);--ink:light-dark(#1f1a21,#efe9f1);--mute:light-dark(#5d5460,#b9b0c4);
--line:light-dark(#e7e1e8,#2c3450);--hero:light-dark(#caa6c8,#502b54);--heroink:light-dark(#22172a,#f6eef7);
--acc:light-dark(#b8401c,#f08a5d);--card:light-dark(#f6f2f6,#1f2742);--deep:light-dark(#171d33,#0e1224);--deepink:#efe9f1}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:72px}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}
h1,h2,h3{font-family:Outfit,Inter,sans-serif;line-height:1.05;margin:0}
h1{font-size:clamp(34px,5vw,52px);font-weight:700}
h2{font-size:clamp(26px,3.4vw,38px);font-weight:600;margin-bottom:10px}
h3{font-size:19px;font-weight:600;line-height:1.25}
p{margin:0 0 12px;max-width:70ch}
a{color:inherit}
.band{padding-block:clamp(28px,4vw,64px);padding-left:max(5vw,16px);padding-right:max(5vw,16px)}
.wrap{max-width:1240px;margin:0 auto}
.hero{background:var(--hero);color:var(--heroink);padding-bottom:0}
.hero .wrap{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:clamp(20px,4vw,56px);align-items:end}
.hero .txt{padding-bottom:clamp(28px,4vw,64px)}
.lede{font-size:18px;margin-top:16px}
.credit{font-size:14px;margin-top:10px;opacity:.85}.credit:empty{display:none}
.figs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-top:26px}
.figs b{display:block;font:600 clamp(28px,3.6vw,40px)/1 Outfit,sans-serif}
.figs span{font-size:14px}
.art{margin:0}.art svg{display:block;width:100%;height:auto;max-height:62vh;object-fit:cover}
.art figcaption{font-size:13px;padding:8px 0 12px;opacity:.85}
nav.scroll{display:flex;gap:18px;border-bottom:1px solid var(--line);padding:12px max(5vw,16px);font-size:15px;white-space:nowrap;position:sticky;top:0;background:var(--bg);z-index:5}
nav a{text-decoration:none;color:var(--mute)}nav a:hover{color:var(--ink)}
@media(max-width:900px){nav.scroll{position:static}.hero .wrap{grid-template-columns:1fr}.figs{grid-template-columns:repeat(2,minmax(0,1fr))}}
.rules{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:28px 36px;margin-top:20px}
.rule p{color:var(--mute);margin-top:8px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chip{display:inline-flex;align-items:center;gap:6px;font-size:13px;border:1px solid var(--line);border-radius:99px;padding:3px 10px 3px 4px;background:none;color:inherit;cursor:pointer;min-height:30px}
.chip i{width:20px;height:20px;border-radius:50%;display:block}
.fam{display:grid;grid-template-columns:150px minmax(0,1fr);gap:16px;align-items:start;padding:14px 0;border-top:1px solid var(--line)}
.fam h3{font-size:16px}.fam small{color:var(--mute);display:block}
.sw{display:flex;flex-wrap:wrap;gap:8px}
.sw button{all:unset;cursor:pointer;display:flex;flex-direction:column;width:clamp(88px,10vw,124px);border-radius:6px;outline-offset:3px}
.sw button:focus-visible{outline:2px solid var(--acc)}
.sw .c{height:76px;border-radius:6px}
.sw .n{font-size:14px;font-weight:600;margin-top:6px}.sw .m{font-size:13px;color:var(--mute)}
.sw button[aria-pressed=true] .c{box-shadow:0 0 0 3px var(--bg),0 0 0 6px var(--acc)}
.explore{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:clamp(20px,4vw,48px);margin-top:16px}
.sel{border-radius:8px;padding:22px;min-height:180px;display:flex;flex-direction:column;justify-content:flex-end}
.sel b{font:600 32px/1 Outfit,sans-serif}.sel span{font-size:14px}
select{font:16px Inter,sans-serif;padding:10px;border-radius:6px;border:1px solid var(--line);background:var(--bg);color:var(--ink);min-height:44px;margin:12px 0;width:100%}
.rows{display:grid;gap:6px}
.row{display:grid;grid-template-columns:34px minmax(0,9em) minmax(0,1fr) 7.5em;gap:10px;align-items:center;font-size:14px}
.row i{height:26px;border-radius:4px;display:block}
.bar{height:12px;border-radius:3px;background:var(--line);overflow:hidden}.bar u{display:block;height:100%;background:var(--ink);opacity:.75}
.tag{font-size:12px;border-radius:99px;padding:1px 8px;white-space:nowrap}
.tag.s{background:var(--acc);color:#fff}.tag.a{border:1px solid var(--mute);color:var(--mute)}
.mx-wrap{overflow-x:auto;margin-top:18px}
.mx{display:grid;gap:1px;min-width:520px}
.mx div{aspect-ratio:1;border-radius:1px}
.mx .h{border-radius:2px}
.readout{font-size:14px;color:var(--mute);min-height:2.6em;margin-top:8px}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--mute);margin-top:6px}.legend i{display:inline-block;width:14px;height:14px;border-radius:2px;vertical-align:-2px;margin-right:6px}
.cols3{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:28px 40px;margin-top:14px}
.pair{display:grid;grid-template-columns:64px minmax(0,1fr);gap:12px;align-items:center;padding:7px 0;border-bottom:1px solid var(--line);font-size:14px}
.pair .p{display:flex;height:32px;border-radius:4px;overflow:hidden}.pair .p i{flex:1}
.pair small{display:block;color:var(--mute)}
.deep{background:var(--deep);color:var(--deepink)}
.deep p,.deep small{color:#c9c2d4}
.cmp{display:grid;gap:14px;margin-top:18px}
.cmp .r{display:grid;grid-template-columns:minmax(0,15em) minmax(0,1fr) 6.5em;gap:12px;align-items:center;font-size:14px}
.cmp .b{display:grid;gap:4px}.cmp .b u{display:block;height:10px;border-radius:2px}
.cmp .b u.re{background:#daab1b}.cmp .b u.nu{background:#87a7d1}
.dist{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:24px 40px;margin-top:22px}
.dist .cols{display:flex;gap:10px;align-items:flex-end;height:120px;border-bottom:1px solid #3a4466}
.dist .cols div{flex:1;display:flex;gap:2px;align-items:flex-end;height:100%}
.dist .cols u{flex:1;display:block}
.dist .lab{display:flex;gap:10px;font-size:13px}.dist .lab span{flex:1;text-align:center}
.stack{display:flex;height:64px;border-radius:6px;overflow:hidden;margin-top:12px}
.stack i{display:block;height:100%}
.era{display:grid;grid-template-columns:7.5em minmax(0,1fr);gap:12px;align-items:center;margin:10px 0}
.era .stack{height:38px;margin:0}
.era small{display:block;color:var(--mute)}
table{border-collapse:collapse;font-size:14px;width:100%}td,th{padding:7px 10px 7px 0;text-align:left;border-bottom:1px solid var(--line)}th{font-weight:600}
.scroll{overflow-x:auto}.scroll a{flex:none}
pre{background:var(--card);padding:16px;border-radius:6px;font-size:13px;line-height:1.5;max-height:360px;overflow:auto}
.copy{font:600 15px Inter,sans-serif;background:var(--ink);color:var(--bg);border:0;border-radius:6px;padding:10px 18px;min-height:44px;cursor:pointer}
.recipe{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:clamp(20px,4vw,48px)}
.recipe ol{padding-left:1.2em;margin:0}.recipe li{margin-bottom:8px}
footer{font-size:14px;color:var(--mute)}
footer ul{padding-left:1.1em}
footer h3+p{margin-bottom:22px}footer h3{color:var(--ink)}
@media(max-width:760px){.explore,.recipe{grid-template-columns:1fr}.fam{grid-template-columns:1fr}.cmp .r{grid-template-columns:minmax(0,1fr) 5.5em}.cmp .r .b{grid-column:1/-1;grid-row:2}.row{grid-template-columns:28px minmax(0,7em) minmax(0,1fr) 6.5em}}
@media(prefers-reduced-motion:no-preference){.sel{transition:background .2s}}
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
    <div><b>{{N}}</b><span>works analysed</span></div>
    <div><b>{{K}}</b><span>paints in the vocabulary</span></div>
    <div><b>{{PER}}</b><span>paints on a typical canvas</span></div>
    <div><b>{{FIELD}}</b><span>for the largest field</span></div>
   </div>
  </div>
  <figure class="art">{{SVG}}<figcaption>{{CAPTION}}</figcaption></figure>
 </div>
</header>
<nav class="scroll" aria-label="Sections"><a href="#rules">Rules</a><a href="#palette">Palette</a><a href="#next-to">Next to what</a><a href="#matrix">Matrix</a><a href="#pairs">Pairs</a><a href="#chance">Palette or placement</a><a href="#proportion">Proportions</a><a href="#eras">Eras</a><a href="#recipe">Recipe &amp; tokens</a></nav>

<section class="band" id="rules"><div class="wrap">
 <h2>The rules that beat chance</h2>
 <p>Each rule is tested against random canvases built from the same paints at the same proportions. Anything the palette produces on its own is left out.</p>
 <div class="rules" id="rulelist"></div>
</div></section>

<section class="band" id="palette" style="padding-top:0"><div class="wrap">
 <h2>The palette, by family</h2>
 <p>Swatch = the paint's mean colour across works; figures = mean share of canvas and number of works using it. Pick any swatch to see its neighbours.</p>
 <div id="fams"></div>
</div></section>

<section class="band" id="next-to" style="background:var(--card)"><div class="wrap">
 <h2>What goes next to what</h2>
 <p>Neighbours are ranked by how much of this paint's edge they take. The tag compares that with chance: <span class="tag s">signature</span> touches more than the two paints' areas predict (90% interval above 1, in 3 or more works); <span class="tag a">avoid</span> shares canvases but rarely touches.</p>
 <div class="explore">
  <div><label for="pick" style="font-size:14px">Paint</label><select id="pick"></select><div class="sel" id="selbox"></div></div>
  <div><h3>Most frequent neighbours</h3><div class="rows" id="nbrs" style="margin-top:10px"></div>
   <h3 style="margin-top:22px">Over-represented neighbours (lift)</h3><div class="rows" id="lifts" style="margin-top:10px"></div></div>
 </div>
</div></section>

<section class="band" id="matrix"><div class="wrap">
 <h2>Adjacency matrix</h2>
 <p>Every pair of paints used in at least 5 works. Colour shows placement lift: warm means they touch more than their areas predict, cool means less. Stronger tone means a larger share of all edges. Tap a cell.</p>
 <div class="legend"><span><i style="background:#c84b26"></i>touch more than chance</span><span><i style="background:#2f56a1"></i>touch less than chance</span><span><i style="background:var(--line)"></i>never touch</span></div>
 <div class="mx-wrap"><div class="mx" id="mx"></div></div>
 <div class="readout" id="readout">Tap a cell for the pair's numbers.</div>
</div></section>

<section class="band" id="pairs" style="padding-top:0"><div class="wrap">
 <h2>Signature, workhorse and avoided borders</h2>
 <div class="cols3">
  <div><h3>Signature neighbours</h3><div id="sig"></div></div>
  <div><h3>Most common borders</h3><div id="work"></div></div>
  <div><h3>Share a canvas, avoid touching</h3><div id="avoid"></div>
   <h3 style="margin-top:24px">Three-paint junctions</h3><div id="tri"></div></div>
 </div>
 <div class="cols3" style="margin-top:28px">
  <div><h3>Chosen together</h3><p style="font-size:14px;color:var(--mute)">Share canvases more than chance; placement aside.</p><div id="tog"></div></div>
  <div><h3>Kept apart</h3><p style="font-size:14px;color:var(--mute)">Rarely on the same canvas: substitutes, or different periods.</p><div id="apart"></div></div>
 </div>
</div></section>

<section class="band deep" id="chance"><div class="wrap">
 <h2>Is it the palette or the placement?</h2>
 <p>Real canvases (gold) against 2,000 random canvases (blue) with the same number of paints and the same area profile, drawn from this palette. Where the bars match, the habit comes free with the palette. Only the dark-anchor and neutral counts clearly beat it.</p>
 <div class="cmp" id="cmp"></div>
 <div class="dist" id="dist"></div>
</div></section>

<section class="band" id="proportion"><div class="wrap">
 <h2>Proportions of a typical canvas</h2>
 <p id="proptext"></p>
 <div class="stack" id="profile"></div>
 <div class="scroll" style="margin-top:20px"><table id="comp"></table></div>
</div></section>

<section class="band" id="eras" style="padding-top:0"><div class="wrap">
 <h2>How the palette moves by year</h2>
 <p>Mean share of canvas for each year's eight leading paints; the rest are grouped as other.</p>
 <div id="eralist"></div>
</div></section>

<section class="band" id="recipe" style="background:var(--card)"><div class="wrap recipe">
 <div><h2>Recipe</h2>
  <ol id="steps">
   <li>Choose 8 paints (7–10), with lilac or ochre as the hub.</li>
   <li>Use exactly one dark anchor, covering 10–25% of the canvas.</li>
   <li>Give one field 25–35% of the surface; three fields take about two-thirds.</li>
   <li>Set each saturated paint against a dusty pastel.</li>
   <li>Ladder cool hues in 2–3 values; don't ladder warm ones.</li>
   <li>Separate cerulean from lilac and golden yellow with a third paint.</li>
   <li>Bring in neutrals only as bone with warm black, as line or pattern.</li>
  </ol>
 </div>
 <div><h2>Tokens</h2><p style="font-size:14px;color:var(--mute)">Paints seen in 2 or more works, as CSS custom properties.</p>
  <button class="copy" id="copy" type="button">Copy CSS</button> <span id="copied" style="font-size:14px;color:var(--mute)"></span>
  <pre id="tokens"></pre></div>
</div></section>

<footer class="band"><div class="wrap">
 {{CREDIT_FULL}}
 <h3>Method and caveats</h3>
 <ul id="cav"></ul>
 <p>This study shows derived colour data and original generated shapes only. Pipeline: CIELAB k-means per work, wall and mat removal, ΔE2000 merge into a shared palette, boundary counts at a 3 px offset, an area-only null model, and bootstrap intervals.</p>
</div></footer>

<script>
{
const D={{DATA}};
const C=D.colors, K=C.length;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const byName=Object.fromEntries(C.map(c=>[c.name,c]));
const pct=v=>(v*100).toFixed(v<0.1?1:0)+'%';
const famOrder=['violet-magenta','yellow-earth','red-pink','teal-green','blue','dark-anchor','neutral'];
const famLabel={'violet-magenta':'Violet & magenta','yellow-earth':'Yellow & earth','red-pink':'Red & pink','teal-green':'Teal & green','blue':'Blue','dark-anchor':'Dark anchors','neutral':'Neutrals'};
const fams=[...new Set([...famOrder,...C.map(c=>c.family)])].filter(f=>C.some(c=>c.family===f));
const ordered=fams.flatMap(f=>C.filter(c=>c.family===f).sort((a,b)=>b.area_share-a.area_share));
const ink=h=>{const n=parseInt(h.slice(1),16),r=n>>16,g=n>>8&255,b=n&255;return (0.299*r+0.587*g+0.114*b)>150?'#1f1a21':'#ffffff'};
const sigSet=new Set(D.sig.map(r=>r.a+'-'+r.b)), avSet=new Set(D.avoid.map(r=>r.a+'-'+r.b));
const key=(a,b)=>Math.min(a,b)+'-'+Math.max(a,b);
const tag=(a,b)=>sigSet.has(key(a,b))?'<span class="tag s">signature</span>':avSet.has(key(a,b))?'<span class="tag a">avoid</span>':'';

document.getElementById('rulelist').innerHTML=D.rules.map(r=>`<div class="rule"><h3>${esc(r.title)}</h3><p>${esc(r.body)}</p><div class="chips">${(r.chips||[]).filter(n=>byName[n]).map(n=>`<button class="chip" data-id="${byName[n].id}" type="button"><i style="background:${byName[n].hex}"></i>${esc(n)}</button>`).join('')}</div></div>`).join('');

document.getElementById('fams').innerHTML=fams.map(f=>{const cs=C.filter(c=>c.family===f).sort((a,b)=>b.area_share-a.area_share);const tot=cs.reduce((s,c)=>s+c.area_share,0);
 return `<div class="fam"><div><h3>${esc(famLabel[f]||f)}</h3><small>${pct(tot)} of all canvas</small></div><div class="sw">${cs.map(c=>`<button type="button" data-id="${c.id}" aria-pressed="false" title="${esc(c.name)} ${c.hex}"><span class="c" style="background:${c.hex}"></span><span class="n">${esc(c.name)}</span><span class="m">${c.hex} · ${pct(c.area_share)} · ${c.image_count} works</span></button>`).join('')}</div></div>`}).join('');

const pick=document.getElementById('pick');
pick.innerHTML=ordered.map(c=>`<option value="${c.id}">${esc(c.name)} (${c.hex})</option>`).join('');
function select(id,scroll){
 id=+id;const c=C[id];pick.value=id;
 document.querySelectorAll('.sw button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.id===id));
 const sb=document.getElementById('selbox');sb.style.background=c.hex;sb.style.color=ink(c.hex);
 sb.innerHTML=`<b>${esc(c.name)}</b><span>${c.hex} · L* ${c.lch[0].toFixed(0)} C* ${c.lch[1].toFixed(0)} h ${c.lch[2].toFixed(0)}° · in ${c.image_count} of ${D.n} works · ${esc(c.role)}</span>`;
 const row=D.trans[id].map((p,j)=>({j,p})).filter(o=>o.j!==id&&o.p>0).sort((a,b)=>b.p-a.p).slice(0,10);
 const mx=row.length?row[0].p:1;
 document.getElementById('nbrs').innerHTML=row.map(o=>`<div class="row"><i style="background:${C[o.j].hex}"></i><span>${esc(C[o.j].name)}</span><span class="bar"><u style="width:${o.p/mx*100}%"></u></span><span>${pct(o.p)} ${tag(id,o.j)}</span></div>`).join('');
 const lf=C.map((_,j)=>j).filter(j=>j!==id&&D.nadj[id][j]>=3).map(j=>({j,l:D.lift[id][j]})).sort((a,b)=>b.l-a.l).slice(0,6);
 const ml=Math.max(...lf.map(o=>o.l),1);
 document.getElementById('lifts').innerHTML=lf.length?lf.map(o=>`<div class="row"><i style="background:${C[o.j].hex}"></i><span>${esc(C[o.j].name)}</span><span class="bar"><u style="width:${Math.min(o.l/ml,1)*100}%"></u></span><span>${o.l.toFixed(2)}× ${tag(id,o.j)}</span></div>`).join(''):'<p style="font-size:14px">Too few works to say.</p>';
 if(scroll)document.getElementById('next-to').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
}
pick.addEventListener('change',()=>select(pick.value));
document.addEventListener('click',ev=>{const b=ev.target.closest('.sw button,.chip');if(b)select(b.dataset.id,true)});

const M=ordered.filter(c=>c.image_count>=D.minimg);
const mxEl=document.getElementById('mx');
mxEl.style.gridTemplateColumns=`repeat(${M.length+1},minmax(0,1fr))`;
let maxS=0;M.forEach(a=>M.forEach(b=>{if(a.id!==b.id)maxS=Math.max(maxS,D.share[a.id][b.id])}));
const cell=(a,b)=>{if(a.id===b.id)return `<div style="background:${a.hex};opacity:.35"></div>`;
 const s=D.share[a.id][b.id];if(s<=0)return `<div data-a="${a.id}" data-b="${b.id}" style="background:var(--line)"></div>`;
 const l=Math.log2(D.lift[a.id][b.id]),t=Math.min(Math.abs(l)/1.6,1),w=0.25+0.75*Math.sqrt(s/maxS);
 const rgb=l>0?'200,75,38':'47,86,161';return `<div data-a="${a.id}" data-b="${b.id}" style="background:rgba(${rgb},${(0.12+0.88*t*w).toFixed(2)})"></div>`};
mxEl.innerHTML='<div></div>'+M.map(c=>`<div class="h" style="background:${c.hex}" title="${esc(c.name)}"></div>`).join('')+M.map(a=>`<div class="h" style="background:${a.hex}" title="${esc(a.name)}"></div>`+M.map(b=>cell(a,b)).join('')).join('');
mxEl.addEventListener('click',ev=>{const d=ev.target.closest('[data-a]');if(!d)return;const a=+d.dataset.a,b=+d.dataset.b;
 document.getElementById('readout').innerHTML=`<b style="color:var(--ink)">${esc(C[a].name)} + ${esc(C[b].name)}</b>: ${(D.share[a][b]*100).toFixed(2)}% of all edges · placement lift ${D.lift[a][b].toFixed(2)}× · co-occurrence lift ${D.co[a][b].toFixed(2)}× · touch in ${D.nadj[a][b]} works ${tag(a,b)}`});

const pairRow=(r,txt)=>`<div class="pair"><span class="p"><i style="background:${r.hex[0]}"></i><i style="background:${r.hex[1]}"></i></span><span>${esc(r.names[0])} + ${esc(r.names[1])}<small>${txt(r)}</small></span></div>`;
document.getElementById('sig').innerHTML=D.sig.slice(0,12).map(r=>pairRow(r,r=>`${r.lift.toFixed(2)}× [${r.lift_ci90[0]}–${r.lift_ci90[1]}] · ${r.images_adjacent} works`)).join('');
document.getElementById('work').innerHTML=D.work.slice(0,12).map(r=>pairRow(r,r=>`${(r.share*100).toFixed(2)}% of edges · ${r.lift.toFixed(2)}×`)).join('');
document.getElementById('avoid').innerHTML=D.avoid.map(r=>pairRow(r,r=>`${r.lift.toFixed(2)}× [${r.lift_ci90[0]}–${r.lift_ci90[1]}] · together in ${r.images_cooccur} works`)).join('')||'<p>None with enough evidence.</p>';
document.getElementById('tri').innerHTML=D.triads.map(t=>`<div class="pair"><span class="p">${t.hex.map(h=>`<i style="background:${h}"></i>`).join('')}</span><span>${t.names.map(esc).join(' · ')}<small>${t.images} works</small></span></div>`).join('');
document.getElementById('tog').innerHTML=D.together.slice(0,8).map(r=>pairRow(r,r=>`co-occurrence ${r.cooccur_lift.toFixed(2)}× [${r.cooccur_ci90[0]}–${r.cooccur_ci90[1]}]`)).join('');
document.getElementById('apart').innerHTML=D.apart.slice(0,8).map(r=>pairRow(r,r=>`co-occurrence ${r.cooccur_lift.toFixed(2)}× [${r.cooccur_ci90[0]}–${r.cooccur_ci90[1]}]`)).join('');

const S=D.sel, mets=[['iso_luminant_pair_share','Equal-value pairs (ΔL < 8)',v=>pct(v)],['complementary_pair_share','Complementary pairs',v=>pct(v)],['analogous_pair_share','Analogous pairs',v=>pct(v)],['mean_pair_dE2000','Mean colour difference (ΔE00)',v=>v.toFixed(1)],['lightness_range','Lightness range (L*)',v=>v.toFixed(0)],['hue_families','Hue families per canvas',v=>v.toFixed(0)],['warm_area','Warm share of area',v=>pct(v)]].filter(m=>S[m[0]]);
document.getElementById('cmp').innerHTML=mets.map(([k,l,f])=>{const r=S[k],mx=Math.max(r.real_mean,r.null_mean)*1.1||1;
 return `<div class="r"><span>${l}</span><span class="b"><u class="re" style="width:${r.real_mean/mx*100}%"></u><u class="nu" style="width:${r.null_mean/mx*100}%"></u></span><span>${f(r.real_mean)} vs ${f(r.null_mean)}</span></div>`}).join('');
const cd=S.count_distributions;
if(cd){const box=(t,o)=>{const m=Math.max(...o.real,...o.null);return `<div><h3>${t}</h3><div class="cols" style="margin-top:12px">${cd.bins.map((_,i)=>`<div><u style="height:${o.real[i]/m*100}%;background:#daab1b"></u><u style="height:${o.null[i]/m*100}%;background:#87a7d1"></u></div>`).join('')}</div><div class="lab">${cd.bins.map((b,i)=>`<span>${b}<br><small>${pct(o.real[i])} / ${pct(o.null[i])}</small></span>`).join('')}</div></div>`};
 document.getElementById('dist').innerHTML=box('Dark fields per canvas (L* < 28)',cd.dark_fields_L_lt_28)+box('Light or mid neutral fields per canvas',cd.neutral_fields_C_lt_10)}

const prof=D.profile, ptot=prof.reduce((s,v)=>s+v,0), heroCols=[...new Set([...document.querySelectorAll('.art svg [fill]')].map(e=>e.getAttribute('fill')))];
document.getElementById('profile').innerHTML=prof.map((v,i)=>`<i title="${pct(v/ptot)}" style="width:${v/ptot*100}%;background:${heroCols[i%heroCols.length]||'#888'}"></i>`).join('');
document.getElementById('proptext').textContent=`Median share by rank across all works: the largest field takes ${pct(prof[0]/ptot)}, the top three ${pct((prof[0]+(prof[1]||0)+(prof[2]||0))/ptot)}, and ${Math.max(prof.length-3,0)} smaller paints share the rest. Colours here are just the hero composition's paints, in rank order.`;
const cp=D.comp, q=v=>v.map(x=>x<1.5?pct(x):(+x).toFixed(0)).join(' · ');
document.getElementById('comp').innerHTML='<tr><th>Per canvas</th><th>p10 · p25 · median · p75 · p90</th></tr>'+[['Paints covering ≥1%','colours_ge_1pct'],['Largest field','largest_field'],['Top three fields','top3_fields'],['Connected regions','regions'],['Mean lightness (L*)','mean_lightness'],['Mean chroma (C*)','mean_chroma']].map(([l,k])=>`<tr><td>${l}</td><td>${q(cp[k])}</td></tr>`).join('');

const years=[...new Set(C.flatMap(c=>Object.keys(c.by_year)))].sort();
document.getElementById('eralist').innerHTML=years.map(y=>{const top=C.map(c=>({c,v:c.by_year[y]||0})).sort((a,b)=>b.v-a.v);const t8=top.slice(0,8),rest=top.slice(8).reduce((s,o)=>s+o.v,0);const tot=t8.reduce((s,o)=>s+o.v,0)+rest;
 return `<div class="era"><span><b>${esc(y)}</b><small>${esc(t8.slice(0,3).map(o=>o.c.name).join(', '))}</small></span><div class="stack">${t8.map(o=>`<i title="${esc(o.c.name)} ${pct(o.v)}" style="width:${o.v/tot*100}%;background:${o.c.hex}"></i>`).join('')}<i title="other" style="width:${rest/tot*100}%;background:var(--line)"></i></div></div>`}).join('');

const tok=':root {\n'+fams.map(f=>`  /* ${famLabel[f]||f} */\n`+C.filter(c=>c.family===f&&c.image_count>=2).sort((a,b)=>b.area_share-a.area_share).map(c=>`  --${c.name.replace(/\s+/g,'-')}: ${c.hex};`).join('\n')).join('\n')+'\n}';
document.getElementById('tokens').textContent=tok;
document.getElementById('copy').addEventListener('click',()=>{navigator.clipboard.writeText(tok).then(()=>document.getElementById('copied').textContent='Copied',()=>document.getElementById('copied').textContent='Copy blocked here: select the text below')});
document.getElementById('cav').innerHTML=D.caveats.map(c=>`<li>${esc(c)}</li>`).join('');
select((byName['lilac']||ordered[0]).id);
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
