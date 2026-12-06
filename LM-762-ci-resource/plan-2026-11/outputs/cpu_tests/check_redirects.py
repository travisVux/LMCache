"""Old-hash redirect test for 06_PR_TO_CI_VISUAL.html (nav of the content plan, 2026-11-29: 11 destinations in 5 groups).

Every hash the page ever had (28 tabs before the merge of 2026-11-24, the 20 nav tabs before 2026-11-29, every alias and
short link) must still open and land on its new home. For each one, twice (as a URL hash and through vizNav.show(), which
the page's own links use):
  - it lands on the expected view / tab, and the URL is rewritten to the canonical #view/tab (so a redirect never chains)
  - the tab shows sections and none of them is empty
  - the Usage GPU / CPU side is the expected one (old CI cost links)
  - the place it points at is on screen: the anchor of the content plan (relHealth, waste, proposals, ...) when the page
    has it, visible, in the viewport and with its fold open; else the old section that used to be the tab must be visible
    in the new tab. A missing anchor is listed as "anchor pending", not a failure: the content packages add them.
  - a section of a cut tab (Research, CPU cost, GPU overview, GPU map) is never visible
Also clicks the section-local [data-goto] buttons of the release cockpit (next_release.js) that used to throw in the nav handler.

Run:  python -I -X utf8 check_redirects.py        exit 1 on any failure
"""
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PAGE = Path(__file__).resolve().parents[2] / "06_PR_TO_CI_VISUAL.html"

# new home -> (anchor id or None, old 'view/tab' section that moved there or None, Usage side or None, old hashes)
HOMES = [
    ("obs/today", None, None, None, "obs/today obs/now obs/desk triage obs"),
    ("obs/coming", None, None, None, "obs/coming obs/prs obs/fixed obs/merged release"),
    ("obs/coming", None, None, None, "obs/cp obs/fm"),   # round 6: Next rc with the Critical path / Tests per feature evidence open (step 3 of the PR drawer trail; check_inspector.py tests that the section lands in view)
    ("obs/weekly", None, None, None, "obs/weekly obs/full obs/weekly-full obs/wfb weekly"),
    ("obs/release", None, None, None, "obs/release obs/report obs/trend"),
    ("obs/release", "relHealth", "obs/hist", None, "obs/hist obs/history"),
    ("obs/release", "obsTracer", "obs/trace", None, "obs/trace obs/tracer"),
    ("obs/overlap", None, None, None, "obs/overlap obs/flaky obs/bug obs/24h changes"),
    ("obs/impact", None, None, None, "obs/impact obs/ci-impact obs/before-after impact ci-impact before-after"),
    ("obs/impact", "proposals", "cpu/findings", None, "cpu/cost cpu/findings cpu/failfast"),
    ("obs/impact", "proposals", "gpu/findings", None, "gpu/overview gpu/findings"),
    ("r1130/baseline", None, None, None, "r1130/baseline cost r1130"),
    ("r1130/baseline", None, "r1130/cpu", "cpu", "r1130/cpu"),
    ("r1130/baseline", None, "obs/opt_cpu", "cpu", "obs/cost obs/opt_cpu obs/optimal obs/ci obs/publicci"),
    ("r1130/baseline", None, "obs/opt_gpu", "gpu", "obs/cost/gpu obs/opt_gpu obs/gpuload obs/gpu"),
    ("r1130/baseline", "waste", "r1130/retry", None, "r1130/retry"),
    ("r1130/baseline", "perPr", "r1130/prs", None, "r1130/prs"),
    ("r1130/flow", None, None, None, "r1130/flow"),
    ("r1130/flow", None, "r1130/green", None, "r1130/green"),
    ("r1130/flow", None, "r1130/track", None, "r1130/track"),
    ("r1130/method", None, None, None, "r1130/method"),
    ("r1130/method", None, "r1130/repro", None, "r1130/repro"),
    ("r1130/method", None, "r1130/quality", None, "r1130/quality"),
    ("r1130/method", "dataLimits", None, None, "obs/research obs/intake r1130/limits"),   # Research is cut until a real report exists
    ("gates/tiers", None, None, None, "gates/tiers gates reference library gpu"),
    ("gates/tiers", "mergeGate", "gates/guide", None, "gates/guide"),
    ("gates/tiers", "runners", "cpu/overview", None, "cpu/overview"),
    ("gates/tiers", "workloads", "gpu/tiers", None, "gpu/tiers gpu/cost"),
    ("gates/tiers", "changeImpact", None, None, "gpu/explore gpu/mindmap"),   # the GPU map is cut; the change picker answers it
    ("cpu/tiers", None, None, None, "cpu/tiers cpu/matrix cpu/notrun cpu"),
    ("cpu/tiers", None, "cpu/explore", None, "cpu/explore"),
]
OLD = {h: (home, anchor, old, hw) for home, anchor, old, hw, hs in HOMES for h in hs.split()}
CUT = ["obs/research", "cpu/cost", "gpu/overview", "gpu/explore"]

