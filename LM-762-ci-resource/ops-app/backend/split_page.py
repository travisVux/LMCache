"""Split the built page into a frontend shell + data files, so data can be refreshed without rebuilding the frontend.

The builders (plan-2026-11/outputs/cpu_tests/build_*.py) still write one page with every tab's data inlined as
<script id="…" type="application/json">…</script>. This step, run by export_static.py, turns that page into:

  index.html / legacy.html     the frontend: same HTML, CSS and scripts; every data block left empty with
                               data-rd-src="data/<build>/<id>.json"; every inline script parked as type="text/x-rd-defer"
  data/<build>/<id>.json       the data, byte for byte the old block text; <build> = hash of all blocks, so the path
                               changes when any data changes (safe to cache forever) and a page never mixes two runs
  data/manifest.json           {build, made, files{id: path, bytes, sha256, made}}; the page polls it (no-cache) and
                               offers "reload" when a newer data build is live

A small loader (first script of the page) fetches the blocks, fills the empty elements, then runs the parked scripts
in their original order with document.readyState reported as "loading", and fires DOMContentLoaded afterwards. To
the page's scripts this is the same sequence as a normal load, so none of them had to change.

  python -X utf8 split_page.py <page.html> <out_dir>    # by hand: writes <out_dir>/index.html + data/
"""
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path

SCHEMA = "release-desk.data/v1"
JS_TYPES = {"", "text/javascript", "application/javascript", "module"}
DEFER = "text/x-rd-defer"
MADE_KEYS = ("made", "at", "collected_at", "snap_at")
# Review G-02: the blocks no tab needs for its first draw. The loader fetches them after the page is drawn; the scripts that
# need them (late_scripts) run when they arrive. Today only the knowledge base (6.3 of 16.6 MB; the RFC / FRS panel of the PR
# drawer, the area guides, part of the search index). Measured 2026-12-05: with piData or entData here too, the first draw is
# NOT the same page (the Triage and Next rc tabs draw entity links from ENT, ux_ui.py openVsOpen reads piData), and a forced
# redraw ("langchange") removes the Key takeaway boxes (build_gates.py desc). Add a block here only after its early readers
# redraw on the "rd:late" event; tests: the section-by-section comparison of the page with LATE = () against the page with it.
LATE = ("kbData",)
# Review G-03: a manifest note that states a standing known limit (a hand-run or frozen source, a sample, a scope), not a
# failure of this sync. The loader and ux_ui.py drawAge use the same words (__LIMIT__), so keep them plain lower-case regex.
LIMIT = r"frozen|by hand|manual|no builder|scope|sample|truncat|capped|baseline|known limit"
_GUARD = re.compile(r"if\s*\(([^()]*)\)\s*return\b")

