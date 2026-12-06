"""Restructure 06_PR_TO_CI_VISUAL.html into 3 views and wire them to gates.py (idempotent).

Views: gates (Gates & tiers, shared) · cpu (Unit tests) · gpu (E2E workloads).
- Injects gates.py data, the Gates view sections, the E2E workload matrix, and one JS block that
  renders jobs, tier glossary, impact lookup, workload matrix, section descriptions and cross-links.
- Rewires the old hard-coded JS arrays (staircase steps, class matrix, workload bars, mindmap
  classes) to read from gates.py, so tiers / gates are defined once.
Run after build_page.py (build_page calls it).
"""
import json
import re

import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))  # sibling modules also under python -I
from gates import AREA_CLASS, CLASSES, DESC, JOBS, TIER_WORKLOADS, TIERS, WL_COST, WORKLOADS
from gates import CFG_AT, CFG_REF, MP_LABELS, RC_GATES, RELEASE_GATE  # E1 / E2: gate definitions and label rules

from pathlib import Path as _Path  # noqa: E402
# the page sits in Plan/2026-11/, two levels above outputs/cpu_tests/
PAGE = str(_Path(__file__).resolve().parents[2] / "06_PR_TO_CI_VISUAL.html")

GATES_HTML = r"""
<!-- GATES:HTML:START -->
<section class="card" data-view="gates" data-tab="tiers" id="mergeGate">
  <div class="head"><h2>1 · What must pass before a merge and a release</h2>
  <p class="g-hl" id="gReq">Merge needs the required checks of dev.</p>
  <p class="note" id="gReqSrc">Source: branch protection of dev.</p></div>
  <!-- round 6 (regression review, Gates & tests): the job table is the first thing on the tab again; the two reference tables open on a click -->
  <h3 class="h3" id="gJobsH">Merge gate (PR → dev): every check on a PR</h3>
  <p class="sub">A draft PR runs DCO and the CPU tests on Python 3.12 only: Check code quality, CPU device and every GPU job are skipped. A ready PR must pass the required checks. Every check on dev, grouped by what it blocks:</p>
  <table class="gate rd-table rd-list" id="gJobs"><thead><tr><th>Job</th><th>Blocks</th><th>Tier</th><th>Runs on</th><th>What it runs</th><th class="r">Time</th></tr></thead><tbody></tbody></table>
  <details class="rd-fold" id="gThreeFold" data-ux="gate-kinds"><summary>The three kinds of gate on this page: merge gate, dev gates of the release verdict, rc gates</summary>
  <p class="sub" data-ux="lead">The word gate means three different things on this page. Each one is defined here: what runs, when, whether it blocks, and where it is enforced.</p>
  <div style="overflow-x:auto"><table class="gate rd-table" id="gThree"><thead><tr><th>Kind of gate</th><th>What runs</th><th>When</th><th>Blocking or advisory</th><th>Where it is enforced</th></tr></thead><tbody></tbody></table></div>
  <p class="note" id="gThreeSrc"></p>
  </details>
  <details class="rd-fold" id="gLabelsFold" data-ux="gate-labels"><summary id="gLabelsH">PR labels: what the two multiprocess pipelines do</summary>
  <p class="sub">k3-multiprocess-test is a required check, but on an ordinary PR its heavy tier is bypassed and the check reports green in about 5 s. The heavy suite gates a merge only in the cases of this table.</p>
  <div style="overflow-x:auto"><table class="gate rd-table" id="gLabels"><thead><tr><th>PR labels</th><th>k3-multiprocess-smoke</th><th>k3-multiprocess-test (heavy tier)</th></tr></thead><tbody></tbody></table></div>
  <p class="note" id="gLabelsSrc"></p>
  </details>
</section>
<!-- GATES:HTML:END -->
"""

IMPACT_HTML = r"""
<!-- GATES:IMPACT:START -->
<section class="card" data-view="gates" data-tab="tiers" id="changeImpact">
  <div class="head"><h2>5 · Change impact: feature area → what must run</h2>
  <p class="sub" data-ux="lead">Pick the feature area a change touches to see its target tiers, the unit tests that guard it and the E2E workloads.</p></div>
  <div class="ex-bar"><select id="impA" aria-label="Feature area"></select></div>
  <div class="imp" id="impOut"></div>
</section>
<!-- GATES:IMPACT:END -->
"""

WLM_HTML = r"""
<!-- GATES:WLM:START -->
<section class="card" data-view="gates" data-tab="tiers" id="workloads">
  <div class="head"><h2>7 · Multiprocess workloads: what each one checks</h2>
  <p class="sub" data-ux="lead">One row per multiprocess workload: where it runs, what it checks, what only it catches, its GPUs and its GPU hours.</p></div>
  <div style="overflow-x:auto"><table class="wlm" id="wlm"><thead><tr><th>Workload</th><th>Runs in</th><th class="r">GPUs</th><th class="r">GPU-h</th><th>What it checks</th><th>Only it catches</th></tr></thead><tbody></tbody></table></div>
</section>
<!-- GATES:WLM:END -->
"""

