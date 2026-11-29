"""Add GPU/CPU view switch + sub-tabs to 06_PR_TO_CI_VISUAL.html (idempotent).

Each <section> is tagged with data-view / data-tab from its h2 number.
"""
import json
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # sibling modules also under python -I

from pathlib import Path as _Path  # noqa: E402
# the page sits in Plan/2026-11/, two levels above outputs/cpu_tests/
PAGE = str(_Path(__file__).resolve().parents[2] / "06_PR_TO_CI_VISUAL.html")

# h2 number -> (view, tab)
# Sections carry data-view / data-tab in their own HTML; this map only tags untagged GPU sections.
MAP = {
    "1": ("gpu", "overview"), "2": ("gpu", "overview"),
    "3": ("gpu", "tiers"), "4": ("gpu", "tiers"), "5": ("gpu", "tiers"),
    "6": ("gpu", "cost"), "7": ("gpu", "cost"),
    "8": ("gpu", "findings"), "9": ("gpu", "explore"),
}

CSS = r"""
/* NAV:CSS:START */
.vnav{position:sticky;top:0;z-index:5;margin:0 -32px 4px;padding:12px 32px 10px;background:color-mix(in oklab,var(--surface-0) 88%,transparent);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);border-bottom:1px solid var(--border)}
.vnav .row{display:flex;gap:14px;align-items:center;flex-wrap:wrap;max-width:1180px;margin:0 auto}
.seg{display:inline-flex;flex-wrap:wrap;max-width:100%;box-sizing:border-box;background:var(--surface-2);border-radius:12px;padding:4px;gap:4px}
@media (max-width:700px){table.gate,table.fm{display:block;overflow-x:auto;max-width:100%}}
/* phone width (checked with check_mobile.py at a real 390 px): staircase, class matrix, test-explorer rows and filters */
@media (max-width:700px){.stairs{overflow-x:auto;max-width:100%}table.matrix,table.gc{display:block;overflow-x:auto;max-width:100%}select{max-width:100%}.vnav~* label,section label{white-space:normal;max-width:100%}.tf>summary{grid-template-columns:minmax(0,1fr) auto!important;row-gap:2px}.tf>summary .n{white-space:normal!important}.ffg{grid-template-columns:minmax(0,1fr)!important}.bars{overflow-x:auto;max-width:100%}.slow{grid-template-columns:minmax(0,46%) 1fr 54px}}
.seg button{all:unset;cursor:pointer;display:flex;align-items:center;gap:10px;padding:8px 16px 8px 12px;border-radius:9px;color:var(--text-secondary)}
.seg button:hover{color:var(--text-primary)}
.seg button:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.seg button[aria-selected="true"]{background:var(--surface-1);color:var(--text-primary);box-shadow:0 1px 3px rgba(0,0,0,.14),0 0 0 1.5px var(--ring)}
.seg button[aria-selected="false"] .ic{opacity:.45;filter:saturate(.4)}
.seg button[aria-selected="false"] .tx small{opacity:.8}
.seg .ic{width:30px;height:30px;border-radius:8px;display:grid;place-items:center;font-size:var(--fs-label);font-weight:800;letter-spacing:.02em;color:#fff}
.seg .tx b{display:block;font-size:var(--fs-body-sm);font-weight:650;line-height:1.2}
.seg .tx small{display:block;font-size:var(--fs-label);color:var(--text-muted);line-height:1.25}
.pills{display:flex;gap:2px;flex-wrap:wrap;margin-top:10px;max-width:1180px;margin-left:auto;margin-right:auto}
.pills button{all:unset;cursor:pointer;font-size:12.5px;padding:6px 12px;border-radius:8px;color:var(--text-secondary);position:relative;white-space:nowrap}
.pills button:hover{background:var(--surface-2);color:var(--text-primary)}
.pills button:focus-visible{outline:2px solid var(--focus)}
.pills button[aria-selected="true"]{color:var(--text-primary);font-weight:650;background:var(--surface-1);box-shadow:0 0 0 1px var(--border)}
.pills button[aria-selected="true"]::after{content:"";position:absolute;left:12px;right:12px;bottom:-1px;height:2px;border-radius:2px;background:var(--accent,var(--accent-text))}
.pills .k{font-size:var(--fs-label);color:var(--text-muted);margin-right:6px;font-variant-numeric:tabular-nums}
.pills .grp{font-size:var(--fs-label);font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--text-muted);align-self:center;padding:0 4px 0 12px}
.pills .pg{display:inline-flex;gap:2px;align-items:center;flex-wrap:wrap}
.pills .pg:first-child .grp{padding-left:2px}
.pills .c{font-size:var(--fs-label);color:var(--text-muted);margin-left:6px;background:var(--surface-2);border-radius:999px;padding:0 6px}
.vnav .sp{flex:1}
.vnav label.all{font-size:12px;color:var(--text-secondary);display:flex;gap:6px;align-items:center;cursor:pointer}
.vnav kbd{font:var(--fs-label) ui-monospace,Consolas,monospace;border:1px solid var(--border);border-bottom-width:2px;border-radius:4px;padding:0 4px;color:var(--text-muted)}
[data-view].vhide{display:none!important}
.vshow{animation:vfade .22s ease}
@keyframes vfade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.tile[data-goto]{cursor:pointer;transition:border-color .15s,transform .15s}
.tile[data-goto]:hover{border-color:var(--text-muted);transform:translateY(-1px)}
.tile[data-goto] .s::after{content:"  →";color:var(--text-muted)}
.goto-btn{all:unset;cursor:pointer;display:inline-block;margin-top:10px;font-size:12.5px;font-weight:600;color:var(--accent-text);padding:5px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface-1)}
.goto-btn:hover{border-color:var(--accent-border)}
@media (prefers-reduced-motion:reduce){.vshow{animation:none}}
/* CI cost CPU / GPU switch (merged tab, 2026-11-24) */
/* v2 (REDESIGN_SPEC.md 5.4): #nvHw is the CI cost controls bar (.rd-ctl): the switch is a .rd-seg, the data windows sit next to it */
.nv-hw{max-width:100%;box-sizing:border-box}
/* round 2 C2: phones get a compact header so the verdict is on the first screen; E10: focus never under the sticky nav */
@media (min-width:768px) and (min-height:501px){html{scroll-padding-top:260px}}
@media (max-width:767px){header .sub,#hdrSub,.ux-built{display:none}header h1{font-size:var(--fs-heading);line-height:1.25;margin:2px 0}
.vnav .seg .tx small{display:none}.vnav .seg button{padding:6px 8px}.vnav .seg .ic{display:none}
.vnav .pills{flex-wrap:nowrap!important;overflow-x:auto;scrollbar-width:thin;padding-bottom:4px}.vnav .pills .pg{display:contents}.vnav .pills .grp{display:none}
.vnav .pills button{flex:0 0 auto}.vnav .pills .c{display:none}.vnav label.all{display:none}}
/* NAV:CSS:END */
"""

HTML = r"""
<!-- NAV:HTML:START -->
<nav class="vnav" aria-label="Page views">
  <div class="row">
    <div class="seg" role="tablist" aria-label="View" title="Keys: O = management · T / U / E = exploration · ← → = tab · L = EN / VI">
      <button role="tab" data-v="obs" aria-selected="true"><span class="tx"><b>Release</b><small>Releases · trace · next release · CI cost · rebase risk</small></span></button>
      <button role="tab" data-v="explore" aria-selected="false"><span class="tx"><b>Tests &amp; gates</b><small>Quality gates · CPU tests · GPU tests</small></span></button>
      <button role="tab" data-v="r1130" aria-selected="false" title="LM-1130 · PR CI telemetry &amp; baseline"><span class="tx"><b>CI Baseline</b><small>GPU · CPU usage · time to green · retry &amp; waste</small></span></button>
    </div>
    <span class="sp"></span>
    <label class="all"><input type="checkbox" id="vAll"> Show all sections</label>
  </div>
  <div class="pills" role="tablist" aria-label="Sections" id="vPills"></div>
</nav>
<!-- NAV:HTML:END -->
"""

