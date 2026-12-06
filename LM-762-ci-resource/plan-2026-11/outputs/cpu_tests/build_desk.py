"""Release Management · 'Now · Release Desk' and 'History' tabs (2026-11-15). Idempotent.

Brings the ops-app views into the page's own Release Management view; the other two views (Release Exploration,
Report 1130) are not touched.
  Now · Release Desk (#obs/today, landing): where we are (verdict + STABLE / $GOOD / latest tag / open decisions / blockers),
      data age per source with STALE, D1–D4 with evidence, blockers (publish errors, missing artifacts, dev red + LKG,
      open bugs, carry-over) with owner and copy-able commands, dev gate pipelines. The Today action inbox follows
      (build_today.py, same tab).
  Weekly full build: moved to its own tab #obs/weekly (build_weekly.py, 2026-11-26); Today keeps one banner row (ux_ui.py).
  History (#obs/hist): KPI cards, nightly, publish.yml per week, dev gate pass rate, release cycle, failing jobs.
Reads release_desk.json (ops-app export: 'overview' + 'history' + 'lkg'), local only. Run after build_today.py.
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
<!-- DESK:HTML:START -->
<section class="card" data-view="obs" data-tab="today" id="dkWhere"><div class="head"><h2 id="dkWhereH">Where we are</h2><p class="sub" id="dkWhereSub"></p></div><div id="dkWhereB"></div></section>
<section class="card" data-view="obs" data-tab="today" id="dkDecide"><div class="head"><h2 id="dkDecideH">Decide</h2><p class="sub" id="dkDecideSub"></p></div><div id="dkDecideB"></div></section>
<section class="card" data-view="obs" data-tab="today" id="dkBlock"><div class="head"><h2 id="dkBlockH">Blocking the next RC</h2><p class="sub" id="dkBlockSub"></p></div><div id="dkBlockB"></div></section>
<section class="card" data-view="obs" data-tab="today" id="dkGates"><div class="head"><h2 id="dkGatesH">dev gate pipelines</h2><p class="sub" id="dkGatesSub"></p></div><div id="dkGatesB"></div></section>
<!-- DESK:HTML:END -->
"""

CSS = r"""
/* DESK:CSS:START */
#dkGates .rd-fold>summary{width:auto}.dk-carry td{vertical-align:middle}
.dk-ages{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}
.dk-age{font-size:12px;padding:2px 8px;border-radius:999px;background:var(--surface-2);color:var(--text-secondary);overflow-wrap:anywhere}
.dk-age b{color:var(--text-primary);font-weight:650}
.dk-age.stale{background:color-mix(in oklab,var(--warning) 16%,var(--surface-1));color:var(--text-primary);border:1px dashed var(--warning)}
.dk-stale{display:inline-block;margin-left:6px;font-size:12px;font-weight:700;padding:0 6px;border-radius:5px;border:1px dashed var(--warning);color:var(--warning);white-space:nowrap}
.dk-hero{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.dk-tile{border:1px solid var(--border);border-radius:10px;padding:10px 12px;background:var(--surface-1);min-width:0}
.dk-tile.rb{border-color:var(--good)}
.dk-tile .k{font-size:12px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted)}
.dk-tile .v{font-size:20px;font-weight:700;color:var(--text-primary);margin:2px 0;overflow-wrap:anywhere}
.dk-tile .d{font-size:12px;color:var(--text-secondary);line-height:1.4;overflow-wrap:anywhere}
.dk-st{display:inline-flex;align-items:center;gap:6px;padding:2px 10px;border-radius:999px;font-weight:650;font-size:12.5px;border:1.5px solid var(--border)}
.dk-st::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--text-muted)}
.dk-st.red{border-color:var(--critical)}.dk-st.red::before{background:var(--critical)}
.dk-st.amber{border-color:var(--warning)}.dk-st.amber::before{background:var(--warning)}
.dk-st.green{border-color:var(--good)}.dk-st.green::before{background:var(--good)}
.dk-phase{font-size:12.5px;color:var(--text-secondary);margin:6px 0 10px}
.dk-scroll{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
.dk-t{width:100%;border-collapse:collapse;font-size:12.5px}
.dk-t th{text-align:left;font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted);padding:5px 8px;border-bottom:1px solid var(--border);white-space:nowrap}
.dk-t td{padding:7px 8px;border-bottom:1px solid var(--border);vertical-align:top;color:var(--text-primary)}
.dk-t tr:last-child td{border-bottom:0}
.dk-mute{color:var(--text-muted);font-size:12px}
.dk-hint{display:block;margin-top:4px;font-size:12px;padding:3px 8px;border-radius:6px;background:color-mix(in oklab,var(--warning) 14%,var(--surface-1));color:var(--text-primary)}
.dk-err{display:block;margin-top:3px;font:11.5px ui-monospace,Consolas,monospace;color:var(--critical);overflow-wrap:anywhere}
.dk-fact{display:block;margin-top:3px;font-size:12px;color:var(--warning)}
.dk-grp{margin:14px 0 4px;font-size:12px;color:var(--text-secondary)}
.dk-chip{display:inline-block;font-size:12px;font-weight:750;letter-spacing:.03em;padding:1px 8px;border-radius:6px;border:1.5px solid var(--border);white-space:nowrap;margin-right:6px}
.dk-chip.red{border-color:var(--critical)}.dk-chip.amber{border-color:var(--warning)}.dk-chip.green{border-color:var(--good)}.dk-chip.gray{color:var(--text-muted)}
.dk-copy:not(.rd-btn){all:unset;box-sizing:border-box;cursor:pointer;display:inline-flex;align-items:center;height:28px;padding:0 10px;border-radius:var(--r-ctl);border:1px solid var(--border-strong);background:var(--surface-1);font-size:var(--fs-label);font-weight:var(--fw-medium);color:var(--text-1);white-space:nowrap}.dk-copy:not(.rd-btn):hover{background:var(--surface-2)}
.dk-copy:focus-visible{outline:2px solid var(--series-1)}
.dk-strip{display:flex;flex-wrap:wrap;gap:2px;align-items:center}
.dk-strip i{width:10px;height:16px;border-radius:2px;display:inline-block;background:var(--text-muted);opacity:.5}
.dk-strip i.p{background:var(--good);opacity:1}.dk-strip i.f{background:var(--critical);opacity:1}.dk-strip i.a{background:var(--warning);opacity:1}
.dk-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.dk-grid>*{min-width:0}
.dk-card{border:1px solid var(--border);border-radius:10px;padding:10px 12px;background:var(--surface-1);min-width:0}
.dk-card h3{margin:0 0 2px;font-size:13px}
.dk-card .def{margin:0 0 6px;font-size:12px;color:var(--text-muted)}
.dk-card .val{font-size:20px;font-weight:700;font-variant-numeric:tabular-nums}
.dk-d{font-size:12px;font-weight:700;margin-left:6px}.dk-d.good{color:var(--good)}.dk-d.bad{color:var(--critical)}.dk-d.flat{color:var(--text-muted)}
.dk-chart svg{width:100%;height:auto;display:block}
.dk-chart text{fill:var(--text-muted);font-size:12px}
.dk-h3{margin:16px 0 4px;font-size:14px}
@media (max-width:1100px){.dk-hero{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media (max-width:700px){.dk-hero{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:520px){.dk-hero,.dk-grid{grid-template-columns:1fr}}
/* DESK:CSS:END */
"""

