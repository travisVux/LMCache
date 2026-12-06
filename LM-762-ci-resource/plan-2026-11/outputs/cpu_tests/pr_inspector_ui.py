"""CSS + JS of the PR Inspector drawer (data: build_pr_inspector.py -> <script id="piData">).

Plain JS with JSDoc types (no TypeScript: the page is built by Python stdlib scripts, no Node toolchain in the chain).
Class prefix pi- (the page has global .no .hit .badge .lit). Mounted inside #root so the .viz-root colour tokens apply.
UI strings go through T(en, vi); raw data (titles, paths, author names) is wrapped in .obsraw.
"""

CSS = r"""
/* PI:CSS:START */
/* v2 (REDESIGN_SPEC.md 5.3): 880 px drawer, one header (title, meta, standing chips, actions), ONE tab row
   Impact / Validation / Risk / Spec; full-screen sheet on phones. Old view ids stay as aliases (pr_inspector_ui.py JS). */
.pi-drawer{position:fixed;top:0;right:0;bottom:0;width:min(880px,100vw);box-sizing:border-box;z-index:55;background:var(--surface-1);color:var(--text-1);border-left:1px solid var(--border);border-radius:var(--r-lg) 0 0 var(--r-lg);display:flex;flex-direction:column;transform:translateX(102%);transition:transform .18s var(--ease-in,ease);visibility:hidden;overflow:hidden}
.pi-drawer.on{transform:none;visibility:visible;transition:transform .24s var(--ease-out,ease);box-shadow:var(--shadow-overlay),0 0 0 100vmax var(--scrim)}
.pi-hd{padding:var(--sp-4) var(--sp-6) 0;border-bottom:1px solid var(--border);display:flex;flex-direction:column;gap:var(--sp-2);flex:none}
.pi-hd .pi-row{display:flex;gap:var(--sp-2);align-items:flex-start;min-width:0}
.pi-hd h3{margin:0;font:600 var(--fs-heading)/var(--lh-heading) var(--font);flex:1;min-width:0;overflow-wrap:anywhere;color:var(--text-1)}
.pi-kick{font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-3)}
.pi-x.rd-btn{flex:none;margin:-4px -8px 0 0;color:var(--text-2)}
.pi-x.rd-btn>svg.g{width:18px;height:18px}
.pi-x.rd-btn:focus:not(:focus-visible){outline:none}
.pi-meta{font-size:var(--fs-body-sm);line-height:20px;color:var(--text-3);display:flex;flex-wrap:wrap;align-items:center;gap:2px 12px;min-width:0}
.pi-meta a{color:var(--accent-text)}
.pi-meta>span{min-width:0;overflow-wrap:anywhere}
#piDrawer .rd-chip.pi-st{color:var(--neutral)!important;background:var(--neutral-bg)!important}
#piDrawer .pi-hd:has(.pi-stand .rd-chip) .pi-meta .pi-st{display:none}   /* round 4: one state chip (the standing line says it) */
.pi-stand{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;min-height:24px}
.pi-stand .rd-chip{white-space:normal;height:auto;min-height:24px;line-height:18px}
.pi-stand .nx{font-size:var(--fs-body-sm);color:var(--text-2);font-weight:500;min-width:0;overflow-wrap:anywhere}
.pi-stand .nx::before{content:"\25B8  ";color:var(--text-3)}
.pi-bar{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.pi-bar .pi-btn{all:unset;box-sizing:border-box;display:inline-flex;align-items:center;gap:6px;height:28px;padding:0 10px;border-radius:var(--r-ctl);border:1px solid var(--border-strong);background:var(--surface-1);color:var(--text-1);font:500 var(--fs-label)/1 var(--font);cursor:pointer;white-space:nowrap}
.pi-bar .pi-btn:hover{background:var(--surface-2)}
.pi-bar .pi-btn:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
/* the one tab row: underline in --focus like the shell sub-tabs */
.pi-tabs{display:flex;gap:2px;margin:var(--sp-1) calc(-1 * var(--sp-2)) -1px}
.pi-tabs button{all:unset;box-sizing:border-box;position:relative;cursor:pointer;display:inline-flex;align-items:center;gap:6px;height:40px;padding:0 var(--sp-3);font:500 var(--fs-body-sm)/1 var(--font);color:var(--text-2);white-space:nowrap;border-radius:var(--r-ctl) var(--r-ctl) 0 0}
.pi-tabs button:hover{color:var(--text-1);background:var(--surface-2)}
.pi-tabs button[aria-selected="true"]{color:var(--text-1);font-weight:600}
.pi-tabs button[aria-selected="true"]::after{content:"";position:absolute;left:var(--sp-3);right:var(--sp-3);bottom:0;height:2px;border-radius:2px;background:var(--focus)}
.pi-tabs button:focus-visible{outline:2px solid var(--focus);outline-offset:-2px}
.pi-tabs .n{font-size:var(--fs-label);font-weight:500;color:var(--text-3);font-variant-numeric:tabular-nums}
.pi-tabs .n.fail{color:var(--bad)}.pi-tabs .n.attn{color:var(--warn)}
.pi-body{flex:1;overflow:auto;padding:var(--sp-4) var(--sp-6) var(--sp-10);overscroll-behavior:contain}
.pi-panel[hidden]{display:none!important}
.pi-panel>h4:first-child{margin-top:0}
.pi-panel h4,.pi-view h4{margin:var(--sp-5) 0 var(--sp-2);font:600 var(--fs-label)/16px var(--font);letter-spacing:.06em;text-transform:uppercase;color:var(--text-3)}
.pi-panel h4 .rd-chip{margin-left:6px;letter-spacing:0;text-transform:none}
.pi-lead{font-size:var(--fs-body-sm);color:var(--text-2);margin:0 0 var(--sp-2)}
/* Impact: compact map header (was the 270 px flow drawing) */
.pi-maphd{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px;margin:0 0 var(--sp-2)}
.pi-maphd .label-caps{margin-right:auto}
.pi-maphd .pi-anim{margin:0}
.pi-flow{display:grid;grid-template-columns:repeat(4,minmax(0,max-content));width:fit-content;max-width:100%;box-sizing:border-box;gap:var(--sp-8);margin:0 0 var(--sp-2);align-items:start;padding:var(--sp-3);border:1px solid var(--border);border-radius:var(--r-box);background:var(--surface-1)}
.pi-col{background:transparent;border:0;padding:0;min-width:0}
.pi-col .pi-chip{position:relative;z-index:1}
.pi-flow .pi-col .pi-chip{display:block;width:fit-content;max-width:100%;margin:0 0 4px}
.pi-col h5{margin:0 0 6px;font:600 var(--fs-label)/16px var(--font);letter-spacing:.06em;text-transform:uppercase;color:var(--text-3)}
.pi-col h5 .k{display:block;letter-spacing:0;text-transform:none;font-weight:400}
.pi-chip{display:inline-block;font-size:var(--fs-label);line-height:20px;border:1px solid var(--border);border-radius:var(--r-pill);padding:0 8px;margin:2px 3px 2px 0;background:var(--surface-1);max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:middle;color:var(--text-1)}
.pi-chip.focus{box-shadow:0 0 0 2px var(--focus)!important}
.pi-flow .pi-col:last-child .pi-chip{white-space:normal;max-width:100%}
.pi-draft{font-size:var(--fs-label);color:var(--text-3);border:1px dashed var(--border-strong);border-radius:var(--r-xs);padding:0 4px;margin-left:4px}
/* tables: changed code, checks */
#piDrawer .rd-table td{padding:8px 10px}
#piDrawer .rd-table a{color:var(--accent-text)}
#piDrawer .rd-table tr.focus td{background:var(--accent-subtle)}
#piDrawer .rd-table code{font:var(--fs-label)/18px var(--mono)}
#piDrawer .rd-table .rd-chip{white-space:nowrap}
.pi-fn{color:var(--text-3);font-size:var(--fs-label)}
.pi-fn code{color:var(--text-2)}
.pi-num{white-space:nowrap;font-variant-numeric:tabular-nums;color:var(--text-3);text-align:right}
.pi-sec{margin-top:var(--sp-5)}
.pi-sec:first-child{margin-top:0}
.pi-failtop{border:1px solid var(--bad-border);border-radius:var(--r-box);padding:var(--sp-3) var(--sp-4);margin-bottom:var(--sp-4)}
.pi-failtop>h4:first-child{margin-top:0}
/* Risk: lens sub-select + sections */
.pi-lenses{margin:0 0 var(--sp-3)}
.pi-lenses button .rd-chip{height:18px;padding:0 6px}
.pi-items{list-style:none;margin:0;padding:0;display:flex;flex-direction:column}
.pi-items>li{border-bottom:1px solid var(--divider);padding:var(--sp-2) 0;font-size:var(--fs-body-sm);line-height:var(--lh-body-sm);overflow-wrap:anywhere;color:var(--text-1)}
.pi-items>li:last-child{border-bottom:0}
.pi-items>li.focus{background:var(--accent-subtle);border-radius:var(--r-ctl)}
.pi-items>li:focus-visible{outline:2px solid var(--focus);outline-offset:-2px}
.pi-ev{margin-top:4px;font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-3);display:flex;flex-wrap:wrap;gap:2px 10px}
.pi-ev a,.pi-items a{color:var(--accent-text)}
.pi-ev code,.pi-items code{font-size:var(--fs-label)}
.pi-unk{display:inline-block;font-size:var(--fs-label);font-weight:600;color:var(--text-2);border:1px dashed var(--neutral-border);border-radius:var(--r-pill);padding:0 6px;line-height:18px}
.pi-why{font-size:var(--fs-label);color:var(--text-3)}
/* round 5: changed files = a compact table (path · ±lines · functions folded) */
.pi-ftab{flex:1 1 100%;width:100%;border-collapse:collapse;font-size:var(--fs-label);line-height:var(--lh-label);margin-top:2px}
.pi-ftab td{padding:4px 8px 4px 0;border-top:1px solid var(--divider);vertical-align:baseline}.pi-fx{margin:0}.pi-fx>summary{line-height:var(--lh-label)}
.pi-ftab tr:first-child td{border-top:0}
.pi-ftab td.p{width:55%;overflow-wrap:anywhere}.pi-ftab td.pi-num{width:1%;padding-right:12px}
.pi-ftab .add{color:var(--ok)}.pi-ftab .del{color:var(--bad)}
.pi-fx>summary{cursor:pointer;color:var(--text-3);white-space:nowrap}.pi-fx>summary:hover{color:var(--text-1)}
.pi-fx[open]{padding-bottom:2px}.pi-fx code{display:inline-block;margin:2px 4px 0 0;color:var(--text-2)}
@media (max-width:600px){.pi-ftab td.p{width:auto}.pi-ftab tr{display:grid;grid-template-columns:minmax(0,1fr) auto}.pi-ftab td{border:0}.pi-ftab tr{border-top:1px solid var(--divider)}.pi-ftab td.fx{grid-column:1/-1;padding-top:0}}
.pi-check{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:6px}
.pi-check li{display:flex;gap:8px;align-items:flex-start;font-size:var(--fs-body-sm);line-height:var(--lh-body-sm)}
.pi-check input{margin-top:3px;flex:none;accent-color:var(--accent)}
.pi-check .q{color:var(--text-2)}
.pi-gtnote{font-size:var(--fs-body-sm);color:var(--text-2);margin:var(--sp-3) 0 0}
.pi-gt{width:100%;border-collapse:collapse;font-size:var(--fs-body-sm)}
.pi-gt td{border-top:1px solid var(--divider);padding:6px 8px;vertical-align:top;overflow-wrap:anywhere}
.pi-g{font-size:var(--fs-label);font-weight:500;border-radius:var(--r-pill);padding:0 8px;white-space:nowrap;line-height:20px;display:inline-block}
.pi-g.req{color:var(--text-1);border:1px solid var(--border-strong)}
.pi-g.cond{color:var(--text-2);border:1px dashed var(--border-strong)}
.pi-g.risk{color:var(--warn);background:var(--warn-bg);border:1px solid transparent}
.pi-g.adv{color:var(--text-3);border:1px dotted var(--border-strong)}
.pi-s{display:inline-block;white-space:nowrap;font-size:var(--fs-label);line-height:1.5;border-radius:6px;padding:0 5px;border:1px solid var(--border);vertical-align:1px}
.pi-s.ok{color:var(--ok)}.pi-s.bad{color:var(--bad)}.pi-s.wait{color:var(--text-3)}
.pi-src{font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-3);margin-top:var(--sp-6);border-top:1px solid var(--divider);padding-top:var(--sp-3)}
.pi-list{display:flex;flex-direction:column;gap:6px}
.pi-start{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}
.pi-btn{all:unset;box-sizing:border-box;cursor:pointer;display:inline-flex;align-items:center;gap:6px;min-height:28px;padding:2px 10px;border-radius:var(--r-ctl);border:1px solid var(--border-strong);color:var(--text-1);background:var(--surface-1);font:500 var(--fs-label)/1.3 var(--font);max-width:100%;overflow-wrap:anywhere}
.pi-btn:hover{background:var(--surface-2)}
.pi-btn:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.pi-btn[hidden],.pi-x[hidden]{display:none}
#piDrawer .ux-banner[data-ux="merge-verdict"]{border-left-width:1px!important;box-shadow:none;padding:var(--sp-3) var(--sp-4);margin-bottom:var(--sp-4)}
/* round 6: the 3-step trail (Impact), the feature -> E2E trace (Validation), related PRs (Risk lens 2) */
.pi-trail{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--sp-2);margin:0 0 var(--sp-4)}
.pi-step{all:unset;box-sizing:border-box;cursor:pointer;display:flex;flex-direction:column;gap:1px;min-width:0;padding:6px var(--sp-3);border:1px solid var(--border);border-radius:var(--r-box);background:var(--surface-1)}
.pi-step:hover{border-color:var(--border-strong);background:var(--surface-2)}
.pi-step:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.pi-step .k{display:flex;align-items:center;gap:6px;font:600 var(--fs-body-sm)/20px var(--font);color:var(--text-1)}
.pi-step .k b{flex:none;display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;border:1px solid var(--border-strong);font:600 var(--fs-label)/1 var(--font);color:var(--text-2)}
.pi-step .k svg.g{width:12px;height:12px;margin-left:auto;color:var(--text-3)}
.pi-step .q{font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-3)}
.pi-step .a{font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-1);overflow-wrap:anywhere}
.pi-step.attn .k b{border-color:var(--warn);color:var(--warn)}.pi-step.attn .a{color:var(--warn)}
.pi-step[aria-current="step"]:not(.attn) .k b{border-color:var(--focus);color:var(--text-1)}
.pi-trace td:first-child{width:26%}.pi-trace td:nth-child(2){width:19%}.pi-trace td:nth-child(4){white-space:nowrap}.pi-trace th code{text-transform:none;letter-spacing:0}
.pi-trace .rd-tag{margin-right:4px}.pi-trace td>.rd-chip+.sub{margin-top:4px}
.pi-rel{table-layout:fixed}.pi-rel td:first-child{width:36%}.pi-rel td:nth-child(2){width:124px;white-space:nowrap}
.pi-rel .t{color:var(--text-2);font-size:var(--fs-label);line-height:var(--lh-label);overflow:hidden;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical}
.pi-rel .pi-g+.pi-g{margin-left:4px}.pi-rel td.evd{font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-2);overflow-wrap:anywhere}
#piDrawer .rd-fold.pi-more{margin-top:var(--sp-2)}#piDrawer .rd-fold.pi-more>summary{width:auto;max-width:100%;white-space:normal}
#piDrawer .rd-fold.pi-more>p{margin:var(--sp-2) 0 0;font-size:var(--fs-label);line-height:var(--lh-label);color:var(--text-3);overflow-wrap:anywhere}
#piDrawer .rd-fold.pi-more>p a{color:var(--accent-text)}
.pi-cut{font:400 var(--fs-label)/16px var(--font);letter-spacing:0;text-transform:none;color:var(--warn);margin-left:6px}
/* phones and narrow windows (.rd-list turns rows into blocks under 768 px): trace row = feature | result, test | hardware, link */
@media (max-width:767px){
  #piDrawer .rd-table.rd-list.pi-rel tr{display:block}#piDrawer .rd-table.rd-list.pi-rel td{margin-top:2px}
  #piDrawer .rd-table.rd-list.pi-trace tr{grid-template-columns:minmax(0,1fr) auto}
  #piDrawer .rd-table.rd-list.pi-trace td:nth-child(1){grid-area:1/1}#piDrawer .rd-table.rd-list.pi-trace td:nth-child(5){grid-area:1/2;text-align:right}
  #piDrawer .rd-table.rd-list.pi-trace td:nth-child(3){grid-area:2/1}#piDrawer .rd-table.rd-list.pi-trace td:nth-child(4){grid-area:2/2;text-align:right}
  #piDrawer .rd-table.rd-list.pi-trace td:nth-child(2){grid-area:3/1/4/3;color:var(--text-3);font-size:var(--fs-label)}
  #piDrawer .rd-table.rd-list.pi-trace td:nth-child(2) .sub{display:inline;margin-left:6px}
  #piDrawer .rd-table.rd-list.pi-trace td:nth-child(5) .rd-chip{white-space:normal;height:auto;text-align:left}}
@media (max-width:600px){
  .pi-trail{grid-template-columns:minmax(0,1fr);gap:4px}.pi-step .q{display:none}.pi-step{flex-direction:row;flex-wrap:wrap;align-items:center;gap:2px 8px}.pi-step .k svg.g{display:none}
  .pi-trace td:first-child,.pi-trace td:nth-child(2),.pi-rel td:first-child,.pi-rel td:nth-child(2){width:auto}.pi-rel{table-layout:auto}
  .pi-drawer{left:0;width:auto;border-left:0;border-radius:0}
  .pi-x.rd-btn{margin:-4px 0 0}
  .pi-hd{padding:var(--sp-3) var(--sp-4) 0}.pi-body{padding:var(--sp-3) var(--sp-4) var(--sp-10)}
  .pi-flow{grid-template-columns:minmax(0,1fr);gap:var(--sp-3)}
  .pi-tabs{display:grid;grid-template-columns:repeat(4,minmax(0,auto));justify-content:space-between;margin:0 0 -1px;gap:0}
  .pi-tabs button{justify-content:center;padding:0 6px;font-size:var(--fs-label);gap:4px;min-width:0}
  .pi-tabs button[aria-selected="true"]::after{left:6px;right:6px}
  .pi-gt td{display:block;border-top:0;padding:2px 4px}.pi-gt tr{display:block;border-top:1px solid var(--divider);padding:4px 0}
}
@media (max-width:380px){.pi-tabs .n{display:none}}
@media (prefers-reduced-motion:reduce){.pi-drawer,.pi-drawer.on{transition:none}}
/* PI:CSS:END */
"""