CSS = r"""
/* GATES:CSS:START */
.gate tr.grp td{background:none;font-weight:var(--fw-semibold);font-size:var(--fs-body-sm);color:var(--text-1);padding:16px 4px 6px;border-bottom:1px solid var(--border)}
#gJobs td small,#gThree td small{display:block;color:var(--text-3);font-size:var(--fs-label)}
#mergeGate .rd-fold>summary{width:auto}
#gThree td,#gLabels td{vertical-align:top}#gThree td.wide>div+div,#gThree td.wide>a{display:block;margin-top:6px}#gThree td:first-child{min-width:150px}
#gReqSrc.g-warn{color:var(--warning);font-weight:var(--fw-semibold)}
@media (max-width:767px){#gJobs tr.grp{display:block}#gJobs tr.grp td{grid-column:1/-1}#gJobs td.r{text-align:left}}
.tierchip{display:inline-flex;align-items:center;height:20px;box-sizing:border-box;font:var(--fw-medium) var(--fs-label)/1 var(--mono);padding:0 6px;border-radius:var(--r-xs);color:var(--text-2);border:1px solid var(--border-strong);background:transparent;white-space:nowrap}

/* planned (P8) tier = hollow + dashed in its own colour; applied tier = solid. "?" suffix = only when the sub-path matches */
.tierchip.plan{border-style:dashed;color:var(--text-3)}

.stepcol.planned .step{background:transparent!important;border:2px dashed var(--c);border-bottom:none}
.stepcol.planned .steplab{opacity:.8}
.planpill{display:inline-block;margin-top:3px;font-size:var(--fs-label);font-weight:var(--fw-medium);padding:0 6px;border-radius:var(--r-xs);border:1px dashed var(--border-strong);color:var(--text-3)}
.gloss tr.grp td{background:none;font-weight:var(--fw-semibold);font-size:var(--fs-body-sm);color:var(--text-1);padding:16px 8px 6px}
.gloss tr.planned td{color:var(--text-secondary)}
.matrix th.plan{border-bottom:2px dashed var(--text-muted);color:var(--text-muted);font-style:italic}
.matrix td.plan{background:repeating-linear-gradient(135deg,transparent 0 6px,color-mix(in oklab,var(--text-muted) 9%,transparent) 6px 8px)}
.matrix td.plan .dot{opacity:.55}
.legend .hatch{display:inline-block;width:14px;height:12px;border:1px dashed var(--text-muted);vertical-align:middle;margin-right:4px;background:repeating-linear-gradient(135deg,transparent 0 3px,color-mix(in oklab,var(--text-muted) 25%,transparent) 3px 5px)}
.imp{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:6px}
.imp .box{border:1px solid var(--border);border-radius:var(--r-box);padding:10px 12px;font-size:var(--fs-body-sm);background:var(--surface-1)}
.imp .box h4{margin:0 0 6px;font-size:var(--fs-label);font-weight:var(--fw-semibold);color:var(--text-3)}
.imp .box .chips{display:flex;flex-wrap:wrap;gap:4px}
.imp .box ul{margin:0;padding-left:16px}
.imp a,.impline a,.xlink{color:var(--accent-text);cursor:pointer;text-decoration:none}
.imp a:hover,.impline a:hover,.xlink:hover{text-decoration:underline}
.impline{margin-top:10px;font-size:var(--fs-label);display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.impline b{color:var(--text-secondary);font-weight:650}
.wlm th,.wlm td{padding:6px 8px;border-bottom:1px solid var(--grid);font-size:var(--fs-label);text-align:left;vertical-align:top}
.wlm th{color:var(--text-secondary);font-weight:600;font-size:var(--fs-label)}
.wlm td.n{font:var(--fs-label) var(--mono);font-weight:600;white-space:nowrap}
.wlm td.r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.wlm td.only{color:var(--text-primary);font-weight:600}
.wlm td.cov{color:var(--text-secondary)}
.ffc .sd,.imp .sd{margin-top:4px;color:var(--text-muted);font-size:var(--fs-label)}
.imp .warn{margin-top:4px;color:var(--warning);font-size:var(--fs-label);font-weight:600}
.gloss .pill{white-space:normal;display:inline-block;max-width:220px}
@media (max-width:700px){table.gloss{display:block;overflow-x:auto;max-width:100%}}
.gloss td:nth-child(5) code{white-space:normal;word-break:break-word}
.sdesc .sd{margin-top:3px;color:var(--text-muted);font-size:var(--fs-label)}
@media (max-width:980px){.imp{grid-template-columns:1fr 1fr}}
/* GATES:CSS:END */
"""