LOADER = r"""<script id="rdLoader">
/* Release Desk data loader (backend/split_page.py). Data lives in data/<build>/*.json, not in this page.
   Two steps (review G-02): first the blocks the tabs draw from, then the page's scripts run and the page is usable; the large
   detail blocks no tab draws from (C.late, see LATE in split_page.py) load after that, and the scripts that need them
   (data-rd-late) run when they arrive. A block that fails is listed in C.failed: the page says so, never a default. */
(function(){
"use strict";
var D=document,W=window,R=D.documentElement,C=W.RD_DATA=__CFG__,ran=false;
C.failed=[];C.errors={};C.pending=[];
/* the stored theme, before the first paint: the page's own scripts run only after the data is in (review G-05) */
try{var th=localStorage.getItem('rdTheme');if(th==='dark'||th==='light')R.setAttribute('data-theme',th);}catch(e){}
function stored(){try{return localStorage.getItem('ciMapLang')||localStorage.getItem('opsLang')||((navigator.language||'').toLowerCase().indexOf('vi')===0?'vi':'en');}catch(e){return 'en';}}
/* before the page's scripts run, <html lang> is the static "en": the stored choice is the language then */
function lang(){try{if(W.I18N&&I18N.lang)return I18N.lang;}catch(e){}if(ran&&(R.lang==='vi'||R.lang==='en'))return R.lang;return stored()==='vi'?'vi':'en';}
function T(en,vi){return lang()==='vi'?vi:en;}
/* plain names for the data blocks in the error pill; the technical id and the browser error stay in its tooltip */
var NM={cpuData:['CPU tests','test CPU'],deskData:['release desk','bàn release'],entData:['links between items','liên kết giữa các mục'],gatesData:['gates and test tiers','gate và tầng test'],i18nData:['Vietnamese text','chữ tiếng Việt'],impactData:['CI impact','tác động CI'],k3MonitorData:['k3 monitor','theo dõi k3'],kbData:['knowledge base','kho kiến thức'],obsCfg:['watch settings','cài đặt theo dõi'],obsHist:['history','lịch sử'],obsSnap:['GitHub / Buildkite snapshot','bản chụp GitHub / Buildkite'],opsData:['CI and PR tabs','các tab CI và PR'],piData:['PR inspector','PR inspector'],r11Data:['CI cost report','báo cáo chi phí CI'],researchData:['research reports','báo cáo nghiên cứu'],todayData:['today','hôm nay'],uxData:['page settings','cài đặt trang'],weeklyData:['weekly full build','weekly full build']};
function nm(id){var n=NM[id];return n?T(n[0],n[1]):id;}
C.name=nm;C.file=function(id){return String(C.files[id]||id+'.json').split('/').pop();};
/* a standing known limit (a hand-run or frozen source, a sample) is not a failure of this sync (review G-03); the same rule as partial_errors() */
function lim(e){return e&&e.kind?e.kind==='limit':/__LIMIT__/i.test(String(e&&e.error||''));}
C.isLimit=lim;
function when(s){s=String(s||'');if(!s)return '';try{if(W.RDT)return RDT.abs(s);}catch(e){}return s.slice(0,16).replace('T',' ')+' UTC';}
function pill(id,html,bad){var p=D.getElementById(id);if(!p){p=D.createElement('div');p.id=id;p.setAttribute('role','status');
 p.style.cssText='position:fixed;right:16px;bottom:16px;z-index:2147483000;max-width:calc(100vw - 32px);padding:8px 12px;border-radius:8px;font:13px/1.4 system-ui,sans-serif;box-shadow:0 2px 8px rgba(0,0,0,.25)';
 (D.body||D.documentElement).appendChild(p);}
 p.style.background=bad?'#b3261e':'#1f2937';p.style.color='#fff';p.innerHTML=html;return p;}
if(location.protocol==='file:'){D.addEventListener('DOMContentLoaded',function(){pill('rdLoad',T('This page loads its data from data/*.json and needs a web server: run backend/server.py --root dist','Trang đọc dữ liệu từ data/*.json nên cần web server: chạy backend/server.py --root dist'),true);});return;}
/* while the data loads (review G-12): the page's static HTML is an old skeleton with no navigation, so it stays hidden and a
   small header with the current section names, in the stored language, stands in. Its links set the hash the page opens on. */
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
R.classList.add('rd-loading');
(function(){var s=D.createElement('style');s.id='rdBootCss';s.textContent='html.rd-loading .wrap>:not(#rdBoot){display:none!important}#rdBoot .rd-boot-b{max-width:640px;padding:24px 0;font-size:14px;color:var(--text-2)}#rdBoot .rd-boot-b p{margin:0 0 12px}#rdBoot .rd-boot-b a{color:var(--accent-text)}';(D.head||R).appendChild(s);})();
var mo=null;
function boot(){if(ran||D.getElementById('rdBoot'))return true;var w=D.querySelector('.wrap');if(!w)return false;
 var N=C.nav||[],h=location.hash||(N[0]||[])[0],b=D.createElement('div');b.id='rdBoot';
 b.innerHTML='<div class="rd-top"><header class="rd-hdr"><a class="rd-brand" href="'+esc((N[0]||['#'])[0])+'"><h1>Release Desk</h1></a><nav class="rd-nav" aria-label="'+T('Main','Điều hướng chính')+'">'+
  N.map(function(n){return '<a href="'+esc(n[0])+'"'+(n[0]===h?' aria-current="page"':'')+'><span class="lb-long">'+esc(T(n[1],n[2]))+'</span><span class="lb-short">'+esc(T(n[3],n[4]))+'</span></a>';}).join('')+
  '</nav></header></div><div class="rd-boot-b" role="status"><p id="rdBootMsg">'+T('Loading data…','Đang tải dữ liệu…')+'</p><div class="ux-skel" style="width:60%"></div><div class="ux-skel"></div><div class="ux-skel" style="width:80%"></div></div>';
 w.insertBefore(b,w.firstChild);
 b.addEventListener('click',function(ev){var a=ev.target&&ev.target.closest&&ev.target.closest('.rd-nav a');if(!a)return;[].forEach.call(b.querySelectorAll('.rd-nav a'),function(x){if(x===a)x.setAttribute('aria-current','page');else x.removeAttribute('aria-current');});});
 return true;}
function unboot(){if(mo){mo.disconnect();mo=null;}var b=D.getElementById('rdBoot');if(b)b.remove();R.classList.remove('rd-loading');}
if(!boot()){try{mo=new MutationObserver(function(){if(boot()&&mo){mo.disconnect();mo=null;}});mo.observe(R,{childList:true,subtree:true});}catch(e){}}
/* a link straight to a PR, a doc or an entity card (#e/…, #pr:N, #docs) draws from the detail blocks at once: one step then, as before */
var ids=Object.keys(C.files),LATE=/^#(e\/|pr[:\/]\d|docs$)/.test(location.hash)?[]:(C.late||[]).filter(function(id){return !!C.files[id];}),EARLY=ids.filter(function(id){return LATE.indexOf(id)<0;}),got={};
/* one automatic retry for a network error or a 5xx; a 4xx is final */
function get(id,n){return fetch(C.files[id],{credentials:'same-origin'}).then(function(r){if(!r.ok){var x=new Error('HTTP '+r.status);x.st=r.status;throw x;}return r.text();})
 .then(function(t){return {ok:true,t:t};},function(e){if(n>0&&!(e&&e.st>=400&&e.st<500))return new Promise(function(ok){setTimeout(ok,1200);}).then(function(){return get(id,n-1);});
  return {ok:false,e:String(e&&e.message||e)};});}
function want(L){L.forEach(function(id){if(!got[id])got[id]=get(id,1);});return Promise.all(L.map(function(id){return got[id];}));}
function fill(L,res){L.forEach(function(id,i){var x=res[i],el=D.getElementById(id);if(!el)return;if(x.ok)el.textContent=x.t;else if(C.failed.indexOf(id)<0){C.failed.push(id);C.errors[id]=x.e;}});}
function run(late){[].slice.call(D.querySelectorAll('script[type="__DEFER__"]')).forEach(function(old){if(LATE.length&&old.hasAttribute('data-rd-late')!==late)return;   /* no late step: every script, in page order */
  var s=D.createElement('script');for(var a=0;a<old.attributes.length;a++){var n=old.attributes[a].name;if(n!=='type'&&n!=='data-rd-late')s.setAttribute(n,old.attributes[a].value);}
  s.text=old.text;old.parentNode.replaceChild(s,old);});}
/* the late scripts see the same sequence as a normal load: readyState "loading", then their own DOMContentLoaded / load
   listeners are called. The event itself is not fired again: the scripts of the first step have had theirs. */
function lateRun(){var cap=[];
 D.addEventListener=function(t,f,o){if(t==='DOMContentLoaded')cap.push([D,f]);else Document.prototype.addEventListener.call(D,t,f,o);};
 W.addEventListener=function(t,f,o){if(t==='DOMContentLoaded'||t==='load')cap.push([W,f]);else EventTarget.prototype.addEventListener.call(W,t,f,o);};
 Object.defineProperty(D,'readyState',{configurable:true,get:function(){return 'loading';}});
 try{run(true);}finally{delete D.readyState;delete D.addEventListener;delete W.addEventListener;}
 cap.forEach(function(x){try{if(typeof x[1]==='function')x[1].call(x[0],new Event('DOMContentLoaded'));else if(x[1]&&x[1].handleEvent)x[1].handleEvent(new Event('DOMContentLoaded'));}catch(e){if(W.console)console.error(e);}});}
/* a failed block is never silent and never good news (review G-01): the page header and every tab name the file and offer
   a retry (build_nav.py draws that from C.failed on "rd:fail"); this pill is the fallback when the page could not draw it */
function report(){var p=D.getElementById('rdLoad');if(!C.failed.length){if(p)p.remove();return;}
 var tech=C.failed.map(function(id){return id+' ('+C.errors[id]+')';});
 if(W.console)console.warn('release-desk data missing:',tech.join(', '));
 try{W.dispatchEvent(new CustomEvent('rd:fail',{detail:{ids:C.failed.slice()}}));}catch(e){}
 if(D.getElementById('rdFail')){if(p)p.remove();return;}
 pill('rdLoad',T('Data could not be loaded: ','Không tải được dữ liệu: ')+C.failed.map(function(id){return C.file(id)+' ('+nm(id)+')';}).join(', ').replace(/[<>&]/g,'')+'. <a href="" style="color:#fff;text-decoration:underline">'+T('Retry','Thử lại')+'</a>',true).title=tech.join('\n');}
var ready=new Promise(function(ok){if(D.readyState==='loading')D.addEventListener('DOMContentLoaded',ok,{once:true});else ok();});
ready.then(boot);
Promise.all([ready,want(EARLY)]).then(function(a){
 /* one failed block must not blank every view (review 6.3): fill what arrived, run every script, name what is missing */
 fill(EARLY,a[1]);unboot();
 Object.defineProperty(D,'readyState',{configurable:true,get:function(){return 'loading';}});
 try{run(false);}finally{delete D.readyState;}
 D.dispatchEvent(new Event('DOMContentLoaded',{bubbles:true}));
 ran=true;report();chip();watch();
 if(!LATE.length)return;
 C.pending=LATE.slice();
 var slow=setTimeout(function(){if(C.pending.length)pill('rdLate',T('Still loading: ','Còn đang tải: ')+C.pending.map(nm).join(', ').replace(/[<>&]/g,'')+'…');},2500);
 want(LATE).then(function(res){clearTimeout(slow);var lp=D.getElementById('rdLate');if(lp)lp.remove();
  fill(LATE,res);lateRun();C.pending=[];
  /* "rd:late": a view that cached something without the detail data drops it now (ux_ui.py: the search index). No tab is
     redrawn here: a forced redraw is not the same page (see LATE above) */
  try{W.dispatchEvent(new CustomEvent('rd:late',{detail:{ids:LATE.slice()}}));}catch(e){if(W.console)console.error(e);}
  report();
 }).catch(function(e){if(W.console)console.warn('release-desk data (details):',e);});
}).catch(function(e){
 /* nothing could be drawn: the old skeleton stays hidden, the message says so and offers a retry */
 var m=D.getElementById('rdBootMsg'),tx=T('Data could not be loaded. ','Không tải được dữ liệu. ')+'<a href="">'+T('Retry','Thử lại')+'</a>';
 if(m){m.innerHTML=tx;[].forEach.call(m.parentNode.querySelectorAll('.ux-skel'),function(x){x.remove();});}
 else pill('rdLoad',tx.replace('<a ','<a style="color:#fff;text-decoration:underline" '),true).title=String(e&&e.message||e);
 if(W.console)console.warn('release-desk data:',e);
});
function chip(){
 var DOT={synced:'#1a7f37',partial:'#9a6700',syncing:'#0969da',error:'#cf222e',unknown:'#6e7781'};
 var WORD={synced:['Synced','Đã đồng bộ'],partial:['Synced · sources have errors','Đã đồng bộ · có nguồn bị lỗi'],syncing:['Syncing…','Đang đồng bộ…'],error:['Last sync failed','Lần đồng bộ cuối lỗi'],unknown:['Sync status unknown','Chưa rõ trạng thái']};
 var last=null;
 function show(s){last=s;var h=D.getElementById('hdrBuilt');if(!h)return;var c=D.getElementById('rdSync');
  if(!c){c=D.createElement('span');c.id='rdSync';c.setAttribute('role','status');c.style.cssText='display:inline-flex;align-items:center;gap:6px;margin-left:10px;font-size:12px;white-space:nowrap';h.appendChild(c);}
  /* "partial" is for a source that failed in this sync; standing known limits alone leave the state "synced" (review G-03) */
  var pe=(s.partial_errors||[]).filter(function(e){return !lim(e);}).length;
  var st=WORD[s.sync_status]?s.sync_status:'unknown';if(st==='partial'&&!pe&&(s.partial_errors||[]).length)st='synced';
  var w=WORD[st],at=when(s.last_synced_at||s.page_made);
  var tip=['snapshot '+(s.label||'?'),'data '+(s.data_build||C.build),s.sync_id?'D1 #'+s.sync_id:'',s.in_sync===false?T('web copy and database differ','bản web và database đang lệch'):'',pe?pe+T(' source error(s)',' lỗi nguồn'):''].filter(Boolean).join(' · ');
  var words=T(w[0],w[1])+(at?' · '+at:'')+(s.sync_id?' · #'+s.sync_id:'')+(s.in_sync===false?' · ⚠':'');
  c.title=words+' · '+tip;c.innerHTML='<span style="width:8px;height:8px;border-radius:50%;background:'+DOT[st]+'"></span>'+esc(words);
  /* the dot is small: the same words go into the data popover of the header (ux_ui.py drawAge reads C.sync) */
  C.sync={status:st,text:words,tip:tip};try{W.dispatchEvent(new CustomEvent('rd:sync'));}catch(e){}}
 function get(){if(D.hidden)return;fetch('api/sync-status',{cache:'no-store',credentials:'same-origin'}).then(function(r){if(!r.ok)throw 0;return r.json();})
  .catch(function(){return fetch(C.manifest,{cache:'no-store',credentials:'same-origin'}).then(function(r){return r.ok?r.json():null;}).then(function(m){return m&&{sync_status:(m.partial_errors||[]).some(function(e){return !lim(e);})?'partial':'synced',label:null,data_build:m.build,page_made:m.made,partial_errors:m.partial_errors};});})
  .then(function(s){if(s)show(s);}).catch(function(){});}
 get();setInterval(get,C.poll_s*1000);
 try{new MutationObserver(function(){if(last)show(last);}).observe(D.documentElement,{attributes:true,attributeFilter:['lang']});}catch(e){}D.addEventListener('visibilitychange',function(){if(!D.hidden)get();});
}
function watch(){
 var busy=false;
 function check(){if(busy||D.hidden)return;busy=true;
  fetch(C.manifest,{cache:'no-store',credentials:'same-origin'}).then(function(r){return r.ok?r.json():null;}).then(function(m){
   if(m&&m.build&&m.build!==C.build){var p=pill('rdNew',T('New data is live','Đã có dữ liệu mới')+(m.made?' ('+when(m.made)+')':'')+' · <a href="" style="color:#fff;text-decoration:underline">'+T('Reload','Tải lại')+'</a>');
    p.querySelector('a').onclick=function(ev){ev.preventDefault();location.reload();};}
  }).catch(function(){}).then(function(){busy=false;});}
 setInterval(check,C.poll_s*1000);D.addEventListener('visibilitychange',check);
}
})();
</script>"""


