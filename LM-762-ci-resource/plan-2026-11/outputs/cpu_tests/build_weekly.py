"""Release · 'Weekly full build' tab (#obs/weekly, alias #weekly), 2026-11-26. Idempotent.

Source: GitHub Actions workflow .github/workflows/weekly_full_build.yml on LMCache/LMCache dev (one job per device lane:
CUDA, XPU, later AMD / RBLN). Each lane uploads report.json (.github/scripts/weekly_full_build.py): the Buildkite child
pipelines of the lane and the problems that fail the run. ops-app collect_weekly.py stores runs -> lanes -> pipelines ->
problems in ops.db; export_page_data.py writes them to release_desk.json ('weekly'); this module embeds them.

Four sections, all drawn by JS (EN / VI through T(en, vi), the page's .dk-* design system):
  7A  hero      status of the run (PASSED / FAILED / RUNNING / TIMED OUT / CANCELLED), meta, 4 tiles, compare link
  7B  devices   CUDA · XPU · AMD · RBLN: lane state, duration, GitHub job, pass bar, Buildkite pipelines
  7C  problems  device -> pipeline -> problem (kind chip, label, exit status, copy-able debug / re-run commands)
  7D  trend     12-week strip + history table; a click (or Enter / Space, arrow keys in the strip) re-draws 7A-7C for that run
Run after build_desk.py (build_page.py does).
"""
import json
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = str(Path(__file__).resolve().parents[2] / "06_PR_TO_CI_VISUAL.html")
DESK = os.path.join(HERE, "release_desk.json")

HTML = r"""
<!-- WEEKLY:HTML:START -->
<section class="card" data-view="obs" data-tab="weekly" id="wkHero"><div class="head"><h2 id="wkHeroH">Weekly full build</h2></div><div id="wkHeroB"></div></section>
<section class="card" data-view="obs" data-tab="weekly" id="wkDev"><div class="head"><h2 id="wkDevH">Device lanes</h2></div><div id="wkDevB"></div></section>
<section class="card" data-view="obs" data-tab="weekly" id="wkProb"><div class="head"><h2 id="wkProbH">Problems</h2></div><div id="wkProbB"></div></section>
<section class="card" data-view="obs" data-tab="weekly" id="wkTrend"><div class="head"><h2 id="wkTrendH">Trend</h2></div><div id="wkTrendB"></div></section>
<!-- WEEKLY:HTML:END -->
"""

