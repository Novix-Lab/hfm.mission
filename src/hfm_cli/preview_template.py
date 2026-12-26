"""Single-file offline HTML template for `hfm mission preview` / `hfm preview`."""

from __future__ import annotations

import html
import json
from typing import Any


def safe_json_for_script(payload: dict[str, Any]) -> str:
    """Keep the HTML tokenizer out of both closing tags and script comment states."""
    try:
        raw = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    except ValueError:
        # Invalid TOML scores (nan/inf) must not prevent inspection of lint errors.
        finite = json.loads(json.dumps(payload), parse_constant=lambda _: None)
        raw = json.dumps(finite, ensure_ascii=False)
    return (
        raw.replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_preview_html(payload: dict[str, Any]) -> str:
    slug = (payload.get("mission") or {}).get("slug")
    title = (payload.get("live") or {}).get("title") or slug or "HFM Mission"
    page_title = html.escape(f"{title} — HFM Mission Preview ({slug or 'mission'})")
    # Substitute each token only in the template, never in author-supplied text.
    head, _, tail = HTML_TEMPLATE.partition("__HFM_MISSION_JSON__")
    return head.replace("__HFM_PAGE_TITLE__", page_title) + safe_json_for_script(payload) + tail


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; script-src-attr 'none'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'">
<title>__HFM_PAGE_TITLE__</title>
<link rel="icon" href="data:,">
<style>
/* Paper is also the print palette. */
:root {
  color-scheme:light;
  --bg:#f5f4ee; --s1:#fbfbf8; --s2:#efeee6; --hover:#e7ebdf;
  --rule:#d5d8ce; --strong:#bcc3b5; --edge:#9baa91;
  --ink:#141914; --body:#2c342d; --muted:#5f6860; --faint:#758073;
  --lime:#4c741a; --wash:rgba(76,116,26,.09); --teal:#167660; --def:#246f79;
  --blue:#265fa1; --or:#0977a9; --purple:#7353bb; --gold:#926014; --red:#af4630; --pink:#ae3375;
  --slash:#111314; --period:#7aa835;
  --serif:'Iowan Old Style','Palatino Linotype','Book Antiqua',Georgia,'Songti SC','Noto Serif SC',serif;
  --sans:-apple-system,BlinkMacSystemFont,'Inter','Segoe UI','PingFang SC','Hiragino Sans GB','Noto Sans SC',sans-serif;
  --mono:'JetBrains Mono','SFMono-Regular',ui-monospace,Menlo,Consolas,monospace;
  --pad:clamp(18px,1.9vw,32px); --bar:52px;
}
@media screen {
  :root[data-theme=dark] {
    color-scheme:dark;
    --bg:#070809; --s1:#0b100d; --s2:#101612; --hover:#151d17;
    --rule:#222b24; --strong:#303d33; --edge:#3f5242;
    --ink:#f6f7f1; --body:#c5ccc3; --muted:#909790; --faint:#69736b;
    --lime:#9ac554; --wash:rgba(154,197,84,.11); --teal:#56c2a8; --def:#63b3b8;
    --blue:#68a4e8; --or:#38bdf8; --purple:#a78bfa; --gold:#d8ab54; --red:#e38f7b; --pink:#f472b6;
    --slash:#f2f3eb; --period:#9ac554;
  }
}
* { box-sizing:border-box; scrollbar-width:thin; scrollbar-color:var(--strong) transparent }
html { scroll-padding-top:calc(var(--bar) + 16px) }
body {
  margin:0; font:14px/1.55 var(--sans); color:var(--body); background:var(--bg);
  overflow-wrap:anywhere; font-variant-numeric:tabular-nums; -webkit-font-smoothing:antialiased;
}
::selection { background:var(--lime); color:var(--bg) }
main { width:min(90%,1480px); margin:auto }
section,footer,div,aside,article,nav,details,dl,figure,dd { min-width:0 }
h1,h2,h3,h4,figure,dl,dd,p,ol,ul,pre { margin:0 }
h1,h2,h3,h4,strong { color:var(--ink) }
h1,h2 { font:400 36px/1.13 var(--serif); letter-spacing:-.028em; text-wrap:balance }
h3 { font-size:16px; font-weight:550; line-height:1.4; letter-spacing:-.018em }
h4 { font-size:14px; font-weight:550 }
a { color:var(--lime); text-underline-offset:3px }
a:hover { color:var(--ink) }
svg { display:block; max-width:100% }
button,input { font:inherit; color:inherit; min-width:0 }
button,summary { cursor:pointer; user-select:none }
button {
  display:inline-flex; align-items:center; justify-content:center; gap:7px; padding:6px 11px;
  border:1px solid var(--strong); background:transparent; border-radius:4px;
  font-size:12px; line-height:1.4; white-space:nowrap; transition:background .14s,border-color .14s,color .14s;
}
button:hover,summary:hover { color:var(--ink); background:var(--hover); border-color:var(--edge) }
button:active { transform:translateY(1px) }
button:disabled { opacity:.5; cursor:default }
:focus-visible { outline:2px solid var(--lime); outline-offset:2px }
summary { list-style:none; display:flex; align-items:center; gap:10px }
summary::-webkit-details-marker { display:none }
summary::before { content:""; width:6px; height:6px; border:solid currentColor; border-width:1px 1px 0 0; transform:rotate(45deg); flex:none }
details[open]>summary::before { transform:rotate(135deg) }
code,pre,kbd,.mono,.cap,.pill,.index,.serial { font-family:var(--mono); font-variant-ligatures:none }
small,.small { font-size:12px }
.muted,small { color:var(--muted) }
.lime,.pass,.formal { color:var(--lime) }
.warn,.barrier { color:var(--gold) }
.fail,.refuted { color:var(--red) }
.negative { color:var(--pink) }
.open { color:var(--blue) }
.informal { color:var(--teal) }
.definition { color:var(--def) }
.decomposed { color:var(--purple) }
.ic { width:16px; height:16px; flex:none; stroke:currentColor; fill:none; stroke-width:1.6; stroke-linejoin:round; stroke-linecap:round }
.row,.between,.tools,.flex,.cap,.pill,.seg,.find { display:flex; align-items:center; gap:9px }
.between { justify-content:space-between }
.between,.flex,.tools { flex-wrap:wrap }
.tools { gap:6px }
.grow { flex:1; min-width:0 }
.cap,.pill,.index,.serial { font-size:11px; line-height:1.45; font-weight:500; letter-spacing:.09em; text-transform:uppercase }
.cap { color:var(--muted) }
.cap .ic { height:15px; width:15px }
.pill {
  display:inline-flex; gap:6px; font-size:10.5px; letter-spacing:.055em; padding:3px 8px;
  border:1px solid var(--strong); border-radius:3px; max-width:100%;
}
.pill.tone,.tag[aria-pressed=true] {
  border-color:color-mix(in srgb,currentColor 29%,transparent);
  background:color-mix(in srgb,currentColor 8%,transparent);
}
.dot { display:inline-block; width:6px; height:6px; flex:none; border-radius:50%; background:currentColor }
.pill .ic { width:13px; height:13px }
.seg { display:inline-flex; gap:0; border:1px solid var(--strong); padding:2px; border-radius:5px; background:var(--bg) }
.seg button { border:0; padding:4px 9px; color:var(--muted); border-radius:3px }
.seg button[aria-pressed=true] { color:var(--ink); background:var(--hover) }
.plain { border-color:transparent; padding:6px; color:var(--muted) }
.tag { padding:4px 9px; color:var(--muted); border-radius:14px; font-size:11.5px; border-color:var(--rule) }
.tag[aria-pressed=true],.success { color:var(--lime) }
.find { background:var(--bg); border:1px solid var(--strong); border-radius:4px; padding:7px 10px; color:var(--muted) }
.find:focus-within { border-color:var(--lime) }
.find input { outline:0; border:0; background:transparent; width:100%; font-size:13px; padding:0; color:var(--ink) }
.find input::placeholder { color:var(--muted) }
.ellipsis { white-space:nowrap; text-overflow:ellipsis; overflow:hidden; min-width:0 }
.blank { color:var(--muted); font-size:13px; padding:20px 0 }
.notice { color:var(--gold); padding:12px 16px; background:color-mix(in srgb,var(--gold) 7%,transparent); font-size:13px }
#toast {
  position:fixed; bottom:26px; left:50%; z-index:40; transform:translate(-50%,10px); opacity:0;
  background:var(--s2); border:1px solid var(--edge); border-radius:4px;
  box-shadow:0 8px 26px #0002; color:var(--ink); pointer-events:none; padding:10px 18px; transition:.18s;
}
#toast.show { opacity:1; transform:translate(-50%,0) }

/* Masthead and section dividers */
#bar { position:sticky; top:0; z-index:20; border-bottom:1px solid var(--rule); background:var(--s1) }
.mast {
  height:calc(var(--bar) - 1px); padding:0 clamp(16px,2.2vw,42px); display:grid;
  grid-template-columns:minmax(0,1fr) auto minmax(300px,.78fr); align-items:center; gap:20px;
}
.mark { width:29px; height:29px; flex:none }
.brand { text-decoration:none; color:var(--ink); gap:11px; flex:none }
.brand b { font:600 12px var(--mono); letter-spacing:.07em }
.brand i { font-style:normal; color:var(--lime) }
.origin { gap:10px; font-size:11px; color:var(--muted); white-space:nowrap }
.origin .slug { padding-left:14px; border-left:1px solid var(--strong); margin-left:4px }
.origin .pill { flex:none; font-size:10px; padding:2px 6px }
#jumps { display:flex; gap:clamp(13px,1.5vw,28px); height:100% }
#jumps a { position:relative; display:flex; align-items:center; font-size:12px; color:var(--muted); text-decoration:none; white-space:nowrap }
#jumps a:is(:hover,[aria-current]) { color:var(--ink) }
#jumps a[aria-current]::after { content:""; height:2px; background:var(--lime); position:absolute; inset:auto 0 -1px }
#menu,.mobile-source { display:none }
.actions { gap:6px; justify-content:flex-end }
.actions button { color:var(--body) }
.actions .seg button { font:11px/1.45 var(--mono); padding:3px 8px; color:var(--muted) }
.actions .seg button[aria-pressed=true] { color:var(--lime); background:var(--wash) }
.actions .pill { margin-right:6px; white-space:nowrap; border-radius:20px; padding:4px 10px; text-decoration:none }
[data-theme=dark] .i-moon,[data-theme=light] .i-sun { display:none }
.band { padding-top:clamp(42px,4vw,68px) }
.heading { margin-bottom:22px; display:flex; align-items:center; gap:16px; flex-wrap:wrap }
.heading h2 { font-size:clamp(28px,2.45vw,38px) }
.index { color:var(--lime); font-size:13px; letter-spacing:.04em; align-self:center }
.rule { height:1px; background:var(--rule); position:relative; flex:1; min-width:24px }
.rule::after { content:"+"; font:15px/1 var(--mono); color:var(--faint); position:absolute; right:0; top:-7px }
.frame { background:var(--s1); border:1px solid var(--rule); border-radius:5px }
.panel-head { min-height:62px; padding:14px var(--pad); border-bottom:1px solid var(--rule) }
.panel-head .ic,h3 .ic { color:var(--lime); width:18px; height:18px }
.panel-body { padding:0 var(--pad) }
.duo { display:grid; grid-template-columns:1.1fr 1fr; gap:20px }
.details { display:grid; grid-template-columns:1fr 1fr; gap:clamp(26px,5vw,84px); padding-top:32px }
.details h3 { padding-bottom:14px; border-bottom:1px solid var(--strong) }
.kv { font-size:13px; margin:0 }
.kv>div { display:grid; grid-template-columns:minmax(105px,36%) 1fr; gap:14px; align-items:baseline; padding:8px 0; border-bottom:1px solid var(--rule) }
.kv dt { color:var(--muted) }
.kv dd { color:var(--ink); font:12px/1.55 var(--mono) }
.kv>div:last-child { border:0 }

/* Dossier */
#overview { padding-top:clamp(34px,3.7vw,64px) }
.dossier { display:grid; grid-template-columns:minmax(0,1.92fr) minmax(320px,1fr); gap:30px clamp(28px,4.5vw,78px); align-items:center }
.classify { gap:8px; margin-bottom:25px }
.classify .pill { padding:4px 9px }
.classify .dept { color:var(--lime); background:var(--wash); border-color:transparent }
.classify .dept::before { content:""; background:currentColor; width:5px; height:5px }
h1 { font-size:clamp(41px,4.05vw,68px); line-height:1.065; letter-spacing:-.037em }
#overview h1 em { color:var(--body); font-weight:400; font-size:.87em; display:block; margin-top:.06em }
.dek { margin-top:18px; font-size:clamp(16px,1.19vw,19px); line-height:1.58; max-width:74ch; text-wrap:pretty }
.plate { position:relative; align-self:stretch; min-height:172px; color:var(--lime) }
.plate svg { position:absolute; width:100%; height:100%; inset:0 }
.abstract { display:grid; gap:18px; background:var(--s1); padding:21px var(--pad); border:1px solid var(--rule); border-radius:4px; align-self:stretch; align-content:center }
.abstract .cap { color:var(--lime); font-size:11.5px }
.abstract p { margin-top:7px; font-size:15px; line-height:1.68; text-wrap:pretty }
.abstract .why { padding-left:16px; border-left:2px solid var(--lime) }
.why p { font-size:14px }
.abstract button { padding:2px 8px; font-size:11px; font-family:var(--mono) }
.abstract .secondary { border-top:1px solid var(--rule); padding-top:10px; color:var(--muted); font-size:14px }
.rail { align-self:stretch; display:flex; flex-direction:column; justify-content:center }
.rail>.cap { padding-bottom:10px; border-bottom:1px solid var(--strong) }
.rail .kv>div { grid-template-columns:minmax(86px,29%) 1fr; padding:6px 0; gap:10px }
.rail .kv dd { font-family:var(--sans); font-size:13px }
.rail .tools { gap:4px }
.rail .pill { text-transform:none; letter-spacing:0; font-size:11px; padding:1px 6px; color:var(--body) }
.hash { padding:0; gap:9px; font:12px var(--mono); letter-spacing:.035em }
.hash .ic { height:13px; width:13px }
.kpis { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); margin-top:32px; border-block:1px solid var(--strong); background:var(--s1) }
.kpi { padding:21px clamp(14px,1.6vw,28px); border-right:1px solid var(--rule); display:flex; flex-flow:column; gap:10px }
.kpi:last-child { border:0 }
.kpi .cap { letter-spacing:.065em; gap:7px }
.readout { color:var(--ink); font:500 clamp(23px,2vw,32px)/1.16 var(--mono); letter-spacing:-.05em; margin:auto 0 0 }
.readout.text { font-size:clamp(15px,1.25vw,21px); letter-spacing:-.03em }
.readout.spec { font-size:clamp(13px,1.04vw,17px); letter-spacing:-.04em }
.kpi .sub { font:12px/1.6 var(--mono); color:var(--muted) }
.kpi .pill { font-size:10px; padding:1px 6px }
.sub .up { margin-right:6px }
.kpi .sub .ic { width:14px; height:14px }
.resolution { display:flex; height:4px; margin-top:7px; background:var(--strong); gap:2px }
.resolution i { background:currentColor }

/* Checks, calibrated scale and contract */
.test { display:grid; grid-template-columns:24px 1fr auto; gap:12px; align-items:start; border-bottom:1px solid var(--rule); padding:16px 0 }
.test:last-child { border:0 }
.test .ic { height:20px; width:20px; margin-top:1px }
.test p { color:var(--muted); font-size:13px; margin-top:4px }
.test code { color:var(--body); font-size:12px }
.test .result { font:12px var(--mono); text-align:right; line-height:1.9 }
.report { display:flex; flex-direction:column }
.stamp { margin-top:auto; padding:13px var(--pad); border-top:1px solid var(--rule); color:var(--muted); font:11px/1.55 var(--mono) }
.no-report { display:grid; place-content:center; flex:1; gap:16px; padding:30px var(--pad); min-height:220px }
.no-report>.ic { width:32px; height:32px; color:var(--muted) }
.counter { padding:14px var(--pad); border-bottom:1px solid var(--rule) }
.lints { max-height:460px; overflow:auto }
.check { padding:15px var(--pad); border-bottom:1px solid var(--rule); font-size:13px }
.check p { color:var(--body); margin-top:7px }
.check code { font-size:12px }
.check .mono { font-size:11.5px }
.lints summary,.ledger>summary { padding:16px var(--pad); font-size:13px }
.lints .pass { padding-block:9px }
.lints .pass p { margin-top:3px; color:var(--muted); font-size:12px }
.lints .blank { padding-inline:var(--pad) }
.ladder { padding:12px var(--pad) 20px }
.ladder svg { width:100%; font:12px var(--mono) }
.ladder text { fill:currentColor }
.ladder .value { font-weight:500; font-size:17px }
.legend { gap:12px 22px; font-size:12px; color:var(--muted) }
.swatch { width:12px; height:9px; border:1px solid currentColor; display:inline-block; background:color-mix(in srgb,currentColor 18%,transparent) }
.seeds { padding:0; list-style:none; counter-reset:seed }
.seeds li { display:flex; gap:20px; padding:18px 0; border-bottom:1px solid var(--rule); font:19px/1.5 var(--serif) }
.seeds li::before { counter-increment:seed; content:counter(seed,decimal-leading-zero); color:var(--lime); font:12px/2 var(--mono) }