JS = r"""
<!-- GATES:JS:START -->
<script>
(function(){
  const GD=JSON.parse(document.getElementById('gatesData').textContent);
  const CD=JSON.parse(document.getElementById('cpuData').textContent);
  const $=s=>document.querySelector(s);
  const el=(t,a={},x)=>{const e=document.createElement(t);for(const[k,v]of Object.entries(a)){if(k==='style')e.style.cssText=v;else if(k==='class')e.className=v;else e.setAttribute(k,v);}if(x!==undefined)e.textContent=x;return e;};
  const V=()=>(window.I18N&&I18N.lang==='vi')?1:0;
  const fmt=n=>Number(n).toLocaleString('en-US');
  const TN=Object.fromEntries(GD.tiers.map(t=>[t.id,t]));
  const PL=id=>TN[id].status==='planned';
  const chip=(id,cond)=>el('span',{class:'tierchip t-'+TN[id].color+(PL(id)?' plan':''),title:TN[id].name+(PL(id)?' · planned (P8)':' · applied today')+(cond?' · only when the sub-path matches':'')},id+(cond?'?':''));
  const GL={merge:['Blocks merge','Chặn merge','fail'],release:['Blocks release','Chặn release','attn'],advisory:['Advisory','Tham khảo','']};
  // area numbering identical to the Unit-test view (group.index)
  const AC={};{let gi=0,ii=0,last=null;CD.areas.forEach(a=>{if(a.group!==last){last=a.group;gi++;ii=0;}AC[a.id]=gi+'.'+(++ii);});}

  function reqLine(){const p=$('#gReq'),s=$('#gReqSrc');if(!p)return;const v=V();let RC={};try{RC=(JSON.parse(document.getElementById('obsHist').textContent).report||{}).required_checks||{};}catch(e){}
    const ns=(RC.names||[]).map(x=>String(x).replace(/^buildkite\//,'')).sort((a,b)=>/^k3/.test(a)-/^k3/.test(b));if(!ns.length)return;
    p.replaceChildren();p.append(document.createTextNode(v?`Merge cần ${ns.length} check bắt buộc: `:`Merge needs ${ns.length} required checks: `),el('b',{},ns.join(', ')),document.createTextNode('.'));
    // E10: the list is a constant (report_model.REQUIRED_CHECKS, branch protection read by hand). build_report1130.py compares it at build
    // time with the isRequired flags GitHub returned for the PR checks of the last 7 days (window.rdReqSeen) and this line says which it is.
    const SN=window.rdReqSeen,day=SN&&String(SN.at||'').slice(0,10),nm=x=>String(x).replace(/^buildkite\//,'');
    const chk=!SN||!SN.names||!SN.names.length?(v?'danh sách có thể đã cũ':'the list may be out of date')
      :SN.same?(v?`khớp với cờ isRequired mà GitHub trả về cho check của PR, lần gần nhất ${day}`:`same list as the isRequired flags GitHub returned for PR checks, last seen ${day}`)
      :(v?`KHÁC với cờ isRequired mà GitHub trả về ngày ${day}: ${SN.names.map(nm).join(', ')}. Cần đọc lại branch protection`:`DIFFERS from the isRequired flags GitHub returned on ${day}: ${SN.names.map(nm).join(', ')}. Read the branch protection again`);
    if(s){s.replaceChildren(el('b',{},v?'Nguồn: ':'Source: '),document.createTextNode(v?`danh sách ghi trong report_model.py, lấy từ branch protection của dev ngày ${RC.as_of||'?'} · ${chk} · `:`list kept in report_model.py, taken from the branch protection of dev on ${RC.as_of||'?'} · ${chk} · `));
      if(SN&&SN.names&&SN.names.length&&!SN.same)s.classList.add('g-warn');else s.classList.remove('g-warn');
      const a=el('a',{href:'#r1130/method'},v?'giới hạn dữ liệu →':'data limits →');a.addEventListener('click',e=>{e.preventDefault();window.vizNav&&vizNav.show('r1130','method');setTimeout(()=>{const x=document.getElementById('dataLimits');if(x)x.scrollIntoView({block:'start'});},120);});s.appendChild(a);}}
  // the P8 change-class matrix is a proposal: it sits in a closed fold under its title
  function foldPlan(){const m=$('#matrix'),sx=m&&m.closest('section');if(!sx)return;{const o=sx.querySelector('details.g-plan>summary');if(o){o.textContent=V()?'Đề xuất (P8), hiện chưa chạy':'Proposal (P8), not running today';return;}}const d=el('details',{class:'rd-fold g-plan'}),sm=el('summary',{},V()?'Đề xuất (P8), hiện chưa chạy':'Proposal (P8), not running today');d.appendChild(sm);
    [...sx.children].filter(c=>!c.classList.contains('head')).forEach(c=>d.appendChild(c));sx.appendChild(d);}
  function jobs(){const tb=$('#gJobs tbody');if(!tb)return;const v=V();tb.replaceChildren();
    [['merge','Blocks merge','Chặn merge'],['release','Blocks release (not merge)','Chặn release (không chặn merge)'],['advisory','Advisory only','Chỉ tham khảo']].forEach(([g,en,vn])=>{
      const js=GD.jobs.filter(j=>j.gate[0]===g);if(!js.length)return;
      const h=el('tr',{class:'grp'});h.appendChild(el('td',{colspan:'6'},v?vn:en));tb.appendChild(h);
      js.forEach(j=>{const tr=el('tr'),c1=el('td'),c2=el('td'),c3=el('td');c1.append(el('b',{},j.name),el('small',{},(v&&j.where_vi)||j.where));
        // E13: one badge per scope. A job that blocks the release but not a merge says "Advisory on a PR", not a bare "Advisory".
        j.gate.forEach((x,i)=>{if(i)c2.append(' ');c2.appendChild(el('span',{class:'rd-chip '+GL[x][2]},x==='advisory'&&j.gate.includes('release')?(v?'Tham khảo trên PR':'Advisory on a PR'):GL[x][v]));});if(j.tier)c3.appendChild(chip(j.tier));
        tr.append(c1,c2,c3,el('td',{},j.runs[v]),el('td',{class:'wide'},j.what[v]),el('td',{class:'r'},j.time[v]));tb.appendChild(tr);});});}

  // E1 (review round 5): the three meanings of "gate" in one table. Row 2 is generated from ops-app/backend/config.py (gates.py
  // RELEASE_GATE), row 1 from the required-check list of the page, row 3 from gates.py RC_GATES (the rows of the Next rc tab).
  function three(){const tb=$('#gThree tbody');if(!tb)return;const v=V(),R=GD.rel,tx=(e,n)=>v?n:e;tb.replaceChildren();
    let RC={};try{RC=(JSON.parse(document.getElementById('obsHist').textContent).report||{}).required_checks||{};}catch(e){}
    const req=(RC.names||[]).map(x=>String(x).replace(/^buildkite\//,'')).sort((a,b)=>/^k3/.test(a)-/^k3/.test(b));
    const cell=(...k)=>{const td=el('td',{class:'wide'});k.filter(Boolean).forEach(x=>td.append(typeof x==='string'?el('div',{},x):x));return td;};
    const row=(id,name,sub,...c)=>{const tr=el('tr',{id}),c1=el('td');c1.append(el('b',{},name),el('small',{},sub));tr.append(c1,...c);tb.appendChild(tr);};
    const go=(h,t)=>{const a=el('a',{href:h,class:'xlink'},t);a.addEventListener('click',e=>{e.preventDefault();const p=h.slice(1).split('/');window.vizNav&&vizNav.show(p[0],p[1]);});return a;};
    const names=xs=>el('div',{class:'obsraw'},xs.join(', '));
    row('gMerge',tx('1 · Merge gate','1 · Gate merge'),'PR → dev',
      cell(tx(`${req.length} required checks:`,`${req.length} check bắt buộc:`),names(req),tx('Each one has a row in the table “Merge gate” above.','Mỗi check có một dòng trong bảng “Gate merge” ở trên.')),
      cell(tx('Every push to a PR. The two Buildkite checks build ready PRs only, and k3-multiprocess-test starts only with the label mp or full.','Mỗi lần push lên PR. Hai check Buildkite chỉ build PR ready, và k3-multiprocess-test chỉ khởi động khi có nhãn mp hoặc full.')),
      cell(tx('Blocking: GitHub does not allow the merge until all of them are green.','Chặn: GitHub không cho merge cho tới khi tất cả đều xanh.'),tx('Green is not always a real run: see the label table below.','Xanh không phải lúc nào cũng là đã chạy thật: xem bảng nhãn bên dưới.')),
      cell(tx('GitHub, branch protection of dev (required status checks).','GitHub, branch protection của dev (required status checks).')));
    if(R){const N=R.stale_days,both=R.pipelines.filter(p=>R.required.includes(p));
      row('gRelease',tx('2 · Dev gates of the release verdict','2 · Gate dev của kết luận release'),tx('what Triage and Next rc show','thứ mà Phân loại và rc tiếp theo hiển thị'),
        cell(tx(`${R.pipelines.length} dev gate pipelines:`,`${R.pipelines.length} pipeline gate dev:`),names(R.pipelines),
          both.length?tx(`${both.join(', ')} are also required merge checks; the others are not.`,`${both.join(', ')} cũng là check bắt buộc khi merge; các pipeline còn lại thì không.`):'',
          tx('The same verdict also counts publish errors and missing artifacts of the gating set, and release-blocking bugs without a fix. Gating set:','Kết luận này cũng tính lỗi publish và artifact bị thiếu thuộc nhóm có tính chặn, và bug chặn release chưa có bản sửa. Nhóm có tính chặn:'),names(R.gating_artifacts)),
        cell(tx('Builds of these pipelines on the dev branch. At every data refresh the page reads the newest finished build of each one.','Các build của những pipeline này trên nhánh dev. Mỗi lần làm mới dữ liệu, trang đọc build chạy xong mới nhất của từng pipeline.')),
        cell(tx('Newest finished build failed: a blocker, the verdict is NO-GO. It stays a blocker at any age, until a newer build passes.','Build chạy xong mới nhất bị lỗi: là blocker, kết luận là KHÔNG CẮT RC. Nó vẫn là blocker dù cũ bao lâu, cho tới khi có build mới hơn đạt.'),
          tx(`Newest finished build passed and is at most ${N} days old: green.`,`Build chạy xong mới nhất đạt và không cũ quá ${N} ngày: xanh.`),
          tx(`Passed but older than ${N} days, or no finished build: CANNOT TELL. Age only downgrades a green build; the verdict is then never GO.`,`Đạt nhưng cũ hơn ${N} ngày, hoặc chưa có build nào chạy xong: CHƯA RÕ. Tuổi chỉ hạ cấp một build xanh; khi đó kết luận không bao giờ là CẮT RC ĐƯỢC.`),
          tx('Not blocking, listed apart as known issues: platform wheels, optional images, an artifact that waits on an open decision, a blocker with a recorded known_issue or accept decision.','Không chặn, liệt kê riêng là vấn đề đã biết: wheel theo nền tảng, image tuỳ chọn, artifact đang chờ một quyết định còn mở, blocker đã có quyết định known_issue hoặc accept được ghi lại.')),
        cell(tx('On this page only: release_gate.py computes one verdict from measured data (NO-GO, CANNOT TELL, GO with open items, GO).','Chỉ trên trang này: release_gate.py tính một kết luận từ dữ liệu đo được (KHÔNG CẮT RC, CHƯA RÕ, CẮT RC ĐƯỢC · CÒN VIỆC, CẮT RC ĐƯỢC).'),
          tx('The publish workflow does not read it: a person decides the cut. A decision on a blocker is recorded with decide.py (ops-app/backend).','Workflow publish không đọc nó: người quyết định việc cắt rc. Quyết định về một blocker được ghi bằng decide.py (ops-app/backend).'),go('#obs/today',tx('Triage →','Phân loại →'))));}
    else row('gRelease',tx('2 · Dev gates of the release verdict','2 · Gate dev của kết luận release'),'',cell(tx('The pipeline list is not in this build: ops-app/backend/config.py was not found next to the page builders.','Bản build này không có danh sách pipeline: không tìm thấy ops-app/backend/config.py cạnh các script dựng trang.')),cell(''),cell(''),cell(''));
    row('gRc',tx('3 · rc gates G1–G8','3 · Gate rc G1–G8'),tx('Runbook Phase 3','Runbook Giai đoạn 3'),
      cell(...(GD.rc_gates||[]).map(g=>{const d=el('div');d.append(el('b',{},g[0]+' '),document.createTextNode(g[1+v]));return d;})),
      cell(tx('On each rc, before the stable release.','Trên mỗi rc, trước bản stable.')),
      cell(tx('A person decides at GO / NO-GO (Runbook Phase 4). The page cannot read these gates: a gate without a record shows “not recorded”.','Người quyết định ở bước GO / NO-GO (Runbook Giai đoạn 4). Trang không đọc được các gate này: gate chưa ghi sẽ hiện “chưa ghi”.')),
      cell(tx('By hand: the release manager writes the evidence link in the tracker issue.','Bằng tay: release manager ghi link bằng chứng vào issue theo dõi.'),go('#obs/coming',tx('Next rc →','rc tiếp theo →'))));
    const s=$('#gThreeSrc');if(s)s.textContent=tx(`Source: 1 = list in report_model.py · 2 = ${R?R.src:'ops-app/backend/config.py'} and release_gate.py, read when the page is built · 3 = Runbook Phase 3 as listed on Next rc. Also: the release workflow (publish.yml) needs Test and the code quality job green; those are the rows marked “Blocks release” below.`,
      `Nguồn: 1 = danh sách trong report_model.py · 2 = ${R?R.src:'ops-app/backend/config.py'} và release_gate.py, đọc lúc dựng trang · 3 = Runbook Giai đoạn 3 như liệt kê ở rc tiếp theo. Ngoài ra: workflow release (publish.yml) cần Test và job code quality xanh; đó là các dòng ghi “Chặn release” bên dưới.`);
    // E2: PR labels -> smoke / heavy (gates.py MP_LABELS, from BK_WEB_SETUP.md + upload-pipeline.sh on dev)
    const lb=$('#gLabels tbody');if(lb){lb.replaceChildren();(GD.mp_labels||[]).forEach(r=>{const tr=el('tr'),c=el('td');c.appendChild(el('b',{},r[v]));tr.append(c,el('td',{},r[2+v]),el('td',{class:'wide'},r[4+v]));lb.appendChild(tr);});}
    const ls=$('#gLabelsSrc'),C=GD.cfg||{};if(ls)ls.textContent=tx(`Source: .buildkite/k3_tests/multiprocess/BK_WEB_SETUP.md and common_scripts/upload-pipeline.sh on dev, compared ${C.at} (commit ${C.ref}). MP_FULL_ON_PR=true on the heavy pipeline makes the heavy tier run on every labelled PR. The heavy tier also runs on scheduled builds. Who may add a label is a GitHub setting this page does not read.`,
      `Nguồn: .buildkite/k3_tests/multiprocess/BK_WEB_SETUP.md và common_scripts/upload-pipeline.sh trên dev, đối chiếu ngày ${C.at} (commit ${C.ref}). Đặt MP_FULL_ON_PR=true cho pipeline nặng thì tầng nặng chạy trên mọi PR có nhãn. Tầng nặng cũng chạy ở các build theo lịch. Ai được gắn nhãn là thiết lập của GitHub mà trang này không đọc.`);}

  // WP-C (content plan 4.9): the planned tiers sit in a closed fold "Proposal (P8), not running today" under the tiers that run today
  function gloss(){const tb=$('#tierGloss');if(!tb)return;const v=V();tb.replaceChildren();const tbl=tb.closest('table');let pd=document.getElementById('tierGlossPlanF');
    if(!pd&&tbl){const t=el('table',{class:'gloss'}),th=el('thead'),w=el('div',{style:'overflow-x:auto'});th.append(el('tr'));t.append(th,el('tbody',{id:'tierGlossPlan'}));w.append(t);pd=el('details',{class:'rd-fold g-plan',id:'tierGlossPlanF'});pd.append(el('summary'),w);tbl.after(pd);}
    if(pd){pd.querySelector('summary').textContent=v?'Đề xuất (P8), hiện chưa chạy: các bậc dự kiến':'Proposal (P8), not running today: planned tiers';
      pd.querySelector('thead tr').replaceChildren(...[['Step','Bậc'],['In plain words','Nói đơn giản'],['Runs on / time','Chạy trên / thời gian'],['What it catches','Bắt được lỗi gì'],['Example','Ví dụ'],['Exists today?','Đã có chưa?']].map(x=>el('th',{},x[v])));}
    const tp=$('#tierGlossPlan');if(tp)tp.replaceChildren();
    [['applied','Applied today (a job runs it)','Đang áp dụng (có job chạy)'],['planned','Planned (P8 target, no job yet)','Kế hoạch (mục tiêu P8, chưa có job)']].forEach(([s,en,vn])=>{const tb_=s==='planned'&&tp?tp:tb;
    if(tb_===tb){const h=el('tr',{class:'grp'});h.appendChild(el('td',{colspan:'6'},v?vn:en));tb.appendChild(h);}
    GD.tiers.filter(t=>t.status===s).forEach(t=>{const tr=el('tr',{class:s}),k=el('td',{class:'k'});k.append(chip(t.id),document.createTextNode(' '+t.name));
      const ex=el('td');ex.appendChild(el('code',{},t.example));const st=el('td');st.appendChild(el('span',{class:'pill '+t.exists[0]},t.exists[1+v]));
      tr.append(k,el('td',{},t.plain[v]),el('td',{},t.hw[v]+' · '+t.cost[v]),el('td',{},t.catches[v]),ex,st);tb_.appendChild(tr);});});}

  function impactOf(aid){const cls=GD.area_class[aid]||'core';const C=GD.classes.find(c=>c.id===cls);
    const req=Object.entries(C.tiers).filter(([,x])=>x===1).map(([k])=>k),cond=Object.entries(C.tiers).filter(([,x])=>x===2).map(([k])=>k);
    const wl=[];[...req,...cond].forEach(t=>(GD.tier_workloads[t]||[]).forEach(w=>{if(!wl.includes(w))wl.push(w);}));return{cls,C,req,cond,wl};}

  function impact(){const sel=$('#impA'),out=$('#impOut');if(!sel)return;const v=V();
    if(!sel.dataset.init){sel.dataset.init=1;CD.areas.forEach(a=>sel.appendChild(el('option',{value:a.id},`${AC[a.id]} · ${a.name}`)));sel.addEventListener('change',impact);}
    const a=CD.areas.find(x=>x.id===sel.value)||CD.areas[0],I=impactOf(a.id);out.replaceChildren();
    const box=(title)=>{const b=el('div',{class:'box'});b.appendChild(el('h4',{},title));out.appendChild(b);return b;};
    const b1=box(v?'1 · Loại thay đổi':'1 · Change class');b1.append(el('code',{},I.cls),el('div',{class:'sd'},I.C.paths));
    const b2=box(v?'2 · Tầng test mục tiêu (P8)':'2 · Target tiers (P8)');const ch=el('div',{class:'chips'});I.req.forEach(t=>ch.appendChild(chip(t)));I.cond.forEach(t=>ch.appendChild(chip(t,true)));b2.appendChild(ch);
    b2.appendChild(el('div',{class:'sd'},v?'Nét đứt = kế hoạch, chưa chạy · ? = chỉ khi sub-path khớp. Hiện tại: 4 check bắt buộc + MP smoke cho mọi PR code ready.':'Dashed = planned, not running yet · ? = only when the sub-path matches. Now: the 4 required checks + MP smoke on every ready code PR.'));
    const b3=box(v?'3 · Unit test bảo vệ':'3 · Unit tests guarding it');b3.appendChild(el('div',{},`${fmt(a.passed)} ${v?'test trong':'tests in'} ${a.files} ${v?'file':'files'}`));
    if(a.notrun)b3.appendChild(el('div',{class:'sd'},`+${a.notrun} ${v?'file chỉ chạy trên GPU pod':'files only on the GPU pod'}`));
    const nv=(a.sm||{})['vLLM import']||0;if(nv)b3.appendChild(el('div',{class:'warn'},v?`⚠ ${nv}/${a.files} file import vLLM → chỉ chạy ở GHA Test, không gate merge nào bao phủ`:`⚠ ${nv}/${a.files} files import vLLM → run only on GHA Test, no merge gate covers them`));
    // E3: the counts of this box come from the frozen unit-test inventory (cpuData.snap, build_page.py): say its date next to them
    {const S=CD.snap;if(S&&S.note)b3.appendChild(el('div',{class:S.warn?'warn':'sd','data-snap':'1'},S.note[v]));}
    const l3=el('a',{href:'#cpu/explore'},v?'Mở trong Tra cứu unit test →':'Open in the unit test explorer →');l3.addEventListener('click',e=>{e.preventDefault();const q=document.getElementById('exQ');if(q)q.value='';const s=document.getElementById('exA');if(s){s.value=a.id;s.dispatchEvent(new Event('input'));}window.vizNav&&vizNav.show('cpu','explore');});b3.appendChild(l3);
    const b4=box(v?'4 · Workload E2E':'4 · E2E workloads');if(I.wl.length){const ul=el('ul');I.wl.forEach(w=>ul.appendChild(el('li',{},w)));b4.appendChild(ul);}else b4.appendChild(el('div',{class:'sd'},v?'không có (chưa cần GPU E2E)':'none (no GPU E2E needed)'));
    const l4=el('a',{href:'#gates/tiers'},v?'Bảng workload ↓':'Workload table ↓');l4.addEventListener('click',e=>{e.preventDefault();const x=document.getElementById('workloads');if(x)x.scrollIntoView({block:'start'});});b4.appendChild(l4);}

  function fmLinks(){const v=V();const dets=[...document.querySelectorAll('#fm tr.det')];dets.forEach((d,i)=>{const a=CD.areas[i];if(!a)return;const I=impactOf(a.id);
    const cell=d.querySelector('td');let ln=cell.querySelector('.impline');if(ln)ln.remove();ln=el('div',{class:'impline'});
    ln.append(el('b',{},v?'Đổi code ở đây →':'Change here →'),el('code',{},I.cls),document.createTextNode('→'));I.req.forEach(t=>ln.appendChild(chip(t)));I.cond.forEach(t=>ln.appendChild(chip(t,true)));
    if(I.wl.length)ln.appendChild(document.createTextNode('→ '+I.wl.join(', ')));
    const a2=el('a',{},v?'Xem tác động →':'Impact →');a2.addEventListener('click',ev=>{ev.stopPropagation();const s=$('#impA');if(s){s.value=a.id;impact();}window.vizNav&&vizNav.show('gates','tiers');});ln.appendChild(a2);cell.appendChild(ln);});}

  function wlm(){const tb=$('#wlm tbody');if(!tb)return;const v=V();tb.replaceChildren();const G={cpu:'series-3',gpu:'series-1',cond:'series-2'};
    GD.workloads.forEach(w=>{const tr=el('tr'),h=el('td');h.append(el('i',{class:'sw',style:`display:inline-block;margin-right:6px;background:var(--${G[w.group]})`}),document.createTextNode(w.home));
      // E5: "Runs in" comes from the dev manifest (gates.py MANIFEST, split_manifest.yaml); a row added from the manifest keeps its English text
      const RUN={smoke:['MP smoke','MP smoke','k3-multiprocess-smoke: ready PRs with the label mp or full','k3-multiprocess-smoke: PR ready có nhãn mp hoặc full'],
        heavy:['Heavy','Tầng nặng','k3-multiprocess-test heavy tier: scheduled builds, or a PR in the cases of the label table','Tầng nặng của k3-multiprocess-test: build theo lịch, hoặc PR thuộc các trường hợp trong bảng nhãn'],
        weekly:['Weekly only','Chỉ weekly','Weekly full build only: it left per-PR CI in #6143','Chỉ chạy trong Weekly full build: đã rời CI theo PR từ #6143'],
        '':['Not in the manifest','Không có trong manifest','No entry in split_manifest.yaml on dev','Không có mục nào trong split_manifest.yaml trên dev']}[w.runs||''];
      tr.append(el('td',{class:'n'},w.name),el('td',{title:RUN[2+v]},RUN[v]),el('td',{class:'r'},w.gpus),el('td',{class:'r'},w.gpumin?fmt(Math.round(w.gpumin/60)):'0'),el('td',w.auto?{class:'obsraw'}:{},w.checks[v]),el('td',{class:'only'},w.only[v]||'—'));tb.appendChild(tr);});
    {const W=GD.wl_cost||{};let n=document.getElementById('wlRunsT');if(!n){n=el('p',{class:'note',id:'wlRunsT'});const t=$('#wlm');if(t)t.after(n);}
      n.textContent=v?`“Chạy ở” lấy từ split_manifest.yaml của dev (${W.manifest_src||'?'}): MP smoke = k3-multiprocess-smoke trên PR ready có nhãn mp hoặc full · Tầng nặng = k3-multiprocess-test, chạy ở build theo lịch hoặc theo bảng nhãn ở đầu trang · Chỉ weekly = chỉ trong Weekly full build. Workload chưa có trong nghiên cứu độ phủ thì cột “Chỉ nó bắt được” để trống.`
        :`“Runs in” is read from split_manifest.yaml on dev (${W.manifest_src||'?'}): MP smoke = k3-multiprocess-smoke on ready PRs with the label mp or full · Heavy = k3-multiprocess-test, on scheduled builds or as the label table at the top says · Weekly only = in the Weekly full build only. A workload that was not in the coverage study has no entry under “Only it catches”.`;}}

  function desc(){const v=V();document.querySelectorAll('section[data-view]').forEach(sec=>{const h=sec.querySelector('h2'),hd=sec.querySelector('.head');if(!h||!hd)return;
    const m=h.textContent.match(/^(\d+)/),it=m&&GD.desc[sec.dataset.view]&&GD.desc[sec.dataset.view][m[1]];let b=hd.querySelector('.sdesc');
    if(!it){if(b)b.remove();return;}if(!b){b=el('div',{class:'sdesc'});hd.appendChild(b);}b.replaceChildren();
    // gates.py DESC: (takeaway EN, takeaway VI, data EN, data VI). The <p class="sub"> above already says what the section is.
    const p=el('div',{class:'sk'});p.append(el('b',{},v?'Điểm chính':'Key takeaway'),document.createTextNode(it[v]));b.append(p);
    if(it[2])b.appendChild(el('div',{class:'sd'},(v?'Dữ liệu: ':'Data: ')+it[2+v]));});}

  // descriptions on/off switch in the nav (remembered)
  const row=document.querySelector('.vnav .row'),all=row&&row.querySelector('label.all');
  if(row&&!document.getElementById('vDesc')){let on=false;try{on=localStorage.getItem('ciMapHelp')==='1';}catch(e){}   // round 3: help text, off by default
    const lab=el('label',{class:'all'}),cb=el('input',{type:'checkbox',id:'vDesc'});cb.checked=on;lab.append(cb,document.createTextNode('Help text'));row.insertBefore(lab,all||null);
    const ap=()=>{document.body.classList.toggle('nodesc',!cb.checked);try{localStorage.setItem('ciMapHelp',cb.checked?'1':'0');}catch(e){}};cb.addEventListener('change',ap);ap();}

  // round 2 G4: window + reconciliation chip next to the workload GPU-min values (gates.py WL_COST, read from P1 at build time)
  function wlWin(){const W=GD.wl_cost;if(!W)return;const v=V(),win=`${W.since} → ${W.last}`;
    const th=document.querySelector('#wlm thead th:nth-child(4)');if(th)th.textContent=(v?'Giờ GPU · ':'GPU-h · ')+win;
    const put=(anchor,id,txt)=>{const a=$(anchor);if(!a)return;let n=document.getElementById(id);if(!n){n=el('p',{class:'note',id});a.after(n);}n.textContent=txt;};
    const oth=W.other.length?(v?` · chưa có trong bảng: ${W.other.join(', ')}`:` · not in the chart: ${W.other.join(', ')}`):'';
    const rec=v?`Khung ${win} (P1, UTC) · ${W.n_shown} workload = ${fmt(W.shown)} phút GPU · cả ${W.n_all} workload = ${fmt(W.all)} · tổng PR của MP ${fmt(W.pr_total)} phút GPU = ${fmt(W.pr_total_h)} giờ GPU (bảng chi phí CI)${oth}`
               :`Window ${win} (P1, UTC) · ${W.n_shown} workloads = ${fmt(W.shown)} GPU-min · all ${W.n_all} workloads = ${fmt(W.all)} · MP PR total ${fmt(W.pr_total)} GPU-min = ${fmt(W.pr_total_h)} GPU-h (CI cost home)${oth}`;
    put('#wlm','wlWinT',v?`Nguồn: bản xuất chi phí CI đầu tiên · ${win} (UTC), trước khi tách bộ multiprocess · ${W.n_shown} workload = ${fmt(Math.round(W.shown/60))} giờ GPU. Đây không phải khung của tab Tiêu thụ: không cộng hai số với nhau.`
      :`Source: the first CI cost export · ${win} (UTC), before the multiprocess split · ${W.n_shown} workloads = ${fmt(Math.round(W.shown/60))} GPU-h. This is not the Usage window: do not add the two.`);put('#bars + details','wlWinB',rec);
    if(W.p8&&W.p8.gpu_min)put('#compare','wlWinC',v?`"Hôm nay" = bản chụp P8 (${W.p8.date}, ${W.p8.prs} PR, ${win}): ${fmt(W.p8.gpu_min)} phút GPU. Bản xuất P1 hiện tại: ${fmt(W.pr_total)} phút GPU cùng khung.`
      :`"Today" = P8 snapshot (${W.p8.date}, ${W.p8.prs} PRs, ${win}): ${fmt(W.p8.gpu_min)} GPU-min. Current P1 export: ${fmt(W.pr_total)} GPU-min for the same window.`);}

  const renderAll=()=>{reqLine();three();jobs();gloss();impact();fmLinks();wlm();wlWin();desc();foldPlan();};
  addEventListener('langchange',renderAll);renderAll();
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>{reqLine();three();});
})();
</script>
<!-- GATES:JS:END -->
"""


