"""CSS + JS of the UX layer (build_ux.py). Plain JS with JSDoc types, class prefix ux-, mounted inside #root.
UI strings go through T(en, vi); raw data is wrapped in .obsraw. Nothing here calls the network.
"""

CSS = r"""
/* UX:CSS:START */
/* ---- design tokens (on .viz-root): spacing, type, motion. Colours, radii and elevation are in ONE block, the rd-tokens style
   (TOKENS below, round 3 D_identity 3.8), last in <head>; the old scoped colour definitions were removed ---- */
/* spacing / type / motion tokens: RD:TOKENS v2 (COMMON block) */
/* WCAG AA: de-emphasis by colour, not by opacity (opacity drops contrast below 4.5:1); text on fills is set by the
   contrast guard in the JS (black or white, whichever reads better on the real background, per theme) */
.gch.s-none,.nr-tier.prop,.seg button[aria-selected="false"] .tx small,.nr-phases li,.nr-phases .nr-ph{opacity:1!important}
.gch.s-none,.nr-tier.prop,.nr-pn,.nr-ps{color:var(--text-secondary)!important}
.seg button[aria-selected="false"] .ic{opacity:1!important;filter:none!important;background:var(--surface-2)!important}
.seg button[aria-selected="true"] .ic{background:var(--ux-accent)!important}.seg button[aria-selected="true"]{--ring:var(--ux-accent)!important}
.badge.fix,.rs-good,.rs-v.improves{color:var(--good)!important}.badge.rel{color:var(--critical)!important}
.gch.s-fail{color:var(--critical)!important}
/* one place per fact: the decision banner carries the verdict, phase and data ages of "Where we are" */
#uxDecision~#dkWhere #dkWhereB>div:first-child,#uxDecision~#dkWhere .dk-phase,#uxDecision~#dkWhere .dk-ages{display:none}
.pills .k{display:none}.pills .grp{font-size:var(--fs-label)}.pills .c{font-size:var(--fs-label)}
/* missing data is not a verdict: dashed, neutral, with "?" */
.tdy-v[data-verb="no_data"]{border-style:dashed!important;color:var(--text-secondary)!important;background:transparent!important}.tdy-v[data-verb="no_data"]::before{content:"?";font-weight:800}
.ux-btn.pri code{background:transparent!important;color:inherit!important;border:0!important}
#obsBar.ux-stalescope *:not(#uxBarStale):not(#uxBarStale *){color:var(--text-secondary)!important;border-color:var(--border)!important;background-color:transparent!important}
.rs-card:has(.rs-badge) .rs-good,.rs-card:has(.rs-badge) .rs-bad,.rs-card:has(.rs-badge) .rs-v{color:var(--text-secondary)!important}
.viz-root p.sub,.viz-root .sdesc{font-size:13px;line-height:1.5}
#bars .home[style*="right"]{background:var(--surface-1);color:var(--text-primary)!important;border-radius:4px;padding:0 6px!important}
.tr-term-note .gch,.tr-term .gch{color:#e6edf3!important;border-color:#8b949e!important}
.viz-root :focus-visible{outline:2px solid var(--ux-focus);outline-offset:2px}
.viz-root a:visited{color:var(--series-1)}
.ux-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.ux-skip{position:absolute;left:8px;top:-60px;z-index:100;background:var(--surface-1);color:var(--text-primary);padding:8px 12px;border:2px solid var(--ux-focus);border-radius:8px}
.ux-skip:focus{top:8px}
/* expert review U1: the pinned nav covered most of a phone screen / 200 % zoom: pin it only on large screens */
@media (max-width:767px),(max-height:500px){.vnav{position:static!important;top:auto!important}}
/* U2: reflow at 320 px - wide tables and code scroll inside their box, never the page */
@media (max-width:400px){.viz-root table{display:block;max-width:100%;overflow-x:auto}.viz-root pre,.viz-root code{white-space:pre-wrap;overflow-wrap:anywhere}
  .viz-root .obs-scroll,.viz-root .tiles,.viz-root .cards{max-width:100%;overflow-x:auto}.viz-root img,.viz-root svg{max-width:100%;height:auto}
  .viz-root section[data-view] *{min-width:0;max-width:100%}.viz-root section[data-view] .tdy-v{white-space:normal}
  .viz-root section[data-view] [class*=grid],.viz-root section[data-view] .ob-tiers{grid-template-columns:minmax(0,1fr)!important}
  .viz-root .ob-cmd-list,.viz-root .obs-jobs{grid-template-columns:minmax(0,1fr)!important}.viz-root .obs-jobs a,.viz-root .ent-t{overflow-wrap:anywhere;white-space:normal}
  .viz-root .bars,.viz-root .q{overflow-x:auto}
  .viz-root #bars{grid-template-columns:minmax(0,1fr) auto!important}.viz-root #bars>*{min-width:0}
  .viz-root{overflow-x:clip}   /* the closed (off-canvas) drawers must not widen the page */
  .viz-root section[data-view] h1,.viz-root section[data-view] h2,.viz-root section[data-view] h3,.viz-root section[data-view] h4,.viz-root section[data-view] .val,.viz-root section[data-view] .hd{overflow-wrap:anywhere}}
/* U14: targets at least 24 px */
.viz-root .dk-copy,.viz-root .ent-i,.viz-root .copy,.viz-root button.sm{min-height:24px;min-width:24px}
.viz-root input[type=checkbox],.viz-root input[type=radio]{width:18px;height:18px;margin:3px}
/* ---- components ---- */
.ux-chip{display:inline-flex;align-items:center;gap:4px;width:max-content;max-width:100%;flex-shrink:0;box-sizing:border-box;font-size:var(--ux-fs-xs);font-weight:700;line-height:18px;padding:0 8px;border-radius:var(--ux-r-pill);border:1.5px solid currentColor;white-space:nowrap;vertical-align:middle}
.ux-chip::before{font-weight:800}
.ux-chip.ok{color:var(--ux-ok)}.ux-chip.ok::before{content:"✓"}
.ux-chip.warn{color:var(--ux-warn)}.ux-chip.warn::before{content:"!"}
.ux-chip.fail{color:var(--ux-fail)}.ux-chip.fail::before{content:"✗"}
.ux-chip.stale{color:var(--ux-warn);border-style:dashed}.ux-chip.stale::before{content:"⏱"}
.ux-chip.unk{color:var(--text-secondary);border-style:dashed}.ux-chip.unk::before{content:"?"}
.ux-chip.info{color:var(--ux-accent)}.ux-chip.info::before{content:"i"}
.ux-card{border:1px solid var(--border);border-radius:var(--ux-r-md);padding:var(--ux-s3);background:var(--surface-1);min-width:0;display:flex;flex-direction:column;gap:2px}
.ux-card .lab{font-size:var(--ux-fs-xs);font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--text-secondary)}
.ux-card .val{font-size:var(--ux-fs-xl);font-weight:700;font-variant-numeric:tabular-nums;color:var(--text-primary);line-height:1.15}
.ux-card .val small{font-size:var(--ux-fs-sm);font-weight:600;color:var(--text-secondary);margin-left:4px}
.ux-card .def{font-size:var(--ux-fs-xs);color:var(--text-secondary)}
.ux-card .dl{font-size:var(--ux-fs-xs);font-weight:700}.ux-card .dl.good{color:var(--ux-ok)}.ux-card .dl.bad{color:var(--ux-fail)}.ux-card .dl.flat{color:var(--text-secondary)}
.ux-card svg{display:block;width:100%;height:28px}.ux-card svg polyline{fill:none;stroke:var(--ux-accent);stroke-width:1.6}
.ux-cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:var(--ux-s2)}
.ux-banner{border:1px solid var(--border);border-radius:var(--ux-r-md);padding:var(--ux-s3) var(--ux-s4);background:var(--surface-1);display:flex;flex-direction:column;gap:var(--ux-s2)}

.ux-q{margin:0 0 12px}
.ux-pill{display:inline-flex;align-items:center;gap:6px;max-width:min(520px,100%);min-width:0;font-size:var(--ux-fs-sm);text-decoration:none;color:var(--text-primary);border:1px solid var(--border);border-radius:var(--ux-r-sm);padding:3px 8px;background:var(--surface-1)}

.ux-pill .t{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.ux-pill[hidden]{display:none}
#dkWhere .dk-tile.ux-dup{display:none}#dkWhere .dk-tile.rb{border-color:var(--border)!important}
.ux-banner .hd .ux-chip{flex:none}.ux-banner .row .ux-chip{white-space:nowrap}
/* review P2-14 (phone 390 px): long check names / words in the verdict rows wrap instead of overflowing */
.ux-banner .row>*,.ux-banner .hd>*{min-width:0;overflow-wrap:anywhere}.ux-banner[data-ux="merge-verdict"] .row .ux-chip{white-space:normal;max-width:100%;overflow-wrap:anywhere}
.slow .b{background:var(--ux-accent)!important}
.ux-more>summary{cursor:pointer;font-size:var(--ux-fs-sm);color:var(--text-secondary);margin:8px 0 4px}
.ux-banner .hd{display:flex;flex-wrap:wrap;gap:var(--ux-s2);align-items:center}
/* A-M1: three lines of rule text from release_gate.py, so the Monitor says why in plain words (no AI) */
.ux-rules{margin:var(--ux-s2) 0;padding:var(--ux-s2) var(--ux-s3);border-radius:var(--ux-r-md);background:var(--surface-2)}
.ux-rules .rs-h{display:flex;gap:var(--ux-s2);align-items:center;font-size:var(--ux-fs-sm);color:var(--text-secondary);margin-bottom:4px}
.ux-rules .rs-b{border:1px solid var(--border);border-radius:999px;padding:0 8px;font-size:var(--fs-label)}
.ux-rules ol{margin:0;padding-left:20px}.ux-rules li{margin:2px 0;line-height:1.4;overflow-wrap:anywhere}
.ux-rules li:first-child{font-weight:650}.ux-rules a{color:inherit;text-decoration-color:var(--border)}
.ux-banner .hd h2{margin:0;font-size:var(--ux-fs-lg);line-height:1.3}
.ux-banner .hd .ux-vt{font-size:var(--ux-fs-md);line-height:1.35;flex:1 1 240px;min-width:0}
.ux-banner .row{display:grid;grid-template-columns:120px minmax(0,1fr);gap:var(--ux-s2);align-items:baseline;font-size:var(--ux-fs-md)}
.ux-banner .row>b{font-size:var(--ux-fs-xs);text-transform:uppercase;letter-spacing:.04em;color:var(--text-secondary)}
.ux-banner .acts{display:flex;flex-wrap:wrap;gap:var(--ux-s2);margin-left:auto}
.ux-btn{all:unset;cursor:pointer;display:inline-flex;align-items:center;gap:4px;font-size:var(--ux-fs-sm);font-weight:600;padding:4px 10px;border-radius:var(--ux-r-sm);border:1px solid var(--border);background:var(--surface-1);color:var(--text-primary)}
.ux-btn:hover{border-color:var(--ux-accent)}.ux-btn.pri{background:var(--ux-accent);border-color:var(--ux-accent);color:var(--on-accent,#fff)}
.ux-pr{display:inline-flex;gap:4px;align-items:baseline;max-width:100%;font-size:var(--ux-fs-sm);border:1px solid var(--border);border-radius:var(--ux-r-pill);padding:1px 8px;text-decoration:none;color:var(--text-primary)}
.ux-pr b{color:var(--ux-accent)}.ux-pr span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:26ch}
.ux-gate{display:inline-flex;gap:4px;align-items:center;font-size:var(--ux-fs-sm);border:1px solid var(--border);border-radius:var(--ux-r-sm);padding:1px 8px}
.ux-gate .m{font-size:var(--ux-fs-xs);color:var(--text-secondary)}
.ux-gate{flex-wrap:wrap;max-width:100%;box-sizing:border-box;margin:2px 4px 2px 0}.ux-chip.long{white-space:normal;width:auto;line-height:1.35;padding-top:1px;padding-bottom:1px}
.ux-ev{font-size:var(--ux-fs-xs);color:var(--ux-accent);text-decoration:underline;text-underline-offset:2px;white-space:nowrap}
.ux-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:var(--ux-s2)}
.ux-list>li{border:1px solid var(--border);border-radius:var(--ux-r-md);padding:var(--ux-s2) var(--ux-s3);font-size:var(--ux-fs-md);overflow-wrap:anywhere;background:var(--surface-1)}
.ux-list>li .why{font-size:var(--ux-fs-sm);color:var(--text-secondary)}
table.ux-t2c{width:100%;border-collapse:collapse;font-size:var(--ux-fs-sm)}
table.ux-t2c th{text-align:left;font-size:var(--ux-fs-xs);text-transform:uppercase;letter-spacing:.04em;color:var(--text-secondary);padding:4px 6px}
table.ux-t2c td{border-top:1px solid var(--border);padding:6px;vertical-align:top;overflow-wrap:anywhere}
.ux-empty,.ux-unk,.ux-err,.ux-stalebox{border:1px dashed var(--border);border-radius:var(--ux-r-md);padding:var(--ux-s3);font-size:var(--ux-fs-sm);color:var(--text-secondary)}
.ux-err{border:1px solid var(--ux-fail);color:var(--text-primary)}.ux-err b{color:var(--ux-fail)}
.ux-stalebox{border-color:var(--ux-warn);color:var(--text-primary)}
.ux-skel{height:14px;border-radius:var(--ux-r-sm);background:linear-gradient(90deg,var(--surface-2),var(--surface-1),var(--surface-2));background-size:200% 100%;animation:uxSh 1.4s linear infinite;margin:6px 0}
@keyframes uxSh{to{background-position:-200% 0}}
/* loading: dynamic section bodies show a skeleton until their script draws them */
#dkWhereB:empty,#dkDecideB:empty,#dkBlockB:empty,#dkGatesB:empty,#tdyBody:empty,#relBody:empty,section[data-ops]:empty,section[data-research]:empty{min-height:84px;border-radius:var(--ux-r-md);background:linear-gradient(90deg,var(--surface-2),var(--surface-1),var(--surface-2));background-size:200% 100%;animation:uxSh 1.4s linear infinite}
/* old data never shows green: a stale scope neutralises the ok colour and says why */
.ux-stalescope .s-ok,.ux-stalescope .ok,.ux-stalescope [class*="pass"],.ux-stalescope .dk-st.green{color:var(--text-secondary)!important;border-color:var(--border)!important}
.ux-stalescope .dk-dot.passed,.ux-stalescope .dk-st.green::before{background:var(--text-muted)!important}
/* search / jump */
.ux-search{position:relative;flex:0 1 320px;min-width:180px}
.ux-search input{width:100%;box-sizing:border-box;font:inherit;font-size:var(--ux-fs-sm);padding:6px 10px 6px 28px;border-radius:var(--ux-r-sm);border:1px solid var(--border);background:var(--surface-1);color:var(--text-primary)}
.ux-search::before{content:"⌕";position:absolute;left:9px;top:5px;color:var(--text-secondary);font-size:var(--fs-body)}
.ux-search kbd{position:absolute;right:8px;top:6px;font:var(--fs-label) ui-monospace,Consolas,monospace;border:1px solid var(--border);border-radius:4px;padding:0 4px;color:var(--text-secondary)}
.ux-res{position:absolute;left:0;right:0;top:calc(100% + 4px);z-index:50;background:var(--surface-1);border:1px solid var(--border);border-radius:var(--ux-r-md);box-shadow:var(--ux-e2);max-height:min(60vh,420px);overflow:auto;padding:4px;display:none}
.ux-res.on{display:block}
.ux-res button{all:unset;cursor:pointer;display:flex;gap:8px;align-items:baseline;width:100%;box-sizing:border-box;padding:6px 8px;border-radius:var(--ux-r-sm);font-size:var(--ux-fs-sm)}
.ux-res button[aria-selected="true"],.ux-res button:hover{background:var(--surface-2)}
.ux-res .k{font-size:var(--ux-fs-xs);font-weight:700;text-transform:uppercase;color:var(--text-secondary);min-width:52px}
.ux-res .s{color:var(--text-secondary);font-size:var(--ux-fs-xs);margin-left:auto;white-space:nowrap}
.ux-kf{outline:2px solid var(--ux-focus)!important;outline-offset:2px}
/* overlays: print view and showcase */
.ux-ov{position:fixed;inset:0;z-index:70;background:var(--surface-0);overflow:auto;padding:var(--ux-s5) var(--ux-s4)}
.ux-ov .in{max-width:1100px;margin:0 auto;display:flex;flex-direction:column;gap:var(--ux-s4)}
.ux-ov .bar{display:flex;gap:var(--ux-s2);align-items:center;flex-wrap:wrap}
.ux-ov .bar h1{font-size:var(--ux-fs-xl);margin:0 auto 0 0}
.ux-toast{position:fixed;left:16px;bottom:16px;z-index:90;max-width:min(520px,calc(100vw - 32px))}
.ux-frames{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:var(--ux-s4);align-items:start}
.ux-frame{border:1px solid var(--border);border-radius:var(--ux-r-lg);padding:var(--ux-s4);background:var(--surface-0);color:var(--text-primary);display:flex;flex-direction:column;gap:var(--ux-s3);container-type:inline-size;min-width:0}
.ux-frame.m{max-width:390px}
.ux-frame h3{margin:0;font-size:var(--ux-fs-md)}
.ux-frame h4{margin:8px 0 0;font-size:var(--fs-body-sm);font-weight:600;color:var(--text-1)}
.ux-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.ux-tk{font:var(--fs-label) var(--mono);color:var(--text-2)}.ux-type td{vertical-align:middle}
/* .ux-th-light / .ux-th-dark (showcase frames) are defined in TOKENS with the new palette */
.pi-st.merged{color:var(--good)!important}.pi-s.ok{color:var(--good)!important}.pi-s.bad{color:var(--critical)!important}
.ux-swatch{display:flex;flex-wrap:wrap;gap:6px}.ux-swatch span{width:44px;height:28px;border-radius:var(--ux-r-sm);border:1px solid var(--border);font-size:var(--fs-label);display:flex;align-items:flex-end;padding:2px;box-sizing:border-box}
.ux-scale{display:flex;gap:6px;align-items:flex-end}.ux-scale i{display:block;background:var(--ux-accent);border-radius:2px;width:10px}
/* decision first on a phone: a shorter header so the decision is near the top */
@media (max-width:600px){.seg .tx small,.pills .c,#hdrSub{display:none}.pills .grp{display:inline;padding:0 2px 0 6px}.viz-root h1{font-size:var(--fs-title);line-height:1.25}
  .vnav .seg{flex-wrap:wrap;max-width:100%}.vnav .seg button{padding:6px 10px;gap:6px;min-width:0;flex:1 1 auto;min-height:32px}.vnav .seg .ic{display:none}.vnav .seg .tx b{font-size:12.5px;white-space:nowrap}
  .pills{gap:4px}.pills button{padding:6px 10px;font-size:12.5px;min-height:32px;box-sizing:border-box}.vnav label.all{font-size:var(--fs-label)}
  #obsBar>*:not(#uxBarStale):not(:first-child){display:none}#obsBar button{display:none}
  .viz-root h1{font-size:var(--fs-heading)}.vnav label.all,.vnav .lang+label,#vAll+*{font-size:var(--fs-label)}.vnav .row>label{display:none}.ux-pill .ux-chip.stale{display:none}
  .ux-banner .row{grid-template-columns:minmax(0,1fr)}.ux-banner .acts{margin-left:0}.ux-search{flex:1 1 100%}
  table.ux-t2c thead{display:none}table.ux-t2c tr{display:block;border-top:1px solid var(--border);padding:4px 0}table.ux-t2c td{display:block;border:0;padding:2px 4px}
  table.ux-t2c td[data-l]::before{content:attr(data-l) ": ";font-weight:700;color:var(--text-secondary)}}
@container (max-width:600px){.ux-banner .row{grid-template-columns:minmax(0,1fr)}.ux-banner .acts{margin-left:0}
  table.ux-t2c thead{display:none}table.ux-t2c tr{display:block;border-top:1px solid var(--border);padding:4px 0}table.ux-t2c td{display:block;border:0;padding:2px 4px}
  table.ux-t2c td[data-l]::before{content:attr(data-l) ": ";font-weight:700;color:var(--text-secondary)}.ux-cards{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
@media (prefers-reduced-motion:reduce){.ux-skel,#dkWhereB:empty,#dkDecideB:empty,#dkBlockB:empty,#dkGatesB:empty,#tdyBody:empty,#relBody:empty,section[data-ops]:empty,section[data-research]:empty{animation:none}}
@media print{.vnav,.ux-skip,#uxKeys,.ux-search,#piDrawer:not(.on),.ent-drawer:not(.on),.ux-pill,.obs-refresh{display:none!important}body{background:#fff!important;color:#000!important}.viz-root{overflow:visible!important}section{break-inside:auto}h2{break-after:avoid}
body:has(#uxPrint:not([hidden])) *{visibility:hidden!important}#uxPrint,#uxPrint *{visibility:visible!important}#uxPrint{position:absolute;inset:0;padding:0;background:#fff;color:#000}#uxPrint .bar button{display:none}}
/* ---- round 3 (expert review A_visual / B_content / C_ia): "calm desk" - 3 sizes, 2 weights, no uppercase, quiet links,
   data age in one place, help text off by default, Today banner = 3 lines + Details ---- */
/* v2 (slice 1): the round-3 global overrides that lived here (one flat type size, no uppercase anywhere, weight 600 on
   everything, forced 13 px chips, seg / pills header tweaks) are gone; the type scale and the shell are in RD:V2 */
#hdrSub,header .sub{display:none!important}
@media (min-width:768px){.ux-built{display:inline!important}}
.ux-built{margin:0!important;font-size:13px!important}
#hdrRefresh{font-size:13px!important;padding:0 8px!important}#hdrRefreshSt{font-size:13px!important}
.ux-age{display:inline-block;position:relative;margin-left:10px;font-size:13px;color:var(--text-secondary)}
.ux-age>summary{cursor:pointer;list-style:none;display:inline}.ux-age>summary::-webkit-details-marker{display:none}
.ux-age>summary:focus-visible{outline:2px solid var(--ux-focus);outline-offset:2px}
.ux-age.old>summary{color:var(--ux-warn)}
.ux-age .pop{position:absolute;z-index:60;left:0;top:calc(100% + 4px);width:min(640px,92vw);box-sizing:border-box;background:var(--surface-1);border:1px solid var(--border);border-radius:8px;box-shadow:var(--ux-e2);padding:12px;color:var(--text-primary)}
.ux-age table{width:100%;border-collapse:collapse}.ux-age td{padding:4px 6px;border-top:1px solid var(--border);vertical-align:top}
.ux-age td.old{color:var(--ux-warn)}.ux-age .m{color:var(--text-secondary)}.ux-age p{margin:8px 0 0}
#obsBar{display:none!important}
.ux-age #obsBar{display:flex!important;margin:8px 0 0;border:0;border-top:1px solid var(--border);border-radius:0;padding:8px 0 0;background:none}
.ux-age .obs-bar .src span{border-color:var(--border)!important;color:var(--text-secondary)!important}
.ux-age .obs-bar .src span.stale{border-color:var(--ux-warn)!important;color:var(--ux-warn)!important}
.ux-age .obs-bar .lamp.live{background:var(--text-muted)!important;box-shadow:none!important}
/* data age is never green or red: fresh = plain grey text, old = amber */
.ux-chip.na{color:var(--text-secondary);border-color:var(--border)}
/* help text (was "Descriptions"): off by default; hides subtitles, "how it is computed" notes and section descriptions */
body.nodesc section[data-view] p.sub:not([data-ux]),body.nodesc .ops-src,body.nodesc .sdesc{display:none!important}
/* Today: 0A repeats the banner; 0B / 0C / 0D start folded with a one-line summary (the weekly full build has its own tab, #obs/weekly) */
#uxDecision~#dkWhere,section.ux-gone{display:none!important}
@media screen{body:not([data-all="1"]) section.ux-folded>:not(.head),body:not([data-all="1"]) section.ux-folded>.head>:not(h2):not(.ux-fold){display:none!important}}
.ux-fold{all:unset;cursor:pointer;display:block;margin-top:2px;font-size:13px;color:var(--text-secondary)}
.ux-fold:hover{color:var(--text-primary)}.ux-fold:focus-visible{outline:2px solid var(--ux-focus);outline-offset:2px}.ux-fold .old{color:var(--ux-warn)}
section.ux-folded{padding-top:10px!important;padding-bottom:10px!important}section.ux-folded .head{margin-bottom:0!important}
/* decision banner: verdict + top blocker + next action; everything else behind "Details" */
.ux-banner .hd h2{font-size:20px!important;line-height:28px;font-weight:600!important}
.viz-root .ux-banner .row>b{font-size:13px!important;font-weight:400!important;color:var(--text-secondary)}
.ux-banner .row{grid-template-columns:110px minmax(0,1fr)}
.ux-banner>.ux-det>summary{cursor:pointer;font-size:13px;color:var(--text-secondary)}
.ux-banner>.ux-det>summary:focus-visible{outline:2px solid var(--ux-focus)}
.ux-banner .ux-detb{display:flex;flex-direction:column;gap:var(--ux-s2);margin-top:var(--ux-s2)}
.ux-banner .ux-detb .acts{margin-left:0}
.ux-own{color:var(--text-secondary)}
.ux-degr{margin:0 0 var(--sp-2);padding-left:18px;font-size:var(--fs-body-sm);color:var(--text-2)}.ux-degr li{margin:2px 0;overflow-wrap:anywhere}
.ux-after{font-size:var(--fs-body-sm);color:var(--text-2);padding:2px 0 0 22px}
#uxDecision .ux-after{margin:0 calc(-1 * var(--sp-6));padding:0 var(--sp-6) var(--sp-2) calc(var(--sp-6) + 22px)}
@media (max-width:600px){.ux-banner .row{grid-template-columns:minmax(0,1fr)}}
/* UX:CSS:END */
"""