def _tags(html):
    """Yield (start, end_of_open_tag, content_end, close_end, attrs_text) for each <script> element, in order.
    HTML comments are skipped; a script element ends at the first </script (as browsers parse it)."""
    low, i = html.lower(), 0
    while True:
        s, c = low.find("<script", i), low.find("<!--", i)
        if s < 0:
            return
        if 0 <= c < s:
            e = low.find("-->", c + 4)
            i = len(html) if e < 0 else e + 3
            continue
        if low[s + 7:s + 8] not in (">", " ", "\t", "\n", "\r", "/"):
            i = s + 7
            continue
        o = low.index(">", s) + 1
        ce = low.index("</script", o)
        cl = low.index(">", ce) + 1
        yield s, o, ce, cl, html[s + 7:o - 1]
        i = cl


def _attr(attrs, name):
    m = re.search(r'(?:^|\s)' + name + r'\s*=\s*("([^"]*)"|\'([^\']*)\'|([^\s>]+))', attrs, re.I)
    return None if not m else (m.group(2) if m.group(2) is not None else m.group(3) if m.group(3) is not None else m.group(4))


def blocks(html):
    """{id: text} of every inlined JSON data block (type application/json with an id)."""
    out = {}
    for s, o, ce, cl, attrs in _tags(html):
        bid = _attr(attrs, "id")
        if bid and (_attr(attrs, "type") or "").strip().lower() == "application/json":
            out[bid] = html[o:ce]
    return out


