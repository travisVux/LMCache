"""Acceptance test of the PR Inspector (build_pr_inspector.py) in headless Chrome.

Checks, for PR #6572 (merged) and one open PR with patches (and any PR given on the command line):
  - ONE tab row with 4 tabs (Impact / Validation / Risk / Spec, REDESIGN_SPEC.md 5.3); each tab opens and renders:
    Impact = map (modules -> areas -> features -> gates) + changed code; Validation = one CI gate table (+ merge verdict)
    + tests + failures -> cause; Risk = 5 lenses, each with findings and a reviewer checklist; Spec = RFC / FRS panel
  - every lens finding has evidence (a link / code ref / button) or an explicit "unknown"
  - old deep links land on the right tab: #e/pr/N, /v1../v5 (Risk lens), /back (Validation), /docs (Spec), the tab names,
    piOpen(k,{view:5}) (PR map entry), and #pr:N on page load; arrow keys move between tabs; Escape closes
  - backward: PR -> builds / signatures / regressions, and a bug signature and a dev regression open their suspects
  - entry points: a PR link in Today, the 6A "Inspect" button (opens view 5), a feature chip in a PR row (focus)
  - no console error; VI mode leaves no English sentence in the drawer (same rule as verify_page.py)
  - phone: the drawer at a real 390 px width (iframe, as check_mobile.py) has no horizontal overflow, light and dark
  - round 6 (PRs #6928 #6424 #6417 #7182 #6432 when the data has them): the 3-step trail at the top of Impact; step 2 lands on
    the feature -> E2E trace table, whose rows equal pr_trace.trace_rows() and each carry a result chip of the vocabulary;
    step 3 opens Next rc > Critical path with a chip back to the PR; the related-PR table (at most 5 rows, chip + evidence,
    weak matches folded); no xlsx gate row in the CI gate table; #e/pr/N/trace; VI

  python -I -X utf8 check_inspector.py [PR ...] [--shot DIR]
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
HERE = Path(__file__).resolve().parent
PAGE = HERE.parents[1] / "06_PR_TO_CI_VISUAL.html"

PROBE = r"""<script>(async()=>{const wait=ms=>new Promise(r=>setTimeout(r,ms));await wait(1800);
const R={err:window.__err,prs:{},entry:{}},dr=document.getElementById('piDrawer');R.entry.entStart={ok:true,ent:document.getElementById('entDrawer').classList.contains('on')};
const SKIP='code,pre,script,style,.obsraw,.pi-why';
const english=()=>{const left=[];const w=document.createTreeWalker(dr,NodeFilter.SHOW_TEXT);let n;
  while(n=w.nextNode()){const t=n.nodeValue.trim(),p=n.parentElement;if(!t||!p||p.closest(SKIP))continue;
    const hits=(t.match(/(?<![\p{L}\-_])(the|is|are|and|of|to|on|when|only|with|for|runs|files|passed|show|see|per|not|in|a)(?![\p{L}\-_])/giu)||[]).length;if(hits>=2)left.push(t.slice(0,90));}return left;};
const viewStats=()=>{const v=dr.querySelector('.pi-view');if(!v)return null;const lis=[...v.querySelectorAll('.pi-items>li')];
  return {view:v.dataset.piView,items:lis.length,noEvidence:lis.filter(li=>!li.querySelector('a,code,button,.pi-unk')&&!(li.children.length===1&&li.firstElementChild.matches('.pi-why')&&!li.firstChild.nodeValue)).map(li=>li.textContent.slice(0,80)),   // a lone .pi-why line states the limits of a comparison (round 5, C5): a note, not a finding
    unknown:v.querySelectorAll('.pi-unk').length,check:v.querySelectorAll('.pi-check li').length,gates:v.querySelectorAll('.pi-gtnote').length};};
const vis=id=>{const p=dr.querySelector('#piP-'+id);return !!p&&!p.hidden;};
const tabClick=async id=>{const b=dr.querySelector('.pi-tabs [data-pi-tab="'+id+'"]');if(b){b.click();await wait(20);}return vis(id);};
for(const n of %s){const o={};piOpen('pr:'+n);await wait(50);o.open=dr.classList.contains('on');o.focusIn=dr.contains(document.activeElement);o.hash=location.hash;o.flow=dr.querySelectorAll('#piFlow .pi-col').length;
  o.tabs=dr.querySelectorAll('.pi-tabs [role="tab"]').length;o.lensBtns=dr.querySelectorAll('[data-pi-v]').length;o.oldRows=dr.querySelectorAll('[data-pi-dir],.pi-seg.pi-tabs').length;o.T={};
  o.T.impact={shown:await tabClick('impact'),map:!!dr.querySelector('#piP-impact #piFlow'),changed:dr.querySelectorAll('#piP-impact .pi-items>li').length,classic:!dr.querySelector('#piP-impact [data-pi-map]')};   // WP-B: the "Classic PR map" link was removed
  o.T.validation={shown:await tabClick('validation'),gates:dr.querySelectorAll('#piP-validation .pi-checks tbody tr').length,verdict:!!dr.querySelector('#piP-validation [data-ux="merge-verdict"]'),
    tests:dr.querySelectorAll('#piP-validation [data-pi-sec="tests"] .pi-items>li').length,fail:dr.querySelectorAll('#piP-validation [data-pi-sec="failures"] .pi-items>li').length,
    reqOnce:dr.querySelectorAll('#piP-impact .pi-flow [data-st]').length};
  o.T.risk={shown:await tabClick('risk'),lens:!!dr.querySelector('#piP-risk .pi-view')};
  o.T.spec={shown:await tabClick('spec'),kb:!!dr.querySelector('#piP-spec .pi-kb')};
  o.standing=(dr.querySelector('[data-pi-slot="standing"]')||{}).textContent||'';o.views={};
  for(let i=1;i<=5;i++){dr.querySelector(`[data-pi-v="${i}"]`).click();await wait(20);o.views[i]=Object.assign(viewStats(),{risk:vis('risk')});}
  await tabClick('validation');o.back=dr.querySelectorAll('#piP-validation .pi-items>li').length;o.backStart=dr.querySelectorAll('.pi-start [data-pi]').length;
  {const b=dr.querySelector('.pi-tabs [data-pi-tab="validation"]');b.focus();b.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true,cancelable:true}));await wait(20);o.arrow=vis('risk')&&document.activeElement===dr.querySelector('.pi-tabs [data-pi-tab="risk"]');}
  I18N.setLang('vi');await wait(30);o.viBack=english();o.vi=[];
  for(let i=1;i<=5;i++){dr.querySelector(`[data-pi-v="${i}"]`).click();await wait(15);o.vi.push(...english());}
  I18N.setLang('en');await wait(30);
  {const x=dr.querySelector('[data-pi-close]');x.focus();o.focusX=document.activeElement===x;}document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));await wait(30);o.esc=!dr.classList.contains('on');piClose();
  // old deep links -> tab (+ lens)
  o.alias={};const A={'':null,'/v1':'risk:1','/v3':'risk:3','/v5':'risk:5','/back':'validation','/docs':'spec','/impact':'impact','/validation':'validation','/risk':'risk:*','/spec':'spec'};   // round 3: /risk opens the lens that caused the flag (any lens)
  for(const [sfx,want] of Object.entries(A)){location.hash='#e/pr/'+n+sfx;await wait(60);const st=PI.state();const got=dr.classList.contains('on')?(st.tab==='risk'?'risk:'+st.view:st.tab):'closed';
    o.alias[sfx||'(none)']={got,ok:want?(want.endsWith('*')?got.startsWith(want.slice(0,-1)):got===want):/^(impact|validation)$/.test(got),panel:vis(st.tab)};piClose();await wait(20);}
  piOpen('pr:'+n,{view:5});await wait(30);o.alias['{view:5}']={got:PI.state().tab+':'+PI.state().view,ok:PI.state().tab==='risk'&&PI.state().view===5&&(dr.querySelector('.pi-view')||{dataset:{}}).dataset.piView==='5'};piClose();
  R.prs[n]=o;}
{const b=Object.keys(PI.data.bugs).find(s=>(PI.data.bugs[s].b||[]).some(k=>(PI.data.builds[k]||{}).pr&&PI.data.builds[k].pr.length));
 R.bug={sig:b,opened:piOpen('bug:'+b),items:dr.querySelectorAll('.pi-items>li').length,suspects:dr.querySelectorAll('.pi-items>li .pi-pr').length};piClose();}