# WP-C (content plan 2026-11-29): these tabs no longer emit sections. Their content moved to another view (CI cost -> Usage and
# CI optimization, Gates guide / CPU overview / GPU workloads -> Gates & tests, findings -> the proposals backlog, retry and
# per-PR -> Usage) or was cut (Research, GPU map, Track). The cross-view redirect of each hash is WP-A's XALIAS table
# (content plan 3.2); until that lands they are only checked for JS errors, not for "old content visible".
MOVED = {"obs/opt_cpu", "obs/opt_gpu", "obs/optimal", "obs/ci", "obs/publicci", "obs/gpuload", "obs/gpu", "obs/cost", "obs/cost/gpu",
         "obs/research", "obs/intake", "gates/guide", "cpu/overview", "cpu/cost", "cpu/findings", "cpu/failfast",
         "gpu/overview", "gpu/tiers", "gpu/cost", "gpu/findings", "gpu/explore", "gpu/mindmap", "r1130/retry", "r1130/prs", "r1130/track"}

# content plan 3.2: the History tab is retired (its blocks moved); it lands on Shipped (#relHealth) once WP-A's redirect is merged
RETIRED = {"obs/hist", "obs/history"}

PROBE = r"""<script>(async()=>{const wait=ms=>new Promise(r=>setTimeout(r,ms));await wait(1500);
const out={err:window.__err,hash:{},show:{},goto:{},rm:matchMedia('(prefers-reduced-motion: reduce)').matches};
const vis=()=>[...document.querySelectorAll('section[data-view]')].filter(s=>!s.classList.contains('vhide'));
const anc=id=>{const e=id&&document.getElementById(id);if(!e)return null;const r=e.getBoundingClientRect();
  return {vis:!e.closest('.vhide')&&e.getClientRects().length>0,open:!e.closest('details:not([open])'),top:Math.round(r.top),vh:innerHeight};};
const read=a=>{const st=vizNav.state,V=vis();return {v:st.v,t:st.t,hw:st.hw,tabs:[...new Set(V.map(s=>s.dataset.view+'/'+s.dataset.tab))],
  empty:V.filter(s=>(s.textContent||'').trim().length<40).map(s=>s.id||s.dataset.ops||'?'),n:V.length,url:location.hash,anchor:anc(a)};};
const has=vt=>!!document.querySelector('section[data-view="'+vt.split('/')[0]+'"][data-tab="'+vt.split('/')[1]+'"]');
out.have=Object.fromEntries(%s.map(vt=>[vt,has(vt)]));
for(const [h,a] of %s){
  location.hash='#obs/today';await wait(40);scrollTo(0,0);location.hash='#'+h;await wait(200);out.hash[h]=read(a);
  const p=h.split('/');if(p.length===2){vizNav.show('obs','today',false);await wait(40);scrollTo(0,0);vizNav.show(p[0],p[1]);await wait(200);out.show[h]=read(a);}}
location.hash='#obs/coming';await wait(150);
for(const b of [...document.querySelectorAll('section[data-ops="nr-ck"] [data-goto]')].slice(0,6)){const n0=window.__err.length;b.click();await wait(60);
  out.goto[b.dataset.goto]={err:window.__err.length-n0,v:vizNav.state.v,t:vizNav.state.t};}
document.getElementById('R').textContent=JSON.stringify(out);})();</script><pre id="R"></pre>"""