JS = r"""
<!-- DESK:JS:START -->
<script id="deskData" type="application/json">__DATA__</script>
<script>
(function(){
  let D;try{D=JSON.parse(document.getElementById('deskData').textContent);}catch(e){return;}
  if(!D||!D.overview)return;
  const O=D.overview,H=D.history,LKG=D.lkg||{};
  const T=(en,vi)=>(window.I18N&&I18N.lang==='vi')?vi:en;
  const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const raw=s=>`<span class="obsraw">${esc(s)}</span>`;
  // text from RELEASE_PREP.md / registries is data: keep it raw (not translated), allow `code` and **bold**
  const md=s=>`<span class="obsraw">${esc(s).replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>')}</span>`;
  const day=s=>s?String(s).slice(0,10):'–';
  const ago=s=>{if(!s)return '';const h=(Date.now()-Date.parse(s))/36e5;return h<1?T('just now','vừa xong'):h<48?T(Math.round(h)+' h ago',Math.round(h)+' giờ trước'):T(Math.round(h/24)+' days ago',Math.round(h/24)+' ngày trước');};
  const a=(u,t)=>u?`<a href="${esc(u)}" target="_blank" rel="noopener">${t}</a>`:t;
  // round 5 T9: age of a build in days, read from its time when the page is viewed (the build-time age_d froze the chips)
  const liveD=iso=>{const t=Date.parse(iso||'');return isNaN(t)?null:(Date.now()-t)/864e5;};
  const AG=Object.fromEntries((O.ages||[]).map(x=>[x.key,x]));
  const fmtAge=h=>h==null?'?':h<1?T('<1 h','<1 giờ'):h<48?Math.round(h)+T(' h',' giờ'):Math.round(h/24)+T(' d',' ngày');
  const stale=k=>'';   // round 3 (A_visual 4.6): no per-row age; the section's one-line summary carries it once
  const CPI='<svg class="g" viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/></svg>';   // round 5: per-row copy = a small icon button
  const copy=(c,tag)=>c?`<button type="button" class="rd-btn sm ghost icon dk-copy" data-cmd="${esc(c)}" title="${esc(c)}" aria-label="${esc(T('Copy command','Chép lệnh'))}">${CPI}</button>${tag?' <span class="rd-meta">'+raw(tag)+'</span>':''}`:'';
  const set=(id,h,sub,body)=>{const e=document.getElementById(id);if(!e)return;e.querySelector('h2').textContent=h;e.querySelector('.sub').textContent=sub;e.querySelector('div[id$="B"]').innerHTML=body;};
  const VERD=k=>({red:T('Not ready for the next RC','Chưa sẵn sàng cho RC tiếp'),amber:T('Ready with open items','Sẵn sàng, còn việc mở'),green:T('Ready','Sẵn sàng')})[k];   // a function: language can change
  const KIND={publish:['red','Publish failed','Publish lỗi'],artifact:['red','Missing artifact (PyPI / Docker / GitHub)','Thiếu artifact (PyPI / Docker / GitHub)'],
    ci:['red','dev is red','dev đang đỏ'],pr:['amber','Bug not fixed','Bug chưa sửa'],carryover:['gray','Carried over from the last release','Mang từ bản trước']};

  function where(){
    const nb=O.blockers.length,by={};O.blockers.forEach(b=>by[b.kind]=(by[b.kind]||0)+1);
    const kinds=Object.entries(by).map(([k,n])=>n+' '+T(KIND[k][1],KIND[k][2]).toLowerCase()).join(' · ');
    const g=O.good,openD=O.decisions.filter(d=>d.status==='open');
    const tile=(k,v,d,cls)=>`<div class="dk-tile${cls?' '+cls:''}"><div class="k">${k}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;
    const ages=`<div class="dk-ages"><span class="dk-age"><b>${T('Data age','Tuổi dữ liệu')}</b></span>`+(O.ages||[]).map(x=>
      `<span class="dk-age${x.stale?' stale':''}" title="${esc(x.at||'')}">${raw(x.label)} · <b>${fmtAge(x.age_h)}</b>${x.stale?' · STALE':''}</span>`).join('')+`</div>`;
    return `<div><span class="dk-st ${O.status}">${esc(VERD(O.status))}</span></div><div class="dk-phase">${esc(T(O.phase.en,O.phase.vi))}</div>`+ages+
      `<div class="dk-hero">`+
      tile(T('Stable (users have)','Stable (người dùng đang dùng)'),a(O.stable&&O.stable.url,raw(O.stable&&O.stable.tag||'–')),day(O.stable&&O.stable.at)+' · '+ago(O.stable&&O.stable.at))+
      tile(T('Rollback target','Bản rollback'),a(g&&g.url,raw(g&&g.tag||'–')),
        `<span title="${esc(T('Rule: newest final/post tag whose core artifacts are present and correct: ','Quy tắc: tag final/post mới nhất có đủ artifact lõi: ')+((g&&g.core)||[]).join(', '))}">${T('newest final/post with core artifacts OK ⓘ','final/post mới nhất có đủ artifact lõi ⓘ')}</span>`+
        (g&&g.gaps.length?'<br>'+T('not core, missing: ','ngoài lõi, thiếu: ')+raw(g.gaps.join(', ')):''),'rb')+
      tile(T('Latest tag','Tag mới nhất'),a(O.latest&&O.latest.url,raw(O.latest&&O.latest.tag||'–')),day(O.latest&&O.latest.at)+' · '+ago(O.latest&&O.latest.at))+
      tile(T('Open decisions','Quyết định còn mở'),`${openD.length} / ${O.decisions.length}`,`${openD.filter(d=>d.hint).length} ${T('look already decided (⚑)','có vẻ đã được quyết (⚑)')}`)+
      tile(T('Blocking','Đang chặn'),nb,esc(kinds))+`</div>`;
  }
  function decide(){
    if(!O.decisions.length)return `<p class="dk-mute">${T('No decisions listed.','Không có quyết định nào.')}</p>`;
    return `<div class="dk-scroll"><table class="dk-t"><thead><tr><th>#</th><th>${T('Question','Câu hỏi')}</th><th>${T('Status','Trạng thái')}</th></tr></thead><tbody>`+
      O.decisions.map(d=>`<tr><td><b>${esc(d.code)}</b></td><td>${md(d.question)}${stale('release_prep')}${d.options?`<div class="dk-mute">${md(d.options)}</div>`:''}`+
        (d.hint?`<span class="dk-hint">⚑ ${T('Evidence','Bằng chứng')}: ${esc(T(d.hint.en,d.hint.vi))} ${d.hint.url?a(d.hint.url,'↗'):''}</span>`:'')+`</td>`+
        `<td>${d.status==='open'?(d.hint?`<span class="dk-chip amber">${T('open in doc · confirm','mở trong doc · cần xác nhận')}</span>`:`<span class="dk-chip red">${T('open','mở')}</span>`):`<span class="dk-chip green">${raw(d.choice||T('decided','đã quyết'))}</span>`}</td></tr>`).join('')+`</tbody></table></div>`;
  }
  // v2 (REDESIGN_SPEC.md 3.5 / 5.1): one status chip with a glyph (Lucide paths, ISC), text always present
  const S=p=>'<svg class="g" viewBox="0 0 24 24" aria-hidden="true">'+p+'</svg>';
  const IC={x:S('<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>'),check:S('<path d="M20 6 9 17l-5-5"/>'),
    clock:S('<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>'),help:S('<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>'),
    alert:S('<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>')};
  const KS={publish:['Publish failed','Publish lỗi'],artifact:['Missing artifact','Thiếu artifact'],ci:['Red on dev','Đỏ trên dev'],pr:['Bug not fixed','Bug chưa sửa'],carryover:['Carried over','Mang từ bản trước']};
  let showKnown=false,showCarry=false;
  const ownShort=w=>{const tk=String(w||'').split(/[\s,]+/).filter(Boolean),nm=tk.filter(x=>!/^\+\d+$/.test(x));const n=nm.length+tk.filter(x=>/^\+\d+$/.test(x)).reduce((a,x)=>a+(+x.slice(1)),0);return (nm[0]||'')+(n>1?` +${n-1}`:'');};
  // a publish job whose log gave no error line: show what is known instead of "(no error line found)" (release_gate.has_error_line)
  const noErr=b=>b.kind==='publish'&&!/\S/.test(String(b.detail||'').replace(/^\(no error line.*$/,''));
  function errLine(b){const r=((String(b.evidence||'').match(/\/actions\/runs\/(\d+)/))||[])[1];
    const s=r&&O.blockers.find(x=>x!==b&&x.kind==='publish'&&!noErr(x)&&(x.runs||[]).concat(x.evidence||[]).some(u=>String(u).includes('/runs/'+r+'/')));
    return `<span class="sub">${s?esc(String(s.code||'').split(' / ')[0].replace(/^Build /,''))+' ('+T('same run','cùng run')+'):'+' <code class="obsraw" title="'+esc(s.code+': '+s.detail)+'">'+esc(String(s.detail).replace(/No module named /,''))+'</code>':T('No error line in this job log: open the failed job','Log job này không có dòng lỗi: mở job lỗi')}</span>`;}
  // v2 Blockers: ONE table (status · blocker · owner · evidence); known issues (not gating) behind a button, listed last
  function blocks(){
    const merged=[];
    O.blockers.forEach(b=>{const ev=(b.title.match(/\((\w+)\)/)||[])[1];
      const same=b.kind==='publish'&&merged.find(x=>x.kind==='publish'&&x.code===b.code&&x.detail===b.detail);
      if(same){same.events.push(ev);if(b.cmd)same.cmds.push([b.cmd,ev]);return;}
      merged.push({...b,events:b.kind==='publish'?[ev]:[],cmds:b.cmd?[[b.cmd,b.kind==='publish'?ev:'']]:[]});});
    const known=merged.filter(b=>b.gating===false),main=merged.filter(b=>b.gating!==false);
    const st=b=>{if(b.gating===false)return `<span class="rd-chip unk">${IC.help}${T('Known issue','Vấn đề đã biết')}</span>`;
      if(b.pending)return `<span class="rd-chip stale">${IC.clock}${T('Publishing','Đang publish')}</span>`;   // round 5 T12: the publish run is still going
      // round 5 T3 / B-05: a red gate stays in the list however old its last build is; the chip says how old (age read at view time)
      if(b.kind==='ci'&&b.aged&&liveD(b.as_of)!=null)return `<span class="rd-chip fail" data-bk="aged-red" title="${esc(T(`The last finished dev build failed ${Math.max(1,Math.round(liveD(b.as_of)))} days ago; no newer dev build. Still red: only a newer green build clears it`,`Build dev xong gần nhất lỗi ${Math.max(1,Math.round(liveD(b.as_of)))} ngày trước; không có build dev mới hơn. Vẫn đỏ: chỉ build xanh mới hơn mới gỡ được`))}">${IC.x}${esc(T(`Red on dev · ${Math.max(1,Math.round(liveD(b.as_of)))} d`,`Đỏ trên dev · ${Math.max(1,Math.round(liveD(b.as_of)))} ngày`))}</span>`;   // round 6: short chip, the long form is its tooltip
      if(b.kind==='carryover'&&b.carried_from&&!b.stale)return `<span class="rd-chip unk" data-bk="carried">${IC.alert}${esc(T(`Carried from ${b.carried_from}`,`Mang từ ${b.carried_from}`))}</span>`;   // round 5 T6 / B-06
      if(b.stale)return `<span class="rd-chip stale">${IC.clock}${T('Re-check','Cần kiểm lại')}</span>`;
      const c=KIND[b.kind]?KIND[b.kind][0]:'gray',wrong=b.kind==='artifact'&&/Wrong version on PyPI/.test(b.title||'');
      return `<span class="rd-chip ${c==='red'?'fail':c==='amber'?'attn':'unk'}">${c==='red'?IC.x:IC.alert}${esc(wrong?T('Wrong version','Sai version'):T(...(KS[b.kind]||[b.kind,b.kind])))}</span>`;};
    const top0=(O.blockers.find(x=>x.gating!==false)||{}).id;
    const row=b=>{const lk=b.kind==='ci'&&LKG[b.code]?LKG[b.code]:null;
      const lkg=lk?`<span class="sub">${lk.green?T('last green','xanh cuối')+' '+a(lk.green.url,'#'+lk.green.number)+' '+day(lk.green.created_at):T('no green build since','không có build xanh từ')+' '+day(lk.history_from)}${lk.red_builds?' · '+lk.red_builds+' '+T(lk.red_builds===1?'red build after it':'red builds after it','build đỏ sau đó'):''}</span>`:'';
      // review 3 (finding 3): one first-named owner + "+N" (full list in the tooltip); no owner -> "unassigned", said plainly
      // 2026-11-29 owner rule: a CODEOWNERS rule is a GROUP, never shown as one assigned person -> "CODEOWNERS: @first +N" (as in the hero)
      const grp=b.owner&&/codeowners/.test(b.owner.how||''),gtip=grp?T(b.owner.how==='pipeline_codeowners'?'CODEOWNERS of the pipeline file in .buildkite/':'CODEOWNERS of publish.yml','CODEOWNERS của '+(b.owner.how==='pipeline_codeowners'?'file pipeline trong .buildkite/':'publish.yml'))+': '+b.owner.who+T(' · nobody is assigned',' · chưa ai được giao'):'';
      const who=b.owner&&b.owner.who?`${grp?`<span class="dk-mute" data-own="group" title="${esc(gtip)}">CODEOWNERS:</span> `:''}<span class="obsraw" title="${esc(grp?gtip:b.owner.who)}">${grp?'@':''}${esc(ownShort(b.owner.who))}</span>${b.owner.how==='author'?' <span class="sub">('+T('author','tác giả')+')</span>':''}`:`<span class="dk-mute">${T('no owner set','chưa có người phụ trách')}</span>`;
      // one fact once: the bold code already names the artifact / pipeline; the line under it says what is wrong, in plain words
      const tagN=String((O.latest&&O.latest.tag)||'').replace(/^v/,''),wv=b.kind==='artifact'&&String(b.title||'').match(/PyPI (\S+) — Wrong version on PyPI: (\S+?)\.(?:\s|$)/);
      const what=wv?`<span class="sub" data-bk="wrong-version">${T(`PyPI has ${raw(wv[2])}, not ${raw(tagN)}: the upload job publishes a dev version.`,`PyPI đang có ${raw(wv[2])}, không phải ${raw(tagN)}: job upload phát hành bản dev.`)}</span>`
        :b.kind==='artifact'&&/ — no tag$/.test(b.title||'')?`<span class="sub">${T(`No ${raw((O.latest&&O.latest.tag)||'')} tag on Docker Hub.`,`Chưa có tag ${raw((O.latest&&O.latest.tag)||'')} trên Docker Hub.`)}</span>`
        :b.kind==='publish'||b.kind==='ci'?'':`<span class="sub">${md(String(T(b.title,b.title_vi||b.title)).replace(/^v[\d.]+\w*:\s*/,'').replace(new RegExp('^'+String(b.code).replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'\\s+—\\s+'),''))}</span>`;
      return `<tr class="${b.gating===false?'known':''}"><td>${st(b)}</td>`+
        `<td class="wide"><b class="obsraw">${esc(b.code)}</b>${b.events.filter(Boolean).length?` <span class="dk-mute">· run: ${raw(b.events.filter(Boolean).join(' + '))}</span>`:''}`+
        `${what}${b.detail&&!noErr(b)?`<span class="sub code obsraw">${esc(b.detail)}</span>`:''}${noErr(b)?errLine(b):''}${b.fact&&b.kind!=='ci'?`<span class="sub obsraw">${esc(b.fact)}</span>`:''}${lkg}`+
        `${b.fix_ref&&b.kind==='carryover'?`<span class="sub">${T('Fix','Cách sửa')}: ${md(b.fix_ref)}</span>`:''}`+
        // round 5 T7: an action on the red-dev row. Round 6 (regression review T-d): the cause of the top blocker, its decision
        // commands and where to run them are in the hero above, once; they are not repeated on the row
        `${b.kind==='ci'&&b.next?`<span class="sub" data-bk="ci-next">${T('Do','Làm')}: ${esc(T(b.next.en,b.next.vi))}${b.rebuild_url?' '+a(b.rebuild_url,T('Open the build','Mở build')+' ↗'):''}</span>`:''}`+
        // a blocker that is NOT the hero's top blocker keeps its own decision commands (icons; where to run them is the tooltip)
        `${b.gating!==false&&!b.decided&&(b.decide_cmds||[]).length&&b.id!==top0?`<span class="sub" data-bk="decide-cmds" title="${esc(T(b.decide_where.en,b.decide_where.vi))}">${T('Record the decision','Ghi quyết định')}: ${b.decide_cmds.map(c=>copy(c.cmd,T(c.en,c.vi))).join(' · ')}</span>`:''}</td>`+
        `<td>${who}${b.cmds.map(([c,t])=>'<br>'+copy(c,b.cmds.length>1?t:'')).join('')}</td>`+
        `<td class="ev">${b.evidence?`<a class="rd-ev" href="${esc(b.evidence)}" target="_blank" rel="noopener">${b.kind==='publish'?'Job':T('Evidence','Bằng chứng')} ↗</a>`:''}</td></tr>`;};
    // round 6 (regression review T-c): the blockers carried from the previous line stay counted (release_gate.py), but show as ONE
    // row that opens; each one is listed again on Next rc
    const carry=main.filter(b=>b.kind==='carryover'&&b.carried_from&&!b.stale),lead=main.filter(b=>!carry.includes(b));let cf=carry.length?carry[0].carried_from:'';
    // T-e: decisions that are all carried from the previous line (this line has no prep doc) fold into the same row; the
    // "Decisions" card is hidden then (ux_ui.py foldToday), as it was before round 5
    const DC=O.decisions||[],dFold=DC.length&&DC.every(d=>d.carried_from)?DC:[],dOpen=dFold.filter(d=>d.status==='open').length;
    if(!cf&&dFold.length)cf=dFold[0].carried_from;
    const cTxt=[carry.length?T(`${carry.length} blocker${carry.length===1?'':'s'}`,`${carry.length} blocker`):'',dFold.length?T(`${dOpen} open decision${dOpen===1?'':'s'}`,`${dOpen} quyết định còn mở`):''].filter(Boolean).join(T(' and ',' và '));
    const carryRow=carry.length||dFold.length?`<tr class="dk-carry" data-bk="carried-fold"><td><span class="rd-chip unk" data-bk="carried">${IC.alert}${esc(T(`Carried from ${cf}`,`Mang từ ${cf}`))}</span></td>`+
      `<td class="wide" colspan="3"><button type="button" class="rd-btn sm ghost dk-carry-t" aria-expanded="${showCarry}" title="${esc(carry.map(b=>b.code).concat(dFold.map(d=>d.code)).join(' · '))}"><span aria-hidden="true">${showCarry?'▾':'▸'}</span> ${esc(T(`${cTxt} carried from ${cf}, not reviewed for ${O.line}`,`${cTxt} mang từ ${cf}, chưa rà lại cho ${O.line}`))}</button></td></tr>`:'';
    const decRow=showCarry&&dFold.length?`<tr class="dk-carry-d" data-bk="carried-decisions"><td colspan="4"><b>${esc(T(`Decisions carried from ${cf}`,`Quyết định mang từ ${cf}`))}</b> <span class="dk-mute">${T('⚑ = looks decided: write it down.','⚑ = có vẻ đã quyết: ghi vào tài liệu.')}</span>${decide()}</td></tr>`:'';
    const rows=lead.map(row).join('')+carryRow+(showCarry?carry.map(row).join(''):'')+decRow+(showKnown?known.map(row).join(''):'');
    return (main.length?'':`<p class="dk-mute">${T('Nothing blocks the next rc.','Không có gì chặn rc tiếp theo.')}</p>`)+
      (rows?`<div class="dk-scroll"><table class="rd-table rd-list dk-bt"><thead><tr><th>${T('Status','Trạng thái')}</th><th>${T('Blocker','Blocker')}</th><th>${T('Owner','Phụ trách')}</th><th class="ev"><span class="ux-sr">${T('Evidence','Bằng chứng')}</span></th></tr></thead><tbody>${rows}</tbody></table></div>`:'')+
      (known.length?`<button type="button" class="rd-btn sm ghost dk-known" aria-expanded="${showKnown}" style="margin-top:8px">${showKnown?T('Hide known issues','Ẩn vấn đề đã biết'):T(`Show known issues (${known.length})`,`Hiện vấn đề đã biết (${known.length})`)}</button>`:'');
  }
  window.RDBlocks=()=>{const k=showKnown,c=showCarry;showKnown=true;showCarry=true;try{return blocks().replace(/<button type="button" class="rd-btn sm ghost dk-known"[\s\S]*?<\/button>/,'');}finally{showKnown=k;showCarry=c;}};   // WP-B: the print view (#decision) shows this same table, known issues included
  document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.dk-known,.dk-carry-t');if(!b)return;const cr=b.classList.contains('dk-carry-t');if(cr)showCarry=!showCarry;else showKnown=!showKnown;const B=document.getElementById('dkBlockB');if(B){B.innerHTML=blocks();const nb=B.querySelector(cr?'.dk-carry-t':'.dk-known');if(nb)nb.focus();}});
  function gates(){
    // A-M1: one row per dev gate pipeline from the shared gate (release_gate.py): green / red on fresh builds, 'no recent build' when the
    // newest finished build is older than the gate's limit, 'no build' when there is none. Never a red or green chip on stale evidence.
    const byS={};(O.dev_gates||[]).forEach(g=>{byS[g.slug]=g;});
    const GR=(O.gate&&O.gate.dev)||(O.dev_gates||[]).map(g=>({slug:g.slug,state:g.last.state==='passed'?'green':'red',number:g.last.number,url:g.last.url,last_pass:g.last_pass,age_d:null,required:false}));
    const lim=(O.gate&&O.gate.stale_days)||7;
    // v2 gate strip (spec 5.1): one chip per gate with its age; the per-gate table of the last 10 builds folds under it
    const vi=window.I18N&&I18N.lang==='vi',ageS=d=>d==null?'':d<2?Math.max(1,Math.round(d*24))+(vi?' giờ':' h'):Math.round(d)+(vi?' ngày':' d');
    // round 5 T9: ages are read at view time from the build time (as_of), not frozen at page-build time
    // round 5 T3 / T4 / B-05: a gate whose last finished dev build failed stays red; an old one says "last build red · N d ago"
    const dOf=r=>{const d=liveD(r.as_of);return d!=null?d:r.age_d;};
    const altT=r=>r.alt?T(` · newest build on dev's commit under another branch: #${r.alt.number} ${r.alt.state} ${String(r.alt.created_at||'').slice(0,10)}, branch ${r.alt.branch}${r.alt.via?' ('+r.alt.via+')':''}: evidence only, not counted`,` · build mới nhất trên commit của dev dưới tên nhánh khác: #${r.alt.number} ${r.alt.state==='passed'?'đạt':'lỗi'} ${String(r.alt.created_at||'').slice(0,10)}, nhánh ${r.alt.branch}${r.alt.via?' ('+r.alt.via+')':''}: chỉ là bằng chứng, không được tính`):'';
    const strip=`<div class="rd-gates">`+GR.map(r=>{const k=r.state==='green'?'pass':r.state==='red'?'fail':r.state==='unknown'?'stale':'unk',d=dOf(r),old=r.state==='red'&&d!=null&&d>lim;
      const ic=k==='pass'?IC.check:k==='fail'?IC.x:k==='stale'?IC.clock:IC.help;
      const age=r.state==='no_data'?T('no dev build','chưa có build dev'):r.state==='unknown'?T(`no recent dev build · ${ageS(d)}`,`không có build dev gần đây · ${ageS(d)}`):ageS(d);   // round 6: an old red build shows its age only; "last finished dev build failed N days ago" is the tooltip (tl)
      const tl=r.state==='green'?T('passed','đạt'):r.state==='red'?(old?T(`last finished dev build failed ${Math.round(d)} days ago; no newer dev build. Still red: only a newer green build clears it`,`build dev xong gần nhất lỗi ${Math.round(d)} ngày trước; không có build dev mới hơn. Vẫn đỏ: chỉ build xanh mới hơn mới gỡ được`):T('failed','lỗi')):r.state==='unknown'?T(`newest finished dev-branch build passed but is older than ${lim} days: no verdict`,`build xong mới nhất của nhánh dev đạt nhưng cũ hơn ${lim} ngày: chưa có kết luận`):T('no finished dev-branch build','chưa có build nào của nhánh dev xong');
      return `<a class="rd-chip ${k}"${r.url?` href="${esc(r.url)}" target="_blank" rel="noopener"`:''} title="${esc(r.slug+(r.number?' #'+r.number:'')+' · '+tl+altT(r))}" data-gate="${esc(r.slug)}" data-as-of="${esc(r.as_of||'')}">${ic}<span class="obsraw">${esc(r.slug)}</span><span class="age">· ${esc(age)}</span>${r.required?`<span class="req">· ${T('required','bắt buộc')}</span>`:''}</a>`;}).join('')+`</div>`;
    // round 5 B-02: the newest build of the pipeline on dev's commit under another branch name. Round 6 (regression review T-f): in the fold
    const altP=GR.filter(r=>r.alt).map(r=>`<p class="dk-mute" data-gate-alt="${esc(r.slug)}" style="margin:6px 0 0"><b class="obsraw">${esc(r.slug)}</b>: ${r.state==='red'?'':T('no recent dev-branch build. ','không có build gần đây của nhánh dev. ')}${T("Newest build on dev's commit under another branch name",'Build mới nhất trên commit của dev dưới tên nhánh khác')}: ${a(r.alt.url,'#'+esc(r.alt.number))} <b>${esc(T(r.alt.state,r.alt.state==='passed'?'đạt':'lỗi'))}</b> · ${esc(String(r.alt.created_at||'').slice(0,10))} · ${T('branch','nhánh')} <span class="obsraw">${esc(r.alt.branch)}</span>${r.alt.via?' · '+esc(r.alt.via):''}${r.alt.commit?' · <span class="obsraw">'+esc(String(r.alt.commit).slice(0,8))+'</span>':''}. ${T('Evidence only: it does not count as a dev gate result.','Chỉ là bằng chứng: không được tính là kết quả gate trên dev.')}</p>`).join('');
    const HH=hist();
    return strip+`<details class="rd-fold"><summary>${HH?T('Last 10 builds and 30-day pass rate per gate','10 build gần nhất và tỉ lệ đạt 30 ngày của mỗi gate'):T('Last 10 builds per gate','10 build gần nhất của mỗi gate')}${altP?' · '+T('builds on other branches','build trên nhánh khác'):''}</summary>${altP}<div class="dk-scroll"><table class="dk-t"><tbody>`+GR.map(r=>{const g=byS[r.slug]||{recent:[]},lk=LKG[r.slug]||{};
      const dd=dOf(r),chip=r.state==='green'?'<span class="dk-chip green">passed</span>':r.state==='red'?`<span class="dk-chip red">failed${dd!=null&&dd>lim?' · '+Math.round(dd)+' '+T('d ago','ngày trước'):''}</span>`:
        r.state==='unknown'?`<span class="dk-chip amber" title="${esc(T(`Newest finished dev-branch build passed but is older than ${lim} days: no verdict`,`Build xong mới nhất của nhánh dev đạt nhưng cũ hơn ${lim} ngày: chưa có kết luận`))}">${T('no recent dev build','không có build dev gần đây')} · ${Math.round(dd)} ${T('d','ngày')}</span>`:
        `<span class="dk-chip amber">${T('no build','chưa có build')}</span>`;
      return `<tr><td><b class="obsraw">${esc(r.slug)}</b>${r.required?` <span class="dk-mute" title="${esc(T('A required status check on dev (branch protection)','Check bắt buộc trên dev (branch protection)'))}">${T('required','bắt buộc')}</span>`:''}</td>`+
        `<td><div class="dk-strip">${(g.recent||[]).map(s=>`<i class="${s==='passed'?'p':s==='failed'?'f':''}" title="${esc(s)}"></i>`).join('')}</div></td>`+
        `<td>${chip} ${r.url?a(r.url,'#'+r.number):''}</td>`+
        `<td class="dk-mute">${T('last green','xanh cuối')}: ${day(r.last_pass)}${lk.red_builds?' · '+lk.red_builds+' '+T(lk.red_builds===1?'red build after it':'red builds after it','build đỏ sau đó'):''}</td></tr>`;}).join('')+`</tbody></table></div>${HH?HH.heat:''}</details>`;
  }
  // ── History
  function spark(v,c){v=v.filter(x=>x!=null);if(v.length<2)return '';const W=160,Hh=34,mx=Math.max(...v),mn=Math.min(...v),r=mx-mn||1;
    return `<svg viewBox="0 0 ${W} ${Hh}" width="${W}" height="${Hh}"><polyline fill="none" stroke="${c}" stroke-width="2" points="${v.map((x,i)=>`${(i/(v.length-1))*W},${Hh-3-((x-mn)/r)*(Hh-6)}`).join(' ')}"/></svg>`;}
  function bars(series,keys,colors,label){const W=Math.max(series.length*18,300),pad=22,h=120,max=Math.max(1,...series.map(s=>keys.reduce((t,k)=>t+(s[k]||0),0))),bw=(W-pad)/Math.max(series.length,1);
    let g=`<line x1="${pad}" y1="${h}" x2="${W}" y2="${h}" stroke="var(--border)"/><text x="0" y="10">${max}</text>`;
    series.forEach((s,i)=>{let y=h;keys.forEach((k,j)=>{const v=s[k]||0,bh=(v/max)*(h-12);if(v)g+=`<rect x="${pad+i*bw+2}" y="${y-bh}" width="${bw-4}" height="${bh}" fill="${colors[j]}"><title>${esc(label(s))} · ${k}: ${v}</title></rect>`;y-=bh;});
      if(i%Math.ceil(series.length/8)===0)g+=`<text x="${pad+i*bw}" y="${h+12}">${esc(label(s))}</text>`;});
    return `<div class="dk-chart"><svg viewBox="0 0 ${W} ${h+16}" role="img">${g}</svg></div>`;}
  function hist(){
    if(!H)return '';
    const css=n=>getComputedStyle(document.querySelector('.viz-root')||document.documentElement).getPropertyValue(n).trim()||'#888';
    const G=css('--good'),R=css('--critical'),M=css('--text-muted'),A=css('--warning');
    const K=[['observe_history.prs.open',T('Open PRs','PR đang mở'),T('Open PRs on GitHub at snapshot time.','Số PR đang mở lúc chụp snapshot.')],
      ['observe_history.prs.merged_unreleased',T('Merged, not released','Đã merge, chưa phát hành'),T('PRs merged since the last stable tag.','PR merge sau tag stable gần nhất.')],
      ['observe_history.queue.k3-unit-tests.w90',T('k3-unit wait p90 (min)','Chờ k3-unit p90 (phút)'),T('90th percentile GPU queue wait, last 20 builds. The median hides long waits.','Phân vị 90 thời gian chờ GPU, 20 build gần nhất. Trung vị che mất các lần chờ lâu.')],
      ['observe_history.queue.k3-multiprocess-test.w90',T('k3-mp wait p90 (min)','Chờ k3-mp p90 (phút)'),T('Same, for the multiprocess pipeline.','Như trên, cho pipeline multiprocess.')],
      ['ops_hist.tot.GPU_failed',T('GPU job-min failed / 24 h','Phút job GPU lỗi / 24 giờ'),T('GPU job minutes spent on failed jobs in the last 24 h.','Phút job GPU tiêu cho job lỗi trong 24 giờ.')]];
    const kv={};H.kpi.forEach(r=>(kv[r.key]=kv[r.key]||[]).push(r));
    const cards=K.map(([k,n,def])=>{const s=kv[k]||[],l=s[s.length-1],p=s[s.length-2],d=l&&p?l.value-p.value:null,good=d==null||d===0?null:d<0;
      return `<div class="dk-card"><h3>${esc(n)}</h3><p class="def">${esc(def)}</p><span class="val">${l?Math.round(l.value*10)/10:'–'}</span>`+
        (d!=null?`<span class="dk-d ${good==null?'flat':good?'good':'bad'}">${d>0?'▲':d<0?'▼':'='} ${Math.abs(Math.round(d*10)/10)}</span>`:'')+
        ` <span class="dk-mute">${l?day(l.day):''} · ${s.length} ${T('snapshots','snapshot')}</span><div>${spark(s.map(x=>x.value),M)}</div></div>`;}).join('');
    const nf=[...H.nightly].reverse().findIndex(n=>n.conclusion==='success');
    const night=H.nightly.map(n=>`<a href="${esc(n.url)}" target="_blank" rel="noopener" aria-label="${esc(n.day)} ${esc(n.conclusion||'')}" title="${esc(n.day)} ${esc(n.conclusion||'')}"><i class="${n.conclusion==='success'?'p':n.conclusion==='failure'?'f':''}" aria-hidden="true"></i></a>`).join('');
    const wk={};H.publish_weekly.forEach(r=>{const w=(wk[r.week]=wk[r.week]||{week:r.week,ok:0,failed:0,cancelled:0});w.ok+=r.ok;w.failed+=r.failed;w.cancelled+=r.cancelled;});
    const pipes={};H.gates.forEach(g=>(pipes[g.pipeline]=pipes[g.pipeline]||[]).push(g));
    const heat=Object.entries(pipes).map(([p,ds])=>`<tr><td><b class="obsraw">${esc(p)}</b></td><td><div class="dk-strip">${ds.map(d=>{const c=d.pass_pct==null?M:d.pass_pct>=90?G:d.pass_pct>=50?A:R;
      return `<i style="background:${c};opacity:1" title="${esc(d.day)}: ${d.passed}/${d.passed+d.failed}"></i>`;}).join('')}</div></td><td class="dk-mute">${ds.length} ${T('days','ngày')}</td></tr>`).join('');
    const cyc=H.cycle.map(c=>`<tr><td><b class="obsraw">${esc(c.line)}</b></td><td>${day(c.first_rc_at)}</td><td>${day(c.final_at)}</td><td>${c.n_rc}</td><td>${c.n_post}</td><td>${c.rc_to_final_days!=null?c.rc_to_final_days+' '+T('d','ngày'):T('in progress','đang làm')}</td></tr>`).join('');
    const jobs=H.failing_jobs.map(j=>`<tr><td class="obsraw">${esc(j.name)}</td><td>${j.failures}</td><td class="dk-mute">${day(j.last_at)}</td><td>${j.last_error?`<span class="dk-err obsraw" title="${esc(j.last_error)}">${esc(j.last_error.length>160?j.last_error.slice(0,160)+'…':j.last_error)}</span>`:''}</td></tr>`).join('');
    // WP-B (the History tab is retired): the 30-day pass rate lives in the Triage gate fold, the publish history in Shipped > Publish
    // health. Open PRs / merged-not-released are the Changes headline; queue wait and failed GPU time belong to CI cost > Usage.
    return {heat:`<h3 class="dk-h3">${T('Pass rate per day, last 30 days','Tỉ lệ đạt theo ngày, 30 ngày qua')}</h3><p class="dk-mute">${T('Green ≥ 90 % · amber ≥ 50 % · red < 50 %.','Xanh ≥ 90 % · vàng ≥ 50 % · đỏ < 50 %.')}</p><div class="dk-scroll"><table class="dk-t"><tbody>${heat}</tbody></table></div>`,
      pub:`<div class="dk-grid" style="margin-top:8px"><div class="dk-card"><h3>${T('Nightly image build','Build image nightly')}</h3><p class="def">${T('Last 30 runs, oldest → newest.','30 run gần nhất, cũ → mới.')} ${nf===-1?`<b>${T('No success in this window.','Không có lần thành công nào trong khoảng này.')}</b>`:T('Failures since last success','Số lần lỗi từ lần xanh cuối')+': <b>'+nf+'</b>'}</p><div class="dk-strip">${night}</div></div>`+
      `<div class="dk-card"><h3>${T('publish.yml per week','publish.yml theo tuần')}</h3><p class="def">${T('All events by ISO week (W36 = week 36 of the year). Green ok · red failed · gray cancelled.','Mọi event theo tuần ISO (W36 = tuần 36 trong năm). Xanh ok · đỏ lỗi · xám bị huỷ.')}</p>${bars(Object.values(wk),['ok','failed','cancelled'],[G,R,M],s=>s.week.slice(5))}</div></div>`+
      `<div class="dk-card" style="margin-top:12px"><h3>${T('Jobs that fail most','Job lỗi nhiều nhất')}</h3><p class="def">${T('publish / nightly jobs, with the last error line read.','Job publish / nightly, kèm dòng lỗi cuối cùng đã đọc.')}</p><div class="dk-scroll"><table class="dk-t"><thead><tr><th>Job</th><th>#</th><th>${T('last','gần nhất')}</th><th>${T('error','lỗi')}</th></tr></thead><tbody>${jobs}</tbody></table></div></div>`};
  }
  function render(){
    set('dkWhere','0 · '+T('Where we are','Đang ở đâu'),'',where());
    const PM=O.prep&&O.prep.missing?O.prep:null;   // round 5 B-06: this line has no prep doc -> the decisions shown are carried from the previous line
    set('dkDecide','1 · '+T('Decisions','Cần quyết')+' · v'+(O.line||''),(PM?T(`${PM.path} does not exist${PM.carried_from?`: these are carried from ${PM.carried_from}, not reviewed for ${O.line}`:''}. `,`Chưa có ${PM.path}${PM.carried_from?`: các mục này mang từ ${PM.carried_from}, chưa rà lại cho ${O.line}`:''}. `):'')+T('⚑ = looks decided: write it down.','⚑ = có vẻ đã quyết: ghi vào tài liệu.'),decide());
    // v2: no section numbers; the count sits next to the title (it was the fold summary), the panels stay open
    // ONE blocking count (review 3, finding 1): release_gate.py counts, the same numbers as the hero, the nav pill and the print view
    const B=O.blockers,GG=O.gate||{},GC=GG.counts,gat=GC?GC.hard:B.filter(b=>b.gating!==false&&!b.stale).length,rck=GC?(((GG.reasons||[]).find(r=>r.kind==='recheck')||{}).n||0):B.filter(b=>b.gating!==false&&b.stale).length,kn=GC?GC.known:B.filter(b=>b.gating===false).length;
    const GD=(O.gate&&O.gate.dev)||[],gr=GD.filter(g=>g.state==='red').length,gu=GD.filter(g=>g.state==='unknown'||g.state==='no_data').length;
    const meta=(id,txt)=>{const h=document.querySelector('#'+id+' h2');if(h){const m=document.createElement('span');m.className='rd-meta';m.textContent=txt;h.append(' ',m);}};
    set('dkBlock',T('Blockers','Blocker'),T('Most urgent first. Copy a command to act.','Gấp nhất ở trên. Chép lệnh để xử lý.'),blocks());
    // the known-issue count sits on the 'Show known issues (N)' button right below (R3-1 word budget)
    meta('dkBlock',T(`${gat} blocking · ${rck} re-check`,`${gat} đang chặn · ${rck} cần kiểm lại`));
    set('dkGates',T('Dev gates','Gate dev'),T('Green on a fresh build before an rc. Click a chip for its build.','Phải xanh trên build mới trước khi cắt rc. Bấm chip để mở build.'),gates());
    if(GD.length)meta('dkGates',T(`${gr} of ${GD.length} red`+(gu?` · ${gu} no recent dev build`:''),`${gr} / ${GD.length} đỏ`+(gu?` · ${gu} không có build dev gần đây`:'')));
    {const rh=document.getElementById('relHealth'),HP=hist();if(rh&&HP){let f=document.getElementById('relHist');if(!f){f=document.createElement('details');f.id='relHist';f.className='rd-fold';f.style.marginTop='14px';rh.append(f);}
      const was=f.open;f.innerHTML=`<summary>${T('History: nightly image, publish.yml per week, jobs that fail most','Lịch sử: image nightly, publish.yml theo tuần, job lỗi nhiều nhất')}</summary>`+HP.pub;f.open=was;}}
    // order on the Now tab: desk sections first, then the Today inbox (build_today.py)
    const td=document.getElementById('todaySec');if(td){['dkWhere','dkBlock','dkDecide','dkGates'].forEach(id=>{const s=document.getElementById(id);if(s)td.before(s);});}
  }
  document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button.dk-copy[data-cmd]');if(!b)return;const c=b.dataset.cmd,was=b.innerHTML;
    const done=()=>{if(b.classList.contains('icon')){b.innerHTML='<svg class="g" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>';b.setAttribute('aria-label',T('Copied','Đã chép'));}else b.textContent=T('copied','đã copy');setTimeout(()=>{b.innerHTML=was;b.setAttribute('aria-label',T('Copy command','Chép lệnh'));},1500);};
    if(navigator.clipboard)navigator.clipboard.writeText(c).then(done,()=>prompt('',c));else prompt('',c);});
  const start=()=>{render();addEventListener('langchange',render);};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
</script>
<!-- DESK:JS:END -->
"""