TOKENS = r"""
<style id="rd-tokens">
/* type (UI/UX Pro Max: Fira Sans + Fira Code, dashboard/data mood). Self-hosted in ops-app/frontend/fonts/ (SIL OFL 1.1, @fontsource 5.2.7) because the CSP allows no font host; a missing file falls back to the system stack. */
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:400;src:url(fonts/fira-sans-vietnamese-400-normal.woff2) format('woff2');unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:400;src:url(fonts/fira-sans-latin-ext-400-normal.woff2) format('woff2');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:400;src:url(fonts/fira-sans-latin-400-normal.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:500;src:url(fonts/fira-sans-vietnamese-500-normal.woff2) format('woff2');unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:500;src:url(fonts/fira-sans-latin-ext-500-normal.woff2) format('woff2');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:500;src:url(fonts/fira-sans-latin-500-normal.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:600;src:url(fonts/fira-sans-vietnamese-600-normal.woff2) format('woff2');unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:600;src:url(fonts/fira-sans-latin-ext-600-normal.woff2) format('woff2');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:600;src:url(fonts/fira-sans-latin-600-normal.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:700;src:url(fonts/fira-sans-vietnamese-700-normal.woff2) format('woff2');unicode-range:U+0102-0103,U+0110-0111,U+0128-0129,U+0168-0169,U+01A0-01A1,U+01AF-01B0,U+0300-0301,U+0303-0304,U+0308-0309,U+0323,U+0329,U+1EA0-1EF9,U+20AB}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:700;src:url(fonts/fira-sans-latin-ext-700-normal.woff2) format('woff2');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'Fira Sans';font-style:normal;font-display:swap;font-weight:700;src:url(fonts/fira-sans-latin-700-normal.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Fira Code Variable';font-style:normal;font-display:swap;font-weight:300 700;src:url(fonts/fira-code-latin-ext-wght-normal.woff2) format('woff2-variations');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:'Fira Code Variable';font-style:normal;font-display:swap;font-weight:300 700;src:url(fonts/fira-code-latin-wght-normal.woff2) format('woff2-variations');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
/* RD:TOKENS v2 (REDESIGN_SPEC.md 3.4, slice 1): the ONLY place colours are defined; last in <head>, so it wins.
   Slate surfaces, ONE indigo accent (UI only), status = ok / warn / bad / info / neutral / stale (text on its -bg >= 4.5:1),
   chart series never green / amber / red / indigo. Generated by s1_tokens.py from two dicts, so light / dark / showcase stay in sync. */
:root{
  /* spacing (4 px base), type, radius, layers, layout, motion: theme-independent (spec 3.1-3.3, 3.13) */
  --sp-1:4px; --sp-2:8px; --sp-3:12px; --sp-4:16px; --sp-5:20px; --sp-6:24px; --sp-8:32px; --sp-10:40px; --sp-12:48px;
  --fs-display:28px; --lh-display:36px; --fs-title:20px; --lh-title:28px; --fs-heading:16px; --lh-heading:24px;
  --fs-body:14px; --lh-body:20px; --fs-body-sm:13px; --lh-body-sm:20px; --fs-label:12px; --lh-label:16px; --fs-code:12.5px; --lh-code:18px;
  --fw-regular:400; --fw-medium:500; --fw-semibold:600;
  --r-xs:4px; --r-ctl:6px; --r-box:8px; --r-lg:12px; --r-pill:999px;
  --z-sticky:20; --z-header:30; --z-menu:40; --z-drawer:50; --z-toast:60;
  --header-h:48px; --ctx-h:40px; --bottomnav-h:56px; --content-max:1280px;
  --dur-1:120ms; --dur-2:180ms; --dur-3:240ms; --ease-out:cubic-bezier(.2,.8,.2,1); --ease-in:cubic-bezier(.4,0,1,1);
  --font:"Fira Sans",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  --mono:"Fira Code Variable",ui-monospace,"Cascadia Mono",Consolas,monospace;
}
.viz-root{--ux-s1:var(--sp-1);--ux-s2:var(--sp-2);--ux-s3:var(--sp-3);--ux-s4:var(--sp-4);--ux-s5:var(--sp-6);--ux-s6:var(--sp-8);
  --ux-fs-xs:var(--fs-label);--ux-fs-sm:var(--fs-body-sm);--ux-fs-md:var(--fs-body);--ux-fs-lg:var(--fs-heading);--ux-fs-xl:var(--fs-title);--ux-lh:1.43;
  --ux-t-fast:var(--dur-1);--ux-t-med:var(--dur-2);--ux-ease:var(--ease-out)}
:root{
  color-scheme:light;
  --bg:#f8fafc; --surface-1:#ffffff; --surface-2:#f1f5f9; --surface-3:#e8edf3; --border:#e2e8f0; --border-strong:#cbd5e1;
  --grid:#eef2f6; --divider:#edf1f5; --text-1:#0f172a; --text-2:#334155; --text-3:#475569; --text-4:#5b6678;
  --accent:#4f46e5; --accent-hover:#4338ca; --accent-text:#4338ca; --accent-subtle:#eef2ff; --accent-border:#c7d2fe; --on-accent:#ffffff;
  --focus:#4f46e5; --ok:#15803d; --ok-bg:#ecfdf3; --ok-border:#bbf7d0; --warn:#b45309; --warn-bg:#fff7ed;
  --warn-border:#fed7aa; --bad:#b91c1c; --bad-bg:#fef2f2; --bad-border:#fecaca; --info:#4338ca; --info-bg:#eef2ff;
  --info-border:#c7d2fe; --neutral:#334155; --neutral-bg:#f1f5f9; --neutral-border:#cbd5e1; --stale-border:#d97706;
  --series-1:#1479b0; --series-2:#9c8a66; --series-3:#4e586c; --series-4:#3a9da2; --series-5:#6d389e; --series-6:#cc6490;
  --seq-1:#bfe3fe; --seq-2:#91c5ea; --seq-3:#58a0d1; --seq-4:#287caf; --seq-5:#1d587c;
  --shadow-1:0 1px 2px rgba(15,23,42,.06); --shadow-2:0 4px 12px rgba(15,23,42,.08),0 0 0 1px rgba(15,23,42,.06);
  --shadow-overlay:0 12px 32px rgba(15,23,42,.16),0 0 0 1px rgba(15,23,42,.08); --scrim:rgba(15,23,42,.32);
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  color-scheme:dark;
  --bg:#0b0f19; --surface-1:#111827; --surface-2:#182032; --surface-3:#202a3e; --border:#263043; --border-strong:#36425a;
  --grid:#1a2232; --divider:#1c2536; --text-1:#f1f5f9; --text-2:#cbd5e1; --text-3:#94a3b8; --text-4:#8592a8;
  --accent:#4f46e5; --accent-hover:#4338ca; --accent-text:#a5b4fc; --accent-subtle:#1e1f4a; --accent-border:#3730a3; --on-accent:#ffffff;
  --focus:#a5b4fc; --ok:#4ade80; --ok-bg:#0f2a1c; --ok-border:#166534; --warn:#fbbf24; --warn-bg:#2b2109;
  --warn-border:#92400e; --bad:#f87171; --bad-bg:#2e1418; --bad-border:#7f1d1d; --info:#a5b4fc; --info-bg:#1e1f4a;
  --info-border:#3730a3; --neutral:#cbd5e1; --neutral-bg:#202a3e; --neutral-border:#36425a; --stale-border:#b45309;
  --series-1:#54a7de; --series-2:#cdbc98; --series-3:#768095; --series-4:#76cfd3; --series-5:#a877dc; --series-6:#f28cb5;
  --seq-1:#13364d; --seq-2:#1c5274; --seq-3:#2676a6; --seq-4:#58a0d1; --seq-5:#9bcbee;
  --shadow-1:none; --shadow-2:0 8px 24px rgba(0,0,0,.5),0 0 0 1px var(--border-strong);
  --shadow-overlay:0 16px 40px rgba(0,0,0,.6),0 0 0 1px var(--border-strong); --scrim:rgba(2,6,23,.72);
}}
:root[data-theme="dark"]{
  color-scheme:dark;
  --bg:#0b0f19; --surface-1:#111827; --surface-2:#182032; --surface-3:#202a3e; --border:#263043; --border-strong:#36425a;
  --grid:#1a2232; --divider:#1c2536; --text-1:#f1f5f9; --text-2:#cbd5e1; --text-3:#94a3b8; --text-4:#8592a8;
  --accent:#4f46e5; --accent-hover:#4338ca; --accent-text:#a5b4fc; --accent-subtle:#1e1f4a; --accent-border:#3730a3; --on-accent:#ffffff;
  --focus:#a5b4fc; --ok:#4ade80; --ok-bg:#0f2a1c; --ok-border:#166534; --warn:#fbbf24; --warn-bg:#2b2109;
  --warn-border:#92400e; --bad:#f87171; --bad-bg:#2e1418; --bad-border:#7f1d1d; --info:#a5b4fc; --info-bg:#1e1f4a;
  --info-border:#3730a3; --neutral:#cbd5e1; --neutral-bg:#202a3e; --neutral-border:#36425a; --stale-border:#b45309;
  --series-1:#54a7de; --series-2:#cdbc98; --series-3:#768095; --series-4:#76cfd3; --series-5:#a877dc; --series-6:#f28cb5;
  --seq-1:#13364d; --seq-2:#1c5274; --seq-3:#2676a6; --seq-4:#58a0d1; --seq-5:#9bcbee;
  --shadow-1:none; --shadow-2:0 8px 24px rgba(0,0,0,.5),0 0 0 1px var(--border-strong);
  --shadow-overlay:0 16px 40px rgba(0,0,0,.6),0 0 0 1px var(--border-strong); --scrim:rgba(2,6,23,.72);
}
/* legacy aliases: old names keep working */
:root,:root:not([data-theme="light"]),:root[data-theme]{
  --surface-0:var(--bg); --text-primary:var(--text-1); --text-secondary:var(--text-2); --text-muted:var(--text-3);
  --ux-accent:var(--accent-text); --ux-focus:var(--focus);
  --good:var(--ok); --good-text:var(--ok); --ux-ok:var(--ok);
  --warning:var(--warn); --ux-warn:var(--warn);
  --critical:var(--bad); --crit-text:var(--bad); --ux-fail:var(--bad); --muted-text:var(--text-3);
  --stale:var(--warn); --stale-bg:transparent;
  --seq-250:var(--seq-2); --seq-450:var(--seq-4); --seq-600:var(--seq-5);
  --ux-r-sm:var(--r-ctl); --ux-r-md:var(--r-box); --ux-r-lg:var(--r-lg); --ux-r-pill:var(--r-pill); --ux-e1:var(--shadow-1); --ux-e2:var(--shadow-2);
}
/* showcase frames (#ux) draw both themes side by side */
.ux-th-light{
  color-scheme:light;
  --bg:#f8fafc; --surface-1:#ffffff; --surface-2:#f1f5f9; --surface-3:#e8edf3; --border:#e2e8f0; --border-strong:#cbd5e1;
  --grid:#eef2f6; --divider:#edf1f5; --text-1:#0f172a; --text-2:#334155; --text-3:#475569; --text-4:#5b6678;
  --accent:#4f46e5; --accent-hover:#4338ca; --accent-text:#4338ca; --accent-subtle:#eef2ff; --accent-border:#c7d2fe; --on-accent:#ffffff;
  --focus:#4f46e5; --ok:#15803d; --ok-bg:#ecfdf3; --ok-border:#bbf7d0; --warn:#b45309; --warn-bg:#fff7ed;
  --warn-border:#fed7aa; --bad:#b91c1c; --bad-bg:#fef2f2; --bad-border:#fecaca; --info:#4338ca; --info-bg:#eef2ff;
  --info-border:#c7d2fe; --neutral:#334155; --neutral-bg:#f1f5f9; --neutral-border:#cbd5e1; --stale-border:#d97706;
  --series-1:#1479b0; --series-2:#9c8a66; --series-3:#4e586c; --series-4:#3a9da2; --series-5:#6d389e; --series-6:#cc6490;
  --seq-1:#bfe3fe; --seq-2:#91c5ea; --seq-3:#58a0d1; --seq-4:#287caf; --seq-5:#1d587c;
  --shadow-1:0 1px 2px rgba(15,23,42,.06); --shadow-2:0 4px 12px rgba(15,23,42,.08),0 0 0 1px rgba(15,23,42,.06);
  --shadow-overlay:0 12px 32px rgba(15,23,42,.16),0 0 0 1px rgba(15,23,42,.08); --scrim:rgba(15,23,42,.32);
  --surface-0:var(--bg); --text-primary:var(--text-1); --text-secondary:var(--text-2); --text-muted:var(--text-3);
  --ux-accent:var(--accent-text); --ux-focus:var(--focus);
  --good:var(--ok); --good-text:var(--ok); --ux-ok:var(--ok);
  --warning:var(--warn); --ux-warn:var(--warn);
  --critical:var(--bad); --crit-text:var(--bad); --ux-fail:var(--bad); --muted-text:var(--text-3);
  --stale:var(--warn); --stale-bg:transparent;
  --seq-250:var(--seq-2); --seq-450:var(--seq-4); --seq-600:var(--seq-5);
  --ux-r-sm:var(--r-ctl); --ux-r-md:var(--r-box); --ux-r-lg:var(--r-lg); --ux-r-pill:var(--r-pill); --ux-e1:var(--shadow-1); --ux-e2:var(--shadow-2);
}
.ux-th-dark{
  color-scheme:dark;
  --bg:#0b0f19; --surface-1:#111827; --surface-2:#182032; --surface-3:#202a3e; --border:#263043; --border-strong:#36425a;
  --grid:#1a2232; --divider:#1c2536; --text-1:#f1f5f9; --text-2:#cbd5e1; --text-3:#94a3b8; --text-4:#8592a8;
  --accent:#4f46e5; --accent-hover:#4338ca; --accent-text:#a5b4fc; --accent-subtle:#1e1f4a; --accent-border:#3730a3; --on-accent:#ffffff;
  --focus:#a5b4fc; --ok:#4ade80; --ok-bg:#0f2a1c; --ok-border:#166534; --warn:#fbbf24; --warn-bg:#2b2109;
  --warn-border:#92400e; --bad:#f87171; --bad-bg:#2e1418; --bad-border:#7f1d1d; --info:#a5b4fc; --info-bg:#1e1f4a;
  --info-border:#3730a3; --neutral:#cbd5e1; --neutral-bg:#202a3e; --neutral-border:#36425a; --stale-border:#b45309;
  --series-1:#54a7de; --series-2:#cdbc98; --series-3:#768095; --series-4:#76cfd3; --series-5:#a877dc; --series-6:#f28cb5;
  --seq-1:#13364d; --seq-2:#1c5274; --seq-3:#2676a6; --seq-4:#58a0d1; --seq-5:#9bcbee;
  --shadow-1:none; --shadow-2:0 8px 24px rgba(0,0,0,.5),0 0 0 1px var(--border-strong);
  --shadow-overlay:0 16px 40px rgba(0,0,0,.6),0 0 0 1px var(--border-strong); --scrim:rgba(2,6,23,.72);
  --surface-0:var(--bg); --text-primary:var(--text-1); --text-secondary:var(--text-2); --text-muted:var(--text-3);
  --ux-accent:var(--accent-text); --ux-focus:var(--focus);
  --good:var(--ok); --good-text:var(--ok); --ux-ok:var(--ok);
  --warning:var(--warn); --ux-warn:var(--warn);
  --critical:var(--bad); --crit-text:var(--bad); --ux-fail:var(--bad); --muted-text:var(--text-3);
  --stale:var(--warn); --stale-bg:transparent;
  --seq-250:var(--seq-2); --seq-450:var(--seq-4); --seq-600:var(--seq-5);
  --ux-r-sm:var(--r-ctl); --ux-r-md:var(--r-box); --ux-r-lg:var(--r-lg); --ux-r-pill:var(--r-pill); --ux-e1:var(--shadow-1); --ux-e2:var(--shadow-2);
}
.viz-root{background:var(--bg);color:var(--text-1);font-family:var(--font)}
.viz-root code,.viz-root kbd,.viz-root pre,.viz-root samp{font-family:var(--mono)}
/* accent split (D_identity 2 / 3.7): UI = accent; --series-* is for chart marks only */
.viz-root a:not(.ux-btn):not(.ux-pill):not(.tr-btn):not(.goto-btn),.viz-root a:not(.ux-btn):not(.ux-pill):not(.tr-btn):not(.goto-btn):visited{color:var(--accent-text)}
.viz-root :focus-visible{outline-color:var(--focus)!important}
.viz-root .ux-btn.pri,.viz-root .tr-btn.pri,.viz-root .obs-bar button.pri{background:var(--accent)!important;border-color:var(--accent)!important;color:var(--on-accent)!important}
.viz-root .ux-btn.pri:hover,.viz-root .tr-btn.pri:hover{background:var(--accent-hover)!important}
.viz-root :is(.goto-btn,.pm-pr,.ux-ev,.tdy-ev){color:var(--accent-text)}
.viz-root .pills button[aria-selected="true"]::after{background:var(--accent)!important}
.viz-root .seg button[aria-selected="true"]{box-shadow:0 0 0 1px var(--border-strong)!important}
/* one filled status chip (D_identity 3.2): tinted background, no border, no glyph; colour only from the status */
.viz-root :is(.ux-chip,.dk-chip,.tdy-v,.dk-stale,.pi-chip,.gch){border:0!important;border-radius:var(--r-pill)!important;box-shadow:none!important;background:var(--surface-2)!important}
.viz-root :is(.ux-chip.ok,.dk-chip.green,.tdy-v.t-ok,.gch.s-ok){color:var(--ok)!important;background:var(--ok-bg)!important}
.viz-root :is(.ux-chip.warn,.ux-chip.stale,.dk-chip.amber,.dk-stale,.tdy-v.t-do,.gch.s-run){color:var(--warn)!important;background:var(--warn-bg)!important}
.viz-root :is(.ux-chip.fail,.dk-chip.red,.tdy-v.t-act,.gch.s-fail){color:var(--bad)!important;background:var(--bad-bg)!important}
.viz-root .ux-chip.info{color:var(--info)!important;background:var(--info-bg)!important}
.viz-root :is(.ux-chip.unk,.dk-chip.gray,.gch.s-none,.tdy-v[data-verb="no_data"]){color:var(--text-2)!important;background:var(--surface-2)!important}
.viz-root .ux-chip.na{color:var(--text-2)!important;background:transparent!important;padding:0!important}
.viz-root .ux-chip::before{content:""!important;width:6px;height:6px;border-radius:50%;background:currentColor;flex:none}
.viz-root .ux-chip.na::before,.viz-root .tdy-v[data-verb="no_data"]::before{display:none!important}
/* no decorative left bars, no view badges (D_identity 1.2 #5, 4) */
.viz-root .ux-banner{border:1px solid var(--border)!important;border-radius:var(--r-box)!important}
.viz-root :is(.ux-pill,.ops-verdict,.ob-hero){border-left:1px solid var(--border)!important}
.viz-root :is(.sdesc,.callout,.ops-rule,.rv-tanote,.r11-q,.r11-qnote,.ops-why){border-left:0!important}
.viz-root h3[style*="border-left"],.viz-root [style*="border-left:2px"],.viz-root [style*="border-left:3px"]{border-left:0!important;padding-left:0!important}
.vnav .seg .ic{display:none!important}
header h1 .h1-pre{color:var(--text-3);font-weight:400}
/* group labels only in Tests & gates (D_identity 3.6) */
body:is([data-v="gates"],[data-v="cpu"],[data-v="gpu"]) .vnav .pills .grp{display:inline!important;font-size:13px;color:var(--text-3);padding:0 4px 0 12px;border-left:1px solid var(--border)}
/* RD:V2:START - design system v2, slice 1 (REDESIGN_SPEC.md 3, 4, 5.1). Components builders can use (.rd-*), the app shell
   (header 48 px + release context bar), the Triage verdict hero, and CSS-only mapping of the older components. */
/* ---- type: one scale (display 28 · title 20 · heading 16 · body 14 · body-sm 13 · label 12 · code 12.5) ---- */
.viz-root{font:var(--fw-regular) var(--fs-body)/var(--lh-body) var(--font);font-feature-settings:"kern","liga","calt";-webkit-font-smoothing:antialiased;padding-top:0!important}
.viz-root .wrap{max-width:var(--content-max)}
.viz-root :is(table,.num,.rd-chip,time,[data-num]){font-variant-numeric:tabular-nums lining-nums}
.viz-root .num{text-align:right;white-space:nowrap}
.viz-root .unit{font-size:.72em;font-weight:var(--fw-medium);color:var(--text-3);margin-left:2px;white-space:nowrap}
.viz-root .label-caps{font-size:var(--fs-label);line-height:16px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--text-3)}
.viz-root section[data-view]>h2,.viz-root section[data-view]>.head h2{font:var(--fw-semibold) var(--fs-heading)/var(--lh-heading) var(--font)}
.viz-root .card{border-radius:var(--r-box);box-shadow:var(--shadow-1)}
.viz-root svg.g{width:16px;height:16px;flex:none;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
/* ---- status chip (3.5): one component; .ux-chip / .dk-chip / .tdy-v / .gch keep their tinted fill from round 3 ---- */
.rd-chip{display:inline-flex;align-items:center;gap:6px;height:20px;padding:0 8px;border-radius:var(--r-pill);font:var(--fw-medium) var(--fs-label)/var(--lh-label) var(--font);white-space:nowrap;max-width:100%;color:var(--neutral);background:var(--neutral-bg);border:1px solid transparent;vertical-align:middle;box-sizing:border-box;text-decoration:none!important}
.rd-chip>svg.g{width:12px;height:12px;stroke-width:2}
.rd-chip.pass{color:var(--ok);background:var(--ok-bg)}.rd-chip.fail{color:var(--bad);background:var(--bad-bg)}
.rd-chip.attn{color:var(--warn);background:var(--warn-bg)}.rd-chip.run{color:var(--info);background:var(--info-bg)}
.rd-chip.stale{color:var(--warn);background:transparent;border:1px dashed var(--stale-border)}
.rd-chip.unk{color:var(--text-2);background:transparent;border:1px dashed var(--neutral-border)}
.rd-chip.lg{height:24px;padding:0 10px;font-size:var(--fs-body-sm);font-weight:var(--fw-semibold)}
.viz-root a.rd-chip{color:var(--neutral)!important}.viz-root a.rd-chip.pass{color:var(--ok)!important}.viz-root a.rd-chip.fail{color:var(--bad)!important}.viz-root a.rd-chip.attn{color:var(--warn)!important}.viz-root a.rd-chip.unk{color:var(--text-2)!important}
.viz-root .ux-chip.stale{background:transparent!important;border:1px dashed var(--stale-border)!important}
.viz-root .ux-chip.unk{background:transparent!important;border:1px dashed var(--neutral-border)!important}
.viz-root .ux-chip{font-weight:var(--fw-medium);font-size:var(--fs-label);line-height:20px}
/* ---- buttons (3.8) ---- */
.rd-btn,.viz-root .ux-btn{box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;gap:6px;height:32px;padding:0 12px;border-radius:var(--r-ctl);font:var(--fw-medium) var(--fs-body-sm)/1 var(--font);color:var(--text-1);background:var(--surface-1);border:1px solid var(--border-strong);cursor:pointer;white-space:nowrap;text-decoration:none!important;transition:background var(--dur-1) var(--ease-out),border-color var(--dur-1) var(--ease-out)}
.rd-btn{all:unset;box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;gap:6px;height:32px;padding:0 12px;border-radius:var(--r-ctl);font:var(--fw-medium) var(--fs-body-sm)/1 var(--font);color:var(--text-1);background:var(--surface-1);border:1px solid var(--border-strong);cursor:pointer;white-space:nowrap}
.rd-btn:hover,.viz-root .ux-btn:hover{background:var(--surface-2);border-color:var(--border-strong)}
.rd-btn.ghost{background:transparent;border-color:transparent;color:var(--text-2)}.rd-btn.ghost:hover{background:var(--surface-2);color:var(--text-1)}
.rd-btn.icon{width:32px;padding:0}.rd-btn.sm,.viz-root .ux-btn.sm{height:28px;padding:0 10px;font-size:var(--fs-label)}
.rd-btn:focus-visible,.viz-root .ux-btn:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.viz-root .ux-btn.pri{height:32px}
.viz-root .ux-btn[hidden],.rd-btn[hidden],.rd-fresh [hidden]{display:none!important}   /* a display value must never undo the hidden attribute */
@media (pointer:coarse){.rd-btn,.viz-root .ux-btn{min-height:44px}}
/* ---- trust components (3.7): rules badge, provenance badge, quiet evidence link ---- */
.rd-rules{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 10px;border-radius:var(--r-pill);border:1px solid var(--border-strong);color:var(--text-2)!important;font:var(--fw-medium) var(--fs-label)/1 var(--font);background:var(--surface-1);text-decoration:none!important;white-space:nowrap}
.rd-rules>svg.g{width:14px;height:14px}.rd-rules:hover{border-color:var(--accent-border);color:var(--text-1)!important}
.rd-prov{display:inline-flex;align-items:center;gap:4px;height:18px;padding:0 6px;border-radius:var(--r-xs);font:var(--fw-medium) var(--fs-label)/1 var(--font);color:var(--text-3);border:1px solid var(--border-strong);background:transparent}
.rd-prov::before{content:"";width:8px;height:8px;border-radius:50%;flex:none}
.rd-prov.measured::before{background:var(--text-3)}.rd-prov.declared::before{box-shadow:inset 0 0 0 1.5px var(--text-3)}
.rd-prov.derived::before{background:linear-gradient(90deg,var(--text-3) 50%,transparent 50%);box-shadow:inset 0 0 0 1.5px var(--text-3)}
.rd-prov.ai{border-style:dashed;color:var(--text-2)}
.rd-ev,.viz-root a.ux-ev{color:var(--text-2)!important;text-decoration:none!important;font-size:var(--fs-body-sm);white-space:nowrap}
.rd-ev:hover,.viz-root a.ux-ev:hover{color:var(--accent-text)!important;text-decoration:underline!important;text-underline-offset:2px}
/* ---- action tag (3.6): actions are not states, so they are neutral; urgency = a priority square (0 blocks the rc, 1 today) ---- */
.rd-act,.viz-root .tdy-v.rd-act{display:inline-flex;align-items:center;gap:6px;height:24px;padding:0 8px!important;border-radius:var(--r-ctl)!important;font:var(--fw-semibold) var(--fs-body-sm)/1 var(--font)!important;letter-spacing:0;color:var(--text-1)!important;background:var(--surface-2)!important;border:1px solid var(--border)!important;margin:0;white-space:nowrap;box-shadow:none!important}
.viz-root .tdy-v.rd-act::before{display:none!important}
.rd-act .p{width:8px;height:8px;border-radius:2px;flex:none;background:var(--text-4)}
.rd-act[data-p="0"] .p{background:var(--bad)}.rd-act[data-p="1"] .p{background:var(--warn)}
.viz-root .rd-act.agent{border-style:dashed!important}
/* ---- segmented control (3.8) ---- */
.rd-seg{display:inline-flex;flex-wrap:wrap;gap:2px;padding:2px;border-radius:var(--r-ctl);background:var(--surface-2);max-width:100%;box-sizing:border-box}
.rd-seg button{all:unset;box-sizing:border-box;cursor:pointer;height:28px;padding:0 10px;border-radius:4px;font-size:var(--fs-body-sm);font-weight:500;color:var(--text-2);display:inline-flex;align-items:center;gap:6px;white-space:nowrap}
.rd-seg button:hover{color:var(--text-1)}.rd-seg button:focus-visible{outline:2px solid var(--focus)}
.rd-seg button[aria-pressed="true"]{background:var(--surface-1);color:var(--text-1);font-weight:600;box-shadow:var(--shadow-1),0 0 0 1px var(--border)}
.rd-seg .n{font-size:var(--fs-label);color:var(--text-3);font-variant-numeric:tabular-nums}
/* ---- tables (3.9): real tables wherever columns must align; identity first, evidence last and quiet ---- */
.rd-table{width:100%;border-collapse:separate;border-spacing:0;font-size:var(--fs-body-sm);line-height:var(--lh-body-sm)}
.rd-table thead th{text-align:left;padding:8px 12px;border-bottom:1px solid var(--border);font:600 var(--fs-label)/16px var(--font);letter-spacing:.04em;text-transform:uppercase;color:var(--text-3);white-space:nowrap;background:transparent}
.rd-table td{padding:10px 12px;border-bottom:1px solid var(--divider);vertical-align:top;color:var(--text-1)}
.rd-table tbody tr:last-child td{border-bottom:0}
.rd-table tbody tr:hover td{background:var(--surface-2)}
.rd-table td:first-child,.rd-table th:first-child{padding-left:4px}.rd-table td:last-child,.rd-table th:last-child{padding-right:4px}
.rd-table .num{text-align:right}
.rd-table .sub{display:block;color:var(--text-3);font-size:var(--fs-label);line-height:var(--lh-label);margin-top:2px}
.rd-table .code{font:var(--fs-code)/var(--lh-code) var(--mono);color:var(--text-2);overflow-wrap:anywhere}
.rd-table td.ev{width:1%;white-space:nowrap;text-align:right}
.rd-table tr.known td{color:var(--text-2)}
@media (max-width:767px){.rd-table.rd-list,.rd-table.rd-list tbody{display:block}.rd-table.rd-list thead{display:none}
  .rd-table.rd-list tr{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 10px;padding:10px 0;border-bottom:1px solid var(--divider)}
  .rd-table.rd-list td{display:block;padding:0!important;border:0;width:auto!important;text-align:left;white-space:normal}
  .rd-table.rd-list td.wide,.rd-table.rd-list td.ev{grid-column:1/-1}
  .rd-table.rd-list tbody tr:hover td{background:none}}
/* ---- gate strip (5.1): one chip per dev gate with its age; the table of the last 10 builds folds under it ---- */
.rd-gates{display:flex;flex-wrap:wrap;gap:8px}
.rd-gates .rd-chip{height:28px;padding:0 10px;font-size:var(--fs-body-sm)}
.rd-gates .rd-chip .age{color:var(--text-3);font-weight:400}
.rd-gates .rd-chip.pass .age,.rd-gates .rd-chip.fail .age{color:inherit;opacity:.85}
.rd-gates .req{font-size:var(--fs-label);color:var(--text-3)}
.rd-fold{margin-top:12px}.rd-fold>summary{cursor:pointer;font-size:var(--fs-body-sm);color:var(--text-3);width:max-content}
.rd-fold>summary:hover{color:var(--text-1)}.rd-fold>summary:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.rd-meta{font:400 var(--fs-body-sm)/20px var(--font);color:var(--text-3);margin-left:8px}
/* ---- panels (3.10) ---- */
.rd-panel{background:var(--surface-1);border:1px solid var(--border);border-radius:var(--r-box);box-shadow:var(--shadow-1)}
.rd-panel>.hd{display:flex;align-items:center;gap:var(--sp-3);min-height:48px;padding:var(--sp-3) var(--sp-5);border-bottom:1px solid var(--divider)}
.rd-panel>.bd{padding:var(--sp-4) var(--sp-5)}
/* ---- app shell (4): sticky header 48 px + release context bar; the old .vnav keeps only the sub-tabs ---- */
/* full-bleed background without overflow: border-image outset paints outside the box but never adds scrollable overflow,
   and unlike clip-path it does not cut the Library / more menus that drop below the bar */
.rd-top{position:sticky;top:0;z-index:var(--z-header);margin-bottom:0;border-image:linear-gradient(to top,var(--border) 1px,var(--surface-1) 1px) fill 0 / 0 / 0 100vmax}
.rd-top>header.rd-hdr{display:flex;align-items:center;justify-content:flex-start;gap:var(--sp-3);height:var(--header-h);margin:0;padding:0;border:0;background:none}
.rd-brand{display:inline-flex;align-items:center;gap:8px;text-decoration:none!important;color:var(--text-1)!important;flex:none}
.rd-brand .mk{width:22px;height:22px;flex:none;display:block}
.rd-brand h1{font:600 var(--fs-body)/20px var(--font)!important;margin:0!important;letter-spacing:-.01em;white-space:nowrap;color:var(--text-1)}
.rd-brand h1 .h1-pre{display:none}
.rd-proj{display:inline-flex;align-items:center;height:24px;padding:0 8px;border-radius:var(--r-ctl);border:1px solid var(--border);color:var(--text-2);font-size:var(--fs-label);font-weight:500;white-space:nowrap;flex:none}
.rd-nav{display:flex;align-items:stretch;gap:2px;height:100%;margin-left:var(--sp-2)}
.rd-nav>a,.rd-lib>button{all:unset;box-sizing:border-box;cursor:pointer;display:inline-flex;align-items:center;gap:6px;padding:0 10px;height:100%;font-size:var(--fs-body);font-weight:500;color:var(--text-2)!important;position:relative;white-space:nowrap;text-decoration:none!important}
.rd-nav>a:hover,.rd-lib>button:hover{color:var(--text-1)!important}
.rd-nav>a[aria-current="page"],.rd-lib.on>button{color:var(--text-1)!important;font-weight:600}
.rd-nav>a[aria-current="page"]::after,.rd-lib.on>button::after{content:"";position:absolute;left:10px;right:10px;bottom:0;height:2px;border-radius:2px;background:var(--focus)}
.rd-nav>a:focus-visible,.rd-lib>button:focus-visible{outline:2px solid var(--focus);outline-offset:-6px;border-radius:var(--r-ctl)}
.rd-nav .ic,.rd-nav .lb-short{display:none}
.rd-lib{position:relative;display:flex}.rd-lib>button>svg.g{width:14px;height:14px;transition:transform var(--dur-1) var(--ease-out)}.rd-lib>button[aria-expanded="true"]>svg.g{transform:rotate(180deg)}
.rd-sp{flex:1 1 auto;min-width:0}
.rd-tools{display:flex;align-items:center;gap:var(--sp-2);flex:none}
.rd-menu{position:absolute;z-index:var(--z-menu);top:calc(100% + 4px);background:var(--surface-1);border:1px solid var(--border);border-radius:var(--r-lg);box-shadow:var(--shadow-2);padding:var(--sp-2);box-sizing:border-box}
.rd-menu[hidden]{display:none!important}
.rd-lib .rd-menu{left:0;width:min(560px,92vw);display:grid;grid-template-columns:1fr 1fr;gap:4px 16px;padding:12px}
.rd-menu .grp{display:flex;flex-direction:column;gap:1px;min-width:0}
.rd-menu .gh{font-size:var(--fs-label);line-height:16px;font-weight:600;color:var(--text-3);padding:6px 8px 4px}
.rd-menu a{display:block;padding:6px 8px;border-radius:var(--r-ctl);color:var(--text-1)!important;text-decoration:none!important;font-size:var(--fs-body-sm);line-height:20px}
.rd-menu a:hover,.rd-menu a:focus-visible{background:var(--surface-2);outline:none}
.rd-menu a[aria-current="page"]{background:var(--accent-subtle);color:var(--accent-text)!important;font-weight:600}
.rd-more{position:relative}.rd-more .rd-menu{right:0;width:290px;display:flex;flex-direction:column;gap:1px}
.rd-more .rd-menu label,.rd-more .rd-menu #uxKeys{all:unset;box-sizing:border-box;display:flex!important;align-items:center;gap:8px;padding:6px 8px;border-radius:var(--r-ctl);font-size:var(--fs-body-sm)!important;line-height:20px;color:var(--text-1)!important;cursor:pointer;white-space:normal}
.rd-more .rd-menu label:hover,.rd-more .rd-menu #uxKeys:hover{background:var(--surface-2)}
.rd-more .rd-menu #uxKeys:focus-visible{outline:2px solid var(--focus)}
.rd-more .rd-menu #uxKeys::before{content:"";width:16px;height:16px;flex:none;border-radius:4px;border:1.5px solid var(--border-strong);box-sizing:border-box}
.rd-more .rd-menu #uxKeys[aria-pressed="true"]::before{background:var(--accent);border-color:var(--accent);box-shadow:inset 0 0 0 3px var(--surface-1)}
.rd-more .rd-menu hr{border:0;border-top:1px solid var(--divider);margin:6px 0;width:100%}
.rd-tools .ux-search{position:relative;flex:0 1 240px;min-width:170px}
.rd-tools .ux-search::before{content:none}
.rd-tools .ux-search>svg.g{position:absolute;left:9px;top:8px;color:var(--text-4);pointer-events:none}
.rd-tools .ux-search input{height:32px;padding:0 34px 0 30px;border-radius:var(--r-ctl);border:1px solid var(--border-strong);background:var(--surface-1);font-size:var(--fs-body-sm)}
.rd-tools .ux-search input::placeholder{color:var(--text-4)}
.rd-tools .ux-search input:focus{border-color:var(--accent);outline:2px solid var(--focus);outline-offset:0}
.rd-tools .ux-search kbd{top:7px;font-size:var(--fs-label);background:var(--surface-2);border-color:var(--border)}
.rd-tools .lang{display:inline-flex;gap:2px;padding:2px;margin:0;border-radius:var(--r-ctl);background:var(--surface-2);border:0}
.rd-tools .lang button{all:unset;cursor:pointer;box-sizing:border-box;height:28px;min-width:32px;padding:0 8px;display:inline-grid;place-items:center;border-radius:4px;font-size:var(--fs-label)!important;font-weight:500;color:var(--text-2)}
.rd-tools .lang button[aria-pressed="true"]{background:var(--surface-1);color:var(--text-1);font-weight:600;box-shadow:var(--shadow-1),0 0 0 1px var(--border)}
.rd-tools .lang button:focus-visible{outline:2px solid var(--focus)}
.rd-tools #themeBtn{all:unset;box-sizing:border-box;width:32px;height:32px;display:inline-grid;place-items:center;border-radius:var(--r-ctl);color:var(--text-2);cursor:pointer;font-size:var(--fs-heading)}
.rd-tools #themeBtn:hover{background:var(--surface-2);color:var(--text-1)}.rd-tools #themeBtn:focus-visible{outline:2px solid var(--focus)}
/* release context bar (4.3): rc · verdict · rules · data freshness · refresh */
.rd-ctx{display:flex;align-items:center;flex-wrap:wrap;gap:6px 12px;min-height:var(--ctx-h);padding:4px 0;border-top:1px solid var(--divider);font-size:var(--fs-body-sm);color:var(--text-2)}
.rd-rel{display:inline-flex;align-items:baseline;gap:6px;white-space:nowrap;color:var(--text-3)}
.rd-rel b{font:600 13px/20px var(--mono);color:var(--text-1)}
.rd-ctx .rd-vchip:hover{filter:brightness(.96)}
.rd-fresh{position:relative;display:inline-flex;align-items:center;gap:10px;flex-wrap:wrap}
.rd-fresh #hdrBuilt{display:inline-flex!important;align-items:center;gap:8px;margin:0!important;font-size:var(--fs-label)!important;color:var(--text-3)!important}
.rd-fresh #rdSync{font-size:0!important;margin-left:4px!important;gap:0!important}
.rd-fresh .ux-age{margin:0;font-size:var(--fs-body-sm)}
.rd-fresh .ux-age>summary{display:inline-flex;align-items:center;height:28px;padding:0 8px;border-radius:var(--r-ctl);color:var(--text-2)}
.rd-fresh .ux-age>summary:hover{background:var(--surface-2)}
.rd-fresh .ux-age.old>summary{color:var(--warn);border:1px dashed var(--stale-border)}
.rd-fresh .ux-age .pop{left:auto;right:0;border-radius:var(--r-lg);box-shadow:var(--shadow-2)}
.rd-fresh #hdrRefresh{height:28px!important;padding:0 10px!important;margin:0!important;font-size:var(--fs-label)!important}
.rd-fresh #hdrRefreshSt{margin:0!important;font-size:var(--fs-label)!important}
.rd-fresh #hdrRefreshMore{font-size:var(--fs-label)}
#uxPill{display:none!important}
.viz-root .vnav{position:static!important;margin:0 0 var(--sp-4)!important;padding:0!important;background:none!important;backdrop-filter:none!important;-webkit-backdrop-filter:none!important;border-bottom:1px solid var(--border)!important}
.viz-root .vnav.rd-solo{border-bottom:0!important;margin:0!important}
.viz-root .vnav.rd-solo .pills{display:none!important}
.viz-root .vnav .row{display:none!important}
.viz-root .vnav .pills{margin:0!important;padding:4px 0 0;gap:2px;max-width:none}
.viz-root .vnav .pills button{padding:8px 12px 10px!important;border-radius:var(--r-ctl) var(--r-ctl) 0 0!important;font-size:var(--fs-body-sm)!important;font-weight:500;color:var(--text-2);background:none!important;box-shadow:none!important}
.viz-root .vnav .pills button:hover{color:var(--text-1);background:var(--surface-2)!important}
.viz-root .vnav .pills button[aria-selected="true"]{color:var(--text-1);font-weight:600}
.viz-root .vnav .pills button[aria-selected="true"]::after{left:12px;right:12px;bottom:-1px;background:var(--focus)!important}
.viz-root .vnav .pills .grp{display:none!important}
.viz-root .vnav .pills .pg:first-child .grp{border-left:0;padding-left:2px}
@media (min-width:768px) and (min-height:501px){html{scroll-padding-top:104px}}
/* ---- Triage verdict hero (5.1): one surface, verdict word first, rules badge beside it, then why / blocker / next action ---- */
#uxDecision.card{padding:0!important;overflow:visible}
#uxDecision .ux-banner{border:0!important;border-radius:0!important;background:none!important;padding:var(--sp-5) var(--sp-6)!important;gap:var(--sp-3)!important}
#uxDecision .ux-banner .hd{gap:var(--sp-3);align-items:center}
#uxDecision .ux-banner .hd h2.rd-vt{display:inline-flex;align-items:center;flex-wrap:wrap;gap:4px 10px;margin:0;font:600 var(--fs-display)/var(--lh-display) var(--font)!important;letter-spacing:-.015em;color:var(--text-1)}
.rd-vt .vw{display:inline-flex;align-items:center;gap:8px}.rd-vt .vw>svg.g{width:26px;height:26px;stroke-width:2.25}
.rd-vt .vw.fail{color:var(--bad)}.rd-vt .vw.attn{color:var(--warn)}.rd-vt .vw.pass{color:var(--ok)}.rd-vt .vw.unk{color:var(--text-2)}
.rd-vt .rc{font-weight:500;color:var(--text-2)}
#uxDecision .ux-banner .hd .rd-rules{margin-left:auto}
#uxDecision .ux-rules{background:none!important;border-radius:0!important;border-top:1px solid var(--divider);margin:0 calc(-1 * var(--sp-6))!important;padding:var(--sp-3) var(--sp-6) 0!important}
#uxDecision .ux-rules .rs-h{margin-bottom:6px}
#uxDecision .ux-rules .rs-h b{font-size:var(--fs-label);line-height:16px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--text-3)}
#uxDecision .ux-rules .rs-b{display:none}
#uxDecision .ux-rules ol{padding-left:22px;font-size:var(--fs-body);line-height:22px}
#uxDecision .ux-rules li::marker{color:var(--text-3);font-variant-numeric:tabular-nums}
#uxDecision .ux-rules li:first-child{font-weight:500}
#uxDecision .ux-banner .row{grid-template-columns:120px minmax(0,1fr)!important;font-size:var(--fs-body);border-top:1px solid var(--divider);margin:0 calc(-1 * var(--sp-6));padding:var(--sp-3) var(--sp-6) 0}
#uxDecision .ux-banner .row>b{font-size:var(--fs-label)!important;line-height:20px;font-weight:600!important;letter-spacing:.06em;text-transform:uppercase;color:var(--text-3)!important}
#uxDecision .ux-banner>.ux-det{border-top:1px solid var(--divider);margin:0 calc(-1 * var(--sp-6));padding:var(--sp-3) var(--sp-6) 0}
#uxDecision .ux-banner>.ux-det .row{border-top:0;margin:0;padding:4px 0}
#uxDecision .ux-banner>.ux-det>summary{font-size:var(--fs-body-sm);color:var(--text-3)}
@media (max-width:767px){#uxDecision .ux-banner{padding:var(--sp-4)!important}#uxDecision .ux-rules,#uxDecision .ux-banner .row,#uxDecision .ux-banner>.ux-det{margin:0 calc(-1 * var(--sp-4))!important;padding-left:var(--sp-4)!important;padding-right:var(--sp-4)!important}
  #uxDecision .ux-banner .row{grid-template-columns:minmax(0,1fr)!important}#uxDecision .ux-banner .hd h2.rd-vt{font-size:var(--fs-title)!important;line-height:var(--lh-title)!important}#uxDecision .ux-banner .hd .rd-rules{margin-left:0}}
/* ---- focus + motion (3.13) ---- */
.viz-root :focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.vshow{animation:rdfade var(--dur-1) var(--ease-out)}@keyframes rdfade{from{opacity:0}to{opacity:1}}
.tile[data-goto]:hover{transform:none!important}
@media (prefers-reduced-motion:reduce){.viz-root *,.viz-root *::before,.viz-root *::after{animation-duration:1ms!important;animation-iteration-count:1!important;transition-duration:1ms!important;scroll-behavior:auto!important}}
/* ---- phones (4.7): static header, search on its own row, bottom navigation ---- */
@media (max-width:767px){
  .rd-top{position:relative}
  .rd-top>header.rd-hdr{height:auto;min-height:48px;flex-wrap:wrap;row-gap:6px;padding:6px 0}
  .rd-proj,.rd-tools .ux-search kbd{display:none}
  .rd-tools{gap:6px 4px;margin-left:auto;flex:1 1 auto;flex-wrap:wrap;justify-content:flex-end;min-width:0}
  .rd-tools .ux-search{order:10;flex:1 1 100%;min-width:0}
  .rd-rel{white-space:normal;flex-wrap:wrap}
  .rd-hdr>.rd-sp{display:none}
  .rd-nav{position:fixed;left:0;right:0;bottom:0;z-index:var(--z-header);height:calc(var(--bottomnav-h) + env(safe-area-inset-bottom));padding:0 0 env(safe-area-inset-bottom);margin:0;background:var(--surface-1);border-top:1px solid var(--border);gap:0}
  .rd-nav>a,.rd-lib>button{flex:1 1 0;flex-direction:column;justify-content:center;gap:2px;padding:0 2px;font-size:var(--fs-label);min-width:0;overflow:hidden}
  .rd-lib{flex:1 1 0;min-width:0}.rd-lib>button{width:100%}.rd-lib>button>svg.g:last-child{display:none}
  .rd-nav .ic{display:block;width:20px;height:20px}.rd-nav .lb-long{display:none}.rd-nav .lb-short{display:inline}
  .rd-nav>a[aria-current="page"]::after,.rd-lib.on>button::after{top:0;bottom:auto;left:25%;right:25%}
  .rd-lib .rd-menu{position:fixed;left:8px;right:8px;bottom:calc(var(--bottomnav-h) + 8px);top:auto;width:auto;grid-template-columns:minmax(0,1fr);max-height:70vh;overflow:auto}
  .rd-more .rd-menu{position:fixed;left:8px;right:8px;top:56px;width:auto}
  .viz-root{padding-bottom:calc(var(--bottomnav-h) + 24px)!important}
  .rd-fresh #hdrBuilt{display:none!important}
  .viz-root .vnav .pills{flex-wrap:nowrap!important;overflow-x:auto}
}
/* ---- slice 5 (5.4): KPI strip (3.11), controls bar, panel heading parts; used by Baseline & cost ---- */
.rd-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));border:1px solid var(--border);border-radius:var(--r-box);background:var(--surface-1);overflow:hidden;margin:0 0 var(--sp-5)}
.rd-kpi{display:flex;flex-direction:column;gap:4px;padding:var(--sp-4);min-width:0;box-shadow:-1px 0 0 var(--divider),0 -1px 0 var(--divider)}   /* dividers between cells, also when the strip wraps (the outer ones are clipped) */
.rd-kpi .l{display:flex;align-items:center;flex-wrap:wrap;gap:6px;min-height:18px}
.rd-kpi .v{font:var(--fw-semibold) var(--fs-display)/var(--lh-display) var(--font);font-variant-numeric:tabular-nums;white-space:nowrap;color:var(--text-1);letter-spacing:-.01em}
.rd-kpi .v .unit{font-size:var(--fs-body-sm);font-weight:var(--fw-medium);margin-left:4px;letter-spacing:0}
.rd-kpi .v .unit.q{color:var(--text-2)}
@media (min-width:1024px){.rd-kpis.c3{grid-template-columns:repeat(3,minmax(0,1fr))}.rd-kpis.c4{grid-template-columns:repeat(4,minmax(0,1fr))}}
.rd-kpi .d{font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-3)}
.rd-kpi .d b{font-weight:var(--fw-semibold);color:var(--text-2);font-variant-numeric:tabular-nums}
.rd-kpi .rd-chip{height:18px;padding:0 6px}
.rd-ctl{display:flex;flex-wrap:wrap;align-items:center;gap:var(--sp-2) var(--sp-4);padding:var(--sp-2) 0 var(--sp-3);margin:0 0 var(--sp-4);border-bottom:1px solid var(--divider);font-size:var(--fs-body-sm);color:var(--text-2)}
.rd-ctl .meta{color:var(--text-3);display:inline-flex;flex-wrap:wrap;align-items:center;gap:6px;min-width:0;max-width:100%}
.rd-ctl .meta .ux-chip,.rd-ctl .meta .rd-chip{white-space:normal;height:auto;max-width:100%}
.rd-ctl .sp{flex:1 1 auto}
.rd-stack{display:flex;flex-direction:column;gap:var(--sp-5)}
.rd-panel>.hd h2,.rd-panel>.hd h3{margin:0;font:var(--fw-semibold) var(--fs-heading)/var(--lh-heading) var(--font);color:var(--text-1)}
.rd-panel>.hd .meta{color:var(--text-3);font-size:var(--fs-body-sm)}
.rd-panel>.hd .acts{margin-left:auto;display:flex;flex-wrap:wrap;gap:var(--sp-2);align-items:center}
.rd-panel>.bd.flush{padding:0}.rd-panel>.bd.tbl{padding:var(--sp-1) var(--sp-5) var(--sp-2);overflow-x:auto}
.rd-panel>.ft{padding:var(--sp-3) var(--sp-5);border-top:1px solid var(--divider);color:var(--text-3);font-size:var(--fs-body-sm)}
.rd-page-sub{margin:2px 0 var(--sp-3);color:var(--text-2);font-size:var(--fs-body)}
@media (max-width:767px){.rd-panel>.hd,.rd-panel>.bd,.rd-panel>.ft{padding-left:var(--sp-4);padding-right:var(--sp-4)}.rd-panel>.hd{flex-wrap:wrap}.rd-kpi .v{font-size:var(--fs-title);line-height:var(--lh-title)}}
/* the Question / Answer box steps back on the Baseline usage sections: their one-line subtitle says it (5.4) */
#uxQ-r1130-baseline,#uxQ-r1130-cpu{display:none}
/* ---- round 4 (visual): category tag, one link style, empty state, compact header ---- */
/* .rd-tag = a CATEGORY (policy, cost, bug, tier L0 / L1G / FULL): neutral, outlined, title case. Status stays .rd-chip. */
.rd-tag,.viz-root .badge{display:inline-flex;align-items:center;gap:4px;height:20px;padding:0 6px;border-radius:var(--r-xs);font:var(--fw-medium) var(--fs-label)/1 var(--font);letter-spacing:0;text-transform:none;color:var(--text-2);background:transparent;border:1px solid var(--border-strong);white-space:nowrap;vertical-align:middle;box-sizing:border-box;margin:0}
.viz-root .badge{text-transform:capitalize;color:var(--text-2)!important}html[lang=vi] .viz-root .badge{text-transform:none}
.rd-tag.mono{font-family:var(--mono);font-size:var(--fs-label)}
.rd-tag.plan{border-style:dashed;color:var(--text-3)}
/* the older KPI tiles (CPU / GPU overview) render as one .rd-kpis strip: one surface, hairline dividers, value first */
.viz-root .tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:0;border:1px solid var(--border);border-radius:var(--r-box);background:var(--surface-1);overflow:hidden;margin:0 0 var(--sp-5)}
.viz-root .tile,.viz-root .tile.hl{display:flex;flex-direction:column;gap:4px;border:0;border-radius:0;background:none;padding:var(--sp-4);min-width:0;box-shadow:-1px 0 0 var(--divider),0 -1px 0 var(--divider)}
.viz-root .tile .v{font:var(--fw-semibold) var(--fs-display)/var(--lh-display) var(--font);color:var(--text-1);font-variant-numeric:tabular-nums;letter-spacing:-.01em;white-space:nowrap}
.viz-root .tile .l{font-size:var(--fs-body-sm);line-height:var(--lh-body-sm);color:var(--text-2)}
.viz-root .tile .s{font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-3)}
@media (max-width:767px){.viz-root .tile .v{font-size:var(--fs-title);line-height:var(--lh-title)}}
/* one link style: indigo, no underline until hover (entity links included) */
.viz-root a{text-decoration:none}
.viz-root a:not(.rd-btn):not(.ux-btn):not(.rd-chip):not(.rd-act):not(.rd-tag):not(.rd-brand):not(.rd-rules):hover{text-decoration:underline;text-underline-offset:2px}
.viz-root .ent-l{color:var(--accent-text);text-decoration:none}
.viz-root .ent-l:hover{text-decoration:underline solid;text-underline-offset:2px}
/* Library: one row of tabs + the CPU / GPU switch at its end */
.viz-root .vnav:has(.lib-hw){display:flex;align-items:center;gap:var(--sp-3)}
.viz-root .vnav:has(.lib-hw) .pills{flex:1 1 auto;min-width:0}
.vnav .lib-hw{flex:none}
@media (max-width:767px){.viz-root .vnav:has(.lib-hw){flex-direction:column;align-items:flex-start}}
/* empty state: one block, one sentence, one action */
.rd-empty{display:flex;flex-direction:column;align-items:flex-start;gap:var(--sp-3);padding:var(--sp-6);border:1px solid var(--border);border-radius:var(--r-box);background:var(--surface-1);color:var(--text-2);font-size:var(--fs-body)}
.rd-empty h3{margin:0;font:var(--fw-semibold) var(--fs-heading)/var(--lh-heading) var(--font);color:var(--text-1)}
/* phones: one-line context bar (release + verdict); refresh / progress / data age move into the "more" menu */
.rd-more .rd-menu .rd-mfresh{display:none}
@media (max-width:767px){
  .rd-tools{display:contents}.rd-tools .lang{margin-left:auto}.rd-tools .ux-search{order:10;flex:1 1 100%}
  .rd-ctx{flex-wrap:nowrap;min-height:36px;gap:8px;overflow:hidden}
  .rd-ctx .rd-rules,.rd-ctx>.rd-fresh{display:none!important}
  .rd-rel{white-space:nowrap!important;flex-wrap:nowrap!important;min-width:0;overflow:hidden;text-overflow:ellipsis}
  .rd-rel>span:last-child:not(:first-child){display:none}
  .rd-ctx .rd-vchip{flex:none}
  .rd-more .rd-menu .rd-mfresh{display:flex;flex-direction:column;align-items:flex-start;gap:8px;padding:6px 8px}
  #uxDecision .ux-banner .hd .rd-rules{display:none}
}
/* ---- round 5 (visual): finish Slate Ledger ---- */
/* type: native controls and SVG text use the token font, never the UA fallback (Times / Arial 13.33 px) */
:where(.viz-root) :where(input,select,textarea,button){font-family:inherit;font-size:var(--fs-body-sm)}
:where(.viz-root) :where(svg text){font-family:var(--font)}
:where(#piDrawer,.rd-top) :where(input,select,textarea,button){font-family:inherit}
:where(.viz-root) :where(small){font-size:var(--fs-label)}
#uxSkip{font-family:var(--font)}
/* PR id pills never break inside the number; the title takes the rest and ellipsises */
.ux-pr{min-width:0;align-items:center}.ux-pr b{white-space:nowrap;flex:none}.ux-pr span{min-width:0;flex:0 1 auto}
.ux-list .ux-pr{vertical-align:middle}
/* state chips: one tinted chip, sentence case, no dot, no dashed outline (stale / unknown are tints too) */
.viz-root .ux-chip::before{display:none!important}
.rd-chip.stale,.viz-root .ux-chip.stale{color:var(--warn)!important;background:var(--warn-bg)!important;border:1px solid transparent!important}
.rd-chip.unk,.viz-root .ux-chip.unk{color:var(--text-2)!important;background:var(--neutral-bg)!important;border:1px solid transparent!important}
.rd-fresh .ux-age.old>summary{border:0;background:var(--warn-bg)}
/* one secondary button: drawer links (GitHub / Files / Checks) look like Copy link */
.viz-root a.pi-btn,#piDrawer a.pi-btn{color:var(--text-1)!important;text-decoration:none!important}
#piDrawer a.pi-btn svg{color:var(--text-3)}
.rd-btn.sm.icon{width:28px;padding:0}.rd-btn.icon>svg.g{width:16px;height:16px}
.rd-btn.ghost.icon{color:var(--text-3)}.rd-btn.ghost.icon:hover{color:var(--text-1)}
/* one quiet link style for "Evidence ↗" and "details →" */
.viz-root :is(a.rd-ev,a.ux-ev,a.tdy-ev,.goto-btn,a.dk-ev){color:var(--accent-text)!important;font-size:var(--fs-body-sm);font-weight:var(--fw-regular);text-decoration:none!important;white-space:nowrap}
.viz-root :is(a.rd-ev,a.ux-ev,a.tdy-ev,.goto-btn,a.dk-ev):hover{text-decoration:underline!important;text-underline-offset:2px}
/* Library mega-menu: three balanced columns */
.rd-lib .rd-menu{width:min(680px,92vw);grid-template-columns:repeat(3,minmax(0,1fr));gap:0 16px}
.rd-lib .rd-menu>.col{display:flex;flex-direction:column;gap:8px;min-width:0}
@media (max-width:767px){.rd-lib .rd-menu{grid-template-columns:minmax(0,1fr)}}
/* RD:V2:END */
</style>
"""