JS = r"""
<!-- NAV:JS:START -->
<script>
(function(){
  {const m=location.hash.match(/^#pr[:\/](\d+)$/);if(m)history.replaceState(null,'','#e/pr/'+m[1]);}   // round 2: #pr:N / #pr/N = the PR Inspector
  const TABS={
    obs:[['today','Today','0','Decide'],['hist','History','1','Decide'],['weekly','Weekly full build','7','Decide'],['release','Releases','2','Release'],['coming','Next release','3','Release'],['cost','CI cost','4','CI cost'],['impact','CI impact','8','CI cost'],['overlap','Rebase risk','5','Merge safety'],['research','Research','6','Research']],
    gates:[['guide','Gates guide','0a–1'],['tiers','Tiers & impact','2–5']],
    cpu:[['overview','CPU overview','1–2'],['tiers','Coverage','3–5 · 8'],['cost','Cost & findings','6–7']],
    gpu:[['overview','GPU overview','1–2 · 7'],['tiers','Workloads & cost','3–6'],['explore','Map','8']],
    r1130:[['baseline','GPU · CPU usage','1–2','Usage'],['flow','Merge flow','3–6','Flow'],['method','Method','7–8','Method']]
  };
  // merged tabs (2026-11-24, approved table): a tab shows every section whose data-tab is in its member list.
  // Sections keep their own data-view / data-tab (builders use them); only the nav groups them.
  const MEMBERS={r1130:{baseline:['baseline','cpu'],flow:['green','retry','prs','track'],method:['repro','quality']},obs:{release:['release','trace'],cost:['opt_cpu','opt_gpu']},cpu:{tiers:['tiers','explore'],cost:['cost','findings']},gpu:{overview:['overview','findings'],tiers:['tiers','cost']}};
  const mem=(v,t)=>(MEMBERS[v]&&MEMBERS[v][t])||[t];
  // old tab -> element to scroll to inside the merged tab ('@gpu' / '@cpu' = CI cost hardware switch)
  const SUBT={'obs/trace':'obsTracer','obs/tracer':'obsTracer','obs/opt_gpu':'@gpu','obs/gpuload':'@gpu','obs/gpu':'@gpu','obs/opt_cpu':'@cpu','obs/ci':'@cpu','obs/optimal':'@cpu','obs/publicci':'@cpu',
    'r1130/cpu':'@r11cpu','cpu/explore':'exQ','cpu/findings':'ffg','cpu/failfast':'ffg','gpu/findings':'gfind','gpu/cost':'bars'};
  let hw='cpu';
  const EXTRA={};   // round 3 (D_identity 3.6): no count / version chips on tabs
  const EXP=['gates','cpu','gpu'],EXPN={gates:'Gates',cpu:'CPU tests',gpu:'GPU tests'};
  const top=v=>v==='obs'||v==='r1130'?v:'explore';
  let lastHw='cpu';   // round 4: the CPU / GPU switch in the Library row remembers the last test kind
  let lastExp='gates';try{const x=localStorage.getItem('ciMapExp');if(EXP.includes(x))lastExp=x;}catch(e){}
  // v2 shell (REDESIGN_SPEC.md 4.5, approved 2026-11-29): 4 top items + Library. Each item owns existing tabs; the old
  // TABS / MEMBERS / ALIAS / SUBT tables are untouched, so every old hash still lands where it did.
  const T=(e,v)=>document.documentElement.lang==='vi'?v:e;
  const IA={triage:[['obs','today']],release:[['obs','coming'],['obs','release'],['obs','weekly']],changes:[['obs','overlap']],cost:[['r1130','baseline'],['obs','cost'],['obs','impact']]};   // round 4: CI impact (before / after proof) sits with the cost it proves
  const LIB=[['hist',[['obs','hist']]],['ci',[['r1130','flow'],['r1130','method'],['obs','research']]],
    ['tests',[['gates','guide'],['gates','tiers'],['cpu','overview'],['cpu','tiers'],['cpu','cost'],['gpu','overview'],['gpu','tiers'],['gpu','explore']]]];
  const LIBN={hist:['Release history','Lịch sử phát hành'],ci:['CI analysis','Phân tích CI'],tests:['Tests & gates','Test & gate']};
  const IAH={triage:'obs/today',release:'obs/coming',changes:'obs/overlap',cost:'r1130/baseline',library:'obs/hist'};   // short hashes, read only (the URL keeps the #view/tab form)
  const owner=(v,t)=>{for(const k in IA)if(IA[k].some(x=>x[0]===v&&x[1]===t))return k;return 'library';};
  const nameOf=(v,t)=>((TABS[v]||[]).find(x=>x[0]===t)||[])[1]||t;
  const flat=()=>{const o=owner(st.v,st.t);return o==='library'?LIB.flatMap(x=>x[1]):IA[o];};
  const SUB={
    obs:"Release owner's view: releases, release trace, the next release, CI cost and the rebase risk of open PRs after the last 24 h of merges. Data comes from local runs only.",
    r1130:"PR CI telemetry & baseline synced from raw GitHub Actions and Buildkite data",
    gates:'Architecture guide, merge and release gates, test tiers and change impact. Terms: MP = multiprocess GPU end-to-end CI · k3 = Buildkite GPU cluster · L0–L2 = test tiers, fast → full.',
    cpu:'Unit tests: 540 files in 28 areas, coverage, and CPU vs. GPU runners (commit 05d8eb84). Terms: MP = multiprocess GPU end-to-end CI · k3 = Buildkite GPU cluster · L0–L2 = test tiers, fast → full.',
    gpu:'Multiprocess (MP) GPU end-to-end CI: workloads, cost (3,099 GPU-h / 30 d) and the plan. Terms: MP = multiprocess GPU end-to-end CI · k3 = Buildkite GPU cluster · L0–L2 = test tiers, fast → full.'
  };
  const ACC={gates:'var(--text-secondary)',gpu:'var(--series-1)',cpu:'var(--series-3)',obs:'var(--series-2)',r1130:'var(--series-3)'};
  // Releases & trace: decision first (verdict), then the release train, its health, then the trace (DOM order = display order)
  {const S=x=>{const e=document.getElementById(x);return e&&e.closest('section[data-view]');};
   const L=[S('relVerdict'),S('obsTrain'),document.querySelector('section[data-ops="ta-release"]'),S('obsTracer'),document.querySelector('section[data-ops="ta-trace"]')].filter(Boolean);
   if(L.length>1){const first=L.reduce((a,b)=>(a.compareDocumentPosition(b)&Node.DOCUMENT_POSITION_PRECEDING)?b:a);const ph=document.createComment('release-order');first.parentNode.insertBefore(ph,first);L.forEach(e=>ph.parentNode.insertBefore(e,ph));ph.remove();}}
  // CI cost: one tab, CPU (GitHub Actions) / GPU (Buildkite) switch above the sections
  {const f=document.querySelector('section[data-ops="oc-sum"]');
   if(f&&!document.getElementById('nvHw')){const d=document.createElement('div');d.id='nvHw';d.className='nv-hw';d.dataset.view='obs';d.dataset.tab='opt_cpu';d.setAttribute('role','group');d.setAttribute('aria-label','CI cost');
     d.className='nv-hw rd-ctl';d.innerHTML='<span class="rd-seg"><button type="button" data-hw="cpu">CPU · GitHub Actions</button><button type="button" data-hw="gpu">GPU · Buildkite</button></span><span class="sp"></span><span class="meta" id="nvHwMeta" data-ux="cost-asof"></span>';f.parentNode.insertBefore(d,f);}}
  const secs=[...document.querySelectorAll('[data-view]')];
  secs.forEach((s,i)=>{if(s.tagName==='SECTION'&&!s.id)s.id='sec-'+s.dataset.view+'-'+(s.dataset.tab||'x')+'-'+i;});
  const pills=document.getElementById('vPills'), all=document.getElementById('vAll'), sub=document.getElementById('hdrSub');
  let st={v:'obs',t:'today'};   // landing tab: Today (decision inbox); a #view/tab hash still wins

  const ALIAS={
    // retired tabs (2026-11-10) land on the closest new tab, so old links keep working
    // merged tabs (2026-11-24): trace -> release, opt_cpu/opt_gpu -> cost, cpu explore -> tiers, cpu findings -> cost, gpu findings -> overview, gpu cost -> tiers
    obs:{release:'release',now:'today',today:'today',desk:'today',hist:'hist',history:'hist',report:'release',trend:'release',trace:'release',tracer:'release',
      coming:'coming',prs:'coming',fixed:'coming',merged:'coming',optimal:'cost',opt_cpu:'cost',opt_gpu:'cost',ci:'cost',gpuload:'cost',gpu:'cost',publicci:'cost',cost:'cost',
      overlap:'overlap',flaky:'overlap',bug:'overlap','24h':'overlap',research:'research',intake:'research',
      weekly:'weekly',full:'weekly','weekly-full':'weekly',weekly_full_build:'weekly',wfb:'weekly',   // 2026-11-26: Weekly full build tab
      impact:'impact','ci-impact':'impact','before-after':'impact',beforeafter:'impact'},   // 2026-11-26: CI impact (before / after) tab
    cpu:{matrix:'tiers',notrun:'tiers',failfast:'cost',findings:'cost',cost:'cost',explore:'tiers',overview:'overview',tiers:'tiers'},
    gpu:{mindmap:'explore',tiers:'tiers',cost:'tiers',findings:'overview',overview:'overview',explore:'explore'},
    // round 2 (B): 8 report tabs -> 3; the old tab scrolls to its own section inside the merged tab
    r1130:{baseline:'baseline',cpu:'baseline',green:'flow',retry:'flow',prs:'flow',track:'flow',flow:'flow',repro:'method',quality:'method',method:'method'}
  };
  function parseHash(){
    {const m=location.hash.match(/^#(triage|release|changes|cost|library)\/?$/i);if(m)history.replaceState(null,'','#'+IAH[m[1].toLowerCase()]);}
    if(/^#weekly(?:[-_]full(?:[-_]build)?)?\/?$/i.test(location.hash))history.replaceState(null,'','#obs/weekly');   // short link #weekly
    if(/^#(?:ci[-_]?)?impact\/?$|^#before[-_]?after\/?$/i.test(location.hash))history.replaceState(null,'','#obs/impact');   // short links #impact #ci-impact #before-after
    const h=location.hash.slice(1).split('/');
    if(TABS[h[0]]){
      st.v=h[0];
      const target=(ALIAS[h[0]]&&ALIAS[h[0]][h[1]])||h[1];
      st.t=TABS[h[0]].some(x=>x[0]===target)?target:TABS[h[0]][0][0];
      if(st.v==='obs'&&st.t==='cost') hw=(h[2]==='gpu'||SUBT['obs/'+h[1]]==='@gpu')?'gpu':'cpu';
      return h[1];
    }
    return null;
  }
  const initSub=parseHash();

  function count(v,t){return secs.filter(s=>s.dataset.view===v&&mem(v,t).includes(s.dataset.tab)&&s.tagName==='SECTION').length;}
  const inTab=s=>s.dataset.view===st.v&&mem(st.v,st.t).includes(s.dataset.tab)&&(!(st.v==='obs'&&st.t==='cost')||s.id==='nvHw'||s.dataset.tab===(hw==='gpu'?'opt_gpu':'opt_cpu'));
  function drawPills(){
    pills.replaceChildren(); pills.style.removeProperty('--accent'); pills.parentNode.querySelectorAll('.lib-hw').forEach(x=>x.remove());   // round 3: one accent for every view
    // v2: the sub-tabs are the tabs of the current top item (Library: grouped); a one-tab item shows no sub-tab row
    const own=owner(st.v,st.t);
    // round 4: Library = ONE row of tabs; the CPU / GPU test tabs share it behind a CPU / GPU switch (only one set shows)
    const hwT=st.v==='gpu'||st.v==='cpu'?st.v:lastHw;
    const rows=own==='library'?LIB.flatMap(([g,L])=>L.filter(([v])=>v!==(hwT==='gpu'?'cpu':'gpu')).map(([v,t])=>[v,t,v==='cpu'||v==='gpu'?nameOf(v,t).replace(/^(CPU|GPU) (\w)/,(m,a,b)=>b.toUpperCase()):nameOf(v,t),'',null])):IA[own].map(([v,t])=>[v,t,nameOf(v,t),'',null]);
    {const nv=document.querySelector('.vnav');if(nv)nv.classList.toggle('rd-solo',rows.length<2&&!all.checked);}
    let grp=null,box=pills;
    const sampleOnly=()=>{const cs=[...document.querySelectorAll('section[data-view="obs"][data-tab="research"] .rs-card')];return cs.length>0&&cs.every(c=>c.querySelector('.rs-badge'));};
    rows.forEach(([v,id,name,nums,g])=>{ if(v==='obs'&&id==='research'&&!(st.v==='obs'&&st.t==='research')&&sampleOnly()) return;
      if(g&&g!==grp){grp=g;box=document.createElement('span');box.className='pg';const s=document.createElement('span');s.className='grp';s.textContent=g;box.appendChild(s);pills.appendChild(box);}
      const on=v===st.v&&id===st.t;
      const b=document.createElement('button'); b.setAttribute('role','tab'); b.dataset.t=id; b.dataset.v=v; b.id='tab-'+v+'-'+id; b.setAttribute('aria-selected',String(on)); b.tabIndex=on?0:-1;
      {const ids=secs.filter(s=>s.dataset.view===v&&mem(v,id).includes(s.dataset.tab)&&s.tagName==='SECTION').map(s=>s.id);if(ids.length)b.setAttribute('aria-controls',ids.join(' '));}
      const k=document.createElement('span'); k.className='k'; k.textContent=nums; if(v==='obs'||v==='r1130'){b.append(k);b.append(document.createTextNode(' '));} b.append(document.createTextNode(name));
      const ex=(EXTRA[v]||{})[id]; if(ex){const c=document.createElement('span');c.className='c';c.textContent=ex;b.append(document.createTextNode(' '));b.appendChild(c);}
      b.addEventListener('click',()=>{show(v,id);const nb=document.getElementById('tab-'+v+'-'+id);if(nb)nb.focus({preventScroll:true});}); box.appendChild(b);
    });
    if(own==='library'&&(st.v==='cpu'||st.v==='gpu')){const sg=document.createElement('span');sg.className='rd-seg lib-hw';sg.setAttribute('role','group');sg.setAttribute('aria-label',T('Test kind','Loại test'));
      [['cpu','CPU tests','Test CPU'],['gpu','GPU tests','Test GPU']].forEach(([h,en,vn])=>{const x=document.createElement('button');x.type='button';x.dataset.hw=h;x.textContent=T(en,vn);x.setAttribute('aria-pressed',String(st.v===h));
        x.addEventListener('click',()=>{if(st.v===h)return;const i=TABS[st.v].findIndex(y=>y[0]===st.t);show(h,(TABS[h][i]||TABS[h][0])[0]);});sg.appendChild(x);});
      pills.after(sg);}
  }
  function scrollToSub(target){
    if(!target) return;
    const sub=SUBT[st.v+'/'+target];
    if(sub&&sub[0]==='@') return;   // CI cost switch: already applied, stay at the top of the tab
    setTimeout(()=>{
      let el=sub?document.getElementById(sub):null;
      if(el){if(sub!=='exQ'){const s=el.closest('section[data-view]');if(s)el=s;}}
      else if(target==='notrun') el=document.getElementById('nrSub')||document.getElementById('nr');
      else if(target==='matrix') el=document.getElementById('fm');
      else if(target==='failfast') el=document.getElementById('ffg');
      else if(target==='mindmap') el=document.getElementById('mmFit');
      else if(target!==st.t&&mem(st.v,st.t).includes(target)) el=document.querySelector('section[data-view="'+st.v+'"][data-tab="'+target+'"]');   // an old tab inside a merged tab: its own section (never the tab itself: that would scroll the page on every open)
      if(el) el.scrollIntoView({behavior:(matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'),block:'start'});
    },60);
  }
  function apply(scroll,targetSub){ lastSub=targetSub||null;
    const showAll=all.checked;
    secs.forEach(s=>{const on=showAll||inTab(s); const was=!s.classList.contains('vhide'); s.classList.toggle('vhide',!on); if(on&&!was){s.classList.remove('vshow'); void s.offsetWidth; s.classList.add('vshow');}});
    secs.forEach(s=>{if(s.tagName!=='SECTION')return;const act=!showAll&&inTab(s);if(act){s.setAttribute('role','tabpanel');s.setAttribute('aria-labelledby','tab-'+st.v+'-'+st.t);}else{s.removeAttribute('role');s.removeAttribute('aria-labelledby');}});
    document.querySelectorAll('.seg [data-v]').forEach(b=>{const on=b.dataset.v===top(st.v); b.setAttribute('aria-selected',String(on)); b.tabIndex=on?0:-1;});
    pills.hidden=showAll; drawPills(); if(sub) sub.textContent=SUB[st.v];
    document.body.dataset.v=st.v; document.body.dataset.all=showAll?'1':'0'; document.querySelectorAll('#nvHw [data-hw]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.hw===hw)));
    dispatchEvent(new CustomEvent('viewchange',{detail:{v:st.v,t:st.t,members:mem(st.v,st.t),hw,sub:lastSub}}));
    {const h='#'+st.v+'/'+st.t+(st.v==='obs'&&st.t==='cost'&&hw==='gpu'?'/gpu':''); if(!/^#(e\/|ux$|decision$|docs$)/.test(location.hash)){if(PUSH&&location.hash!==h) history.pushState(null,'',h); else history.replaceState(null,'',h);} PUSH=false;} /* #e/<kind>/<id> = entity card route (build_entity_ui.py) */ try{localStorage.setItem('ciMapView7',JSON.stringify(st));}catch(e){}
    /* round 2 C9: no auto "Fit" on open (it shrank labels to 6-7 px); the map opens at its readable default, Fit stays a button */
    if(targetSub) scrollToSub(targetSub);
    else if(scroll){const nav=document.querySelector('.vnav'),hd=document.getElementById('rdTop'); const y=nav.getBoundingClientRect().top+scrollY-(hd&&getComputedStyle(hd).position==='sticky'?hd.offsetHeight:0); if(scrollY>y) scrollTo({top:y,behavior:(matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth')});}
  }
  let lastSub=null;   // v2: the old tab a link asked for inside a merged tab (r1130/cpu opens GPU · CPU usage on CPU)
  let PUSH=false;   // round 2 (D): a tab change by the user adds a history entry, so Back returns to the previous tab
  function show(v,t,scroll=true,targetSub=null){ PUSH=true; if(v==='explore'){v=lastExp;t=null;}
    if(!TABS[v]) return;   // not a view (e.g. a section-local data-goto such as next_release.js 'nr-scope')
    if(t&&TABS[v]&&!TABS[v].some(x=>x[0]===t)){const a=ALIAS[v]&&ALIAS[v][t];const o=t;t=a&&TABS[v].some(x=>x[0]===a)?a:TABS[v][0][0];
      if(SUBT[v+'/'+o]){if(v==='obs'&&t==='cost')hw=SUBT[v+'/'+o]==='@gpu'?'gpu':'cpu';if(!targetSub)targetSub=o;}
      else if(o!==t&&mem(v,t).includes(o)&&!targetSub)targetSub=o;} if(v==='cpu'||v==='gpu')lastHw=v; if(EXP.includes(v)){lastExp=v;try{localStorage.setItem('ciMapExp',v);}catch(e){}} if(v!==st.v){st.v=v; st.t=t||TABS[v][0][0];} else if(t){st.t=t;} apply(scroll,targetSub); }
  window.vizNav={show,members:mem,owner,IA,LIB,LIBN,name:nameOf,get state(){return {v:st.v,t:st.t,hw,sub:lastSub};}};
  addEventListener('langchange',()=>drawPills());   // Library group labels are written in the current language
  window.addEventListener('hashchange',()=>{if(/^#(e\/|ux$|decision$|docs$)/.test(location.hash))return; const subT=parseHash(); apply(true,subT);});
  document.querySelectorAll('.seg [data-v]').forEach(b=>b.addEventListener('click',()=>show(b.dataset.v)));
  all.addEventListener('change',()=>apply(false));
  document.addEventListener('click',e=>{const g=e.target.closest('[data-goto]'); if(g){const [v,t]=g.dataset.goto.split('/'); if(TABS[v]||v==='explore') show(v,t);}});
  document.addEventListener('click',e=>{const b=e.target.closest('#nvHw [data-hw]'); if(b){hw=b.dataset.hw; apply(false);}});
  document.addEventListener('keydown',e=>{
    const tg=e.target&&e.target.closest?e.target:document.body;
    if(tg.closest('input,select,textarea,summary')||e.ctrlKey||e.metaKey||e.altKey) return;
    const k=e.key.toLowerCase();
    if(k==='m') show('gates','guide'); else if(k==='t') show('gates','overview'); else if(k==='g'||k==='e') show('gpu'); else if(k==='c'||k==='u') show('cpu'); else if(k==='o') show('obs','today'); else if(k==='r') show('obs','trace');
    else if((e.key==='ArrowRight'||e.key==='ArrowLeft')&&tg.closest('.seg')){ const V=[...document.querySelectorAll('.seg [data-v]')], i=V.findIndex(b=>b.dataset.v===top(st.v)), j=(i+(e.key==='ArrowRight'?1:-1)+V.length)%V.length; e.preventDefault(); show(V[j].dataset.v); V[j].focus(); }
    else if(e.key==='ArrowRight'||e.key==='ArrowLeft'){ if(!tg.closest('.pills')&&tg!==document.body) return;
      const L=flat(), i=L.findIndex(x=>x[0]===st.v&&x[1]===st.t), j=(i+(e.key==='ArrowRight'?1:-1)+L.length)%L.length; e.preventDefault(); show(L[j][0],L[j][1]); pills.querySelector('[aria-selected="true"]').focus(); }
  });
  apply(false,initSub);
})();
</script>
__SHELL__
<!-- NAV:JS:END -->
"""