R.reg={n:PI.data.reg.length,opened:PI.data.reg.length?piOpen('reg:0'):false,items:dr.querySelectorAll('.pi-items>li').length};piClose();
vizNav.show('obs','today',false);await wait(50);{let a=document.querySelector('section[data-view="obs"][data-tab="today"] [data-ent^="pr:"]');
 if(!a){vizNav.show('obs','overlap',false);await wait(50);a=document.querySelector('#uxRebase [data-pi^="pr:"]');}   // WP-B: PR rows left the Triage inbox for Changes
 if(a){a.click();await wait(30);R.entry.todayPr={ent:document.getElementById('entDrawer').classList.contains('on'),ok:dr.classList.contains('on'),title:(dr.querySelector('#piTitle')||{}).textContent||''};piClose();}else R.entry.todayPr={ok:null};}
vizNav.show('obs','overlap',false);await wait(50);{const b=document.querySelector('section[data-ops="overlap"] [data-pi][data-pi-view="5"]');
 if(b){b.click();await wait(30);R.entry.sixA={ent:document.getElementById('entDrawer').classList.contains('on'),ok:dr.classList.contains('on'),view:(dr.querySelector('.pi-view')||{dataset:{}}).dataset.piView};piClose();}else R.entry.sixA={ok:null};}
{const rows=[...document.querySelectorAll('section[data-view] tr,section[data-view] li')].filter(r=>!r.closest('#piDrawer,#relVerdict')&&r.querySelector('[data-ent^="feature:"]')&&new Set([...r.querySelectorAll('[data-ent^="pr:"]')].map(x=>x.dataset.ent)).size===1);
 if(rows.length){const f=rows[0].querySelector('[data-ent^="feature:"]');const sec=f.closest('section[data-view]');vizNav.show(sec.dataset.view,sec.dataset.tab,false);await wait(30);f.click();await wait(30);
   R.entry.prFeature={ent:document.getElementById('entDrawer').classList.contains('on'),ok:dr.classList.contains('on'),focus:dr.querySelectorAll('.pi-items>li.focus,.pi-chip.focus').length,areas:dr.querySelectorAll('[data-pn^="a:"]').length,feature:f.dataset.ent};piClose();}else R.entry.prFeature={ok:null,rows:0};}