def judge(x, home, anchor, old, hw, have):
    """Reasons why one landing is wrong (empty = fine), and whether its anchor is still pending."""
    why, pending = [], False
    if f"{x.get('v')}/{x.get('t')}" != home: why.append(f"landed {x.get('v')}/{x.get('t')}")
    if x.get("url") != "#" + home: why.append(f"URL {x.get('url')}")
    if hw and x.get("hw") != hw: why.append(f"hw {x.get('hw')}")
    if not x.get("n"): why.append("no section")
    if x.get("empty"): why.append("empty: " + ",".join(x["empty"]))
    cut = [c for c in CUT if c in (x.get("tabs") or [])]
    if cut: why.append("cut content visible: " + ",".join(cut))
    a = x.get("anchor")
    if anchor and a:
        if not a["vis"]: why.append(f"#{anchor} hidden")
        elif not a["open"]: why.append(f"#{anchor} in a closed fold")
        elif not -5 <= a["top"] <= a["vh"]: why.append(f"#{anchor} not in view (top {a['top']})")
    else:
        pending = bool(anchor)
        if old and have.get(old) and old not in (x.get("tabs") or []): why.append(f"old content '{old}' not visible")
    return why, pending


def main():
    src = PAGE.read_text(encoding="utf-8")
    tmp = tempfile.mkdtemp(prefix="check_redirects_")
    page = src.replace("<head>", '<head><script>try{localStorage.setItem("obsOnOpen","false")}catch(e){}window.__err=[];'
                       'addEventListener("error",e=>__err.push(e.message));</script>', 1)
    olds = sorted({o for _, _, o, _, _ in HOMES if o})
    page = page.replace("</body>", PROBE % (json.dumps(olds), json.dumps([[h, v[1]] for h, v in OLD.items()])) + "</body>", 1)
    f = Path(tmp) / "probe.html"
    f.write_text(page, encoding="utf-8")
    dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--force-prefers-reduced-motion", "--window-size=1280,900",
                          "--virtual-time-budget=120000", "--dump-dom", f.as_uri()],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600).stdout
    m = re.search(r'<pre id="R">(.*?)</pre>', dom, re.S)
    if not m or not m.group(1).strip():
        print("no result from the page"); return 1
    r = json.loads(html.unescape(m.group(1)))
    bad, pend, n = 0, {}, 0
    print(f"{'old hash':18} {'lands on':16} {'hw':4} {'sections':8} result")
    for h, (home, anchor, old, hw) in OLD.items():
        x = r["hash"].get(h) or {}
        why, pending = judge(x, home, anchor, old, hw, r["have"])
        n += 1
        if h in r["show"]:   # the same link through vizNav.show(view, tab), as the page's own buttons do
            w2, _ = judge(r["show"][h], home, anchor, old, hw, r["have"])
            why += ["show(): " + w for w in w2]
            n += 1
        if pending: pend.setdefault(anchor, []).append(h)
        bad += bool(why)
        note = (" → #" + anchor + (" (pending)" if pending else "")) if anchor else ""
        print(f"{h:18} {str(x.get('v')) + '/' + str(x.get('t')):16} {str(x.get('hw') or ''):4} {x.get('n', 0):<8} {'OK' if not why else 'FAIL ' + '; '.join(why)}{note}")
    for g, x in r["goto"].items():
        ok = not x["err"] and (x["v"], x["t"]) == ("obs", "coming")
        bad += not ok
        print(f"cockpit data-goto={g:10} errors={x['err']} stays {x['v']}/{x['t']}: {'OK' if ok else 'FAIL'}")
    if not r.get("rm"):
        print("FAIL the browser did not report reduced motion: the in-view check needs it (scroll must not animate)"); bad += 1
    for a, hs in pend.items():
        print(f"anchor pending: #{a} is not on the page yet; {', '.join(hs)} land on the tab" + (" and show the old section" if any(OLD[h][2] for h in hs) else ""))
    print(f"routes tested: {n} ({len(OLD)} old hashes, {len(r['show'])} of them also through vizNav.show)")
    print("JS errors:", r["err"] or "none")
    bad += bool(r["err"])
    print("RESULT:", "PASS" if not bad else f"FAIL ({bad})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