def put(page, start, end, block, anchor):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor)
    return page[:i] + block.strip() + "\n" + page[i:]


def _flex(s):
    """Regex for s that ignores whitespace between tokens (the page may be reformatted by an editor)."""
    return r"\s*".join(re.escape(t) for t in re.findall(r"\w+|[^\w\s]", s))


def sub_block(page, start_pat, end_pat, new, label):
    """Replace text from start_pat up to (not incl.) end_pat; skip if `new` already present.
    start_pat must begin a line with its exact indent, so '    const steps=[' (another block) never matches '  const steps=['.
    Never crashes on a changed page: a missing end prints a skip line and leaves the page as it is."""
    if new in page or re.search(_flex(new), page):
        return page
    m = re.search(r"(?m)^" + re.escape(start_pat.lstrip("\n")), page)
    if not m:
        print("skip (not found):", label)
        return page
    i = m.start()
    j = page.find(end_pat, i)
    if j < 0:
        e = re.compile(_flex(end_pat)).search(page, i)
        if not e:
            print("skip (end not found):", label)
            return page
        j = e.start()
    return page[:i] + new + page[j:]


def retag(page, h2_old, h2_new, view, tab):
    """Change one GPU-static section: heading number and data-view / data-tab."""
    i = page.find(h2_old)
    if i < 0:
        return page
    s = page.rfind("<section", 0, i)
    tag_end = page.index(">", s) + 1
    tag = re.sub(r'data-view="\w+" data-tab="\w+"', f'data-view="{view}" data-tab="{tab}"', page[s:tag_end])
    page = page[:s] + tag + page[tag_end:]
    return page.replace(h2_old, h2_new, 1)