# v2 app shell (REDESIGN_SPEC.md 4.2-4.7, slice 1). It builds the 48 px header and the 40 px release context bar and MOVES
# the existing controls into them (search, EN/VI, theme, Shortcuts, Help text, Show all sections, build stamp, Data age,
# Refresh data), so every id, handler and test hook keeps working. Icons: Lucide paths (ISC licence), inline, currentColor.
SHELL = r"""<script>
(function(){
  const PROJ=__PROJ__, TERMS=__TERMS__;
  const vi=()=>document.documentElement.lang==='vi',T=(e,v)=>vi()?v:e;
  const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const S=p=>'<svg class="g" viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';
  const IC={
    flag:S('<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><path d="M4 22v-7"/>'),
    pkg:S('<path d="m7.5 4.27 9 5.15"/><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/>'),
    pr:S('<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M13 6h3a2 2 0 0 1 2 2v7"/><path d="M6 9v12"/>'),
    gauge:S('<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>'),
    lib:S('<path d="m16 6 4 14"/><path d="M12 6v14"/><path d="M8 8v12"/><path d="M4 4v16"/>'),
    chev:S('<path d="m6 9 6 6 6-6"/>'),
    more:S('<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>'),
    search:S('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>'),
    scale:S('<path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="M7 21h10"/><path d="M12 3v18"/><path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/>'),
    x:S('<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>'),
    check:S('<path d="M20 6 9 17l-5-5"/>'),
    alert:S('<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>'),
    help:S('<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>')};
  const MARK='<svg class="mk" viewBox="0 0 24 24" aria-hidden="true"><rect x="1" y="1" width="22" height="22" rx="6" fill="var(--accent)"/><path d="M6.5 11.5l3.2 3.2 7.8-7.8" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><path d="M6.5 18h11" stroke="#fff" stroke-opacity=".6" stroke-width="1.8" stroke-linecap="round"/></svg>';
  // the rule engine's words (release_gate.py summary), the same in the context bar and the Triage hero
  const VW={no_go:['NO-GO','KHÔNG CẮT RC','fail','x'],unknown:['CANNOT TELL','CHƯA RÕ','attn','help'],go_with_items:['GO WITH ITEMS','CẮT RC ĐƯỢC · CÒN VIỆC','attn','alert'],go:['GO','CẮT RC ĐƯỢC','pass','check']};
  window.RDV={VW,IC};
  const NAV=[['triage','Triage','Phân loại','#obs/today','flag'],['release','Release','Phát hành','#obs/coming','pkg'],['changes','Changes','Thay đổi','#obs/overlap','pr'],
    ['cost','Baseline & cost','Baseline & chi phí','#r1130/baseline','gauge','Cost','Chi phí']];
  const el=(tag,cls)=>{const e=document.createElement(tag);if(cls)e.className=cls;return e;};
  const PHONE=matchMedia('(max-width:767px)');
  let top=null,hdr=null,nav=null,tools=null,ctx=null,fresh=null,libBtn=null,libMenu=null,moreBtn=null,moreMenu=null;
  function closeMenus(except){[[libBtn,libMenu],[moreBtn,moreMenu]].forEach(([b,m])=>{if(b&&m&&m!==except){m.hidden=true;b.setAttribute('aria-expanded','false');}});}
  function menu(btn,m){btn.addEventListener('click',e=>{e.stopPropagation();const open=m.hidden;closeMenus(m);m.hidden=!open;btn.setAttribute('aria-expanded',String(open));if(open){const f=m.querySelector('a,button,input');if(f&&e.detail===0)f.focus();}});
    m.addEventListener('keydown',e=>{if(e.key==='Escape'){m.hidden=true;btn.setAttribute('aria-expanded','false');btn.focus();e.stopPropagation();}});}
  function build(){
    if(top)return true;
    const header=document.querySelector('.wrap > header')||document.querySelector('header');if(!header||!document.querySelector('.vnav'))return false;
    top=el('div','rd-top');top.id='rdTop';header.before(top);top.appendChild(header);hdr=header;hdr.classList.add('rd-hdr');
    const brand=el('a','rd-brand');brand.href='#obs/today';brand.innerHTML=MARK;const h1=hdr.querySelector('h1');if(h1)brand.appendChild(h1);hdr.prepend(brand);
    if(PROJ){const p=el('span','rd-proj obsraw');p.textContent=PROJ;p.dataset.ux='project';brand.after(p);}
    nav=el('nav','rd-nav');nav.id='rdNav';hdr.appendChild(nav);
    hdr.appendChild(el('span','rd-sp'));tools=el('div','rd-tools');hdr.appendChild(tools);
    const more=el('div','rd-more');more.innerHTML='<button type="button" class="rd-btn ghost icon" id="rdMoreBtn" aria-haspopup="true" aria-expanded="false" aria-controls="rdMoreMenu">'+IC.more+'</button><div class="rd-menu" id="rdMoreMenu" hidden></div>';
    tools.appendChild(more);moreBtn=more.querySelector('button');moreMenu=more.querySelector('.rd-menu');menu(moreBtn,moreMenu);
    ctx=el('div','rd-ctx');ctx.id='rdCtx';ctx.setAttribute('role','region');ctx.dataset.ux='context-bar';
    ctx.innerHTML='<span class="rd-rel" data-ux="ctx-release"></span><a class="rd-chip lg rd-vchip" href="#obs/today" data-ux="ctx-verdict"></a><span class="rd-rules" data-ux="ctx-rules"></span><span class="rd-sp"></span><span class="rd-fresh"></span>';
    top.appendChild(ctx);fresh=ctx.querySelector('.rd-fresh');
    document.addEventListener('click',e=>{if(!e.target.closest('.rd-lib,.rd-more'))closeMenus(null);});
    return true;}
  function drawNav(){
    if(!nav)return;const st=window.vizNav?vizNav.state:{v:'obs',t:'today'},own=window.vizNav?vizNav.owner(st.v,st.t):'triage';
    nav.setAttribute('aria-label',T('Main','Điều hướng chính'));
    nav.innerHTML=NAV.map(([id,en,vn,h,ic,se,sv])=>`<a href="${h}" data-ia="${id}"${own===id?' aria-current="page"':''}>${IC[ic].replace('class="g"','class="g ic"')}<span class="lb-long">${esc(T(en,vn))}</span><span class="lb-short">${esc(T(se||en,sv||vn))}</span></a>`).join('')+
      `<div class="rd-lib${own==='library'?' on':''}"><button type="button" aria-haspopup="true" aria-expanded="false" aria-controls="rdLibMenu" data-ia="library">${IC.lib.replace('class="g"','class="g ic"')}<span class="lb-long">${T('Library','Thư viện')}</span><span class="lb-short">${T('Library','Thư viện')}</span>${IC.chev}</button><div class="rd-menu" id="rdLibMenu" hidden role="group" aria-label="${T('Library','Thư viện')}"></div></div>`;
    libBtn=nav.querySelector('.rd-lib>button');libMenu=nav.querySelector('#rdLibMenu');menu(libBtn,libMenu);
    if(window.vizNav){const nm=(v,t)=>{const n=vizNav.name(v,t);return window.I18N?I18N.t(n):n;};
      // round 5 (visual): 3 balanced columns - history + CI analysis | gates + CPU tests | GPU tests
      const grp=(lbl,L)=>L.length?`<div class="grp"><div class="gh">${esc(lbl)}</div>${L.map(([v,t])=>`<a href="#${v}/${t}"${st.v===v&&st.t===t?' aria-current="page"':''}>${esc(nm(v,t))}</a>`).join('')}</div>`:'';
      const G=Object.fromEntries(vizNav.LIB),TS=G.tests||[],by=k=>TS.filter(([v])=>v===k);
      libMenu.innerHTML=`<div class="col">${grp(T(...vizNav.LIBN.hist),G.hist||[])}${grp(T(...vizNav.LIBN.ci),G.ci||[])}</div>`+
        `<div class="col">${grp(T('Gates','Gate'),by('gates'))}${grp(T('CPU tests','Test CPU'),by('cpu'))}</div><div class="col">${grp(T('GPU tests','Test GPU'),by('gpu'))}</div>`;
      libMenu.addEventListener('click',e=>{if(e.target.closest('a'))closeMenus(null);});}}
  function drawMore(){
    if(!moreMenu)return;moreBtn.setAttribute('aria-label',T('More: settings and views','Thêm: cài đặt và chế độ xem'));moreBtn.title=moreBtn.getAttribute('aria-label');
    const k=document.getElementById('uxKeys');if(k&&k.parentNode!==moreMenu)moreMenu.prepend(k);
    ['vDesc','vAll'].forEach(id=>{const i=document.getElementById(id),l=i&&i.closest('label');if(l&&l.parentNode!==moreMenu)moreMenu.appendChild(l);});
    let lk=moreMenu.querySelector('.rd-links');if(!lk){moreMenu.appendChild(el('hr'));lk=el('div','rd-links');moreMenu.appendChild(lk);}
    lk.innerHTML=`<a href="#decision">${T('Print / share view','Bản in / chia sẻ')}</a><a href="#docs">${T('Area guides & PR briefs','Hướng dẫn area & tóm tắt PR')}</a><a href="#ux">${T('Design system','Design system')}</a>`+
      `<details class="rd-fold rd-terms" data-ux="terms"><summary>${T('Terms','Thuật ngữ')}</summary><dl>`+TERMS.map(([en,me,tv,mv])=>`<dt><b>${esc(T(en,tv))}</b>${vi()&&tv!==en?` <span class="obsraw">${esc(en)}</span>`:''}</dt><dd>${esc(T(me,mv))}</dd>`).join('')+`</dl></details>`;}
  function drawCtx(){
    if(!ctx)return;let O={};try{O=JSON.parse(document.getElementById('deskData').textContent).overview||{};}catch(e){}
    const G=O.gate||{},w=VW[G.verdict]||['…','…','unk','help'],c=G.counts||{},rc=G.next_rc||'';
    ctx.setAttribute('aria-label',T('Release context','Bối cảnh release'));
    ctx.querySelector('.rd-rel').innerHTML=rc?`<span>${T('Next','Tiếp theo')}</span><b class="obsraw">${esc(rc)}</b>${O.line?`<span>· ${T('line','dòng')} <span class="obsraw">${esc(O.line)}</span></span>`:''}`:'';
    const v=ctx.querySelector('.rd-vchip');v.className='rd-chip lg rd-vchip '+w[2];
    v.innerHTML=IC[w[3]]+`<span>${esc(T(w[0],w[1]))}</span>`+(c.hard?`<span>· ${T(`${c.hard} blocking`,`${c.hard} đang chặn`)}</span>`:'');
    v.title=((G.summary||[])[0]?T(G.summary[0].en,G.summary[0].vi):'');
    const r=ctx.querySelector('.rd-rules');r.innerHTML=IC.scale+`<span>${T('Fixed rules, no AI','Quy tắc cố định, không dùng AI')}</span>`;
    r.title=T('Decided by release_gate.py from measured data. No model writes the verdict.','Do release_gate.py quyết định từ dữ liệu đo được. Không có mô hình nào viết kết luận.');}
  function place(){
    if(!build())return;
    const mv=(e,host,first)=>{if(e&&e.parentNode!==host){if(first)host.prepend(e);else host.appendChild(e);}return e;};
    const more=tools.querySelector('.rd-more');
    const s=document.querySelector('.ux-search');if(s&&s.parentNode!==tools){tools.insertBefore(s,tools.firstChild);if(!s.querySelector('svg.g'))s.insertAdjacentHTML('afterbegin',IC.search);}
    const lg=document.querySelector('.lang');if(lg&&lg.parentNode!==tools)tools.insertBefore(lg,more);
    const th=document.getElementById('themeBtn');if(th&&th.parentNode!==tools)tools.insertBefore(th,more);
    // round 4: phones keep a one-line context bar; build stamp, data age and refresh live in the "more" menu there
    let fh=fresh;if(PHONE.matches&&moreMenu){fh=moreMenu.querySelector('.rd-mfresh');if(!fh){fh=el('div','rd-mfresh');moreMenu.prepend(fh);}}
    ['hdrBuilt','uxAge','hdrRefresh','hdrRefreshSt','hdrRefreshMore','rdRfPop'].forEach(id=>mv(document.getElementById(id),fh));
    drawMore();}
  function sync(){if(!nav)return;const st=vizNav.state,own=vizNav.owner(st.v,st.t);
    nav.querySelectorAll('a[data-ia]').forEach(a=>{if(a.dataset.ia===own)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
    const lb=nav.querySelector('.rd-lib');if(lb)lb.classList.toggle('on',own==='library');
    if(libMenu)libMenu.querySelectorAll('a').forEach(a=>{if(a.getAttribute('href')==='#'+st.v+'/'+st.t)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});}
  function all(){if(!build())return;drawNav();place();drawCtx();sync();}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',all);else all();
  addEventListener('load',()=>{place();drawCtx();});[300,1200,3000].forEach(ms=>setTimeout(place,ms));
  if(PHONE.addEventListener)PHONE.addEventListener('change',place);
  addEventListener('viewchange',()=>{if(nav)sync();});
  addEventListener('langchange',()=>{drawNav();drawMore();drawCtx();sync();});
})();
</script>"""