R.entry.noCardBefore={ok:!document.getElementById('entDrawer').classList.contains('on')};if(window.closeEntity)closeEntity();
location.hash='#e/pr/%s';await wait(80);R.entry.route={ok:dr.classList.contains('on')&&!document.getElementById('entDrawer').classList.contains('on'),pi:dr.classList.contains('on'),ent:document.getElementById('entDrawer').classList.contains('on'),hash:location.hash};piClose();
{const S=PI.data.seq,ks=Object.keys(S);const sp=%s||ks.find(k=>PI.data.prs[k].st==='open')||ks.sort((a,b)=>S[b][0].n_chg-S[a][0].n_chg)[0];
 const B={pr:sp,n:ks.length};piOpen('pr:'+sp);await wait(80);
 B.animDefault=dr.querySelectorAll('.pi-chip.hot').length>0;B.links=dr.querySelectorAll('.pi-links path').length;
 B.seq=dr.querySelectorAll('.pi-seq').length;B.msgs=dr.querySelectorAll('.pi-seq .pi-msg').length;B.chg=dr.querySelectorAll('.pi-seq .pi-msg.chg').length;
 const m=dr.querySelector('.pi-seq .pi-msg.chg')||dr.querySelector('.pi-seq .pi-msg');
 if(m){m.dispatchEvent(new MouseEvent('click',{bubbles:true}));await wait(20);const det=dr.querySelector('.pi-seqdet:not([hidden])');B.detail=det?{dt:det.querySelectorAll('dt').length,link:!!det.querySelector('a[href*="#L"]'),text:det.textContent.slice(0,200)}:null;}
 // 2026-11-29 (owner): the map plays once by itself when it is on screen, then rests; no play / pause / replay button
 await wait(2700);{const st=PISEQ.state(),ps=[...dr.querySelectorAll('.pi-links path')];
   B.auto={played:st.played,done:st.done,buttons:dr.querySelectorAll('[data-pa]').length,hot:dr.querySelectorAll('.pi-chip.hot').length,
     len:ps.length>0&&ps.every(p=>!!p.style.getPropertyValue('--len')),hint:((dr.querySelector('[data-pa-step]')||{}).textContent||'').length>0};}
 const c=dr.querySelector('#piFlow [data-pn^="a:"]');if(c){c.click();await wait(20);B.select={hot:dr.querySelectorAll('#piFlow .pi-chip.hot').length,dim:dr.querySelectorAll('#piFlow .pi-chip.dim').length,edges:dr.querySelectorAll('.pi-links path.hot').length};c.click();}
 I18N.setLang('vi');await wait(40);B.vi=english();I18N.setLang('en');await wait(20);piClose();
 const jp=Object.keys(PI.data.prs).find(n=>PISEQ.journeySeqs(PI.model(n)).length);B.journey={pr:jp};
 if(jp){piOpen('pr:'+jp);await wait(60);const sq=[...dr.querySelectorAll('.pi-seq')].find(x=>/journey/i.test(x.textContent));B.journey.msgs=sq?sq.querySelectorAll('.pi-msg').length:0;
   const mm=sq&&(sq.querySelector('.pi-msg.chg')||sq.querySelector('.pi-msg'));if(mm){mm.dispatchEvent(new MouseEvent('click',{bubbles:true}));await wait(20);const dd=sq.querySelector('.pi-seqdet:not([hidden])');B.journey.detail=dd?dd.textContent.slice(0,200):null;}piClose();}
 R.seqB=B;}