def swap(page, old, new):
    """Replace a static page fragment once (whitespace-tolerant, the page is editor-formatted); no-op when already done."""
    if new in page:
        return page
    m = re.search(_flex(old), page)
    if not m:
        print("skip (not found):", old[:60])
        return page
    return page[:m.start()] + new + page[m.end():]


H2_STAIRS = "2 · Early-fail staircase: applied today vs planned"
H2_MATRIX = "4 · Change class → target tiers (P8 plan)"
# static parts of §2–§4 (they live in the page, not in a generated block)
STATIC_SWAPS = [
    ("<h2>2 · Early-fail staircase (proposed)</h2>", f"<h2>{H2_STAIRS}</h2>"),
    ('<p class="sub">A PR climbs only as high as its change class needs. Height = relative cost. <span class="badge req">required today</span> jobs are named in the tooltip.</p>',
     '<p class="sub">Test tiers by relative cost: the tiers that run today first (solid), then the planned ones (dashed, P8).</p>'),
    ('<p class="sub">Test tiers by relative cost: solid = runs today, dashed = planned (P8).</p>',
     '<p class="sub">Test tiers by relative cost: the tiers that run today first (solid), then the planned ones (dashed, P8).</p>'),
    ('<span><i class="sw" style="background:var(--series-3);display:inline-block"></i>CPU only (every code PR)</span>',
     '<span><i class="sw" style="background:var(--series-3);display:inline-block"></i>CPU</span>'),
    ('<span><i class="sw" style="background:var(--series-1);display:inline-block"></i>GPU: L1 unit pod required today; others only on path match</span>',
     '<span><i class="sw" style="background:var(--series-1);display:inline-block"></i>GPU</span>'),
    ('<span><i class="sw" style="background:var(--series-2);display:inline-block"></i>Full: label or nightly</span>',
     '<span><i class="sw" style="background:var(--series-2);display:inline-block"></i>Full: weekly or label</span><span><i class="hatch"></i>dashed = planned (P8), no job yet</span>'),
    ('<p class="sub">Lower = cheaper and earlier. A failing step stops the climb.</p>',
     '<p class="sub">What each tier is and catches: applied tiers first, then planned (P8) ones.</p>'),
    ("<h2>4 · Change class → required tiers</h2>", f"<h2>{H2_MATRIX}</h2>"),
    ('<p class="sub">Union of tiers over the classes a PR touches (P8).</p>',
     '<p class="sub">P8 target tiers per change class; hatched columns are planned tiers that do not run today.</p>'),
    ('<div class="legend"><span><i class="dot"></i>required</span><span><i class="ring"></i>only when the matching sub-path changes</span></div>',
     '<div class="legend"><span><i class="dot"></i>target: required</span><span><i class="ring"></i>only when the matching sub-path changes</span><span><i class="hatch"></i>planned tier, not running today</span></div>'),
    # mindmap (E2E view → 8): dev CI on 2026-11-27
    ("'One function or class alone, fake inputs. GHA test.yml py3.10–3.14, not required'",
     "'One function or class alone, fake inputs. GHA test.yml py3.11–3.14 (drafts: 3.12), not required'"),
    ("'Required: Buildkite cpu_e2e_validation (in k3-multiprocess-test), ~3.6 min. Same script in GHA cpu_device.yml (advisory)'",
     "'Buildkite cpu_e2e_validation in MP smoke (k3-multiprocess-smoke, every ready PR), ~3.6 min. Same script in GHA cpu_device.yml, 6 legs (advisory)'"),
]