JS = r"""
<!-- PI:JS:START -->
<script>
/* PR Inspector (build_pr_inspector.py, pr_inspector_ui.py). window.piOpen(key, opts) -> true when it opened.
   key: 'pr:<num>[/v1..v5|/back|/docs|/impact|/validation|/trace|/risk|/spec]' | 'bug:<signature id>' | 'reg:<index>' | 'doc:<id>'
   opts: {tab:'impact'|'validation'|'risk'|'spec', view:1..5 (risk lens; implies tab risk), dir:'back' (= validation), docs:true (= spec), focus:'<code area>'} */
(function(){
  /** @typedef {[string,string,number,number,string[],string[],string,number]} PiFile  path, status, +lines, -lines, functions, classes, area, first new line */
  const D=JSON.parse(document.getElementById('piData').textContent);
  const T=(en,vi)=>(window.I18N&&I18N.lang==='vi')?vi:en, L=a=>Array.isArray(a)?T(a[0],a[1]):(a||'');
  const hotC=a=>(a||[]).filter(c=>!c.lv||/^p[0-3]$/.test(c.lv));   // review m3: p4 (imports / config only) does not put a gate at risk
  const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
  const GH='https://github.com/LMCache/LMCache';
  const raw=s=>`<span class="obsraw">${esc(s)}</span>`, code=s=>`<code class="obsraw">${esc(s)}</code>`;
  const ext=(h,t)=>h?`<a href="${esc(h)}" target="_blank" rel="noopener">${t}</a>`:t;
  const prA=m=>`<a href="#" class="pi-pr" data-pi="pr:${esc(m)}">#${esc(m)}</a>`;
  const entA=(k,t)=>`<a href="#" class="ent-l" data-ent="${esc(k)}" role="link">${t}</a>`;
  const unk=why=>`<span class="pi-unk">${T('unknown','chưa biết')}</span> <span class="pi-why">${why}</span>`;
  const short=p=>{const a=String(p).split('/');return a.length>2?'…/'+a.slice(-2).join('/'):p;};
  const GKEY={'DCO':'dco','Check code quality':'quality','k3-unit-tests':'unit','k3-multiprocess-test':'mp','k3-multiprocess-smoke':'smoke'};
  // review 2026-11-26 P0-3: ONE vocabulary for check states, used by the merge verdict (ux_ui.py), the gate tables (chk) and
  // the flow chips. Data: build_pr_inspector.py (ck.g, head-commit rollup) and build_ops_tabs.py (rv.g, review queue);
  // stateNorm folds their spellings (run / running, cancel / cancelled, SKIPPED / NEUTRAL = ok ...).
  const stateNorm=v=>{const s=String(v==null?'':v).toLowerCase();
    return /^(ok|pass|passed|success|skip|skipped|neutral)$/.test(s)?'ok':/^(fail|failed|failure|error|timed_out|action_required|startup_failure)$/.test(s)?'fail':
      /^(cancel|cancelled|canceled|stale)$/.test(s)?'cancel':/^(run|running|pending|expected|wait|waiting|in_progress|queued|scheduled|started|creating)$/.test(s)?'running':
      /^(missing|label|bypass|draft)$/.test(s)?s:'none';};
  /** word of a state: t = text, pi = .pi-s class, ux = .ux-chip class, ic = icon, tip = tooltip; key = gate key (dco, quality, unit, mp, smoke) */
  const stateWord=(v,key)=>{const s=stateNorm(v),mp=key==='mp'||key==='smoke';
    const W={ok:[T('passed','đạt'),'ok','ok','✓'],fail:[T('failed','thất bại'),'bad','fail','✗'],cancel:[T('cancelled','đã huỷ'),'bad','fail','✗'],
      running:[T('running','đang chạy'),'wait','warn','…'],missing:[T('not reported','chưa báo'),'wait','warn','–'],
      label:[T('waits for label','chờ nhãn'),'wait','warn','◌'],bypass:[T('bypassed','bỏ qua'),'wait','warn','↷'],
      draft:[T('draft: not built','nháp: không build'),'wait','unk','◌'],
      none:[T('no result','chưa có'),'wait','unk','–']}[s];
    const tip={label:T('the MP builds start only with the label mp or full; the heavy suite then still reports green without running unless force-ci is added or the PR changes shared CI files (#6731)','build MP chỉ chạy khi có nhãn mp hoặc full; sau đó bộ nặng vẫn báo xanh mà không chạy, trừ khi thêm force-ci hoặc PR đổi file CI dùng chung (#6731)'),
      bypass:T('#6731: the heavy MP suite is skipped on ordinary PRs (green in about 5 s); k3-multiprocess-smoke is the PR signal','#6731: bộ MP nặng được bỏ qua trên PR thường (xanh sau khoảng 5 s); k3-multiprocess-smoke là tín hiệu của PR'),
      missing:T('a required check that never reported on the head commit','check bắt buộc chưa từng báo kết quả trên commit head'),cancel:T('cancelled: re-run it','đã huỷ: cần chạy lại'),none:T('no result in the local data','không có kết quả trong dữ liệu local'),
      draft:T('#6730 / #6731: k3-unit-tests and the MP pipelines build ready (non-draft) commits only','#6730 / #6731: k3-unit-tests và các pipeline MP chỉ build commit sẵn sàng (không nháp)')}[s]||'';
    return {s,t:W[0],pi:W[1],ux:W[2],ic:W[3],tip};};
  /** gate states of a PR: rv.g (review queue) and ck.g (snapshot rollup) merged key by key, ck first (it also knows draft / bypass) */
  const gstates=p=>{const o={},rv=(p&&p.rv&&p.rv.g)||{},ck=(p&&p.ck&&p.ck.g)||{};
    new Set([...Object.keys(rv),...Object.keys(ck)]).forEach(k=>{if(k[0]==='_'){o[k]=ck[k]!=null?ck[k]:rv[k];return;}
      const a=ck[k]!=null?stateNorm(ck[k]):'none',b=rv[k]!=null?stateNorm(rv[k]):'none';o[k]=a!=='none'?a:b;});
    return o;};
  // review P2-13: glossary of codes the drawer shows (queue codes, overlap levels, tiers)
  // review round 5: the Changes group of the PR (rv.v, decisions.py) wins over the snapshot state when it says more than "approved"
  const QV={unknown:['approved; GitHub had not said whether it merges at snapshot time','đã approve; lúc chụp snapshot GitHub chưa cho biết có merge được không'],mprun:['approved; MP was bypassed with the full label on: re-run MP','đã approve; MP được bỏ qua dù có nhãn full: chạy lại MP'],
    nofull:['approved; not ready for the full label','đã approve; chưa gắn nhãn full được']};
  const QW={ci_fail:['a required check failed','một check bắt buộc thất bại'],ci_missing:['a required check has not reported','một check bắt buộc chưa báo kết quả'],
    ci_run:['CI is running','CI đang chạy'],wait_full:['waits for an MP label (full, force-ci or mp)','chờ nhãn MP (full, force-ci hoặc mp)'],
    wait_review:['waits for review','chờ review'],adapt:['changes requested: the author must update','được yêu cầu sửa: tác giả cần cập nhật'],
    ready:['approved, ready to merge','đã approve, sẵn sàng merge'],conflict:['merge conflict with dev','xung đột merge với dev'],old:['older than 30 days','cũ hơn 30 ngày'],
    draft:['draft','nháp'],queue:['in the review queue','trong hàng đợi review'],running:['CI is running','CI đang chạy']};
  const LV={p0:['p0: a symbol this PR uses was removed or renamed','p0: một symbol PR này dùng đã bị xoá hoặc đổi tên'],p1:['p1: both edit the same function','p1: cả hai sửa cùng một hàm'],
    p2:['p2: edits on nearby lines','p2: sửa các dòng gần nhau'],p3:['p3: same file, different lines (check, not urgent)','p3: cùng file, khác dòng (cần xem, chưa gấp)'],p4:['p4: imports / config only','p4: chỉ import / config']};
  const tierTip=g=>(g.tiers||[]).map(t=>{const x=D.tiers[t]||{};return (x.name||t)+((x.plain||[]).length?': '+L(x.plain):'');}).join('\n')||(g.smoke?T('every ready PR (#6731), not required yet','mọi PR sẵn sàng (#6731), chưa bắt buộc'):'');
  const KINDS={lock:['lock','khoá (lock)'],thread:['thread','luồng (thread)'],async:['asyncio / await','asyncio / await'],process:['process / shared memory','process / shared memory'],
    queue:['queue','hàng đợi (queue)'],event:['event / wait','event / wait'],cuda_stream:['CUDA stream / sync','CUDA stream / sync'],atomic:['atomic','atomic'],
    sleep:['sleep','sleep'],clock:['wall clock','đồng hồ thực'],random:['random / uuid','random / uuid'],timeout:['fixed timeout','timeout cố định'],
    port:['fixed port / socket','port cố định / socket'],env:['environment variable','biến môi trường'],set_order:['set iteration order','thứ tự duyệt set'],gc:['gc / weakref','gc / weakref']};
  // the five risk lenses (old "views" 1-5): sections of the Risk tab; #e/pr/N/vK and {view:K} land on lens K
  const VIEWS=[['Feature internal','Bên trong feature'],['Among features','Giữa các feature'],['Flaky & non-deterministic','Flaky & không tất định'],['Race & concurrency','Race & đồng thời'],['Semantic conflict','Xung đột ngữ nghĩa']];
  // the one tab row (REDESIGN_SPEC.md 5.3, owner decision A-M2): old direction "Failures → cause" = Validation, old views = Risk,
  // old "RFC / FRS" button = Spec, the old flow + changed code = Impact
  const TABS=[['impact','Impact','Tác động'],['validation','Validation','Kiểm chứng'],['risk','Risk','Rủi ro'],['spec','Spec','Đặc tả']];
  const TABALIAS={impact:'impact',validation:'validation',back:'validation',trace:'validation',risk:'risk',spec:'spec',docs:'spec'};
  const SV=p=>'<svg class="g" viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';   // Lucide paths (ISC)
  const IC={check:SV('<path d="M20 6 9 17l-5-5"/>'),x:SV('<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>'),close:SV('<path d="M18 6 6 18"/><path d="m6 6 12 12"/>'),
    clock:SV('<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>'),help:SV('<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>'),
    alert:SV('<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>'),
    arrow:SV('<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>'),
    ext:SV('<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>')};
  /** v2 status chip of a check state: green = passed only; running = info; waiting / missing = attention; no data = unknown */
  const stChip=(v,key)=>{const w=stateWord(v,key);const c={ok:'pass',fail:'fail',cancel:'fail',running:'run',missing:'attn',label:'attn',bypass:'attn'}[w.s]||'unk';
    const ic={pass:IC.check,fail:IC.x,run:IC.clock,attn:IC.alert,unk:IC.help}[c];
    return `<span class="rd-chip ${c}" data-st="${w.s}"${w.tip?` title="${esc(w.tip)}"`:''}>${ic}${esc(w.t)}</span>`;};

  const root=document.getElementById('root')||document.body;
  const dr=document.createElement('aside');dr.id='piDrawer';dr.className='pi-drawer';dr.setAttribute('role','dialog');dr.setAttribute('aria-hidden','true');dr.setAttribute('aria-labelledby','piTitle');
  root.appendChild(dr);
  let cur=null,dir='fwd',view=1,focus=null,opener=null,tab='impact';

  // ---------------------------------------------------------------- model of one PR (forward direction)
  function model(n){
    const p=D.prs[n]||null, files=p?p.f:[];
    const isDoc=f=>/^docs\//.test(f[0])||/\.(md|rst|txt)$/i.test(f[0]);
    const codeF=files.filter(f=>!/^tests\//.test(f[0])&&!isDoc(f));
    const areas=[...new Set((p&&p.ar||[]).map(x=>x[0]).concat(codeF.map(f=>f[6]).filter(Boolean)))].filter(a=>D.areas[a]);
    const strong=new Set((p&&p.ar||[]).filter(x=>x[1]==='strong').map(x=>x[0]));
    areas.sort((a,b)=>(strong.has(b)-strong.has(a)));
    const cls=new Set();
    if(files.length){ if(!codeF.length) cls.add(files.some(f=>/^tests\//.test(f[0]))?'tests_only':'docs'); else codeF.forEach(f=>cls.add(f[6]&&D.areas[f[6]]?D.areas[f[6]].cls:'core')); }
    else areas.forEach(a=>cls.add(D.areas[a].cls||'core'));
    const tiers={}; cls.forEach(c=>{const C=D.classes[c]; if(C) Object.entries(C.tiers).forEach(([t,l])=>{tiers[t]=Math.min(tiers[t]||9,l);});});
    const gates={}; Object.entries(tiers).forEach(([t,l])=>{const ti=D.tiers[t]||{},j=ti.job||t,g=gates[j]||(gates[j]={name:j,tiers:[],lvl:9,req:!!ti.req});g.tiers.push(t);g.lvl=Math.min(g.lvl,l);});
    const F=[...new Set(areas.flatMap(a=>D.areas[a].F||[]))].sort();
    const gl=Object.values(gates);
    if(gl.some(g=>g.name==='k3-multiprocess-test')&&!gl.some(g=>g.name==='k3-multiprocess-smoke'))gl.push({name:'k3-multiprocess-smoke',tiers:[],lvl:1,req:false,smoke:true});   // #6731: per ready PR
    return {n,p,files,codeF,areas,strong,cls:[...cls],tiers,gates:gl,F};
  }
  const fileA=(M,f,line)=>{const p=f[0];
    if(M.p&&M.p.st==='open') return ext(`${GH}/pull/${M.n}/files`,code(short(p))+' ↗');
    return ext(`${GH}/blob/${D.head||'dev'}/${p}${line?'#L'+line:''}`,code(short(p)+(line?':'+line:''))+' ↗');};
  const chk=(s,key)=>{const w=stateWord(s,key);return `<span class="pi-s ${w.pi}" data-st="${w.s}"${w.tip?` title="${esc(w.tip)}"`:''}>${w.ic} ${esc(w.t)}</span>`;};
  const gstate=(M,name)=>M.p?gstates(M.p)[GKEY[name]]:undefined;
  /** gate row: kind = req | cond | risk | adv */
  const G=(name,kind,why)=>({name,kind,why});
  const tierTxt=g=>g.tiers.map(t=>{const x=D.tiers[t]||{};return (x.name||t)+((x.wl||[]).length?' ('+x.wl.join(', ')+')':'');}).join(' · ');
  const baseGates=M=>M.gates.map(g=>G(g.name,g.req&&g.lvl===1?'req':g.lvl===2?'cond':'adv',g.smoke?T('MP smoke: runs on every ready PR (#6731), not required yet','smoke MP: chạy trên mọi PR sẵn sàng (#6731), chưa bắt buộc'):
    T(`change class ${M.cls.join(', ')} → ${tierTxt(g)}`,`nhóm thay đổi ${M.cls.join(', ')} → ${tierTxt(g)}`)));
  const item=(html,ev,cls)=>`<li${cls?` class="${cls}"`:''}>${html}${ev?`<div class="pi-ev">${ev}</div>`:''}</li>`;
  const scanOf=p=>D.scan[p];

  // ---------------------------------------------------------------- round 6: PR -> feature -> E2E test -> result on the head commit
  // Data: D.fe (feature -> tests, next_release.F_E2E, DRAFT), D.wl (workload facts), p.jr (job rows of the PR, pr_trace.py),
  // p.tp (feature topics of the PR, next_release.TOPICS, DRAFT). One vocabulary for the result of a test on this PR:
  const TRW={pass:['passed','đạt','pass','check'],flaky:['flaky','flaky','attn','alert'],fail:['failed','thất bại','fail','x'],cancel:['cancelled','đã huỷ','attn','alert'],
    run:['running','đang chạy','run','clock'],skip:['skipped by the pipeline','pipeline bỏ qua','attn','alert'],old:['ran on an older commit','đã chạy trên commit cũ','attn','alert'],
    none:['not run','chưa chạy','attn','alert'],nodata:['no result data','không có dữ liệu kết quả','unk','help'],nomap:['no test mapped','chưa có test được ánh xạ','unk','help']};
  const TRTIP={pass:['every job of this test passed on its first attempt','mọi job của test này đạt ngay lần chạy đầu'],
    flaky:['failed, then passed on a retry of the same commit; compare the failure line before trusting it','thất bại rồi đạt khi chạy lại trên cùng commit; so dòng lỗi trước khi tin kết quả'],
    fail:['a job failed or timed out and did not pass afterwards','một job thất bại hoặc quá thời gian và sau đó không đạt'],
    cancel:['cancelled, or never started because an earlier step failed','bị huỷ, hoặc không bắt đầu vì một bước trước đó thất bại'],
    run:['running, scheduled or reserved: no result yet','đang chạy, đã xếp lịch hoặc đã giữ chỗ: chưa có kết quả'],
    skip:['Buildkite state "broken": the step was skipped by its if: rule or by the #6731 bypass','trạng thái Buildkite "broken": bước bị bỏ qua do quy tắc if: hoặc do bypass #6731'],
    old:['job rows exist for this PR, but not for its head commit','có job của PR này nhưng không phải trên commit head'],
    none:['the map expects this test; no job row for it on this commit in the export','map kỳ vọng test này; export không có job nào của nó trên commit này'],
    nodata:['no job of this PR in the export window: it was never built there, or it is outside the window','export không có job nào của PR này: PR chưa từng build trong đó, hoặc nằm ngoài cửa sổ'],
    nomap:['this feature has no row in the feature → test table (next_release.F_E2E)','feature này chưa có dòng trong bảng feature → test (next_release.F_E2E)']};
  const trChip=(st,tip)=>{const w=TRW[st]||TRW.nodata;return `<span class="rd-chip ${w[2]}" data-tr="${st}" title="${esc(L(TRTIP[st]||['',''])+(tip?'\n'+tip:''))}">${IC[w[3]]}${esc(T(w[0],w[1]))}</span>`;};
  const bkUrl=(pipe,b)=>`https://buildkite.com/lmcache/${pipe}/builds/${b}`;
  const hwWord=w=>{const x=D.wl&&D.wl[w];if(!x||x[0]==null)return `<span class="pi-unk" title="${T('GPU count not in the manifest or the job rows','số GPU không có trong manifest hay trong job')}">?</span>`;
    return `<span title="${esc(T('source','nguồn')+': '+(x[5]||''))}">${x[0]===0?'CPU':'GPU ×'+x[0]}</span>`;};
  /** the trace of one PR: features (strong code areas + strong topics) -> mapped tests -> result; plus every job that did not pass */
  function traceOf(M){const p=M.p||{},jr=p.jr||null,W=(jr&&jr.w)||{},OLD=(jr&&jr.old)||{},FE=D.fe||{},TP=D.topics||{};
    const codeA=new Set(M.codeF.map(f=>f[6]).filter(Boolean)),sA=M.areas.filter(a=>M.strong.has(a)||codeA.has(a)),via={};
    sA.forEach(a=>(D.areas[a].F||[]).forEach(f=>(via[f]=via[f]||[]).push({k:'area',a})));
    Object.entries(p.tp||{}).forEach(([t,v])=>{const f=(TP[t]||[])[0];if(f&&v[0]==='strong'&&!via[f])via[f]=[{k:'topic',t,ev:v[1]}];});
    const Fs=Object.keys(via).sort(),weakF=[...new Set(M.areas.filter(a=>!sA.includes(a)).flatMap(a=>D.areas[a].F||[]))].filter(f=>!via[f]).sort();
    const res=(pipe,w)=>{const x=(W[pipe]||{})[w];if(x)return {st:x[0],n:x[1],rt:x[2],b:jr.b[pipe]};
      const o=(OLD[pipe]||{})[w];if(o)return {st:'old',was:o[0],b:jr.ob[pipe],sha:jr.osha};return {st:jr?'none':'nodata'};};
    const rows=[],seen=new Set();
    Fs.forEach(f=>{const ts=FE[f]||[];if(!ts.length){rows.push({f,via:via[f],st:'nomap'});return;}
      ts.forEach(([pipe,w,conf])=>{seen.add(pipe+'/'+w);rows.push(Object.assign({f,via:via[f],pipe,w,conf},res(pipe,w)));});});
    let otherPass=0;
    Object.entries(W).forEach(([pipe,ws])=>Object.entries(ws).forEach(([w,x])=>{if(seen.has(pipe+'/'+w))return;
      if(w==='unit_tests'||x[0]!=='pass')rows.push({f:null,unit:w==='unit_tests',pipe,w,st:x[0],n:x[1],rt:x[2],b:jr.b[pipe]});else otherPass++;}));
    const RANK={fail:0,flaky:1,cancel:2,skip:3,old:4,none:5,run:6,nodata:7,nomap:8,pass:9};
    const cnt={};rows.forEach(r=>{cnt[r.st]=(cnt[r.st]||0)+1;});
    return {rows,Fs,weakF,via,jr,cnt,otherPass,tests:rows.filter(r=>r.w&&!r.unit).length,RANK,attn:rows.some(r=>r.st!=='pass')};}
  const stCount=(cnt,keys)=>keys.filter(k=>cnt[k]).map(k=>`${cnt[k]} ${T(TRW[k][0],TRW[k][1])}`);
  function traceHtml(M){const tr=traceOf(M),jr=tr.jr,p=M.p||{};
    const viaCell=r=>{if(!r.f)return r.unit?`${T('every ready PR','mọi PR sẵn sàng')}<span class="sub">Buildkite</span>`:`${T('ran on this PR','đã chạy trên PR này')}<span class="sub">Buildkite</span>`;
      const v=r.via[0];if(v.k==='topic'){const e=v.ev[0]||['',''];return `${T('topic','chủ đề')} ${raw((D.topics[v.t]||[])[1]||v.t)}<span class="sub">${evWord(e)} · ${T('topic table (draft)','bảng chủ đề (nháp)')}</span>`;}
      const fs=M.codeF.filter(f=>r.via.some(x=>x.a===f[6])).map(f=>f[0]);
      return `<span title="${esc(fs.slice(0,8).join('\n'))}">code area ${r.via.map(x=>raw(x.a)).join(', ')}</span><span class="sub">${T('path rule · draft map','quy tắc đường dẫn · map nháp')}</span>`;};
    const fCell=(r,first)=>{if(!r.f)return r.unit?`<span class="pi-why">${T('all code areas','mọi code area')}</span>`:`<span class="pi-unk">${T('no feature mapped','chưa ánh xạ feature')}</span>`;
      const x=D.F[r.f]||{};return `<span class="rd-tag mono" title="${esc(x.gate?T('Recommended gate (xlsx)','Gate đề xuất (xlsx)')+': '+x.gate:'')}">${esc(r.f)}</span>${first?raw(x.name||''):''}`;};
    const tCell=r=>{if(!r.w)return '<span class="pi-why">–</span>';const b=r.b?ext(bkUrl(r.pipe,r.b),raw(r.pipe+' #'+r.b)+' ↗'):raw(r.pipe);
      return `${code(r.w)}<span class="sub" title="${esc(((D.wl||{})[r.w]||[])[2]||'')}">${b}${r.f?' · '+(r.conf?T('confirmed','đã xác nhận'):`<span class="pi-draft" style="margin:0">${T('draft','nháp')}</span>`):''}</span>`;};
    const rCell=r=>{const wl=(D.wl||{})[r.w]||[],hist=wl[3]!=null&&wl[4]?T(`30-day history of this workload: fails first try ${wl[3]}% of ${wl[4]} runs`,`lịch sử 30 ngày của workload này: lỗi lần đầu ${wl[3]}% trong ${wl[4]} lần chạy`):'';
      const sub=r.st==='flaky'?T(`failed, passed on retry ${r.rt||1}`,`thất bại, đạt ở lần chạy lại ${r.rt||1}`):r.st==='old'?`${T(TRW[r.was][0],TRW[r.was][1])} ${T('on','trên')} ${code(r.sha)}`:
        r.unit&&r.st==='pass'?T('job result; per-test results are not collected','kết quả cấp job; chưa thu kết quả từng test'):r.st==='fail'&&r.rt?T(`still failing after ${r.rt} retr${r.rt>1?'ies':'y'}`,`vẫn lỗi sau ${r.rt} lần chạy lại`):'';
      return trChip(r.st,hist)+(sub?`<span class="sub">${sub}</span>`:'');};
    const row=(r,i,a)=>`<tr data-tr-row="${r.st}"${r.w?` data-w="${esc(r.w)}"`:''}><td>${fCell(r,!i||a[i-1].f!==r.f)}</td><td>${viaCell(r)}</td><td>${tCell(r)}</td><td>${r.w?hwWord(r.w):'<span class="pi-why">–</span>'}</td><td>${rCell(r)}</td></tr>`;
    const head=`<thead><tr><th>Feature</th><th>${T('Linked by','Nối qua')}</th><th>${T('Test / job','Test / job')}</th><th>${T('Runs on','Chạy trên')}</th><th>${jr?(jr.hk?T('Result on head','Kết quả trên head'):T('Result on last built commit','Kết quả trên commit build gần nhất'))+' '+code(jr.sha):T('Result','Kết quả')}</th></tr></thead>`;
    // small table: every row; else the rows that need attention first, the rest folded
    const all=tr.rows,MAXV=6;let vis=all,rest=[];
    if(all.length>MAXV){const hot=all.filter(r=>r.st!=='pass'&&r.st!=='nomap').sort((a,b)=>tr.RANK[a.st]-tr.RANK[b.st]);vis=hot.slice(0,MAXV);rest=all.filter(r=>!vis.includes(r));}
    const nF=tr.Fs.length,scope=nF===1?T('within one feature','trong một feature')+' · '+tr.Fs[0]:nF>1?T(`across ${nF} features`,`xuyên ${nF} feature`):T('no feature mapped','chưa ánh xạ feature');
    const rc={};rest.forEach(r=>{rc[r.st]=(rc[r.st]||0)+1;});
    const restSum=[...stCount(rc,['fail','flaky','cancel','skip','old','none','run','nodata','pass']),rc.nomap?T(`${rc.nomap} feature${rc.nomap>1?'s':''} with no test mapped`,`${rc.nomap} feature chưa có test`)+' ('+rest.filter(r=>r.st==='nomap').map(r=>r.f).join(' ')+')':'',
      tr.otherPass?T(`${tr.otherPass} other job${tr.otherPass>1?'s':''} passed`,`${tr.otherPass} job khác đạt`):''].filter(Boolean);
    const note=`<p>${T('Expected = the feature → test table (draft, next_release.F_E2E). The MP pipeline runs all of its workloads or none. A job that failed, flaked, was cancelled or was skipped is always listed, also with no feature mapped.','Kỳ vọng = bảng feature → test (nháp, next_release.F_E2E). Pipeline MP chạy tất cả workload hoặc không chạy gì. Job thất bại, flaky, bị huỷ hoặc bị bỏ qua luôn được liệt kê, kể cả khi chưa ánh xạ feature.')} `+
      `${T('Job results','Kết quả job')}: ${code((D.jr_src||'P1')+'/jobs_all_30d.csv + jobs_extra_30d.csv')}, ${esc(String(D.jr_from||'?').slice(0,10))} → ${esc(String(D.jr_at||'?').slice(0,16).replace('T',' '))} UTC.`+
      (tr.weakF.length?` ${T('Reached through tests only (not traced)','Chỉ chạm qua test (không truy vết)')}: ${tr.weakF.map(esc).join(' ')}.`:'')+`</p>`;
    const fold=`<details class="rd-fold pi-more" data-pi-fold="trace"><summary>${restSum.length?esc(restSum.join(' · '))+' · ':''}${T('how to read this table','cách đọc bảng này')}</summary>`+
      (rest.length?`<table class="rd-table rd-list pi-trace"><tbody>${rest.map(row).join('')}</tbody></table>`:'')+note+`</details>`;
    const empty=!all.length?`<p class="pi-lead">${!M.files.length&&!M.areas.length?unk(T('no file list and no code area for this PR: nothing to trace','không có danh sách file và code area của PR này: không có gì để truy vết')):
      jr?T('No feature is mapped for this change, and every job on this commit passed.','Thay đổi này chưa ánh xạ feature nào, và mọi job trên commit này đều đạt.'):trChip('nodata')+' '+T('No feature is mapped for this change.','Thay đổi này chưa ánh xạ feature nào.')}</p>`:'';
    return `<section class="pi-sec" data-pi-sec="trace" id="piTrace"><h4>${T('Feature → E2E test','Feature → test E2E')} <span class="rd-chip${nF>1?' attn':''}" data-tr-scope="${nF}">${esc(scope)}</span><span class="pi-draft">${T('draft map','map nháp')}</span></h4>`+
      (vis.length?`<table class="rd-table rd-list pi-trace" data-pi-trace="main">${head}<tbody>${vis.map(row).join('')}</tbody></table>`:empty)+fold+`</section>`;}
  /** evidence item of a topic ([kind, text]) as words: title, symbol (file:function), home / path / doc / test (a path), tsym (a test name) */
  const evWord=e=>{const k=e[0],v=String(e[1]||''),fs=v.split(':');
    return k==='title'?`${T('title','tiêu đề')} “${raw(v)}”`:k==='symbol'?`${T('edits','sửa')} ${code(fs[1]||v)} ${T('in','trong')} ${code(fs[0])}`:k==='tsym'?`${T('test name','tên test')} ${code(fs[1]||v)}`:
      k==='home'?`${T('edits','sửa')} ${code(short(v))}`:k==='doc'?`${T('doc','tài liệu')} ${code(short(v))}`:k==='test'?`test ${code(short(v))}`:`${T('path','đường dẫn')} ${code(short(v))}`;};
  /** features of a PR for the trail and the critical path: F-ids of its code areas plus the F of its strong topics */
  const allF=M=>[...new Set(M.F.concat(Object.entries((M.p&&M.p.tp)||{}).filter(([,v])=>v[0]==='strong').map(([t])=>(D.topics[t]||[])[0]).filter(Boolean)))].sort();
  function journeyPos(F){const out=[];(D.journeys||[]).forEach(j=>{const st=[];j.f.forEach((s,i)=>{if((s||[]).some(f=>F.includes(f)))st.push(i+1);});if(st.length)out.push([j.id,st,j.name]);});return out;}
  // Impact, first element: the path through the three views. Each step = the question it answers + this PR's answer.
  function trailHtml(M){const tr=traceOf(M),F=allF(M),jp=journeyPos(F),nA=M.areas.length;
    const a1=F.length?`${F.slice(0,3).join(' ')}${F.length>3?' +'+(F.length-3):''} · ${T(`${nA} code area${nA===1?'':'s'}`,`${nA} code area`)}`:T('no feature mapped','chưa ánh xạ feature');
    const SH={skip:['skipped','bị bỏ qua'],old:['on an older commit','trên commit cũ'],nodata:['no result data','không có dữ liệu']};   // short words: the answer stays on one line
    const extra=[...['fail','flaky','cancel','skip','old','none','run','nodata'].filter(k=>tr.cnt[k]).map(k=>`${tr.cnt[k]} ${SH[k]?T(SH[k][0],SH[k][1]):T(TRW[k][0],TRW[k][1])}`),tr.cnt.nomap?T(`${tr.cnt.nomap} without a test`,`${tr.cnt.nomap} chưa có test`):''].filter(Boolean);
    const a2=[T(`${tr.tests} test${tr.tests===1?'':'s'}`,`${tr.tests} test`),...extra.slice(0,2),extra.length>2?'+'+(extra.length-2):''].filter(Boolean).join(' · ');
    const a3=!jp.length?T('not on a critical-path journey','không nằm trên hành trình critical path'):jp.length===1?T(`journey ${jp[0][0]} · step${jp[0][1].length>1?'s':''} ${jp[0][1].join(', ')}`,`hành trình ${jp[0][0]} · bước ${jp[0][1].join(', ')}`):
      jp.length===2?T('journeys ','hành trình ')+jp.map(x=>`${x[0]} (${x[1].join(', ')})`).join(' · '):T(`journeys ${jp.map(x=>x[0]).join(', ')} · ${jp.reduce((n,x)=>n+x[1].length,0)} steps`,`hành trình ${jp.map(x=>x[0]).join(', ')} · ${jp.reduce((n,x)=>n+x[1].length,0)} bước`);
    const hot2=tr.rows.some(r=>r.st!=='pass');
    const step=(i,k,name,q,a,attn,cur_)=>`<button type="button" class="pi-step${attn?' attn':''}" data-pi-step="${k}"${cur_?' aria-current="step"':''}><span class="k"><b>${i}</b>${name}${IC.arrow}</span><span class="q">${q}</span><span class="a">${attn?'⚠ ':''}${esc(a)}</span></button>`;
    return `<nav class="pi-trail" id="piTrail" aria-label="${T('Path through the views','Lối đi qua các view')}">`+
      step(1,'map','Features',T('Which features does it affect?','PR này ảnh hưởng feature nào?'),a1,false,!hot2)+
      step(2,'trace','Feature matrix',T('Which tests cover them?','Test nào bao phủ chúng?'),a2,hot2,hot2)+
      step(3,'cp','Critical path',T('What must pass before release?','Phải đạt gì trước khi release?'),a3,false,false)+`</nav>`;}
  // Risk lens 2: related PRs with the reason. code = shared file / function (p.oc); feature = same topic (p.fr, no shared
  // file needed); build = one PR names a CI build of the other (p.bx). Weak signals are folded.
  function relatedOf(M){const p=M.p||{},R=new Map(),me=+M.n;
    const get=m=>{m=+m;let r=R.get(m);if(!r){r={m,code:null,feat:[],bx:[]};R.set(m,r);}return r;};
    (p.oc||[]).forEach(c=>{get(c.m).code=c;});(p.fr||[]).forEach(([m,t])=>get(m).feat.push(t));(p.bx||[]).forEach(b=>get(b[1]).bx.push(b));
    const rk=r=>r.bx.length?0:r.code&&r.code.funcs.length?1:r.code&&r.feat.length?2:r.code?4:3;
    const L0=[...R.values()].filter(r=>r.m!==me).map((r,i)=>Object.assign(r,{i})).sort((a,b)=>rk(a)-rk(b)||a.i-b.i);
    // a cited build, the same function, code + feature first; then feature-only and same-file-only rows take turns: the
    // same-file rows are also in the Semantic conflict lens, a feature relation is shown nowhere else
    const top=L0.filter(r=>rk(r)<3),fe_=L0.filter(r=>rk(r)===3),co=L0.filter(r=>rk(r)===4),rows=top.slice();
    for(let i=0;i<Math.max(fe_.length,co.length);i++){if(fe_[i])rows.push(fe_[i]);if(co[i])rows.push(co[i]);}
    const inR=new Set(rows.map(r=>r.m)),weak=(p.fw||[]).filter(x=>!inR.has(x[0])),wk=new Set(weak.map(x=>x[0]));
    const area=[...new Set(M.areas.flatMap(a=>D.areas[a].open||[]))].filter(m=>m!==me&&!inR.has(m)&&!wk.has(m));
    const areaN=M.areas.reduce((s,a)=>s+Math.max(0,(D.areas[a].nopen||0)-(D.areas[a].open||[]).length),0);
    return {rows,weak,area,areaN,more:Math.max(0,(p.ocn||0)-(p.oc||[]).length)+Math.max(0,(p.frn||0)-(p.fr||[]).length)};}
  function relatedHtml(M){const p=M.p||{},R=relatedOf(M),SHOW=5,TP=D.topics||{};
    const prT=m=>{const o=D.prs[m]||{};return `${prA(m)}${o.st&&o.st!=='open'?` <span class="pi-why">${esc({draft:T('draft','nháp'),merged:T('merged','đã merge'),closed:T('closed','đã đóng')}[o.st]||o.st)}</span>`:''}<span class="t obsraw" title="${esc(o.t||'')}">${esc(o.t||'')}</span>`;};
    const chips=r=>[r.bx.length?`<span class="pi-g adv" data-rel="build" title="${T('one PR names a CI build of the other','một PR nhắc tới một build CI của PR kia')}">${T('CI build','build CI')}</span>`:'',
      r.code?`<span class="pi-g req" data-rel="code" title="${T('both edit the same file or function','cả hai sửa cùng file hoặc cùng hàm')}">code</span>`:'',
      r.feat.length?`<span class="pi-g cond" data-rel="feature" title="${T('same feature topic (topic table, draft)','cùng chủ đề feature (bảng chủ đề, nháp)')}">feature</span>`:''].join('');
    const evid=r=>{const out=[];
      r.bx.forEach(b=>{const cited=b[0]==='cited',where=b[6]==='diff'?T('in a line it adds to','trong một dòng nó thêm vào')+' '+code(short(b[7])):b[6]==='message'?T('in its commit message','trong commit message'):T('in its title','trong tiêu đề');
        out.push((cited?T(`#${r.m} names build`,`#${r.m} nhắc tới build`):T('this PR names build','PR này nhắc tới build'))+' '+ext(bkUrl(b[2],b[3]),raw(b[2]+' #'+b[3])+' ↗')+' '+(cited?T('of this PR','của PR này'):T(`of #${r.m}`,`của #${r.m}`))+' '+where+
          (b[4]?' · '+code(b[4])+' '+T(`was ${TRW[b[5]][0]} there`,`${TRW[b[5]][1]} ở build đó`):''));});
      if(r.code){const c=r.code,fn=c.funcs[0],ff=fn&&(M.files.find(f=>c.files.includes(f[0])&&f[4].includes(fn))||[])[0];
        out.push(fn?T('both edit','cả hai sửa')+' '+code(fn+'()')+' '+T('in','trong')+' '+code(short(ff||c.files[0]))+(c.funcs.length>1?' +'+(c.funcs.length-1):''):T('same file','cùng file')+' '+code(short(c.files[0]))+(c.files.length>1?' +'+(c.files.length-1):''));}
      r.feat.forEach(t=>{const tp=((D.prs[r.m]||{}).tp||{})[t],ev=tp?tp[1]:[];
        out.push(raw((TP[t]||[])[1]||t)+' ('+esc((TP[t]||[])[0]||'')+'): '+ev.filter(e=>e[0]!=='tsym').slice(0,2).map(evWord).join(' · ')+(r.code?'':' · '+T('no shared file','không chung file')));});
      return out.join('<br>');};
    const row=r=>`<tr data-rel-pr="${r.m}"><td>${prT(r.m)}</td><td>${chips(r)}</td><td class="evd">${evid(r)}</td></tr>`;
    const vis=R.rows.slice(0,SHOW),rest=R.rows.slice(SHOW),nMore=rest.length+R.more;
    const links=ms=>ms.map(m=>`<span title="${esc((D.prs[m]||{}).t||'')}">${prA(m)}</span>`).join(' ');
    const sum=[nMore?T(`${nMore} more`,`${nMore} PR khác`):'',R.weak.length?T(`${R.weak.length} weak feature signal`,`${R.weak.length} tín hiệu feature yếu`):'',
      R.area.length?T(`${R.area.length}${R.areaN?'+':''} same code area only`,`${R.area.length}${R.areaN?'+':''} chỉ cùng code area`):''].filter(Boolean);
    const cmp=(D.tpm||{}).compared,ocm=(D.ocm||{}).compared;
    const fold=`<details class="rd-fold pi-more" data-pi-fold="related"><summary>${sum.length?esc(sum.join(' · '))+' · ':''}${T('how PRs are related','cách xác định liên quan')}</summary>`+
      (rest.length?`<table class="rd-table rd-list pi-rel"><tbody>${rest.map(row).join('')}</tbody></table>`:'')+
      (R.more?`<p>${T(`${R.more} more related PRs are not stored (each PR keeps its closest pairs).`,`${R.more} PR liên quan khác không được lưu (mỗi PR giữ các cặp gần nhất).`)}</p>`:'')+
      (R.weak.length?`<p data-rel-weak><b>${T('Weak feature signal','Tín hiệu feature yếu')}</b> (${T('a test name or one incidental path, not counted as related','tên test hoặc một đường dẫn tình cờ, không tính là liên quan')}): ${R.weak.map(([m,t])=>{const tp=((D.prs[m]||{}).tp||{})[t],e=tp&&tp[1][0];return `<span title="${esc((D.prs[m]||{}).t||'')}">${prA(m)}</span>${e?' '+evWord(e):''}`;}).join(' · ')}</p>`:'')+
      (R.area.length?`<p data-rel-area><b>${T('Same code area only','Chỉ cùng code area')}</b> (${T('path rule, no shared file, no feature evidence','quy tắc đường dẫn, không chung file, không có bằng chứng feature')}${R.areaN?T(`; ${R.areaN} more not listed`,`; còn ${R.areaN} PR không liệt kê`):''}): ${links(R.area)}</p>`:'')+
      `<p>${T(`code = same file or function among the ${ocm!=null?ocm:''} open non-draft PRs with a patch. feature = topic table (draft, next_release.TOPICS): title, edited function names, paths; ${cmp!=null?cmp:''} open and draft PRs compared. CI build = a PR names a build of the other in its title, commit message or added lines (PR descriptions and comments are not collected).`,
        `code = cùng file hoặc cùng hàm trong ${ocm!=null?ocm:''} PR mở không nháp có patch. feature = bảng chủ đề (nháp, next_release.TOPICS): tiêu đề, tên hàm bị sửa, đường dẫn; đã so ${cmp!=null?cmp:''} PR mở và nháp. Build CI = một PR nhắc tới build của PR kia trong tiêu đề, commit message hoặc dòng thêm vào (chưa thu mô tả và bình luận của PR).`)}</p></details>`;
    const mine=Object.entries(p.tp||{}).filter(([,v])=>v[0]==='strong').map(([t,v])=>`${raw((TP[t]||[])[1]||t)} (${esc((TP[t]||[])[0]||'')}): ${evWord(v[1][0])}`).join(' · ');
    const hd=T(`Related PRs (${R.rows.length+R.more})`,`PR liên quan (${R.rows.length+R.more})`)+(mine?` <span class="pi-why">· ${T('this PR','PR này')}: ${mine}</span>`:'');
    const none=p.st==='open'||p.st==='draft'?T(`No related PR among the ${cmp!=null?cmp:''} open and draft PRs compared.`,`Không có PR liên quan trong ${cmp!=null?cmp:''} PR mở và nháp đã so.`):T('No related PR found: only open and draft PRs are compared by code and by feature.','Không thấy PR liên quan: chỉ PR mở và nháp được so theo code và theo feature.');
    return item(vis.length?hd:none,(vis.length?`<table class="rd-table rd-list pi-rel" data-pi-rel="main"><tbody>${vis.map(row).join('')}</tbody></table>`:'')+fold);}

  // ---------------------------------------------------------------- the 5 views: findings (evidence or unknown), checklist, gates
  // Impact tab: what the PR changes, grouped by code area (the findings of the old view 1)
  function changedItems(M){const I=[];
    if(!M.files.length) I.push(item(T('Changed files and functions','File và hàm thay đổi')+': '+unk(M.p&&M.p.st==='open'?T("file list not loaded for this PR (outside today's sample of 100 open PRs)",'chưa nạp danh sách file của PR này (nằm ngoài mẫu 100 PR đang mở hôm nay)'):T('no diff in local data (merge commit not in the local clone)','không có diff trong dữ liệu local (merge commit không có trong clone local)'))));
    else{const by={};M.files.forEach(f=>{const a=/^tests\//.test(f[0])?'tests':(f[6]&&D.areas[f[6]]?f[6]:(/^docs\/|\.md$/.test(f[0])?'docs':'other'));(by[a]=by[a]||[]).push(f);});
      const order=[...M.areas.filter(a=>by[a]),...Object.keys(by).filter(a=>!M.areas.includes(a))];
      order.forEach(a=>{const A=D.areas[a],fs=by[a];
        const head=A?`<b>${raw(A.t)}</b> <span class="pi-why">(${esc(a)} · ${T('class','nhóm')} ${esc(A.cls)})</span> ${(A.F||[]).map(f=>`<span class="pi-chip${focus===a?' focus':''}">${esc(f)}</span>`).join('')}`   /* review 3: "F map: draft" is said once, in the tab footer, not on every area row */
          :`<b>${a==='tests'?T('Tests','Test'):a==='docs'?T('Docs','Tài liệu'):T('Other files','File khác')}</b>`;
        // round 5 (visual): a compact file table - path, ±lines, then the functions / classes folded per file
        const sym=f=>{const n=f[4].length,c=f[5].length;if(!n&&!c)return '';
          const lab=[n?T(`${n} function${n>1?'s':''}`,`${n} hàm`):'',c?T(`${c} class${c>1?'es':''}`,`${c} lớp`):''].filter(Boolean).join(' · ');
          return `<details class="pi-fx"><summary>${lab}</summary>${f[4].map(code).join(' ')}${n&&c?' · ':''}${f[5].map(code).join(' ')}</details>`;};
        const body=`<table class="pi-ftab"><tbody>${fs.map(f=>`<tr><td class="p">${fileA(M,f,(scanOf(f[0])&&scanOf(f[0]).d&&f[4][0]&&scanOf(f[0]).d[f[4][0]])||f[7])}</td><td class="pi-num"><span class="add">+${f[2]}</span> <span class="del">−${f[3]}</span></td><td class="fx">${sym(f)}</td></tr>`).join('')}</tbody></table>`;
        I.push(item(head,body,focus===a?'focus':''));});}
    return I;}
  // review m1: tests edited = entity edges, else the test files in this PR's own file list
  const TESTF=/(^|\/)tests?\/|(^|\/)test_[^/]*\.py$|_test\.(py|rs|cc|cpp)$/;
  const testsOf=M=>((M.p&&M.p.te)||[]).length?M.p.te:(M.files||[]).filter(f=>TESTF.test(f[0])).map(f=>'test:'+f[0]);
  // Validation tab: tests edited by the PR and the command to run them
  function testItems(M){const I=[],te=testsOf(M);
    I.push(te.length?item(T(`Tests edited by this PR (${te.length})`,`Test được PR này sửa (${te.length})`),te.slice(0,12).map(t=>entA(t,code(short(t.slice(5))))).join(' ')):
      item(!M.files.length?unk(T('No file list for this PR: what it changes is not known here.','Không có danh sách file của PR này: chưa biết PR đổi gì.')):M.codeF.length?T('No test file was edited in this PR.','PR này không sửa file test nào.'):T('No code outside tests and docs changed.','Không đổi code ngoài test và tài liệu.'),M.files.length?(M.p.st==='open'?ext(`${GH}/pull/${M.n}/files`,T('Files','File')+' ↗'):code('git show '+(M.p.sha||''))):unk(T('no file list','không có danh sách file'))));
    {const tp=te.map(t=>t.slice(5)).filter(x=>/\.py$/.test(x)).slice(0,10);   // round 2 F10: which tests to run locally for this PR
      if(tp.length)I.push(item(T('Run these tests before you push','Chạy các test này trước khi push'),`<code class="obsraw">pytest -q ${tp.map(esc).join(' ')}</code> <button type="button" class="rd-btn sm" data-ux-copy="pytest -q ${esc(tp.join(' '))}">${T('Copy','Sao chép')}</button>`));}
    return I;}
  // Risk lens 1 (feature internal): the contract of every edited function / class; the files themselves are on Impact
  function v1(M){const I=[],C=[],GS=baseGates(M),te=testsOf(M);
    const fns=[...new Set(M.codeF.flatMap(f=>f[4]))],cls=[...new Set(M.codeF.flatMap(f=>f[5]))];
    if(!M.files.length) I.push(item(T('Edited functions and classes','Hàm và lớp bị sửa')+': '+unk(M.p&&M.p.st==='open'?T("file list not loaded for this PR (outside today's sample of 100 open PRs)",'chưa nạp danh sách file của PR này (nằm ngoài mẫu 100 PR đang mở hôm nay)'):T('no diff in local data (merge commit not in the local clone)','không có diff trong dữ liệu local (merge commit không có trong clone local)'))));
    else if(!fns.length&&!cls.length) I.push(item(M.codeF.length?T('No named function or class is edited (module-level or config lines only).','Không sửa hàm hay lớp có tên (chỉ dòng cấp module hoặc config).'):T('No code outside tests and docs changed.','Không đổi code ngoài test và tài liệu.'),`<button type="button" class="pi-btn" data-pi-tab="impact">${T('Changed code','Code thay đổi')} →</button>`));
    else I.push(item(T(`Edited code whose contract must hold: ${fns.length} function(s), ${cls.length} class(es) in ${M.areas.length||1} code area(s)`,`Code bị sửa phải giữ hợp đồng: ${fns.length} hàm, ${cls.length} lớp trong ${M.areas.length||1} code area`),
      fns.slice(0,10).map(code).join(' ')+(cls.length?' · '+T('classes','lớp')+': '+cls.slice(0,6).map(code).join(' '):'')+` <button type="button" class="pi-btn" data-pi-tab="impact">${T('Changed code','Code thay đổi')} →</button>`,M.areas.includes(focus)?'focus':''));
    if(M.files.length) I.push(item(te.length?T(`Tests edited by this PR: ${te.length}`,`Test được PR này sửa: ${te.length}`):T('No test file was edited in this PR.','PR này không sửa file test nào.'),`<button type="button" class="pi-btn" data-pi-tab="validation">${T('Validation','Kiểm chứng')} →</button>`));
    const fn=fns.slice(0,6);
    C.push(T('Each edited function keeps its contract: inputs, return value, errors raised, side effects.','Mỗi hàm bị sửa giữ nguyên hợp đồng: đầu vào, giá trị trả về, lỗi ném ra, tác dụng phụ.'));
    if(fn.length) C.push(T(`Who calls ${fn.join(', ')}? Were those callers checked or tested?`,`Ai gọi ${fn.join(', ')}? Các chỗ gọi đó đã được xem hoặc test chưa?`));
    if(M.codeF.length&&!te.length) C.push(T('No test was edited: ask for a test that fails without this change.','Không sửa test nào: yêu cầu một test lỗi khi không có thay đổi này.'));
    if(M.codeF.some(f=>f[5].length)) C.push(T('A class changed: check its subclasses and every place it is constructed.','Một lớp thay đổi: kiểm tra lớp con và mọi chỗ khởi tạo nó.'));
    if(M.areas.some(a=>['cli','http','frontend'].includes(a))) C.push(T('User-visible behaviour (CLI, HTTP API) changed: is it in the release note?','Hành vi người dùng thấy (CLI, HTTP API) thay đổi: đã có trong release note chưa?'));
    return {I,C,G:GS};}

  function v2(M){const I=[],C=[],GS=[];
    if(!M.areas.length) I.push(item(T('Features touched','Feature bị chạm')+': '+unk(T('no code area for this PR in local data','không có code area cho PR này trong dữ liệu local'))));
    else I.push(item(M.areas.length>1?T(`Touches ${M.areas.length} code areas: a cross-feature change.`,`Chạm ${M.areas.length} code area: thay đổi xuyên feature.`):T('Touches one code area.','Chạm một code area.'),
      M.areas.map(a=>entA('feature:'+a,raw(D.areas[a].t))).join(' · ')));
    // round 6: one line for the features (was one item per F with its journey text, and the xlsx gate text as a CI gate row);
    // the journey positions are step 3 of the trail, the tests are the trace table of Validation
    if(M.F.length){const tip=f=>{const x=D.F[f]||{},pos=journeyPos([f]).map(j=>`${j[0]} ${j[2]}: ${j[1].join(', ')}`).join(' | ');
        return [x.name||'',x.dep?T('hands on','chuyển tiếp')+': '+x.dep:'',pos?T('journey steps','bước hành trình')+' '+pos:T('not on a critical-path journey','không nằm trên hành trình critical path')].filter(Boolean).join('\n');};
      I.push(item(`${T('Features','Feature')} <span class="pi-draft">${T('draft map','map nháp')}</span> `+M.F.map(f=>`<span class="pi-chip" tabindex="0" title="${esc(tip(f))}">${esc(f)}</span>`).join(''),
        `<button type="button" class="pi-btn" data-pi-step="trace">${T('Feature → E2E test','Feature → test E2E')} →</button> <button type="button" class="pi-btn" data-pi-step="cp">Critical path →</button> ${code(D.cp_src||'LMCache_CPU_GPU_Feature_Matrix.xlsx')}`));
      M.F.forEach(f=>{const x=D.F[f]||{};if(x.dep) C.push(T(`${f}: does the change alter what it hands on (${x.dep})?`,`${f}: thay đổi có làm khác dữ liệu nó chuyển đi (${x.dep}) không?`));});}
    I.push(relatedHtml(M));
    I.push(item(T('Import / call links between features','Liên kết import / gọi hàm giữa các feature')+': '+unk(T('no import graph is built from local data yet','chưa dựng đồ thị import từ dữ liệu local'))));
    if(M.areas.length>1) C.push(T('Which feature owns the behaviour change? Split the PR if two features change independently.','Feature nào sở hữu thay đổi hành vi? Tách PR nếu hai feature thay đổi độc lập.'));
    C.push(T('Run the paired CPU / GPU check named for each feature before merge.','Chạy check CPU / GPU đi cặp của từng feature trước khi merge.'));
    const wait=M.p&&M.p.rv&&/wait_full/.test(M.p.rv.sub||'');
    M.gates.filter(g=>g.lvl===2).forEach(g=>GS.push(G(g.name,wait?'risk':'cond',wait?T('conditional suite has not run yet (waits for the label full, force-ci or mp)','bộ có điều kiện chưa chạy (chờ nhãn full, force-ci hoặc mp)'):T(`conditional for tiers ${g.tiers.join(', ')}`,`có điều kiện cho tier ${g.tiers.join(', ')}`))));
    if(!GS.length) GS.push(...baseGates(M));
    return {I,C,G:GS};}

  function hitsOf(M,cat){const out=[],none=[],miss=[];
    M.files.forEach(f=>{if(Array.isArray(f[8])){const ad=f[8].filter(x=>x[0]===cat);if(ad.length)out.push({f,inEd:ad,other:[],added:true});else none.push(f[0]);return;}   // round 2 F4: the PR's own added lines
      const s=scanOf(f[0]);if(!s){if(!/\.(md|rst|txt|ya?ml|json|toml|cfg|ini|sh)$/i.test(f[0]))miss.push(f[0]);return;}
      const h=(s.h||[]).filter(x=>x[0]===cat);if(!h.length){none.push(f[0]);return;}
      const inEd=h.filter(x=>f[4].includes(x[3])||f[5].includes(x[3]));out.push({f,inEd,other:h.filter(x=>!inEd.includes(x))});});
    return {out,none,miss};}
  const allAdded=M=>M.files.length>0&&M.files.every(f=>Array.isArray(f[8]));
  const kindsOf=hs=>[...new Set(hs.map(x=>x[1]))].map(k=>L(KINDS[k]||[k,k]));

  function v3(M){const I=[],C=[],GS=[];const H=hitsOf(M,'n');
    H.out.forEach(({f,inEd,other,added})=>{const hs=inEd.length?inEd:other;const fn=[...new Set(hs.map(x=>x[3]).filter(Boolean))];
      I.push(item((inEd.length?T('Heuristic scan (text match, may hit comments): edited code mentions ','Quét heuristic (so khớp chữ, có thể trúng comment): code bị sửa nhắc tới '):T('Heuristic scan: same file (not the edited lines) mentions ','Quét heuristic: cùng file (không phải dòng bị sửa) nhắc tới '))+kindsOf(hs).join(', ')+(fn.length?' '+T('in','trong')+' '+fn.slice(0,4).map(code).join(' '):''),
        hs.slice(0,4).map(x=>fileA({...M,p:{st:'merged'}},f,x[2])).join(' ')+` <span class="pi-why">${added?T('in lines this PR adds','trong các dòng PR thêm'):T('scan of the file at','quét file tại')+' '+esc((D.head||'').slice(0,8))}</span>`,inEd.length?'focus':''));
      if(inEd.some(x=>['sleep','clock'].includes(x[1]))&&/^tests\//.test(f[0])) C.push(T(`${short(f[0])}: replace sleep / wall-clock waits with an event or a fake clock.`,`${short(f[0])}: thay sleep / chờ theo đồng hồ thực bằng event hoặc đồng hồ giả.`));
      if(inEd.some(x=>x[1]==='random')) C.push(T('Random values in the edited code: is a seed set in the tests?','Giá trị ngẫu nhiên trong code bị sửa: test đã đặt seed chưa?'));
      if(inEd.some(x=>x[1]==='port')) C.push(T('Fixed port or socket: bind port 0 or use a free-port helper in tests.','Port hoặc socket cố định: bind port 0 hoặc dùng helper lấy port trống trong test.'));});
    if(!H.out.length) I.push(item(!M.files.length?unk(T('not scanned: no file list for this PR','chưa quét: không có danh sách file của PR')):H.miss.length&&!H.none.length?T('Sleep, clock, random, port use','Dùng sleep, đồng hồ, random, port')+': '+unk(T('files are not in the local clone at HEAD','file không có trong clone local tại HEAD')):
      allAdded(M)?T('No sleep, wall clock, random, fixed port or env read in the lines this PR adds (heuristic text match).','Không có sleep, đồng hồ thực, random, port cố định hay đọc env trong các dòng PR thêm (heuristic so khớp chữ).'):T('No sleep, wall clock, random, fixed port or env read found in these files at dev HEAD (heuristic: not the PR\'s own lines).','Không thấy sleep, đồng hồ thực, random, port cố định hay đọc env trong các file này tại dev HEAD (heuristic: không phải dòng của PR).'),H.none.length?H.none.slice(0,4).map(p=>code(short(p))).join(' '):''));
    const rt=(M.p&&M.p.rt)||[];
    if(rt.length) I.push(item(T(`This PR needed ${rt.length} CI retries in the 30-day baselines`,`PR này cần ${rt.length} lần chạy lại CI trong baseline 30 ngày`),rt.slice(0,6).map(r=>`${ext(r[4],raw(r[0]+' · '+r[1]))} <span class="obsraw">${esc(r[2])}: ${esc((r[3]||'').slice(0,90))} → ${esc(r[6]||'')}</span>`).join('<br>')));
    else I.push(item(T('Retries of this PR in the 30-day baselines: none found.','Chạy lại CI của PR này trong baseline 30 ngày: không có.'),code('P1*/retry_events_30d.csv')));
    const bad=((M.p&&M.p.b)||[]).filter(b=>(D.builds[b]||{}).st==='failed');
    bad.forEach(b=>{const B=D.builds[b];I.push(item(T('Failed build of this PR','Build lỗi của PR này')+' '+ext(B.url,raw(b.slice(6))+' ↗'),(B.sig||[]).length?B.sig.map(s=>`<button type="button" class="pi-btn" data-pi="bug:${esc(s)}">${raw((D.bugs[s]||{}).t||s)}</button>`).join(' '):unk(T('no failure signature sampled for this build','chưa lấy mẫu signature lỗi cho build này'))));});
    const mp=M.gates.find(g=>g.name==='k3-multiprocess-test');
    if(mp&&D.flaky.length){I.push(item(T('The MP suite this PR must pass has known flaky workloads','Bộ MP mà PR này phải qua có workload flaky đã biết'),D.flaky.slice(0,6).map(w=>`<span class="obsraw">${esc(w.name)} ${esc(w.rate)}% / ${esc(w.runs)}</span>`).join(' · ')+` <button type="button" class="pi-btn" data-goto="r1130/retry">${T('Report 1130 · Ran again','Report 1130 · Chạy lại')} →</button>`));
      GS.push(G('k3-multiprocess-test','risk',T(`known flaky: ${D.flaky.slice(0,3).map(w=>w.name.split(' ')[0]+' '+w.rate+'%').join(', ')}`,`flaky đã biết: ${D.flaky.slice(0,3).map(w=>w.name.split(' ')[0]+' '+w.rate+'%').join(', ')}`)));
      C.push(T('If MP fails on a known flaky workload, compare the failure signature with Report 1130 before asking the author for a fix.','Nếu MP lỗi ở workload flaky đã biết, so signature lỗi với Report 1130 trước khi yêu cầu tác giả sửa.'));}
    const ut=M.gates.find(g=>g.name==='k3-unit-tests');
    const tNd=H.out.some(o=>/^tests\//.test(o.f[0])&&o.inEd.length);
    if(ut) GS.push(G('k3-unit-tests',tNd?'risk':'req',tNd?T('edited tests use sleep / clock / random / ports','test bị sửa dùng sleep / đồng hồ / random / port'):T('runs the unit tests of the touched areas','chạy unit test của các area bị chạm')));
    C.push(T('Does any new or edited test depend on timing, ordering, randomness or a fixed port?','Có test mới hoặc bị sửa nào phụ thuộc thời gian, thứ tự, ngẫu nhiên hay port cố định không?'));
    if(rt.length) C.push(T('This PR already needed a retry: was the first failure a known flaky signature or caused by the change?','PR này đã phải chạy lại: lần lỗi đầu là signature flaky đã biết hay do thay đổi gây ra?'));
    if(!GS.length) GS.push(...baseGates(M));
    return {I,C,G:GS};}

  function v4(M){const I=[],C=[],GS=[];const H=hitsOf(M,'c');const ks=new Set();
    H.out.forEach(({f,inEd,other,added})=>{const hs=inEd.length?inEd:other;hs.forEach(x=>ks.add(x[1]));const fn=[...new Set(hs.map(x=>x[3]).filter(Boolean))];
      I.push(item((inEd.length?T('Heuristic scan (text match, may hit comments): edited code mentions ','Quét heuristic (so khớp chữ, có thể trúng comment): code bị sửa nhắc tới '):T('Heuristic scan: same file (not the edited lines) mentions ','Quét heuristic: cùng file (không phải dòng bị sửa) nhắc tới '))+kindsOf(hs).join(', ')+(fn.length?' '+T('in','trong')+' '+fn.slice(0,4).map(code).join(' '):''),
        hs.slice(0,4).map(x=>fileA({...M,p:{st:'merged'}},f,x[2])).join(' '),inEd.length?'focus':''));});
    if(!H.out.length) I.push(item(!M.files.length?unk(T('not scanned: no file list for this PR','chưa quét: không có danh sách file của PR')):H.miss.length&&!H.none.length?T('Locks, threads, asyncio, processes, CUDA streams','Lock, thread, asyncio, process, CUDA stream')+': '+unk(T('files are not in the local clone at HEAD','file không có trong clone local tại HEAD')):
      allAdded(M)?T('No lock, thread, asyncio, process or CUDA stream use in the lines this PR adds (heuristic text match).','Không có lock, thread, asyncio, process hay CUDA stream trong các dòng PR thêm (heuristic so khớp chữ).'):T('No lock, thread, asyncio, process or CUDA stream use found in these files at dev HEAD (heuristic: not the PR\'s own lines).','Không thấy lock, thread, asyncio, process hay CUDA stream trong các file này tại dev HEAD (heuristic: không phải dòng của PR).'),M.files.length?ext(`${GH}/pull/${M.n}/files`,T('Files','File')+' ↗'):''));
    const c24=(M.p&&M.p.c24)||[];
    if(c24.length) I.push(item(T('Merge race (not thread safety): CI of this PR ran before these overlapping merges landed','Merge race (không phải thread safety): CI của PR này chạy trước khi các merge chồng lấn này vào'),c24.slice(0,6).map(c=>`${prA(c.m)} <span class="pi-why">${esc((c.at||'').slice(0,16).replace('T',' '))} · ${c.sh.length} ${T(c.sh.length===1?'shared file':'shared files','file chung')}</span>`).join('<br>')));
    const ct=[...new Set(M.areas.flatMap(a=>D.areas[a].ct||[]))];
    I.push(item(T(`Concurrency tests on the touched areas (${ct.length})`,`Test đồng thời trên các area bị chạm (${ct.length})`),ct.length?ct.slice(0,8).map(t=>entA('test:'+t,code(short(t)))).join(' '):(M.areas.length?T('none: no test of these areas uses threads, asyncio or processes','không có: không test nào của các area này dùng thread, asyncio hay process'):unk(T('no code area','không có code area')))));
    if(ks.has('lock')) C.push(T('Is every read and write of the changed state under the same lock? Does the change add a new lock order (deadlock)?','Mọi đọc / ghi của trạng thái bị đổi có cùng một lock không? Thay đổi có tạo thứ tự lock mới (deadlock) không?'));
    if(ks.has('async')) C.push(T('Can the coroutine be cancelled or interleaved between a check and the use of its result? Is cleanup in finally?','Coroutine có thể bị huỷ hoặc xen giữa lúc kiểm tra và lúc dùng kết quả không? Dọn dẹp có nằm trong finally không?'));
    if(ks.has('thread')||ks.has('event')||ks.has('queue')) C.push(T('Who stops and joins the thread? Can a consumer wait forever (timeout, sentinel)?','Ai dừng và join thread? Bên nhận có thể chờ mãi không (timeout, sentinel)?'));
    if(ks.has('process')) C.push(T('Which process owns and frees the shared buffer? What happens if the other side dies?','Process nào sở hữu và giải phóng buffer chung? Chuyện gì xảy ra nếu phía kia chết?'));
    if(ks.has('cuda_stream')) C.push(T('Is a tensor used on another CUDA stream without wait_stream / record_stream?','Có tensor nào được dùng trên CUDA stream khác mà thiếu wait_stream / record_stream không?'));
    if(!ks.size) C.push(T('Confirm the edited functions are never called from a worker thread, a callback or another process.','Xác nhận các hàm bị sửa không bao giờ được gọi từ worker thread, callback hay process khác.'));
    if(c24.length) C.push(T('Rebase and re-run CI: the green result predates overlapping merges.','Rebase và chạy lại CI: kết quả xanh có trước các merge chồng lấn.'));
    const ut=M.gates.find(g=>g.name==='k3-unit-tests'),mp=M.gates.find(g=>g.name==='k3-multiprocess-test');
    if(ut) GS.push(G('k3-unit-tests',ks.size&&!ct.length?'risk':'req',ks.size&&!ct.length?T('concurrent code changed, no concurrency test on these areas','code đồng thời bị sửa, không có test đồng thời trên các area này'):T(`runs ${ct.length} concurrency tests of these areas`,`chạy ${ct.length} test đồng thời của các area này`)));
    if(mp) GS.push(G('k3-multiprocess-test',hotC(c24).length?'risk':'req',hotC(c24).length?T('result older than overlapping merges','kết quả cũ hơn các merge chồng lấn'):T('multi-process end-to-end run','chạy end-to-end nhiều process')));
    if(!GS.length) GS.push(...baseGates(M));
    return {I,C,G:GS};}

  /** who acts on a PR: its assignee when GitHub has one, else its author; the word in brackets says which (review round 5, C9) */
  const ownerOf=p=>{const a=((p||{}).ck||{}).asg||[];return a.length?a.map(x=>'@'+x).join(', ')+' ('+T('assignee','người được giao')+')':'@'+((p||{}).au||'?')+' ('+T('author','tác giả')+')';};
  function v5(M){const I=[],C=[],GS=[];const p=M.p||{},c24=p.c24||[],oc=p.oc||[],OCM=D.ocm||{},hf=p.hf||[];
    // round 3 (decision 5): the clash first: the function both PRs edit, both diffs, and who rebases. The data has the function
    // name (overlap check), not the hunks, so the hunks are one click away on each diff.
    c24.filter(c=>/p[01]/.test(c.lv||'')).forEach(c=>{const m=String((c.same||[''])[0]).match(/:\s*([^\s:]+):([\w.]+)\(\)/);
      I.push(item(`<b>${T('Clashing function','Hàm xung đột')}:</b> ${m?code(m[2]+'()')+' '+T('in','trong')+' '+code(short(m[1])):esc(L(c.same||['','']))} · ${T('also edited by','cũng bị sửa bởi')} ${prA(c.m)}`,
        `${ext(`${GH}/pull/${M.n}/files`,T('Diff of this PR','Diff của PR này')+' ↗')} · ${ext(`${GH}/pull/${c.m}/files`,T(`Diff of #${c.m}`,`Diff của #${c.m}`)+' ↗')} · <b>${T('Rebase','Rebase')}: ${esc(ownerOf(p))}</b>`,'focus'));});
    c24.forEach(c=>I.push(item(`<span class="pi-g ${/p[0-2]/.test(c.lv||'')?'risk':'cond'}" title="${esc(L(LV[c.lv]||[c.lv||'','']))}">${esc(c.lv||'')}</span> ${prA(c.m)} ${raw(c.t||'')} <div class="pi-why obsraw">${esc(L(c.same))}</div>`,
      c.sh.slice(0,6).map(f=>`${code(short(f))} ${ext(`${GH}/pull/${M.n}/files`,T('this PR','PR này')+' ↗')} · ${ext(`${GH}/pull/${c.m}/files`,'#'+c.m+' ↗')}`).join('<br>'))));
    const ovH=(Date.now()-Date.parse(String(D.ov_at||'').replace(' ','T')+(/(Z|[+-]\d\d:?\d\d)$/.test(D.ov_at||'')?'':'Z')))/36e5;
    if(!c24.length&&p.st!=='merged'&&!(ovH<=24)) I.push(item(unk(T(`Overlap unknown: the overlap data is ${isFinite(ovH)?Math.round(ovH/24)+' d':'of unknown age'} old.`,`Chưa biết chồng lấn: dữ liệu chồng lấn đã ${isFinite(ovH)?Math.round(ovH/24)+' ngày':'không rõ tuổi'}.`))));
    else if(!c24.length&&p.st!=='open'&&p.st!=='draft'&&p.st!=='merged') I.push(item(unk(T(`PR state ${p.st||'unknown'}: no overlap check.`,`Trạng thái PR ${p.st||'chưa rõ'}: không kiểm tra chồng lấn.`))));
    else if(!c24.length) I.push(item(p.st==='open'||p.st==='draft'?T(`No overlap with the merges of the last 24 h (window from ${D.w0||'?'}).`,`Không chồng lấn với các merge 24 giờ qua (cửa sổ từ ${D.w0||'?'}).`):T('Merged PR: the 24 h overlap check is for open PRs.','PR đã merge: kiểm tra chồng lấn 24 giờ dành cho PR mở.'),code('ops_tabs.json · overlap.groups')));
    const frOf=m=>(p.fr||[]).filter(x=>x[0]===m).map(x=>` <span class="pi-g cond" title="${T('same feature topic (topic table, draft)','cùng chủ đề feature (bảng chủ đề, nháp)')}">feature · ${raw((D.topics[x[1]]||[])[1]||x[1])}</span>`).join('');
    if(oc.length) oc.forEach(c=>I.push(item(T(`Open PR ${'#'}${c.m} edits the same files`,`PR mở #${c.m} sửa cùng file`)+(c.funcs.length?T(' and the same functions ',' và cùng hàm ')+c.funcs.map(code).join(' '):'')+frOf(c.m),prA(c.m)+' · '+c.files.slice(0,4).map(f=>code(short(f))).join(' '),c.funcs.length?'focus':'')));
    // review round 5 (C5): the limits of the open-vs-open comparison are printed with its numbers
    if(hf.length) I.push(item(T(`Hot files: ${hf.length} file${hf.length===1?'':'s'} of this PR ${hf.length===1?'is':'are'} edited by more than ${OCM.hot_over||12} open PRs. Such a file is paired above only with a PR that edits the same function.`,`File nóng: ${hf.length} file của PR này đang được hơn ${OCM.hot_over||12} PR mở cùng sửa. File như vậy chỉ được ghép cặp ở trên với PR sửa cùng hàm.`),hf.slice(0,6).map(h=>`${code(short(h[0]))} <span class="pi-why">${T(`${h[1]} open PRs edit it`,`${h[1]} PR mở sửa file này`)}</span>`).join('<br>')));
    if(p.st==='open'&&p.src==='patch') I.push(item(`<span class="pi-why">${(p.ocn||0)>oc.length?T(`Showing ${oc.length} of ${p.ocn} open PRs that share a file with this PR (same function first). `,`Hiện ${oc.length} / ${p.ocn} PR mở có chung file với PR này (cùng hàm xếp trước). `):''}${T(`Compared: ${OCM.compared!=null?OCM.compared:'the'} open non-draft PRs with a patch. Not compared: ${OCM.drafts!=null?OCM.drafts:''} drafts and open PRs older than the snapshot window. A name such as __init__, setup or main is not counted as the same function.`,`Đã so: ${OCM.compared!=null?OCM.compared:'các'} PR mở không nháp có patch. Không so: ${OCM.drafts!=null?OCM.drafts:''} PR nháp và PR mở cũ hơn cửa sổ snapshot. Tên như __init__, setup, main không tính là cùng hàm.`)}</span>`));
    if(!oc.length) I.push(item(T('Other open PRs editing the same files','PR mở khác sửa cùng file')+': '+(p.st==='open'&&p.src==='patch'?T(`none among the ${OCM.compared!=null?OCM.compared+' ':''}open non-draft PRs compared${hf.length?' (hot files aside)':''}.`,`không có trong ${OCM.compared!=null?OCM.compared+' ':''}PR mở không nháp đã so${hf.length?' (không kể file nóng)':''}.`):unk(p.st==='open'?T('no patch for this PR','không có patch cho PR này'):T('only open PRs are compared','chỉ so các PR mở'))),p.st==='open'&&p.src==='patch'?ext(`${GH}/pull/${M.n}/files`,T('Files','File')+' ↗'):''));
    I.push(item(T('Invariants this PR relies on','Bất biến mà PR này dựa vào')+': '+unk(T('no list of invariants in local data (cache key format, chunk size, KV layout …)','chưa có danh sách bất biến trong dữ liệu local (định dạng cache key, chunk size, KV layout …)'))));
    if(c24.some(c=>/p[01]/.test(c.lv||''))) C.push(T('Rebase on dev, then re-run required checks (p0–p1 overlap).','Rebase lên dev, rồi chạy lại check bắt buộc (chồng lấn p0–p1).'));
    if(c24.length) C.push(T('Does a merged PR change the meaning (default, unit, return value) of a function this PR calls or changes?','PR đã merge có đổi ý nghĩa (mặc định, đơn vị, giá trị trả về) của hàm mà PR này gọi hoặc sửa không?'));
    oc.filter(c=>c.funcs.length).slice(0,2).forEach(c=>C.push(T(`Agree the merge order with #${c.m}: both edit ${c.funcs.join(', ')}.`,`Thống nhất thứ tự merge với #${c.m}: cả hai sửa ${c.funcs.join(', ')}.`)));
    C.push(T('Name the invariant this change relies on and the test that guards it.','Nêu bất biến mà thay đổi này dựa vào và test bảo vệ nó.'));
    M.gates.filter(g=>g.req&&g.lvl===1).forEach(g=>{const st=gstate(M,g.name);GS.push(G(g.name,hotC(c24).length&&st==='ok'?'risk':'req',hotC(c24).length&&st==='ok'?T('green before overlapping merges: re-run after rebase','xanh trước các merge chồng lấn: chạy lại sau rebase'):T('required for merge','bắt buộc để merge')));});
    if(!GS.length) GS.push(...baseGates(M));
    return {I,C,G:GS};}
  const VFN=[v1,v2,v3,v4,v5];

  // ---------------------------------------------------------------- rendering
  const KIND={req:['required','bắt buộc'],cond:['conditional','có điều kiện'],risk:['at risk','có rủi ro'],adv:['advisory','tham khảo']};
  const KDESC={req:['● required: branch protection blocks the merge until it passes','● bắt buộc: branch protection chặn merge tới khi nó đạt'],cond:['◐ conditional: runs only when its paths or a label match','◐ có điều kiện: chỉ chạy khi path hoặc nhãn khớp'],
    risk:['at risk: likely to fail or out of date for this PR','có rủi ro: dễ thất bại hoặc đã cũ với PR này'],adv:['○ advisory: shown for information, does not block the merge','○ tham khảo: để biết thêm, không chặn merge']};
  // a lens "has something to check": edited code that matches its scan, an overlap with shared functions, or a gate it puts at risk
  const lensCount=(r,i)=>(i?r.I.filter(h=>h.startsWith('<li class="focus"')).length:0)+new Set(r.G.filter(g=>g.kind==='risk').map(g=>g.name)).size;
  function viewHtml(M,i,r){r=r||VFN[i-1](M);const n=lensCount(r,i-1),risk=r.G.filter(g=>g.kind==='risk'),seen=new Set();
    return `<section class="pi-view" data-pi-view="${i}" id="piLens${i}"><h4>${esc(L(VIEWS[i-1]))} ${n?`<span class="rd-chip attn">${IC.alert}${T(`${n} to check`,`${n} cần xem`)}</span>`:`<span class="rd-chip">${T('none found','không thấy gì')}</span>`}</h4><ol class="pi-items">${r.I.join('')}</ol>`+
      `<h4>${T('Reviewer checklist','Checklist cho reviewer')}</h4><ul class="pi-check">${r.C.map((c,j)=>`<li><input type="checkbox" id="piC${i}_${j}"><label for="piC${i}_${j}" class="q">${esc(c)}</label></li>`).join('')}</ul>`+
      `<p class="pi-gtnote">${risk.length?`<b>${T('CI gates at risk','CI gate có rủi ro')}:</b> `+risk.filter(g=>!seen.has(g.name)&&seen.add(g.name)).map(g=>`<span class="obsraw">${esc(g.name)}</span> <span class="pi-why">(${esc(g.why||'')})</span>`).join(' · '):T('This lens puts no CI gate at risk.','Góc nhìn này không đặt CI gate nào vào rủi ro.')} <button type="button" class="pi-btn" data-pi-tab="validation">${T('CI gates','CI gate')} →</button></p></section>`;}
  // Impact map: modules -> code areas -> features -> gates; the gate states are NOT repeated here (they live once, in Validation)
  function flowHtml(M){const g=M.gates.slice().sort((a,b)=>a.lvl-b.lvl);
    const col=(h,body)=>`<div class="pi-col"><h5>${h}</h5>${body||unk(T('no data','không có dữ liệu'))}</div>`;
    const mods=[...new Set(M.codeF.map(f=>f[0].split('/').slice(0,-1).slice(-2).join('/')))].slice(0,8);
    return `<div class="pi-flow" id="piFlow">`+
      col(T('Modules','Module'),mods.map(m=>`<span class="pi-chip obsraw" data-pn="m:${esc(m)}" tabindex="0" title="${esc(m)}">${esc(m)}</span>`).join(''))+
      col(T('Code areas','Code area'),M.areas.map(a=>`<span class="pi-chip${focus===a?' focus':''}" data-pn="a:${esc(a)}" tabindex="0" title="${esc(D.areas[a].t)}">${esc(a)}</span>`).join(''))+
      col(T('Features (F-ids, draft)','Feature (F-id, nháp)'),M.F.map(f=>`<span class="pi-chip" data-pn="f:${esc(f)}" tabindex="0" title="${esc((D.F[f]||{}).name||'')}">${esc(f)}</span>`).join(''))+
      col(T('CI gates','CI gate')+`<span class="k">${T('● required ◐ conditional ○ advisory','● bắt buộc ◐ có điều kiện ○ tham khảo')}</span>`,g.map(x=>{const kd=x.lvl===1&&x.req?'req':x.lvl===2?'cond':'adv';return `<span class="pi-chip" data-pn="g:${esc(x.name)}" tabindex="0" title="${esc(L(KDESC[kd])+(tierTip(x)?'\n'+tierTip(x):''))}">${kd==='req'?'● ':kd==='cond'?'◐ ':'○ '}<span class="obsraw">${esc(x.name)}</span></span>`;}).join(''))+`</div>`;}
  /** required checks of branch protection (D.req) on the head commit: n passed of N; same rule as the merge verdict (bypassed MP needs smoke) */
  function reqCount(M){const req=(D.req&&D.req.length?D.req:['DCO','Check code quality','k3-unit-tests','k3-multiprocess-test']),g=M.p?gstates(M.p):{},smoke=stateNorm(g.smoke);
    const st=req.map(x=>[x,stateNorm(g[GKEY[x]])]),ok=([x,v])=>v==='ok'||(v==='bypass'&&smoke==='ok');
    return {req,n:st.filter(ok).length,N:req.length,byp:st.filter(([x,v])=>v==='bypass'&&smoke==='ok').length,fail:st.some(([x,v])=>v==='fail'||v==='cancel'),known:!!(M.p&&(M.p.ck||M.p.rv))&&M.p.st!=='merged'};}
  /** Validation: ONE row per gate (required checks of branch protection + the gates the change class implies + every lens's rows) */
  function checksTable(M,R){const rc=reqCount(M),RANK={req:0,cond:1,adv:2},rows=new Map();
    const add=g=>{const r=rows.get(g.name)||{name:g.name,kind:null,why:[],risk:[]};
      if(g.kind==='risk'){if(g.why&&!r.risk.includes(g.why))r.risk.push(g.why);}
      else{if(!r.kind||RANK[g.kind]<RANK[r.kind])r.kind=g.kind;if(g.why&&!r.why.includes(g.why))r.why.push(g.why);}
      rows.set(g.name,r);};
    rc.req.forEach(x=>add(G(x,'req',T('branch protection: required for merge','branch protection: bắt buộc để merge'))));
    baseGates(M).forEach(add);R.forEach(r=>r.G.forEach(add));
    const L_=[...rows.values()].map(r=>Object.assign(r,{kind:r.kind||(M.gates.find(x=>x.name===r.name&&x.req)?'req':'cond')})).sort((a,b)=>RANK[a.kind]-RANK[b.kind]||(b.risk.length-a.risk.length));
    const url=(M.p?gstates(M.p)._url:null)||{};
    const tipOf=name=>{const x=M.gates.find(y=>y.name===name);return x?tierTip(x):'';};
    return `<table class="rd-table rd-list pi-checks"><thead><tr><th>${T('Gate','Gate')}</th><th>${T('Kind','Loại')}</th><th>${T('Status','Trạng thái')}</th><th class="ev"></th></tr></thead><tbody>`+
      L_.map(r=>{const k=GKEY[r.name],u=k&&url[k];return `<tr data-gate="${esc(r.name)}"><td class="wide"><b class="obsraw">${esc(r.name)}</b>`+
        r.why.slice(0,2).map(w=>`<span class="sub"${tipOf(r.name)?` title="${esc(tipOf(r.name))}"`:''}>${esc(w)}</span>`).join('')+
        r.risk.map(w=>`<span class="sub"><span class="pi-g risk">${esc(L(KIND.risk))}</span> ${esc(w)}</span>`).join('')+`</td>`+
        `<td><span class="pi-g ${r.kind}" title="${esc(L(KDESC[r.kind]))}">${esc(L(KIND[r.kind]))}</span></td><td>${stChip(gstate(M,r.name),k)}</td>`+
        `<td class="ev">${u&&/^https:\/\//.test(u)?`<a class="rd-ev" href="${esc(u)}" target="_blank" rel="noopener">${T('run','run')} ↗</a>`:''}</td></tr>`;}).join('')+`</tbody></table>`;}
  function failItems(M){const p=M.p||{},parts=[];
    const bs=(p.b||[]).map(b=>[b,D.builds[b]||{}]);
    parts.push(item(T(`CI builds of this PR in the index (${bs.length})`,`Build CI của PR này trong index (${bs.length})`),bs.length?bs.slice(0,10).map(([b,B])=>`${ext(B.url,raw(b.slice(6))+' ↗')} ${chk(B.st)} <span class="pi-why">${esc(B.sha||'')}</span>${(B.sig||[]).map(s=>` <button type="button" class="pi-btn" data-pi="bug:${esc(s)}">${raw((D.bugs[s]||{}).t||s)}</button>`).join('')}`).join('<br>'):unk(T('no build of this PR in the entity index','không có build của PR này trong entity index'))));
    const fixes=Object.entries(D.bugs).filter(([s,b])=>(b.fx||[]).includes(String(M.n)));
    if(fixes.length) parts.push(item(T('This PR fixes these failure signatures','PR này sửa các signature lỗi này'),fixes.map(([s,b])=>`<button type="button" class="pi-btn" data-pi="bug:${esc(s)}">${raw(b.t)}</button>`).join(' ')));
    const regs=regsOf(M);
    parts.push(item(regs.length?T('This PR is inside the commit range of a dev regression','PR này nằm trong khoảng commit của một regression trên dev'):T('Not inside any dev regression range found locally.','Không nằm trong khoảng regression dev nào tìm được ở local.'),
      regs.length?regs.map(([r,i])=>`<button type="button" class="pi-btn" data-pi="reg:${i}">${raw(r.pipe)} #${esc(r.green.num)} → #${esc(r.red.num)}</button>`).join(' '):code('ops.db bk_build (dev) + git log')));
    const rt=p.rt||[];
    if(rt.length) parts.push(item(T(`Retries of this PR (${rt.length})`,`Lần chạy lại của PR này (${rt.length})`),rt.slice(0,6).map(r=>`${ext(r[4],raw(r[0]+' · '+r[1]))} <span class="obsraw">${esc(r[2])}: ${esc((r[3]||'').slice(0,80))}</span>`).join('<br>')));
    return parts;}
  function startHtml(){const top=Object.entries(D.bugs).sort((a,b)=>(b[1].n||0)-(a[1].n||0)).slice(0,8);
    return `<h4>${T('Start from a failure','Bắt đầu từ một lỗi')}</h4><div class="pi-start">${D.reg.map((r,i)=>`<button type="button" class="pi-btn" data-pi="reg:${i}">${T('dev red','dev đỏ')}: ${raw(r.pipe)} #${esc(r.red.num)}</button>`).join('')}</div>`+
      `<div class="pi-start">${top.map(([s,b])=>`<button type="button" class="pi-btn" data-pi="bug:${esc(s)}">${raw(b.t)} <span class="pi-why">${esc(b.n||'')}</span></button>`).join('')}</div>`;}
  const suspect=(n,why)=>{const M=model(n);const fn=[...new Set(M.codeF.flatMap(f=>f[4]))].slice(0,5);
    return item(`${prA(n)} ${raw((M.p||{}).t||'')} <span class="pi-why">${esc(why||'')}</span>`,
      `${T('commit','commit')} ${code((M.p||{}).sha||'?')} · ${T('features','feature')}: ${M.areas.length?M.areas.map(a=>entA('feature:'+a,raw(a))).join(' '):unk(T('no code area','không có code area'))} · ${T('logic','logic')}: ${fn.length?fn.map(code).join(' '):unk(T('no edited function in local data','không có hàm bị sửa trong dữ liệu local'))}`);};
  function bugHtml(sig){const b=D.bugs[sig];if(!b)return `<p>${unk(T('signature not in the local index','signature không có trong index local'))}</p>`;
    const prs=new Map();(b.b||[]).forEach(k=>{const B=D.builds[k]||{};(B.pr||[]).forEach(n=>{if(!prs.has(n))prs.set(n,[]);prs.get(n).push(k);});});
    return `<div class="pi-hd" style="padding:0 0 10px;border:0"><h3 id="piTitle">${T('Failure signature','Signature lỗi')}: ${raw(b.t)}</h3><div class="pi-meta"><span>${T('class','loại')} ${raw(b.cls||'?')}</span><span>${esc(b.n||0)} ${T('jobs in 30 days','job trong 30 ngày')}</span><span class="obsraw">${esc(b.line||'')}</span></div></div>`+
      `<h4>${T('Failing gate → builds','Gate fail → build')}</h4><ol class="pi-items">${(b.b||[]).slice(0,10).map(k=>{const B=D.builds[k]||{};return item(`${ext(B.url,raw(k.slice(6))+' ↗')} <span class="pi-why">${esc(B.at||'')} · ${raw(B.br||'')}</span>`,`${T('commit','commit')} ${code(B.sha||'?')} · PR ${(B.pr||[]).map(prA).join(' ')||unk(T('no PR (dev or nightly build)','không có PR (build dev hoặc nightly)'))}`);}).join('')||item(unk(T('no build','không có build')))}</ol>`+
      `<h4>${T('→ PR, commit, feature, logic (suspects)','→ PR, commit, feature, logic (nghi vấn)')}</h4><ol class="pi-items">${[...prs.entries()].slice(0,10).map(([n,ks])=>suspect(n,T(`${ks.length} failing build(s)`,`${ks.length} build fail`))).join('')||item(unk(T('no PR build carries this signature','không có build PR nào mang signature này')))}</ol>`+
      `<h4>${T('Tests and fixes','Test và bản sửa')}</h4><ol class="pi-items">${item(T('Tests that fail with it','Test lỗi với nó'),(b.te||[]).map(t=>entA(t,code(short(t.slice(5))))).join(' ')||unk(T('no test linked','chưa nối test nào')))}${item(T('Fixed by','Được sửa bởi'),(b.fx||[]).map(prA).join(' ')||unk(T('no fixing PR found (closing issue link)','không tìm thấy PR sửa (liên kết closing issue)')))}</ol>`;}
  function regHtml(i){const r=D.reg[i];if(!r)return '';
    return `<div class="pi-hd" style="padding:0 0 10px;border:0"><h3 id="piTitle">${T('Dev regression','Regression trên dev')}: ${raw(r.pipe)}</h3><div class="pi-meta">${ext(r.green.url,T('last green','xanh cuối')+' #'+esc(r.green.num)+' ↗')} ${code(r.green.sha)} → ${ext(r.red.url,T('first red','đỏ đầu')+' #'+esc(r.red.num)+' ↗')} ${code(r.red.sha)} <span>${esc((r.red.at||'').replace('T',' ').slice(0,16))}</span></div>`+
      ((r.green.approx||r.red.approx)?`<div class="pi-why">${T('Approximate range: ops.db has no commit for these dev builds, so the dev commit just before each build was created is used (local clone).','Khoảng ước lượng: ops.db không có commit cho các build dev này nên dùng commit dev ngay trước lúc tạo build (clone local).')}</div>`:'')+`</div>`+
      `<h4>${T(`Commits in the range (${r.commits.length})`,`Commit trong khoảng (${r.commits.length})`)}</h4><ol class="pi-items">${!r.commits.length&&r.why?item(unk(esc(r.why))):r.commits.length?r.commits.map(c=>{const m=(c[1].match(/\(#(\d+)\)/)||[])[1];return m?suspect(m,c[0]):item(`${code(c[0])} ${raw(c[1])}`,unk(T('no PR number in the commit subject','không có số PR trong tiêu đề commit')));}).join(''):item(unk(T('same commit or not in the local clone: the failure may be flaky or infrastructure','cùng commit hoặc không có trong clone local: lỗi có thể do flaky hoặc hạ tầng')))}</ol>`;}

  // default tab: Validation when a required check fails now or the PR sits in a dev regression range, else Impact
  const regsOf=M=>D.reg.map((r,i)=>[r,i]).filter(([r])=>r.prs.includes(+M.n));
  const defTab=M=>reqCount(M).fail||regsOf(M).length?'validation':'impact';
  // round 3 (decision 5): the Risk tab opens on the lens that caused the flag: a p0 / p1 overlap (same function) -> Semantic conflict;
  // else the lens with the most to check; else lens 1
  const defView=M=>{const p=(M&&M.p)||{};if((p.c24||[]).some(c=>/p[01]/.test(c.lv||'')))return 5;
    try{const n=VFN.map((f,i)=>lensCount(f(M),i));const mx=Math.max(...n);return mx>0?n.indexOf(mx)+1:1;}catch(e){return 1;}};
  function setHash(){if(!cur)return;let h=null;
    if(cur.startsWith('pr:')){const M=model(cur.slice(3));h='#e/pr/'+cur.slice(3)+(tab==='risk'?'/v'+view:tab===defTab(M)?'':'/'+tab);}
    else if(cur.startsWith('doc:'))h='#e/doc/'+cur.slice(4);
    if(h&&location.hash!==h)history.replaceState(null,'',h);}
  const xBtn=()=>`<button type="button" class="rd-btn ghost icon pi-x" data-pi-close aria-label="${T('Close','Đóng')}" title="${T('Close (Esc)','Đóng (Esc)')}">${IC.close}</button>`;
  function impactHtml(M){
    const cut=M.p&&M.p.fcut>M.files.length?`<span class="pi-cut" data-pi-cut title="${T('the file list of a PR is cut in the local data; the rest is on GitHub (Files)','danh sách file của PR bị cắt trong dữ liệu local; phần còn lại xem trên GitHub (File)')}">${T(`${M.files.length} of ${M.p.fcut} files shown`,`hiện ${M.files.length} / ${M.p.fcut} file`)}</span>`:'';
    return trailHtml(M)+`<div class="pi-maphd"><span class="label-caps">${T('Impact map','Bản đồ tác động')}</span><span data-pi-slot="anim"></span></div>`+
      flowHtml(M)+`<h4>${T('Changed code','Code thay đổi')}${cut}</h4><ol class="pi-items">${changedItems(M).join('')}</ol><div data-pi-slot="seq"></div>`;}
  function validationHtml(M,R){const rc=reqCount(M),hot=rc.fail||regsOf(M).length>0;
    const fail=`<section class="pi-sec${hot?' pi-failtop':''}" data-pi-sec="failures"><h4>${T('Failures → cause','Lỗi → nguyên nhân')}${hot?` <span class="rd-chip fail">${IC.x}${rc.fail?T('a required check failed','một check bắt buộc thất bại'):T('in a dev regression range','trong khoảng regression dev')}</span>`:''}</h4><ol class="pi-items">${failItems(M).join('')}</ol></section>`;
    const checks=`<section class="pi-sec" data-pi-sec="checks"><h4>${T('CI gates that cover it','Các CI gate bao phủ')}</h4>${checksTable(M,R)}</section>`;
    const tests=`<section class="pi-sec" data-pi-sec="tests"><h4>${T('Tests','Test')}</h4><ol class="pi-items">${testItems(M).join('')}</ol></section>`;
    const start=`<details class="rd-fold pi-sec"><summary>${T('Start from any failure (dev red, top signatures)','Bắt đầu từ một lỗi bất kỳ (dev đỏ, signature hàng đầu)')}</summary>${startHtml()}</details>`;
    return (hot?fail:'')+`<div data-pi-slot="verdict"></div>`+traceHtml(M)+checks+tests+(hot?'':fail)+start;}
  function riskHtml(M,R){const cnt=R.map(lensCount);
    return `<div class="rd-seg pi-lenses" role="group" aria-label="${T('Risk lens','Góc nhìn rủi ro')}">${VIEWS.map((v,i)=>`<button type="button" data-pi-v="${i+1}" aria-pressed="${view===i+1}" aria-controls="piLens${i+1}">${esc(L(v))} <span class="n">${cnt[i]||0}</span></button>`).join('')}</div>`+viewHtml(M,view,R[view-1]);}
  function specCount(n){if(!window.PIKB)return {n:0,props:0};const ds=PIKB.docsFor(n);return {n:ds.filter(x=>x[1]).length,props:ds.reduce((s,x)=>s+(x[1]?x[1].proposals.length:0),0)};}
  function render(){const k=cur;if(!k)return;
    let h='';
    if(k.startsWith('doc:')) h=`<div class="pi-hd"><div class="pi-row"><span class="pi-kick" style="flex:1">${T('Knowledge base · PR brief and area guides','Knowledge base · tóm tắt PR và hướng dẫn area')}</span>${xBtn()}</div><div class="pi-bar"></div></div><div class="pi-body" id="piBody">${window.PIKB?PIKB.docHtml(k.slice(4)):''}</div>`;
    else if(k.startsWith('bug:')) h=`<div class="pi-hd"><div class="pi-row"><span class="pi-kick" style="flex:1">${T('Backward · failure → PR, commit, feature, logic','Ngược · lỗi → PR, commit, feature, logic')}</span>${xBtn()}</div></div><div class="pi-body">${bugHtml(k.slice(4))}${startHtml()}${srcHtml()}</div>`;
    else if(k.startsWith('reg:')) h=`<div class="pi-hd"><div class="pi-row"><span class="pi-kick" style="flex:1">${T('Backward · dev regression → PR, commit, feature, logic','Ngược · regression dev → PR, commit, feature, logic')}</span>${xBtn()}</div></div><div class="pi-body">${regHtml(+k.slice(4))}${startHtml()}${srcHtml()}</div>`;
    else if(!model(k.slice(3)).p){const n=k.slice(3);   // round 4: a PR absent from the local index = one empty state, no tabs of "unknown"
      h=`<div class="pi-hd"><div class="pi-row"><h3 id="piTitle">#${esc(n)}</h3>${xBtn()}</div></div><div class="pi-body" id="piBody"><div class="rd-empty pi-absent"><h3>${T(`PR #${esc(n)} is not in the local data`,`PR #${esc(n)} không có trong dữ liệu local`)}</h3>`+
        `<span>${T(`The local index holds the PRs of the snapshot of ${esc((D.snap_at||'?').slice(0,10))}. This PR is newer, outside that window, or does not exist.`,`Index local chứa các PR của snapshot ngày ${esc((D.snap_at||'?').slice(0,10))}. PR này mới hơn, nằm ngoài khoảng đó, hoặc không tồn tại.`)}</span>`+
        `<a class="rd-btn" href="${GH}/pull/${esc(n)}" target="_blank" rel="noopener">${T('Open on GitHub','Mở trên GitHub')} ${IC.ext}</a></div>${srcHtml(null)}</div>`;}
    else{const n=k.slice(3),M=model(n),p=M.p||{},R=VFN.map(f=>f(M)),rc=reqCount(M),sc=specCount(n),rk=R.reduce((s,r,i)=>s+lensCount(r,i),0);
      // review P0-4: "title not in snapshot" when the PR is indexed without a title; "not in the local index" only when it is absent
      const ttl=p.t?raw(p.t):`<span class="pi-why">${M.p?T('title not in snapshot','không có tiêu đề trong snapshot'):T('not in the local index','không có trong index local')}</span>`;
      const noSt=M.p?`<span class="rd-chip unk pi-st closed" title="${T('the PR is in the local index, but no state was recorded','PR có trong index local nhưng không ghi trạng thái')}">${T('state missing','thiếu trạng thái')}</span>`:`<span class="rd-chip unk pi-st closed">${T('absent from the index','không có trong index')}</span>`;
      const stW={open:T('open','mở'),draft:T('draft','nháp'),merged:T('merged','đã merge'),closed:T('closed','đã đóng')};
      // round 3 (decision 6): each score says what it adds up
      const rkParts=R.map((r,i)=>[lensCount(r,i),VIEWS[i]]).filter(x=>x[0]),nDoc=1+M.areas.length;
      const rkTip=rk?`${rk} = `+rkParts.map(x=>`${x[0]} ${String(L(x[1])).toLowerCase()}`).join(' + ')+T(' (things to check per risk lens)',' (điểm cần xem theo từng góc nhìn rủi ro)'):T('No risk lens has anything to check','Không góc nhìn rủi ro nào có điểm cần xem');
      const scTip=T(`${sc.n} of ${nDoc} docs exist (PR brief + ${M.areas.length} area guide${M.areas.length===1?'':'s'})`,`có ${sc.n} / ${nDoc} tài liệu (tóm tắt PR + ${M.areas.length} hướng dẫn area)`)+(sc.props?T(` · ${sc.props} update proposal${sc.props===1?'':'s'} (⚑)`,` · ${sc.props} đề xuất cập nhật (⚑)`):'');
      const cnt={impact:'',validation:rc.known?`<span class="n${rc.fail?' fail':rc.n<rc.N||rc.byp?' attn':''}" title="${esc(T(`${rc.n} of ${rc.N} required checks passed on the head commit`,`${rc.n} / ${rc.N} check bắt buộc đạt trên commit head`)+(rc.byp?' · '+T(`${rc.byp} of them bypassed (green without running the suite); the merge queue does not count it as green`,`${rc.byp} trong số đó bị bỏ qua (xanh mà không chạy bộ test); hàng đợi merge không tính là xanh`):''))}">${rc.n}/${rc.N}${rc.byp?' ↷'+rc.byp:''}</span>`:'',risk:`<span class="n${rk?' attn':''}" title="${esc(rkTip)}">${rk}</span>`,spec:`<span class="n" title="${esc(scTip)}">${sc.n}${sc.props?' · '+sc.props+' ⚑':''}</span>`};
      h=`<div class="pi-hd"><div class="pi-row"><h3 id="piTitle">#${esc(n)} ${ttl}</h3>${xBtn()}</div>`+
        `<div class="pi-meta">${p.st?((p.st==='open'||p.st==='draft')&&(p.rel||[]).length?`<span class="rd-chip pi-st merged" title="${T('a release contains it','một release chứa nó')}">${stW.merged}</span><span class="pi-why">${T(`in ${p.rel.join(', ')}; the PR snapshot of ${(D.snap_at||'?').slice(0,10)} still said ${p.st}`,`có trong ${p.rel.join(', ')}; snapshot PR ngày ${(D.snap_at||'?').slice(0,10)} vẫn ghi ${p.st}`)}</span>`:`<span class="rd-chip pi-st ${esc(p.st)}" title="${T('state in the PR snapshot','trạng thái trong snapshot PR')}">${esc(stW[p.st]||p.st)}</span><span>${T('as of','tính đến')} ${esc((D.snap_at||'?').slice(0,10))}</span>`):noSt}${p.au?`<span class="obsraw">${esc(p.au)}</span>`:''}${p.sha?`<span>${code(p.sha)}</span>`:''}${(p.rel||[]).length?`<span>${T('shipped in','phát hành trong')} ${p.rel.map(r=>entA('release:'+r,raw(r))).join(' ')}</span>`:''}${(p.lab||[]).length?`<span class="obsraw" title="${T('labels','nhãn')}">${esc(p.lab.join(', '))}</span>`:''}${p.rv?`<span class="pi-why" title="${esc(p.rv.sub)}" data-q="${esc(p.rv.sub)}">${T('queue','hàng đợi')}: ${esc(L(QV[p.rv.v]||QW[p.rv.sub]||[p.rv.sub,p.rv.sub]))}</span>`:''}</div>`+
        `<div class="pi-stand" data-pi-slot="standing"></div>`+
        `<div class="pi-bar"><a class="pi-btn" href="${GH}/pull/${esc(n)}" target="_blank" rel="noopener">GitHub ${IC.ext}</a><a class="pi-btn" href="${GH}/pull/${esc(n)}/files" target="_blank" rel="noopener">${T('Files','File')} ${IC.ext}</a><a class="pi-btn" href="${GH}/pull/${esc(n)}/checks" target="_blank" rel="noopener">Checks ${IC.ext}</a></div>`+
        `<div class="pi-tabs" role="tablist" aria-label="${T('PR inspector sections','Các phần của PR inspector')}">${TABS.map(([id,en,vi])=>`<button type="button" role="tab" id="piT-${id}" data-pi-tab="${id}" aria-controls="piP-${id}" aria-selected="${tab===id}"${id==='spec'?` data-kbopen="${esc(n)}"`:''}>${T(en,vi)} ${cnt[id]}</button>`).join('')}</div></div>`;
      const pan=(id,html)=>`<section class="pi-panel" role="tabpanel" id="piP-${id}" aria-labelledby="piT-${id}" data-pi-panel="${id}"${tab===id?'':' hidden'}>${html}</section>`;
      h+=`<div class="pi-body" id="piBody">`+pan('impact',impactHtml(M))+pan('validation',validationHtml(M,R))+pan('risk',riskHtml(M,R))+
        pan('spec',`<div id="piSpecBody">${window.PIKB&&PIKB.panelHtml?PIKB.panelHtml(n):unk(T('the knowledge base is not loaded','knowledge base chưa được nạp'))}</div>`)+srcHtml(M)+`</div>`;}
    dr.innerHTML=h;setHash();
    // pr_inspector_seq.py (map animation + sequence diagrams), pr_inspector_kb.py (Spec), ux_ui.py (standing line + verdict) fill the slots
    dispatchEvent(new CustomEvent('pirender',{detail:{key:cur,dir:k.startsWith('pr:')?'fwd':dir,tab,view,focus}}));}
  /** switch tab without re-rendering (keeps the map animation, sequence state, checkboxes) */
  function setTab(t,o){t=TABALIAS[t]||t;if(!cur||!cur.startsWith('pr:')||!dr.querySelector('#piP-'+t))return false;tab=t;dir=t==='validation'?'back':'fwd';
    dr.querySelectorAll('[data-pi-tab][role="tab"]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.piTab===t)));
    dr.querySelectorAll('.pi-panel').forEach(p=>{p.hidden=p.dataset.piPanel!==t;});
    const b=dr.querySelector('#piBody');if(b&&!(o&&o.keep))b.scrollTop=0;setHash();
    if(t==='impact')dispatchEvent(new Event('resize'));   // the map links are measured; a hidden panel has no size
    dispatchEvent(new CustomEvent('pitab',{detail:{key:cur,tab:t,view}}));return true;}
  function srcHtml(M){const s=M&&M.p?({patch:T('files from the PR patch','file lấy từ patch của PR'),git:T('files from the merge commit','file lấy từ merge commit')}[M.p.src]||T('file list not loaded','chưa nạp danh sách file')):'';
    return `<div class="pi-src" data-pi="source">${T('Source','Nguồn')}: ${s?s+' · ':''}${T('PR snapshot','snapshot PR')} ${esc(String(D.snap_at||'?').slice(0,16))} UTC · ${T('built','dựng lúc')} ${esc(D.made)} UTC</div>`;}

  // ---------------------------------------------------------------- open / close / events
  const WS=window.WSTACK||(window.WSTACK=(function(){const S=[];const z=()=>S.forEach((x,i)=>{x.el.style.zIndex=String(80+i);});const drop=el=>{const i=S.findIndex(x=>x.el===el);if(i>=0)S.splice(i,1);};const live=()=>{for(let i=S.length-1;i>=0;i--){if(S[i].el.isConnected&&S[i].on())return S[i];S.splice(i,1);}return null;};addEventListener('keydown',e=>{if(e.key!=='Escape'||e.defaultPrevented)return;const t=e.target;if(t&&t.closest&&t.closest('input,textarea,select'))return;const top=live();if(!top)return;e.preventDefault();e.stopImmediatePropagation();top.close();},true);return{push(el,close,on){drop(el);S.push({el,close,on:on||(()=>el.classList.contains('on'))});el.inert=false;z();},pop(el){drop(el);el.style.zIndex='';z();},top(){const t=live();return t&&t.el;},has(el){return S.some(x=>x.el===el);}};})());
  // deep links of a state (UX round 1 + slice 3): #e/pr/N/v3 (lens 3 of Risk), /back (old "Failures → cause" = Validation),
  // /docs (old RFC / FRS = Spec), and the tab names /impact /validation /risk /spec
  const SUFFIX=/^(pr:\d+)\/(v[1-5]|back|docs|impact|validation|trace|risk|spec)$/;
  function open(k,o){o=Object.assign({},o||{});
    const sm=String(k).match(SUFFIX);
    if(sm){k=sm[1];if(/^v[1-5]$/.test(sm[2]))o.view=+sm[2].slice(1);else o.tab=sm[2];}
    const toTrace=o.tab==='trace';
    if(/^pr:\d+$/.test(k)){}else if(/^bug:/.test(k)){if(!D.bugs[k.slice(4)])return false;}else if(/^reg:\d+$/.test(k)){if(!D.reg[+k.slice(4)])return false;}
    else if(/^doc:/.test(k)){if(!window.PIKB||!PIKB.docs[k.slice(4)])return false;}else return false;
    if(!dr.classList.contains('on'))opener=document.activeElement;
    cur=k;view=o.view&&o.view>=1&&o.view<=5?+o.view:(k.startsWith('pr:')?defView(model(k.slice(3))):1);focus=o.focus||null;
    if(k.startsWith('pr:')){tab=TABALIAS[o.tab]||(o.dir==='back'?'validation':o.docs?'spec':o.view?'risk':focus?'impact':defTab(model(k.slice(3))));dir=tab==='validation'?'back':'fwd';}
    else dir='back';
    render();dr.classList.add('on');dr.setAttribute('aria-hidden','false');WS.push(dr,close);
    // focus the close button; its ring shows for keyboard focus only (:focus-visible), not after a mouse click
    const x=dr.querySelector('[data-pi-close]');if(x)x.focus({preventScroll:true});
    if(focus){const f=dr.querySelector('.pi-panel:not([hidden]) .pi-items>li.focus,.pi-panel:not([hidden]) .pi-chip.focus');if(f)f.scrollIntoView({block:'nearest'});}
    else if(tab==='risk'&&o.view){const s=dr.querySelector('#piLens'+view);if(s)s.scrollIntoView({block:'nearest'});}
    else if(toTrace){const s=dr.querySelector('#piTrace');if(s)s.scrollIntoView({block:'start'});}
    dispatchEvent(new CustomEvent('piopen',{detail:{key:k,dir,view,tab}}));return true;}
  function close(){if(!dr.classList.contains('on'))return;dr.classList.remove('on');dr.setAttribute('aria-hidden','true');WS.pop(dr);cur=null;dispatchEvent(new Event('piclose'));
    const s=window.vizNav&&vizNav.state;if(s&&/^#e\/(pr|doc)\//.test(location.hash))history.replaceState(null,'','#'+s.v+'/'+s.t);
    if(opener&&opener.isConnected&&opener.focus)opener.focus({preventScroll:true});opener=null;}
  const tabBtn=t=>dr.querySelector(`.pi-tabs [data-pi-tab="${t}"]`);
  dr.addEventListener('click',e=>{
    if(e.target.closest('[data-pi-close]'))return close();
    const t=e.target.closest('[data-pi-tab]');if(t){const inRow=!!t.closest('.pi-tabs');if(setTab(t.dataset.piTab,{keep:inRow})&&!inRow){const b=tabBtn(tab);if(b)b.focus({preventScroll:true});}return;}
    const d=e.target.closest('[data-pi-dir]');if(d){setTab(d.dataset.piDir==='back'?'validation':'impact');return;}   // old direction buttons (none left in the drawer)
    const v=e.target.closest('[data-pi-v]');if(v){view=+v.dataset.piV;tab='risk';dir='fwd';render();dispatchEvent(new CustomEvent('piopen',{detail:{key:cur,dir,view,tab}}));const b=dr.querySelector(`[data-pi-v="${view}"]`);if(b)b.focus();return;}
    const m=e.target.closest('[data-pi-map]');if(m&&window.openPrMap){openPrMap(m.dataset.piMap);return;}
    const sp=e.target.closest('[data-pi-step]');if(sp&&cur&&cur.startsWith('pr:')){const k=sp.dataset.piStep;
      if(k==='map'){setTab('impact',{keep:true});const f=dr.querySelector('#piFlow');if(f)f.scrollIntoView({block:'nearest'});
        const cs=dr.querySelectorAll('#piFlow [data-pn^="f:"]');cs.forEach(c=>c.classList.add('focus'));setTimeout(()=>cs.forEach(c=>c.classList.remove('focus')),1400);return;}
      if(k==='trace'){setTab('validation');const t=dr.querySelector('#piTrace');if(t)t.scrollIntoView({block:'start'});const b=tabBtn(tab);if(b)b.focus({preventScroll:true});return;}
      if(k==='cp'){const n=cur.slice(3),F=allF(model(n));close();   // step 3: Next rc, Critical path, this PR's features lit, a chip to come back
        if(window.nrShowF)nrShowF(F,n);if(window.vizNav)vizNav.show('obs',window.nrShowF?'cp':'coming');return;}}
    if(e.target.closest('[data-goto]'))close();
  });
  // WAI-ARIA tabs: arrows / Home / End move between the four tabs (automatic activation)
  dr.addEventListener('keydown',e=>{const b=e.target.closest&&e.target.closest('.pi-tabs [role="tab"]');if(!b)return;
    const ids=TABS.map(x=>x[0]);let i=ids.indexOf(b.dataset.piTab);
    if(e.key==='ArrowRight')i=(i+1)%ids.length;else if(e.key==='ArrowLeft')i=(i+ids.length-1)%ids.length;else if(e.key==='Home')i=0;else if(e.key==='End')i=ids.length-1;else return;
    e.preventDefault();setTab(ids[i]);const n=tabBtn(ids[i]);if(n)n.focus();});
  // any [data-pi] anywhere; a feature chip in a row that names exactly one PR opens that PR focused on the feature (PR.feature)
  window.addEventListener('click',e=>{   // window capture: runs before the entity card's document handler
    if(e.ctrlKey||e.metaKey||e.shiftKey||e.button)return;
    const a=e.target.closest&&e.target.closest('[data-pi]');
    if(a){e.preventDefault();e.stopPropagation();open(a.dataset.pi,{view:+a.dataset.piView||undefined,dir:a.dataset.piDir,tab:a.dataset.piTab});return;}
    if(e.target.closest&&e.target.closest('#piDrawer,#entDrawer,.ent-drawer,#pmOv'))return;
    const f=e.target.closest&&e.target.closest('[data-ent^="feature:"]');if(!f)return;
    const row=f.closest('tr,li,.tdy-row');if(!row)return;
    const ps=[...new Set([...row.querySelectorAll('[data-ent^="pr:"]')].map(x=>x.dataset.ent))];
    if(ps.length===1){e.preventDefault();e.stopPropagation();open(ps[0],{tab:'impact',focus:f.dataset.ent.slice(8)});}
  },true);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&dr.classList.contains('on')&&WS.top()===dr)close();});   // fallback; WSTACK closes the top window first
  addEventListener('langchange',()=>{if(cur)render();});
  window.piOpen=open;window.piClose=close;window.PI={open,close,model,trace:traceOf,related:relatedOf,features:allF,data:D,views:VIEWS,tabs:TABS,tab:setTab,state:()=>({key:cur,tab,view,dir}),reqCount,stChip,ic:IC,
    stateNorm,stateWord,gstates,gkey:GKEY,ownerOf,queueWord:q=>L(QW[q]||[q,q]),levelWord:l=>L(LV[l]||[l,l])};
  // a shared #e/pr/N link: the entity card may have opened before this script; the Inspector is the PR view now
  window.PI.check=(M,i)=>VFN[i-1](M).C;   // checklist of a lens (UX: "check first" in the merge verdict)
  {const m=location.hash.match(/^#e\/(pr\/\d+(?:\/(?:v[1-5]|back|docs|impact|validation|trace|risk|spec))?|doc\/.+)$/);if(m){if(window.closeEntity)closeEntity();setTimeout(()=>open(m[1].replace('/',':')),0);}}
})();
</script>
<!-- PI:JS:END -->
"""