R.err=window.__err;const x=document.createElement('script');x.type='application/json';x.id='Rout';x.textContent=JSON.stringify(R);document.body.appendChild(x);})();</script>"""

HASH_PROBE = r"""<script>setTimeout(()=>{const d=document.getElementById('piDrawer');const x=document.createElement('script');x.type='application/json';x.id='Rout';
x.textContent=JSON.stringify({open:!!(d&&d.classList.contains('on')),hash:location.hash,tab:window.PI&&PI.state().tab,title:((d&&d.querySelector('#piTitle'))||{}).textContent||''});document.body.appendChild(x);},4000);</script>"""

FRAME = r"""<html><body style="margin:0;background:#888"><iframe id="f" src="{src}" style="width:390px;height:1600px;border:0;background:#fff"></iframe><pre id="R"></pre>
<script>document.getElementById('f').onload=()=>setTimeout(()=>{{const w=document.getElementById('f').contentWindow,d=w.document;w.piOpen('pr:{pr}');
setTimeout(()=>{{const out={{}};for(const v of ['1','2','3','4','5','impact','validation','spec']){{const b=d.querySelector(/^\d$/.test(v)?'[data-pi-v="'+v+'"]':'.pi-tabs [data-pi-tab="'+v+'"]');if(b)b.click();
const dr=d.getElementById('piDrawer'),DR=dr.getBoundingClientRect(),CW=d.documentElement.clientWidth,W=DR.right,o=[];if(DR.left<-1||DR.right>CW+1)o.push('drawer '+Math.round(DR.left)+'..'+Math.round(DR.right)+' of '+CW);dr.querySelectorAll('*').forEach(e=>{{const r=e.getBoundingClientRect();
if(r.width&&r.right>W+1&&!e.closest('.pi-body')?.scrollLeft){{const pr=e.parentElement.getBoundingClientRect();if(pr.right<=W+1)o.push(e.tagName.toLowerCase()+'.'+String(e.className).slice(0,30)+' +'+Math.round(r.right-W));}}}});
out[v]=o.slice(0,5);}}const l=d.querySelector('.pi-seqlist'),g=d.querySelector('.pi-seqsvg');out.seq=l?w.getComputedStyle(l).display+'/'+w.getComputedStyle(g).display:'-';
document.getElementById('R').textContent=JSON.stringify(out);}},400);}},2500);</script></body></html>"""

# Round 6 (PR flow): the 3-step trail, the feature -> E2E trace table, the related-PR table. One more page run.
PROBE6 = r"""<script>(async()=>{const wait=ms=>new Promise(r=>setTimeout(r,ms));await wait(1800);
const R={prs:{}},dr=document.getElementById('piDrawer'),SKIP='code,pre,script,style,.obsraw,.pi-why';
const english=()=>{const left=[];const w=document.createTreeWalker(dr,NodeFilter.SHOW_TEXT);let n;
  while(n=w.nextNode()){const t=n.nodeValue.trim(),p=n.parentElement;if(!t||!p||p.closest(SKIP)||p.closest('[hidden]'))continue;
    const hits=(t.match(/(?<![\p{L}\-_])(the|is|are|and|of|to|on|when|only|with|for|runs|files|passed|show|see|per|not|in|a)(?![\p{L}\-_])/giu)||[]).length;if(hits>=2)left.push(t.slice(0,90));}return left;};
const VOC=['pass','flaky','fail','cancel','run','skip','old','none','nodata','nomap'];
for(const n of %s){const o={};piOpen('pr:'+n,{tab:'impact'});await wait(60);
  const steps=[...dr.querySelectorAll('#piTrail .pi-step')];o.steps=steps.length;o.first=dr.querySelector('#piP-impact').firstElementChild.id==='piTrail';
  o.answers=steps.map(b=>(b.querySelector('.a')||{}).textContent||'');o.questions=steps.map(b=>(b.querySelector('.q')||{}).textContent||'');
  o.trailH=Math.round(dr.querySelector('#piTrail').getBoundingClientRect().height);o.cut=(dr.querySelector('[data-pi-cut]')||{}).textContent||'';
  steps[1].click();await wait(40);const tr=dr.querySelector('#piTrace'),b=dr.querySelector('#piBody').getBoundingClientRect(),tb=tr&&tr.getBoundingClientRect();
  o.step2={tab:PI.state().tab,trace:!!tr,inView:!!tb&&tb.top>=b.top-2&&tb.top<b.bottom};
  dr.querySelectorAll('#piTrace details').forEach(d=>d.open=true);
  const rows=[...dr.querySelectorAll('#piTrace tbody tr')];
  o.rows=rows.map(t=>[(t.querySelector('.rd-tag')||{}).textContent||null,t.dataset.w||null,t.dataset.trRow,(t.querySelector('[data-tr]')||{dataset:{}}).dataset.tr||null,t.cells[3].textContent.trim()]);
  o.badChip=rows.filter(t=>{const c=t.querySelector('td:last-child [data-tr]');return !c||!VOC.includes(c.dataset.tr)||!c.textContent.trim();}).length;
  o.blank=rows.filter(t=>[...t.cells].some(c=>!c.textContent.trim())).length;
  o.mainRows=dr.querySelectorAll('#piTrace [data-pi-trace="main"] tbody tr').length;o.scope=(dr.querySelector('#piTrace [data-tr-scope]')||{dataset:{}}).dataset.trScope;
  o.draft=!!dr.querySelector('#piTrace h4 .pi-draft');o.folds=dr.querySelectorAll('#piTrace details').length;
  o.gateRows=dr.querySelectorAll('#piP-validation .pi-checks tbody tr').length;o.xlsxGate=[...dr.querySelectorAll('#piP-validation .pi-checks tbody tr')].filter(t=>/gate named in the feature matrix/.test(t.textContent)).length;
  piOpen('pr:'+n,{view:2});await wait(40);const rel=[...dr.querySelectorAll('#piLens2 [data-pi-rel="main"] tbody tr')];
  o.rel=rel.map(t=>[+t.dataset.relPr,[...t.querySelectorAll('[data-rel]')].map(c=>c.dataset.rel).join('+'),t.cells[2].textContent.trim().length]);
  o.relFoldClosed=[...dr.querySelectorAll('#piLens2 details')].every(d=>!d.open);o.oldList=/Other open PRs in the same code area/.test(dr.querySelector('#piLens2').textContent);
  dr.querySelectorAll('#piLens2 details').forEach(d=>d.open=true);o.weak=[...dr.querySelectorAll('#piLens2 [data-rel-weak] [data-pi]')].map(a=>+a.dataset.pi.slice(3));
  o.foldRel=[...dr.querySelectorAll('#piLens2 [data-pi-fold="related"] tbody tr')].map(t=>+t.dataset.relPr);
  I18N.setLang('vi');await wait(40);dr.querySelectorAll('details').forEach(d=>d.open=true);o.vi=english();
  PI.tab('impact');await wait(20);o.vi.push(...english());PI.tab('validation');await wait(20);dr.querySelectorAll('details').forEach(d=>d.open=true);o.vi.push(...english());
  o.viTrail=[...dr.querySelectorAll('#piTrail .q')].map(x=>x.textContent);I18N.setLang('en');await wait(40);piClose();
  location.hash='#e/pr/'+n+'/trace';await wait(80);o.deep={open:dr.classList.contains('on'),tab:PI.state().tab,trace:!!dr.querySelector('#piTrace')};piClose();await wait(20);
  piOpen('pr:'+n,{tab:'impact'});await wait(40);dr.querySelector('#piTrail [data-pi-step="cp"]').click();await wait(400);
  {const s=document.querySelector('section[data-ops="nr-cp"]'),f=document.getElementById('nrFrom'),b=s&&s.getBoundingClientRect();
   o.cp={hash:location.hash,closed:!dr.classList.contains('on'),from:f?f.textContent.replace(/\s+/g,' ').trim():null,vis:!!b&&b.height>0&&!s.classList.contains('nr-evoff')&&!s.closest('.vhide'),inView:!!b&&b.top<innerHeight&&b.bottom>0,
     lit:document.querySelectorAll('section[data-ops="nr-cp"] .nr-node.ch').length,want:PI.features(PI.model(n))};
   const bk=f&&f.querySelector('[data-pi]');if(bk){bk.click();await wait(60);o.cp.back=dr.classList.contains('on')&&PI.state().key==='pr:'+n;piClose();}
   const cl=document.querySelector('#nrFrom [data-cpclear]');if(cl){cl.click();await wait(30);o.cp.cleared=!document.getElementById('nrFrom');}}
  R.prs[n]=o;}
R.err=window.__err;const x=document.createElement('script');x.type='application/json';x.id='Rout6';x.textContent=JSON.stringify(R);document.body.appendChild(x);})();</script>"""


def round6(src, D, tmp, bad):
    """The trail, the trace table and the related-PR table on the owner's PRs (when the data has them)."""
    sys.path.insert(0, str(HERE))
    import pr_trace as PT
    want = [n for n in ("6928", "6424", "6417", "7182", "6432") if n in D["prs"]]
    if not want or "fe" not in D:
        print("round 6: no trace data in the page"); bad.append("round 6 data"); return
    page = src.replace("<head>", '<head><script>try{localStorage.setItem("obsOnOpen","false");localStorage.setItem("ciMapLang","en")}catch(e){}'
                       'window.__err=[];addEventListener("error",e=>__err.push(e.message));</script>', 1)
    i = page.rindex("</body>")
    f = tmp / "probe6.html"
    f.write_text(page[:i] + PROBE6 % json.dumps(want) + page[i:], encoding="utf-8")
    dom = chrome(["--force-prefers-reduced-motion", "--window-size=1400,1000", "--virtual-time-budget=60000", "--dump-dom", f.as_uri()])
    m = re.search(r'<script type="application/json" id="Rout6">(.*?)</script>', dom, re.S)
    if not m:
        print("round 6: no result from the page"); bad.append("round 6 probe"); return
    R = json.loads(m.group(1))
    for n, o in R["prs"].items():
        p = D["prs"][n]
        why = []
        ref = [(r["f"], r["w"], r["st"]) for r in PT.trace_rows(p, D)]
        got = [(r[0], r[1], r[2]) for r in o["rows"]]
        print(f"round 6 · PR #{n}: trail {o['steps']} steps, {o['trailH']} px, answers {o['answers']}")
        print(f"   trace: {len(got)} rows ({o['mainRows']} shown, rest folded), scope {o['scope']} feature(s), CI gate rows {o['gateRows']}; related shown {o['rel']} · folded {len(o['foldRel'])} · weak {o['weak']}")
        print(f"   step 3: {o['cp']}")
        if o["steps"] != 3 or not o["first"] or any(not a.strip() for a in o["answers"]) or any(not q.strip() for q in o["questions"]) or o["trailH"] > 90:
            why.append("trail (3 steps with question and answer, first in Impact, at most 90 px)")
        if o["step2"] != {"tab": "validation", "trace": True, "inView": True}:
            why.append(f"step 2 does not land on the trace {o['step2']}")
        if sorted(map(str, got)) != sorted(map(str, ref)):
            why.append(f"trace rows differ from pr_trace.trace_rows: page {got[:4]} reference {ref[:4]}")
        if o["badChip"] or o["blank"] or any(r[2] != r[3] for r in o["rows"]) or not o["draft"] or o["folds"] != 1:
            why.append(f"trace table: {o['badChip']} rows without a result chip, {o['blank']} with a blank cell, draft label {o['draft']}, folds {o['folds']}")
        if any((r[1] and r[4] in ("", "–")) for r in o["rows"]) or o["mainRows"] > 6:
            why.append("trace: a test without CPU / GPU, or more than 6 rows shown")
        if o["xlsxGate"] or o["gateRows"] > 8:
            why.append(f"CI gate table still lists xlsx gates ({o['xlsxGate']}) or has {o['gateRows']} rows")
        if len(o["rel"]) > 5 or any(not r[1] or not r[2] for r in o["rel"]) or not o["relFoldClosed"] or o["oldList"]:
            why.append(f"related table: {o['rel']} fold closed {o['relFoldClosed']} old list {o['oldList']}")
        if o["deep"] != {"open": True, "tab": "validation", "trace": True}:
            why.append(f"#e/pr/{n}/trace {o['deep']}")
        c = o["cp"]
        if not (c["hash"] == "#obs/coming" and c["closed"] and c["vis"] and c["inView"] and c["from"] and f"#{n}" in c["from"] and c.get("back") and c.get("cleared")) or (c["want"] and not c["lit"] and "journey" not in c["from"]):
            why.append("step 3 (Critical path lit, in view, chip back to the PR)")
        if o["vi"] or any(re.search(r"\b(the|does|which|what)\b", q, re.I) for q in o["viTrail"]):
            why.append(f"VI: {o['vi'][:3]} {o['viTrail']}")
        if (p.get("fcut") or 0) > len(p["f"]) and not re.search(rf"{len(p['f'])} of {p['fcut']}", o["cut"]):
            why.append(f"cut file list not announced: {o['cut']!r}")
        for w in why:
            print("   FAIL", w)
        bad += [f"round 6 #{n}: {w}" for w in why]
    P = R["prs"]
    if "6928" in P:
        o = P["6928"]
        if not any(r[1] == "fault_tolerance" and r[2] == "flaky" and r[0] is None and r[4] == "GPU ×1" for r in o["rows"]):
            bad.append("round 6: #6928 fault_tolerance must be flaky, GPU x1, no feature mapped")
        if not any(r[0] == 7182 and "build" in r[1] for r in o["rel"]):
            bad.append("round 6: #6928 must show #7182 as related by CI build")
    if "7182" in P and not any(r[0] == 6928 and "build" in r[1] for r in P["7182"]["rel"]):
        bad.append("round 6: #7182 must show #6928 as related by CI build")
    if "6424" in P:
        o = P["6424"]
        r17 = next((r for r in o["rel"] if r[0] == 6417), None)
        if not r17 or r17[1] != "feature":
            bad.append(f"round 6: #6424 must show #6417 with the feature chip only ({r17})")
        if not any(r[0] == 6432 and r[1] == "code+feature" for r in o["rel"]):
            bad.append("round 6: #6424 must show #6432 by code (and feature)")
        if 7071 not in o["weak"] or any(r[0] in (7071, 7069) for r in o["rel"]) or 7071 in o["foldRel"] or 7069 in o["foldRel"]:
            bad.append("round 6: #7071 / #7069 must be folded as weak on #6424")
        if [r[3] for r in o["rows"] if r[1] in ("blend_compat", "blend_coordinator_match")] != ["none", "none"]:
            bad.append("round 6: #6424 k3-blend-test must be 'not run'")
    if "6417" in P:
        o = P["6417"]
        if [r[3] for r in o["rows"] if r[1] in ("blend_compat", "blend_coordinator_match")] != ["none", "none"] or not any(r[0] == 6424 and r[1] == "feature" for r in o["rel"]):
            bad.append("round 6: #6417 needs k3-blend-test 'not run' and #6424 by feature")
    print("round 6 JS errors:", R["err"] or "none")
    if R["err"]:
        bad.append("round 6 JS errors")