STEPS_JS = """      const steps = GD.tiers.filter(t => t.h).sort((a, b) => ((a.status === 'planned') - (b.status === 'planned')) || a.h - b.h).map(t => ({ id: t.id, name: t.name, hw: t.hw[0], cost: t.cost[0], h: t.h, c: CCOL[t.color], p: t.status === 'planned', d: (t.status === 'planned' ? 'Planned (P8), no job today. ' : 'Today: ' + t.job + '. ') + t.catches[0] }));
      const st = $('#stairs'), ax = $('#stairsAxis');
      steps.forEach(s => {
        const col = el('div', { class: 'stepcol' + (s.p ? ' planned' : '') });
        const lab = el('div', { class: 'steplab' }); lab.appendChild(el('b', {}, s.name)); lab.appendChild(document.createTextNode(s.hw + ' · ' + s.cost)); if (s.p) { lab.appendChild(document.createElement('br')); lab.appendChild(el('span', { class: 'planpill' }, 'planned')); }
        const d = el('div', { class: 'step', style: `height:${s.h * 0.62}%;--c:var(--${s.c});background:var(--${s.c})`, 'aria-label': s.name + ', ' + s.hw + ', ' + s.cost + (s.p ? ', planned' : '') });
        bindTip(d, s.name + ' · ' + s.hw, s.cost, s.d, `var(--${s.c})`);
        col.appendChild(lab); col.appendChild(d); st.appendChild(col);
        ax.appendChild(el('div', {}, s.id));
      });
"""