CSS = r"""
/* WEEKLY:CSS:START */
.wk-top{display:flex;gap:14px;align-items:center;flex-wrap:wrap;margin:0 0 12px}
/* v2 (REDESIGN_SPEC.md 5.2): the verdict is ONE .rd-chip.lg (glyph + word); lanes and tiles carry no state colour of their own */
.wk-top>.rd-chip.lg{flex:none}
.rd-chip.run>svg.g.spin{animation:wkSpin 1.6s linear infinite}@keyframes wkSpin{to{transform:rotate(360deg)}}
@keyframes wkPulse{50%{opacity:.3}}
@media (prefers-reduced-motion:reduce){.rd-chip.run>svg.g.spin,.wk-cell i.r{animation:none!important}}
.wk-meta{min-width:0;flex:1 1 280px;font-size:13px;color:var(--text-2);line-height:1.55}
.wk-meta b{color:var(--text-1)}
.wk-meta .obsraw{overflow-wrap:anywhere}
.wk-tiles{grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:0!important;margin:12px 0;border:1px solid var(--border);border-radius:var(--r-box)}
.wk-tiles>.dk-tile{border:0;border-radius:0;background:transparent}.wk-tiles>.dk-tile+.dk-tile{border-left:1px solid var(--divider)}
#wkHero .dk-hint{background:none;padding:0;margin-top:8px;color:var(--text-2)}
.wk-line{margin:10px 0 0;font-size:13px;color:var(--text-2);line-height:1.6}
.wk-line .rd-chip{margin-right:4px}
.wk-btn{all:unset;cursor:pointer;font-size:12.5px;font-weight:600;color:var(--accent-text);padding:1px 6px;border-radius:6px;border:1px solid var(--border)}
.wk-btn:hover{border-color:var(--accent-text)}.wk-btn:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.wk-devs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0}
.wk-dev{padding:4px 16px 8px;min-width:0}.wk-dev:first-child{padding-left:0}.wk-dev+.wk-dev{border-left:1px solid var(--divider)}
.wk-dev.off h3{color:var(--text-2)}
.wk-dev h3{margin:0 0 6px;font-size:14px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.wk-bar{display:flex;gap:2px;height:8px;margin:8px 0 6px;border-radius:4px;overflow:hidden;background:var(--surface-2)}
.wk-bar i{flex:1;background:var(--ok)}.wk-bar i.f{background:var(--bad)}.wk-bar i.t{background:var(--warn)}.wk-bar i.r{background:var(--info)}.wk-bar i.c{background:var(--text-3)}
.wk-pl{list-style:none;margin:6px 0 0;padding:0;font-size:12.5px}
.wk-pl li{display:flex;gap:6px;align-items:center;padding:4px 0;border-top:1px solid var(--divider);min-width:0}
.wk-pl li:first-child{border-top:0}
.wk-pl .nm{flex:1;min-width:0;overflow-wrap:anywhere;color:var(--text-1)}
.wk-pl .rd-chip{flex:0 0 auto}
.wk-pl a{flex:0 0 auto;white-space:nowrap}
.wk-ok-line{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:13px;color:var(--text-1)}
.wk-hist .rd-chip+.rd-chip{margin-left:4px}
.wk-prob td{vertical-align:top}
.wk-prob td.ex,.wk-prob td.cp,.wk-prob td.lk{white-space:nowrap}.wk-prob td.ex{width:64px}.wk-prob td.lk{width:56px}.wk-prob td.cp{width:28px;padding-top:4px;padding-bottom:4px}   /* fixed widths: the columns line up across the per-pipeline tables */
.wk-hist td .obsraw.sha{font-family:var(--mono);font-size:var(--fs-code)}
.wk-prob .lab{overflow-wrap:anywhere;color:var(--text-1)}
.wk-prob .det{display:block;margin-top:2px;font-size:12px;color:var(--text-2);overflow-wrap:anywhere}
.wk-trend{display:flex;flex-wrap:wrap;gap:6px 4px;align-items:flex-end;margin:4px 0 6px}
.wk-wk{display:flex;flex-direction:column;align-items:center;gap:3px;min-width:22px}
.wk-wk .cells{display:flex;gap:2px;align-items:center;min-height:30px}
.wk-wk .wl{font-size:12px;color:var(--text-3);font-variant-numeric:tabular-nums}
.wk-cell{all:unset;cursor:pointer;display:inline-flex;padding:2px;border-radius:6px;border:2px solid transparent}
.wk-cell i{display:block;width:14px;height:22px;border-radius:3px;background:var(--text-3)}
.wk-cell i.p{background:var(--ok)}.wk-cell i.f{background:var(--bad)}.wk-cell i.t{background:var(--warn)}.wk-cell i.r{background:var(--info);animation:wkPulse 1.4s ease-in-out infinite}.wk-cell i.c{background:repeating-linear-gradient(135deg,var(--text-3) 0 2px,transparent 2px 5px);box-shadow:inset 0 0 0 1.5px var(--text-3)}
.wk-cell:hover{border-color:var(--border-strong)}
.wk-cell:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.wk-cell[aria-pressed="true"]{border-color:var(--accent)}
.wk-none{display:block;width:14px;height:2px;border-radius:1px;background:var(--border-strong);margin:14px 4px}   /* a quiet baseline tick, not an empty box */
.wk-legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--text-2);margin:2px 0 10px}
.wk-legend i{display:inline-block;width:10px;height:14px;border-radius:2px;vertical-align:-2px;margin-right:4px;background:var(--text-3)}
.wk-legend i.p{background:var(--ok)}.wk-legend i.f{background:var(--bad)}.wk-legend i.t{background:var(--warn)}.wk-legend i.r{background:var(--info)}.wk-legend i.c{background:repeating-linear-gradient(135deg,var(--text-3) 0 2px,transparent 2px 5px);box-shadow:inset 0 0 0 1.5px var(--text-3)}.wk-legend i.n{height:2px;vertical-align:3px;background:var(--border-strong)}
.wk-hist tbody tr{cursor:pointer}
.wk-hist tbody tr:hover td{background:var(--surface-2)}
.wk-hist tbody tr.sel td{background:var(--accent-subtle)}
.wk-pick{all:unset;cursor:pointer;font-weight:650;color:var(--accent-text);white-space:nowrap}
.wk-pick:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.wk-hist td{white-space:nowrap}
@media (max-width:1100px){.wk-devs{grid-template-columns:repeat(2,minmax(0,1fr))}.wk-dev:nth-child(odd){border-left:0;padding-left:0}.wk-dev:nth-child(n+3){border-top:1px solid var(--divider);padding-top:12px}}
@media (max-width:700px){.wk-tiles{grid-template-columns:repeat(2,minmax(0,1fr))!important}.wk-tiles>.dk-tile:nth-child(3){border-left:0}.wk-tiles>.dk-tile:nth-child(n+3){border-top:1px solid var(--divider)}}
@media (max-width:520px){.wk-devs{grid-template-columns:1fr}.wk-dev{border-left:0!important;padding-left:0}.wk-dev+.wk-dev{border-top:1px solid var(--divider);padding-top:12px}}
.wk-next{margin:2px 0 6px;color:var(--text-2);font-size:var(--fs-body-sm)}.wk-next .rd-btn{margin-left:6px}
/* phones: a problem row stacks (chip + exit + copy + link on one line, the label below at full width) */
@media (max-width:700px){.viz-root table.wk-prob,.wk-prob tbody,.wk-prob tr{display:block!important;width:100%}.wk-prob tr{padding:6px 0;border-bottom:1px solid var(--border)}
  .wk-prob td{display:inline-block;width:auto!important;border:0!important;padding:2px 6px 2px 0!important;vertical-align:middle}.wk-prob td:nth-child(2){display:block;padding:4px 0!important}}
/* WEEKLY:CSS:END */
"""