def put(page, start, end, block, anchor, before=True):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor) if before else page.index(anchor) + len(anchor)
    return page[:i] + block.strip() + "\n" + page[i:]


def main():
    try:
        data = json.load(open(DESK, encoding="utf-8"))
    except (OSError, ValueError):
        print("desk: no release_desk.json (run ops-app/backend/export_page_data.py); tabs stay empty")
        data = {}
    keep = dict(overview=data.get("overview"), history=data.get("history"), lkg=data.get("lkg"))
    page = open(PAGE, encoding="utf-8").read()
    page = put(page, "/* DESK:CSS:START */", "/* DESK:CSS:END */", CSS, "/* NAV:CSS:START */")   # top level, like TODAY CSS
    page = put(page, "<!-- DESK:HTML:START -->", "<!-- DESK:HTML:END -->", HTML, "<!-- TODAY:HTML:START -->")
    js = JS.replace("__DATA__", json.dumps(keep, ensure_ascii=False, separators=(",", ":"), default=str).replace("</", "<\\/"))
    page = put(page, "<!-- DESK:JS:START -->", "<!-- DESK:JS:END -->", js, "</body>")
    open(PAGE, "w", encoding="utf-8").write(page)
    o = keep["overview"] or {}
    print(f"desk: status {o.get('status')} · {len(o.get('blockers') or [])} blockers · {len(o.get('decisions') or [])} decisions · "
          f"stale sources {[a['key'] for a in o.get('ages') or [] if a.get('stale')]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