def build_id(data):
    h = hashlib.sha256()
    for k in sorted(data):
        h.update(k.encode() + b"\0" + data[k].encode("utf-8") + b"\0")
    return h.hexdigest()[:12]


def late_scripts(bodies, late_ids):
    """Indexes (in `bodies`, the inline scripts in page order) of the scripts that wait for the late data blocks: a script
    that reads one straight from its element (getElementById('piData') / querySelector('#piData')), and a script that
    returns at once without a global (window.X) that a late script defines (e.g. `if(!window.PI) return;`).
    Every other script must work without those blocks and globals until they arrive: a guarded read such as
    `(window.PI&&PI.data)||J('piData')` (ux_ui.py) keeps its script in the first step, and that script must redraw on
    the "rd:late" event if the block is ever made late."""
    late = {i for i, b in enumerate(bodies)
            if any(re.search(r"""(?:getElementById\(\s*['"]|querySelector\(\s*['"]#)%s['"]""" % re.escape(k), b) for k in late_ids)}
    while late:
        made = {m.group(1) for i in late for m in re.finditer(r"window\.([A-Za-z_$][\w$]*)\s*=(?!=)", bodies[i])}
        more = {i for i, b in enumerate(bodies) if i not in late
                and any(n in made for g in _GUARD.finditer(b[:1500]) for n in re.findall(r"!\s*window\.([A-Za-z_$][\w$]*)", g.group(1)))}
        if not more:
            break
        late |= more
    return late