JS = r"""
<!-- WEEKLY:JS:START -->
<script id="weeklyData" type="application/json">__DATA__</script>
<script>
(function(){
  let W;try{W=JSON.parse(document.getElementById('weeklyData').textContent);}catch(e){return;}
  W=W||{};const RUNS=W.runs||[],DEV=W.devices||['cuda','xpu','amd','rbln'],REPO=W.repo||'LMCache/LMCache';
  const T=(en,vi)=>(window.I18N&&I18N.lang==='vi')?vi:en;
  const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const raw=s=>`<span class="obsraw">${esc(s)}</span>`;
  const a=(u,t,cls)=>u?`<a href="${esc(u)}" target="_blank" rel="noopener"${cls?` class="${cls}"`:''}>${t}</a>`:t;
  const day=s=>s?String(s).slice(0,10):'–';
  const when=s=>s?String(s).slice(0,16).replace('T',' ')+' UTC':'–';
  const hrs=s=>s?(Date.now()-Date.parse(s))/36e5:NaN;
  const ago=s=>{const h=hrs(s);if(!isFinite(h))return '';return h<1?T('just now','vừa xong'):h<48?T(Math.round(h)+' h ago',Math.round(h)+' giờ trước'):T(Math.round(h/24)+' days ago',Math.round(h/24)+' ngày trước');};
  const mins=(x,y)=>x&&y?(Date.parse(y)-Date.parse(x))/6e4:null;
  const dur=m=>{if(m==null||!isFinite(m))return '–';m=Math.round(m);const h=Math.floor(m/60),r=m%60;return h?T(`${h} h ${r} min`,`${h} giờ ${r} phút`):T(`${r} min`,`${r} phút`);};
  const sha=s=>s?String(s).slice(0,8):'–';
  const DN={cuda:'CUDA',xpu:'XPU',amd:'AMD',rbln:'RBLN'},dn=d=>DN[d]||String(d).toUpperCase();
  // run status: [css class of the big pill, EN, VI, strip class]
  // one status palette for the whole tab: passed green · failed red · timed out amber · running blue (pulsing) · cancelled grey dashed · not run outline
  // v2 (REDESIGN_SPEC.md 3.5 / 5.2): every status is one .rd-chip (glyph + text): pass · fail · attn (timed out, skipped) · run · unk (cancelled, not run)
  const SV=p=>'<svg class="g" viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';
  const IC={pass:SV('<path d="M20 6 9 17l-5-5"/>'),fail:SV('<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>'),
    attn:SV('<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>'),
    run:SV('<path d="M21 12a9 9 0 1 1-6.22-8.56"/>').replace('class="g"','class="g spin"'),stale:SV('<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>'),
    unk:SV('<path d="M5 12h14"/>')};
  const rchip=(k,txt,extra)=>`<span class="rd-chip ${k}"${extra||''}>${IC[k.split(' ')[0]]||''}${txt}</span>`;
  const CH={passed:'pass',failed:'fail',timed_out:'attn',running:'run',cancelled:'unk',canceled:'unk',not_run:'unk',not_created:'unk'};
  // run status: [chip state, EN, VI, strip class]; sentence case (ux_weekly.py W-1 only needs a status word, any case)
  const ST={passed:['pass','Passed','Đạt','p'],failed:['fail','Failed','Lỗi','f'],timed_out:['attn','Timed out','Quá giờ','t'],
    running:['run','Running','Đang chạy','r'],cancelled:['unk','Cancelled','Đã hủy','c']};
  const st=v=>ST[v]||['unk',String(v||'?'),String(v||'?'),''];
  const LANE={passed:['pass','passed','đạt'],failed:['fail','failed','lỗi'],timed_out:['attn','timed out','quá giờ'],running:['run','running','đang chạy'],
    cancelled:['unk','cancelled','đã hủy'],not_run:['unk','Not run / skipped','Không chạy / bỏ qua'],did_not_run:['unk','did not run','không chạy']};
  // round 2 (decision #6): a Buildkite build that stayed scheduled / not created never ran: not a failure, not a problem
  const NORUN=p=>['scheduled','not_created','not_run'].includes(p.state);
  const laneSt=l=>!l?'not_run':(l.pipelines||[]).length&&(l.pipelines||[]).every(NORUN)?'did_not_run':l.state;
  const laneChip=s=>{const x=LANE[s]||['unk',s,s];return rchip(x[0],esc(T(x[1],x[2])));};
  const KIND={failed:['fail','failed','lỗi'],not_run:['fail','not run','không chạy'],build:['fail','build failed','build lỗi'],missing:['fail','expected job did not run','job mong đợi không chạy'],
    suite_skipped:['attn','suite skipped','bỏ qua suite'],workload_skipped:['attn','workload skipped','bỏ qua workload'],soft_failed:['attn','soft failed','lỗi mềm']};
  const kindChip=k=>{const x=KIND[k]||['fail',k,k];return rchip(x[0],esc(T(x[1],x[2])));};
  const PST={passed:['passed','đạt'],failed:['failed','lỗi'],canceled:['canceled','đã hủy'],running:['running','đang chạy'],not_created:['did not run','không chạy'],scheduled:['did not run','không chạy']};
  const TRIG={schedule:['scheduled','theo lịch'],workflow_dispatch:['manual','chạy tay']};
  const trig=e=>TRIG[e]?T(...TRIG[e]):raw(e||'?');
  // per-run numbers
  const lanesOf=r=>DEV.map(d=>[d,(r.lanes||{})[d]]).concat(Object.keys(r.lanes||{}).filter(d=>!DEV.includes(d)).map(d=>[d,r.lanes[d]]));
  const ran=r=>lanesOf(r).filter(([,l])=>l&&l.state!=='not_run'&&laneSt(l)!=='did_not_run');
  const pipes=r=>ran(r).flatMap(([d,l])=>(l.pipelines||[]).map(p=>({...p,device:d})));
  const PQ=p=>(p.problems||[]).filter((q,i,a)=>!(q.kind==='build'&&a.length>1));
  const probs=r=>pipes(r).filter(p=>!NORUN(p)).flatMap(p=>PQ(p).map(q=>({...q,device:p.device,slug:p.slug,number:p.number,purl:p.url})));
  const pOK=p=>!(p.problems||[]).length&&p.state==='passed';
  const hasRep=r=>ran(r).some(([,l])=>l.report);
  const done=r=>['passed','failed','timed_out'].includes(r.verdict);
  const pkey=q=>[q.device,q.slug,q.kind,q.label||q.detail||''].join('|');
  const wall=r=>mins(r.first_job_at,r.last_job_at);
  const NEWEST=RUNS[0]||null,DEFAULT=RUNS.find(r=>r.verdict!=='cancelled')||NEWEST;
  let SEL=DEFAULT?DEFAULT.run_id:null;
  const byId=id=>RUNS.find(r=>String(r.run_id)===String(id));
  const set=(id,h,body)=>{const e=document.getElementById(id);if(!e)return;e.querySelector('h2').textContent=h;/* v2: no section number */document.getElementById(id+'B').innerHTML=body;};
  const tile=(k,v,d,cls)=>`<div class="dk-tile${cls?' '+cls:''}"><div class="k">${k}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;

  function hero(r){
    if(!r)return `<p class="dk-mute">${T('No weekly full build run in the last 12 weeks.','Không có lần chạy weekly full build nào trong 12 tuần qua.')}</p>`+schedLine();
    const s=st(r.verdict),idx=RUNS.indexOf(r);
    const staleH=hrs(NEWEST&&NEWEST.created_at),stale=staleH>8*24?` ${rchip('stale',`${T('Stale','Cũ')} · ${T('no run in '+Math.round(staleH/24)+' days','không có lần chạy trong '+Math.round(staleH/24)+' ngày')}`,' data-wk="stale"')}`:'';
    const R=ran(r),lp=R.filter(([,l])=>l.state==='passed').length,P=pipes(r),pp=P.filter(pOK).length,Q=probs(r);
    const byKind={};Q.forEach(q=>byKind[q.kind]=(byKind[q.kind]||0)+1);
    const green=RUNS.slice(idx+1).find(x=>x.verdict==='passed'),isGreen=r.verdict==='passed';
    // round 5 B-13: a run that passed on fewer lanes than the full build has is not a green full build: say how many lanes it ran
    const lanesRan=x=>ran(x).length,part=x=>x&&lanesRan(x)<DEV.length?` (${T(`${lanesRan(x)} of ${DEV.length} lanes`,`${lanesRan(x)} / ${DEV.length} lane`)})`:'';
    const fullGreen=RUNS.slice(idx+(isGreen?0:1)).find(x=>x.verdict==='passed'&&lanesRan(x)>=DEV.length);
    const notRun=lanesOf(r).filter(([,l])=>!l||l.state==='not_run'||laneSt(l)==='did_not_run').map(([d])=>dn(d));
    const meta=`<div class="wk-meta"><div><b>${T('Run','Run')} #${esc(r.number)}</b>${r.attempt>1?` · ${T('attempt','lần chạy')} ${esc(r.attempt)}`:''} · ${when(r.created_at)} · ${ago(r.created_at)} · ${trig(r.event)} · `+
      `${raw(r.head_branch||'dev')} @ ${a(`https://github.com/${REPO}/commit/${esc(r.head_sha||'')}`,raw(sha(r.head_sha)))} · ${T('wall time','tổng thời gian')} ${dur(wall(r))}${stale}</div>`+
      `<div>${a(r.url,T('Open the run on GitHub Actions ↗','Mở run trên GitHub Actions ↗'))}${r.prepare&&r.prepare!=='success'?` · ${rchip('fail',`${T('prepare job','job prepare')}: ${raw(r.prepare)}`)}`:''}</div></div>`;
    const newer=RUNS.slice(0,idx).filter(x=>x.verdict==='cancelled');
    const nNote=r===DEFAULT&&newer.length?`<p class="wk-line">${T('Newer run','Run mới hơn')} ${newer.map(x=>`<button type="button" class="wk-btn" data-wk-run="${x.run_id}">#${esc(x.number)}</button>`).join(' ')} ${T('was cancelled; this is the newest run with a result.','đã bị hủy; đây là run mới nhất có kết quả.')}</p>`:'';
    const back=r!==DEFAULT&&DEFAULT?`<p class="wk-line">${T('You are looking at an older run.','Bạn đang xem một run cũ hơn.')} <button type="button" class="wk-btn" data-wk-run="${DEFAULT.run_id}">${T('Back to the newest result','Về kết quả mới nhất')} (#${esc(DEFAULT.number)})</button></p>`:'';
    const tiles=`<div class="dk-hero wk-tiles" data-wk="tiles">`+
      tile(T('Device lanes','Lane thiết bị'),R.length?`${lp} / ${R.length}`:'–',R.map(([d,l])=>`${dn(d)} ${l.state==='passed'?'✓':l.state==='failed'||l.state==='timed_out'?'✗':'…'}`).join(' · ')+(notRun.length?`<br>${T('not run','không chạy')}: ${notRun.join(', ')}`:''),
        '')+
      tile(T('Pipelines','Pipeline'),P.length?`${pp} / ${P.length}`:'–',T('Buildkite builds with no problem','Build Buildkite không có vấn đề'))+
      tile(T('Problems','Vấn đề'),hasRep(r)?Q.length:'–',r.verdict==='running'&&hasRep(r)?T(`so far: ${R.filter(([,l])=>l.state!=='running').length} of ${R.length} lanes done`,`tới giờ: ${R.filter(([,l])=>l.state!=='running').length}/${R.length} lane đã xong`):Q.length?Object.entries(byKind).map(([k,n])=>`${n} ${esc(T((KIND[k]||[0,k])[1],(KIND[k]||[0,0,k])[2]))}`).join(' · '):hasRep(r)?T('no failed, missing or skipped job','không có job lỗi, thiếu hay bị bỏ qua'):T('no report for this run','run này không có report'))+
      tile(T('Last green','Xanh gần nhất')+part(isGreen?r:green),isGreen?T('this run','run này'):green?a(green.url,'#'+esc(green.number)):'–',
        (isGreen?when(r.created_at):green?`${when(green.created_at)} · ${ago(green.created_at)}`:T('none in the last 12 weeks','không có trong 12 tuần qua'))+
        ((isGreen||green)&&part(isGreen?r:green)?`<br><span data-wk="full-green">${fullGreen?T(`last green on all ${DEV.length} lanes`,`xanh đủ ${DEV.length} lane gần nhất`)+': '+a(fullGreen.url,'#'+esc(fullGreen.number)):T(`no run has passed on all ${DEV.length} lanes in the last 12 weeks`,`chưa có run nào đạt trên đủ ${DEV.length} lane trong 12 tuần qua`)}</span>`:''))+`</div>`;
    let hint='';
    if(r.verdict==='failed'||r.verdict==='timed_out'){
      hint=green?`<span class="dk-hint" data-wk="compare">⚑ ${part(green)?T(`The last green run covered ${lanesRan(green)} of ${DEV.length} lanes, so this range is a lead, not proof. Changes between it and this run:`,`Run xanh gần nhất chỉ chạy ${lanesRan(green)} / ${DEV.length} lane, nên khoảng này chỉ là gợi ý, chưa phải bằng chứng. Thay đổi giữa run đó và run này:`):T('The break came in between the last green run and this one:','Lỗi xuất hiện giữa run xanh gần nhất và run này:')} ${a(`https://github.com/${REPO}/compare/${esc(green.head_sha)}...${esc(r.head_sha)}`,raw(sha(green.head_sha)+'…'+sha(r.head_sha))+' ↗')} (#${esc(green.number)} → #${esc(r.number)})</span>`
        :`<span class="dk-hint" data-wk="compare">⚑ ${T('No green run before this one in the last 12 weeks: fix it to set the baseline.','Không có run xanh nào trước run này trong 12 tuần qua: sửa để có baseline.')}</span>`;}
    const reruns=R.filter(([,l])=>l.earlier_failed).map(([d,l])=>`${dn(d)} (${l.earlier_failed})`);
    const rr=reruns.length&&r.verdict==='passed'?`<span class="dk-hint">⚑ ${T('Passed only on a re-run, earlier failed attempts:','Chỉ đạt khi chạy lại, các lần trước bị lỗi:')} ${reruns.join(', ')} · ${T('check for flakiness','kiểm tra có flaky không')}</span>`:'';
    return `<div class="wk-top">${rchip(s[0]+' lg wk-big',esc(T(s[1],s[2])),` data-wk="status" data-run="${r.run_id}" role="status"`)}${meta}</div>`+nNote+back+tiles+hint+
      // round 5 B-04: say what this run means for the release gate (it is shown beside the go / no-go, it is not an input of it)
      (r===DEFAULT?`<p class="wk-line" data-wk="gate-note">${T('Release gate: this result is shown next to the go / no-go for the next rc (Triage and Next rc). It is not a gate input, so check a red run before the cut.','Release gate: kết quả này hiện cạnh go / no-go của rc tiếp theo (tab Phân loại và rc tiếp theo). Nó không phải đầu vào của gate, nên hãy kiểm tra run đỏ trước khi cắt.')} <a class="rd-ev" href="#obs/coming">${T('Next rc','rc tiếp theo')} →</a></p>`:'')+
      rr+delta(r,idx)+schedLine();
  }
  function delta(r,idx){
    const prev=RUNS.slice(idx+1).find(done);
    if(!prev)return `<p class="wk-line">${T('No earlier finished run to compare with.','Không có run đã xong nào trước đó để so sánh.')}</p>`;
    // round 4: no diff while lanes still run (unfinished lanes have no report yet, so "fixed" would be false)
    const RL=ran(r),fin=RL.filter(([,l])=>l.state!=='running').length;
    if(r.verdict==='running'||fin<RL.length)return `<p class="wk-line" data-wk="delta-wait"><b>${T('Changed vs the previous run','Thay đổi so với run trước')}</b>: ${T(`shown when all lanes finish (${fin} of ${RL.length} lanes done).`,`hiện khi mọi lane chạy xong (${fin}/${RL.length} lane đã xong).`)}</p>`;
    const sp=st(prev.verdict),sr=st(r.verdict);
    const A=new Set(probs(r).map(pkey)),B=new Set(probs(prev).map(pkey));
    const nNew=[...A].filter(k=>!B.has(k)).length,nFix=[...B].filter(k=>!A.has(k)).length;
    const lanes=DEV.filter(d=>laneSt((r.lanes||{})[d])!==laneSt((prev.lanes||{})[d])).map(d=>`${dn(d)}: ${esc(T(...((LANE[laneSt((prev.lanes||{})[d])]||[0,'?','?']).slice(1))))} → ${esc(T(...((LANE[laneSt((r.lanes||{})[d])]||[0,'?','?']).slice(1))))}`);
    const cmp=prev.head_sha&&r.head_sha&&prev.head_sha!==r.head_sha?` · ${a(`https://github.com/${REPO}/compare/${esc(prev.head_sha)}...${esc(r.head_sha)}`,T('commits in between ↗','commit ở giữa ↗'))}`:'';
    return `<p class="wk-line" data-wk="delta"><b>${T('Changed vs the previous run','Thay đổi so với run trước')}</b> <button type="button" class="wk-btn" data-wk-run="${prev.run_id}">#${esc(prev.number)}</button> ${day(prev.created_at)}: `+
      `${esc(T(sp[1],sp[2]))} → ${esc(T(sr[1],sr[2]))} · <span class="rd-chip${nNew?' fail':''}">${nNew} ${T('new problems','vấn đề mới')}</span> <span class="rd-chip">${nFix} ${T('fixed','đã hết')}</span>`+
      (lanes.length?` · ${T('lanes','lane')}: ${lanes.join(' · ')}`:'')+cmp+`</p>`;
  }
  function schedLine(){const S=W.schedule||{};const en=S.enabled===true?T('enabled on dev','đã bật trên dev'):S.enabled===false?T('not enabled on dev yet: manual runs only','chưa bật trên dev: chỉ chạy tay'):T('state unknown','chưa rõ trạng thái');
    return `<p class="wk-line dk-mute">${T('Schedule','Lịch')}: ${raw(((s)=>T(s,s.replace(/^Sun /,'CN ')))(S.text||'Sun 08:00 UTC (cron 0 8 * * 0)'))} · ${en} · ${a(W.workflow_url,'weekly_full_build.yml ↗')} · ${T('collected','thu thập lúc')} ${when(W.collected_at)}</p>`;}
  function devices(r){
    if(!r)return '';
    const known=new Set(RUNS.flatMap(x=>Object.keys(x.lanes||{})));
    return `<div class="wk-devs" data-wk="devices">`+lanesOf(r).map(([d,l])=>{
      if(!l||l.state==='not_run'){const why=!known.has(d)?T('No lane for this device in the workflow yet.','Workflow chưa có lane cho thiết bị này.'):T('Not part of this run (device input or skipped job).','Không thuộc run này (input device hoặc job bị bỏ qua).');
        return `<div class="wk-dev off" data-dev="${esc(d)}"><h3>${dn(d)} ${laneChip('not_run')}</h3><p class="dk-mute" style="margin:0">${why}</p></div>`;}
      const P=l.pipelines||[],ok=P.filter(pOK).length,bad=l.state==='failed'||l.state==='timed_out';
      const list=P.length?`<ul class="wk-pl">`+P.map(p=>{const n=NORUN(p)?0:PQ(p).length;const c=pOK(p)?'pass':NORUN(p)?'unk':n||p.state==='failed'?'fail':CH[p.state]||'unk';
        return `<li>${rchip(c,esc(PST[p.state]?T(...PST[p.state]):p.state||'?'))}<span class="nm">${raw(p.slug)}${n?` <span class="rd-chip fail">${n} ${T('problems','vấn đề')}</span>`:''}${(p.retried||[]).length?` <span class="rd-chip attn" title="${esc((p.retried||[]).join(', '))}">${(p.retried||[]).length} ${T('retried','chạy lại')}</span>`:''}</span>${a(p.url,'#'+esc(p.number))}</li>`;}).join('')+`</ul>`
        :`<p class="dk-mute" style="margin:6px 0 0">${l.state==='running'?T('Still running: the pipelines and report.json appear when this lane finishes.','Đang chạy: pipeline và report.json sẽ hiện khi lane này chạy xong.'):l.report?T('The report lists no pipeline.','Report không có pipeline nào.'):T('No report.json for this lane (not uploaded, or the artifact expired before it was collected).','Lane này không có report.json (chưa upload, hoặc artifact đã hết hạn trước khi thu thập).')}</p>`;
      return `<div class="wk-dev" data-dev="${esc(d)}"><h3>${dn(d)} ${laneChip(laneSt(l))}</h3>`+(laneSt(l)==='did_not_run'?`<p class="dk-mute" style="margin:0" data-wk="norun">${T(`The Buildkite build stayed ${P[0].state==='scheduled'?'scheduled':'not created'}: no agent ran it, so it is not counted as a problem.`,`Build Buildkite vẫn ở trạng thái ${P[0].state==='scheduled'?'chờ lịch':'chưa tạo'}: không agent nào chạy nên không tính là vấn đề.`)}</p>`:'')+
        `<div class="dk-mute">${dur(mins(l.started,l.completed))} · ${a(l.job_url,T('GitHub job ↗','Job GitHub ↗'))}${l.earlier_reports?` · ${T('re-run','chạy lại')} ×${esc(l.earlier_reports)}`:''}</div>`+
        (P.length?`<div class="wk-bar" role="img" aria-label="${esc(T(`${ok} of ${P.length} pipelines without problems`,`${ok} / ${P.length} pipeline không có vấn đề`))}">${P.map(p=>`<i class="${pOK(p)?'':NORUN(p)?'c':(p.problems||[]).length||p.state==='failed'?'f':p.state==='running'?'r':p.state==='canceled'||p.state==='not_created'?'c':'f'}"></i>`).join('')}</div><div class="dk-mute">${ok} / ${P.length} ${T('pipelines OK','pipeline OK')}</div>`:'')+
        list+`</div>`;}).join('')+`</div>`;
  }
  function cmd(r,q){const l=(r.lanes||{})[q.device]||{};
    return [`# ${dn(q.device)} · ${q.slug} #${q.number} · ${q.kind}: ${q.label||q.detail||''}`,
      l.artifact?`# report.json + failed-job logs of this lane\ngh run download ${r.run_id} -R ${REPO} -n ${l.artifact}`:'',
      q.url?`# Buildkite job\n# ${q.url}`:'',
      l.job_id?`# re-run only this lane (new Buildkite builds: hours of GPU time)\ngh run rerun ${r.run_id} --job ${l.job_id} -R ${REPO}`:''].filter(Boolean).join('\n');}
  const CPI='<svg class="g" viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/></svg>';   // same icon copy button as Triage / Release Desk
  function problems(r){
    if(!r)return '';
    const Q=probs(r);
    if(!Q.length){
      if(hasRep(r)&&(r.verdict==='passed'||r.verdict==='failed'))return `<div class="wk-ok-line" data-wk="allok">${rchip('pass','OK')}${T('All required suites passed, 0 unexpected skips.','Mọi suite bắt buộc đều đạt, 0 lần bỏ qua ngoài dự kiến.')}</div>`;
      return `<p class="dk-mute" data-wk="noreport">${r.verdict==='running'?T('Still running: problems appear when a lane finishes.','Đang chạy: vấn đề sẽ hiện khi một lane chạy xong.'):T('No report for this run, so no problem list (the lanes did not finish).','Run này không có report nên không có danh sách vấn đề (các lane chưa chạy xong).')}</p>`;}
    const g={};Q.forEach(q=>{const k=q.device+'|'+q.slug;(g[k]=g[k]||[]).push(q);});
    // WP-B (content plan 4.3): each failing pipeline says what to do next and who owns it (CODEOWNERS of its pipeline file = a group)
    const OWN=W.owners||{},own=slug=>{const o=OWN[slug];if(!o||!o.who)return T('no owner set','chưa có người phụ trách');
      const tk=String(o.who).split(/[\s,]+/).filter(Boolean),nm=tk.filter(x=>!/^\+\d+$/.test(x)),n=nm.length+tk.filter(x=>/^\+\d+$/.test(x)).reduce((s,x)=>s+(+x.slice(1)),0);
      return `<span data-own="group" title="${esc(T('CODEOWNERS of the pipeline file: ','CODEOWNERS của file pipeline: ')+o.who+T(' · nobody is assigned',' · chưa ai được giao'))}">CODEOWNERS: <span class="obsraw">@${esc(nm[0])}${n>1?' +'+(n-1):''}</span></span>`;};
    const clean=s=>String(s||'').replace(/^\^/,'').replace(/:[a-z0-9_+-]+:\s*/g,'').trim();   // Buildkite labels: no emoji codes, no regex anchor
    return Object.values(g).map(qs=>{const q0=qs[0],qf=qs.find(q=>q.kind==='failed')||q0;
      return `<div class="dk-grp"><b>${dn(q0.device)}</b> · ${a(q0.purl,raw(q0.slug)+' #'+esc(q0.number)+' ↗')} · ${qs.length} ${T(qs.length===1?'problem':'problems','vấn đề')}</div>`+
      `<p class="wk-next" data-wk="next"><b>${T('Next','Việc tiếp theo')}:</b> ${T('copy the debug command, read the failed job log, then fix the test or the pipeline.','chép lệnh debug, đọc log job lỗi, rồi sửa test hoặc pipeline.')} ${T('Owner','Phụ trách')}: ${own(q0.slug)} <button type="button" class="rd-btn sm ghost dk-copy" data-cmd="${esc(cmd(r,qf))}" title="${esc(cmd(r,qf))}">${T('Copy debug command','Chép lệnh debug')}</button></p>`+
      `<div class="dk-scroll"><table class="dk-t wk-prob" data-wk="problems"><tbody>`+qs.map(q=>{const skipId=/^weekly-skip-/.test(q.label||'');
        const main=skipId?(q.detail||q.label):clean(q.label||q.detail||'');const det=skipId?q.label:(q.label&&q.detail?q.detail:'');
        return `<tr><td style="width:1%">${kindChip(q.kind)}</td><td><span class="lab obsraw">${esc(main)}</span>${det?`<span class="det obsraw">${esc(det.length>220?det.slice(0,220)+'…':det)}</span>`:''}</td>`+
          `<td class="dk-mute ex">${q.exit_status!=null?'exit '+esc(q.exit_status):''}</td>`+
          `<td class="cp"><button type="button" class="rd-btn sm ghost icon dk-copy" data-cmd="${esc(cmd(r,q))}" title="${esc(cmd(r,q))}" aria-label="${esc(T('Copy debug command','Chép lệnh debug'))}">${CPI}</button></td>`+
          `<td class="lk">${a(q.url||q.purl,q.url?T('job ↗','job ↗'):T('build ↗','build ↗'))}</td></tr>`;}).join('')+`</tbody></table></div>`;}).join('');
  }
  function weekStart(t){const d=new Date(t);d.setUTCHours(0,0,0,0);d.setUTCDate(d.getUTCDate()-((d.getUTCDay()+6)%7));return d;}
  function trend(){
    const weeks=W.weeks||12,w0=weekStart(Date.now()),slots=[];
    for(let i=weeks-1;i>=0;i--){const s=new Date(w0.getTime()-i*7*864e5);slots.push({s,runs:[]});}
    [...RUNS].reverse().forEach(r=>{const ws=weekStart(Date.parse(r.created_at)).getTime();const sl=slots.find(x=>x.s.getTime()===ws);if(sl)sl.runs.push(r);});
    const lab=r=>{const s=st(r.verdict),P=pipes(r);return `${day(r.created_at)} · run #${r.number} · ${T(s[1],s[2])} · ${P.length?`${P.filter(pOK).length}/${P.length} ${T('pipelines OK','pipeline OK')}`:T('no report','không có report')}`;};
    const strip=`<div class="wk-trend dk-strip" role="group" aria-label="${esc(T('Weekly full build runs, oldest to newest. Arrow keys move, Enter shows the run.','Các run weekly full build, cũ → mới. Phím mũi tên để di chuyển, Enter để xem run.'))}" data-wk="strip">`+
      slots.map(sl=>`<div class="wk-wk" title="${esc(T('Week of ','Tuần bắt đầu ')+sl.s.toISOString().slice(0,10))}"><div class="cells">`+
        (sl.runs.length?sl.runs.map(r=>`<button type="button" class="wk-cell" data-wk-run="${r.run_id}" aria-pressed="${String(r.run_id)===String(SEL)}" aria-label="${esc(lab(r))}" title="${esc(lab(r))}"><i class="${st(r.verdict)[3]}" aria-hidden="true"></i></button>`).join(''):`<i class="wk-none" aria-hidden="true"></i>`)+
        `</div><span class="wl" aria-hidden="true">${sl.s.toISOString().slice(5,10)}</span></div>`).join('')+`</div>`;
    const legend=`<div class="wk-legend"><span><i class="p"></i>${T('passed','đạt')}</span><span><i class="f"></i>${T('failed','lỗi')}</span><span><i class="t"></i>${T('timed out','quá giờ')}</span><span><i class="r"></i>${T('running','đang chạy')}</span><span><i class="c"></i>${T('cancelled','đã hủy')}</span><span><i class="n"></i>${T('no run that week','tuần đó không có run')}</span></div>`;
    const done=RUNS.filter(r=>['passed','failed','timed_out'].includes(r.verdict)),pass=done.filter(r=>r.verdict==='passed').length;
    const rows=RUNS.map(r=>{const s=st(r.verdict),P=pipes(r),Q=probs(r),on=String(r.run_id)===String(SEL);
      return `<tr class="${on?'sel':''}" data-wk-row="${r.run_id}"${on?' aria-current="true"':''}><td><button type="button" class="wk-pick" data-wk-run="${r.run_id}" aria-label="${esc(T('Show run','Xem run')+' #'+r.number)}">#${esc(r.number)}</button></td>`+
        `<td>${when(r.created_at)}</td><td>${trig(r.event)}</td><td><span class="obsraw sha">${esc(sha(r.head_sha))}</span></td>`+
        `<td>${rchip(s[0],esc(T(s[1],s[2])))}</td>`+
        `<td>${lanesOf(r).filter(([,l])=>l&&l.state!=='not_run').map(([d,l])=>`<span class="rd-chip ${(LANE[laneSt(l)]||['unk'])[0]}" title="${esc(T(...(LANE[laneSt(l)]||[0,l.state,l.state]).slice(1)))}">${dn(d)}</span>`).join('')||'–'}</td>`+
        `<td>${P.length?`${P.filter(pOK).length} / ${P.length}`:'–'}</td><td>${hasRep(r)?Q.length:'–'}</td><td>${dur(wall(r))}</td></tr>`;}).join('');
    return `<p class="wk-line" style="margin:0 0 8px">${T(`${RUNS.length} runs in the last ${weeks} weeks, oldest → newest; one bar per run, bars grouped by week (date = Monday).`,`${RUNS.length} run trong ${weeks} tuần qua, cũ → mới; mỗi vạch là một run, gom theo tuần (ngày = thứ Hai).`)} ${done.length?`${T('Green','Xanh')}: <b>${pass} / ${done.length}</b> ${T('finished runs','run đã xong')} (${T(`${done.filter(r=>r.verdict==='passed'&&ran(r).length>=DEV.length).length} on all ${DEV.length} lanes`,`${done.filter(r=>r.verdict==='passed'&&ran(r).length>=DEV.length).length} run đủ ${DEV.length} lane`)}).`:''} ${T('Click a bar or a row to see that run above.','Bấm một vạch hoặc một dòng để xem run đó ở trên.')}</p>`+strip+legend+
      (RUNS.length?`<div class="dk-scroll"><table class="dk-t wk-hist" data-wk="history"><thead><tr><th>Run</th><th>${T('Started','Bắt đầu')}</th><th>${T('Trigger','Kích hoạt')}</th><th>Commit</th><th>${T('Status','Trạng thái')}</th><th>${T('Lanes','Lane')}</th><th>${T('Pipelines OK','Pipeline OK')}</th><th>${T('Problems','Vấn đề')}</th><th>${T('Wall time','Tổng thời gian')}</th></tr></thead><tbody>${rows}</tbody></table></div>`:'');
  }
  function render(){
    const r=byId(SEL);
    set('wkHero',T('Weekly full build','Weekly full build'),hero(r));
    set('wkDev',T('Device lanes','Lane theo thiết bị')+(r?` · run #${r.number}`:''),devices(r));
    set('wkProb',T('Problems','Vấn đề')+(r?` · run #${r.number}`:''),problems(r));
    set('wkTrend',T('Trend and history','Xu hướng và lịch sử'),trend());
  }
  function pick(id,from){if(!byId(id))return;SEL=id;render();
    const h=document.getElementById('wkHero');if(h&&h.getBoundingClientRect().top<0)h.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
    if(from){const box=document.getElementById(from);const b=box&&box.querySelector(`[data-wk-run="${id}"]`);if(b)b.focus({preventScroll:true});}}
  document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-wk-run],tr[data-wk-row]');if(!b||!b.closest('section[data-tab="weekly"]'))return;
    if(b.tagName==='TR'&&e.target.closest('a,button'))return;
    const id=b.dataset.wkRun||b.dataset.wkRow;const sec=b.closest('section[data-tab="weekly"]');pick(id,sec&&sec.id==='wkTrend'?'wkTrendB':null);});
  document.addEventListener('keydown',e=>{const c=e.target.closest&&e.target.closest('.wk-cell');if(!c||!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
    const L=[...document.querySelectorAll('#wkTrend .wk-cell')],i=L.indexOf(c);let j=e.key==='Home'?0:e.key==='End'?L.length-1:i+(e.key==='ArrowRight'?1:-1);
    j=Math.max(0,Math.min(L.length-1,j));e.preventDefault();e.stopPropagation();L[j].focus();},true);
  window.WEEKLY={pick,get sel(){return SEL;},runs:RUNS};
  const start=()=>{render();addEventListener('langchange',render);};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
</script>
<!-- WEEKLY:JS:END -->
"""