/* Progress map */
.map-head,.filters,.map-key { padding:14px 18px; border-bottom:1px solid var(--rule) }
.map-head .find { flex:1; max-width:400px; min-width:min(270px,100%) }
.zoom button { font:14px/1 var(--mono); padding:7px 10px }
.zoom #percent,.zoom .fit { font-size:12px; padding-block:8px }
.filters { display:grid; gap:10px }
.filter-line { display:flex; gap:12px; align-items:baseline }
.filter-line>.cap { width:94px; flex:none }
.filter-line .tag { gap:6px; max-width:100%; white-space:normal; overflow-wrap:anywhere }
.filter-line .dot { width:7px; height:7px }
.map-key { font-size:11.5px; gap:8px 17px; border-top:1px solid var(--rule); border-bottom:0 }
.map-key svg { flex:none }
.map-layout { display:flex; height:clamp(460px,67vh,760px); background:var(--bg) }
#viewport { position:relative; flex:1; min-width:0; overflow:hidden }
#map { width:100%; height:100%; cursor:grab; touch-action:none; user-select:none }
#map.drag { cursor:grabbing }
#map text { pointer-events:none; fill:currentColor }
#map .lane { font:600 12px var(--sans) }
#map .micro { font:10px var(--mono); letter-spacing:.05em }
.node { cursor:pointer; outline:none }
.node .card { fill:var(--s2); stroke:var(--strong) }
.node .title { font:500 12.5px var(--sans); color:var(--ink) }
.node:is(:hover,:focus-visible,.chosen,.match) .card { fill:var(--hover); stroke:currentColor; stroke-width:1.8px }
.node.chosen .card { stroke-width:2.5px }
.node.chosen .title { font-weight:600 }
.route,.gate,.node { transition:opacity .15s }
.route { color:var(--faint); fill:none; stroke:currentColor; stroke-width:1.25; opacity:.75 }
.route .hit { stroke:transparent; stroke-width:13; pointer-events:stroke }
.route.negative { color:var(--pink); stroke-dasharray:7 4 }
.route.blocked { color:var(--gold); stroke-dasharray:5 4 }
.route.conjecture { color:var(--blue); stroke-dasharray:2 4 }
.route .twin { stroke:var(--pink); stroke-dashoffset:4 }
.route.lit,.route:hover,.route.tracing { opacity:1; stroke-width:2.35 }
.route.lit.direct,.route.direct:hover,.route.tracing.direct { color:var(--lime) }
.dim { opacity:.22 }
.node.dim:hover,.node.dim:focus-visible,.route.dim:hover,.tracing.dim { opacity:1 }
#mini { position:absolute; left:14px; bottom:14px; width:auto; height:auto; max-width:min(25%,154px); max-height:32%; background:var(--s1); border:1px solid var(--strong); border-radius:3px; cursor:crosshair; touch-action:none }
.map-info { padding:10px 18px; font-size:12px; border-top:1px solid var(--rule); color:var(--muted) }
#inspector { width:clamp(315px,29%,435px); background:var(--s1); border-left:1px solid var(--strong); overflow:auto; font-size:13px; overscroll-behavior:contain }
#inspector:empty,#mini[hidden] { display:none }
.dock { position:sticky; top:0; background:var(--s2); padding:9px 18px; border-bottom:1px solid var(--rule); z-index:2 }
.inspect { padding:18px; border-bottom:1px solid var(--rule) }
.inspect h3 { font:23px/1.2 var(--serif); margin:8px 0 }
.inspect .kv { margin-top:10px; font-size:12px }
.inspect .kv>div { padding:5px 0 }
.inspect p,.inspect .flex,.inspect .tools { margin-top:8px }
.inspect code { font-size:12px }
.inspect .pill { font-size:10px; letter-spacing:.02em; padding:3px 5px }
.jump { padding:4px 8px; color:var(--lime); white-space:normal; text-align:left; justify-content:flex-start; overflow-wrap:anywhere }
.bridge { margin-top:12px; border-left:2px solid var(--strong); padding-left:12px }
.bridge+.bridge { margin-top:20px }
.math { font:1.1em/1.65 'Cambria Math','STIX Two Math',var(--serif); color:var(--ink) }
.math .sf { font: .93em var(--sans) }
.math sub,.math sup { font-size:.73em; line-height:0 }
.math.display,.tex { display:block; padding:13px; margin:10px 0; background:var(--bg); border:1px solid var(--rule); font-size:16px; overflow-wrap:anywhere }
.tex { white-space:pre-wrap; font-size:12px }
.frac { display:inline-grid; vertical-align:middle; text-align:center; line-height:1.25; margin:0 .18em; font-size:.9em }
.frac span+span { border-top:1px solid }
.ledger { margin-top:26px }
.ledger>summary { font-weight:500; font-size:15px; padding-block:18px }
.ledger .find { max-width:480px; margin-bottom:10px }
#entries { overflow:auto; max-height:500px }
.cite { padding:14px 0; border-top:1px solid var(--rule); font-size:13px }
.cite p { margin-top:4px; color:var(--muted) }
.inspect .cite { margin-top:12px; font-size:12px }

/* Reading room and source files */
.reading { display:grid; grid-template-columns:minmax(175px,21%) minmax(0,74ch); gap:6%; font-size:16px; align-items:start }
.reading.solo { display:block; max-width:74ch; margin:auto }
.toc { position:sticky; top:calc(var(--bar) + 24px); max-height:70vh; overflow:auto; border-left:1px solid var(--strong) }
.toc a { display:block; color:var(--muted); text-decoration:none; font-size:13px; padding:6px 18px }
.toc a:hover { color:var(--ink) }
.toc .cap { padding:0 18px 10px }
.toc .nested { padding-left:34px }
article { line-height:1.8; font-size:16px; max-width:74ch }
article :is(h1,h2,h3,h4,h5,h6) { margin:1.35em 0 .55em; font-weight:500; line-height:1.25 }
article h1 { font-size:2em }
article h2 { font-size:1.6em }
article h3 { font-size:1.25em }
article h4 { font-size:1.1em }
article>:first-child { margin-top:0 }
article p,article ul,article ol,article figure,article blockquote,article .scroll,article .math.display { margin:0 0 1.1em }
article :is(li ul,li ol) { margin:.3em 0 }
article :is(ul,ol) { padding-left:1.7em }
article li { margin:.25em 0 }
article li::marker { color:var(--lime) }
article hr { border:0; border-top:1px solid var(--strong); margin:2em 0 }
article blockquote { border-left:2px solid var(--lime); background:var(--s1); margin-inline:0; padding:12px 20px }
blockquote>:last-child { margin-bottom:0 }
article code { font-size:.86em; padding:.12em .32em; border:1px solid var(--rule); border-radius:3px; color:var(--body); background:var(--s2) }
article .math.display { background:var(--s1); text-align:center; font-size:1.22em }
.raw { white-space:pre-wrap; padding:22px; font:14px/1.75 var(--mono); max-height:85vh; overflow:auto }
.scroll { overflow:auto; max-width:100% }
table { width:100%; font-size:13px; text-align:left; border-collapse:collapse }
th,td { padding:10px 12px; border-bottom:1px solid var(--rule); vertical-align:top }
th { background:var(--s2); font-size:12px; font-weight:500; color:var(--muted) }
.sandbox { display:grid; grid-template-columns:1fr 1.12fr 1fr; gap:18px; align-items:start }
.sandbox .panel-body { padding-block:12px 20px }
.sandbox .kv>div { grid-template-columns:43% 1fr }
.sandbox .jump { font-family:var(--mono); margin-top:12px; padding:7px 10px }
.scopes { display:flex; height:8px; gap:3px; margin:8px 0 12px }
.scopes i { background:currentColor }
.scope-row { display:block; width:100%; white-space:normal; text-align:left; padding:11px 0; border-radius:0; border-width:0 0 1px; border-color:var(--rule) }
.scope-row span:not(.dot) { font-size:13px }
.scope-row small { display:block; margin:4px 0 0 15px }
.scope-row:hover { background:var(--s2) }
.scope-row b { font:12px var(--mono) }
.assets td { padding:9px 0; overflow-wrap:anywhere }
.assets td:first-child { width:30%; color:var(--muted) }
.assets .asset { margin:14px 0 22px }
.explorer { display:grid; grid-template-columns:280px minmax(0,1fr); min-height:480px; overflow:hidden }
.browser { border-right:1px solid var(--strong) }
.browser>div:first-child { padding:14px; border-bottom:1px solid var(--rule) }
.browser .tools { margin-bottom:12px }
.browser .tag { font-size:11px; padding:4px 8px }
#tree { overflow:auto; max-height:510px; padding:10px 0; font-size:12px }
#tree summary { padding:7px 13px; color:var(--body); font-weight:500 }
#tree summary::before { color:var(--faint); width:5px; height:5px }
#tree details { padding-left:12px }
#tree>details { padding-left:0 }
#tree .blank { padding:16px }
.file { width:100%; padding:7px 14px; border:0; border-radius:0; font:12px var(--mono); gap:8px; text-align:left; justify-content:start }
.file[aria-pressed=true] { background:var(--wash); color:var(--lime); box-shadow:inset 2px 0 var(--lime) }
.file small { font-size:10px }
.file em { font-size:10px; font-style:normal; color:var(--teal) }
#viewer { background:var(--bg); display:flex; flex-direction:column }
.file-head,figcaption { padding:12px 18px; border-bottom:1px solid var(--rule); background:var(--s1) }
.file-head .mono { color:var(--ink); font-size:13px }
.file-head small { font-size:11px }
#viewer .blank { text-align:center; margin:auto; padding:36px 20px }
.source { font:13px/1.75 var(--mono); tab-size:4; overflow:auto; padding:15px 0; max-height:590px; white-space:pre; counter-reset:line; flex:1 }
.source>span { display:block; padding-right:16px; min-width:100%; width:max-content; counter-increment:line }
.source>span::before {
  content:counter(line); position:sticky; left:0; display:inline-block; width:4.5ch; text-align:right;
  padding:0 14px 0 8px; margin-right:17px; border-right:1px solid var(--rule); background:var(--bg);
  user-select:none; color:var(--faint); font-size:12px;
}
.source>span:hover { background:var(--s2) }
.source .kw { color:var(--purple) }
.source .st { color:var(--lime) }
.source .num { color:var(--gold) }
.source .key { color:var(--def) }
.source .comment { color:var(--muted); font-style:italic }
figure .source { max-height:420px; background:var(--bg) }
figcaption { padding:7px 14px }
footer { padding:46px 0 32px }
.next { padding:var(--pad); border-block:1px solid var(--strong); background:var(--s1) }
.next h2 { font-size:clamp(21px,1.7vw,28px); margin:8px 0 18px; text-wrap:pretty }
.commands { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr)); gap:16px }
.cmd { display:grid; align-content:start; gap:8px; font-size:13px }
.command { background:var(--bg); border:1px solid var(--rule); padding:10px 12px; border-radius:4px; font-size:12px }
.command code { white-space:pre-wrap }
.colophon { padding-top:24px; font:11px/1.6 var(--mono); color:var(--muted) }
.colophon a { text-decoration:none }