MATRIX_JS = """      // P8 columns only (MP smoke is a today-only tier); 1 = required, 2 = conditional (gates.py CLASSES); hatched = planned tier
      const TT = GD.tiers.filter(t => t.p8 !== false), tiers = TT.map(t => t.short);
      const rows = GD.classes.map(c => [c.id, c.paths, c.prs, c.gpumin, TT.map(t => c.tiers[t.id] || 0)]);
      const m = $('#matrix');
      const thead = el('thead'), hr = el('tr');
      hr.appendChild(el('th', {}, 'Change class'));
      hr.appendChild(el('th', {}, 'PRs / 100'));
      TT.forEach(t => hr.appendChild(el('th', t.status === 'planned' ? { class: 'plan', title: 'planned (P8), not running today' } : {}, t.short)));
      hr.appendChild(el('th', {}, 'MP GPU-min / build'));
      thead.appendChild(hr); m.appendChild(thead);
      const tb = el('tbody');
      rows.forEach(r => {
        const tr = el('tr');
        const c = el('td', { class: 'cls' }, r[0]); c.appendChild(el('small', {}, r[1])); tr.appendChild(c);
        tr.appendChild(el('td', { class: 'num' }, String(r[2])));
        r[4].forEach((v, i) => { const pl = TT[i].status === 'planned', td = el('td', pl ? { class: 'plan' } : {}); if (v) { const s = el('i', { class: v === 1 ? 'dot' : 'ring', 'aria-label': (v === 1 ? 'required' : 'conditional') + (pl ? ', planned' : '') }); bindTip(s, r[0] + ' → ' + tiers[i], (v === 1 ? 'required' : 'only on matching sub-path') + (pl ? ' · planned tier' : ''), null, 'var(--series-1)'); td.appendChild(s); } tr.appendChild(td); });
        tr.appendChild(el('td', { class: 'num' }, r[3]));
        tb.appendChild(tr);
      });"""


def take_section(page, h2):
    """Cut the <section> that contains h2 out of the page; return (page, section_html)."""
    i = page.find(h2)
    if i < 0:
        return page, ""
    st = page.rfind("<section", 0, i)
    en = page.index("</section>", i) + len("</section>")
    return page[:st] + page[en:], page[st:en]


def take_block(page, start, end):
    i = page.find(start)
    if i < 0:
        return page, ""
    j = page.index(end, i) + len(end)
    return page[:i] + page[j:], page[i:j]