def put(page, start, end, block, anchor, before=True):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor) if before else page.index(anchor) + len(anchor)
    return page[:i] + ("" if before else "\n") + block.strip() + ("\n" if before else "") + page[i:]


def main():
    try:
        data = json.load(open(DESK, encoding="utf-8")).get("weekly") or {}
    except (OSError, ValueError):
        print("weekly: no release_desk.json (run ops-app/backend/export_page_data.py); tab stays empty")
        data = {}
    page = open(PAGE, encoding="utf-8").read()
    page = put(page, "/* WEEKLY:CSS:START */", "/* WEEKLY:CSS:END */", CSS, "/* NAV:CSS:START */")
    page = put(page, "<!-- WEEKLY:HTML:START -->", "<!-- WEEKLY:HTML:END -->", HTML, "<!-- DESK:HTML:END -->", before=False)
    js = JS.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str).replace("</", "<\\/"))
    page = put(page, "<!-- WEEKLY:JS:START -->", "<!-- WEEKLY:JS:END -->", js, "</body>")
    open(PAGE, "w", encoding="utf-8").write(page)
    runs = data.get("runs") or []
    r = next((x for x in runs if x.get("verdict") != "cancelled"), runs[0] if runs else None)
    print(f"weekly: {len(runs)} runs · shown first: " + (f"#{r['number']} {r['verdict']} ({', '.join(f'{d}:{l['state']}' for d, l in r['lanes'].items())})" if r else "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