JS = r"""
<!-- UX:JS:START -->
<script>
/* UX layer (build_ux.py / ux_ui.py): decision banner, stale guard, search / jump, keyboard, deep links, print view,
   since-yesterday, rebase-now, design-system showcase (#ux). Local data only. */
(function(){
  const J=id=>{try{return JSON.parse((document.getElementById(id)||{}).textContent||'null')||{};}catch(e){return {};}};
  // data scripts can sit after this script in the page: read them when the DOM is complete (load())
  let UXD={},DESK={},OPS={},TODAY={},O={},AGES={};const redIdx={};
  function load(){UXD=J('uxData');DESK=J('deskData');OPS=J('opsData');TODAY=J('todayData');O=DESK.overview||{};
    AGES=Object.fromEntries((O.ages||[]).map(a=>[a.key,a]));
    if(window.PI&&!PI.data.reg.some(r=>r.src==='known_red'))(UXD.red||[]).forEach(r=>{redIdx[r.pipe]=PI.data.reg.length;PI.data.reg.push(r);});}
  const T=(en,vi)=>(window.I18N&&I18N.lang==='vi')?vi:en,L=a=>Array.isArray(a)?T(a[0],a[1]):(a&&a.en?T(a.en,a.vi):(a||''));
  const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  const raw=s=>`<span class="obsraw">${esc(s)}</span>`;
  const STALE_H=48;   // review P1-11: 'now' is read on every call (a page left open must not freeze the data ages)
  /** @param {string} iso @returns {number} hours since */
  const ageH=iso=>{const t=Date.parse(String(iso||'').replace(' ','T')+(/(Z|[+-]\d\d:?\d\d)$/.test(iso||'')?'':'Z'));return isNaN(t)?NaN:(Date.now()-t)/36e5;};
  const ageTxt=h=>!isFinite(h)?T('age unknown','không rõ tuổi'):h<1?T('< 1 h','< 1 giờ'):h<48?Math.round(h)+T(' h',' giờ'):Math.round(h/24)+T(' d',' ngày');
  const chip=(k,txt,title)=>`<span class="ux-chip ${k}"${title?` title="${esc(title)}"`:''}>${txt}</span>`;
  // round 3: data age is never green or red (fresh = grey, old = amber "10 d old" / "cũ 10 ngày"); data-age marks it for ux_round3.py
  const ageChip=(label,h,lim)=>{lim=lim||STALE_H;const k=isNaN(h)?'unk':h>lim?'stale':'na';return `<span class="ux-chip ${k}" data-age="${isNaN(h)?'':Math.round(h)}"${h>lim?` title="${esc(T(`older than ${lim} h: not current`,`cũ hơn ${lim} giờ: không còn hiện hành`))}"`:''}>${esc(label)} · ${h>lim?T(`${ageTxt(h)} old`,`cũ ${ageTxt(h)}`):ageTxt(h)}</span>`;};
  const srcAge=k=>AGES[k]?ageH(AGES[k].at):NaN;
  const copy=(txt,btn)=>{const done=()=>{if(!btn)return;const o=btn.textContent;btn.textContent=T('copied','đã copy');setTimeout(()=>btn.textContent=o,1300);};
    if(navigator.clipboard)navigator.clipboard.writeText(txt).then(done,()=>prompt('',txt));else prompt('',txt);};
  const linkTo=h=>location.href.split('#')[0]+h;
  // ---------------------------------------------------------------- red dev gates -> backward Inspector entries
  const gateAge=g=>ageH(g&&g.last&&g.last.created_at);
  // ---------------------------------------------------------------- decision banner (Now · Release Desk)
  function verdict(){const st=O.status;const gates=O.dev_gates||[];const oldest=Math.max(...gates.map(gateAge).filter(x=>!isNaN(x)),srcAge('observe_snapshot')||0);
    const stale=oldest>STALE_H;const S=tagOf(O.stable),B=(O.blockers||[]).filter(b=>!b.stale&&b.gating!==false),W=O.watch||null;
    // round 3 (B_content 2.5): one status ladder for a release line. c = the state chip, t = what it means / what to do (<= 8 words)
    const miss=(((O.releases||[]).find(r=>r.tag===S)||{}).missing||[]).length,md=s=>String(s||'').slice(5,10);
    const SH=T('Shipped','Đã phát hành'),SHG=miss?T(`Shipped · ${miss} gaps`,`Đã phát hành · thiếu ${miss}`):SH;
    if(O.shipped&&W&&W.over)return {k:W.next_prep?'warn':'unk',c:SHG,t:W.next_prep?T(`Next line ${W.next_line}: see its prep doc`,`Dòng tiếp theo ${W.next_line}: xem tài liệu chuẩn bị`):T(`${S} watch is over: start ${W.next_line}`,`Hết theo dõi ${S}: bắt đầu ${W.next_line}`)};
    if(O.shipped&&B.length)return {k:'warn',c:SHG,t:T(`${S} — decide: post1 or known issue`,`${S} — cần quyết: .post1 hay vấn đề đã biết`)};
    if(O.shipped&&st==='unverified')return {k:'warn',c:SHG,t:T(`${S} shipped · CI data too old to confirm`,`${S} đã phát hành · dữ liệu CI quá cũ để xác nhận`)};
    if(O.shipped)return {k:'ok',c:SHG,t:T(`${S} · watch issues to ${W?md(W.until):'T+7'}`,`${S} · theo dõi issue tới ${W?md(W.until):'T+7'}`)};
    if(st==='unverified'){const u=((O.gate||{}).unknown||[]).map(x=>x.slug);return {k:'warn',c:T('Unverified','Chưa kiểm chứng'),t:u.length?T(`No recent dev build: ${u.slice(0,2).join(', ')}${u.length>2?' …':''}`,`Không có build dev gần đây: ${u.slice(0,2).join(', ')}${u.length>2?' …':''}`):T('Only red evidence is older than 48 h','Bằng chứng đỏ duy nhất đã cũ hơn 48 giờ')};}
    if(st==='red')return {k:'fail',c:T('Blocked','Bị chặn'),t:T('Fix the blockers before the next rc','Xử lý blocker trước khi cắt rc tiếp')};
    if(st==='green'&&stale)return {k:'warn',c:T('Unverified','Chưa kiểm chứng'),t:T(`Looks ready · CI data ${ageTxt(oldest)} old`,`Có vẻ sẵn sàng · dữ liệu CI cũ ${ageTxt(oldest)}`)};
    if(st==='green')return {k:'ok',c:T('Ready to ship','Sẵn sàng phát hành'),t:T('Ready for the next rc','Sẵn sàng cho rc tiếp theo')};
    return {k:'warn',c:T('Preparing','Đang chuẩn bị'),t:T('Almost ready for the next rc','Gần sẵn sàng cho rc tiếp theo')};}
  const staleSrc=()=>(O.ages||[]).filter(a=>ageH(a.at)>STALE_H).map(a=>a.label.split(' (')[0]);
  const KINDN={publish:['publish failed','publish lỗi'],artifact:['missing artifact','thiếu artifact'],ci:['dev red','dev đỏ'],pr:['bug not fixed','bug chưa sửa'],carryover:['carried over','chuyển tiếp']};
  const tagOf=x=>(x&&(x.tag||x))||'?';
  const polChip=b=>!b||b.gating!==false?'':b.policy==='decision'?chip('unk',T(`waits on ${b.policy_ref}`,`chờ ${b.policy_ref}`)):b.policy==='other_line'?chip('unk',T(`belongs to ${b.policy_ref}`,`thuộc ${b.policy_ref}`)):chip('info',T('known issue','vấn đề đã biết'));
  function relState(){const st=tagOf(O.stable),la=O.latest||{},h=ageH(la.at);
    const out=st===tagOf(la)&&la.kind==='final';
    const miss=((O.releases||[]).find(r=>r.tag===st)||{}).missing||[];
    const gd=O.good&&O.good.tag,ml=miss.map(m=>String(m.label).replace(/^PyPI (\S+)$/,'$1 (PyPI)')).join(', ');
    // round 3 (B_content #5): fragments, not sentences; known issues are in Blockers, the prep-doc note is in the cockpit
    return out?T(`${st} · shipped ${ageTxt(h)} ago${miss.length?` · missing ${ml}`:''} · rollback ${gd||'none'}`,`${st} · phát hành ${ageTxt(h)} trước${miss.length?` · thiếu ${ml}`:''} · rollback ${gd||'không có'}`)
      :T(`Line ${O.line} · latest ${tagOf(la)} (${ageTxt(h)} ago) · stable ${st}`,`Dòng ${O.line} · mới nhất ${tagOf(la)} (${ageTxt(h)} trước) · stable ${st}`);}
  function phaseLine(){const c=document.querySelector('section[data-ops="nr-ck"] .nr-ph.cur');
    if(!c)return `${chip('unk',T('unknown','chưa biết'))} ${T('the release plan has not drawn its phases yet','kế hoạch release chưa vẽ các giai đoạn')}`;
    const b=c.querySelector('b'),n=c.querySelector('.nr-pn'),g=c.querySelector('.gch');
    return `<span class="obsraw">${esc((n?n.textContent.replace(/^\D+/,'')+' · ':'')+(b?b.textContent:''))}</span>${g?' · '+esc(g.textContent):''} <a href="#obs/coming" class="ux-ev" title="Release plan">→</a>`;}
  function queueLine(){const rv=(OPS.overlap||{}).review||{},items=[...(rv.queue||[]),...(rv.running||[])];
    const must=items.filter(x=>(x.clash||[]).some(c=>/^p[01]$/.test(c.level))).length,chk=items.filter(x=>!(x.clash||[]).some(c=>/^p[01]$/.test(c.level))&&(x.clash||[]).some(c=>/^p[23]$/.test(c.level))).length;   // p0/p1 = decisions.rebase_first
    const oh=ageH((OPS.overlap||{}).at);   // round 2 (A3/B1/D1/F2): no green on old data; round 3: the snapshot age lives in the header "Data" item
    const none=oh<=24?chip('ok',T('none must rebase','không PR nào phải rebase')):chip('unk',T(`rebase need unknown · overlap data ${ageTxt(oh)} old`,`chưa rõ cần rebase · dữ liệu chồng lấn cũ ${ageTxt(oh)}`));
    const rdy=items.filter(x=>x.verb==='full').length,mrg=items.filter(x=>x.verb==='merge').length;   // the decisions.py verbs, the same counts and words as the Triage inbox tabs
    return `${must?chip('fail',T(`${must} rebase now`,`${must} cần rebase`)):none}${chk?` · <span title="${T('p2 / p3 overlap: nearby lines or same file','chồng lấn p2 / p3: gần dòng hoặc cùng file')}">${T(`${chk} check`,`${chk} cần xem`)}</span>`:''} · ${mrg} merge · <span title="${T("approved, waiting for the 'full' label","đã duyệt, chờ nhãn 'full'")}">${rdy} ${T("add 'full'","gắn 'full'")}</span> <a href="#obs/overlap" class="ux-ev" title="${T('Rebase risk','Rủi ro rebase')}">→</a>`;}
  // round 3 (A_visual 5.2, B_content 3.1, C_ia P1): 3 visible lines (verdict, top blocker + owner, next action + copy); the rest in "Details"
  const OWNR={assignee:['assignee','người được giao'],author:['PR author','tác giả PR'],codeowners:['publish CODEOWNERS','CODEOWNERS publish'],pipeline_codeowners:['pipeline CODEOWNERS (.buildkite)','CODEOWNERS pipeline (.buildkite)']};
  // 2026-11-29 (decision review 3): one first-named owner + "+N" (full list in the tooltip), never a 5-name list
  const ownerShort=o=>{if(!o||!o.who)return '';const tk=String(o.who).split(/[\s,]+/).filter(Boolean),nm=tk.filter(x=>!/^\+\d+$/.test(x));
    const n=nm.length+tk.filter(x=>/^\+\d+$/.test(x)).reduce((a,x)=>a+(+x.slice(1)),0);return (nm[0]||'')+(n>1?` +${n-1}`:'');};
  function ownerTxt(o){if(!o||!o.who)return '';const r=OWNR[o.how]||[o.how||'',o.how||''];
    return ` <span class="ux-own" title="${esc(T(r[0],r[1])+': '+o.who)}">· ${T('owner','phụ trách')}: <span class="obsraw">${esc(ownerShort(o))}</span></span>`;}
  // a publish job whose log gave no error line: never "Fix the build error" beside "(no error line found)" (release_gate.has_error_line)
  const noErr=b=>!!b&&b.kind==='publish'&&!/\S/.test(String(b.detail||'').replace(/^\(no error line.*$/,''));
  function shortTitle(b){const m=String(b.title||'').match(/PyPI (\S+) — (?:uploaded (\S+) instead|Wrong version on PyPI: (\S+?)\.(?:\s|$))/);
    if(m)return [T(`Wrong version of ${m[1]} on PyPI: ${m[2]||m[3]}`,`Sai version ${m[1]} trên PyPI: ${m[2]||m[3]}`),false];
    return [String(T(b.title,b.title_vi||b.title)).replace(/\s*\((a pre-release|bản pre-release)[^)]*\)\)?/,'').replace(/^v[\d.]+\w*:\s*/,''),true];}
  function nextShort(top){if(!top)return '';if(top.decide_cmd&&!top.decided&&top.kind==='artifact')return T('Choose: publish a fix release (.post1), upload the missing file, or accept as a known issue','Chọn: phát hành bản sửa (.post1), upload file còn thiếu, hoặc chấp nhận là vấn đề đã biết');
    const rn=top.kind==='publish'&&top.cmd&&noErr(top)&&(String(top.evidence||'').match(/\/actions\/runs\/(\d+)/)||[])[1];   // release_gate.same_run_error
    const sr=rn&&(O.blockers||[]).find(x=>x!==top&&x.kind==='publish'&&!noErr(x)&&(x.runs||[]).concat(x.evidence||[]).some(u=>String(u).includes('/runs/'+rn+'/')));
    if(sr){const j=String(sr.code||'').split(' / ')[0].replace(/^Build /,'');return sr.gating===false?T(`No error line here; same run's ${j} job failed (known issue, not gating): check if publish needs it`,`Không có dòng lỗi; job ${j} cùng run lỗi (known issue, không chặn): publish có cần nó không?`)
      :T(`No error line here; same run's ${j} job failed: fix it, then re-run publish`,`Không có dòng lỗi; job ${j} cùng run lỗi: sửa nó, rồi chạy lại publish`);}
    if(top.kind==='publish'&&top.cmd&&noErr(top))return T('Read the failed job log, fix, then re-run the publish job','Đọc log job lỗi, sửa, rồi chạy lại job publish');
    if(top.kind==='publish'&&top.cmd)return T('Fix the build error, then re-run the publish job','Sửa lỗi build, rồi chạy lại job publish');return top.next?L(top.next):'';}
  // ONE blocking count everywhere (decision review 3, finding 1): release_gate.py counts.hard / recheck / known, never a recount of rows
  function gateCounts(){const G=O.gate||{},c=G.counts||{},rc=((G.reasons||[]).find(r=>r.kind==='recheck')||{}).n||0,B=O.blockers||[];
    return G.counts?{blocking:c.hard||0,recheck:rc,known:c.known||0}:{blocking:B.filter(b=>b.gating!==false&&!b.stale).length,recheck:B.filter(b=>b.gating!==false&&b.stale).length,known:B.filter(b=>b.gating===false).length};}
  window.RDGC=gateCounts;
  // NO-GO: one line on what comes after the blockers (release_gate.after) + the rc gates nobody records yet
  function afterLine(){const G=O.gate||{},A=G.after;if(!A||O.shipped)return '';let t=T(A.en,A.vi);const la=O.latest||{};
    if(la.kind==='rc'&&la.tag){const c=T('rc gates G1–G8 not recorded','gate rc G1–G8 chưa ghi');t=t.includes(': ')?`${t}; ${c}`:`${t}: ${c}`;}
    return `<div class="ux-after" data-ux="after">${esc(t)}</div>`;}
  function banner(){const B=O.blockers||[],top=B[0],v=verdict();
    const by={};B.forEach(b=>{by[b.kind]=(by[b.kind]||0)+1;});
    const red=(O.dev_gates||[]).filter(g=>g.state?g.state==='red':(g.last&&g.last.state==='failed'));   // A-M1: red = fresh red only (release_gate.py); an old red build is 'unknown'
    const GC=gateCounts();
    const decBtn=top&&top.decide_cmd&&!top.decided?` <button type="button" class="ux-btn pri" data-ux-copy="${esc(top.decide_cmd)}" title="${esc(top.decide_cmd)}">${T('Copy command','Chép lệnh')}</button>`:'';
    const evA=top&&top.evidence?` <a class="ux-ev" href="${esc(top.evidence)}" target="_blank" rel="noopener">${top.kind==='publish'?T('Failed job','Job lỗi'):T('Evidence','Bằng chứng')} ↗</a>`:'';
    const ns=nextShort(top),nl=top&&top.next?L(top.next):'';
    const nextAct=top?(ns?`<span${nl&&nl!==ns?` title="${esc(nl)}"`:''}>${esc(ns)}</span>${decBtn}${evA}`:top.cmd?`<button type="button" class="ux-btn pri" data-ux-copy="${esc(top.cmd)}" title="${esc(top.cmd)}">${T('Copy command','Chép lệnh')}</button>${evA}`:evA):'';
    const st=top?shortTitle(top):null;
    // A-M1: three lines of rule text, written by release_gate.py from the same data as the verdict (never by a model)
    const RS=(O.gate&&O.gate.summary)||[];
    const rules=RS.length?`<div class="ux-rules" data-ux="rule-summary"><div class="rs-h"><b>${T('Why · rule summary','Vì sao · tóm tắt quy tắc')}</b> <span class="rs-b" title="${esc(T('Written by fixed gate rules from measured data. No AI. The verdict comes from release_gate.py.','Quy tắc cố định của gate viết từ dữ liệu đo được. Không có AI. Kết luận lấy từ release_gate.py.'))}">${T('Fixed rules, no AI','Quy tắc cố định, không dùng AI')}</span></div><ol>${RS.map(l=>`<li>${l.href?`<a href="${esc(l.href)}"${/^#/.test(l.href)?'':' target="_blank" rel="noopener"'}>${esc(T(l.en,l.vi))}${/^#/.test(l.href)?'':' ↗'}</a>`:esc(T(l.en,l.vi))}</li>`).join('')}</ol></div>`:'';
    // 2026-11-26: the weekly full build (own tab #obs/weekly) shows here as one row: newest run with a result
    const WK=O.weekly||{},wl=WK.latest,WKS={passed:['ok','passed','đạt'],failed:['fail','failed','lỗi'],timed_out:['warn','timed out','quá giờ'],running:['info','running','đang chạy']};
    const wkRow=wl?`<div class="row"><b>${T('Weekly full build','Weekly full build')}</b><span data-ux="weekly">${chip((WKS[wl.verdict]||['unk'])[0],esc(T(...(WKS[wl.verdict]||[0,wl.verdict,wl.verdict]).slice(1))))}`+
      `${ageH(WK.last_run_at)>192?' '+chip('stale',T('no run in 8+ days','không có run trong 8+ ngày')):''} <a class="ux-ev" href="#obs/weekly">#${esc(wl.run_number)} · ${esc(String(wl.created_at||'').slice(0,10))} →</a></span></div>`:'';
    const topRow=top?`<div class="row"><b>${T('Top blocker','Blocker chính')}</b><span data-ux="top-blocker">${chip(top.gating===false?'info':top.stale?'stale':'fail',esc(T(...(KINDN[top.kind]||[top.kind,top.kind]))))}${polChip(top)}${top.decided?' '+chip('info',T(`decided: ${top.decided.action.replace('_',' ')} · ${String(top.decided.at).slice(0,10)}`,`đã quyết: ${top.decided.action.replace('_',' ')} · ${String(top.decided.at).slice(0,10)}`),top.decided.reason):''} <span${st[1]?' class="obsraw"':''} title="${esc(T(top.title,top.title_vi||top.title))}">${esc(st[0])}</span>${ownerTxt(top.owner)}${srcAge(top.src)>STALE_H?' '+ageChip(T('data','dữ liệu'),srcAge(top.src)):''}</span></div>`
      :`<div class="row"><b>${T('Top blocker','Blocker chính')}</b><span data-ux="top-blocker">${chip('ok',T('none','không có'))}</span></div>`;
    const det=[`<div class="row"><b>${T('Release','Release')}</b><span data-ux="release-state">${relState()}</span></div>`,
      `<div class="row"><b>${T('Phase','Giai đoạn')}</b><span data-ux="phase">${phaseLine()}</span></div>`,
      `<div class="row"><b>${T('Merge queue','Hàng đợi merge')}</b><span>${queueLine()}</span></div>`,
      `<div class="row"><b>${T('Blockers','Blocker')}</b><span title="${esc(Object.entries(by).map(([k,n])=>`${n} ${T(...(KINDN[k]||[k,k]))}`).join(' · '))}">${T(`${GC.blocking} blocking · ${GC.recheck} re-check · ${GC.known} known issue${GC.known===1?'':'s'}`,`${GC.blocking} đang chặn · ${GC.recheck} cần kiểm lại · ${GC.known} vấn đề đã biết`)} <a href="#" class="ux-ev" data-ux-jump="dkBlock">${T('List','Danh sách')} ↓</a></span></div>`,
      red.length?`<div class="row"><b>${T('Dev red','Dev đỏ')}</b><span>${red.map(g=>`<span class="ux-gate">${raw(g.slug)}${gateAge(g)>STALE_H?' '+chip('stale',T(`${ageTxt(gateAge(g))} old`,`cũ ${ageTxt(gateAge(g))}`)):''}${redIdx[g.slug]!=null?` <button type="button" class="ux-btn" data-ux="find-cause" data-pi="reg:${redIdx[g.slug]}">${T('Find cause','Tìm nguyên nhân')} →</button>`:''}</span>`).join(' ')}</span></div>`:''].filter(Boolean);
    // v2 hero (REDESIGN_SPEC.md 5.1, approved: one vocabulary): the rule engine's verdict word + target rc, the rules badge beside
    // it. After a release ships the gate says nothing about the watch phase, so that state keeps the older status line.
    const G=O.gate||{},RV=window.RDV||null,vw=RV&&RV.VW[G.verdict],hero=!O.shipped&&!!vw&&RS.length===3;
    // one fact once (spec 5.1): line 1 without the verdict prefix the title already says, line 2 = the first blocker (replaces
    // the separate "Top blocker" row; full detail is in Blockers below), line 3 = the "Do next" text, next to its command
    const why=hero?`<div class="ux-rules" data-ux="rule-summary"><div class="rs-h"><b>${T('Why · rule summary','Vì sao · tóm tắt quy tắc')}</b></div><ol>${RS.slice(0,2).map((l,i)=>{let tx=T(l.en,l.vi);if(i===0)tx=tx.replace(/^[^:]+:\s*/,'').replace(/ · \d+ (known issues? not blocking|vấn đề đã biết không chặn)$/,'').replace(/^./,c=>c.toUpperCase());   // known issues: counted in Blockers below
      return `<li>${l.href?`<a href="${esc(l.href)}"${/^#/.test(l.href)?'':' target="_blank" rel="noopener"'}>${esc(tx)}${/^#/.test(l.href)?'':' ↗'}</a>`:esc(tx)}</li>`;}).join('')}</ol></div>`:rules;
    const doNext=hero&&top?`${esc(T(RS[2].en,RS[2].vi))}${ownerTxt(top.owner)} ${top.decide_cmd&&!top.decided?decBtn:top.cmd?`<button type="button" class="ux-btn pri" data-ux-copy="${esc(top.cmd)}" title="${esc(top.cmd)}">${T('Copy command','Chép lệnh')}</button>`:''}${evA}`:nextAct;   // the same-run error sits on the blocker row below (one fact once)
    // "Rules, not AI" shows once per page: in the context bar (build_nav.py), not again in the hero (review 3, finding 7)
    const head=(!O.shipped&&vw)?`<h2 data-ux="verdict" class="ux-vh rd-vt"><span class="vw ${vw[2]}">${RV.IC[vw[3]]}<span>${esc(T(vw[0],vw[1]))}</span></span>${G.next_rc?` <span class="rc">${G.verdict==='unknown'||!window.I18N||I18N.lang!=='vi'?T('for','cho')+' ':''}<span class="obsraw">${esc(G.next_rc)}</span></span>`:''}</h2>`
      :`${chip(v.k,esc(v.c))}<h2 data-ux="verdict" class="ux-vh">${esc(v.t)}</h2>`;
    return `<div class="ux-banner ${v.k}" data-ux="banner"><div class="hd">${head}</div>`+why+(hero?afterLine():'')+(hero?'':topRow)+
      (doNext?`<div class="row"><b>${T('Do next','Việc cần làm')}</b><span data-ux="next-action">${doNext}</span></div>`:'')+wkRow+
      `<details class="ux-det" data-ux="banner-details"><summary title="${T('Release, phase, merge queue, blockers, dev red','Release, giai đoạn, hàng đợi merge, blocker, dev đỏ')}">${T('Details','Chi tiết')} (${det.length})</summary><div class="ux-detb">${det.join('')}`+
      `<div class="acts"><button type="button" class="ux-btn" data-ux-copylink="#obs/today">${T('Copy link','Chép liên kết')}</button><a class="ux-btn" href="#decision">${T('Print / share view','Bản in / chia sẻ')}</a></div></div></details></div>`;}
  function specLine(){const KB=(window.PIKB&&PIKB.docs)||{},ids=Object.keys(KB);const frs=ids.filter(i=>i.startsWith('frs:')),rfc=ids.filter(i=>i.startsWith('rfc:'));
    const st=ids.filter(i=>(KB[i].proposals||[]).length);
    return `${frs.length} ${T('area guides','hướng dẫn area')} · ${rfc.length} ${T('PR briefs','tóm tắt PR')} · ${st.length?chip('stale',T(`${st.length} with update proposals`,`${st.length} có đề xuất cập nhật`)):chip('info',T('no update pending','không có cập nhật chờ'))} <span class="pi-why">${T('docs match the local facts; those facts are only as fresh as the data ages above','tài liệu khớp fact local; fact chỉ mới như tuổi dữ liệu ở trên')}</span> <a href="#docs" class="ux-ev">${T('Open the area guides','Mở danh sách hướng dẫn area')} →</a>`;}
  function docsList(){const KB=(window.PIKB&&PIKB.docs)||{};const D=(window.PI&&PI.data)||{areas:{}};
    const rows=Object.entries(KB).filter(([i])=>i.startsWith('frs:')).sort((a,b)=>b[1].proposals.length-a[1].proposals.length||a[0].localeCompare(b[0]));
    return `<div class="in"><div class="bar"><h1>${T('Area guides (one per code area)','Hướng dẫn area (mỗi code area một bản)')}</h1><a class="ux-btn" href="#obs/today">${T('Close','Đóng')}</a></div>`+
      `<p class="pi-why">${T('One area guide per code area, versioned in ops.db. Stale = an update proposal is open (facts changed). Type an F-id (F05) in the jump box to filter by feature.','Mỗi code area một bản hướng dẫn, có version trong ops.db. Cũ = có đề xuất cập nhật đang mở (fact đã đổi). Gõ F-id (F05) vào ô nhảy để lọc theo feature.')}</p>`+
      `<table class="ux-t2c" data-ux="docs-list"><thead><tr><th>${T('Area','Area')}</th><th>${T('Features','Feature')}</th><th>${T('Version','Phiên bản')}</th><th>${T('State','Trạng thái')}</th></tr></thead><tbody>${rows.map(([id,d])=>`<tr><td data-l="${T('Area','Area')}"><a href="#" class="ux-ev" data-pi="doc:${esc(id)}">${esc(id.slice(4))}</a> <span class="obsraw">${esc((D.areas[id.slice(4)]||{}).t||'')}</span></td><td data-l="${T('Features','Feature')}">${esc(((D.areas[id.slice(4)]||{}).F||[]).join(' '))}</td><td data-l="${T('Version','Phiên bản')}">v${esc(d.v)}</td><td data-l="${T('State','Trạng thái')}">${window.PIKB&&PIKB.docAge?PIKB.docAge(d):''}</td></tr>`).join('')}</tbody></table></div>`;}
  function drawBanner(){let s=document.getElementById('uxDecision');const where=document.getElementById('dkWhere');if(!where)return;
    if(!s){s=document.createElement('section');s.id='uxDecision';s.className='card ux-sec';s.dataset.view='obs';s.dataset.tab='today';
      const bar=document.getElementById('obsBar');(bar&&!bar.closest('.ux-age')&&(bar.compareDocumentPosition(where)&Node.DOCUMENT_POSITION_FOLLOWING)?bar:where).before(s);}   // decision above the snapshot bar
    s.innerHTML=banner();}
  // ---------------------------------------------------------------- round 3 (C_ia P3 / P6 / P9): Today keeps the banner and the inbox open;
  // 0B / 0C / 0D start folded with a one-line summary (count · worst state · age). Kept per viewer. (Weekly full build: own tab + one banner row.)
  const FOLD_KEY='uxFold:';
  function setFold(s,open){if(!s)return;s.classList.toggle('ux-folded',!open);const b=s.querySelector('.ux-fold');if(b){b.setAttribute('aria-expanded',String(open));const a=b.querySelector('.ar');if(a)a.textContent=open?'▾':'▸';}}
  function foldToday(){const od=h=>h>STALE_H?` · <span class="old">${T(`${ageTxt(h)} old`,`cũ ${ageTxt(h)}`)}</span>`:'';
    const B=O.blockers||[],D=O.decisions||[],G=O.dev_gates||[];
    const GD=(O.gate&&O.gate.dev)||[],openD=D.filter(d=>d.status==='open').length,red=GD.length?GD.filter(g=>g.state==='red').length:G.filter(g=>g.last&&g.last.state==='failed').length,unk=GD.filter(g=>g.state==='unknown'||g.state==='no_data').length,gh=Math.min(...G.map(gateAge).filter(x=>!isNaN(x)));
    const gating=B.filter(b=>b.gating!==false&&!b.stale).length,recheck=B.filter(b=>b.gating!==false&&b.stale).length,known=B.filter(b=>b.gating===false).length;
    // v2 (spec 5.1): Blockers and Dev gates are open panels now (their count sits next to the title, build_desk.py); only Decisions folds
    const S={dkDecide:T(`${openD} open of ${D.length}`,`${openD} còn mở / ${D.length}`)+(openD?od(srcAge('release_prep')):'')};
    ['dkBlock','dkGates'].forEach(id=>{const s=document.getElementById(id);if(!s)return;s.classList.remove('ux-folded');const b=s.querySelector('.head .ux-fold');if(b)b.remove();});
    // v2 (spec 3.12): no card that only says "nothing" - Decisions with no decision at all is hidden (any decision, even closed, shows it)
    {const dd=document.getElementById('dkDecide');if(dd)dd.classList.toggle('ux-gone',D.length===0);}
    Object.entries(S).forEach(([id,txt])=>{const s=document.getElementById(id);const hd=s&&s.querySelector('.head');if(!hd)return;let b=hd.querySelector('.ux-fold');
      if(!b){b=document.createElement('button');b.type='button';b.className='ux-fold';b.setAttribute('aria-controls',id);const h2=hd.querySelector('h2');if(h2)h2.after(b);else hd.prepend(b);
        b.addEventListener('click',()=>{const open=s.classList.contains('ux-folded');setFold(s,open);try{localStorage.setItem(FOLD_KEY+id,open?'1':'0');}catch(e){}});
        let open=false;try{open=localStorage.getItem(FOLD_KEY+id)==='1';}catch(e){}s.classList.toggle('ux-folded',!open);}
      const open=!s.classList.contains('ux-folded');b.innerHTML=`<span class="ar" aria-hidden="true">${open?'▾':'▸'}</span> ${txt}`;b.setAttribute('aria-expanded',String(open));});
}
  // ---------------------------------------------------------------- round 3 (A_visual 4.6, B_content 2.4): data age in one place, on the build-stamp line;
  // the PR / CI snapshot strip (#obsBar, with its warnings) moves into this popover
  function drawAge(){const hb=document.getElementById('hdrBuilt');if(!hb)return;let d=document.getElementById('uxAge');
    if(!d){d=document.createElement('details');d.id='uxAge';d.className='ux-age';d.dataset.ux='data-age';
      const rs=document.getElementById('hdrRefreshMore')||document.getElementById('hdrRefreshSt');(rs&&rs.parentNode===hb.parentNode?rs:hb).after(d);
      document.addEventListener('click',e=>{if(d.open&&!d.contains(e.target))d.open=false;});
      d.addEventListener('keydown',e=>{if(e.key==='Escape'&&d.open){d.open=false;d.querySelector('summary').focus();e.stopPropagation();}});}
    const A=(O.ages||[]).map(a=>({lab:a.label.split(' (')[0],h:ageH(a.at),at:a.at})).sort((x,y)=>(isNaN(y.h)?0:y.h)-(isNaN(x.h)?0:x.h)),old=A.filter(a=>a.h>STALE_H);
    const bar=document.getElementById('obsBar');if(bar&&d.contains(bar))bar.remove();
    // review 3 (finding 6): the badge counts every degraded source (old > 48 h, a collector error from manifest.json
    // partial_errors, a truncated PR sample) and the popover lists them; it never says "up to date" over a known gap
    const S=TODAY.pr_sample,issues=old.map(a=>[a.lab,T(`${ageTxt(a.h)} old`,`cũ ${ageTxt(a.h)}`)]);
    if(S&&S.total>S.n)issues.push([T('PR list','Danh sách PR'),T(`sample: ${S.n} of ${S.total} open PRs analysed`,`mẫu: phân tích ${S.n} / ${S.total} PR đang mở`)]);
    MANI.forEach(e=>{if(!(S&&/^obsSnap\.prs_gql/.test(e.source))&&!(e.source==='trace_agent'&&old.some(a=>/Trace Agent/.test(a.lab)))&&!issues.some(x=>x[1]===e.error))issues.push([e.source,e.error]);});
    d.classList.toggle('old',issues.length>0);const wasOpen=d.open;
    d.innerHTML=`<summary>${issues.length?T(`Data: ${issues.length} source${issues.length===1?'':'s'} degraded`,`Dữ liệu: ${issues.length} nguồn có vấn đề`):T('Data: up to date','Dữ liệu: mới')} ▸</summary><div class="pop" role="group" aria-label="${T('Data sources','Nguồn dữ liệu')}">`+
      (issues.length?`<ul class="ux-degr" data-ux="degraded">${issues.map(x=>`<li><b class="obsraw">${esc(x[0])}</b>: <span class="obsraw">${esc(x[1])}</span></li>`).join('')}</ul>`:'')+`<table><tbody>`+
      A.map(a=>`<tr><td class="obsraw">${esc(a.lab)}</td><td class="${a.h>STALE_H?'old':''}">${a.h>STALE_H?T(`${ageTxt(a.h)} old`,`cũ ${ageTxt(a.h)}`):ageTxt(a.h)}</td><td class="m">${esc(String(a.at||'').slice(0,16).replace('T',' ')+(/Z$|[+-]00:?00$/.test(String(a.at||''))?' UTC':''))}</td></tr>`).join('')+
      `</tbody></table><p class="m">${T('Data older than 48 h is marked old. The daily run at 07:00 ICT, or "Refresh data", updates it.','Dữ liệu cũ hơn 48 giờ được đánh dấu là cũ. Lần chạy hằng ngày lúc 07:00 giờ VN, hoặc nút "Làm mới dữ liệu", sẽ cập nhật.')}</p><div class="ux-agebar"></div></div>`;
    d.open=wasOpen;if(bar)d.querySelector('.ux-agebar').appendChild(bar);
    if(!MANI.asked){MANI.asked=1;try{fetch('data/manifest.json',{cache:'no-store',credentials:'same-origin'}).then(r=>r.ok?r.json():null).then(m=>{const pe=(m&&m.partial_errors)||[];if(pe.length){pe.forEach(e=>MANI.push({source:String(e.source||''),error:String(e.error||'')}));drawAge();}}).catch(()=>{});}catch(e){}}}
  const MANI=[];
  // ---------------------------------------------------------------- stale guard: green on old data is neutralised and labelled
  function staleGuard(){const g=document.getElementById('dkGates');if(!g)return;const hs=(O.dev_gates||[]).map(gateAge).filter(x=>!isNaN(x));const h=hs.length?Math.min(...hs):NaN;
    const stale=!(h<=STALE_H);g.classList.toggle('ux-stalescope',stale);let n=g.querySelector('.ux-stalebox');
    if(stale){if(!n){n=document.createElement('div');n.className='ux-stalebox';const hd=g.querySelector('#dkGatesSub')||g.firstElementChild;hd.after(n);}
      n.innerHTML=`${chip('stale',T(`${ageTxt(h)} old`,`cũ ${ageTxt(h)}`))} ${T('Dev builds are old. Refresh before you decide.','Build dev đã cũ. Làm mới trước khi quyết.')}`;}
    else if(n)n.remove();}
  // ---------------------------------------------------------------- since yesterday (History)
  function since(){const ov=OPS.overlap||{},at=ov.at,out=[];
    const merged=(ov.merged||[]).filter(m=>{const d=Date.parse(at)-Date.parse(m.at);return d>=0&&d<=864e5;});
    if(!(ageH(at)<=24))out.push(`<li>${chip('stale',T('no data for the last 24 h','không có dữ liệu 24 giờ qua'))} <b>${T('Merges into dev','Merge vào dev')}</b> <span class="why">${T(`the overlap data ends ${esc((at||'?').replace('T',' ').slice(0,16))} UTC (${ageTxt(ageH(at))} ago); the line below is the 24 h before that, not yesterday`,`dữ liệu chồng lấn dừng ở ${esc((at||'?').replace('T',' ').slice(0,16))} UTC (${ageTxt(ageH(at))} trước); dòng bên dưới là 24 giờ trước mốc đó, không phải hôm qua`)}</span></li>`);
    out.push(`<li><b>${T(`${merged.length} PRs merged into dev`,`${merged.length} PR merge vào dev`)}</b> <span class="why">${T('in the 24 h to','trong 24 giờ tới')} ${esc((at||'?').replace('T',' ').slice(0,16))} UTC</span> ${ageChip(T('data','dữ liệu'),ageH(at),24)}<div>${merged.slice(0,10).map(m=>`<a href="#" class="ux-pr" data-pi="pr:${esc(m.num)}"><b>#${esc(m.num)}</b><span class="obsraw">${esc(m.title)}</span></a>`).join(' ')}${merged.length>10?` +${merged.length-10}`:''}</div></li>`);
    const opsAt=AGES.ops_db&&AGES.ops_db.at;const rel=(O.releases||[]).filter(r=>{const d=Date.parse(opsAt)-Date.parse(r.published_at||r.tagged_at);return d>=0&&d<=864e5;});
    out.push(`<li><b>${rel.length?T(`New release tags: ${rel.map(r=>r.tag).join(', ')}`,`Tag release mới: ${rel.map(r=>r.tag).join(', ')}`):T('No new release tag','Không có tag release mới')}</b> <span class="why">${T('in the 24 h to','trong 24 giờ tới')} ${esc((opsAt||'?').replace('T',' ').slice(0,16))} UTC · ${T('latest','mới nhất')} ${raw((O.latest&&O.latest.tag)||O.latest||'?')}</span> ${ageChip('ops.db',ageH(opsAt))}</li>`);
    const flips=(O.dev_gates||[]).filter(g=>g.recent&&g.recent.length>1&&g.recent[0]!==g.recent[1]);
    out.push(`<li><b>${flips.length?T('Dev gates that changed state','Gate dev đổi trạng thái'):T('No dev gate changed state','Không gate dev nào đổi trạng thái')}</b> ${flips.map(g=>`${chip(g.recent[0]==='failed'?'fail':'ok',raw(g.slug))} ${esc(g.recent[1])} → ${esc(g.recent[0])}`).join(' · ')} <span class="why">${T('between the last two builds','giữa hai build gần nhất')}</span> ${ageChip(T('newest dev build','build dev mới nhất'),Math.min(...(O.dev_gates||[]).map(gateAge)))}</li>`);
    const KB=(window.PIKB&&PIKB.docs)||{};const props=Object.entries(KB).flatMap(([id,d])=>(d.proposals||[]).filter(p=>ageH(p.at)<=24).map(p=>[id,p]));
    out.push(`<li><b>${T(`${props.length} knowledge base update proposals`,`${props.length} đề xuất cập nhật knowledge base`)}</b> <span class="why">${T('opened in the last 24 h','mở trong 24 giờ qua')}</span> ${props.slice(0,6).map(([id])=>`<a href="#" class="ux-pr" data-pi="doc:${esc(id)}"><b>${esc(id)}</b></a>`).join(' ')}</li>`);
    const RS=((window.RESEARCH&&RESEARCH.data)||{}).reports||[];const rs=RS.filter(r=>!r.sample&&ageH(r.created_at)<=24);
    out.push(`<li><b>${T(`${rs.length} research reports`,`${rs.length} research report`)}</b> <span class="why">${T('created in the last 24 h (shipped samples not counted)','tạo trong 24 giờ qua (không tính bản mẫu)')}</span></li>`);
    return `<h2>${T('Since yesterday','Từ hôm qua')}</h2><p class="sub">${T('What changed in the 24 h before each source was last refreshed. Each line shows its own data age.','Những gì thay đổi trong 24 giờ trước lần làm mới gần nhất của từng nguồn. Mỗi dòng ghi tuổi dữ liệu riêng.')}</p><ul class="ux-list" data-ux="since-yesterday">${out.join('')}</ul>`;}
  function drawSince(){const h=document.getElementById('dkHist');if(!h)return;let s=document.getElementById('uxSince');
    if(!s){s=document.createElement('section');s.id='uxSince';s.className='card ux-sec';s.dataset.view='obs';s.dataset.tab='hist';h.before(s);}s.innerHTML=since();}
  // ---------------------------------------------------------------- rebase now (Rebase risk)
  function rebaseNow(){const rv=(OPS.overlap||{}).review||{},items=[...(rv.queue||[]),...(rv.running||[])];
    const must=items.filter(x=>(x.clash||[]).some(c=>/^p[01]$/.test(c.level)));const check=items.filter(x=>!must.includes(x)&&(x.clash||[]).some(c=>/^p[23]$/.test(c.level)));   // review 3: p0/p1 = decisions.rebase_first
    const li=(x,k)=>{const c=(x.clash||[]).slice().sort((a,b)=>a.level.localeCompare(b.level))[0];
      const inReady=(TODAY.ready||[]).some(r=>String(r.num)===String(x.num));
      return `<li>${chip(k,esc(c.level))}${inReady&&k==='fail'?' '+chip('warn',T("also in the ready-for-'full' queue: rebase first","cũng trong hàng đợi gắn 'full': rebase trước")):''} <a href="#" class="ux-pr" data-pi="pr:${esc(x.num)}" data-pi-view="5"><b>#${esc(x.num)}</b><span class="obsraw">${esc(x.title)}</span></a> <span class="why">${T('overlaps merged','chồng lấn với PR đã merge')} <a href="#" data-pi="pr:${esc(c.m)}">#${esc(c.m)}</a>: <span class="obsraw">${esc(L(c.same))}</span></span></li>`;};
    const at=(OPS.overlap||{}).at;
    return `<h2>${T('Rebase now','Rebase ngay')}</h2><p class="sub" title="${T('p0 = a symbol it uses was removed, p1 = same function, p2 = nearby lines, p3 = same file (p2 and p3: check, not urgent), p4 = imports / config only','p0 = symbol nó dùng đã bị xoá, p1 = cùng hàm, p2 = dòng gần nhau, p3 = cùng file (p2 và p3: cần xem, chưa gấp), p4 = chỉ import / config')}">${T('Overlap a merge from the last 24 h (p0–p1). Rebase, then re-run required checks.','Chồng lấn merge 24 giờ qua (p0–p1). Rebase, rồi chạy lại check bắt buộc.')} ${ageChip(T('overlap data','dữ liệu chồng lấn'),ageH(at),24)}</p>`+
      `<ul class="ux-list" data-ux="rebase-now">${must.length?must.map(x=>li(x,'fail')).join(''):!(ageH(at)<=24)?`<li class="ux-empty">${chip('unk',T('unknown','chưa biết'))} ${T(`The overlap data is ${ageTxt(ageH(at))} old, so the merges of the last 24 h are not known: re-run overlap_collect.py before trusting "nothing to rebase".`,`Dữ liệu chồng lấn đã ${ageTxt(ageH(at))}, nên chưa biết các merge 24 giờ qua: chạy lại overlap_collect.py trước khi tin "không có gì phải rebase".`)}</li>`:`<li class="ux-empty">${T('No open PR must rebase now (no p0–p1 overlap with the last 24 h of merges).','Không PR mở nào phải rebase ngay (không có chồng lấn p0–p1 với các merge 24 giờ qua).')}</li>`}</ul>`+
      (check.length?`<details class="ux-more"><summary>${T(`${check.length} to check, not urgent (overlap p2 = nearby lines, p3 = same file): rebase once before merge`,`${check.length} cần xem, chưa gấp (chồng lấn p2 = gần dòng, p3 = cùng file): rebase một lần trước merge`)}</summary><ul class="ux-list">${check.slice(0,12).map(x=>li(x,'warn')).join('')}</ul></details>`:'')+inactiveHot();}
  // round 2 F7: draft / conflicting PRs that overlap a recent merge at p0-p2 (rebase before they are reopened)
  function inactiveHot(){const G=((OPS.overlap||{}).groups||[]).filter(x=>x.inactive&&/^p[0-2]$/.test(x.level||''));if(!G.length)return '';
    const sub={draft:T('draft','nháp'),conflict:T('conflicting','đang xung đột'),old:T('inactive','không hoạt động')};
    return `<details class="ux-more"><summary>${T(`${G.length} draft / conflicting PRs also overlap at p0–p2: rebase before they are reopened`,`${G.length} PR nháp / đang xung đột cũng chồng lấn mức p0–p2: rebase trước khi mở lại`)}</summary><ul class="ux-list">${G.slice(0,12).map(x=>`<li>${chip('warn',esc(x.level))} ${chip('info',sub[x.p_sub]||esc(x.p_sub||''))} <a href="#" class="ux-pr" data-pi="pr:${esc(x.p)}" data-pi-view="5"><b>#${esc(x.p)}</b> <span class="obsraw">${esc(x.p_title||'')}</span></a></li>`).join('')}</ul></details>`;}
  function drawRebase(){const first=document.getElementById('ovReady')||document.querySelector('section[data-ops="overlap"]');if(!first)return;let s=document.getElementById('uxRebase');
    if(!s){s=document.createElement('section');s.id='uxRebase';s.className='card ux-sec';s.dataset.view='obs';s.dataset.tab='overlap';first.before(s);}s.innerHTML=rebaseNow();
    const top=document.querySelector('section[data-view="obs"][data-tab="overlap"]');if(top&&top!==s)top.before(s);}   // the ready-for-'full' queue moves itself on render: keep "Rebase now" first
  const keepFirst=()=>{const s=document.getElementById('uxRebase'),top=document.querySelector('section[data-view="obs"][data-tab="overlap"]');if(s&&top&&top!==s)top.before(s);};
  let kfObs=null;const watchRebase=()=>{const s=document.getElementById('uxRebase');if(!s||kfObs)return;kfObs=new MutationObserver(()=>{kfObs.disconnect();keepFirst();kfObs.observe(s.parentNode,{childList:true});});kfObs.observe(s.parentNode,{childList:true});};
  addEventListener('viewchange',e=>{if(e.detail&&e.detail.t==='overlap'){const s=document.getElementById('uxRebase'),top=document.querySelector('section[data-view="obs"][data-tab="overlap"]');if(s&&top&&top!==s)top.before(s);}});
  // ---------------------------------------------------------------- PR Inspector: merge verdict + copy link
  // expert review B1: the verdict uses ALL required checks of branch protection (PI.data.req), not only the gates the
  // change class implies, plus the review decision and the mergeable state; missing / stale / unknown-age data is never "Safe".
  // slice 3 (REDESIGN_SPEC.md 5.3): mode 'standing' = the chip line under the PR title (required n/N, review, mergeable, data age,
  // next step); the banner (Validation tab) keeps the verdict, Also, Check first, owners and data age. Required checks are listed
  // once, in the Validation table, so the banner no longer repeats them.
  /** decisions.py verdict of an open PR (the rv queue / running rows that the Action inbox and Changes count) */
  function prDecision(n){const rv=(OPS.overlap||{}).review||{};return [...(rv.queue||[]),...(rv.running||[])].find(x=>String(x.num)===String(n))||null;}
  function mergeVerdict(n,mode){const M=PI.model(n),p=M.p||{};const g=PI.gstates(p);let snapH=ageH(PI.data.snap_at);if(isNaN(snapH))snapH=Infinity;
    // review 2026-11-26: required list and every N/N count come from PI.data.req (branch protection); gate states are the
    // merged rv.g / ck.g (PI.gstates, same merge as the gate tables) in the shared vocabulary (PI.stateWord)
    const req=(PI.data.req&&PI.data.req.length?PI.data.req:['DCO','Check code quality','k3-unit-tests','k3-multiprocess-test']),NR=req.length;
    const KEY=PI.gkey||{'DCO':'dco','Check code quality':'quality','k3-unit-tests':'unit','k3-multiprocess-test':'mp','k3-multiprocess-smoke':'smoke'};
    const W=(v,k)=>PI.stateWord(v,k);
    const rd=(p.ck||{}).rd,mg=(p.ck||{}).mg,head=(p.ck||{}).sha;
    const st=req.map(x=>[x,PI.stateNorm(g[KEY[x]])]);
    const mpBy=st.some(([x,v])=>KEY[x]==='mp'&&v==='bypass'),smoke=PI.stateNorm(g.smoke);
    // #6731: a bypassed heavy MP is green for branch protection, but it is not an MP result: the smoke run must pass
    const passed=([x,v])=>v==='ok'||(v==='bypass'&&smoke==='ok');
    const failed=st.filter(x=>x[1]==='fail'||x[1]==='cancel');if(mpBy&&(smoke==='fail'||smoke==='cancel'))failed.push(['k3-multiprocess-smoke',smoke]);
    const isDraft=p.st==='draft'||!!(p.ck||{}).dr;
    const notPassed=st.filter(x=>!passed(x)&&x[1]!=='fail'&&x[1]!=='cancel'&&!(isDraft&&x[1]==='draft'));   // a draft's 'draft' states are covered by the draft reason
    const nOk=st.filter(passed).length;
    // review 3 (finding 5): "rebase first" = p0 / p1 only, the same rule as decisions.rebase_first (Triage, Changes); p2 is a check
    const hot=(p.c24||[]).filter(c=>/^p[01]$/.test(c.lv||''));const ovH=ageH(PI.data.ov_at),ovOld=!(ovH<=24);
    const RW={REVIEW_REQUIRED:T('no approval yet','chưa có approval'),CHANGES_REQUESTED:T('changes requested','được yêu cầu sửa'),APPROVED:T('approved','đã approve')};
    const rdW=rd?(RW[rd]||rd.toLowerCase().replace(/_/g,' ')):T('review unknown','chưa rõ review');
    const MW={MERGEABLE:T('no conflict with dev','không xung đột với dev'),CONFLICTING:T('conflicts with dev','xung đột với dev')};
    const mgW=MW[mg]||T('mergeable unknown','chưa rõ có merge được không');
    const merged=p.st==='merged'||(p.rel||[]).length>0,noData=!p.rv&&!p.ck,snapDay=String(PI.data.snap_at||'?').slice(0,10);
    const firstOf=(x,v)=>{const k=KEY[x];
      if(k==='quality')return v==='running'?T('wait for Check code quality: the GitHub Test and CPU device jobs start only after it (#6730)','chờ Check code quality: job GitHub Test và CPU device chỉ chạy sau nó (#6730)')
        :T('get Check code quality to run: it gates the GitHub Test and CPU device jobs (#6730)','cho Check code quality chạy: nó chặn trước job GitHub Test và CPU device (#6730)');
      if(k==='mp'&&v==='label')return T('push or rebase so k3-multiprocess-test reports (bypass after #6731), or add the label full, force-ci or mp for the full run','push hoặc rebase để k3-multiprocess-test báo kết quả (bỏ qua sau #6731), hoặc thêm nhãn full, force-ci hay mp để chạy đủ');
      if(k==='mp'&&v==='bypass')return T('wait for k3-multiprocess-smoke: with MP bypassed it is the PR’s MP signal (#6731)','chờ k3-multiprocess-smoke: khi MP được bỏ qua, nó là tín hiệu MP của PR (#6731)');
      if(v==='running')return T(`wait for ${x} to finish`,`chờ ${x} chạy xong`);
      if(v==='draft')return T('mark the PR ready for review: unit tests and MP build ready PRs only','chuyển PR sang sẵn sàng review: unit test và MP chỉ build PR sẵn sàng');
      return T(`get ${x} to run: push a commit or re-run it`,`cho ${x} chạy: push commit mới hoặc chạy lại`);};
    // every blocking reason, in priority order: the first is the headline, the others go to "Also"
    const B=[];const add=(k,t,s,first,view,id)=>B.push({k,t,s,first,view:view||1,id});
    if(!M.p) add('unk',T(`#${n} is not in the local index: open it on GitHub.`,`#${n} không có trong index local: mở trên GitHub.`),'',null,1,'absent');
    else if(merged) add('info',T(`Already merged${(p.rel||[]).length?' · shipped in '+p.rel.join(', '):''}: review for history and bug analysis only.`,`Đã merge${(p.rel||[]).length?' · phát hành trong '+p.rel.join(', '):''}: chỉ xem để tra lịch sử và phân tích lỗi.`),'',null,1,'merged');
    else if(p.st&&p.st!=='open'&&p.st!=='draft') add('unk',T(`State: ${p.st}.`,`Trạng thái: ${p.st}.`),'',null,1,'state');
    else if(noData) add('unk',p.st?T(`Not in the PR snapshot of ${snapDay}: check it on GitHub.`,`Không có trong snapshot PR ngày ${snapDay}: xem trên GitHub.`):T(`State missing: the PR is in the local index but not in the PR snapshot of ${snapDay}. Check it on GitHub.`,`Thiếu trạng thái: PR có trong index local nhưng không có trong snapshot PR ngày ${snapDay}. Xem trên GitHub.`),'',null,1,'nodata');
    else{
      if(isDraft) add('warn',T('Draft PR: not ready to merge.','PR nháp: chưa sẵn sàng merge.'),T('draft','nháp'),T('mark the PR ready for review: k3-unit-tests and the MP pipelines build ready PRs only (#6730, #6731)','chuyển PR sang sẵn sàng review: k3-unit-tests và các pipeline MP chỉ build PR sẵn sàng (#6730, #6731)'),1,'draft');
      if(failed.length){const nm=failed.map(x=>x[0]),cx=failed.filter(x=>x[1]==='cancel').map(x=>x[0]);
        add('fail',T(`Not safe to merge: ${nm.join(', ')} ${cx.length===nm.length?'cancelled':'failed'}.`,`Chưa an toàn để merge: ${nm.join(', ')} ${cx.length===nm.length?'đã bị huỷ':'thất bại'}.`),T(`${nm.join(', ')} not passed`,`${nm.join(', ')} chưa đạt`),
          cx.length===nm.length?T(`re-run ${nm[0]} (cancelled, not failed)`,`chạy lại ${nm[0]} (bị huỷ, không phải lỗi)`):KEY[nm[0]]==='quality'?T('fix Check code quality first: it gates the GitHub Test and CPU device jobs (#6730)','sửa Check code quality trước: nó chặn trước job GitHub Test và CPU device (#6730)'):T(`open the failing run of ${nm[0]}, then fix it or re-run it`,`mở run lỗi của ${nm[0]}, rồi sửa hoặc chạy lại`),3,'fail');}
      if(mg==='CONFLICTING') add('fail',T('Not mergeable: the branch has conflicts with dev. Rebase first.','Chưa merge được: nhánh xung đột với dev. Rebase trước.'),T('conflicts with dev','xung đột với dev'),T('rebase on dev and resolve the conflicts','rebase lên dev và giải quyết xung đột'),5,'conflict');
      // review P1-6: the age of the overlap data is checked BEFORE the confident "Rebase first"
      if(hot.length&&ovOld) add('warn',T(`Overlap may be stale: #${hot[0].m} (${hot[0].lv}) overlapped, but the overlap data is ${ageTxt(ovH)} old.`,`Chồng lấn có thể đã cũ: #${hot[0].m} (${hot[0].lv}) chồng lấn, nhưng dữ liệu chồng lấn đã ${ageTxt(ovH)}.`),T(`${hot[0].lv} overlap (data may be stale)`,`chồng lấn ${hot[0].lv} (dữ liệu có thể cũ)`),T('re-run overlap_collect.py or compare with dev on GitHub before you rebase','chạy lại overlap_collect.py hoặc so với dev trên GitHub trước khi rebase'),5,'hotOld');
      else if(hot.length) add('warn',T(`It overlaps #${hot[0].m} merged in the last 24 h (${hot[0].lv}): rebase on dev, then re-run the required checks.`,`Chồng lấn với #${hot[0].m} vừa merge trong 24 giờ (${hot[0].lv}): rebase lên dev rồi chạy lại các check bắt buộc.`),T(`${hot[0].lv} overlap with #${hot[0].m}`,`chồng lấn ${hot[0].lv} với #${hot[0].m}`),T('rebase on dev, then re-run the required checks','rebase lên dev, rồi chạy lại các check bắt buộc'),5,'hot');
      if(notPassed.length){const nm=notPassed.map(x=>x[0]+(x[1]==='bypass'?' ('+T('bypassed; smoke','được bỏ qua; smoke')+' '+W(smoke,'smoke').t+')':''));
        add('warn',T(`Not ready: ${nm.join(', ')} ${notPassed.length>1?'have':'has'} not passed yet on head commit ${head||'?'}.`,`Chưa sẵn sàng: ${nm.join(', ')} chưa đạt trên commit head ${head||'?'}.`),T(`checks not passed: ${notPassed.map(x=>x[0]).join(', ')}`,`check chưa đạt: ${notPassed.map(x=>x[0]).join(', ')}`),firstOf(...notPassed[0]),1,'notrun');}
      if(rd!=='APPROVED') add('warn',T(`Not ready: the review says ${rdW} (1 approval needed).`,`Chưa sẵn sàng: review đang ở trạng thái ${rdW} (cần 1 approval).`),rdW,
        rd==='CHANGES_REQUESTED'?T('the author must address the requested changes and push','tác giả cần xử lý các yêu cầu sửa rồi push'):T('ask a code owner for an approval (1 needed)','nhờ một code owner approve (cần 1)'),1,'review');
      if(mg!=='MERGEABLE'&&mg!=='CONFLICTING') add('unk',T(`Mergeability unknown (GitHub says ${mg||'nothing'}): check the PR on GitHub.`,`Chưa biết merge được không (GitHub báo ${mg||'không có'}): xem PR trên GitHub.`),T('mergeable unknown','chưa rõ có merge được không'),T('open the PR on GitHub and look at the merge box','mở PR trên GitHub và xem ô merge'),1,'mg');
      if(p.sha&&head&&String(p.sha).slice(0,7)!==String(head).slice(0,7)) add('warn',T(`Not verified: the checks are for commit ${head}, the PR head is ${p.sha}. Wait for CI on the new head.`,`Chưa kiểm chứng: check thuộc commit ${head}, head của PR là ${p.sha}. Chờ CI trên head mới.`),T('checks for an older commit','check của commit cũ hơn'),T('wait for CI on the new head commit','chờ CI trên commit head mới'),1,'sha');
      if(/^(FAILURE|ERROR)$/.test(String((p.ck||{}).state||''))&&!failed.length) add('warn',T('Not ready: another (non-required) check failed. Look at it before merging.','Chưa sẵn sàng: một check khác (không bắt buộc) thất bại. Xem trước khi merge.'),T('another check failed','một check khác thất bại'),T('open the Checks tab on GitHub and read the failed check','mở tab Checks trên GitHub và đọc check thất bại'),1,'other');
      if(ovOld&&!hot.length) add('warn',T(`Unverified: the overlap data is ${ageTxt(ovH)} old, so the need to rebase is unknown.`,`Chưa kiểm chứng: dữ liệu chồng lấn đã ${ageTxt(ovH)}, chưa biết có cần rebase.`),T('overlap data old','dữ liệu chồng lấn cũ'),T('re-run overlap_collect.py or compare with dev on GitHub','chạy lại overlap_collect.py hoặc so với dev trên GitHub'),5,'ovOld');
      if((p.c24||[]).some(c=>c.lv==='p2')) add('warn',T('Check first: it edits lines near code that a merge of the last 24 h changed (p2). Rebase once before merge.','Xem trước: PR sửa gần đoạn code mà merge 24 giờ qua đã đổi (p2). Rebase một lần trước merge.'),T('p2 overlap','chồng lấn p2'),T('rebase once before merge, then read both diffs','rebase một lần trước merge, rồi đọc cả hai diff'),5,'p2');
      if((p.c24||[]).some(c=>c.lv==='p3')) add('warn',T('Check first: it edits a file that a merge of the last 24 h also changed (p3).','Xem trước: PR sửa một file mà merge 24 giờ qua cũng đổi (p3).'),T('p3 overlap','chồng lấn p3'),T('read the shared file in both PRs: same file, different lines','đọc file chung trong cả hai PR: cùng file, khác dòng'),5,'p3');
      if(snapH>STALE_H) add('warn',T(`Looks mergeable, but unverified: PR data is ${ageTxt(snapH)} old.`,`Có vẻ merge được nhưng chưa kiểm chứng: dữ liệu PR đã ${ageTxt(snapH)}.`),T(`stale data (PR data ${ageTxt(snapH)} old)`,`dữ liệu cũ (dữ liệu PR đã ${ageTxt(snapH)})`),T('re-check the PR on GitHub before merging','kiểm tra lại PR trên GitHub trước khi merge'),1,'stale');
    }
    let k,t,view=1,first;
    if(B.length){k=B[0].k;t=B[0].t;view=B[0].view;first=B[0].first;}
    else{k='ok';t=T(`Safe to merge on the CI evidence: ${nOk}/${NR} required checks passed and approved.`,`An toàn để merge theo bằng chứng CI: ${nOk}/${NR} check bắt buộc đạt và đã được approve.`);}
    // review P1-7: "Check first" follows the verdict reason; the concurrency view only when nothing blocks
    if(first==null){if(k==='ok'){const conc=M.files.some(f=>((PI.data.scan[f[0]]||{}).h||[]).some(h=>h[0]==='c'&&(f[4].includes(h[3])||f[5].includes(h[3]))));if(conc)view=4;}
      first=(PI.check?PI.check(M,view):[])[0]||'';}
    const also=B.slice(1).filter(r=>r.s);
    const lnk=(x,v,h)=>{const u=(g._url||{})[KEY[x]];return u&&(v==='fail'||v==='cancel')&&/^https:\/\//.test(u)?`<a href="${esc(u)}" target="_blank" rel="noopener" title="${T('Open the failing run','Mở run lỗi')}">${h} ↗</a>`:h;};   // round 2 F8
    const SHORT={fail:T('Not safe','Chưa an toàn'),warn:B.length&&B[0].id==='hot'?T('Rebase first','Rebase trước'):B.length&&B[0].id==='draft'?T('Draft','Nháp'):T('Not mergeable yet','Chưa merge được'),ok:T('Safe','An toàn'),info:T('Merged','Đã merge'),unk:T('Unknown','Chưa biết')};
    const ckChip=(x,v)=>{const w=W(v,KEY[x]);const txt=v==='bypass'?T('bypassed (#6731: smoke is the PR signal)','được bỏ qua (#6731: smoke là tín hiệu của PR)'):w.t;
      return lnk(x,v,chip(passed([x,v])?'ok':w.ux,`${esc(x)}: ${esc(txt)}`,w.tip));};
    const hist=!M.p||merged||noData||(p.st&&p.st!=='open'&&p.st!=='draft');
    const line=!M.p?T(`Not in the local index: open #${n} on GitHub.`,`Không có trong index local: mở #${n} trên GitHub.`):merged?T('Merged: CI gates are history.','Đã merge: các CI gate giờ là lịch sử.'):
      noData&&!p.st?T('State missing: the CI gates of this PR are not known here.','Thiếu trạng thái: chưa biết các CI gate của PR này ở đây.'):noData?T(`Not in the PR snapshot of ${snapDay}: open GitHub.`,`Không có trong snapshot PR ngày ${snapDay}: mở GitHub.`):T(`State ${p.st}: CI gates are not tracked.`,`Trạng thái ${p.st}: không theo dõi CI gate.`);
    const gh=`<a href="https://github.com/LMCache/LMCache/pull/${esc(n)}" target="_blank" rel="noopener">GitHub ↗</a>`;
    if(mode==='standing'){const I=PI.ic||{},C=(c,ic,txt,tip)=>`<span class="rd-chip ${c}"${tip?` title="${esc(tip)}"`:''}>${ic||''}${esc(txt)}</span>`;
      const cap=x=>String(x||'').replace(/^./,c=>c.toUpperCase());
      if(hist)return C(k==='info'?'':'unk',k==='info'?'':I.help,SHORT[k])+`<span class="nx">${esc(k==='info'?t:line)}</span>`;
      const rq=failed.length?'fail':nOk===NR?'pass':'attn';
      let h=C(rq,rq==='pass'?I.check:rq==='fail'?I.x:I.alert,T(`${nOk}/${NR} required passed`,`${nOk}/${NR} check bắt buộc đạt`),T(`branch protection: ${NR} checks + 1 approval`,`branch protection: ${NR} check + 1 approval`))+
        (isDraft?C('attn',I.alert,T('draft','nháp')):'')+
        C(rd==='APPROVED'?'pass':rd?'attn':'unk',rd==='APPROVED'?I.check:rd?I.alert:I.help,rdW)+
        // round 2 (decision #3): git merges cleanly but a p0/p1 clash exists: one chip says both, never a green "no conflict" beside "Rebase first"
        (mg==='MERGEABLE'&&hot.length?C('attn',I.alert,T(`No git conflict · semantic clash with #${hot[0].m} (${String(hot[0].lv).toUpperCase()})`,`Không xung đột git · đụng ngữ nghĩa với #${hot[0].m} (${String(hot[0].lv).toUpperCase()})`),T(`GitHub says ${mg}`,`GitHub báo ${mg}`)):
        C(mg==='MERGEABLE'?'pass':mg==='CONFLICTING'?'fail':'unk',mg==='MERGEABLE'?I.check:mg==='CONFLICTING'?I.x:I.help,mg==='MERGEABLE'||mg==='CONFLICTING'?mgW:T('mergeable unknown (GitHub)','chưa rõ merge được (GitHub)'),T(`GitHub says ${mg||'nothing'}`,`GitHub báo ${mg||'không có'}`)))+
        (snapH>STALE_H?C('stale',I.clock,T(`PR data ${ageTxt(snapH)} old`,`dữ liệu PR đã ${ageTxt(snapH)}`)):'');
      // review 3 (finding 5): the Triage action of this PR (decisions.py, same row as the Action inbox / Changes) in the header
      const dq=prDecision(n);if(dq){const vv=(TODAY.verbs||{})[dq.verb]||[dq.verb,dq.verb,'info'],tone=vv[2]==='ok'?'pass':vv[2]==='info'?'':'attn',lab=String(T(vv[0],vv[1])).toLowerCase().replace(/^./,c=>c.toUpperCase());
        h+=`<span class="rd-chip ${tone}" data-ux="pr-triage" title="${esc(T('Triage action (decisions.py)','Hành động ở Triage (decisions.py)')+(TODAY.rules&&TODAY.rules[dq.verb]?' · '+L(TODAY.rules[dq.verb]):''))}">${esc(lab)}: ${esc(L(dq.short))}</span>`;}
      const onlyCheck=B.length&&B.every(r=>r.id==='mg'||r.id==='stale');
      const nx=k==='ok'?t:onlyCheck&&nOk===NR&&rd==='APPROVED'?T('All required checks passed and approved: confirm the merge box on GitHub.','Mọi check bắt buộc đã đạt và đã approve: xác nhận ô merge trên GitHub.'):(B[0].first||B[0].t);
      return h+`<span class="nx">${esc(cap(nx))}</span>`;}
    return `<div class="ux-banner ${k==='info'||k==='unk'?'':k}" data-ux="merge-verdict"><div class="hd">${chip(k,esc(SHORT[k]))}<b class="ux-vt">${esc(t)}</b></div>`+
      (also.length?`<div class="row" data-ux="also"><b>${T('Also','Ngoài ra')}</b><span>${also.map(r=>esc(r.s)).join(' · ')}</span></div>`:'')+
      (hist?`<div class="row" data-ux="gates-history"><b>${T('CI gates','CI gate')}</b><span>${esc(line)} ${gh}</span></div>`:
      `<div class="row"><b>${T('Check first','Kiểm tra trước')}</b><span>${esc(first)} <button type="button" class="rd-btn sm" data-ux-pv="${view}">${T('Risk','Rủi ro')} · ${esc(T(...((PI.views||[])[view-1]||['',''])))} →</button></span></div>`+
      (mpBy||g.smoke||head?`<div class="row"><b>${T('Checks on','Check trên')}</b><span data-ux="req-checks">${head?`${T('head commit','commit head')} <code class="obsraw">${esc(head)}</code>`:''}${mpBy||g.smoke?` · ${ckChip('k3-multiprocess-smoke',smoke)} <span class="m">${T('smoke: not required yet','smoke: chưa bắt buộc')}</span>`:''}</span></div>`:''))+
      `<div class="row"><b>${T('Owners','Người sở hữu')}</b><span>${(p.own||[]).length?p.own.map(o=>`<span class="obsraw">${esc(o)}</span>`).join(', ')+` <span class="m">CODEOWNERS</span>`:`<span class="m">${T('no CODEOWNERS rule for these files','không có luật CODEOWNERS cho các file này')}</span>`}</span></div>`+
      `<div class="row"><b>${T('Data age','Tuổi dữ liệu')}</b><span>${ageChip(T('PR snapshot','snapshot PR'),snapH)} ${ageChip(T('patches','patch'),ageH(PI.data.patches_at))} ${ageChip(T('overlap','chồng lấn'),ovH,24)}</span></div></div>`;}
  addEventListener('pirender',e=>{const d=e.detail||{},dr=document.getElementById('piDrawer');if(!d.key||!dr)return;
    const bar=dr.querySelector('.pi-bar');if(bar&&!bar.querySelector('[data-ux="copy-link"]')){const b=document.createElement('button');b.type='button';b.className='pi-btn';b.dataset.ux='copy-link';b.textContent=T('Copy link','Sao chép liên kết');bar.appendChild(b);}
    if(d.key.startsWith('pr:')&&d.dir==='fwd'){const n=d.key.slice(3),st=dr.querySelector('[data-pi-slot="standing"]');if(st)st.innerHTML=mergeVerdict(n,'standing');
      const slot=dr.querySelector('[data-pi-slot="verdict"]'),body=dr.querySelector('#piBody');
      if(!dr.querySelector('[data-ux="merge-verdict"]')&&!dr.querySelector('.pi-absent')){if(slot)slot.innerHTML=mergeVerdict(n);else if(body)body.insertAdjacentHTML('afterbegin',mergeVerdict(n));}}});
  // ---------------------------------------------------------------- search / jump box
  let IDX=null;
  function index(){if(IDX)return IDX;const D=window.PI?PI.data:{prs:{},F:{},areas:{}},E=(window.ENT&&ENT.data&&ENT.data.nodes)||{},KB=(window.PIKB&&PIKB.docs)||{};IDX=[];
    Object.entries(D.prs).forEach(([n,p])=>IDX.push({k:'pr',key:'pr:'+n,l:'#'+n+' '+(p.t||''),s:p.st||'',n}));
    Object.entries(D.F||{}).forEach(([f,x])=>IDX.push({k:'feature',key:'F:'+f,l:f+' '+(x.name||''),s:T('area guide','hướng dẫn area'),f}));
    Object.entries(KB).forEach(([id,d])=>IDX.push({k:id.startsWith('frs')?'frs':'rfc',key:'doc:'+id,l:id+' '+(d.title||''),s:'v'+d.v+(d.proposals.length?' · '+d.proposals.length+' ⚑':'')}));
    Object.entries(D.areas||{}).forEach(([a,x])=>IDX.push({k:'area',key:'feature:'+a,l:a+' '+(x.t||''),s:(x.F||[]).join(' ')}));
    Object.values(E).forEach(nd=>{if(nd.kind==='ci')IDX.push({k:'gate',key:'ci:'+nd.id,l:nd.id+' '+(nd.title||''),s:nd.required?T('required','bắt buộc'):''});
      if(nd.kind==='release')IDX.push({k:'release',key:'release:'+nd.id,l:nd.id,s:nd.at||''});});
    (((window.RESEARCH&&RESEARCH.data)||{}).reports||[]).forEach(r=>IDX.push({k:'research',key:'rs:'+r.id,l:r.title+(r.pr?' #'+r.pr.number:''),s:r.context}));
    // expert review U7: tabs (with the words people use) and section headings are searchable too
    Object.entries(TABWORDS).forEach(([vt,w])=>IDX.push({k:'tab',key:'tab:'+vt,l:T(w[0],w[1])+' · '+w[2],s:'#'+vt}));
    const seen=new Set();document.querySelectorAll('section[data-view][data-tab]').forEach((sx,i)=>{const h=sx.querySelector('h2,h3');if(!h)return;const l=h.textContent.replace(/\s+/g,' ').trim();if(!l||seen.has(l))return;seen.add(l);
      if(!sx.id)sx.id='uxSec'+i;IDX.push({k:'section',key:'sec:'+sx.dataset.view+'/'+sx.dataset.tab+'/'+sx.id,l:l.slice(0,90),s:'#'+sx.dataset.view+'/'+sx.dataset.tab});});
    return IDX;}
  const TABWORDS={'obs/today':['Now · Release Desk','Bây giờ · Release Desk','today decision banner go no-go'],'obs/hist':['History','Lịch sử','since yesterday trend'],
    'obs/release':['Releases & trace','Bản phát hành & trace','registry publish tracer'],'obs/coming':['Next release','Bản phát hành tiếp theo','release cockpit runbook phase'],
    'obs/cost':['CI cost','Chi phí CI','cpu gpu job-min'],'obs/overlap':['Rebase risk','Rủi ro rebase','rebase now merge safety overlap queue full'],'obs/research':['Research intake','Tiếp nhận nghiên cứu','research reports'],
    'gates/guide':['Guide & gates','Hướng dẫn & gate','onboarding mental model'],'gates/tiers':['Tiers & impact','Tầng & tác động','tiers'],'cpu/overview':['CPU tests','Test CPU','overview'],
    'cpu/tiers':['CPU coverage & explorer','Độ phủ & explorer CPU','coverage explorer'],'cpu/cost':['CPU cost & findings','Chi phí & phát hiện CPU','findings'],'gpu/overview':['GPU overview','Tổng quan GPU','findings'],
    'gpu/tiers':['GPU workloads & cost','Workload & chi phí GPU','tiers cost'],'gpu/explore':['GPU mindmap','Sơ đồ tư duy GPU','mindmap explorer'],'r1130/baseline':['Report 1130 · baseline','Báo cáo 1130 · baseline','gpu cpu'],
    'r1130/green':['Report 1130 · time to green','Báo cáo 1130 · thời gian tới xanh','time to green merges'],'r1130/retry':['Report 1130 · retry','Báo cáo 1130 · chạy lại','retry waste'],
    'r1130/prs':['Report 1130 · PRs','Báo cáo 1130 · PR','per pr cost'],'r1130/track':['Report 1130 · track','Báo cáo 1130 · theo dõi','24 h now'],'r1130/quality':['Report 1130 · data quality','Báo cáo 1130 · chất lượng dữ liệu','inputs']};
  function search(q){q=q.trim().toLowerCase().replace(/^#/,'');if(!q)return [];const I=index();
    const fm=q.match(/^f(\d{1,2})$/);const fid=fm?'F'+fm[1].padStart(2,'0'):null;
    if(fid){const docs=Object.entries(PI.data.areas).filter(([a,x])=>(x.F||[]).includes(fid)).map(([a])=>I.find(e=>e.key==='doc:frs:'+a)).filter(Boolean);
      const f=I.find(e=>e.key==='F:'+fid);return [...docs,...(f?[f]:[])];}
    const exact=I.filter(e=>e.k==='pr'&&e.n===q);const sw=I.filter(e=>!exact.includes(e)&&e.l.toLowerCase().startsWith(q));
    const has=I.filter(e=>!exact.includes(e)&&!sw.includes(e)&&e.l.toLowerCase().includes(q));
    return [...exact,...sw,...has].slice(0,14);}
  function act(e){if(!e)return;const k=e.key;closeRes();
    if(k.startsWith('pr:')||k.startsWith('doc:'))return piOpen(k);
    if(k.startsWith('F:')){const r=search(k.slice(2));if(r[0]&&r[0].key.startsWith('doc:'))return piOpen(r[0].key);return;}
    if(k.startsWith('tab:')){const [v,t]=k.slice(4).split('/');return vizNav.show(v,t);}
    if(k.startsWith('sec:')){const [v,t,id]=k.slice(4).split('/');vizNav.show(v,t);return setTimeout(()=>{const x=document.getElementById(id);if(x){x.scrollIntoView({block:'start'});const h=x.querySelector('h2,h3');if(h){h.tabIndex=-1;h.focus({preventScroll:true});}}},60);}
    if(k.startsWith('rs:')){vizNav.show('obs','research');setTimeout(()=>{const c=document.getElementById('rs-'+k.slice(3));if(c){c.classList.add('focus');c.scrollIntoView({block:'center'});}},60);return;}
    if(window.openEntity)openEntity(k);}
  let res=[],sel=0,box,inp;
  function drawRes(){box.innerHTML=res.length?res.map((e,i)=>`<button type="button" role="option" id="uxOpt${i}" tabindex="-1" data-kind="${e.k}" data-i="${i}" aria-selected="${i===sel}"><span class="k">${esc(e.k)}</span><span class="obsraw">${esc(e.l.slice(0,90))}</span><span class="s obsraw">${esc(e.s||'')}</span></button>`).join(''):
    `<div class="ux-empty">${T('No match. Try a PR number, F05, a gate (k3-unit-tests), a tag (v0.5.8) or a code area (smcore).','Không khớp. Thử số PR, F05, một gate (k3-unit-tests), một tag (v0.5.8) hoặc code area (smcore).')}</div>`;box.classList.add('on');inp.setAttribute('aria-expanded','true');
    if(res.length)inp.setAttribute('aria-activedescendant','uxOpt'+sel);else inp.removeAttribute('aria-activedescendant');
    const lv=document.getElementById('uxLive');if(lv)lv.textContent=inp.value.trim()?(res.length?T(`${res.length} results`,`${res.length} kết quả`):T('No match','Không khớp')):'';}
  function closeRes(){if(box){box.classList.remove('on');inp.setAttribute('aria-expanded','false');inp.removeAttribute('aria-activedescendant');}}
  function drawPill(){const row=document.querySelector('.vnav .row');if(!row)return;let a=document.getElementById('uxPill');
    if(!a){a=document.createElement('a');a.id='uxPill';a.className='ux-pill';a.href='#obs/today';a.dataset.ux='pill';row.appendChild(a);}
    const v=verdict(),top=(O.blockers||[])[0],old=staleSrc().length;
    a.className='ux-pill '+v.k;a.innerHTML=`${chip(v.k,esc(v.c))} <span class="t">${esc(v.t)}</span>`;   // round 3: same state ladder as the banner; data age lives in the header
    a.title=v.t+(top?' · '+top.title:'');a.setAttribute('aria-label',T('Release decision: ','Quyết định release: ')+v.t);}
  function mountSearch(){const row=document.querySelector('.vnav .row');if(!row||document.getElementById('uxSearch'))return;
    const w=document.createElement('div');w.className='ux-search';w.innerHTML=`<input id="uxSearch" data-ux="search" type="search" autocomplete="off" role="combobox" aria-expanded="false" aria-controls="uxRes" aria-label="${T('Go to a PR, feature, gate, release, tab or section','Đi tới PR, tính năng, gate, bản phát hành, tab hoặc mục')}" placeholder="${T('Search PR #, tag, check…','Tìm PR #, tag, check…')}"><span id="uxLive" class="ux-sr" role="status" aria-live="polite"></span><kbd>/</kbd><div class="ux-res" id="uxRes" role="listbox" data-ux="search-results"></div>`;
    const sp=row.querySelector('.sp');(sp||row.lastChild).before(w);inp=w.querySelector('input');box=w.querySelector('.ux-res');
    inp.addEventListener('input',()=>{res=search(inp.value);sel=0;drawRes();});
    inp.addEventListener('keydown',e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();sel=Math.max(0,Math.min(res.length-1,sel+(e.key==='ArrowDown'?1:-1)));drawRes();}
      else if(e.key==='Enter'){e.preventDefault();act(res[sel]);inp.blur();}else if(e.key==='Escape'){closeRes();inp.blur();}});
    box.addEventListener('mousedown',e=>{const b=e.target.closest('[data-i]');if(b){e.preventDefault();act(res[+b.dataset.i]);}});
    inp.addEventListener('blur',()=>setTimeout(closeRes,150));}
  // ---------------------------------------------------------------- keyboard shortcuts on / off (expert review U3, WCAG 2.1.4)
  let keysOff=false;try{keysOff=localStorage.getItem('uxKeys')==='off';}catch(e){}
  // round 2 E2: while a modal is open, the page-level view / language / search keys must not change the page behind it
  // (the drawer's own keys such as j / k and 1-5 still work)
  addEventListener('keydown',e=>{const behind=typeof MODAL!=='undefined'&&MODAL.el&&/^[mtgecuorlbs\/]$/i.test(e.key);if(!(keysOff||behind)||e.ctrlKey||e.metaKey||e.altKey||e.key.length!==1)return;const t=e.target;if(t&&t.closest&&t.closest('input,textarea,select,[contenteditable]'))return;e.stopImmediatePropagation();},true);
  function mountKeys(){const row=document.querySelector('.vnav .row');if(!row||document.getElementById('uxKeys'))return;const b=document.createElement('button');b.type='button';b.id='uxKeys';b.className='ux-btn ux-keys';
    const draw=()=>{b.setAttribute('aria-pressed',String(!keysOff));b.textContent=keysOff?T('Shortcuts off','Phím tắt: tắt'):T('Shortcuts on','Phím tắt: bật');b.title=T('Single-key shortcuts: / search, j / k, O T U E, L. Turn off if they get in the way (speech input).','Phím tắt một phím: / tìm, j / k, O T U E, L. Tắt nếu bị vướng (nhập bằng giọng nói).');};
    b.addEventListener('click',()=>{keysOff=!keysOff;try{localStorage.setItem('uxKeys',keysOff?'off':'on');}catch(e){}draw();});draw();
    const s=document.querySelector('.ux-search');(s||row.lastChild).after(b);}
  // ---------------------------------------------------------------- keyboard: / search, j / k lists, Esc overlays
  const LISTS='#piDrawer.on .pi-items>li,#piDrawer.on .pi-check li,.ux-list>li,section[data-view]:not(.vhide) .tdy-row:not(.hd),section[data-view]:not(.vhide) .rs-card,section[data-view]:not(.vhide) tbody tr';
  document.addEventListener('keydown',e=>{const t=e.target;if(e.ctrlKey||e.metaKey||e.altKey)return;
    if(t&&t.closest&&t.closest('input,textarea,select,[contenteditable]'))return;
    if(e.key==='/'){e.preventDefault();const s=document.getElementById('uxSearch');if(s){s.focus();s.select();}return;}
    if(e.key==='j'||e.key==='k'){const dr=document.getElementById('piDrawer');const scope=dr&&dr.classList.contains('on')?'#piDrawer.on ':'';
      const L=[...document.querySelectorAll(LISTS)].filter(x=>(scope?x.closest('#piDrawer'):!x.closest('#piDrawer'))&&x.getBoundingClientRect().height>0);if(!L.length)return;
      const i=L.indexOf(document.activeElement);const n=L[Math.max(0,Math.min(L.length-1,i<0?0:i+(e.key==='j'?1:-1)))];
      document.querySelectorAll('.ux-kf').forEach(x=>x.classList.remove('ux-kf'));if(!n.hasAttribute('tabindex'))n.tabIndex=-1;n.classList.add('ux-kf');n.focus({preventScroll:true});n.scrollIntoView({block:'nearest'});e.preventDefault();}
    if(e.key==='Escape'){closeOverlays();}});
  // ---------------------------------------------------------------- print / share view (#decision) and showcase (#ux)
  function printView(){const v=verdict(),B=O.blockers||[];
    return `<div class="in"><div class="bar"><h1>${T('Release decision','Quyết định release')} · ${raw(O.line||'')}</h1><button type="button" class="ux-btn pri" onclick="print()">${T('Print','In')}</button><button type="button" class="ux-btn" data-ux-copylink="#decision">${T('Copy link','Chép liên kết')}</button><a class="ux-btn" href="#obs/today">${T('Close','Đóng')}</a></div>`+
      banner().replace('data-ux="banner"','data-ux="print-banner"').replace('<details class="ux-det"','<details class="ux-det" open').replace(/ data-ux="(verdict|top-blocker|find-cause)"/g,'')+
      // review 3 (finding 4): a Gating yes/no column (gating rows first), no empty section, data build time beside the print time
      (B.length?`<table class="ux-t2c"><thead><tr><th>${T('Blocker','Blocker')}</th><th>${T('Kind','Loại')}</th><th>${T('Gating','Có chặn')}</th><th>${T('Data','Dữ liệu')}</th><th>${T('Evidence','Bằng chứng')}</th></tr></thead><tbody>${B.slice().sort((a,b)=>(a.gating===false)-(b.gating===false)).map(b=>`<tr><td data-l="${T('Blocker','Blocker')}">${esc(T(b.title,b.title_vi||b.title))}</td><td data-l="${T('Kind','Loại')}">${esc(T(...(KINDN[b.kind]||[b.kind,b.kind])))}</td><td data-l="${T('Gating','Có chặn')}">${b.gating===false?T('No','Không')+' – '+polChip(b):b.stale?T('re-check','cần kiểm lại'):'<b>'+T('yes','có')+'</b>'}</td><td data-l="${T('Data','Dữ liệu')}">${ageChip(b.src||'',srcAge(b.src))}</td><td data-l="${T('Evidence','Bằng chứng')}">${b.evidence?`<a class="ux-ev" href="${esc(b.evidence)}" target="_blank" rel="noopener">${T('open','mở')} ↗</a>`:'—'}</td></tr>`).join('')}</tbody></table>`:'')+
      ((O.decisions||[]).filter(d=>(d.status||'open')==='open').length?`<table class="ux-t2c"><thead><tr><th>${T('Open decision','Quyết định còn mở')}</th><th>${T('Question','Câu hỏi')}</th></tr></thead><tbody>${(O.decisions||[]).filter(d=>(d.status||'open')==='open').map(d=>`<tr><td data-l="ID">${esc(d.code||d.id)}</td><td data-l="${T('Question','Câu hỏi')}" class="obsraw">${esc(d.question||d.text||(d.cols||[])[0]||'')}</td></tr>`).join('')}</tbody></table>`:'')+
      `<p class="pi-why">${T('Printed','In lúc')} ${esc(new Date().toISOString().slice(0,16).replace('T',' '))} UTC · ${T('data built','dữ liệu dựng lúc')} ${esc(String(DESK.made||TODAY.made||'?').slice(0,16).replace('T',' '))}${DESK.made||TODAY.made?' UTC':''} · ${T('every row shows its data age; older than 48 h = stale.','mỗi dòng ghi tuổi dữ liệu; cũ hơn 48 giờ = stale.')}</p></div>`;}
  // round 4: the showcase is generated from the live tokens (TOKENS + RD:V2), so it can never document a stale scale
  function gallery(){const sz=v=>`<span class="ux-tk">--${v}</span>`;
    const TYPE=[['fs-display','28',T('KPI value, verdict','giá trị KPI, kết luận')],['fs-title','20',T('page title','tiêu đề trang')],['fs-heading','16',T('section heading','tiêu đề mục')],['fs-body','14',T('body text','nội dung')],['fs-body-sm','13',T('tables, controls','bảng, điều khiển')],['fs-label','12',T('labels, chips, meta','nhãn, chip, meta')]];
    const COL=['bg','surface-1','surface-2','border','border-strong','text-1','text-2','text-3','accent','ok','warn','bad','info','neutral'];
    return `<h4>${T('Type scale (Fira Sans; Fira Code only for ids, SHAs, paths and logs)','Thang chữ (Fira Sans; Fira Code chỉ cho id, SHA, đường dẫn và log)')}</h4>`+
      `<table class="rd-table ux-type"><tbody>${TYPE.map(([v,px,use])=>`<tr><td style="font-size:var(--${v});line-height:1.25;font-weight:${v==='fs-display'||v==='fs-title'||v==='fs-heading'?600:400}">Aa ${px}</td><td>${sz(v)}<span class="sub">${use}</span></td></tr>`).join('')}<tr><td style="font:var(--fs-code)/1.25 var(--mono)">a1b2c3d</td><td>${sz('fs-code')}<span class="sub">${T('code only','chỉ cho code')}</span></td></tr></tbody></table>`+
      `<h4>${T('Colour tokens (colour only for state; indigo = the one accent)','Token màu (màu chỉ cho trạng thái; indigo = accent duy nhất)')}</h4><div class="ux-swatch">${COL.map(v=>`<span style="background:var(--${v})" title="--${v}"></span>`).join('')}</div>`+
      `<div class="ux-scale">${[4,8,12,16,24,32].map(s=>`<i style="height:${s}px" title="${s}px"></i>`).join('')} <span class="pi-why">${T('spacing','khoảng cách')} 4 · 8 · 12 · 16 · 24 · 32 px</span></div>`+
      `<h4>${T('Status chip (.rd-chip): a state','Chip trạng thái (.rd-chip): một trạng thái')}</h4><div class="ux-row"><span class="rd-chip pass">${T('Passed','Đạt')}</span><span class="rd-chip attn">${T('Check','Cần xem')}</span><span class="rd-chip fail">${T('Failed','Lỗi')}</span><span class="rd-chip run">${T('Running','Đang chạy')}</span><span class="rd-chip stale">${T('9 d old','cũ 9 ngày')}</span><span class="rd-chip unk">${T('Unknown','Chưa biết')}</span><span class="rd-chip">${T('Advisory','Tham khảo')}</span></div>`+
      `<h4>${T('Category tag (.rd-tag) · action (.rd-act)','Tag phân loại (.rd-tag) · hành động (.rd-act)')}</h4><div class="ux-row"><span class="rd-tag">${T('Policy','Chính sách')}</span><span class="rd-tag">${T('Cost','Chi phí')}</span><span class="rd-tag">${T('Bug','Bug')}</span><span class="rd-tag mono">L1G</span><span class="rd-tag mono plan">L2</span><span class="rd-act" data-p="0"><i class="p"></i>${T('Fix','Sửa')}</span><span class="rd-act" data-p="1"><i class="p"></i>${T('Rebase first','Rebase trước')}</span><span class="rd-act" data-p="2"><i class="p"></i>${T('Merge','Merge')}</span></div>`+
      `<h4>${T('Buttons · segmented control · link','Nút · segmented control · liên kết')}</h4><div class="ux-row"><button type="button" class="rd-btn">${T('Copy command','Chép lệnh')}</button><button type="button" class="rd-btn sm">${T('Copy command','Chép lệnh')}</button><button type="button" class="rd-btn ghost">${T('Close','Đóng')}</button><span class="rd-seg"><button type="button" aria-pressed="true">CPU</button><button type="button" aria-pressed="false">GPU</button></span><a href="#ux">${T('Evidence','Bằng chứng')} ↗</a></div>`+
      `<h4>${T('KPI strip (.rd-kpis)','Dải KPI (.rd-kpis)')}</h4><div class="rd-kpis"><div class="rd-kpi"><span class="l label-caps">${T('GPU-h / 30 d','GPU-giờ / 30 ngày')}</span><span class="v">3,133</span><span class="d">${T('PR builds · P1','build PR · P1')}</span></div><div class="rd-kpi"><span class="l label-caps">${T('Build p50','Build p50')}</span><span class="v">87<span class="unit">min</span></span><span class="d">p90 286 min</span></div></div>`+
      `<h4>${T('Table (.rd-table; .rd-list on phones)','Bảng (.rd-table; .rd-list trên điện thoại)')}</h4><table class="rd-table rd-list"><thead><tr><th>PR</th><th>${T('Gate','Gate')}</th><th>${T('State','Trạng thái')}</th></tr></thead><tbody><tr><td><span class="code">#5673</span></td><td class="wide">k3-multiprocess-test</td><td><span class="rd-chip attn">${T('Waiting for full','Chờ full')}</span></td></tr><tr><td><span class="code">#6098</span></td><td class="wide">k3-unit-tests</td><td><span class="rd-chip pass">${T('Passed','Đạt')}</span></td></tr></tbody></table>`+
      `<h4>${T('Panel · empty state','Panel · trạng thái trống')}</h4><div class="rd-panel"><div class="hd"><h3>${T('Blockers','Blocker')}</h3><span class="meta">${T('0 blocking','0 đang chặn')}</span></div><div class="bd"><div class="rd-empty"><span>${T('Nothing to decide now.','Hiện không có gì để quyết.')}</span></div></div></div>`;}
  function showcase(){return `<div class="in" id="uxShowIn"><div class="bar"><h1>${T('Design system','Design system')}</h1><a class="ux-btn" href="#obs/today">${T('Close','Đóng')}</a></div>`+
    `<p class="pi-why">${T('Tokens live in TOKENS (:root); components use the rd- prefix (RD:V2). Each frame sets its own tokens; the phone frame is 390 px wide and uses container queries, so the components switch to their phone layout inside it.','Token nằm trong TOKENS (:root); component dùng tiền tố rd- (RD:V2). Mỗi khung tự đặt token; khung điện thoại rộng 390 px và dùng container query, nên component chuyển sang bố cục điện thoại bên trong.')}</p>`+
    `<div class="ux-frames"><div class="ux-frame ux-th-light" data-frame="light"><h3>${T('Light','Sáng')}</h3>${gallery()}</div><div class="ux-frame ux-th-dark" data-frame="dark"><h3>${T('Dark','Tối')}</h3>${gallery()}</div><div class="ux-frame m ux-th-light" data-frame="mobile"><h3>${T('Phone · 390 px','Điện thoại · 390 px')}</h3>${gallery()}</div></div></div>`;}
  // expert review U4 / U5: one modal helper for the PR drawer and the overlays
  const MODAL={el:null,back:null,inerted:[]};
  function modalOn(el){if(MODAL.el===el)return;modalOff(false);MODAL.el=el;const a=document.activeElement;MODAL.back=a&&a!==document.body?a:MODAL.back;
    el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');const h=el.querySelector('h1,h2,#piTitle');if(h){if(!h.id)h.id=el.id+'Title';el.setAttribute('aria-labelledby',h.id);}
    let n=el;while(n&&n!==document.body){const par=n.parentElement;if(!par)break;[...par.children].forEach(c=>{if(c!==n&&!c.inert&&c.tagName!=='SCRIPT'&&c.tagName!=='STYLE'&&!(window.WSTACK&&WSTACK.has(c))){c.inert=true;MODAL.inerted.push(c);}});n=par;}}
  function modalOff(ret=true){MODAL.inerted.forEach(c=>c.inert=false);MODAL.inerted=[];const back=MODAL.back;MODAL.el=null;
    if(ret&&back&&document.contains(back)&&back.focus){back.focus({preventScroll:true});}MODAL.back=null;}
  document.addEventListener('keydown',e=>{if(e.key!=='Tab'||!MODAL.el)return;const F=[...MODAL.el.querySelectorAll('a[href],button:not([disabled]),input,select,textarea,summary,[tabindex]:not([tabindex="-1"])')].filter(x=>x.getClientRects().length);
    if(!F.length)return;const i=F.indexOf(document.activeElement);if(e.shiftKey&&(i<=0)){e.preventDefault();F[F.length-1].focus();}else if(!e.shiftKey&&(i===F.length-1||i<0)){e.preventDefault();F[0].focus();}});
  addEventListener('piopen',()=>{const d=document.getElementById('piDrawer');if(d)setTimeout(()=>modalOn(d),0);});
  addEventListener('piclose',()=>{if(MODAL.el&&MODAL.el.id==='piDrawer')modalOff(true);});
  const WS=window.WSTACK||(window.WSTACK=(function(){const S=[];const z=()=>S.forEach((x,i)=>{x.el.style.zIndex=String(80+i);});const drop=el=>{const i=S.findIndex(x=>x.el===el);if(i>=0)S.splice(i,1);};const live=()=>{for(let i=S.length-1;i>=0;i--){if(S[i].el.isConnected&&S[i].on())return S[i];S.splice(i,1);}return null;};addEventListener('keydown',e=>{if(e.key!=='Escape'||e.defaultPrevented)return;const t=e.target;if(t&&t.closest&&t.closest('input,textarea,select'))return;const top=live();if(!top)return;e.preventDefault();e.stopImmediatePropagation();top.close();},true);return{push(el,close,on){drop(el);S.push({el,close,on:on||(()=>el.classList.contains('on'))});el.inert=false;z();},pop(el){drop(el);el.style.zIndex='';z();},top(){const t=live();return t&&t.el;},has(el){return S.some(x=>x.el===el);}};})());
  function overlay(id,html){let o=document.getElementById(id);if(!o){o=document.createElement('div');o.id=id;o.className='ux-ov';o.setAttribute('role','dialog');o.setAttribute('aria-modal','true');(document.getElementById('root')||document.body).appendChild(o);}
    const a=document.activeElement;o.innerHTML=html;o.hidden=false;WS.push(o,closeOverlays,()=>!o.hidden);modalOn(o);if(a&&a!==document.body)MODAL.back=a;const f=o.querySelector('a,button');if(f)f.focus({preventScroll:true});}
  function closeOverlays(){['uxPrint','uxShow','uxDocs'].forEach(id=>{const o=document.getElementById(id);if(o&&!o.hidden){o.hidden=true;WS.pop(o);if(MODAL.el===o)modalOff(true);if(/^#(decision|ux|docs)$/.test(location.hash))history.replaceState(null,'','#obs/today');}});}
  function route(){const h=location.hash;if(h==='#decision')overlay('uxPrint',printView());else if(h==='#ux')overlay('uxShow',showcase());else if(h==='#docs')overlay('uxDocs',docsList());else closeOverlays();}
  addEventListener('hashchange',route);
  const prAlias=()=>{const m=location.hash.match(/^#pr[:\/](\d+)$/);if(m)location.replace('#e/pr/'+m[1]);};prAlias();addEventListener('hashchange',prAlias);
  // ---------------------------------------------------------------- clicks
  document.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('#uxDocs [data-pi]')){const o=document.getElementById('uxDocs');if(o)o.hidden=true;}
    const pv=e.target.closest&&e.target.closest('[data-ux-pv]');if(pv){const b=document.querySelector(`#piDrawer [data-pi-v="${pv.dataset.uxPv}"]`);if(b)b.click();return;}
    const c=e.target.closest&&e.target.closest('[data-ux-copy],[data-ux-copylink],[data-ux="copy-link"],[data-ux-jump],[data-ux-goto]');if(!c)return;
    if(c.dataset.uxCopy!=null){e.preventDefault();return copy(c.dataset.uxCopy,c);}
    if(c.dataset.uxCopylink!=null){e.preventDefault();return copy(linkTo(c.dataset.uxCopylink),c);}
    if(c.dataset.ux==='copy-link'){e.preventDefault();return copy(location.href,c);}
    if(c.dataset.uxJump){e.preventDefault();const t=document.getElementById(c.dataset.uxJump);if(t&&t.classList.contains('ux-folded'))setFold(t,true);if(t)t.scrollIntoView({block:'start'});return;}
    if(c.dataset.uxGoto){e.preventDefault();const [v,t]=c.dataset.uxGoto.split('/');vizNav.show(v,t);const s=c.dataset.uxScroll;if(s)setTimeout(()=>{const x=document.getElementById(s);if(x)x.scrollIntoView({block:'start'});},60);}});
  // ---------------------------------------------------------------- error state: a failed renderer says so instead of leaving a hole
  addEventListener('error',ev=>{let t=document.getElementById('uxErr');if(!t){t=document.createElement('div');t.id='uxErr';t.className='ux-toast';(document.getElementById('root')||document.body).appendChild(t);}
    t.innerHTML=`<div class="ux-err" role="alert"><b>${T('Error','Lỗi')}:</b> ${T('a part of the page failed to draw','một phần trang không vẽ được')} (<span class="obsraw">${esc(String(ev.message||'').slice(0,120))}</span>). ${T('The data is unchanged; reload the page.','Dữ liệu không đổi; hãy tải lại trang.')} <button type="button" class="ux-btn" onclick="this.closest('.ux-toast').remove()">${T('Dismiss','Ẩn')}</button></div>`;});
  // sections added here are not in the nav's list: show them with their tab (same rule as the nav: members of the merged tab)
  function syncVis(){const st=window.vizNav&&vizNav.state;if(!st)return;const all=document.body.dataset.all==='1';
    {const pl=document.getElementById('uxPill');if(pl)pl.hidden=st.v==='obs'&&st.t==='today';}
    document.querySelectorAll('.ux-sec').forEach(x=>{
      const hwOk=!(st.v==='obs'&&st.t==='cost'&&/^opt_(cpu|gpu)$/.test(x.dataset.tab||''))||x.dataset.tab===(st.hw==='gpu'?'opt_gpu':'opt_cpu');   // CI cost: the CPU / GPU switch
      const on=all||(x.dataset.view===st.v&&hwOk&&(vizNav.members?vizNav.members(st.v,st.t):[st.t]).includes(x.dataset.tab));x.classList.toggle('vhide',!on);});}
  addEventListener('viewchange',syncVis);
  // contrast guard: text on a coloured fill gets black or white, whichever has the higher contrast on the real fill
  const cv=document.createElement('canvas');cv.width=cv.height=1;const cx=cv.getContext('2d',{willReadFrequently:true});
  const rgb=c=>{cx.clearRect(0,0,1,1);cx.fillStyle='#000';cx.fillStyle=c;cx.fillRect(0,0,1,1);const d=cx.getImageData(0,0,1,1).data;return [d[0],d[1],d[2],d[3]/255];};
  const lum=c=>{const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4);};return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2]);};
  const AC='[style*="background:var(--series"],[style*="background: var(--series"],#ovl>div,#hm td[style],.div,.seg2,.tr-btn.pri,.step-num,.tierchip,.seg .ic,.n,.badge';
  function autoContrast(){document.querySelectorAll(AC).forEach(el=>{const b=rgb(getComputedStyle(el).backgroundColor);if(b[3]<.6)return;const L=lum(b);
    el.style.setProperty('color',(L+.05)/.05>=1.05/(L+.05)?'#111':'#fff','important');});}
  let acT=0;const acSoon=()=>{clearTimeout(acT);acT=setTimeout(autoContrast,60);};
  addEventListener('viewchange',acSoon);addEventListener('langchange',acSoon);addEventListener('piopen',acSoon);
  new MutationObserver(acSoon).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  // Report 1130: inputs the report expects but the local folder lacks -> counts that depend on them are unknown, not 0
  const R11_NEED=['raw/builds_30d.json','raw/builds_k3-unit-tests_30d.json','raw/gh_checks_30d.json','raw/gh_run_jobs_30d.jsonl','raw/fail_signatures.json'];
  function drawR11Gap(){const R=J('r11Data');const have=((R.quality||{}).inputs||[]).map(i=>String(i.path).replace(/^outputs\/[^/]+\//,''));const miss=R11_NEED.filter(x=>!have.includes(x));
    if(!miss.length)return;['baseline','prs','repro','quality'].forEach((t,ti)=>{const first=document.querySelector(`section[data-view="r1130"][data-tab="${t}"]`);if(!first)return;
      let s=document.getElementById('uxGap-'+t);if(!s){s=document.createElement('div');s.id='uxGap-'+t;s.style.marginBottom='10px';first.prepend(s);}   // inside the tab's own section: section lists stay as they are
      if(ti>0){s.innerHTML=`<div class="ux-stalebox" data-ux="data-gap">${chip('unk',T('data gap','thiếu dữ liệu'))} ${T(`${miss.length} input files are missing: build counts are unknown, not zero.`,`Thiếu ${miss.length} file đầu vào: số build là chưa biết, không phải 0.`)} <a href="#r1130/baseline" class="ux-ev">${T('details','chi tiết')}</a></div>`;return;}
      s.innerHTML=`<div class="ux-stalebox" data-ux="data-gap">${chip('unk',T('data gap','thiếu dữ liệu'))} ${T(`This report expects ${miss.length} input file(s) that are not in the local folder:`,`Báo cáo này cần ${miss.length} file đầu vào không có trong thư mục local:`)} ${miss.map(m=>`<code class="obsraw">${esc(m)}</code>`).join(' ')}. ${T('Counts that come from them (Buildkite builds, check runs, run jobs) are unknown, not zero. Copy the raw files from the build PC or re-run the ETL window export.','Các số lấy từ chúng (build Buildkite, check run, run job) là chưa biết, không phải 0. Chép file raw từ máy build hoặc chạy lại ETL window export.')}</div>`;});}
  // decision first on the analysis tabs: the question the tab answers, the answer in one line, what to do next, the data window
  addEventListener('r11range',()=>{try{tabQ();}catch(_){}});
  function tabQ(){const R=J('r11Data'),X_=window.R11X||null,G=X_?X_.gpu:(R.gpu||{}),C=X_?X_.cpu:(R.cpu||{}),W=(R.window||[]),win=W.length?`${W[0]} → ${W[1]}`:'?',rwin=X_?X_.W:win,rdays=X_?X_.days:R.days,PRS_=X_?X_.prs:(R.prs||[]);
    const req=(window.PI&&PI.data.req)||[];const fmtN=x=>x==null?'?':Number(x).toLocaleString('en-US');
    const TT=((R.ttg||{}).all)||{},OM=((R.ttg||{}).open_to_merge)||{},WK=(((R.merges||{}).weeks)||[]).filter(w=>!w.partial).slice(-1)[0]||{},RT=(X_?X_.retry:R.retry)||{};
    const TOPSIG=(((RT.sigs||[])[0]||{}).name?T(...RT.sigs[0].name):'?')+` (${fmtN(((RT.sigs||[])[0]||{}).n)})`;const TOPPR=PRS_.slice().sort((a,b)=>(b[9]||0)-(a[9]||0))[0]||[];
    const Q={
      'gates/guide':[['What must pass before a merge and before a release?','Cần đạt gì trước khi merge và trước khi release?'],[`Merge needs ${req.length} required checks: ${req.join(', ')}.`,`Merge cần ${req.length} check bắt buộc: ${req.join(', ')}.`],['gates/tiers','Which tests a change must run →','Một thay đổi phải chạy test nào →'],'branch protection 2026-11-09'],
      'gates/tiers':[['Which tiers and tests must a given change run?','Một thay đổi phải chạy tầng test và test nào?'],['Pick the change class (row) to see the required tiers; the impact box lists the tests and workloads per code area.','Chọn nhóm thay đổi (hàng) để xem tầng test bắt buộc; ô impact liệt kê test và workload theo code area.'],['cpu/tiers','Find the tests of a file →','Tìm test của một file →'],['tier rules from the P8 simulation, 100 PRs','luật tầng test từ mô phỏng P8, 100 PR']],
      'cpu/overview':[['How big is the CPU unit suite, and which runner runs which test?','Bộ unit test CPU lớn cỡ nào, runner nào chạy test nào?'],['Most tests run on both runners; the GPU-only and GHA-only parts are the risk (see the bar).','Đa số test chạy trên cả hai runner; phần chỉ-GPU và chỉ-GHA là rủi ro (xem thanh).'],['cpu/tiers','Coverage per feature →','Độ phủ theo feature →'],'commit 05d8eb84'],
      'cpu/tiers':[['Which tests cover a feature or a file, and which never run on CPU?','Test nào phủ một feature hay một file, test nào không bao giờ chạy trên CPU?'],['Read the feature matrix row, or type a path in the test explorer (section 8).','Đọc hàng của feature matrix, hoặc gõ đường dẫn vào test explorer (mục 8).'],['cpu/cost','Where CPU time goes →','Thời gian CPU đi đâu →'],'commit 05d8eb84'],
      'cpu/cost':[['Where does CPU CI time go, and what can fail fast?','Thời gian CI CPU đi đâu, cái gì có thể lỗi sớm?'],['Same unit tests take ~24 min on the GPU pod after a 25 min queue; the findings list the cheapest early fails.','Cùng bộ unit test mất ~24 phút trên GPU pod sau 25 phút chờ; phần findings liệt kê cách lỗi sớm rẻ nhất.'],['obs/cost','CI cost of the last 24 h →','Chi phí CI 24 giờ qua →'],['first 30-day CI export (P1)','bản xuất CI 30 ngày đầu (P1)']],
      'gpu/overview':[['Where does one PR build spend GPU time, and what is wrong per layer?','Một build PR tiêu thời gian GPU ở đâu, mỗi layer có vấn đề gì?'],[`Most of a PR build's GPU time is setup and engine start, not tests (section 2). The cards below use the first 30-day window (3,099 GPU-h, 2026-10-05 → 2026-11-04); the GPU · CPU usage view uses ${win} (${fmtN(G.gpu_h)} GPU-h).`,`Phần lớn thời gian GPU của một build PR là setup và khởi động engine, không phải test (mục 2). Các thẻ bên dưới dùng cửa sổ 30 ngày đầu (3,099 GPU-h, 2026-10-05 → 2026-11-04); view Tiêu thụ GPU · CPU dùng ${win} (${fmtN(G.gpu_h)} GPU-h).`],['gpu/tiers','Cost per workload →','Chi phí theo workload →'],win],
      'gpu/tiers':[['Which MP workload costs most, and where should it run?','Workload MP nào tốn nhất, nên chạy ở đâu?'],['Read the GPU-min bars; "new home" says the cheaper place for each workload.','Đọc thanh GPU-min; "new home" nói nơi rẻ hơn cho từng workload.'],['gpu/explore','From a PR to the tests it runs →','Từ PR tới test nó chạy →'],['CI cost export (P1): cost_by_workload.csv','bản xuất chi phí CI (P1): cost_by_workload.csv']],
      'gpu/explore':[['From a change, which tier, test, check and function are involved?','Từ một thay đổi, tầng test, test, check và hàm nào liên quan?'],['Search a path or a class in the mindmap; a PR number is faster in the jump box (/).','Tìm đường dẫn hoặc lớp trong mindmap; với số PR thì dùng ô nhảy (/) nhanh hơn.'],['obs/overlap','Open PRs that must rebase →','PR mở phải rebase →'],'gates.py'],
      'r1130/baseline':[[`What does PR CI cost on GPU in the selected ${rdays} days?`,`CI của PR tốn bao nhiêu GPU trong ${rdays} ngày đã chọn?`],[`${fmtN(G.gpu_h)} GPU-h, ${fmtN(G.gpu_h_day)} GPU-h/day, ${fmtN(G.prs)} PRs.`,`${fmtN(G.gpu_h)} GPU-h, ${fmtN(G.gpu_h_day)} GPU-h/ngày, ${fmtN(G.prs)} PR.`],['r1130/track','Last 24 h vs this baseline →','24 giờ qua so với baseline →'],rwin],
      'r1130/cpu':[['What does PR CI cost on CPU (GitHub Actions) in the baseline?','CI của PR tốn bao nhiêu CPU (GitHub Actions) trong baseline?'],[`${fmtN(C.job_h)} job-h (${fmtN(C.job_h_day)} job-h/day): ${fmtN(C.jobs)} jobs in ${fmtN(C.runs)} runs for ${fmtN(C.prs)} PRs.`,`${fmtN(C.job_h)} job-h (${fmtN(C.job_h_day)} job-h/ngày): ${fmtN(C.jobs)} job trong ${fmtN(C.runs)} lần chạy cho ${fmtN(C.prs)} PR.`],['r1130/green','Time to green →','Thời gian tới xanh →'],rwin],
      'r1130/green':[['How long from push to green, and how many merges per week?','Từ push tới xanh mất bao lâu, mỗi tuần merge bao nhiêu?'],[`Time to green: median ${fmtN(TT.p50)} h, p90 ${fmtN(TT.p90)} h (${fmtN(TT.n)} merged PRs). Open to merge: median ${fmtN(OM.p50)} h, p90 ${fmtN(OM.p90)} h. Last full week: ${fmtN(WK.n)} merges.`,`Tới xanh: trung vị ${fmtN(TT.p50)} h, p90 ${fmtN(TT.p90)} h (${fmtN(TT.n)} PR đã merge). Mở tới merge: trung vị ${fmtN(OM.p50)} h, p90 ${fmtN(OM.p90)} h. Tuần đủ gần nhất: ${fmtN(WK.n)} merge.`],['r1130/retry','What was run again →','Cái gì phải chạy lại →'],win],
      'r1130/retry':[['What had to run again, and what never passes?','Cái gì phải chạy lại, cái gì không bao giờ đạt?'],[`${fmtN(RT.n)} retries cost ${fmtN(RT.gpu_h)} GPU-h (${fmtN(RT.share_gpu)}% of GPU time) and ${fmtN(RT.cpu_h)} job-h; top cause: ${TOPSIG}.`,`${fmtN(RT.n)} lần chạy lại tốn ${fmtN(RT.gpu_h)} GPU-h (${fmtN(RT.share_gpu)}% thời gian GPU) và ${fmtN(RT.cpu_h)} job-h; nguyên nhân hàng đầu: ${TOPSIG}.`],['obs/today','Red dev gates → Find cause','Gate dev đỏ → Tìm nguyên nhân'],rwin],
      'r1130/prs':[['Which PRs and commits cost most CI?','PR và commit nào tốn CI nhất?'],[`${fmtN(PRS_.length)} PRs. Most GPU: #${TOPPR[0]||'?'} (${fmtN(Math.round(TOPPR[9]||0))} GPU-min ≈ ${fmtN(Math.round((TOPPR[9]||0)/60))} GPU-h). Click a PR number for its Inspector.`,`${fmtN(PRS_.length)} PR. Tốn GPU nhất: #${TOPPR[0]||'?'} (${fmtN(Math.round(TOPPR[9]||0))} GPU-min ≈ ${fmtN(Math.round((TOPPR[9]||0)/60))} GPU-h). Bấm số PR để mở Inspector.`],['obs/overlap','Open PRs that must rebase →','PR mở phải rebase →'],rwin],
      'r1130/track':[['Is the last 24 h better or worse than the baseline?','24 giờ qua tốt hơn hay tệ hơn baseline?'],['Each metric: baseline vs last 24 h, with the change; "no data yet" = the 24 h source is missing.','Mỗi metric: baseline so với 24 giờ qua, kèm thay đổi; "no data yet" = thiếu nguồn 24 giờ.'],['obs/cost','CI cost now →','Chi phí CI hiện tại →'],'ops_ci_24h.json'],
      'r1130/repro':[['How do I rebuild these numbers?','Làm sao dựng lại các số này?'],['Run the listed commands on the listed input files (sha shown).','Chạy các lệnh đã liệt kê trên các file đầu vào đã liệt kê (có sha).'],['r1130/quality','Data quality →','Chất lượng dữ liệu →'],win],
      'r1130/quality':[['How well do the sources join, and what is missing?','Các nguồn ghép với nhau tốt tới đâu, còn thiếu gì?'],['Join coverage per source and the entity link health.','Độ phủ ghép theo nguồn và sức khoẻ liên kết entity.'],['r1130/baseline','Back to the baseline →','Về baseline →'],win]};
    Object.entries(Q).forEach(([h,q])=>{const [v,t]=h.split('/');const first=document.querySelector(`section[data-view="${v}"][data-tab="${t}"]`);if(!first)return;
      let d=document.getElementById('uxQ-'+v+'-'+t);if(!d){d=document.createElement('div');d.id='uxQ-'+v+'-'+t;d.className='ux-q';const h2=first.querySelector('h2');(h2?h2.parentNode===first?h2:first.firstChild:first.firstChild).before(d);}
      d.innerHTML=`<div class="ux-banner" data-ux="tab-question"><div class="row"><b>${T('Question','Câu hỏi')}</b><span>${esc(T(q[0][0],q[0][1]))}</span></div><div class="row"><b>${T('Answer','Trả lời')}</b><span>${esc(T(q[1][0],q[1][1]))}</span></div>`+
        `<div class="row"><b>${T('Next','Tiếp theo')}</b><span><a href="#${q[2][0]}" class="ux-ev">${esc(T(q[2][1],q[2][2]))}</a> <span class="pi-why">${T('data','dữ liệu')}: <span class="obsraw">${esc(Array.isArray(q[3])?T(...q[3]):q[3])}</span></span>${q[3]==='ops_ci_24h.json'?' '+ageChip('ops_ci_24h.json',srcAge('ops_ci_24h')):''}</span></div></div>`;
      if(h==='gpu/overview'){const tl=document.querySelector('.tiles[data-view="gpu"]');if(tl&&d.parentNode!==tl.parentNode){d.classList.add('ux-sec');d.dataset.view='gpu';d.dataset.tab='overview';tl.before(d);}}});}
  function staleNotes(){const h=srcAge('observe_snapshot');const old=h>STALE_H;
    const bar=document.getElementById('obsBar');if(bar){bar.classList.toggle('ux-stalescope',old);let c=document.getElementById('uxBarStale');
      if(old){if(!c){c=document.createElement('span');c.id='uxBarStale';bar.prepend(c);}c.innerHTML=chip('stale',T(`snapshot ${ageTxt(h)} old: not current`,`snapshot cũ ${ageTxt(h)}: không hiện hành`))+' ';}else if(c)c.remove();}
    // one place per fact: the banner has the blocker total and the open decisions; the tiles that repeat them step back
    document.querySelectorAll('#dkWhere .dk-tile').forEach(t=>{const l=(t.textContent||'').toLowerCase();if(/^\s*(blocking|open decisions|đang chặn|quyết định còn mở|stable \(users have\)|stable \(người dùng|latest tag|bản stable|tag mới nhất)/.test(l))t.classList.add('ux-dup');});
    // research: the three contexts at a glance
    const rs=document.querySelector('section[data-research="ci"]');if(rs){let g=document.getElementById('uxRsSum');const RS=(((window.RESEARCH&&RESEARCH.data)||{}).reports)||[];
      if(!g){g=document.createElement('div');g.id='uxRsSum';g.style.margin='0 0 10px';rs.prepend(g);}
      const C=[['CI Validation','ci'],['LMCache optimization','opt'],['New product feature','feat']];
      g.innerHTML=`<div class="ux-banner" data-ux="research-contexts"><div class="row"><b>${T('Contexts','Context')}</b><span>${C.map(([c,k])=>{const r=RS.filter(x=>x.context===c);const real=r.filter(x=>!x.sample).length;
        const rr=r.find(x=>!x.sample);return `<a href="#" class="ux-ev" data-ux-jump="rs${k[0].toUpperCase()+k.slice(1)}">${esc(c)}</a> ${real?chip('info',real+T(' real',' thật'))+' '+esc(rr.verdict):chip('unk',T('no real report · sample only','chưa có report thật · chỉ có mẫu'))}`;}).join(' · ')}</span></div></div>`;}
    const rv=document.getElementById('relBody');if(rv){let n=document.getElementById('uxRelStale');
      if(old){if(!n){n=document.createElement('div');n.id='uxRelStale';n.className='ux-stalebox';n.style.marginBottom='8px';rv.before(n);}
        n.innerHTML=`${chip('stale',T(`PR snapshot ${ageTxt(h)} old`,`snapshot PR cũ ${ageTxt(h)}`))} ${T('Verdicts here use the PR snapshot; a release published after it shows "no publish data". The publish runs of ops.db (fresher) are on Now · Release Desk.','Kết luận ở đây dùng snapshot PR; release publish sau đó sẽ hiện "chưa có dữ liệu publish". Lần publish trong ops.db (mới hơn) ở Now · Release Desk.')} <a href="#obs/today" class="ux-ev">Now →</a>`;}else if(n)n.remove();}
    document.querySelectorAll('section[data-research]').forEach(sec=>{const cards=[...sec.querySelectorAll('.rs-card')];if(!cards.length)return;const real=cards.filter(c=>!c.querySelector('.rs-badge'));
      let n=sec.querySelector('.ux-samplenote');if(!real.length){if(!n){n=document.createElement('div');n.className='ux-stalebox ux-samplenote';n.style.margin='6px 0';cards[0].before(n);}
        n.innerHTML=`${chip('unk',T('no real report yet','chưa có report thật'))} ${T('The card below is a shipped SAMPLE: illustrative numbers, not measured. Real reports appear here when the Research App drops a file into research_intake/inbox/.','Thẻ bên dưới là MẪU đi kèm: số minh hoạ, không đo thật. Report thật xuất hiện ở đây khi Research App thả file vào research_intake/inbox/.')}`;}else if(n)n.remove();});}
  function r11Honesty(){const R=J('r11Data');const have=((R.quality||{}).inputs||[]).map(i=>String(i.path));const noBuilds=!have.some(p=>/raw\/builds_30d\.json$/.test(p));
    if(noBuilds)document.querySelectorAll('section[data-r11="baseline"] td').forEach(td=>{if(/^\s*0 \(/.test(td.textContent)&&!td.querySelector('.ux-chip')){td.insertAdjacentHTML('afterbegin',chip('unk',T('unknown','chưa biết'))+' ');td.title=T('raw/builds_30d.json is missing: this count is unknown, not zero','thiếu raw/builds_30d.json: số này là chưa biết, không phải 0');}});
    const tr=document.querySelector('section[data-r11="track"]');if(tr){let n=document.getElementById('uxTrackAge');const h=srcAge('ops_ci_24h');
      if(h>24){if(!n){n=document.createElement('div');n.id='uxTrackAge';n.className='ux-stalebox';n.style.margin='0 0 10px';const q=tr.querySelector('.ux-q');(q?q.nextSibling:tr.firstChild)?(q?q.after(n):tr.prepend(n)):tr.append(n);}
        n.innerHTML=`${chip('stale',T(`"Now" is ${ageTxt(h)} old`,`"Now" đã cũ ${ageTxt(h)}`))} ${T(`"Now" below is the 24 h file ops_ci_24h.json collected ${String((AGES.ops_ci_24h||{}).at||'?').slice(0,16).replace('T',' ')} UTC, not the last 24 h.`,`"Now" bên dưới là file 24 giờ ops_ci_24h.json thu lúc ${String((AGES.ops_ci_24h||{}).at||'?').slice(0,16).replace('T',' ')} UTC, không phải 24 giờ vừa qua.`)}`;}else if(n)n.remove();}}
  // ---------------------------------------------------------------- CI cost home (expert review C5 / C9 / U9): one place that
  // reconciles every cost figure of the page (window, unit, definition, where), with $ rates the reader sets and owners
  function costHome(hw){const fmtN=x=>x==null||isNaN(x)?'?':Number(x).toLocaleString('en-US');const R=J('r11Data'),G=R.gpu||{},C=R.cpu||{},RT=R.retry||{},P1=UXD.p1||{},OW=UXD.owners||{};
    const V=(((OPS.opt||{}).v3||{}).stage_costs)||{},cell=k=>(V.cells||{})[k]||{},at=(AGES.ops_ci_24h||{}).at;
    let rate={};try{rate=JSON.parse(localStorage.getItem('uxRates')||'{}');}catch(e){}
    // round 2 G3: CPU rate per runner class (Linux / macOS); the old single 'cpu' rate is read as the Linux rate
    // round 2 (decision #4): default CPU rates = GitHub Actions public list price (Linux 2-core $0.008/min, macOS $0.08/min), marked
    // "assumed" until the reader sets a rate. No GPU default: the repo does not say which GPU the Buildkite agents have.
    const DEFR={cpu_linux:0.48,cpu_mac:4.8},uL=rate.cpu_linux>0?rate.cpu_linux:(rate.cpu>0?rate.cpu:0),asmC=!(uL>0)&&!(rate.cpu_mac>0);
    const rL=uL>0?uL:DEFR.cpu_linux,rM=rate.cpu_mac>0?rate.cpu_mac:(uL>0?uL:DEFR.cpu_mac),OS=C.os_h||{},osT=Object.values(OS).reduce((a,b)=>a+b,0);
    const asmTip=T('assumed: GitHub Actions public list price (Linux $0.008/min, macOS $0.08/min); set your own in "Method & definitions"','giả định: giá niêm yết công khai của GitHub Actions (Linux $0.008/phút, macOS $0.08/phút); nhập giá của bạn trong "Phương pháp & định nghĩa"');
    const asmChip=asmC?` <span class="rd-chip" title="${esc(asmTip)}">${T('assumed rate','đơn giá giả định')}</span>`:'';
    const cpuRate=()=>osT?((osT-(OS.macOS||0))*rL+(OS.macOS||0)*rM)/osT:rL;
    const usdV=(x,k)=>x==null?null:k==='gpu'?(rate.gpu>0?x*rate.gpu:null):(rL>0||rM>0?x*cpuRate():null);
    const usd=(x,k)=>{const v=usdV(x,k);return v!=null?' · ≈ $'+fmtN(Math.round(v)):'';};
    // round 2 G8: age of each window, from its (exclusive) end
    const d10=x=>String(x||'').slice(0,10),lastDay=u=>{const t=Date.parse(u);return isNaN(t)?d10(u):new Date(t-864e5).toISOString().slice(0,10);};
    const ageD=end=>{const t=Date.parse(end);return isNaN(t)?null:Math.max(0,Math.floor((Date.now()-t)/864e5));};
    const ageS=d=>d==null?'':T(` · ${d} d old`,` · cũ ${d} ngày`);
    const rEnd=R.until||(R.window?R.window[1]+'T23:59:59Z':null),pEnd=P1.until||null,sEnd=at||null;
    const win=(R.window?`${R.window[0]} → ${R.window[1]}`:'?')+ageS(ageD(rEnd)),p1w=(P1.since?`${d10(P1.since)} → ${lastDay(P1.until)}`:'?')+ageS(ageD(pEnd));
    const d24=(at?T(`24 h to ${String(at).slice(0,16).replace('T',' ')} UTC (one sample)`,`24 giờ tới ${String(at).slice(0,16).replace('T',' ')} UTC (một mẫu)`):T('24 h','24 giờ'))+ageS(ageD(sEnd));
    const IV={r:[R.since||(R.window||[])[0],rEnd],p:[P1.since,pEnd],s:[at?new Date(Date.parse(at)-864e5).toISOString():null,sEnd]};
    // [metric, window, value, rate/share, definition, link, window key, $ value]
    const rows=[
      [T('PR GPU time, MP + unit pipelines','Thời gian GPU của PR, pipeline MP + unit'),win,fmtN(G.gpu_h)+' GPU-h',`${fmtN(G.gpu_h_day)} GPU-h/${T('day','ngày')}`+usd(G.gpu_h,'gpu'),T('Buildkite jobs of PR builds, GPU-min = run min × GPUs','job Buildkite của build PR, GPU-phút = phút chạy × số GPU'),'r1130/baseline','r',usdV(G.gpu_h,'gpu')],
      [T('PR GPU time, MP pipeline only','Thời gian GPU của PR, chỉ pipeline MP'),p1w,fmtN(P1.gpu_h)+' GPU-h',`${fmtN(P1.builds)} ${T('builds','build')} · ${fmtN(P1.prs)} PR`+usd(P1.gpu_h,'gpu'),T('first 30-day window (outputs/P1): the GPU tab cards','khung 30 ngày đầu (outputs/P1): các thẻ ở tab GPU'),'gpu/overview','p',usdV(P1.gpu_h,'gpu')],
      [T('CPU time, GitHub Actions','Thời gian CPU, GitHub Actions'),win,fmtN(C.job_h)+' job-h',`${fmtN(C.job_h_day)} job-h/${T('day','ngày')} = ${fmtN(Math.round((C.job_h_day||0)*60))} job-min/${T('day','ngày')}`+(osT?` · macOS ${fmtN(OS.macOS||0)} job-h`:'')+usd(C.job_h,'cpu'),T('jobs of PR commits','job của commit PR'),'r1130/cpu','r',usdV(C.job_h,'cpu')],
      [T('CPU time, PR stage','Thời gian CPU, giai đoạn PR'),d24,fmtN(cell('created|CPU').total)+' job-min',T('not comparable with a 30-day mean (one day, weekday matters)','không so được với trung bình 30 ngày (một ngày, phụ thuộc thứ)'),T('GitHub Actions runs with a pull_request event','run GitHub Actions có event pull_request'),'obs/cost','s',null],
      [T('GPU time, PR + approve stages','Thời gian GPU, giai đoạn PR + approve'),d24,fmtN((cell('created|GPU').total||0)+(cell('approve|GPU').total||0))+' job-min',T('job-min, GPUs per job not applied','job-phút, chưa nhân số GPU mỗi job'),T('Buildkite jobs','job Buildkite'),'obs/cost/gpu','s',null],
      [T('GPU lost to failed first tries','GPU mất vì lần đầu lỗi'),win,fmtN(RT.gpu_h)+' GPU-h',`${RT.share_gpu}% ${T('of PR GPU','GPU của PR')} · ${T(`the same ${fmtN(RT.queue_jobs)} tries queued`,`cùng ${fmtN(RT.queue_jobs)} lần thử đó chờ`)} ${fmtN(RT.gpu_h_queue_add)} h ${T('wall clock','giờ thực')}`+usd(RT.gpu_h,'gpu'),T('run time of the first try that failed and that Buildkite retried','thời gian chạy của lần thử đầu bị lỗi mà Buildkite chạy lại'),'r1130/retry','r',usdV(RT.gpu_h,'gpu')],
      [T('GPU retries in the first window','GPU chạy lại ở khung đầu'),p1w,fmtN(P1.retry_gpu_min)+' GPU-min',`${P1.gpu_h?(P1.retry_gpu_min/60/P1.gpu_h*100).toFixed(1):'?'}% ${T('of MP PR GPU','GPU PR của MP')}`,T('all retried attempts, MP only','mọi lần chạy lại, chỉ MP'),'gpu/overview','p',null],
      [T('CPU re-runs','CPU chạy lại'),win,fmtN(C.rerun_h)+' job-h',`${C.rerun_share}% · ${T('of which failed first tries','trong đó lần đầu lỗi')} ${fmtN(RT.cpu_h)} job-h`,T('every re-run job (manual + automatic)','mọi job chạy lại (tay + tự động)'),'r1130/cpu','r',null],
      [T('Cancelled GPU','GPU bị huỷ'),win,fmtN(G.cancel_gpu_h)+' GPU-h',usd(G.cancel_gpu_h,'gpu').replace(' · ',''),T('run time of cancelled jobs (new push, fast-fail)','thời gian chạy của job bị huỷ (push mới, fast-fail)'),'r1130/baseline','r',usdV(G.cancel_gpu_h,'gpu')]];
    // round 3 (B_content #54): owners as a count; the names per pipeline are the tooltip
    const ownL=Object.entries(OW).filter(([k,v])=>v&&v.length),ownU=[...new Set(ownL.flatMap(([k,v])=>v))],ownSame=ownL.length>1&&ownL.every(([k,v])=>v.join(' ')===ownL[0][1].join(' '));
    const own=ownL.length?`<span title="${esc(ownL.map(([k,v])=>k+': '+v.join(' ')).join(' · '))}">${ownSame?T(`${ownU.length} CODEOWNERS, same for all CI`,`${ownU.length} CODEOWNERS, chung cho mọi CI`):T(`${ownU.length} CODEOWNERS across ${ownL.length} pipelines`,`${ownU.length} CODEOWNERS trên ${ownL.length} pipeline`)} ▸</span>`:'';
    // G8: one "data as of" line for the whole table
    const stamp=(lab,end,txt)=>{const d=ageD(end);return chip(d==null?'unk':d>2?'stale':'na',`${esc(lab)} ${esc(txt)}${d==null?'':esc(ageS(d))}`);};
    // round 2 (decision #5): one main window in the controls bar; the older / shorter windows are listed under "Method & definitions"
    const asof=`<p class="sub" data-ux="cost-asof">${T('Data as of','Dữ liệu tính tới')}: ${stamp(T(`${R.days||30}-day baseline (Buildkite + GitHub) to`,`baseline ${R.days||30} ngày (Buildkite + GitHub) tới`),rEnd,(R.window||['','?'])[1])}</p>`;
    const otherW=`<p class="sub" data-ux="cost-otherwin">${T('Other windows on this tab','Các khung khác trong tab này')}: ${stamp(T('first window (P1) to','khung đầu (P1) tới'),pEnd,lastDay(P1.until))} ${stamp(T('24 h sample to','mẫu 24 giờ tới'),sEnd,String(at||'?').slice(0,16).replace('T',' ')+' UTC')}</p>`;
    // G3: monthly run-rate from the main window only (never adds rows of other windows or rows that are parts of a total)
    const days=R.days||30,gM=usdV(G.gpu_h,'gpu'),cM=usdV(C.job_h,'cpu'),mon=x=>x==null?null:x/days*30;
    const monthly=(gM!=null||cM!=null)?`<p class="sub" data-ux="cost-month"><b>${T('Monthly run-rate','Chi phí mỗi tháng')}: ≈ $${fmtN(Math.round((mon(gM)||0)+(mon(cM)||0)))}</b>${asmChip} = GPU ${gM!=null?'$'+fmtN(Math.round(mon(gM))):T('(no rate)','(chưa có đơn giá)')} + CPU ${cM!=null?'$'+fmtN(Math.round(mon(cM))):T('(no rate)','(chưa có đơn giá)')} · ${T(`30 × the daily mean of ${win}; GPU = row "MP + unit", CPU = row "GitHub Actions" (Linux ${fmtN(Math.round(osT-(OS.macOS||0)))} job-h at $${rL||0}, macOS ${fmtN(OS.macOS||0)} job-h at $${rM||0}). Other rows are parts of these or another window, so they are not added.`,`30 × trung bình mỗi ngày của ${win}; GPU = dòng "MP + unit", CPU = dòng "GitHub Actions" (Linux ${fmtN(Math.round(osT-(OS.macOS||0)))} giờ job giá $${rL||0}, macOS ${fmtN(OS.macOS||0)} giờ job giá $${rM||0}). Các dòng khác là một phần của các dòng này hoặc thuộc khung khác, nên không cộng.`)}</p>`:'';
    // G3: warn when two rows with a $ figure have overlapping windows (adding them double-counts)
    const ov=[];rows.forEach((a,i)=>rows.forEach((b,j)=>{if(j<=i||a[7]==null||b[7]==null||a[2].includes('GPU')!==b[2].includes('GPU'))return;const A_=IV[a[6]],B_=IV[b[6]];if(!A_[0]||!B_[0])return;
      if(Date.parse(A_[0])<Date.parse(B_[1])&&Date.parse(B_[0])<Date.parse(A_[1]))[a[0],b[0]].forEach(n=>{if(!ov.includes(n))ov.push(n);});}));
    const warn=ov.length?`<p class="sub ux-stalebox" data-ux="cost-overlap">${chip('stale',T('do not add','không cộng'))} ${T(`These rows with a $ figure overlap in time or are parts of one another, so a sum double-counts: `,`Các dòng có số $ này chồng nhau về thời gian hoặc là một phần của nhau, nên cộng lại sẽ tính trùng: `)}<span>${esc(ov.join(' · '))}</span></p>`:'';
    // v2 (REDESIGN_SPEC.md 5.4): one KPI strip per hardware (value + unit + provenance; a stale chip on an older window);
    // the reconciliation table, the $ rates and the owners move into "Method & definitions"; the windows go to the controls bar
    COST_ASOF=asof.replace(/^<p class="sub" data-ux="cost-asof">/,'').replace(/<\/p>$/,'');
    const PVT={measured:[T('measured','đo được'),T('Counted directly from the CI data of that window.','Đếm trực tiếp từ dữ liệu CI của khung đó.')],
      derived:[T('derived','suy ra'),T('Computed, not metered: run minutes × GPUs per job (static map), or a share of another figure.','Tính ra, không đo trực tiếp: phút chạy × số GPU mỗi job (bảng tĩnh), hoặc một phần của số khác.')]};
    const prov=k=>`<span class="rd-prov ${k}" title="${esc(PVT[k][1])}">${esc(PVT[k][0])}</span>`;
    const winChip=(end,lab)=>{const d=ageD(end);return d!=null&&d>2?`<span class="rd-chip stale" title="${esc(T('This figure uses an older window than the rest of the tab.','Số này dùng khung cũ hơn phần còn lại của tab.'))}">${esc(lab)}${esc(ageS(d))}</span>`:'';};
    const nv=t=>{const m=String(t).match(/^([?\d.,]+)\s*(.*)$/);return m?`${esc(m[1])}${m[2]?`<span class="unit">${esc(m[2])}</span>`:''}`:esc(t);};
    const kpi=(lab,pk,val,d,extra,href)=>`<div class="rd-kpi"><div class="l"><span class="label-caps">${esc(lab)}</span>${prov(pk)}${extra||''}</div><div class="v">${nv(val)}</div><div class="d">${d}${href?` <a href="#${href}" class="ux-ev">${T('details','chi tiết')} →</a>`:''}</div></div>`;
    const sample=T('24 h sample','mẫu 24 giờ'),smpChip=winChip(sEnd,sample)||`<span class="rd-chip">${esc(sample)}</span>`,p1Chip=winChip(pEnd,T('first window (P1)','khung đầu (P1)'));
    // round 4 (cost lead): one unit per strip and one window (the main window): GPU in GPU-h/day, CPU in job-min/day.
    // The 24 h sample and the first window (P1) stay in "Method & definitions", labelled with their own windows.
    const perD=x=>x==null||!days?null:x/days,r1=x=>x==null?null:Math.round(x*10)/10,jm=h=>h==null?null:Math.round(h*60/days);
    // top 3 cost drivers of this side, in this row's unit and window (per day, main window)
    const DR=hw==='gpu'?Object.values(G.pipes||{}).filter(p=>p.gpu_h>0).sort((a,b)=>b.gpu_h-a.gpu_h).slice(0,3).map(p=>[r1(p.gpu_h/days),'GPU-h',T(p.name[0],p.name[1]),'r1130/baseline'])
      :(C.workflows||[]).slice().sort((a,b)=>b.job_h-a.job_h).slice(0,3).map(w=>[jm(w.job_h),'job-min',w.name,'r1130/cpu']);
    const dc=DR.length?`<div class="rd-kpi"><div class="l"><span class="label-caps">${hw==='gpu'?T('Top 3 · GPU-h/day','Top 3 · GPU-h/ngày'):T('Top 3 · job-min/day','Top 3 · phút job/ngày')}</span></div><div class="d">${DR.map((d,i)=>`${i+1}. <b>${fmtN(d[0])}</b> ${esc(d[2])} <a href="#${d[3]}" class="ux-ev">→</a>`).join('<br>')}</div></div>`:'';
    const K=hw==='gpu'?[
        kpi(T('PR GPU time · GPU-h/day','GPU của PR · GPU-h/ngày'),'derived',fmtN(G.gpu_h_day)+' GPU-h',esc(T(`${fmtN(G.gpu_h)} GPU-h in all · PR builds only (MP + unit), not post-merge`,`${fmtN(G.gpu_h)} GPU-h tổng · chỉ build PR (MP + unit), không tính sau merge`)+usd(G.gpu_h,'gpu')),'','r1130/baseline'),
        kpi(T('Lost to failed first tries · GPU-h/day','Mất vì lần đầu lỗi · GPU-h/ngày'),'derived',fmtN(r1(perD(RT.gpu_h)))+' GPU-h',esc(`${fmtN(RT.gpu_h)} GPU-h ${T('in all','tổng')} · ${RT.share_gpu}% ${T('of PR GPU','GPU của PR')}`+usd(RT.gpu_h,'gpu')),'','r1130/retry'),
        kpi(T('Cancelled · GPU-h/day','Bị huỷ · GPU-h/ngày'),'derived',fmtN(r1(perD(G.cancel_gpu_h)))+' GPU-h',esc(`${fmtN(G.cancel_gpu_h)} GPU-h ${T('in all','tổng')} · `+T('new push, fast-fail','push mới, fast-fail')+usd(G.cancel_gpu_h,'gpu')),'','r1130/baseline'),dc]
      :[
        kpi(T('CPU time · job-min/day · all PR workflows','Thời gian CPU · phút job/ngày · mọi workflow PR'),'measured',fmtN(jm(C.job_h))+' job-min',esc(T(`${fmtN(C.job_h)} job-h in all · GitHub Actions jobs of PR commits`,`${fmtN(C.job_h)} giờ job tổng · job GitHub Actions của commit PR`)+usd(C.job_h,'cpu')),'','r1130/cpu'),
        kpi(T('Re-runs · job-min/day','Chạy lại · phút job/ngày'),'measured',fmtN(jm(C.rerun_h))+' job-min',esc(`${C.rerun_share}% ${T('of CPU time','thời gian CPU')} · ${fmtN(C.rerun_h)} job-h ${T('in all','tổng')}`),'','r1130/cpu'),
        osT?kpi(T('macOS runners · job-min/day','Runner macOS · phút job/ngày'),'measured',fmtN(jm(OS.macOS||0))+' job-min',esc(T('part of the CPU time','một phần của thời gian CPU')),''):'',dc];
    // round 4 (cost lead): ONE top line, the same on both sides: $ per week now vs before, the trend, the top 3 cost drivers (GPU first).
    // Now / before = the CI impact windows (PR scope); $ = the rates of "Method & definitions" (none set -> "rate not set", never a guess).
    const topLine=(()=>{let D={};try{D=JSON.parse((document.getElementById('impactData')||{}).textContent||'{}')||{};}catch(e){}
      const VS=D.versions||[],B=VS[0]||{},A=VS[VS.length-1]||{},val=(k,id)=>{const m=(D.metrics||[]).find(x=>x.key===k),x=m&&m.values&&m.values[id];return x&&x.value!=null?x.value:null;};
      const gB=val('gpu_h_day_pr',B.id),gA=val('gpu_h_day_pr',A.id),cs=id=>{const a=val('gha_draft_min',id),b=val('gha_ready_min',id);return a==null||b==null?null:a+b;},cB=cs(B.id),cA=cs(A.id);
      const wk=x=>x==null?null:Math.round(x*7),pc=(a,b)=>a==null||!b?null:Math.round(100*(a-b)/b);
      const tr=p=>p==null?'':p<0?`<b>▼ ${-p}%</b>`:p>0?`<b>▲ +${p}%</b>`:'<b>≈ 0%</b>';
      const gR=rate.gpu>0,cR=rL>0||rM>0,usdW=(g,c)=>(gR&&g!=null?g*7*rate.gpu:0)+(cR&&c!=null?c/60*7*cpuRate():0);   // CPU device tests also run on macOS: the Linux / macOS blend of the main window
      const MIN=D.min_days||14,AD=A.days||0,early=AD<MIN,dayN=Math.min(MIN,Math.max(1,Math.floor(AD)));   // the same day rule as CI impact
      const proof=early?T(`so far: day ${dayN} of ${MIN}, not proven`,`tới giờ: ngày ${dayN}/${MIN}, chưa chứng minh`):T('proven window','đủ ngày để kết luận');
      // round 2 (decision #4/#5): the $ headline first; beside it only this side's unit (one unit per tile row); the cost drivers
      // moved to the main-window row below. CPU here = the 3 PR workflows of CI impact, not every workflow (that is the row below).
      const $now=usdW(gA,cA),$bef=usdW(gB,cB);
      const $cell=kpi(T('$ per week · now vs before','$ mỗi tuần · hiện tại so với trước'),'derived','≈ $'+fmtN(Math.round($now)),`${T('before','trước')} <b>≈ $${fmtN(Math.round($bef))}</b> · ${tr(pc($now,$bef))}`+(gR?'':' · '+T('CPU only: GPU rate not set','chỉ CPU: GPU chưa có đơn giá')),asmChip);
      const gc=kpi(T('GPU · GPU-h per week','GPU · GPU-h mỗi tuần'),'derived',fmtN(wk(gA))+' GPU-h',`${T('before','trước')} <b>${fmtN(wk(gB))}</b> · ${tr(pc(gA,gB))} · ${esc(T('PR builds','build PR'))}`,'');
      const cc=kpi(T('CPU · job-min per week · 3 PR workflows','CPU · phút job mỗi tuần · 3 workflow PR'),'measured',fmtN(wk(cA))+' job-min',`${T('before','trước')} <b>${fmtN(wk(cB))}</b> · ${tr(pc(cA,cB))} · ${T('only Code Quality, Test, CPU device','chỉ Code Quality, Test, CPU device')}`,'');
      if(gA==null&&cA==null)return '';
      return `<div class="rd-kpis" data-ux="cost-top">${$cell}${hw==='gpu'?gc:cc}</div>`+
        `<p class="sub" data-ux="cost-top-win">${T(`Now = since ${String(A.since||'?').slice(0,10)} (${fmtN(r1(AD))} days, ${proof}); before = 30 days to ${String(B.until||'?').slice(0,10)}. PR scope only: post-merge and weekly builds are not in these numbers.`,`Hiện tại = từ ${String(A.since||'?').slice(0,10)} (${fmtN(r1(AD))} ngày, ${proof}); trước = 30 ngày tới ${String(B.until||'?').slice(0,10)}. Chỉ phạm vi PR: build sau merge và weekly không có trong các số này.`)} <a href="#obs/impact" class="ux-ev">${T('CI impact: before / after proof','CI impact: bằng chứng trước / sau')} →</a></p>`;})();
    const title=hw==='gpu'?T('CI cost · Buildkite (GPU and accelerator agents)','Chi phí CI · Buildkite (agent GPU và accelerator)'):T('CI cost · GitHub Actions (CPU runners)','Chi phí CI · GitHub Actions (runner CPU)');
    const wTxt=R.window?T(`Last ${days} days, ${R.window[0]} → ${R.window[1]} UTC`,`${days} ngày gần nhất, ${R.window[0]} → ${R.window[1]} UTC`):T(`Last ${days} days`,`${days} ngày gần nhất`);
    return `<h2>${esc(title)}</h2>${topLine}<p class="label-caps" data-ux="cost-window">${esc(wTxt)}</p><div class="rd-kpis c${K.filter(Boolean).length}" data-ux="cost-kpis">${K.join('')}</div>`+
      `<details class="rd-fold ux-costmethod"><summary>${T('Method & definitions: every CI cost figure, windows, $ rates, owners','Phương pháp & định nghĩa: mọi số chi phí CI, khung, đơn giá $, phụ trách')}</summary>`+
      `<p class="sub">${T('All CI cost figures. Different windows are not comparable.','Mọi số chi phí CI. Khác khung thời gian thì không so được.')}</p>`+otherW+
      `<div class="ux-t2c-wrap"><table class="rd-table" data-ux="cost-home"><thead><tr><th>${T('Metric','Chỉ số')}</th><th>${T('Window','Khung')}</th><th class="num">${T('Value','Giá trị')}</th><th>${T('Rate / share / $','Tốc độ / tỷ lệ / $')}</th><th>${T('Definition','Định nghĩa')}</th><th></th></tr></thead><tbody>`+
      rows.map(r=>`<tr><td data-l="${T('Metric','Chỉ số')}">${esc(r[0])}</td><td data-l="${T('Window','Khung')}">${esc(r[1])}</td><td class="num" data-l="${T('Value','Giá trị')}">${nv(r[2])}</td><td data-l="${T('Rate','Tốc độ')}">${esc(r[3])}</td><td data-l="${T('Definition','Định nghĩa')}">${esc(r[4])}</td><td class="ev"><a href="#${r[5]}" class="ux-ev">${T('details','chi tiết')} →</a></td></tr>`).join('')+`</tbody></table></div>`+
      monthly+warn+
      `<p class="sub" data-ux="cost-rates">${T('$ estimate: set your rates (kept in this browser only; they replace the assumed ones)','Ước tính $: nhập đơn giá (chỉ lưu trong trình duyệt này; thay cho đơn giá giả định)')} · <label>$/GPU-h <input type="number" min="0" step="0.01" data-ux-rate="gpu" value="${rate.gpu||''}" placeholder="${T('not set','chưa có')}" style="width:80px"></label> · <label>${T('$/CPU job-h, Linux','$/giờ job CPU, Linux')} <input type="number" min="0" step="0.001" data-ux-rate="cpu_linux" value="${rate.cpu_linux||rate.cpu||''}" placeholder="${DEFR.cpu_linux}" style="width:80px"></label> · <label>${T('$/CPU job-h, macOS','$/giờ job CPU, macOS')} <input type="number" min="0" step="0.001" data-ux-rate="cpu_mac" value="${rate.cpu_mac||''}" placeholder="${uL>0?T('= Linux','= Linux'):DEFR.cpu_mac}" style="width:80px"></label>`+
      `<br>${T('Assumed until you set them: CPU = GitHub Actions public list price, Linux 2-core $0.008/min ($0.48/job-h), macOS $0.08/min ($4.80/job-h). GPU: rate not set, because the data does not say which GPU the Buildkite agents have. Public repos get standard GitHub runners free, so the CPU \$ is the list-price value of the minutes, not a bill.','Giả định khi bạn chưa nhập: CPU = giá niêm yết công khai của GitHub Actions, Linux 2 nhân $0.008/phút ($0.48/giờ job), macOS $0.08/phút ($4.80/giờ job). GPU: chưa có đơn giá, vì dữ liệu không cho biết agent Buildkite dùng GPU nào. Repo công khai được dùng runner GitHub tiêu chuẩn miễn phí, nên số \$ CPU là giá trị theo giá niêm yết của số phút, không phải hoá đơn.')}</p>`+
      `<p class="sub">${T('Owners','Phụ trách')}: ${own||T('no CODEOWNERS rule for the pipeline files','không có luật CODEOWNERS cho file pipeline')}</p></details>`;}
  let COST_ASOF='';
  // CI cost: one head section per hardware side (CPU before oc-sum, GPU before og-sum); the data windows go into the controls bar #nvHw
  function drawCostHome(){const mem=(window.vizNav&&vizNav.members)?vizNav.members('obs','cost'):['cost'];
    [['cpu','uxCost','opt_cpu'],['gpu','uxCostG','opt_gpu']].forEach(([hw,id,tab])=>{const want=mem.includes(tab)?tab:(hw==='cpu'?mem[0]:null);if(!want)return;
      const first=[...document.querySelectorAll('section[data-view="obs"]')].find(x=>x.dataset.tab===want&&!x.classList.contains('ux-sec'));if(!first)return;
      let s=document.getElementById(id);
      if(!s){s=document.createElement('section');s.id=id;s.className='card ux-sec rd-costhead';s.dataset.view='obs';s.dataset.tab=want;first.before(s);
        s.addEventListener('change',e=>{const k=e.target.dataset&&e.target.dataset.uxRate;if(!k)return;let r={};try{r=JSON.parse(localStorage.getItem('uxRates')||'{}');}catch(x){}r[k]=parseFloat(e.target.value)||0;try{localStorage.setItem('uxRates',JSON.stringify(r));}catch(x){}drawCostHome();});}
      const d0=s.querySelector('details.ux-costmethod'),op=!!(d0&&d0.open);s.innerHTML=costHome(hw);if(op)s.querySelector('details.ux-costmethod').open=true;});
    const m=document.getElementById('nvHwMeta');if(m)m.innerHTML=COST_ASOF;
    const homes=['cpu/cost','gpu/tiers'].flatMap(vt=>{const [v,t]=vt.split('/');const m=(window.vizNav&&vizNav.members)?vizNav.members(v,t):[t];return m.map(x=>`section[data-view="${v}"][data-tab="${x}"]`);});
    [...new Set(homes.map(sel=>document.querySelector(sel)).filter(Boolean)),...document.querySelectorAll('section[data-r11="baseline"],section[data-r11="retry"]')].forEach(x=>{
      if(x.querySelector('.ux-costhome'))return;const h=x.querySelector('h2');if(!h)return;h.insertAdjacentHTML('afterend',`<p class="sub ux-costhome">${T('All CI cost figures, reconciled across windows:','Mọi con số chi phí CI, đối chiếu giữa các khung:')} <a href="#obs/cost" class="ux-ev">${T('CI cost · Method & definitions','Chi phí CI · Phương pháp & định nghĩa')} →</a></p>`);});}
  // ---------------------------------------------------------------- section numbers follow the merged tabs (review U8):
  // in Release Management, tab N (TABS number) holds sections NA, NB, ... in page order; the old numbers came from the old tabs
  const TABNUM={today:0,hist:1,release:2,coming:3,cost:4,overlap:5,research:6,weekly:7,impact:8};
  function renumber(){if(!window.vizNav||!vizNav.members)return;
    Object.entries(TABNUM).forEach(([t,N])=>{const mem=new Set(vizNav.members('obs',t)||[t]);let i=0;
      document.querySelectorAll('section[data-view="obs"] h2').forEach(h=>{const sx=h.closest('section[data-view]');if(!sx||!mem.has(sx.dataset.tab))return;
        const tw=document.createTreeWalker(h,NodeFilter.SHOW_TEXT);let tn=null;while(tw.nextNode()){if(tw.currentNode.textContent.trim()){tn=tw.currentNode;break;}}if(!tn)return;const m=tn.textContent.match(/^(\s*)\d+[A-Z]?(\s·\s)/);if(!m)return;
        // v2 (spec 3.2): no section numbers in visible headings
        tn.textContent=m[1]+tn.textContent.slice(m[0].length);i++;});});
    // slice 6: the same on every other view (Library pages: gates, cpu, gpu, r1130); ids / data attributes keep the numbers
    document.querySelectorAll('section[data-view]:not([data-view="obs"]) h2').forEach(h=>{const tw=document.createTreeWalker(h,NodeFilter.SHOW_TEXT);
      while(tw.nextNode()){const n=tw.currentNode;if(!n.textContent.trim())continue;const m=n.textContent.match(/^(\s*)\d+[A-Za-z]?(?:\s?[–-]\s?\d+[A-Za-z]?)?\s·\s/);if(m)n.textContent=m[1]+n.textContent.slice(m[0].length);break;}});}
  addEventListener('viewchange',()=>setTimeout(renumber,0));addEventListener('langchange',()=>setTimeout(renumber,0));
  // round 2 D4: sections that describe the PROPOSED tier policy say so next to their title (today: 4 required checks)
  function proposedTags(){document.querySelectorAll('section[data-view="gates"] h2').forEach(h=>{const tx=h.textContent;
      if(!/Change class|Change impact|Loại thay đổi|Tác động thay đổi/.test(tx))return;let b=h.querySelector('.ux-prop');
      if(!b){b=document.createElement('span');b.className='ux-chip warn ux-prop';b.style.marginLeft='8px';h.append(' ',b);}
      b.textContent=T('proposed policy · today: the 4 required checks','chính sách đề xuất · hiện tại: 4 check bắt buộc');});}
  // round 2 A5 / D3: release sections built from the PR / CI snapshot say so when it is old (newer releases are missing there)
  function snapScope(){const h=srcAge('observe_snapshot'),old=h>STALE_H,at=String((AGES.observe_snapshot||{}).at||'?').slice(0,16).replace('T',' ');
    const tr=document.getElementById('obsTrain');[tr&&tr.closest('section'),document.querySelector('section[data-ops="ta-release"]')].forEach(sx=>{if(!sx)return;
      sx.classList.toggle('ux-stalescope',old);let n=sx.querySelector(':scope > .ux-snapbox');
      if(!old){if(n)n.remove();return;}
      if(!n){n=document.createElement('div');n.className='ux-stalebox ux-snapbox';n.style.margin='0 0 10px';const hd=sx.querySelector('.head');hd?hd.after(n):sx.prepend(n);}
      n.innerHTML=`${chip('stale',T(`snapshot ${ageTxt(h)} old`,`snapshot đã ${ageTxt(h)}`))} ${T(`Built from the PR / CI snapshot of ${at} UTC: releases tagged after it are missing here. The verdict banner, 2A and the release table use the current release data.`,`Dựng từ snapshot PR / CI lúc ${at} UTC: các release tag sau thời điểm đó không có ở đây. Banner kết luận, 2A và bảng release dùng dữ liệu release hiện tại.`)}`;});}
  function ruleDesc(){document.querySelectorAll('[data-rule]:not([aria-description])').forEach(c=>{const r=c.getAttribute('data-rule');if(r)c.setAttribute('aria-description',r);});}
  function drawAll(){proposedTags();ruleDesc();snapScope();drawPill();drawCostHome();setTimeout(renumber,0);setTimeout(renumber,800);landmarks();staleNotes();r11Honesty();drawR11Gap();tabQ();drawBanner();staleGuard();foldToday();drawAge();drawSince();drawRebase();keepFirst();watchRebase();syncVis();acSoon();}
  window.UX={autoContrast,verdict,search,index:()=>index(),drawAll,closeAll:()=>{closeOverlays();closeRes();},mergeVerdict};
  // round 3 (D_identity 4): the browser tab says which tab is open
  function uxTitle(){const b=document.querySelector('#vPills button[aria-selected="true"]');const n=b?[...b.childNodes].filter(x=>x.nodeType===3).map(x=>x.textContent).join('').trim():'';document.title=(n?n+' · ':'')+'Release Desk';}
  addEventListener('viewchange',()=>setTimeout(uxTitle,80));addEventListener('langchange',()=>setTimeout(uxTitle,80));
  function landmarks(){const root=document.getElementById('root');if(root&&!document.querySelector('main,[role="main"]')){const sec=root.querySelector('section[data-view]');const host=sec&&sec.parentElement;
      if(host&&host!==document.body){host.setAttribute('role','main');host.id=host.id||'content';}}
    const m=document.querySelector('[role="main"],main');if(m&&!document.getElementById('uxSkip')){const a=document.createElement('a');a.id='uxSkip';a.className='ux-skip';a.href='#';a.textContent=T('Skip to content','Bỏ qua tới nội dung');
      a.addEventListener('click',e=>{e.preventDefault();const s=m.querySelector('section[data-view]:not(.vhide) h2')||m;s.tabIndex=-1;s.focus();});document.body.prepend(a);}
    const tb=document.getElementById('themeBtn');if(tb){const sync=()=>{tb.setAttribute('aria-pressed',String((document.documentElement.dataset.theme||'')==='dark'));tb.textContent='◐';tb.title=T('Dark theme','Giao diện tối');tb.setAttribute('aria-label',T('Dark theme','Giao diện tối'));};sync();if(!tb.dataset.uxp){tb.dataset.uxp=1;tb.addEventListener('click',()=>setTimeout(sync,0));}}
    document.documentElement.lang=(window.I18N&&I18N.lang==='vi')?'vi':'en';
    // review VI: the hidden texts a screen reader reads follow the language too
    uxTitle();   // round 3 (D_identity 4): "{Tab} · Release Desk"
    const h1=document.querySelector('header h1');if(h1)h1.title=T('Release decisions, CI health and test gates for LMCache','Quyết định release, sức khỏe CI và gate test của LMCache');
    const seg=document.querySelector('.vnav .seg');if(seg){seg.setAttribute('aria-label',T('View','Góc nhìn'));seg.title=T('Keys: O = management · T / U / E = exploration · ← → = tab · L = EN / VI','Phím: O = quản lý · T / U / E = khám phá · ← → = tab · L = EN / VI');}
    const pl=document.getElementById('vPills');if(pl)pl.setAttribute('aria-label',T('Sections','Mục'));
    document.querySelectorAll('[aria-label="Page views"],[data-ux-al="views"]').forEach(x=>{x.dataset.uxAl='views';x.setAttribute('aria-label',T('Page views','Các góc nhìn của trang'));});}
  const start=()=>{load();mountSearch();mountKeys();landmarks();drawAll();route();addEventListener('langchange',()=>{drawAll();const s=document.getElementById('uxSearch');if(s){s.placeholder=T('Search PR #, tag, check…','Tìm PR #, tag, check…');}route();});
    // dkGates is redrawn by its own script: keep the stale guard on it
    const g=document.getElementById('dkGates');if(g)new MutationObserver(()=>{if(!g.querySelector('.ux-stalebox'))staleGuard();}).observe(g,{childList:true,subtree:false});
    const w=document.getElementById('dkWhereB');if(w)new MutationObserver(()=>{if(w.querySelector('.dk-tile:not(.ux-dup)'))staleNotes();}).observe(w,{childList:true});setTimeout(staleNotes,300);};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
</script>
<!-- UX:JS:END -->
"""