def put(page, start, end, block, anchor, before=True):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor) if before else page.index(anchor) + len(anchor)
    return page[:i] + ("" if before else "\n") + block.strip() + ("\n" if before else "") + page[i:]


def tag_sections(page):
    def fix(m):
        if "data-view=" in m.group(0):
            return m.group(0)
        tag = m.group(0)
        ahead = page[m.end(): m.end() + 400]
        n = re.search(r"<h2[^>]*>([0-9]+[a-z]?) ·", ahead)
        if not n or n.group(1) not in MAP:
            return tag
        v, t = MAP[n.group(1)]
        return tag[:-1] + f' data-view="{v}" data-tab="{t}">'
    page = re.sub(r"<section\b[^>]*>", fix, page)
    # GPU KPI tiles under the header belong to the GPU overview tab
    page = re.sub(r'<div class="tiles"(?: data-view="gpu" data-tab="overview")?>', '<div class="tiles" data-view="gpu" data-tab="overview">', page, count=1)
    if 'id="hdrSub"' not in page:
        page = page.replace('<p class="sub">How a PR becomes mergeable', '<p class="sub" id="hdrSub">How a PR becomes mergeable', 1)
    page = re.sub(r"<title>.*?</title>", "<title>Release Desk</title>", page, count=1)
    # v2 (spec 4.2): the product name only; the project name moves to the switcher slot (project.toml `title`)
    page = re.sub(r"<h1>.*?</h1>", "<h1>Release Desk</h1>", page, count=1)
    # v2 (spec P6 / slice 6): no internal file paths in the product chrome; the trust note about the numbers stays
    page = re.sub(r'<p class="note" style="margin-top:18px">Plan folder:.*?</p>',
                  '<p class="note rd-foot">Numbers are from read-only analysis of Buildkite/GitHub; the proposed path is an estimate from replaying past PRs, not a measured result.</p>',
                  page, count=1, flags=re.S)
    return page