def nav_names(html):
    """[hash, EN, VI, short EN, short VI] per header destination (build_nav.py NAV + REF), for the loader's header while the
    data loads. [] when the page has no such list: the loader then shows the product name and the loading line only."""
    try:
        nav = json.loads(re.search(r"const NAV=(\[\[.*?\]\]);", html, re.S).group(1).replace("'", '"'))
        ref = json.loads(re.search(r"const REF=(\[[^\[\]]*\]);", html).group(1).replace("'", '"'))
        return [[x[3], x[1], x[2], (x[5:6] or [x[1]])[0], (x[6:7] or [x[2]])[0]] for x in nav] + [["#gates/tiers", ref[0], ref[1], ref[0], ref[1]]]
    except (AttributeError, ValueError, IndexError, TypeError):
        return []


def shell(html, files, build, poll_s=300):
    """The page without data: blocks emptied (data-rd-src), inline scripts parked, loader added first in <head>."""
    parts, last, parked = [], 0, 0
    tags = list(_tags(html))
    js = [t for t in tags if (_attr(t[4], "type") or "").strip().lower() in JS_TYPES]
    late_ids = [k for k in LATE if k in files]
    late = {js[i][0] for i in late_scripts([html[t[1]:t[2]] for t in js], late_ids)} if late_ids else set()
    for s, o, ce, cl, attrs in tags:
        typ = (_attr(attrs, "type") or "").strip().lower()
        bid = _attr(attrs, "id")
        if bid in files and typ == "application/json":
            parts += [html[last:s], f'<script id="{bid}" type="application/json" data-rd-src="{files[bid]}"></script>']
        elif typ in JS_TYPES:
            if _attr(attrs, "src") is not None or typ == "module":
                raise SystemExit(f"split_page: external or module script ({attrs.strip()[:80]}): not supported, page left unsplit")
            new_attrs = re.sub(r'(?:^|\s)type\s*=\s*("[^"]*"|\'[^\']*\'|[^\s>]+)', "", attrs, flags=re.I)
            parts += [html[last:s], f'<script type="{DEFER}"{" data-rd-late" if s in late else ""}{new_attrs}>', html[o:cl]]
            parked += 1
        else:
            parts.append(html[last:cl])
        last = cl
    parts.append(html[last:])
    out = "".join(parts)
    cfg = json.dumps(dict(build=build, files=files, manifest="data/manifest.json", poll_s=poll_s, late=late_ids if late else [],
                          nav=nav_names(html)), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    loader = LOADER.replace("__CFG__", cfg).replace("__DEFER__", DEFER).replace("__LIMIT__", LIMIT)
    m = re.search(r"<head[^>]*>", out, re.I)
    if not m:
        raise SystemExit("split_page: no <head> in the page")
    # The loader holds Vietnamese names and comes before the page's own <meta charset>, beyond the first 1024 bytes a browser
    # scans for it: without a charset of its own in front, the loading header shows "HÃ´m nay" when the server sends none.
    out = out[:m.end()] + '<meta charset="utf-8">' + loader + out[m.end():]
    return out, parked


def partial_errors(data):
    """Collector errors the blocks carry ("errors" lists at the top level or one level down), as {source, error}."""
    out = []
    for k in sorted(data):
        try:
            d = json.loads(data[k])
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        for where, v in [(k, d.get("errors"))] + [(f"{k}.{s}", x.get("errors")) for s, x in d.items() if isinstance(x, dict)]:
            for e in v if isinstance(v, list) else []:
                text = (e if isinstance(e, str) else json.dumps(e, ensure_ascii=False))[:300]
                out.append({"source": where, "error": text, "kind": "limit" if re.search(LIMIT, text, re.I) else "error"})
    return out[:50]


def _made(text):
    try:
        d = json.loads(text)
    except ValueError:
        return None
    return next((d[k] for k in MADE_KEYS if isinstance(d, dict) and isinstance(d.get(k), str)), None)


def split(pages, out_dir, poll_s=300):
    """pages: {output name: html}. All pages must carry the same data blocks. Writes the shells + data/ into out_dir.
    Returns the manifest."""
    out_dir = Path(out_dir)
    data = None
    for name, html in pages.items():
        b = blocks(html)
        if not b:
            raise SystemExit(f"split_page: {name} has no data blocks")
        if data is None:
            data = b
        elif b != data:
            raise SystemExit(f"split_page: {name} carries different data blocks than the first page")
    build = build_id(data)
    files = {k: f"data/{build}/{k}.json" for k in sorted(data)}
    ddir = out_dir / "data" / build
    ddir.mkdir(parents=True, exist_ok=True)
    for k, text in data.items():
        (ddir / f"{k}.json").write_text(text, encoding="utf-8", newline="")
    report = {}
    for name, html in pages.items():
        page, parked = shell(html, files, build, poll_s)
        left = blocks(page)
        if any(left[k] for k in left if k in files) or len(left) != len(data):
            raise SystemExit(f"split_page: {name}: data left inline after the split")
        (out_dir / name).write_text(page, encoding="utf-8", newline="")
        report[name] = dict(bytes=len(page.encode("utf-8")), scripts=parked)
    man = dict(schema=SCHEMA, build=build, made=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               run_id=int(os.environ["RD_RUN_ID"]) if os.environ.get("RD_RUN_ID", "").isdigit() else None,
               partial_errors=partial_errors(data), pages=report,
               files={k: dict(path=files[k], bytes=len(data[k].encode("utf-8")),
                              sha256=hashlib.sha256(data[k].encode("utf-8")).hexdigest(), made=_made(data[k]))
                      for k in sorted(data)})
    (out_dir / "data" / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return man


if __name__ == "__main__":
    import sys
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    m = split({"index.html": src.read_text(encoding="utf-8")}, out)
    print(f"build {m['build']}: {len(m['files'])} data files, {sum(f['bytes'] for f in m['files'].values()) / 2**20:.1f} MB; "
          f"shell {m['pages']['index.html']['bytes'] / 2**10:.0f} KB, {m['pages']['index.html']['scripts']} scripts parked")