def move_sections(page, block):
    """Reading order: Gates 1 → 2..4 (static tier sections) → 5 impact; E2E 2 → 3 matrix → 4 CPU E2E."""
    page, _ = take_block(page, "<!-- GATES:IMPACT:START -->", "<!-- GATES:IMPACT:END -->")
    page, _ = take_block(page, "<!-- GATES:WLM:START -->", "<!-- GATES:WLM:END -->")
    moved = []
    for h2 in (H2_STAIRS + "</h2>", "3 · What L0 … Full mean</h2>", H2_MATRIX + "</h2>"):
        page, sec = take_section(page, h2)
        moved.append(sec)
    # build_page re-inserts this section inside the CPU block on every run: take ALL copies, keep one
    cpue2e = ""
    while True:
        page, sec = take_section(page, "4 · CPU E2E: one script, two runners</h2>")
        if not sec:
            break
        cpue2e = cpue2e or sec
    i = page.index("<!-- GATES:HTML:END -->") + len("<!-- GATES:HTML:END -->")
    # content plan 4.9 (2026-11-29): one page. Merge gate -> change picker -> tiers (running today first) -> workloads.
    # ("Which unit tests run where", #runners, comes from the CPU block, section9_html.py.) The CPU E2E card is no longer emitted.
    page = page[:i] + "\n" + IMPACT_HTML.strip() + "\n" + "\n".join(m for m in moved if m) + page[i:]
    k = page.find('id="runners"')   # the workload table follows "Which unit tests run where" (CPU block, section9_html.py)
    j = page.index("</section>", k) + len("</section>") if k >= 0 else page.index(IMPACT_HTML.strip()) + len(IMPACT_HTML.strip())
    page = page[:j] + "\n" + WLM_HTML.strip() + page[j:]
    # GPU overview (layers, time split), GPU cost bars, PR GPU-min, findings by layer and the mindmap are retired: their numbers have
    # one home (Usage), their findings are backlog rows. They are static page HTML with scripts that draw into them, so they are
    # kept in the file but tagged to a tab no view shows.
    for h2 in ("1 · The 8 layers a PR crosses</h2>", "2 · Where one PR build's GPU time goes today</h2>", "5 · GPU cost per MP workload, and where it moves</h2>",
               "6 · PR GPU-min in 30 days</h2>", "7 · Findings by layer</h2>", "8 · Mindmap: PR → tier → test → check → function</h2>"):
        page = retag(page, h2, h2, "gpu", "retired")
    page = page.replace('<div class="tiles" data-view="gpu" data-tab="overview">', '<div class="tiles" data-view="gpu" data-tab="retired">', 1)
    return page


def main():
    page = open(PAGE, encoding="utf-8").read()
    data = dict(jobs=JOBS, tiers=TIERS, classes=CLASSES, tier_workloads=TIER_WORKLOADS, area_class=AREA_CLASS,
                rel=RELEASE_GATE, rc_gates=RC_GATES, mp_labels=MP_LABELS, cfg=dict(at=CFG_AT, ref=CFG_REF),
                workloads=WORKLOADS, wl_cost=WL_COST, desc={v: {str(k): x for k, x in d.items()} for v, d in DESC.items()})
    dj = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    data_block = f'<!-- GATES:DATA:START -->\n<script id="gatesData" type="application/json">{dj}</script>\n<!-- GATES:DATA:END -->'
    page = put(page, "<!-- GATES:DATA:START -->", "<!-- GATES:DATA:END -->", data_block, "<!-- NAV:HTML:END -->")
    page = put(page, "<!-- GATES:HTML:START -->", "<!-- GATES:HTML:END -->", GATES_HTML, "<!-- CPU-TESTS:START -->")
    page = put(page, "/* GATES:CSS:START */", "/* GATES:CSS:END */", CSS, "@media (max-width:980px)")
    page = put(page, "<!-- GATES:JS:START -->", "<!-- GATES:JS:END -->", JS, "<!-- NAV:JS:START -->")

    # --- move the shared tier sections from the E2E view into the Gates view (and renumber) ---
    page = retag(page, "<h2>3 · Early-fail staircase (proposed)</h2>", "<h2>2 · Early-fail staircase (proposed)</h2>", "gates", "tiers")
    page = retag(page, "<h2>4 · What L0 … Full mean</h2>", "<h2>3 · What L0 … Full mean</h2>", "gates", "tiers")
    page = retag(page, "<h2>5 · Change class → required tiers</h2>", "<h2>4 · Change class → required tiers</h2>", "gates", "tiers")
    # E2E view renumber (3 = workload matrix, 4 = CPU E2E come from generated blocks)
    page = retag(page, "<h2>6 · GPU cost per MP workload, and where it moves</h2>", "<h2>5 · GPU cost per MP workload, and where it moves</h2>", "gpu", "cost")
    page = retag(page, "<h2>7 · PR GPU-min in 30 days</h2>", "<h2>6 · PR GPU-min in 30 days</h2>", "gpu", "cost")
    page = retag(page, "<h2>8 · Findings by layer</h2>", "<h2>7 · Findings by layer</h2>", "gpu", "findings")
    page = retag(page, "<h2>9 · Mindmap: PR → tier → test → check → function</h2>", "<h2>8 · Mindmap: PR → tier → test → check → function</h2>", "gpu", "explore")

    # tier glossary body -> rendered from gates.py
    # stay inside the gloss table: never let the pattern run past its own </thead> / </tbody>
    page = re.sub(r'(<table class="gloss">\s*<thead>(?:(?!</thead>).)*</thead>)\s*<tbody(?: id="tierGloss")?>(?:(?!</tbody>).)*</tbody>',
                  r'\1<tbody id="tierGloss"></tbody>', page, count=1, flags=re.S)
    # E2E findings table -> cards
    page = re.sub(r'<table class="find">.*?</table>', '<div class="ffg" id="gfind"></div>', page, count=1, flags=re.S)

    # --- old hard-coded arrays -> gates.py ---
    # staircase (§2) + matrix (§4): applied tiers solid, planned (P8) tiers dashed / hatched (gates.py TIERS status)
    page = sub_block(page, "      const steps = GD.tiers", "\n      // 4. matrix", STEPS_JS, "steps")
    page = sub_block(page, "      const tiers = GD.tiers.map(t => t.short);", "\n      m.appendChild(tb);", MATRIX_JS, "matrix")
    for old, new in STATIC_SWAPS:
        page = swap(page, old, new)
    page = sub_block(page, "  const W=[", "\n  const max=Math.max(...W.map",
                     "  const W=GD.workloads.filter(w=>w.gpumin>0).map(w=>[w.name,w.gpumin,w.group,w.home]);", "workloads")
    page = sub_block(page, "  const fb=$('#find');", "\n})();",
                     "  const fb=$('#gfind');const TB={security:'req',regression:'req',bug:'req',flake:'part','quick fix':'fix'};\n"
                     "  F.forEach(f=>{const crit=['security','regression','bug'].includes(f[3]);const c=el('div',{class:'ffc',tabindex:'0'});\n"
                     "    c.append(el('span',{class:'badge '+(TB[f[3]]||'new')},(crit?'⚠ ':'')+f[3]),el('span',{class:'tag',style:'margin-left:6px'},f[0]),el('div',{class:'t'},f[1]),el('div',{class:'a'},f[2]));\n"
                     "    const s=el('div',{class:'sd'});s.append(el('b',{},'Source'),document.createTextNode(' '),el('span',{},f[4]));c.appendChild(s);fb.appendChild(c);});",
                     "findings")
    page = sub_block(page, "  const classes=[", "\n  const tierOrder",
                     "  const classes=JSON.parse(document.getElementById('gatesData').textContent).classes.map(c=>[c.id,c.paths,Object.entries(c.tiers).map(([k,x])=>k+(x===2?'?':''))]);",
                     "mindmap classes")
    page = move_sections(page, None)
    page = re.sub(r"\n{3,}", "\n\n", page)  # cut/paste leaves blank lines; keep the file stable across rebuilds
    open(PAGE, "w", encoding="utf-8").write(page)
    views = re.findall(r'data-view="(\w+)" data-tab="(\w+)"', page)
    print("gates: views", {v: sum(1 for x in views if x[0] == v) for v in ("gates", "cpu", "gpu")})


if __name__ == "__main__":
    main()