def project_title():
    """Project name for the header switcher slot, from project/project.toml (Track B profile). None when the profile is
    missing or invalid: the slot is then left out, never guessed."""
    root = _Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root / "project"))
    try:
        import rd_project
    except ImportError:
        return None
    p = rd_project.load_or_none(root / "project" / "project.toml")
    return p.title if p else None


REFRESH_BTN = '<div id="rdRfPop" role="region" aria-label="Refresh progress" hidden></div><style>#rdRfPop{position:absolute;z-index:70;width:min(600px,94vw);box-sizing:border-box;background:var(--surface-1);border:1px solid var(--border);border-radius:8px;box-shadow:var(--ux-e2);padding:12px;color:var(--text-primary);font-size:13px;text-align:left;font-weight:400;max-height:min(75vh,760px);overflow:auto}#rdRfPop[hidden]{display:none}#rdRfPop table{width:100%;border-collapse:collapse}#rdRfPop td{padding:4px 6px;border-top:1px solid var(--border);vertical-align:top}#rdRfPop .rd-g th{text-align:left;font-size:12px;font-weight:600;color:var(--text-secondary);padding:8px 6px 2px}.rd-bar{height:6px;border-radius:3px;background:var(--border);overflow:hidden;margin:6px 0 4px}.rd-bar>i{display:block;height:100%;background:var(--accent);transition:width .4s}#rdRfPop .rd-ic{width:16px;text-align:center;font-weight:600}.rd-done .rd-ic{color:var(--ok)}.rd-running .rd-ic{color:var(--accent);animation:rdp 1.2s infinite}.rd-running td{background:var(--accent-subtle)}.rd-failed .rd-ic,.rd-failed .rd-n{color:var(--bad)}.rd-pending td,.rd-skipped td{color:var(--text-secondary)}.rd-src{display:block;font-size:12px;color:var(--text-secondary)}.rd-s{white-space:nowrap;color:var(--text-secondary);text-align:right;font-variant-numeric:tabular-nums}@keyframes rdp{50%{opacity:.3}}@media (prefers-reduced-motion:reduce){.rd-running .rd-ic{animation:none}.rd-bar>i{transition:none}}@media (max-width:640px){#rdRfPop{position:fixed;left:8px;right:8px;width:auto;max-height:70vh}}@media (max-width:480px){#rdRfPop td.rd-s{display:none}}#hdrRefreshMore{background:none;border:0;color:var(--accent-text);cursor:pointer;font-size:13px;padding:0 4px;margin-left:2px}#hdrRefreshMore:focus-visible{outline:2px solid var(--ux-focus)}</style><button type="button" id="hdrRefresh" class="ux-btn" hidden style="margin-left:8px;font-size:12px;padding:2px 10px"></button><span id="hdrRefreshSt" role="status" aria-live="polite" style="margin-left:8px;font-size:12px"></span><button type="button" id="hdrRefreshMore" hidden aria-expanded="false" aria-controls="rdRfPop"></button><!--/rdRefresh-->'
REFRESH_JS = '<script>(function(){/* round 3: "Refresh data" runs the 07:00 pipeline (scheduled task ops-app-refresh); round 4: per-source progress panel */\nconst PROT=window.__rdProto||location.protocol,HOST=window.__rdHost||location.hostname;   // __rd*: test hooks (ux_round3.py)\nconst local=/^(127\\.0\\.0\\.1|localhost|\\[::1\\])$/.test(HOST)&&PROT===\'http:\',web=!local&&PROT===\'https:\';\nconst $=id=>document.getElementById(id),b=$(\'hdrRefresh\'),st=$(\'hdrRefreshSt\'),tg=$(\'hdrRefreshMore\'),pop=$(\'rdRfPop\');if(!b||!st||!tg||!pop||!(local||web))return;\nconst vi=()=>document.documentElement.lang===\'vi\',L=(e,v)=>vi()?v:e,esc=s=>String(s==null?\'\':s).replace(/[&<>"]/g,c=>({\'&\':\'&amp;\',\'<\':\'&lt;\',\'>\':\'&gt;\',\'"\':\'&quot;\'}[c]));\nconst API=web?\'/api/refresh\':\'/api/refresh/status\',EVERY=web?10000:3000;\nlet t0=null,timer=null,P=null,run=false,queued=false,fin=null,watch=false;   // P = progress {running,done,total,elapsed_s,outcome,steps[]}; fin = finished outcome of a run seen here\nconst IC={done:\'✓\',running:\'●\',pending:\'○\',skipped:\'–\',failed:\'✕\'};\nconst GR=[[\'collect\',[\'observe_collect\',\'observe_ops_collect\',\'git_fetch\',\'overlap_collect\',\'mp_pr_collect\',\'collect_release\',\'collect_weekly\',\'etl_window\'],\'Pull new data\',\'Lấy dữ liệu mới\'],\n  [\'build\',[\'ingest_files\',\'build_page\',\'verify_page\',\'build_today\',\'export_static\',\'check_sync\',\'check_app\'],\'Build and check\',\'Build & kiểm tra\'],\n  [\'ship\',[\'publish\',\'digest\',\'d1_push\',\'d1_verify\',\'pages_deploy\'],\'Go live\',\'Đưa lên\']];\nconst NV=[[\'upload failed (the release PC copy is live)\',\'upload lỗi (bản trên máy release vẫn chạy)\'],[\'Buildkite: kept old data (no token)\',\'Buildkite: giữ dữ liệu cũ (chưa có token)\'],\n  [\'stopped after a failed step\',\'dừng vì bước trước lỗi\'],[\'fetch failed (old refs kept)\',\'fetch lỗi (giữ ref cũ)\'],[\'no Buildkite token\',\'chưa có token Buildkite\'],[\'offline run\',\'chạy offline\'],\n  [\'GitHub runs\',\'run GitHub\'],[\'Buildkite builds\',\'build Buildkite\'],[\'weekly runs\',\'run weekly\'],[\'weekly builds\',\'build weekly\'],[\'reports\',\'report\'],[\'open PRs\',\'PR đang mở\'],[\'PRs\',\'PR\'],[\'changed files\',\'file thay đổi\'],[\'views OK\',\'view OK\'],\n  [\' passed\',\' đạt\'],[\' failed\',\' lỗi\'],[\' errors\',\' lỗi\'],[\' hits\',\' lỗi\'],[\'in ops.db\',\'trong ops.db\'],[\'builds\',\'build\'],[\'tags\',\'tag\'],[\'artifacts\',\'artifact\'],\n  [\'uploaded\',\'đã upload\'],[\'fetched\',\'đã fetch\'],[\'live \',\'lên bản \'],[\'snapshot\',\'snapshot\']];\nconst note=n=>{if(!n)return\'\';let s=String(n);if(vi())for(const[e,v]of NV)s=s.split(e).join(v);return s;};\nconst dur=s=>s==null?\'\':s<60?s+(vi()?\' giây\':\' s\'):Math.floor(s/60)+(vi()?\' phút \':\' min \')+(s%60?String(s%60).padStart(2,\'0\')+(vi()?\' giây\':\' s\'):\'\');\nconst label=()=>{b.textContent=L(\'Refresh data\',\'Làm mới dữ liệu\');tg.textContent=L(\'Progress\',\'Tiến trình\')+(pop.hidden?\' ▾\':\' ▴\');\n  b.title=web?L(\'Ask the release PC to pull every data source again, rebuild, check and publish this page (about 5–10 min). The progress panel shows each source.\',\'Yêu cầu máy release kéo lại mọi nguồn dữ liệu, build, kiểm tra và publish trang này (khoảng 5–10 phút). Bảng tiến trình cho thấy từng nguồn.\')\n    :L(\'Pull every data source again, rebuild, check and publish here (about 4–7 min). The progress panel shows each source.\',\'Kéo lại mọi nguồn dữ liệu, build, kiểm tra và publish tại máy này (khoảng 4–7 phút). Bảng tiến trình cho thấy từng nguồn.\');};\nconst color=k=>{st.style.color=k===\'bad\'?\'var(--bad)\':k===\'ok\'?\'var(--ok)\':k===\'warn\'?\'var(--warn)\':\'var(--text-secondary)\';};\nconst OUT={ok:[\'Done: new data is live\',\'Xong: dữ liệu mới đã lên\',\'ok\'],warn:[\'Done, with a warning\',\'Xong, có cảnh báo\',\'warn\'],failed:[\'Failed: the live page was not changed\',\'Lỗi: trang đang chạy giữ nguyên\',\'bad\'],busy:[\'Another refresh was running\',\'Đang có lần làm mới khác\',\'warn\']};\nfunction line(){if(run){const cur=P&&P.steps.find(s=>s.state===\'running\');st.textContent=P?`${P.done}/${P.total} · ${cur?(vi()?cur.vi:cur.en):\'…\'} · ${dur(P.elapsed_s)}`:L(\'Starting on the release PC…\',\'Đang khởi động trên máy release…\');color(\'\');return;}\n  if(queued){st.textContent=L(\'Request sent: the release PC starts within 2 min\',\'Đã gửi yêu cầu: máy release sẽ bắt đầu trong ≤ 2 phút\');color(\'\');return;}\n  if(fin){const o=OUT[fin]||OUT.ok;st.textContent=L(o[0],o[1])+(P&&P.elapsed_s?\' · \'+dur(P.elapsed_s):\'\');color(o[2]);return;}\n  st.textContent=\'\';}\nfunction draw(){label();line();tg.hidden=!P&&!run&&!queued;if(pop.hidden)return;\n  if(!P){pop.innerHTML=`<p style="margin:0">${run||queued?L(\'Waiting for the release PC to start the run…\',\'Đang chờ máy release bắt đầu…\'):L(\'No refresh has run yet.\',\'Chưa có lần làm mới nào.\')}</p>`;return;}\n  const by={};P.steps.forEach(s=>by[s.id]=s);const pct=P.total?Math.round(100*P.done/P.total):0;\n  const head=run?L(\'Refreshing every data source\',\'Đang làm mới mọi nguồn dữ liệu\'):fin?L(OUT[fin][0],OUT[fin][1]):(L(\'Last refresh\',\'Lần làm mới gần nhất\')+(P.started?\' · \'+P.started.slice(0,16).replace(\'T\',\' \'):\'\')+(P.outcome&&OUT[P.outcome]?\' · \'+L(OUT[P.outcome][0],OUT[P.outcome][1]):\'\'));\n  let h=`<div style="display:flex;justify-content:space-between;gap:8px;font-weight:600"><span>${esc(head)}</span><span class="rd-s">${P.done}/${P.total} · ${esc(dur(P.elapsed_s))}</span></div>`+\n    `<div class="rd-bar" role="progressbar" aria-valuemin="0" aria-valuemax="${P.total}" aria-valuenow="${P.done}" aria-label="${esc(L(\'Steps done\',\'Số bước xong\'))}"><i style="width:${pct}%"></i></div><table><tbody>`;\n  for(const[g,ids,ge,gv]of GR){const rows=ids.map(i=>by[i]).filter(Boolean);if(!rows.length)continue;h+=`<tr class="rd-g"><th colspan="4">${esc(L(ge,gv))}</th></tr>`;\n    for(const s of rows)h+=`<tr class="rd-${s.state}"><td class="rd-ic" aria-label="${esc(s.state)}">${IC[s.state]||\'?\'}</td><td>${esc(vi()?s.vi:s.en)}<span class="rd-src">${esc(s.src)}</span></td><td class="rd-n">${esc(note(s.note))}</td><td class="rd-s">${esc(s.state===\'pending\'||s.state===\'skipped\'?\'\':dur(s.secs))}</td></tr>`;}\n  h+=\'</tbody></table>\';if(fin&&fin!==\'failed\')h+=`<p style="margin:10px 0 0"><button type="button" class="ux-btn" id="rdRfReload">${esc(L(\'Reload to see the new data\',\'Tải lại để xem dữ liệu mới\'))}</button></p>`;\n  pop.innerHTML=h;const rl=$(\'rdRfReload\');if(rl)rl.onclick=()=>location.reload();}\nfunction place(){if(matchMedia(\'(max-width:640px)\').matches){pop.style.left=\'\';pop.style.top=(b.getBoundingClientRect().bottom+6)+\'px\';return;}pop.style.left=Math.max(0,Math.min(b.offsetLeft,(pop.offsetParent||document.body).clientWidth-pop.offsetWidth-8))+\'px\';pop.style.top=(b.offsetTop+b.offsetHeight+6)+\'px\';}\nfunction open(v){pop.hidden=!v;tg.setAttribute(\'aria-expanded\',String(v));draw();if(v)place();}\ntg.addEventListener(\'click\',e=>{e.stopPropagation();open(pop.hidden);});\ndocument.addEventListener(\'click\',e=>{if(!pop.hidden&&!pop.contains(e.target)&&e.target!==b&&e.target!==tg)open(false);});\ndocument.addEventListener(\'keydown\',e=>{if(e.key===\'Escape\'&&!pop.hidden){open(false);tg.focus();e.stopPropagation();}},true);\nfunction take(j){if(web){const s=j.status||{};P=s.progress||P;queued=!!j.queued&&s.state!==\'running\';run=s.state===\'running\';\n    if((t0||watch)&&!run&&!queued&&s.at&&(watch||Date.parse(s.at)>=t0-5000))fin=s.state===\'failed\'?\'failed\':(s.result===\'warn\'?\'warn\':\'ok\');}\n  else{P=j.progress||P;run=!!j.running;const l=j.last||{};if((t0||watch)&&!run&&l.at&&(watch||Date.parse(l.at)>=t0-5000))fin=l.status===\'failed\'?\'failed\':l.status===\'warn\'?\'warn\':\'ok\';}\n  if(run)watch=true;if(fin){watch=false;t0=null;if(timer){clearInterval(timer);timer=null;}}b.disabled=run||queued;draw();}\nasync function poll(){try{const r=await fetch(API,{cache:\'no-store\'});if(!r.ok)throw 0;take(await r.json());}catch(e){st.textContent=L(\'Server not reachable\',\'Không kết nối được server\');color(\'bad\');}}\nconst go=()=>{if(!timer)timer=setInterval(poll,EVERY);};\nb.addEventListener(\'click\',async e=>{e.stopPropagation();b.disabled=true;t0=Date.now();fin=null;P=null;st.textContent=L(\'Starting…\',\'Đang bắt đầu…\');color(\'\');open(true);\n  try{const r=await fetch(\'/api/refresh\',{method:\'POST\',headers:{\'X-Release-Desk\':\'refresh\'}});const j=await r.json().catch(()=>({}));\n    if(r.status===409){watch=true;run=true;}else if(web?r.status!==202:!(r.ok&&j.started)){b.disabled=false;t0=null;st.textContent=web?L(\'Could not send the request.\',\'Không gửi được yêu cầu.\'):L(\'Could not start the refresh task.\',\'Không khởi động được task làm mới.\');color(\'bad\');return;}\n    else if(web)queued=true;else run=true;\n    draw();go();poll();}catch(err){b.disabled=false;t0=null;st.textContent=L(\'Server not reachable\',\'Không kết nối được server\');color(\'bad\');}});\naddEventListener(\'langchange\',draw);\nfetch(API,{cache:\'no-store\'}).then(r=>r.ok?r.json():null).then(j=>{if(!j||(web&&j.enabled!==true)){b.hidden=true;tg.hidden=true;return;}   // web without the function / KV: stay hidden, no error\n  b.hidden=false;take(j);if(run||queued){watch=true;go();}}).catch(()=>{b.hidden=true;tg.hidden=true;});\nlabel();})();</script>'