@media (max-width:1440px) {
  .mast { grid-template-columns:minmax(0,1fr) auto auto }
  .actions { margin-left:15px }
  .brand b { font-size:11px }
  .origin { gap:7px }
  .origin .slug { padding-left:9px }
}
@media (max-width:1240px) {
  main { width:93% }
  .mast { padding:0 18px; gap:14px }
  .brand span { display:none }
  .actions { margin:0 }
  .actions .pill { margin:0 }
  .dossier { grid-template-columns:1.75fr 1fr; gap:26px }
  .kpi { padding:17px 13px }
  .kpi .cap { font-size:10px }
  .sandbox { grid-template-columns:1fr 1fr }
  .assets { grid-column:1/-1 }
}
@media (max-width:1050px) {
  #menu { display:flex }
  #jumps { display:none; position:absolute; top:100%; left:0; right:0; background:var(--s1); height:auto; padding:0 18px; border-bottom:1px solid var(--strong); justify-content:space-evenly; flex-wrap:wrap; gap:0 18px }
  #jumps.visible { display:flex }
  #jumps a { min-height:40px }
  .brand span { display:inline }
  .mast { grid-template-columns:minmax(0,1fr) auto }
  .duo { gap:14px; grid-template-columns:1fr 1fr }
  .test { grid-template-columns:22px minmax(0,1fr); gap:5px 10px }
  .test .result { text-align:left; grid-column:2 }
  .kpi .ic { display:none }
  .kpi .sub { font-size:11px }
  .explorer { grid-template-columns:250px minmax(0,1fr) }
}
@media (max-width:820px) {
  main { width:calc(100% - 36px) }
  .brand span,.origin .ver { display:none }
  .dossier { grid-template-columns:1fr; gap:20px }
  .plate { grid-row:2; min-height:146px }
  .rail .kv>div { grid-template-columns:31% 1fr }
  h1 { font-size:clamp(34px,6vw,45px) }
  .kpis { grid-template-columns:1fr 1fr }
  .kpi { border-bottom:1px solid var(--rule); padding:15px; gap:8px }
  .kpi:nth-child(2n) { border-right:0 }
  .kpi:last-child { grid-column:1/-1 }
  .kpi .ic { display:block }
  .duo,.details,.reading,.sandbox,.explorer { grid-template-columns:minmax(0,1fr) }
  .reading { gap:24px }
  .toc { position:static; max-height:200px }
  .map-layout { height:auto; display:block }
  #viewport { height:clamp(360px,56vh,550px) }
  #inspector { width:100%; max-height:440px; border-left:0; border-top:1px solid var(--strong) }
  .browser { border:0; border-bottom:1px solid var(--strong) }
  #tree { max-height:240px }
  .file-head { gap:10px }
  .source { max-height:460px; font-size:12px }
  .filter-line { display:grid; gap:5px }
  .filter-line .tools { flex-wrap:nowrap; overflow:auto; padding:2px 0 5px }
  .filter-line .tag { flex:none }
  .map-key { gap:8px 12px }
  .heading { gap:12px }
  .heading>.tools { width:100% }
}
@media (max-width:600px) {
  .mast { padding:0 10px; gap:8px }
  .origin .slug,.origin .pill { display:none }
  .mobile-source { display:flex; width:100%; padding:10px 0; border-bottom:1px solid var(--rule) }
  .mobile-source .pill { flex-shrink:0 }
  .brand b { display:none }
  .actions,.origin { gap:3px }
  .actions .pill { font-size:9px; padding:4px 6px }
  .actions .seg button { padding-inline:6px }
  .actions .plain { padding:5px }
  .actions .reload span { display:none }
  .classify { gap:6px; margin-bottom:18px }
  .classify .pill { font-size:9.5px; padding:4px 6px }
  #overview { padding-top:28px }
  .heading { margin-bottom:16px }
  .panel-head { min-height:54px }
  .kpi .cap { letter-spacing:.02em; gap:5px }
  .tools { gap:5px }
  .seg button { padding-inline:7px }
  .map-head .find { max-width:none; flex-basis:100% }
  .source>span::before { padding:0 8px 0 0; margin-right:10px }
  .colophon { font-size:10px }
}
@media (max-width:370px) {
  .actions .pill { font-size:0; gap:0; padding:6px }
  .actions .plain { padding:4px }
  .kpi .ic { display:none }
  .heading .tools { gap:8px }
  .map-head { padding-inline:12px }
}
@media print {
  @page { margin:14mm }
  html { font-size:11pt }
  body { background:white; print-color-adjust:exact; -webkit-print-color-adjust:exact }
  main { width:100% }
  #bar { position:static; background:white }
  .mast { display:block; height:auto; padding:0 0 10px }
  .brand b,.brand span,.origin .slug,.origin .ver,.origin .pill { display:inline-flex; gap:6px }
  .actions,#jumps,.toc,.copy,.map-head,.filter-line:first-child,#mini,.map-info,#toast,.browser,.heading>.tools,.colophon a,.no-print { display:none!important }
  .band,#overview { padding-top:24px }
  .abstract,.kpis,.test,.check,.bridge,.kpi,.cmd,.ladder,.cite,.inspect,.scope-row,.map-layout { break-inside:avoid }
  .heading,h1,h2,h3,h4,summary,.panel-head { break-after:avoid }
  .duo,.details,.reading,.explorer,.sandbox { display:block }
  .details>div,.frame { margin-bottom:14px }
  .dossier { grid-template-columns:1.6fr 1fr; gap:18px }
  .plate { grid-row:auto }
  .kpis { grid-template-columns:repeat(5,minmax(0,1fr)) }
  .kpi:last-child { grid-column:auto }
  .kpi { padding:10px }
  .map-layout,#viewport { height:520px }
  #world .dim { opacity:1 }
  #inspector { display:none }
  .filter-line .tools { flex-wrap:wrap }
  #tree,#entries,.source,figure .source,.raw,.lints,.scroll,.explorer { max-height:none; overflow:visible }
  .source>span { width:auto; white-space:pre-wrap; overflow-wrap:anywhere }
  .source { font-size:9pt }
  .hash { color:var(--ink) }
}
</style>
</head>
<body>
<header id="bar"></header>
<main id="app"></main>
<div id="toast" role="status" aria-live="polite"></div>
<script id="hfm-mission-data" type="application/json">__HFM_MISSION_JSON__</script>
<script>
(() => {
'use strict';
const $ = id => document.getElementById(id);
const root = document.documentElement;
const array = v => Array.isArray(v) ? v.filter(x => x != null) : [];
const list = v => v == null ? [] : Array.isArray(v) ? array(v) : [v];
const str = v => v == null ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v);
const esc = v => str(v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num = Number.isFinite;
const clamp = (n,lo,hi) => Math.min(hi,Math.max(lo,n));
const has = v => v != null && v !== '';
const join = xs => xs.filter(has).join(' · ');
const natural = (a,b) => a.localeCompare(b,'en',{numeric:true});
const pad = n => String(n).padStart(2,'0');
const state = {
  lang:'en', both:false, issues:false, passes:false, raw:false, ledger:false, ledgerQuery:'',
  scope:'', file:'', fileQuery:'', discipline:'', status:'', query:'', selected:null, tex:false
};
const t = (en,zh) => state.lang === 'zh' ? zh : en;
const value = v => !has(v) ? '—' : typeof v === 'boolean' ? (v ? t('Yes','是') : t('No','否')) : esc(v);
const blank = s => `<div class="blank">${esc(s)}</div>`;
function bytes(n) {
  if (!num(n) || n < 0) return '—';
  const unit = Math.min(4,Math.floor(Math.log2(Math.max(1,n))/10));
  return `${+(n/1024**unit).toFixed(1)} ${['B','KB','MB','GB','TB'][unit]}`;
}
const gb = n => num(n) ? `${+(n/1024).toFixed(3)} GB` : '—';
const seconds = n => num(n) ? `${n} s` : '—';
function duration(n) {
  if (!num(n)) return '—';
  return n && n%60===0 ? `${n/60} ${t('min','分钟')}` : seconds(n);
}
let data, mission, live, src, display, prov, evaluation, ms, res, evidence, ready, files, assets, checks, pm, isMap, clean;
function setData(payload) {
  data = payload || {};
  mission = data.mission || {};
  live = data.live || {};
  src = data.source || {};
  display = data.display || {};
  prov = data.provenance || {};
  evaluation = data.evaluation || {};
  ms = data.milestone || {};
  res = data.resources || {};
  evidence = data.evidence;
  ready = data.readiness || {};
  files = array(data.files);
  assets = array(data.assets);
  checks = array(data.lint?.checks);
  pm = data.progress_map || {};
  isMap = mission.paradigm === 'milestone';
  clean = mission.verify_mode === 'clean-sandbox';
  if (isMap) prepareMap();
  if (!files.some(f => f.path===state.file)) {
    state.file = ['mission.toml','tests/test.sh'].find(path => files.some(f => f.path===path)) || files[0]?.path || '';
  }
  if (!files.some(f => f.scope===state.scope)) state.scope='';
}

// All button actions are delegated. Only fixed paths and controlled color names enter SVG attributes.
const icons = {
  sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0Z',
  moon:'M21 14A9.5 9.5 0 1 1 10 3a8 8 0 0 0 11 11Z',
  reload:'M21 4v6h-6M3 20v-6h6M4 9a8.5 8.5 0 0 1 15-3l2 4M3 14l2 4a8.5 8.5 0 0 0 15-3',
  print:'M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v7H6zM17 11h1',
  menu:'M3 6h18M3 12h18M3 18h18',
  copy:'M8 8h12v13H8zM15 5V3H4v13h1',
  book:'M12 6Q8 3 2 5v14q5-2 10 1 5-3 10-1V5q-6-2-10 1v14',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 4v3',
  cube:'M12 2 2 7v10l10 5 10-5V7zM2 7l10 5 10-5M12 12v10M7 4.5l10 5',
  lint:'M3 6l2 2 4-5M12 6h9M3 13l2 2 4-5m3 3h9M3 20l2 2 4-5m3 3h9',
  pass:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM7.5 12l3 3 6-6',
  fail:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM9 9l6 6m-6 0 6-6',
  pending:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM8 12h8',
  ruler:'M3 6h18v12H3zM7 6v5m5-5v3m5-3v5',
  baseline:'M3 17h18M4 12l5-5 5 5 6-7',
  target:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM12 12l9-9',
  oracle:'m12 2 9 10-9 10-9-10zM8 12h8m-4-4v8',
  cpu:'M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
  network:'M10 2h4v4h-4zM3 17h5v5H3zm13 0h5v5h-5zM12 6v5M5 17v-6h14v6',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',
  close:'M5 5l14 14M5 19 19 5', folder:'M2 5h8l3 3h9v12H2z',
  file:'M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h6',
  layers:'m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  seed:'M12 21v-8C12 6 17 4 22 4c0 7-3 10-10 10C5 14 2 11 2 6c6 0 10 2 10 8',
  arrow:'M5 19 19 5M6 5h13v13'
};
const icon = key => `<svg class="ic i-${key}" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[key]}"/></svg>`;
const mark = `<svg class="mark" viewBox="22 22 56 56" role="img" aria-label="Human Frontier Mission">
  <g transform="translate(9.55 -1.3)">
    <path fill="var(--slash)" transform="matrix(1 0 -0.2318855232 1 17.48416845 0)" d="M17.55 74.87 39.2 27.52Q39.35 27.2 39.73 27.2H48.05L26.7 75.05Q26.54 75.4 26.17 75.4H17.9Q17.28 75.4 17.55 74.87Z"/>
    <circle fill="var(--period)" cx="55.2" cy="67.2" r="8.2"/>
  </g>
</svg>`;
const btn = (name,body,cls='',label='') => `<button class="${cls}" data-action="${name}"${label ? ` aria-label="${esc(label)}" title="${esc(label)}"` : ''}>${body}</button>`;
const option = (name,key,body,on,cls='') => `<button data-action="${name}" data-key="${esc(key)}" aria-pressed="${on}" class="${cls}">${body}</button>`;
const search = (id,label,query) => `<label class="find">${icon('search')}<input id="${id}" type="search" placeholder="${esc(label)}" aria-label="${esc(label)}" value="${esc(query)}"></label>`;
const pill = (body,tone='',tip='') => `<span class="pill ${tone ? 'tone '+tone : ''}" title="${esc(tip)}">${body}</span>`;
const dot = tone => `<i class="dot ${tone}"></i>`;
const kv = rows => `<dl class="kv">${rows.map(([key,html]) => `<div><dt>${esc(key)}</dt><dd>${html}</dd></div>`).join('')}</dl>`;
const fields = rows => kv(rows.map(([key,v]) => [key,value(v)]));
const heading = (n,name,extra='') => `<div class="heading"><span class="index">${pad(n)}</span><h2>${name}</h2><div class="rule"></div>${extra}</div>`;
const panel = (key,name,extra='') => `<div class="panel-head between"><h3 class="row">${icon(key)}${name}</h3>${extra}</div>`;
const copyButton = (label=t('Copy','复制')) => btn('copy',icon('copy')+label,'copy',label);
const hashButton = hash => hash ? `<button class="hash plain mono" data-action="copy" data-copy="${esc(hash)}" title="${t('Copy','复制')} ${esc(hash)}">${esc(str(hash).slice(0,12))}${icon('copy')}</button>` : '—';
const command = cmd => `<div class="command between"><code class="grow">${esc(cmd)}</code>${copyButton()}</div>`;
const translations = new Map(Object.entries({
    optimization:'优化',math:'数学',physics:'物理',quant:'量化',bio:'生物',medical:'医学',earth:'地球科学',
    materials:'材料',astro:'天文',pre:'预训练',post:'后训练',infra:'基础设施',harness:'评测框架',
    benchmark:'基准',frontier:'前沿',hard:'高难度',medium:'中等',
    'clean-sandbox':'洁净沙箱','same-sandbox':'同一沙箱','rsi-methods':'RSI 方法',standard:'标准',
    authoring:'创作',sealed:'密封',public:'公开',dataset:'数据集',model:'模型',binary:'二进制',text:'文本',
    'fixed-threshold':'固定阈值','noise-aware':'噪声感知',maximize:'最大化',minimize:'最小化',
    foundations:'基础',structural:'结构复杂性',circuit:'电路复杂性',algorithmic:'算法',metacomplexity:'元复杂性',
    algebraic_gct:'代数与 GCT',proof_complexity:'证明复杂性',barriers:'障碍',positive_p_eq_np:'正向 P = NP',
    general:'综合',core:'核心',definition:'定义',lemma:'引理',barrier_theorem:'障碍定理',conjecture:'猜想',
    goal:'目标',counterexample:'反例',proposition:'命题',theorem:'定理',barrier:'障碍',na:'不适用',
    proved:'已证明',open:'待解',refuted:'已反驳',conditional:'有条件',skeleton:'证明框架',frozen:'已冻结',
    informal:'非形式化',formalized:'已形式化',draft:'草案',active:'进行中',completed:'已完成',refined:'已细化',
    decomposed:'已分解',positive:'正向',negative:'反向',certified:'已认证',informal_proved:'非形式化已证',
    conjectured:'猜想',obstructed:'受阻',decompose:'分解','first-wins':'先到优先','best-record':'最优记录',
    increment:'增量计分',dispatch:'调度时',shared:'共享',none:'无'
}));
function vocabulary(key) {
  return t(str(key),translations.get(str(key)) || str(key));
}
const term = key => value(vocabulary(key));
const mode = () => (clean ? icon('lock') : '') + term(mission.verify_mode);
const readiness = () => ready.status==='ready' ? ['pass',t('Ready','就绪')] :
  ready.status==='fail' ? ['fail',t('Failed','未通过')] : ['warn',t('Attention','需关注')];
function masthead() {
  const [tone,label] = readiness();
  const links = [['overview',t('Overview','概览')],['quality',t('Quality','质量')],
    ['paradigm',isMap ? t('Progress Map','进度地图') : t('Benchmark','基准')],
    ['brief',t('Brief','任务书')],['sandbox',t('Sandbox','沙箱')],['workspace',t('Workspace','工作区')]];
  const source = src.kind==='archive' ? t('Archive','归档')+' · '+term(src.view) : t('Dir','目录');
  $('bar').innerHTML = `<div class="mast">
    <div class="origin row mono">
      <a class="brand row" href="#overview">${mark}<b>HFM <span><i>//</i> ${t('MISSION PREVIEW','任务预览')}</span></b></a>
      <span class="slug ellipsis" title="${esc(mission.slug)}">${value(mission.slug)}</span>
      <span class="ver">v${value(mission.version)}</span>${pill(source,'',src.name)}
    </div>
    <nav id="jumps" aria-label="${t('Sections','章节')}">
      <div class="mobile-source row small mono"><span class="grow">${value(mission.slug)} · v${value(mission.version)}</span>${pill(source)}</div>
      ${links.map(([id,s])=>`<a href="#${id}">${s}</a>`).join('')}</nav>
    <div class="actions row">
      <a href="#actions" class="pill tone ${tone}" title="${label}" aria-label="${label}">${dot(tone)}${label}</a>
      ${data.live_reload===true ? btn('reload',icon('reload')+`<span>${t('Reload','刷新')}</span>`,'plain reload',t('Reload','刷新')) : ''}
      <div class="seg">${option('lang','en','EN',state.lang==='en')}${option('lang','zh','中文',state.lang==='zh')}</div>
      ${btn('theme',icon('sun')+icon('moon'),'plain',t('Dark / Light','深色 / 浅色'))}
      ${btn('print',icon('print'),'plain',t('Print','打印'))}
      <button class="plain" id="menu" data-action="menu" aria-label="${t('Sections','章节')}" aria-expanded="false" aria-controls="jumps">${icon('menu')}</button>
    </div></div>`;
}

// A parametric wire engraving, clipped at the frontmost ridge of each slice.
function engraving() {
  const point = (i,j) => {
    const u=i/48, v=j/32;
    const hill = (x,y,w,h) => Math.exp(-(((u-x)/w)**2+((v-y)/h)**2));
    const z = isMap ? 104*hill(.36,.52,.27,.27)+85*hill(.77,.28,.18,.17)-26*hill(.61,.68,.18,.26)
                    : 122*hill(.61,.45,.24,.26)+44*hill(.21,.27,.24,.18)-27*hill(.29,.69,.23,.19);
    return [+(116+304*u-104*v).toFixed(1),+(113+41*u+64*v-z).toFixed(1)];
  };
  let grid='', mesh='', marks='';
  for(let i=0;i<13;i++) grid+=`M${12+i*34} 10v204`;
  for(let j=0;j<7;j++) grid+=`M12 ${10+j*34}h408`;
  for(const x of [12,420]) for(const y of [10,214]) marks+=`M${x-4} ${y}h8m-4-4v8`;
  for(let j=0;j<=32;j++) {
    const line = Array.from({length:49},(_,i)=>point(i,j));
    const cross = j ? line.map((p,i)=>`M${point(i,j-1)}L${p}`).join('') : '';
    const d = 'M'+line.join('L');
    mesh+=`<path d="${d}v155H${line[0][0]}Z" fill="var(--bg)"/>
      <path d="${d}${cross}" stroke="currentColor" stroke-opacity="${.37+j*.014}" stroke-width=".72" fill="none"/>`;
  }
  const [x,y] = isMap ? point(17,16) : point(29,14);
  return `<div class="plate" aria-hidden="true"><svg viewBox="0 0 432 224">
    <defs><clipPath id="plate-bounds"><rect width="432" height="224"/></clipPath></defs>
    <path d="${grid}" stroke="var(--rule)" opacity=".68"/>
    <g clip-path="url(#plate-bounds)">${mesh}</g>
    <path d="${marks}" stroke="var(--faint)"/>
    <path d="M${x} 8V${y}H420" stroke="currentColor" fill="none" stroke-dasharray="3 5" opacity=".65"/>
    <circle cx="${x}" cy="${y}" r="4" fill="currentColor" stroke="var(--bg)" stroke-width="1.4"/>
    <path d="M39 69V41m0 28 24 4m-24-4-13 9" stroke="var(--muted)" fill="none"/>
    <g font-family="var(--mono)" font-size="10" fill="var(--muted)"><text x="68" y="77">x</text><text x="18" y="85">y</text><text x="36" y="36">z</text></g>
  </svg></div>`;
}

function abstract() {
  const brief = display.plain_language_brief || {};
  const primary = typeof brief==='string' ? brief : brief[state.lang] || brief.en || brief.zh;
  const other = t('zh','en');
  const toggle = brief.en && brief.zh ? btn('both',(state.both?'− ':'+ ')+t('中文','EN'),'plain no-print') : '';
  return `<div class="abstract">
    <div><div class="between"><h3 class="cap">${icon('book')}${t('Plain-language brief','通俗简介')}</h3>${toggle}</div>
      <p>${esc(primary || t('No summary supplied.','暂无通俗简介。'))}</p>
      ${toggle && state.both ? `<p class="secondary" lang="${other}">${esc(brief[other])}</p>` : ''}
    </div>
    ${display.why_it_matters ? `<div class="why"><h3 class="cap">${t('Why it matters','研究意义')}</h3><p>${esc(display.why_it_matters)}</p></div>` : ''}
  </div>`;
}
function provenance() {
  const authors = list(prov.authors).map(a => esc(a.name || a)+(a.affiliation ? ' · '+esc(a.affiliation) : '')).join(', ');
  const rows = [[t('Authors','作者'),authors || '—'],[t('Institution','机构'),value(prov.institution)],[t('License','许可证'),value(prov.license)]];
  if (list(prov.dataset_sources).length) {
    rows.push([t('Datasets','数据来源'),list(prov.dataset_sources).map(a =>
      safeLink(a.name || a.url || a,a.url)+esc([a.version,a.license].filter(has).map(x=>' · '+str(x)).join(''))).join('<br>')]);
  }
  if (list(display.tags).length) rows.push([t('Tags','标签'),`<div class="tools">${list(display.tags).map(x=>pill(esc(x))).join('')}</div>`]);
  rows.push([t('Format','格式'),`<code>${esc(data.format || 'hfm.mission')} v${esc(data.format_version || '0.1')}</code>`],
    [t('Tests digest','测试摘要'),hashButton(src.tests_digest)]);
  if (src.archive_sha256) rows.push([t('Archive SHA-256','归档 SHA-256'),hashButton(src.archive_sha256)]);
  return `<aside class="rail"><h3 class="cap">${t('Provenance & integrity','来源与完整性')}</h3>${kv(rows)}</aside>`;
}
const reference = () => evidence?.reference_reward ?? evidence?.checks?.reference_oracle?.reward;
const noise = () => evaluation.mode==='noise-aware' && num(evaluation.noise_margin);
const direction = () => evaluation.direction==='minimize' ? t('↓ Minimize','↓ 最小化') :
  evaluation.direction==='maximize' ? t('↑ Maximize','↑ 最大化') : term(evaluation.direction);
function delta(x) {
  const base=evaluation.baseline;
  if (!num(x) || !num(base)) return '—';
  const d=+(x-base).toPrecision(12);
  const good=evaluation.direction==='minimize' ? d<0 : d>0;
  return `<span class="${d===0?'muted':good?'lime':'fail'}">${d>0?'+':''}${d}</span> ${t('vs baseline','相对基线')}`;
}
function telemetry() {
  const cell = (glyph,label,v,sub,cls='') => `<div class="kpi"><div class="cap">${icon(glyph)}${label}</div>
    <div class="readout ${cls}">${v}</div><div class="sub">${sub}</div></div>`;
  const count = (n,label) => `<span>${n} ${label}</span>`;
  let cells='';
  if (isMap) {
    const stats=pm.stats || {};
    const keys=['formal_proved','informal_proved','definitions','open','decomposed','barriers','refuted'];
    const counts=statuses.map((k,i)=>num(stats[keys[i]]) ? stats[keys[i]] : graph.nodes.filter(n=>n.resolution===k).length);
    const mix=statuses.map((s,i)=> counts[i] ? `<i class="${s}" title="${statusName(s)} · ${counts[i]}" style="flex:${counts[i]}"></i>` : '').join('');
    cells=cell('layers',t('Kind & schema','类型与规范'),value(ms.kind),'v'+value(ms.schema_version),'text')+
      cell('network',t('Progress map','进度地图'),count(value(stats.total_nodes ?? graph.nodes.length),t('Nodes','节点')),
        join([count(value(stats.total_routes ?? array(pm.routes).length),t('Routes','路径')),count(value(stats.total_references ?? array(pm.references).length),t('Refs','文献'))]),'text')+
      cell('target',t('Resolution mix','证明状态'),
        `<span class="formal">${count(counts[0],t('Formal','形式化'))}</span> · <span class="informal">${count(counts[1],t('Informal','非形式化'))}</span>`,
        join([count(counts[3],t('Open','待解')),count(counts[5],t('Barriers','障碍'))])+`<div class="resolution">${mix}</div>`,'spec')+
      cell('lint',t('Merge & score','合并与计分'),term(ms.merge)+' · '+term(ms.score),
        t('Review','审核')+' · '+(list(ms.review_required).map(term).join(', ') || t('None','无')),'spec');
  } else {
    const ev=evaluation, measured=/^MEASURED\b/i.test(str(ev.baseline_status));
    const number=(x,color='')=>`<span class="${color}">${value(x)}</span>`;
    cells=cell('ruler',t('Metric','评估指标'),value(ev.metric),`<span class="lime">${direction()}</span>`,'text')+
      cell('baseline',t('Baseline','基线'),number(ev.baseline),
        pill(measured?t('Measured','已测量'):t('Unmeasured','未测量'),measured?'pass':'warn',ev.baseline_status))+
      cell('target',t('Target threshold','目标阈值'),number(ev.threshold,'open'),
        noise()? '±'+value(ev.noise_margin)+' '+t('noise margin','噪声容限') : delta(ev.threshold))+
      cell('oracle',t('Reference oracle','参考解'),num(reference()) ? number(reference(),'lime') : t('Not run','未运行'),
        delta(reference()),num(reference())?'':'text');
  }
  const spec=`${value(res.gpus)} GPU · ${value(res.cpus)} CPU · ${gb(res.memory_mb)}`;
  return `<div class="kpis">${cells}${cell('cpu',t('Compute & budget','算力与预算'),spec,
    `${t('Agent','智能体')} ${duration(res.agent_timeout_sec)} · ${t('Verifier','验证器')} ${duration(res.verifier_timeout_sec)}<br>${value(res.resource_pool)}`,'spec')}</div>`;
}
function overview() {
  const title=str(live.title || mission.slug || 'HFM Mission');
  const parts=title.match(/^(.{6,}?)\s+(\([^()]+\))$/u);
  return `<section id="overview"><div class="dossier">
    <div><div class="classify flex">
      ${live.tag ? pill(term(live.tag),'dept') : ''}
      ${pill(isMap ? t('Milestone · Progress map','里程碑 · 进度地图') : t('Opt · Scalar benchmark','优化 · 标量基准'))}
      ${mission.verify_mode ? pill(mode()) : ''}
      ${mission.submission_mode && mission.submission_mode!=='standard' ? pill(term(mission.submission_mode)) : ''}
      ${display.difficulty_tier ? pill(term(display.difficulty_tier)) : ''}
    </div>
    <h1>${parts ? esc(parts[1])+' <em>'+esc(parts[2])+'</em>' : esc(title)}</h1>
    ${display.one_line_summary ? `<p class="dek">${esc(display.one_line_summary)}</p>` : ''}</div>
    ${engraving()}${abstract()}${provenance()}
  </div>${telemetry()}</section>`;
}

// Offline evidence and static lint are independent gates.
const checkName = s => s==='PASS' ? t('Pass','通过') : s==='FAIL' ? t('Fail','失败') : t('Warn','警告');
function verification() {
  const c=evidence?.checks || {};
  const title=t('4-way Docker verification','Docker 四项离线验证');
  if (!evidence || c.docker?.skipped || evidence.docker_used===false) {
    const name=src.kind==='archive' ? mission.slug : src.name || mission.slug;
    const test=list(ready.next_commands).find(x=>str(x.cmd).startsWith('hfm mission test '));
    return `<div class="frame report">${panel('cube',title,pill(t('Not run','未运行')))}
      <div class="no-report">${icon('cube')}<p>${t('No offline Docker verification recorded. Run the test in the authoring directory to capture all four checks.','尚无 Docker 离线验证记录。请在创作目录中运行测试，记录四项检查结果。')}</p>
      ${c.docker?.reason ? `<small>${esc(c.docker.reason)}</small>` : ''}
      ${command(test?.cmd || `hfm mission test ${name || '.'} --update-baseline`)}</div></div>`;
  }
  const fault=c.apparatus_fault || {}, empty=c.empty_baseline || {}, starter=c.starter;
  const oracle=c.reference_oracle || {}, forged=c.anti_cheat_forged_reward || {};
  const row=(ok,label,detail,result,err='')=>{
    const k=ok===true?'pass':ok===false?'fail':'pending';
    return `<div class="test"><span class="${k==='pending'?'muted':k}" title="${k==='pending'?t('Not run','未运行'):checkName(k.toUpperCase())}">${icon(k)}</span>
      <div><h4>${label}</h4><p>${detail}</p>${err?`<p><code>${esc(err)}</code></p>`:''}</div>
      <div class="result">${result}</div></div>`;
  };
  const overall=evidence.passed;
  const verdict=has(overall) ? pill(checkName(overall?'PASS':'FAIL'),overall?'pass':'fail') : '';
  const absent=t('Reward absent','无奖励文件')+' · '+value(t(str(fault.reward_absent),fault.reward_absent));
  const better=oracle.beats_baseline;
  return `<div class="frame report">${panel('cube',title,verdict)}<div class="panel-body">
    ${row(fault.ok,t('Apparatus fault','验证环境故障'),value(fault.apparatus_fault),`rc ${value(fault.rc)}<br><small>${absent}</small>`)}
    ${row(starter?.ok===false ? false : empty.ok,t('Empty / starter baseline','空提交与起始基线'),
      `${t('Empty','空提交')} <code>${value(empty.reward ?? evidence.empty_reward)}</code> · ${t('Starter','起始解')} <code>${value(starter?.reward ?? evidence.starter_reward)}</code>`,
      'rc '+value(empty.rc),empty.stderr_tail || starter?.stderr_tail)}
    ${row(oracle.ok,t('Reference oracle','参考解'),has(better)?pill(better?t('Beats baseline','优于基线'):t('No improvement','未超越基线'),better?'pass':'fail'):'—',value(reference()),oracle.stderr_tail)}
    ${row(forged.ok,t('Anti-cheat · forged reward','防作弊 · 伪造奖励'),t('Forged → observed','伪造值 → 实测值'),value(forged.forged)+' → '+value(forged.observed))}
  </div><div class="stamp between"><span>${value(evidence.image)}</span><time>${value(evidence.timestamp)}</time></div></div>`;
}
function lint() {
  const by=s=>checks.filter(c=>c.status===s);
  const row=c=>`<div class="check ${c.status.toLowerCase()}">
    <div class="between"><code>${esc(c.code)}</code><span class="mono muted">${esc(c.id)}</span></div>
    <p>${esc(c.message)}</p></div>`;
  const issues=[...by('FAIL'),...by('WARN')], passes=by('PASS');
  const buttons=`<div class="seg no-print">${option('lint','all',t('All','全部'),!state.issues)}${option('lint','issues',t('Issues only','仅问题'),state.issues)}</div>`;
  return `${panel('lint',t('Static lint gate','静态检查'),buttons)}
    <div class="counter flex">${['PASS','WARN','FAIL'].map(s=>pill(`${checkName(s)} ${value(data.lint?.summary?.[s.toLowerCase()] ?? by(s).length)}`,s.toLowerCase())).join('')}</div>
    <div class="lints">${issues.map(row).join('')}
    ${!checks.length ? blank(t('No checks recorded.','暂无检查记录。')) : !issues.length ? blank(t('No issues found.','未发现问题。')) : ''}
    ${state.issues || !passes.length ? '' : passes.length<=6 ? passes.map(row).join('') :
      `<details id="passes" ${state.passes?'open':''}><summary>${dot('pass')}${passes.length} ${t('passed checks','项检查通过')}</summary>${passes.map(row).join('')}</details>`}
    </div>`;
}
function quality() {
  return `<section id="quality" class="band">${heading(2,t('Quality & verification','质量与验证'))}
    <div class="duo">${verification()}<div id="lint" class="frame">${lint()}</div></div></section>`;
}

// Use a shared, increasing numeric axis for both directions. Callout rows are
// packed by their occupied intervals, independent of the ordering of scores.
function drawLadder() {
  const box=$('ladder');
  if (!box) return;
  const ev=evaluation, c=evidence?.checks || {};
  const anchors=[
    [t('Empty','空提交'),evidence?.empty_reward ?? c.empty_baseline?.reward,'muted'],
    [t('Starter','起始解'),evidence?.starter_reward ?? c.starter?.reward,'definition'],
    [t('Baseline','基线'),ev.baseline,'informal'],
    [t('Target threshold','目标阈值'),ev.threshold,'open'],
    [t('Reference oracle','参考解'),reference(),'lime']
  ].filter(([,v])=>num(v)).sort((a,b)=>a[1]-b[1]);
  if (!anchors.length) {
    box.innerHTML=blank(t('No numeric scores available.','暂无数值评分。'));
    return;
  }
  const margin=noise() && num(ev.baseline) ? Math.abs(ev.noise_margin) : null;
  const values=anchors.map(a=>a[1]);
  if (margin!=null) values.push(ev.baseline-margin,ev.baseline+margin);
  const lo=Math.min(...values), hi=Math.max(...values), span=hi-lo || Math.abs(lo)*.2 || 1;
  const center=lo/2+hi/2;
  const width=Math.max(272,box.clientWidth-parseFloat(getComputedStyle(box).paddingLeft || 0)*2 || 980);
  const x=v=>width/2+(v-center)/span*(width-96);
  const rows=[];
  const marks=anchors.map(([label,v,tone])=>{
    const w=Math.min(width-10,Math.max(str(v).length*11.5,Array.from(label).length*8,100)+16);
    const px=x(v), cx=clamp(px,w/2+4,width-w/2-4);
    let i=0;
    while (rows[i]!=null && rows[i]>cx-w/2) i++;
    rows[i]=cx+w/2+5;
    return {label,v,tone,px,cx,i,w};
  });
  const axis=22+Math.ceil(rows.length/2)*60;
  const height=axis+44+Math.floor(rows.length/2)*60;
  const zone=(a,b,color)=>`<rect x="${x(Math.min(a,b))}" y="${axis-24}" width="${Math.max(1,Math.abs(x(b)-x(a)))}" height="48" fill="var(--${color})" opacity=".16"/>`;
  const goal=num(ev.baseline) && num(ev.threshold);
  const steps=Math.max(2,Math.floor((width-56)/115));
  const ticks=Array.from({length:steps*5+1},(_,i)=>{
    const px=48+i/(steps*5)*(width-96), v=center+(i/(steps*5)-.5)*span;
    const short=+v.toPrecision(4);
    // A downward score leader must never pass through a scale label.
    const crowded=marks.some(m=>m.i%2 && Math.abs(px-m.px)<str(short).length*3.5+6);
    return `<path d="M${px} ${axis-4}v${i%5?8:15}" stroke="var(--faint)"/>`+
      (i%5 || crowded ? '' : `<text x="${px}" y="${axis+29}" class="muted" font-size="10.5">${short}</text>`);
  }).join('');
  const drops=[], labels=[];
  for (const {label,v,tone,px,cx,i,w} of marks) {
    const below=i%2===1, y=axis+(below?64:-50)+(below?1:-1)*60*Math.floor(i/2);
    const end=y+(below?-18:31);
    drops.push(`<path class="${tone}" d="M${px} ${axis}V${end+(below?-5:5)}L${cx} ${end}" stroke="currentColor" fill="none"/>
      <circle class="${tone}" cx="${px}" cy="${axis}" r="4" fill="currentColor" stroke="var(--s1)"/>`);
    labels.push(`<g transform="translate(${cx} ${y})" class="${tone}">
      <rect x="${-w/2}" y="-15" width="${w}" height="43" fill="var(--s1)"/>
      <text>${label}</text><text class="value" y="21">${v}</text></g>`);
  }
  const min=ev.direction==='minimize', arrow=min?'M20 0l9-5v10Z':`M${width-20} 0l-9-5v10Z`;
  box.innerHTML=`<svg role="img" aria-label="${esc(anchors.map(([a,v])=>a+' '+v).join(', '))}" text-anchor="middle" viewBox="0 0 ${width} ${height}">
    ${goal?zone(ev.baseline,ev.threshold,'lime'):''}
    ${margin!=null?zone(ev.baseline-margin,ev.baseline+margin,'gold'):''}
    <path d="M20 ${axis}H${width-20}" stroke="var(--muted)"/>${ticks}
    <path d="${arrow}" fill="var(--lime)" transform="translate(0 ${axis})"/>
    ${drops.join('')}${labels.join('')}</svg>
    <div class="flex legend">
      <span class="lime">${min ? t('← Lower is better','← 越低越好') : t('Higher is better →','越高越好 →')}</span>
      ${goal?`<span class="row"><i class="swatch lime"></i>${t('Baseline to target','基线至目标')}</span>`:''}
      ${margin!=null?`<span class="row"><i class="swatch warn"></i>${t('Noise margin','噪声容限')} ±${margin}</span>`:''}
    </div>`;
}
function seeds() {
  return `<div><h3 class="row">${icon('seed')}${t('Research seeds','研究线索')}</h3>
    ${array(live.seeds).length ? `<ol class="seeds">${live.seeds.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>` : blank(t('No research seeds supplied.','暂无研究线索。'))}</div>`;
}
function contract() {
  const ev=evaluation;
  const rows=isMap ? [
    [t('Seed','种子目录'),ms.seed],[t('Snapshot mount','快照挂载点'),ms.snapshot_mount],
    [t('Submission directory','提交目录'),ms.submission_dir],[t('Entries file','条目文件'),ms.entries_file],
    [t('Deduplication key','去重键'),ms.dedup_key],[t('Merge policy','合并策略'),vocabulary(ms.merge)],
    [t('Review required','需要审核'),list(ms.review_required).map(vocabulary).join(', ') || t('None','无')],
    [t('Scoring','计分'),vocabulary(ms.score)]
  ] : [
    [t('Mode','评估模式'),vocabulary(ev.mode)],[t('Metric','评估指标'),ev.metric],[t('Direction','优化方向'),vocabulary(ev.direction)],
    [t('Baseline status','基线状态'),ev.baseline_status],[t('Wall-clock budget','按实际用时计时'),mission.wall_clock_budget],
    [t('Clock starts','计时起点'),vocabulary(mission.wall_clock_start)],[t('Wrap-up lead','收尾预留'),seconds(mission.wrapup_lead_sec)],
    [t('Verifier contract','验证器协议'),ev.verifier_contract],[t('Verification mode','验证模式'),vocabulary(mission.verify_mode)],
    [t('Submission mode','提交模式'),vocabulary(mission.submission_mode)]
  ];
  const title=isMap?t('Milestone protocol','里程碑协议'):t('Evaluation & budget contract','评估与预算约定');
  return `<div class="details">${seeds()}<div><h3 class="row">${icon('file')}${title}</h3>${fields(rows)}</div></div>`;
}
function paradigm() {
  const benchmark=`<div class="frame">${panel('ruler',t('Score ladder','分数标尺'),`<div class="tools mono small">${value(evaluation.metric)} ${pill(direction(),'pass')}</div>`)}
    <div id="ladder" class="ladder"></div></div>`;
  return `<section id="paradigm" class="band">
    ${heading(3,isMap?t('Progress map','进度地图'):t('Benchmark','基准评估'))}
    ${isMap ? mapPanel() : benchmark}${contract()}${isMap ? ledger() : ''}</section>`;
}

// Normalize the two Progress Map schemas once, including implicit parent links.
const statuses=['formal','informal','definition','open','decomposed','barrier','refuted'];
const statusName = key => t(['Formal proved','Informal proved','Definition','Open','Decomposed','Barrier','Refuted'],
  ['形式化已证','非形式化已证','定义','待解','已分解','障碍','已反驳'])[statuses.indexOf(key)];
function resolution(n) {
  const [role,s,f,i]=[n.role || n.kind,n.status,n.formal_resolution,n.informal_resolution].map(x=>str(x).toLowerCase());
  if (role==='definition') return 'definition';
  if (role==='barrier' || s==='barrier') return 'barrier';
  if ([s,f,i].includes('refuted')) return 'refuted';
  if (f==='proved' || s==='formal_proved' || (s==='proved' && i!=='proved')) return 'formal';
  if (i==='proved' || s==='informal_proved') return 'informal';
  return s==='decomposed'?'decomposed':'open';
}
const cardW=208, cardH=60, column=336, mapTop=32;
let graph, camera=null, drag=null;
function prepareMap() {
  const nodes=array(pm.nodes).map((n,index)=>({
    ...n,index,id:str(n.id ?? index),layer:str(n.layer ?? 'L0'),discipline:str(n.discipline || 'general'),
    resolution:resolution(n),incoming:[],outgoing:[],blocked:[],
    search:[n.title,n.id,n.lean_name,n.notes].map(str).join(' ').toLowerCase()
  }));
  const byId=new Map(nodes.map(n=>[n.id,n]));
  const refs=new Map(array(pm.references).map(r=>[str(r.id),r]));
  const layers=[...new Set(nodes.map(n=>n.layer))].sort(natural);
  const routes=[];
  function addRoute(r, target) {
    if (!target) return;
    const premises=array(r.premises).map(str);
    const blockers=array(r.obstructed_by).map(str);
    const type=blockers.length || r.bridge_state==='obstructed' ? 'blocked' : r.polarity==='negative' ? 'negative' :
      r.bridge_state==='conjectured' ? 'conjecture' : 'direct';
    const route={...r,premises,blockers,target:target.id,type,index:routes.length};
    routes.push(route);
    target.incoming.push(route);
    premises.forEach(id=>byId.get(id)?.outgoing.push(route));
    blockers.forEach(id=>byId.get(id)?.blocked.push(route));
  }
  for (const r of array(pm.routes)) addRoute(r,byId.get(str(r.target)));
  for (const n of nodes) {
    if (!n.incoming.length && array(n.parents).length) addRoute({premises:n.parents,implicit:true},n);
  }
  // Allocate space for every alternative gate, even in very dense cells.
  let y=0;
  const lanes=[...new Set(nodes.map(n=>n.discipline))].map(name=>{
    const group=nodes.filter(n=>n.discipline===name);
    const stacks=layers.map(layer=>group.filter(n=>n.layer===layer));
    const pitch=n=>Math.max(cardH+15,26*n.incoming.length+8);
    const heights=stacks.map(stack=>stack.reduce((h,n)=>h+pitch(n),0));
    const height=Math.max(...heights,88)+36;
    stacks.forEach((stack,col)=>{
      let at=y+(height-heights[col])/2;
      for (const n of stack) {
        n.x=col*column+106;
        n.y=at+pitch(n)/2;
        at+=pitch(n);
      }
    });
    const lane={name,y,height,count:group.length,proved:group.filter(n=>['formal','informal'].includes(n.resolution)).length};
    y+=height;
    return lane;
  });
  graph={nodes,byId,refs,layers,lanes,routes,width:column*layers.length,height:y,matches:[],cursor:0};
  camera=null;
  if (!byId.has(state.selected)) state.selected=null;
  if (!lanes.some(l=>l.name===state.discipline)) state.discipline='';
}
const nice = s => vocabulary(s).replaceAll('_',' ').replace(/^[a-z]/,c=>c.toUpperCase());
function nodeTitle(n) {
  const title=str(n.title || n.id), m=title.match(/^(.+?)\s+\/\s+(.+)$/);
  return m && /[\u3400-\u9fff]/.test(m[1]) ? t(m[2],m[1]) : title;
}
function wrapTitle(title) {
  const rows=[];
  let rest=Array.from(title.trim().slice(0,150));
  const width=c=>/[^\x00-\xff]/.test(c)?13:/[MW@%A-Z]/.test(c)?10:/[fijlt .,'-]/.test(c)?4.5:7.6;
  for (let row=0;rest.length && row<2;row++) {
    let w=0,cut=0,space=0;
    while (cut<rest.length && w+width(rest[cut])<=176) {
      if (/\s/.test(rest[cut])) space=cut;
      w+=width(rest[cut++]);
    }
    if (row===1 && cut<rest.length) {
      while (w>162) w-=width(rest[--cut]);
      rows.push(rest.slice(0,cut).join('').trimEnd()+'…');
      break;
    }
    if (cut<rest.length && space>cut*.44 && rest[cut]!==' ') cut=space;
    rows.push(rest.splice(0,cut).join(''));
    while (rest[0]===' ') rest.shift();
  }
  return rows;
}
function nodeSVG(n) {
  const role=n.role || n.kind, goal=role==='goal';
  const lines=wrapTitle(nodeTitle(n));
  const micro=join([n.layer,vocabulary(role)]).toUpperCase();
  return `<g class="node ${n.resolution}" role="button" tabindex="0" aria-pressed="false" data-node="${n.index}" data-node-id="${esc(n.id)}"
    aria-label="${esc(n.title || n.id)} · ${statusName(n.resolution)}" transform="translate(${n.x} ${n.y-cardH/2})">
    <title>${esc(n.title || n.id)} · ${statusName(n.resolution)} · ${esc(n.id)}</title>
    <rect class="card" width="${cardW}" height="${cardH}" rx="5"/>
    <rect x="1" y="5" width="3" height="50" rx="1.5" fill="currentColor"/>
    <text class="micro" x="14" y="16">${esc(micro.slice(0,23))}</text>
    ${goal?'<path d="m191 6 2.2 4.6 5 .6-3.6 3.6.8 5-4.4-2.4-4.5 2.4.9-5-3.6-3.6 5-.6Z" fill="currentColor"/>':''}
    ${lines.map((line,i)=>`<text class="title" x="14" y="${lines.length===1?41:34+i*16}">${esc(line)}</text>`).join('')}
  </g>`;
}
function gateSVG(x,y,and) {
  return `<g transform="translate(${x} ${y})" color="var(--${and?'lime':'or'})" fill="var(--s2)" stroke="currentColor">
    ${and?'<rect x="-10" y="-10" width="20" height="20" rx="4"/>':'<path d="M0 -13 13 0 0 13 -13 0Z"/>'}
    <text text-anchor="middle" y="4.5" fill="currentColor" stroke="none" font-size="14">${and?'∧':'∨'}</text>
  </g>`;
}
const routeColors={direct:'faint',blocked:'gold',negative:'pink',conjecture:'blue'};
function connectors() {
  const paths=[], gates=[];
  const markers=Object.entries(routeColors).map(([type,tone])=>`<marker id="tip-${type}" orient="auto" markerWidth="7" markerHeight="7" refX="6" refY="3.5" markerUnits="userSpaceOnUse">
    <path d="M0 0 7 3.5 0 7Z" fill="var(--${tone})"/></marker>`).join('');
  function curve(x1,y1,x2,y2) {
    const dx=Math.max(12,(x2-x1)*.46);
    if (x2>x1) return `M${x1} ${y1} C${x1+dx} ${y1} ${x2-dx} ${y2} ${x2} ${y2}`;
    // Same-layer and reverse implications turn in the inter-card gutter.
    const mid=y1+(y2>=y1?37:-37);
    return `M${x1} ${y1} C${x1+25} ${y1} ${x1+22} ${mid} ${x1} ${mid}
      H${x2-16} C${x2-36} ${mid} ${x2-25} ${y2} ${x2} ${y2}`;
  }
  function edge(key,idx,d,type,label) {
    const dual=type==='blocked' && graph.routes[idx].polarity==='negative';
    paths.push(`<g class="route ${type}" data-${key}="${idx}"><title>${esc(label)}</title>
      <path d="${d}" marker-end="url(#tip-${type})"/>${dual?`<path class="twin" d="${d}"/>`:''}
      <path class="hit" d="${d}"/></g>`);
  }
  for (const n of graph.nodes) {
    const many=n.incoming.length>1;
    const end=many?n.x-46:n.x;
    if (many) {
      gates.push(`<g class="gate" data-target="${n.index}">${gateSVG(n.x-33,n.y,false)}</g>`);
      edge('target',n.index,curve(n.x-20,n.y,n.x,n.y),'direct',t('Any route','任一路径'));
    }
    n.incoming.forEach((r,i)=>{
      const and=r.premises.length>1;
      const ax=n.x-(many?84:44), ay=n.y+(i-(n.incoming.length-1)/2)*26;
      const label=r.label || r.id || t('Parent link','父节点依赖');
      const draw=d=>edge('route',r.index,d,r.type,label);
      if (and) {
        gates.push(`<g class="gate" data-route="${r.index}">${gateSVG(ax,ay,true)}</g>`);
        draw(curve(ax+10,ay,end,n.y));
      }
      for (const id of r.premises) {
        const p=graph.byId.get(id);
        if (!p) continue;
        const from=p.x+cardW;
        if (many && !and && from<ax) {
          draw(curve(from,p.y,ax,ay)+curve(ax,ay,end,n.y).replace(/^M[^C]+/,' '));
        } else draw(curve(from,p.y,and?ax-10:end,and?ay:n.y));
      }
    });
  }
  return `<defs>${markers}</defs>${paths.join('')}${gates.join('')}`;
}
function mapSVG() {
  const g=graph;
  const bands=g.lanes.map((l,i)=>`<rect y="${l.y}" width="${g.width}" height="${l.height}" fill="var(--${i%2?'s1':'bg'})" stroke="var(--rule)"/>`).join('');
  const rules=g.layers.map((l,i)=>`<path d="M${column*i} 0v${g.height}" stroke="var(--rule)" stroke-dasharray="4 6"/>`).join('');
  const mini=g.nodes.map(n=>`<rect class="${n.resolution}" x="${n.x}" y="${n.y-23}" width="${cardW}" height="46" fill="currentColor"/>`).join('');
  return `<div id="viewport">
    <svg id="map" tabindex="0" aria-label="${t('Dependency map','依赖地图')}">
      <g id="world">${bands}${rules}${connectors()}${g.nodes.map(nodeSVG).join('')}</g><g id="rails"></g>
    </svg>
    <svg id="mini" viewBox="0 0 ${g.width} ${g.height}" aria-label="${t('Map overview','地图全览')}">
      ${mini}<rect id="window" stroke="var(--lime)" stroke-width="2" vector-effect="non-scaling-stroke" fill="var(--wash)"/>
    </svg></div>`;
}
function filterChips() {
  const all=(name,v)=>option(name,'',t('All','全部'),!v,'tag');
  const disciplines=graph.lanes.map(l=>option('discipline',l.name,esc(nice(l.name))+`<span class="mono">${l.count}</span>`,state.discipline===l.name,'tag')).join('');
  const filter=statuses.map(k=>option('status',k,dot(k)+statusName(k),state.status===k,'tag')).join('');
  return `<div class="filter-line"><span class="cap">${t('Discipline','学科')}</span><div class="tools">${all('discipline',state.discipline)}${disciplines}</div></div>
    <div class="filter-line"><span class="cap">${t('Status','状态')}</span><div class="tools">${all('status',state.status)}${filter}</div></div>`;
}
function mapKey() {
  const gate=(and,label)=>`<span class="row"><svg width="21" height="21" viewBox="0 0 28 28">${gateSVG(14,14,and)}</svg>${label}</span>`;
  const labels={direct:t('Implication / parent','蕴含或父节点'),negative:t('Negative / refutation','反向或反驳'),blocked:t('Obstructed','受障碍阻断'),conjecture:t('Conjectured bridge','猜想桥接')};
  return `<div class="map-key legend flex">
    ${gate(true,t('AND · all premises','与 · 全部前提'))}${gate(false,t('OR · any route','或 · 任一路径'))}
    ${Object.entries(labels).map(([k,label])=>`<span class="row"><svg width="28" height="12"><path class="route ${k}" d="M0 6h28"/></svg>${label}</span>`).join('')}
    </div>`;
}
function mapPanel() {
  if (!graph.nodes.length) return `<div class="frame panel-body">${blank(t('No nodes in the progress map yet.','进度地图暂无节点。'))}</div>`;
  return `<div class="frame">
    <div class="map-head between">
      ${search('node-search',t('Search title, ID, Lean name or notes','搜索标题、ID、Lean 名称或备注'),state.query)}
      <div class="tools"><span id="match-count" class="small mono muted" aria-live="polite"></span>
        ${btn('prev','‹','plain',t('Previous match','上一项'))}${btn('next','›','plain',t('Next match','下一项'))}
        ${btn('clear',t('Reset','重置'),'plain')}</div>
      <div class="tools zoom">${btn('minus','−','',t('Zoom out','缩小'))}
        <button id="percent" data-action="actual" title="${t('Reset to 100%','还原至 100%')}">100%</button>
        ${btn('plus','+','',t('Zoom in','放大'))}${btn('fit',t('Fit','适应画布'),'fit')}</div>
    </div>
    <div class="filters" id="filters">${filterChips()}</div>
    <div class="map-layout">${mapSVG()}<aside id="inspector"></aside></div>
    <div class="map-info between"><span>${t('Select a node to inspect its dependencies.','选择节点，查看依赖关系。')}</span>
      <span>${t('Drag to pan · Ctrl / ⌘ + wheel to zoom','拖动平移 · Ctrl / ⌘ + 滚轮缩放')}</span></div>
    ${mapKey()}</div>`;
}

// The world is transformed as one SVG group. The ruler and lane captions stay
// in viewport coordinates so panning and zooming never reduce their type size.
function bounds() {
  const vp=$('viewport');
  const w=vp.clientWidth || 980,h=vp.clientHeight || 560;
  const rail=w<540?82:134;
  return {w,h,rail,wide:w-rail,high:h-mapTop};
}
function fitZoom() {
  const b=bounds();
  return Math.min(1.1,(b.wide-12)/graph.width,(b.high-12)/graph.height);
}
function paintMap() {
  const b=bounds(), {z}=camera;
  const place=(origin,size,start,space)=>size*z<=space ? start+(space-size*z)/2 :
    clamp(origin,start+space-size*z-8,start+8);
  camera.x=place(camera.x,graph.width,b.rail,b.wide);
  camera.y=place(camera.y,graph.height,mapTop,b.high);
  const {x,y}=camera;
  $('world').setAttribute('transform',`translate(${x} ${y}) scale(${z})`);
  const rail=graph.lanes.map(l=>{
    const top=Math.max(mapTop,y+l.y*z), bottom=Math.min(b.h,y+(l.y+l.height)*z);
    if (bottom-top<14) return '';
    const label=nice(l.name), length=b.rail<100?10:18;
    const space=bottom-top;
    const ty=top+Math.min(space/2+4,22);
    return `<g><title>${esc(label)} · ${l.proved}/${l.count}</title>
      <path d="M0 ${top}h${b.rail}" stroke="var(--rule)"/>
      <text x="9" y="${ty}" class="lane">${esc(label.length>length?label.slice(0,length-1)+'…':label)}</text>
      ${space>41?`<text class="micro muted" x="9" y="${ty+16}">${l.proved}/${l.count} ${t('proved','已证')}</text>`:''}</g>`;
  }).join('');
  const header=graph.layers.map((l,i)=>{
    const px=x+(i*column+106+cardW/2)*z;
    return px>b.rail+8 && px<b.w ? `<text class="micro" x="${px}" y="20" text-anchor="middle">${esc(l.slice(0,12))}</text>` : '';
  }).join('');
  $('rails').innerHTML=`<rect width="${b.rail}" height="${b.h}" fill="var(--s1)" stroke="var(--strong)"/>${rail}
    <rect width="${b.w}" height="${mapTop}" fill="var(--s2)" stroke="var(--strong)"/>${header}
    <text class="micro muted" x="10" y="20">${t('LAYER →','层级 →')}</text>`;
  $('percent').textContent=Math.round(z*100)+'%';
  const mini=$('mini');
  mini.toggleAttribute('hidden',graph.nodes.length<=6 || z<=fitZoom()+.001);
  mini.style.width=Math.min(154,b.w*.25,b.h*.32*graph.width/graph.height)+'px';
  const extent={x:(b.rail-x)/z,y:(mapTop-y)/z,width:b.wide/z,height:b.high/z};
  for (const [key,v] of Object.entries(extent)) $('window').setAttribute(key,v);
}
function centerMap(x,y,z=camera.z) {
  const b=bounds();
  camera={x:b.rail+b.wide/2-x*z,y:mapTop+b.high/2-y*z,z};
  paintMap();
}
function zoomTo(scale,x,y) {
  const b=bounds();
  const z=clamp(scale,Math.min(.25,fitZoom()),2.4);
  x??=b.rail+b.wide/2;
  y??=mapTop+b.high/2;
  camera={x:x-(x-camera.x)*z/camera.z,y:y-(y-camera.y)*z/camera.z,z};
  paintMap();
}
function centerNode(n) {
  if (!n) return;
  const z=Math.min(bounds().wide/(cardW+20),Math.max(camera.z,.91));
  centerMap(n.x+cardW/2,n.y,z);
}
function resetCamera() {
  const b=bounds(), fit=fitZoom();
  if (graph.nodes.length<=6 || fit>=.7) {
    centerMap(graph.width/2,graph.height/2,fit);
  } else {
    // Start in the densest lane with connected neighbors on either side.
    const lane=graph.lanes.reduce((best,l)=>l.count>best.count?l:best);
    const middle=graph.nodes.filter(n=>n.discipline===lane.name).sort((a,b)=>a.x-b.x)[Math.floor(lane.count/2)];
    centerMap(middle.x+cardW/2,middle.y,clamp(b.wide/(column*3.65),.8,1));
  }
}
function highlightMap() {
  const chosen=graph.byId.get(state.selected);
  const active=!!(state.query.trim() || state.discipline || state.status);
  const matches=new Set(graph.matches.map(n=>n.id)), related=new Set(), links=new Set();
  if (chosen) {
    const queue=[chosen];
    while (queue.length) {
      const n=queue.pop();
      if (!n || related.has(n.id)) continue;
      related.add(n.id);
      for (const r of n.incoming) {
        links.add(r.index);
        for (const id of [...r.premises,...r.blockers]) queue.push(graph.byId.get(id));
      }
    }
    for (const r of [...chosen.outgoing,...chosen.blocked]) {
      links.add(r.index);
      related.add(r.target);
      r.premises.forEach(id=>related.add(id));
    }
  }
  $('world').querySelectorAll('.node').forEach(el=>{
    const n=graph.nodes[el.dataset.node];
    el.classList.toggle('dim',chosen?!related.has(n.id):active && !matches.has(n.id));
    el.classList.toggle('match',!chosen && active && matches.has(n.id));
    el.classList.toggle('chosen',n===chosen);
    el.setAttribute('aria-pressed',String(n===chosen));
  });
  $('world').querySelectorAll('.route,.gate').forEach(el=>{
    const r=graph.routes[el.dataset.route];
    const target=graph.nodes[el.dataset.target];
    const lit=chosen ? (r?links.has(r.index):target.incoming.some(a=>links.has(a.index))) :
      active && (r?matches.has(r.target) || r.premises.some(id=>matches.has(id)):matches.has(target.id));
    el.classList.toggle('dim',!!(active || chosen) && !lit);
    el.classList.toggle('lit',lit);
  });
}
function selectNode(n,center=true) {
  state.selected=n?.id ?? null;
  $('inspector').innerHTML=n ? inspector(n) : '';
  $('inspector').scrollTop=0;
  highlightMap();
  if (n && center) centerNode(n);
  else paintMap();
}
function matchCount() {
  const total=graph.matches.length;
  $('match-count').textContent=total ? `${graph.cursor+1} / ${total}` : t('No matches','无匹配项');
  for (const el of document.querySelectorAll('[data-action=prev],[data-action=next]')) el.disabled=!total;
}
function filterMap(move=true) {
  const q=state.query.trim().toLowerCase();
  graph.matches=graph.nodes.filter(n=>(!state.discipline || n.discipline===state.discipline) &&
    (!state.status || n.resolution===state.status) && n.search.includes(q));
  graph.cursor=0;
  matchCount();
  if (move) {
    selectNode(null);
    if (q || state.status || state.discipline) centerNode(graph.matches[0]);
    else resetCamera();
  } else highlightMap();
}
function stepMatch(step) {
  const len=graph.matches.length;
  if (!len) return;
  graph.cursor=(graph.cursor+len+step)%len;
  matchCount();
  selectNode(graph.matches[graph.cursor]);
}
function initMap() {
  const svg=$('map');
  if (!svg) return;
  if (!camera) resetCamera();
  else paintMap();
  filterMap(false);
  if (state.selected!=null) selectNode(graph.byId.get(state.selected));
  for (const event of ['pointerover','pointerout']) {
    svg.addEventListener(event,e=>{
      const part=e.target.closest('[data-route]');
      if (!part) return;
      svg.querySelectorAll('[data-route="'+part.dataset.route+'"]').forEach(el=>
        el.classList.toggle('tracing',event==='pointerover'));
    });
  }
  svg.addEventListener('wheel',e=>{
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    const b=svg.getBoundingClientRect();
    zoomTo(camera.z*Math.exp(-clamp(e.deltaY,-140,140)*.002),e.clientX-b.left,e.clientY-b.top);
  },{passive:false});
  let panned=false;
  svg.addEventListener('click',e=>{
    if (panned) e.stopPropagation();
    panned=false;
  });
  svg.addEventListener('pointerdown',e=>{
    if (e.button || drag) return;
    panned=false;
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,start:{...camera},moved:false};
  });
  svg.addEventListener('pointermove',e=>{
    if (drag?.id!==e.pointerId) return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if (!drag.moved && Math.hypot(dx,dy)<4) return;
    if (!drag.moved) {
      svg.setPointerCapture(e.pointerId);
      svg.classList.add('drag');
      panned=true;
      drag.moved=true;
    }
    camera.x=drag.start.x+dx;
    camera.y=drag.start.y+dy;
    paintMap();
  });
  const release=e=>{
    if (drag?.id!==e.pointerId) return;
    drag=null;
    svg.classList.remove('drag');
  };
  svg.addEventListener('pointerup',release);
  svg.addEventListener('pointercancel',release);
  svg.addEventListener('pointerleave',e=>{if (!drag?.moved) release(e)});
  svg.addEventListener('keydown',e=>{
    const key=e.key;
    const node=e.target.closest('[data-node]');
    if ((key==='Enter' || key===' ') && node) {
      e.preventDefault(); selectNode(graph.nodes[node.dataset.node]);
    } else if (key==='Escape') selectNode(null);
    else if (key==='+' || key==='-') zoomTo(camera.z*(key==='+'?1.22:1/1.22));
    else if (key.startsWith('Arrow')) {
      e.preventDefault();
      camera.x+=key==='ArrowLeft'?60:key==='ArrowRight'?-60:0;
      camera.y+=key==='ArrowUp'?60:key==='ArrowDown'?-60:0;
      paintMap();
    }
  });
  svg.addEventListener('focusin',e=>{
    if (e.target.matches('.node:focus-visible')) centerNode(graph.nodes[e.target.dataset.node]);
  });
  $('mini').addEventListener('pointerdown',e=>{
    const b=$('mini').getBoundingClientRect();
    centerMap((e.clientX-b.left)/b.width*graph.width,(e.clientY-b.top)/b.height*graph.height);
  });
  $('node-search').addEventListener('keydown',e=>{
    if (e.key==='Enter' && !e.isComposing) stepMatch(state.selected===null?0:1);
  });
}

// A deliberately small TeX reader. It emits text and a fixed set of formatting
// elements only. Unknown commands remain legible and the original is available.
const symbols=new Map(Object.entries({
  implies:' ⇒ ',Longrightarrow:' ⟹ ',Rightarrow:' ⇒ ',to:' → ',rightarrow:' → ',leftrightarrow:' ↔ ',iff:' ⇔ ',
  ne:' ≠ ',neq:' ≠ ',le:' ≤ ',leq:' ≤ ',ge:' ≥ ',geq:' ≥ ',gg:' ≫ ',ll:' ≪ ',succeq:' ≽ ',
  subseteq:' ⊆ ',subset:' ⊂ ',subsetneq:' ⊊ ',nsubseteq:' ⊈ ',supseteq:' ⊇ ',in:' ∈ ',notin:' ∉ ',
  bigcup:'⋃',bigcap:'⋂',cup:' ∪ ',cap:' ∩ ',emptyset:'∅',setminus:' ∖ ',not:'¬',neg:'¬',
  forall:'∀',exists:'∃',land:' ∧ ',lor:' ∨ ',vdash:' ⊢ ',nvdash:' ⊬ ',mid:' | ',sim:' ∼ ',
  approx:' ≈ ',equiv:' ≡ ',times:' × ',circ:' ∘ ',cdot:' · ',pm:' ± ',ldots:'…',cdots:'⋯',
  sum:'∑',prod:'∏',int:'∫',infty:'∞',lceil:'⌈',rceil:'⌉',lfloor:'⌊',rfloor:'⌋',
  alpha:'α',beta:'β',gamma:'γ',delta:'δ',epsilon:'ε',zeta:'ζ',eta:'η',theta:'θ',kappa:'κ',
  lambda:'λ',mu:'μ',nu:'ν',pi:'π',rho:'ρ',sigma:'σ',tau:'τ',phi:'φ',psi:'ψ',omega:'ω',
  Gamma:'Γ',Delta:'Δ',Theta:'Θ',Sigma:'Σ',Omega:'Ω',ell:'ℓ',Re:'ℜ',partial:'∂',
  quad:' ',qquad:'  ',left:'',right:'',bigl:'',bigr:'',Bigl:'',Bigr:'',displaystyle:''
}));
function math(tex,displayMode=false) {
  const raw=str(tex).replace(/\\(?:begin|end)\{(?:aligned|align\*?|equation\*?)\}/g,'')
    .replace(/\\not\s*\\subseteq\b/g,'\\nsubseteq ').replace(/\\not\s*\\in\b/g,'\\notin ');
  const tokens=raw.match(/\\(?:[A-Za-z]+|[\s\S])|[\s\S]/gu) || [];
  let at=0;
  function atom(depth) {
    if (at>=tokens.length) return '';
    const s=tokens[at++];
    if (depth>40) return esc(s);
    if (s==='{') return group(depth+1);
    if (s==='^' || s==='_') {
      const tag=s==='^'?'sup':'sub';
      return `<${tag}>${atom(depth+1)}</${tag}>`;
    }
    if (s==='&') return '';
    if (!s.startsWith('\\')) return esc(s);
    const cmd=s.slice(1);
    if (cmd==='\\') return '<br>';
    if ([' ',':',',',';','!'].includes(cmd)) return ' ';
    if (symbols.has(cmd)) return symbols.get(cmd);
    if (['mathsf','mathrm','mathbf','text','operatorname','mathcal','mathbb','bar','overline','widetilde','sqrt'].includes(cmd)) {
      while (tokens[at]===' ') at++;
      const v=atom(depth+1);
      if (cmd==='mathbb') return new Map([['N','ℕ'],['Z','ℤ'],['R','ℝ'],['C','ℂ'],['Q','ℚ']]).get(v) || v;
      if (cmd==='mathsf') return '<span class="sf">'+v+'</span>';
      if (cmd==='mathcal') return '<i>'+v+'</i>';
      if (cmd==='mathbf') return '<b>'+v+'</b>';
      if (cmd==='sqrt') return '√<span style="text-decoration:overline">'+v+'</span>';
      if (cmd==='bar' || cmd==='overline') return '<span style="text-decoration:overline">'+v+'</span>';
      if (cmd==='widetilde') return v+'̃';
      return v;
    }
    if (['frac','dfrac','overset','binom'].includes(cmd)) {
      const a=atom(depth+1),b=atom(depth+1);
      if (cmd==='overset') return b+'<sup>'+a+'</sup>';
      if (cmd==='binom') return '('+a+' '+t('choose','选')+' '+b+')';
      return `<span class="frac"><span>${a}</span><span>${b}</span></span>`;
    }
    return esc(cmd);
  }
  function group(depth) {
    let out='';
    while (at<tokens.length) {
      if (depth && tokens[at]==='}') { at++; break }
      out+=atom(depth);
    }
    return out;
  }
  return `<span class="math${displayMode?' display':''}">${group(0)}</span>`;
}
const formula = s => !s ? '' : state.tex ? `<pre class="tex">${esc(s)}</pre>` : math(s,true);
function jumpTo(id) {
  const node=graph.byId.get(str(id));
  return node ? `<button class="jump" data-action="node" data-key="${node.index}" title="${esc(node.id)}">${dot(node.resolution)}${esc(nodeTitle(node))} ↗</button>` : pill(esc(id));
}
function citation(r) {
  return `<div class="cite"><div class="mono muted small">${esc(r.id)}</div><strong>${value(r.title)}</strong>
    <p>${esc(join([list(r.authors).map(a=>a.name || str(a)).join(', '),r.year,r.venue]))}</p>
    ${r.note?`<p>${esc(r.note)}</p>`:''}</div>`;
}
function bridge(r,out=false) {
  const label=r.label || r.id || t('Parent link','父节点依赖');
  const color=r.type==='blocked'?'warn':r.type==='negative'?'fail':r.type==='conjecture'?'open':'informal';
  return `<div class="bridge"><strong>${esc(label)}</strong>
    <div class="tools">${r.polarity?pill(term(r.polarity),r.polarity==='negative'?'negative':''):''}
      ${r.bridge_state?pill(term(r.bridge_state),color):''}</div>
    ${out?`<div class="tools">${jumpTo(r.target)}</div>`:
      `<p class="cap">${t('Premises','前提')}</p><div class="tools">${r.premises.map(jumpTo).join('') || '—'}</div>
      ${formula(r.bridge_statement_tex)}
      ${r.blockers.length?`<p class="warn">${t('Obstructed by','阻断因素')}</p><div class="tools">${r.blockers.map(jumpTo).join('')}</div>`:''}
      ${r.notes?`<p>${esc(r.notes)}</p>`:''}`}</div>`;
}
function inspector(n) {
  const badges=[
    [t('Formal','形式化'),n.formal_resolution],[t('Informal','非形式化'),n.informal_resolution],
    [t('Statement','命题'),n.statement_state],[t('Plan','规划'),n.planning_state]
  ].map(([key,v],i)=>pill(esc(key)+' · '+term(v),v==='proved'?i?'informal':'pass':v==='refuted'?'fail':v==='open'?'open':'')).join('');
  const refs=array(n.reference_ids).map(id=>graph.refs.get(str(id))).filter(Boolean);
  const section=(label,body)=>`<div class="inspect"><h4 class="cap">${label}</h4>${body}</div>`;
  const routes=(label,rs,out)=>section(label+' · '+rs.length,rs.map(r=>bridge(r,out)).join('') || `<p class="muted">${t('None','无')}</p>`);
  return `<div class="dock between"><span class="cap">${t('Node inspector','节点详情')}</span>
      ${btn('tex',state.tex?t('Formatted','排版视图'):t('Raw TeX','TeX 源码'),'plain')}
      ${btn('close',icon('close'),'plain',t('Close','关闭'))}</div>
    <div class="inspect">
      ${pill(statusName(n.resolution),n.resolution)}
      <h3>${esc(n.title || n.id)}</h3><code class="muted">${esc(n.id)}</code>
      <div class="flex">${badges}</div>${formula(n.statement_tex)}
      ${n.lean_name?`<div class="between"><code class="grow">${esc(n.lean_name)}</code>${copyButton()}</div>`:''}
      ${fields([[t('Layer','层级'),n.layer],[t('Discipline','学科'),nice(n.discipline)],
        [t('Module','模块'),n.module],[t('Role','角色'),vocabulary(n.role)],[t('Kind','类型'),vocabulary(n.kind)],
        [t('Points cap','分值上限'),n.points_cap],[t('Budget bucket','预算分组'),vocabulary(n.budget_bucket)]])}
      ${n.notes?`<p>${esc(n.notes)}</p>`:''}
    </div>
    ${routes(t('Incoming routes','入向路径'),n.incoming,false)}
    ${routes(t('Outgoing routes','出向路径'),n.outgoing,true)}
    ${n.blocked.length?routes(t('Routes obstructed','阻断的路径'),n.blocked,true):''}
    ${refs.length?section(t('Linked literature','关联文献'),refs.map(citation).join('')):''}`;
}
function record(r) {
  return `<div class="cite"><div class="between"><strong>${value(r.title || r.id)}</strong>
    ${pill(value(r.display_value ?? r.value),'informal')}</div>
    ${r.claim_tex?math(r.claim_tex,true):''}
    <p>${esc(join([r.id,r.unit,r.domain,r.assumptions,r.source].map(str)))}</p></div>`;
}
function ledgerEntries() {
  const q=state.ledgerQuery.trim().toLowerCase();
  const entries=(rs,label,render)=>{
    const group=array(rs).filter(r=>!q || JSON.stringify(r).toLowerCase().includes(q));
    return group.length?`<h4 class="cap">${label} · ${group.length}</h4>${group.map(render).join('')}`:'';
  };
  return entries(pm.references,t('References','参考文献'),citation)+entries(pm.records,t('Records','研究记录'),record) ||
    blank(t('No matching references or records.','无匹配文献或记录。'));
}
function ledger() {
  const refs=array(pm.references).length,recs=array(pm.records).length;
  if (!refs && !recs) return '';
  return `<details id="ledger" class="frame ledger" ${state.ledger?'open':''}>
    <summary>${t('References & records','文献与记录')} ${pill(refs+' / '+recs)}</summary>
    <div class="panel-body">${search('ledger-search',t('Search references and records','搜索文献与记录'),state.ledgerQuery)}
      <div id="entries">${ledgerEntries()}</div></div></details>`;
}

// Source highlighting works on plain text. Each token is escaped exactly once,
// and the span classes come only from this lexer.
const keywords=new Map(Object.entries({
  python:'and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield True False None match case',
  bash:'if then else elif fi do done for in while until case esac function exit return export local set trap source echo printf cd unset declare read break continue test exec',
  dockerfile:'FROM AS COPY ADD WORKDIR ARG ENV RUN USER ENTRYPOINT CMD SHELL VOLUME LABEL STOPSIGNAL ONBUILD HEALTHCHECK EXPOSE',
  lean:'theorem lemma def have by let import open namespace variable example where structure inductive instance end axiom noncomputable universe section exact apply simp rw intro induction cases with sorry fun match if then else true false Type Prop',
  sql:'SELECT FROM WHERE HAVING ORDER BY GROUP UPDATE INSERT INTO CREATE TABLE VIEW UNION VALUES JOIN LEFT RIGHT FULL OUTER INNER ON NULL IN NOT OR AND AS CASE WHEN THEN ELSE END DISTINCT LIMIT OFFSET SET DELETE DROP ALTER ASC DESC WITH',
  javascript:'as async await break case catch class const continue debugger default delete do else export extends false finally for from function if import in instanceof let new null of return static super switch this throw true try typeof undefined var void while with yield interface type declare keyof readonly enum number string boolean implements public private protected',
  toml:'true false',json:'true false null',yaml:'true false null yes no'
}).map(([k,words])=>[k,new Set(words.split(' '))]));
function highlight(line,lang) {
  if (line.length>16000) return esc(line);
  if (lang==='markdown') {
    return line.split(/(`[^`]*`|\*\*[^*]+\*\*|^#{1,6} .*|^> .*|\[[^\]]+\]\([^)]*\))/g)
      .map((part,i)=>i%2?`<span class="${part.startsWith('`')?'st':'key'}">${esc(part)}</span>`:esc(part)).join('');
  }
  const words=keywords.get(lang);
  if (!words) return esc(line);
  if (lang==='toml' && /^\s*\[.+\]\s*(#.*)?$/.test(line)) return `<span class="kw">${esc(line)}</span>`;
  const comment=lang==='lean' || lang==='sql' ? '--' : lang==='javascript'?'//':lang==='json'?null:'#';
  const tokens=/"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`|\$(?:\{[^}]*\}|[\w?]+)|[A-Za-z_]\w*|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?|--|\/\/|#|[^\S\n]+|./g;
  let out='';
  for (const m of line.matchAll(tokens)) {
    const token=m[0],next=line.slice(m.index+token.length,m.index+token.length+32);
    if (token===comment) return out+`<span class="comment">${esc(line.slice(m.index))}</span>`;
    let cls='';
    if (words.has(['sql','dockerfile'].includes(lang)?token.toUpperCase():token)) cls='kw';
    else if (/^\s*:/.test(next) && ['json','yaml'].includes(lang) ||
             /^\s*=/.test(next) && lang==='toml' || token.startsWith('$')) cls='key';
    else if (/^['"`]/.test(token)) cls='st';
    else if (/^[.\d]/.test(token) && token!=='.') cls='num';
    else if (/^\w/.test(token) && /^\s*\(/.test(next)) cls='key';
    out+=cls?`<span class="${cls}">${esc(token)}</span>`:esc(token);
  }
  return out;
}
function source(text,language) {
  const key=str(language).toLowerCase();
  const lang=new Map(Object.entries({sh:'bash',shell:'bash',py:'python',ts:'javascript',js:'javascript',typescript:'javascript',jsonl:'json',md:'markdown',yml:'yaml',lean4:'lean',docker:'dockerfile'})).get(key) || key;
  return `<pre class="source" tabindex="0">${str(text).split(/\r?\n/).map(line=>`<span>${highlight(line,lang)}</span>`).join('')}</pre>`;
}
function safeLink(label,url) {
  const href=str(url).trim(), text=esc(label);
  if (!href || /[\u0000-\u0020\u007f\\]/.test(href) || href.startsWith('//')) return text;
  if (/^https?:\/\/[^/]/i.test(href)) return `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
  if (/^[^/?#]*:/.test(href)) return text;
  if (href.startsWith('#')) return `<a href="${esc(href)}">${text}</a>`;
  const file=files.findIndex(f=>f.path===href.replace(/^\.\//,''));
  if (file!==-1) return `<a href="#workspace" data-action="file-link" data-key="${file}">${text}</a>`;
  return `<a href="${esc(href)}" rel="noreferrer">${text}</a>`;
}
function inline(text,depth=0) {
  if (depth>5) return esc(text);
  const token=/`([^`\n]+)`|\[([^\]\n]+)\]\(([^()\s]+)\)|\$([^$\n]+)\$|(\*\*|__|~~|\*|_)(?=\S)(.+?)\4/g;
  let out='',at=0;
  for (const m of text.matchAll(token)) {
    out+=esc(text.slice(at,m.index));
    at=m.index+m[0].length;
    if (m[1]!=null) out+='<code>'+esc(m[1])+'</code>';
    else if (m[2]!=null) out+=safeLink(m[2],m[3]);
    else if (m[4]!=null) out+=math(m[4]);
    else if (m[5][0]==='_' && /\w/.test(text[m.index-1] || '')) out+=esc(m[0]);
    else {
      const tag=m[5]==='~~'?'del':m[5].length===2?'strong':'em';
      out+=`<${tag}>${inline(m[6],depth+1)}</${tag}>`;
    }
  }
  return out+esc(text.slice(at));
}
const headRE=/^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$/;
const fenceRE=/^ {0,3}(`{3,}|~{3,})\s*([^\s]*)/;
const bulletRE=/^(\s*)([-+*]|\d+[.)])\s+(.+)/;
const ruleRE=/^ {0,3}(?:-{3,}|\*{3,}|_{3,})\s*$/;
const cells = line => line.trim().replace(/^\||\|$/g,'').split(/(?<!\\)\|/).map(s=>s.trim().replace(/\\\|/g,'|'));
function markdown(md) {
  const toc=[],ids=new Set();
  function blocks(lines,depth=0) {
    if (depth>18) return esc(lines.join('\n'));
    let i=0,out='';
    const tableAt=j=>lines[j].includes('|') && lines[j+1]?.includes('|') && cells(lines[j+1]).every(s=>/^:?-{3,}:?$/.test(s));
    const special=j=>!lines[j].trim() || headRE.test(lines[j]) || fenceRE.test(lines[j]) || ruleRE.test(lines[j]) ||
      bulletRE.test(lines[j]) || /^\s*(?:>|\$\$)/.test(lines[j]) || tableAt(j);
    function items(level) {
      const first=lines[i].match(bulletRE);
      const ordered=/^\d/.test(first[2]), tag=ordered?'ol':'ul', indent=first[1].length;
      let html=ordered?`<ol start="${parseInt(first[2],10)}">`:'<ul>';
      while (i<lines.length) {
        const m=lines[i].match(bulletRE);
        if (!m || m[1].length!==indent || ordered!==/^\d/.test(m[2])) break;
        i++;
        html+='<li>'+inline(m[3]);
        while (i<lines.length && lines[i].trim()) {
          const sub=lines[i].match(bulletRE);
          if (sub && sub[1].length>indent && level<20) html+=items(level+1);
          else if (!sub && /^\s+/.test(lines[i])) html+=' '+inline(lines[i++].trim());
          else break;
        }
        html+='</li>';
      }
      return html+'</'+tag+'>';
    }
    while (i<lines.length) {
      const line=lines[i], head=line.match(headRE), fence=line.match(fenceRE);
      if (!line.trim()) { i++; continue }
      if (fence) {
        const code=[],lang=fence[2] || 'text';
        i++;
        while (i<lines.length && !lines[i].trimStart().startsWith(fence[1])) code.push(lines[i++]);
        i++;
        out+=`<figure class="frame"><figcaption class="between"><span class="cap">${term(lang)}</span>${copyButton()}</figcaption>${source(code.join('\n'),lang)}</figure>`;
      } else if (head) {
        const level=head[1].length, label=head[2];
        const base=label.toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu,'').trim().replace(/\s+/g,'-') || 'section';
        let id='md-'+base, serial=2;
        while (ids.has(id)) id='md-'+base+'-'+serial++;
        ids.add(id);
        toc.push({id,level,label});
        out+=`<h${level} id="${esc(id)}">${inline(label)}</h${level}>`;
        i++;
      } else if (line.trimStart().startsWith('$$')) {
        let body=line.trimStart().slice(2);
        i++;
        while (i<lines.length && !body.includes('$$')) body+='\n'+lines[i++];
        out+=math(body.split('$$')[0].trim(),true);
      } else if (ruleRE.test(line)) {
        out+='<hr>'; i++;
      } else if (/^\s*>/.test(line)) {
        const quote=[];
        while (i<lines.length && /^\s*>/.test(lines[i])) quote.push(lines[i++].replace(/^\s*> ?/,''));
        out+='<blockquote>'+blocks(quote,depth+1)+'</blockquote>';
      } else if (bulletRE.test(line)) {
        out+=items(0);
      } else if (tableAt(i)) {
        const align=cells(lines[i+1]).map(s=>s.endsWith(':')?s.startsWith(':')?'center':'right':'left');
        const row=(s,k)=>'<tr>'+cells(s).map((v,j)=>`<${k} style="text-align:${align[j] || 'left'}">${inline(v)}</${k}>`).join('')+'</tr>';
        out+='<div class="scroll"><table><thead>'+row(line,'th')+'</thead><tbody>';
        i+=2;
        while (i<lines.length && lines[i].includes('|') && !fenceRE.test(lines[i])) out+=row(lines[i++],'td');
        out+='</tbody></table></div>';
      } else {
        const p=[line];
        i++;
        while (i<lines.length && !special(i)) p.push(lines[i++]);
        out+='<p>'+p.map(s=>inline(s)+(s.endsWith('  ')?'<br>':'')).join(' ')+'</p>';
      }
    }
    return out;
  }
  const body=blocks(md.replace(/\r\n?/g,'\n').split('\n'));
  const nav=toc.length<2?'':`<nav class="toc"><div class="cap">${t('Contents','目录')}</div>${toc.map(h=>
    `<a href="#${esc(h.id)}" class="${h.level>2?'nested':''}">${esc(h.label.replace(/[`*_~]/g,''))}</a>`).join('')}</nav>`;
  return `<div class="reading ${nav?'':'solo'}">${nav}<article>${body}</article></div>`;
}
function brief() {
  const md=str(data.instruction_md);
  const controls=`<div class="tools"><div class="seg">${option('brief','rendered',t('Rendered','排版'),!state.raw)}
    ${option('brief','raw',t('Raw Markdown','Markdown 源码'),state.raw)}</div>
    ${btn('copy-md',icon('copy')+t('Copy Markdown','复制 Markdown'),'copy')}</div>`;
  const body=!md.trim() ? blank(t('No instructions in instruction.md.','instruction.md 暂无内容。')) :
    state.raw ? `<pre class="raw frame">${esc(md)}</pre>` : markdown(md);
  return heading(4,t('Research brief','研究任务书'),md?controls:'')+body;
}

// Package boundaries and explorer share the extractor's scope taxonomy.
function scopes() {
  const hidden=assets.filter(a=>a.visibility==='hidden').length;
  const publicCount=assets.filter(a=>a.visibility==='public').length;
  const entries=[
    ['agent',t('Agent','智能体'),'pass',t('Instructions, build context and public inputs.','任务书、构建上下文与公开输入。'),publicCount],
    ['verifier',t('Verifier','验证器'),'definition',clean?t('Scoring scripts run in a separate sandbox.','评分脚本在独立沙箱中运行。'):t('Scoring scripts run in the same sandbox.','评分脚本在同一沙箱中运行。')],
    ['hidden',t('Hidden','隐藏'),'fail',clean?t('Only the clean verifier receives tests/hidden/* and hidden assets.','仅洁净验证器可读取 tests/hidden/* 与隐藏资产。'):t('Hidden files and assets require clean-sandbox verification.','隐藏文件与资产需要洁净沙箱验证。'),hidden],
    ['authoring',t('Authoring','创作'),'warn',t('Stripped at launch · solution/*, organizer/*, PROVENANCE.json and assessments.','启动前移除 solution/*、organizer/*、PROVENANCE.json 和评估文件。')],
    ['milestone',t('Milestone','里程碑'),'decomposed',t('Seed records for the mounted progress snapshot.','挂载进度快照所用的种子记录。')],
    ['config',t('Config','配置'),'open',t('Mission, task and package metadata.','任务配置与归档元数据。')]
  ];
  return entries.map(([key,label,tone,desc,extra=0])=>({
    key,label,tone,desc,extra,count:files.filter(f=>f.scope===key).length
  }));
}
function runtimePanel() {
  const df=data.dockerfile;
  const path=df?.path || 'environment/Dockerfile';
  const index=files.findIndex(f=>f.path===path);
  return `<div class="frame">${panel('cpu',t('Execution runtime','运行环境'))}
    <div class="panel-body">
      ${fields([[t('Base image','基础镜像'),df?.base_image],[t('Build stages','构建阶段'),df?array(df.stages).length:null],
        [t('Network mode','网络模式'),vocabulary(res.network_mode)],
        [t('Processors','处理器'),str(res.gpus ?? '—')+' GPU · '+str(res.cpus ?? '—')+' CPU'],
        [t('Memory / storage','内存 / 存储'),gb(res.memory_mb)+' / '+gb(res.storage_mb)],
        [t('Agent timeout','智能体超时'),seconds(res.agent_timeout_sec)],
        [t('Verifier timeout','验证超时'),seconds(res.verifier_timeout_sec)],
        [t('Build timeout','构建超时'),seconds(res.build_timeout_sec)],
        [t('Verifier environment','验证环境'),vocabulary(res.verifier_environment_mode)],
        [t('Resource pool','资源池'),res.resource_pool]])}
      ${index>=0?`<button class="jump" data-action="file-link" data-key="${index}">${esc(path)} ${icon('arrow')}</button>`:blank(t('No Dockerfile in this package.','包中没有 Dockerfile。'))}
    </div></div>`;
}
function boundaryPanel() {
  const set=scopes().filter(s=>s.count || s.extra);
  const bars=set.map(s=>s.count?`<i class="${s.tone}" style="flex:${s.count}" title="${s.label} · ${s.count}"></i>`:'').join('');
  const rows=set.map(s=>{
    const body=`<span class="between"><span class="row">${dot(s.tone)}${s.label}</span>
      <b>${s.count} ${t('files','个文件')}${s.extra?' · '+s.extra+' '+t('assets','项资产'):''} ${s.count?'↗':''}</b></span><small>${s.desc}</small>`;
    return s.count?`<button class="scope-row" data-action="scope-link" data-key="${s.key}">${body}</button>`:`<div class="scope-row">${body}</div>`;
  }).join('');
  return `<div class="frame">${panel('lock',t('Visibility & isolation','可见性与隔离'))}
    <div class="panel-body"><div class="flex">${pill(mode())}</div><div class="scopes">${bars}</div>
    ${rows || blank(t('No files in this package.','包中暂无文件。'))}</div></div>`;
}
function stagedPanel() {
  const table=assets.map(a=>`<div class="asset"><h4 class="between">${value(a.id)}
    ${a.visibility==='hidden'?pill(icon('lock')+t('Hidden','隐藏'),'fail'):pill(term(a.visibility),a.visibility==='public'?'pass':'')}</h4>
    <table class="assets"><tbody>${[[t('Kind','类型'),term(a.kind)],[t('Mount','挂载路径'),value(a.mount_path)],
      [t('Size','大小'),bytes(a.size_bytes)],['SHA-256',hashButton(a.sha256)],[t('Source','来源'),value(a.source)]].map(([k,v])=>
        `<tr><td>${k}</td><td class="mono small">${v}</td></tr>`).join('')}</tbody></table></div>`).join('');
  return `<div class="frame assets">${panel('layers',t('Staged assets','外部资产'),pill(assets.length))}
    <div class="panel-body">${table || `<p class="row small" style="padding-top:8px">${dot('pass')}${t('Self-contained package · no external assets.','独立包，无外部资产。')}</p>`}</div></div>`;
}
function sandbox() {
  return `<section class="band" id="sandbox">${heading(5,t('Sandbox & isolation','沙箱与隔离边界'))}
    <div class="sandbox">${runtimePanel()}${boundaryPanel()}${stagedPanel()}</div></section>`;
}
function fileFilters() {
  return option('scope','',t('All','全部'),!state.scope,'tag')+scopes().filter(s=>s.count)
    .map(s=>option('scope',s.key,dot(s.tone)+s.label,state.scope===s.key,'tag')).join('');
}
function workspace() {
  return `<section class="band" id="workspace">${heading(6,t('Package workspace','包工作区'),
    `<div class="cap">${files.length} ${t('files','个文件')} · ${bytes(src.size_bytes)}</div>`)}
    <div class="explorer frame">
      <aside class="browser"><div><div id="file-filters" class="tools">${fileFilters()}</div>
        ${search('file-search',t('Search files','搜索文件'),state.fileQuery)}</div><div id="tree"></div></aside>
      <div id="viewer"></div>
    </div></section>`;
}
function showFile(f) {
  if (!f) {
    $('viewer').innerHTML=blank(t('No matching files.','没有匹配的文件。'));
    return;
  }
  const scope=scopes().find(s=>s.key===f.scope);
  const binary=f.binary || f.language==='binary';
  const readable=!binary && typeof f.content==='string';
  $('viewer').innerHTML=`<div class="file-head between">
    <div class="grow"><div class="row mono">${icon('file')}${esc(f.path)}</div>
      <div class="tools" style="margin-top:7px">${scope?pill(scope.label,scope.tone):''}
        <small class="mono">${term(f.language)} · ${bytes(f.size)} · SHA-256 ${esc(str(f.sha256).slice(0,12) || '—')}</small>
      </div></div>
      ${readable?btn('copy-file',icon('copy')+t('Copy','复制'),'copy'):''}
    </div>
    ${f.truncated?`<div class="notice">${t('Truncated preview. Only the embedded portion is available.','预览已截断，仅显示已嵌入的部分。')}</div>`:''}
    ${binary?`<div class="notice">${t('Binary file · contents omitted from the preview.','二进制文件，预览中不包含文件内容。')}</div>`:
      readable ? source(f.content,f.language) : blank(t('File contents unavailable.','文件内容不可用。'))}`;
}
function updateTree() {
  const q=state.fileQuery.trim().toLowerCase();
  const visible=files.map((f,i)=>({f,i})).filter(({f})=>
    (!state.scope || state.scope===f.scope) && str(f.path).toLowerCase().includes(q));
  const current=visible.find(({f})=>f.path===state.file) || visible[0];
  if (current) state.file=current.f.path;
  const colors=new Map(scopes().map(s=>[s.key,s.tone]));
  const folder=()=>({dirs:new Map(),items:[]}), tree=folder();
  for (const {f,i} of visible) {
    const parts=str(f.path).split('/');
    let parent=tree;
    // Bound nesting depth for malformed archives, preserving the entire tail.
    for (let j=0;j<Math.min(32,parts.length-1);j++) {
      if (!parent.dirs.has(parts[j])) parent.dirs.set(parts[j],folder());
      parent=parent.dirs.get(parts[j]);
    }
    const name=parts.slice(Math.min(32,parts.length-1)).join('/');
    const item=`${dot(colors.get(f.scope) || 'muted')}<span class="ellipsis grow">${esc(name)}</span>
      ${f.executable?'<em>+x</em>':''}<small>${bytes(f.size)}</small>`;
    parent.items.push(`<button class="file" data-action="file" data-key="${i}" title="${esc(f.path)}" aria-pressed="${current.i===i}">${item}</button>`);
  }
  const render=dir=>[...dir.dirs].map(([name,child])=>`<details open><summary>${icon('folder')}<span class="ellipsis" title="${esc(name)}">${esc(name)}</span></summary>${render(child)}</details>`).join('')+dir.items.join('');
  $('tree').innerHTML=render(tree) || blank(t('No matching files.','无匹配文件。'));
  $('file-filters').innerHTML=fileFilters();
  const selected=$('tree').querySelector('[aria-pressed=true]');
  if (selected) {
    const treeBox=$('tree').getBoundingClientRect(),fileBox=selected.getBoundingClientRect();
    if (fileBox.bottom>treeBox.bottom || fileBox.top<treeBox.top) {
      $('tree').scrollTop+=fileBox.top-treeBox.top-treeBox.height/2;
    }
  }
  showFile(current?.f);
}
function revealFile(index,scope='') {
  state.fileQuery='';
  $('file-search').value='';
  state.scope=scope;
  state.file=files[index]?.path || '';
  updateTree();
  $('workspace').scrollIntoView();
}
const commandNames=new Map(Object.entries({
  'Run 4-way Docker test & measure baseline':'运行 Docker 四项测试并测量基线',
  'Re-run strict static lint':'重新运行严格静态检查',
  'Pack deterministic .mission archive':'打包可复现的 .mission 归档',
  'Dry-run HFM submission':'模拟提交至 HFM',
  'Inspect manifest & integrity':'检查清单与完整性',
  'Submit to HFM':'提交至 HFM'
}));
function headline() {
  const s=str(ready.headline);
  if (state.lang!=='zh') return s;
  const n=s.match(/\d+/)?.[0];
  if (s.includes('lint failure')) return `提交前须修复 ${n} 项静态检查错误`;
  if (s.startsWith('Baseline unmeasured')) return '基线尚未测量，请运行 Docker 离线验证以确定指标';
  if (s.startsWith('Local Docker')) return '本地 Docker 测试存在失败项';
  if (s.startsWith('Static lint passed')) return '静态检查通过，请在提交前运行 Docker 验证';
  if (s.startsWith('Ready to pack')) return `可打包提交，另有 ${n} 条提醒`;
  if (s.startsWith('Lint passed with')) return `静态检查通过，有 ${n} 条警告`;
  if (s.startsWith('All static checks')) return '静态检查与验证均通过，可提交';
  return s;
}
function footer() {
  const [tone,label]=readiness();
  return `<footer id="actions"><div class="next">
    <div class="flex"><span class="index">07</span><span class="cap">${t('Author actions','作者操作')}</span>${pill(dot(tone)+label,tone)}</div>
    <h2>${esc(headline() || label)}</h2><div class="commands">
    ${array(ready.next_commands).map(c=>`<div class="cmd">${esc(t(c.label,commandNames.get(c.label) || c.label))}${command(c.cmd)}</div>`).join('')}
    </div></div>
    <div class="colophon between"><div class="row">${mark}<span>Human Frontier Mission · hfm-mission v${value(data.tool_version)} · ${t('Generated','生成于')} ${value(data.generated_at)}</span></div>
    <a href="#overview">${t('Back to top','返回顶部')} ↑</a></div></footer>`;
}

// Page lifecycle. Only an explicit live reload contacts the local server.
let toastTimer,loading=false,scrollPending=false;
function toast(msg) {
  clearTimeout(toastTimer);
  $('toast').textContent=msg;
  $('toast').classList.add('show');
  toastTimer=setTimeout(()=>$('toast').classList.remove('show'),2100);
}
async function copyText(button) {
  const action=button.dataset.action;
  const file=files.find(f=>f.path===state.file);
  const figure=button.closest('figure');
  const text=action==='copy-md'?data.instruction_md : action==='copy-file'?file?.content :
    button.dataset.copy ?? (figure ? Array.from(figure.querySelectorAll('.source>span'),line=>line.textContent).join('\n') :
      button.parentElement.querySelector('code')?.textContent);
  if (text==null || button.classList.contains('success')) return;
  try {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const input=document.createElement('textarea');
      input.value=text;
      input.style.cssText='position:fixed;inset:0;opacity:0;pointer-events:none';
      document.body.append(input);
      try {
        input.select();
        if (!document.execCommand('copy')) throw Error();
      } finally {
        input.remove();
        button.focus({preventScroll:true});
      }
    }
    const old=button.innerHTML;
    button.classList.add('success');
    button.textContent=t('Copied ✓','已复制 ✓');
    setTimeout(()=>{button.classList.remove('success');button.innerHTML=old},1450);
  } catch {
    toast(t('Copy unavailable. Select the text to copy it manually.','无法自动复制，请选中文本后手动复制。'));
  }
}
function spy() {
  scrollPending=false;
  const links=[...$('jumps').querySelectorAll('a')];
  let active=links[0];
  for (const a of links) {
    if ($(a.hash.slice(1)).getBoundingClientRect().top<=Math.max(90,innerHeight*.18)) active=a;
    a.removeAttribute('aria-current');
  }
  if (scrollY+innerHeight>=root.scrollHeight-2 && scrollY>0) active=links.at(-1);
  active.setAttribute('aria-current','location');
}
function draw(keep=false) {
  const anchor=keep && [...document.querySelectorAll('main>section,main>footer')].reverse().find(el=>el.getBoundingClientRect().top<=90);
  const before=anchor && anchor.getBoundingClientRect().top;
  const codeY=$('viewer')?.querySelector('pre')?.scrollTop || 0;
  const inspectY=$('inspector')?.scrollTop || 0;
  drag=null;
  root.lang=t('en','zh-CN');
  document.title=`${str(live.title || mission.slug || 'HFM Mission')} — HFM ${t('Mission Preview','任务预览')} (${str(mission.slug || 'mission')})`;
  masthead();
  $('app').innerHTML=overview()+quality()+paradigm()+`<section id="brief" class="band">${brief()}</section>`+sandbox()+workspace()+footer();
  updateTree();
  drawLadder();
  initMap();
  if ($('inspector')) $('inspector').scrollTop=inspectY;
  const code=$('viewer').querySelector('pre');
  if (code) code.scrollTop=codeY;
  if (anchor) window.scrollBy(0,$(anchor.id).getBoundingClientRect().top-before);
  spy();
}
async function reload() {
  if (loading || data.live_reload!==true) return;
  loading=true;
  const button=$('bar').querySelector('[data-action=reload]');
  button.disabled=true;
  try {
    const response=await fetch('/api/mission.json',{cache:'no-store'});
    if (!response.ok) throw Error('HTTP '+response.status);
    const payload=await response.json();
    if (!payload?.mission || payload.error) throw Error(t('Invalid mission data','任务数据无效'));
    setData(payload);
    draw(true);
    toast(t('Updated · ','已更新 · ')+new Date().toLocaleTimeString(root.lang));
  } catch (err) {
    toast(t('Reload failed · ','刷新失败 · ')+err.message);
  } finally {
    loading=false;
    button.disabled=false;
  }
}
function closeMenu() {
  $('jumps').classList.remove('visible');
  $('menu').setAttribute('aria-expanded','false');
}
document.addEventListener('click',event=>{
  const target=event.target;
  const control=target.closest('[data-action]');
  const node=target.closest('[data-node]');
  if (node) { selectNode(graph.nodes[node.dataset.node]); return }
  if (!control) {
    closeMenu();
    if (target.closest('#map') && state.selected!==null) selectNode(null);
    const href=target.closest('article a')?.getAttribute('href');
    if (href?.startsWith('#') && $('md-'+href.slice(1))) {
      event.preventDefault();
      location.hash='md-'+href.slice(1);
    }
    return;
  }
  event.preventDefault();
  const {action,key}=control.dataset;
  if (action!=='menu') closeMenu();
  switch (action) {
    case 'menu':
      control.setAttribute('aria-expanded',String($('jumps').classList.toggle('visible')));
      break;
    case 'theme':
      root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';
      break;
    case 'lang':
      if (state.lang!==key) {state.lang=key;draw(true)}
      break;
    case 'reload': reload(); break;
    case 'print': window.print(); break;
    case 'copy': case 'copy-file': case 'copy-md': copyText(control); break;
    case 'both':
      state.both=!state.both;
      control.closest('.abstract').outerHTML=abstract();
      break;
    case 'lint':
      state.issues=key==='issues';
      $('lint').innerHTML=lint();
      break;
    case 'brief':
      state.raw=key==='raw';
      $('brief').innerHTML=brief();
      break;
    case 'scope-link': revealFile(-1,key); break;
    case 'file-link': revealFile(+key); break;
    case 'scope':
      state.scope=key;
      updateTree();
      break;
    case 'file':
      state.file=files[key].path;
      $('tree').querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
      control.setAttribute('aria-pressed','true');
      showFile(files[key]);
      break;
    case 'discipline': case 'status':
      state[action]=key;
      control.parentElement.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b===control)));
      filterMap();
      break;
    case 'clear':
      state.discipline=state.status=state.query='';
      $('node-search').value='';
      $('filters').innerHTML=filterChips();
      filterMap();
      break;
    case 'prev': stepMatch(-1); break;
    case 'next': stepMatch(1); break;
    case 'node': selectNode(graph.nodes[key]); break;
    case 'close': selectNode(null); break;
    case 'tex': {
      const y=$('inspector').scrollTop;
      state.tex=!state.tex;
      $('inspector').innerHTML=inspector(graph.byId.get(state.selected));
      $('inspector').scrollTop=y;
      break;
    }
    case 'fit': centerMap(graph.width/2,graph.height/2,fitZoom()); break;
    case 'actual': zoomTo(1); break;
    case 'plus': zoomTo(camera.z*1.25); break;
    case 'minus': zoomTo(camera.z/1.25); break;
  }
});
document.addEventListener('input',e=>{
  const input=e.target;
  if (input.id==='node-search') {state.query=input.value;filterMap()}
  if (input.id==='file-search') {state.fileQuery=input.value;updateTree()}
  if (input.id==='ledger-search') {state.ledgerQuery=input.value;$('entries').innerHTML=ledgerEntries()}
});
document.addEventListener('toggle',e=>{
  if (e.target.id==='passes') state.passes=e.target.open;
  if (e.target.id==='ledger') state.ledger=e.target.open;
},true);
document.addEventListener('keydown',e=>{
  if (e.key==='Escape') {
    closeMenu();
    if (state.selected!==null && $('inspector') && !e.target.matches('input')) selectNode(null);
  }
});
window.addEventListener('scroll',()=>{
  if (!scrollPending) {scrollPending=true;requestAnimationFrame(spy)}
},{passive:true});
window.addEventListener('resize',()=>{
  drawLadder();
  if ($('map')) paintMap();
  spy();
});
let printCamera;
window.addEventListener('beforeprint',()=>{
  if ($('map')) {
    printCamera={...camera};
    centerMap(graph.width/2,graph.height/2,fitZoom());
  }
});
window.addEventListener('afterprint',()=>{
  if (printCamera && $('map')) {camera=printCamera;paintMap();printCamera=null}
});
setData(JSON.parse($('hfm-mission-data').textContent));
draw();
})();
</script>
</body>
</html>
"""