def chrome(args, timeout=300):
    return subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files"] + args,
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prs", nargs="*")
    ap.add_argument("--shot")
    ap.add_argument("--seq", help="PR to use for the new.CI sequence diagram test (default: an open one, else the most edited)")
    a = ap.parse_args()
    src = PAGE.read_text(encoding="utf-8")
    m = re.search(r'<script id="piData" type="application/json">(.*?)</script>', src, re.S)
    D = json.loads(m.group(1).replace("<\\/", "</"))
    open_pr = next((n for n, x in D["prs"].items() if x["st"] == "open" and x["src"] == "patch" and x.get("c24")), None) or \
        next((n for n, x in D["prs"].items() if x["st"] == "open" and x["src"] == "patch"), None)
    prs = a.prs or [p for p in ("6572", open_pr) if p]
    tmp = Path(tempfile.mkdtemp(prefix="check_inspector_"))
    page = src.replace("<head>", '<head><script>try{localStorage.setItem("obsOnOpen","false");localStorage.setItem("ciMapLang","en")}catch(e){}'
                       'window.__err=[];addEventListener("error",e=>__err.push(e.message));</script>', 1)
    i = page.rindex("</body>")
    seq_pr = a.seq or next((n for n, e in D.get("seq", {}).items() if D["prs"][n]["st"] == "open"), None) or         max(D.get("seq", {"": [{"n_chg": 0}]}).items(), key=lambda kv: kv[1][0]["n_chg"])[0]
    page = page[:i] + PROBE % (json.dumps(prs), prs[0], json.dumps(seq_pr)) + page[i:]
    f = tmp / "probe.html"
    f.write_text(page, encoding="utf-8")
    dom = chrome(["--virtual-time-budget=60000", "--dump-dom", f.as_uri()])
    m = re.search(r'<script type="application/json" id="Rout">(.*?)</script>', dom, re.S)
    if not m:
        print("no result from the page"); return 1
    R = json.loads(m.group(1))
    bad = []
    for n, o in R["prs"].items():
        print(f"PR #{n} ({D['prs'].get(n, {}).get('st', '?')}): open={o['open']} hash={o['hash']} tabs={o['tabs']} lens buttons={o['lensBtns']} old nav rows={o['oldRows']} map columns={o['flow']} failures items={o['back']} start-from-failure={o['backStart']}")
        print(f"   standing: {o['standing'][:120]!r}")
        for t, v in o["T"].items():
            print(f"   tab {t:10}: {v}")
        T = o["T"]
        if not o["open"] or o["tabs"] != 4 or o["lensBtns"] != 5 or o["oldRows"] or o["flow"] != 4 or o["back"] < 1:
            bad.append(f"#{n} drawer / tabs / lenses")
        if not (T["impact"]["shown"] and T["impact"]["map"] and T["impact"]["changed"] and T["impact"]["classic"]):
            bad.append(f"#{n} Impact tab")
        if not (T["validation"]["shown"] and T["validation"]["gates"] and T["validation"]["tests"] and T["validation"]["fail"]) or T["validation"]["reqOnce"]:
            bad.append(f"#{n} Validation tab")
        if not (T["risk"]["shown"] and T["risk"]["lens"]):
            bad.append(f"#{n} Risk tab")
        if not (T["spec"]["shown"] and T["spec"]["kb"]):
            bad.append(f"#{n} Spec tab")
        if not o["standing"].strip():
            bad.append(f"#{n} standing line")
        for v, s in o["views"].items():
            print(f"   lens {v}: findings {s['items']:2}  unknown {s['unknown']:2}  checklist {s['check']:2}  gate note {s['gates']}  on Risk {s['risk']}"
                  + (f"  NO EVIDENCE: {s['noEvidence']}" if s["noEvidence"] else ""))
            if not s["items"] or not s["check"] or not s["gates"] or s["noEvidence"] or not s["risk"] or s["view"] != v:
                bad.append(f"#{n} lens {v}")
        print(f"   deep links: {o['alias']}")
        for k, v in o["alias"].items():
            if not v["ok"] or v.get("panel") is False:
                bad.append(f"#{n} link {k}")
        print(f"   keyboard: arrow moves tab={o['arrow']} focus in drawer={o['focusIn']} Escape closes={o['esc']}")
        if not (o["arrow"] and o["focusIn"] and o["esc"] and o.get("focusX")):
            bad.append(f"#{n} keyboard")
        left = o["vi"] + o["viBack"]
        print(f"   VI untranslated in drawer: {len(left)} {left[:3]}")
        if left:
            bad.append(f"#{n} VI")
    print(f"bug signature {R['bug']['sig']}: opened={R['bug']['opened']} items={R['bug']['items']} suspect PR links={R['bug']['suspects']}")
    print(f"dev regressions {R['reg']['n']}: reg:0 opened={R['reg']['opened']} items={R['reg']['items']}")
    if not R["bug"]["opened"] or not R["bug"]["suspects"] or (R["reg"]["n"] and not R["reg"]["items"]):
        bad.append("backward from failure")
    for k, v in R["entry"].items():
        print(f"entry {k}: {v}")
        if not v.get("ok"):
            bad.append("entry " + k)
    hp = tmp / "hash.html"
    hb = src.replace("<head>", '<head><script>try{localStorage.setItem("obsOnOpen","false");localStorage.setItem("ciMapLang","en")}catch(e){}</script>', 1)
    hp.write_text(hb[:hb.rindex("</body>")] + HASH_PROBE + hb[hb.rindex("</body>"):], encoding="utf-8")
    hd = chrome(["--virtual-time-budget=30000", "--dump-dom", hp.as_uri() + "#pr:" + prs[0]])
    mh = re.search(r'<script type="application/json" id="Rout">(.*?)</script>', hd, re.S)
    H = json.loads(mh.group(1)) if mh else {}
    print(f"entry #pr:{prs[0]} on load: {H}")
    if not (H.get("open") and H.get("hash", "").startswith("#e/pr/" + prs[0]) and H.get("title", "").startswith("#" + prs[0])):
        bad.append("#pr:N link")
    if R["entry"].get("sixA", {}).get("view") != "5":
        bad.append("6A button does not open view 5")
    if R["entry"].get("prFeature", {}).get("ok") and R["entry"]["prFeature"].get("areas") and not R["entry"]["prFeature"].get("focus"):   # no file list -> no area to focus
        bad.append("PR.feature focus")
    B = R.get("seqB") or {}
    print(f"new.CI sequence: PR #{B.get('pr')} ({B.get('n')} new.CI PRs) diagrams={B.get('seq')} steps={B.get('msgs')} edited={B.get('chg')} flow links={B.get('links')}")
    print(f"   click a step -> {B.get('detail')}")
    print(f"   highlighted before it plays? {B.get('animDefault')} · autoplay: {B.get('auto')} · chip path: {B.get('select')}")
    print(f"   VI untranslated: {len(B.get('vi') or [])} {(B.get('vi') or [])[:3]}")
    print(f"multi-stage cache pipeline: {B.get('journey')}")
    d = B.get("detail") or {}
    au = B.get("auto") or {}
    if not (B.get("seq") and B.get("msgs", 0) >= 3 and B.get("chg") and d.get("dt") == 3 and d.get("link")):
        bad.append("new.CI sequence diagram")
    if B.get("animDefault") or not (au.get("played") and au.get("done") and au.get("buttons") == 0 and au.get("hot") == 0 and au.get("len") and au.get("hint")):
        bad.append("impact map: plays once by itself, then rests; no play / replay button")
    if not (B.get("select") or {}).get("hot") or not B.get("links"):
        bad.append("flow links / chip path")
    if B.get("vi"):
        bad.append("sequence VI")
    j = B.get("journey") or {}
    if not (j.get("pr") and j.get("msgs") and j.get("detail")):
        bad.append("cache pipeline sequence")
    print("JS errors:", R["err"] or "none")
    if R["err"]:
        bad.append("JS errors")
    round6(src, D, tmp, bad)
    # phone width, light + dark
    for theme in ("light", "dark"):
        p2 = tmp / f"page_{theme}.html"
        p2.write_text(src.replace("<head>", '<head><script>try{localStorage.setItem("obsOnOpen","false")}catch(e){}'
                                  f"document.documentElement.dataset.theme='{theme}';</script><style>.pi-drawer{{transition:none!important}}</style>", 1), encoding="utf-8")
        fr = tmp / f"frame_{theme}.html"
        fr.write_text(FRAME.format(src=p2.as_uri() + "#obs/today", pr=seq_pr or prs[0]), encoding="utf-8")
        out = chrome(["--virtual-time-budget=20000", "--window-size=1000,1700", "--dump-dom", fr.as_uri()])
        if theme == "light" and "6928" in D["prs"]:   # round 6: the widest trace and related tables at phone width
            fr6 = tmp / "frame_6928.html"
            fr6.write_text(FRAME.format(src=p2.as_uri() + "#obs/today", pr="6928"), encoding="utf-8")
            m6 = re.search(r'<pre id="R">(.*?)</pre>', chrome(["--virtual-time-budget=20000", "--window-size=1000,1700", "--dump-dom", fr6.as_uri()]), re.S)
            r6 = json.loads(m6.group(1).replace("&quot;", '"')) if m6 and m6.group(1).strip() else None
            o6 = {k: v for k, v in (r6 or {}).items() if v and k != "seq"}
            print(f"390 px light (PR #6928, round 6 tables): {'OK' if r6 is not None and not o6 else 'OVERFLOW ' + json.dumps(o6) if r6 else 'no result'}")
            if r6 is None or o6:
                bad.append("390 px #6928")
        mm = re.search(r'<pre id="R">(.*?)</pre>', out, re.S)
        res = json.loads(mm.group(1).replace("&quot;", '"')) if mm and mm.group(1).strip() else None
        seq_disp = (res or {}).pop("seq", "-")
        over = {k: v for k, v in (res or {}).items() if v}
        print(f"390 px {theme} (PR #{seq_pr or prs[0]}): {'OK' if res is not None and not over else 'OVERFLOW ' + json.dumps(over) if res else 'no result'} · sequence list/svg display: {seq_disp}")
        if res is None or over or (seq_pr and seq_disp != "flex/none"):
            bad.append(f"390 px {theme}")
        if a.shot:
            Path(a.shot).mkdir(parents=True, exist_ok=True)
            chrome(["--virtual-time-budget=20000", "--window-size=1000,1700", f"--screenshot={Path(a.shot) / f'inspector_390_{theme}.png'}", fr.as_uri()])
    print("RESULT:", "PASS" if not bad else "FAIL " + "; ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