def main():
    page = open(PAGE, encoding="utf-8").read()
    page = tag_sections(page)
    page = put(page, "/* NAV:CSS:START */", "/* NAV:CSS:END */", CSS, "@media (max-width:980px)")
    page = put(page, "<!-- NAV:HTML:START -->", "<!-- NAV:HTML:END -->", HTML, "</header>", before=False)
    from i18n_vi import GLOSSARY
    shell = SHELL.replace("__PROJ__", json.dumps(project_title(), ensure_ascii=False).replace("</", "<\\/"))
    shell = shell.replace("__TERMS__", json.dumps([list(g) for g in GLOSSARY], ensure_ascii=False).replace("</", "<\\/"))
    page = put(page, "<!-- NAV:JS:START -->", "<!-- NAV:JS:END -->", JS.replace("__SHELL__", shell), "</body>")
    # round 2 B2 / B3: build time + oldest data source under the header (filled by JS from deskData; language aware)
    from datetime import datetime, timezone
    built = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stamp = (f'<p class="ux-built" id="hdrBuilt" data-built="{built}" style="margin:2px 0 0;font-size:12px;color:var(--text-secondary)"></p>'
             '<script>(function(){const p=document.getElementById("hdrBuilt");if(!p)return;'
             'const draw=()=>{const vi=document.documentElement.lang==="vi",b=p.dataset.built;let O={};'
             'try{O=JSON.parse(document.getElementById("deskData").textContent).overview||{};}catch(e){}'
             'const ag=(O.ages||[]).map(a=>[a.label.split(" (")[0],(Date.now()-Date.parse(a.at))/36e5]).filter(a=>isFinite(a[1])).sort((x,y)=>y[1]-x[1]);'
             'const f=h=>h<48?Math.round(h)+(vi?" giờ":" h"):Math.round(h/24)+(vi?" ngày":" d");'
             'const old=ag[0];p.textContent=(vi?"Build lúc ":"Built ")+b.slice(0,16).replace("T"," ")+" UTC";p.title=old?(vi?"Nguồn dữ liệu cũ nhất: ":"Oldest data source: ")+old[0]+" ("+f(old[1])+")":"";};'
             'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",draw);else draw();addEventListener("langchange",draw);})();</script>')
    # round 3: drop the old button + its script first, so the old stamp is again "<p></p><script>" and the stamp regex removes it
    # (before, each build left one stale stamp with a duplicate id="hdrBuilt")
    page, n_rf = re.subn(r'<div id="rdRfPop".*?<!--/rdRefresh-->', '', page, count=1, flags=re.S)   # round 4 markup (progress panel)
    if not n_rf:
        page = re.sub(r'<button type="button" id="hdrRefresh".*?</span>', '', page, count=1, flags=re.S)
    page = re.sub(r'<script>\(function\(\)\{/\* round 3: "Refresh data".*?\}\)\(\);</script>', '', page, count=1, flags=re.S)
    page = re.sub(r'<p class="ux-built" id="hdrBuilt"[^>]*></p><script>\(function\(\)\{const p=document.getElementById\("hdrBuilt"\).*?\}\)\(\);</script>', '', page, flags=re.S)
    stamp = stamp.replace('></p><script>', '></p>' + REFRESH_BTN + '<script>', 1) + REFRESH_JS   # round 3: local "Refresh data" button
    page = page.replace('<!-- NAV:HTML:START -->', stamp + '<!-- NAV:HTML:START -->', 1)
    open(PAGE, "w", encoding="utf-8").write(page)
    tagged = re.findall(r'data-view="(\w+)" data-tab="(\w+)"', page)
    print("tagged", len(tagged), sorted(set(tagged)))


if __name__ == "__main__":
    main()
