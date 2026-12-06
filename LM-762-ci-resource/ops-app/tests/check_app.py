"""Check every view of the Release Desk: JS console errors at 1280 px, horizontal overflow at a real 390 px width, and
where each link lands.

Serves ops-app/dist/ (run backend/export_static.py first) on a free local port, then for each case:
  desktop: headless Chrome at 1280 px with console logging -> any error / uncaught exception
  mobile : a same-origin harness page holds the page in a 390 px iframe (headless Chrome cannot make a window narrower
           than ~518 px), measures scrollWidth and reads where the link landed (file, #view/tab, Usage GPU / CPU side).
Cases (content plan 2026-11-29):
  PAGES  the 11 destinations of the nav, opened on index.html
  SHELL  every link of the retired second nav (shell.html#...): shell.html redirects to index.html with the hash kept,
         and the page maps the old hash to its new home. A 404 or a wrong landing fails.
Run:  python -X utf8 tests/check_app.py [hash ...] [--lang vi|en] [--shot DIR]
Exit 1 when any view has a console error, overflows or lands on the wrong tab.
"""
import argparse
import functools
import http.server
import re
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
DIST = Path(__file__).resolve().parents[1] / "dist"
# index.html hash -> where it must land
PAGES = {h: h for h in ("obs/today", "obs/coming", "obs/weekly", "obs/release", "obs/overlap", "r1130/baseline", "r1130/flow", "obs/impact",
                        "gates/tiers", "cpu/tiers", "r1130/method")}
# old shell.html hash -> (page tab it must land on, Usage hardware side or None). The same 20 links the shell had, and no hash.
SHELL = {"": ("obs/today", None), "now": ("obs/today", None), "history": ("obs/release", None), "today": ("obs/today", None),
         "weekly": ("obs/weekly", None), "impact": ("obs/impact", None), "releases": ("obs/release", None), "trace": ("obs/release", None),
         "coming": ("obs/coming", None), "ci-cost/cpu": ("r1130/baseline", "cpu"), "ci-cost/gpu": ("r1130/baseline", "gpu"),
         "rebase-risk": ("obs/overlap", None), "gates/guide": ("gates/tiers", None), "gates/tiers": ("gates/tiers", None),
         "tests/cpu-overview": ("gates/tiers", None), "tests/cpu-explorer": ("cpu/tiers", None), "tests/gpu-overview": ("obs/impact", None),
         "tests/gpu-mindmap": ("gates/tiers", None), "r1130/baseline": ("r1130/baseline", None), "r1130/prs": ("r1130/baseline", None),
         "r1130/quality": ("r1130/method", None)}
HASHES = list(SHELL)
HARNESS = "check-harness.html"   # no leading "__": the server refuses those names
MISSING = set()
WIDTHS = (768, 1024)   # round 5 review G-04: the header must fit between a phone and a wide desktop too (EN and VI)
HARNESS_HTML = """<!doctype html><html><body style="margin:0"><iframe id="f" style="width:390px;height:1400px;border:0"></iframe><pre id="R"></pre>
<script>
const q=new URLSearchParams(location.search),f=document.getElementById('f');
if(+q.get('w'))f.style.width=(+q.get('w'))+'px';
try{localStorage.setItem('opsLang',q.get('lang'));localStorage.setItem('ciMapLang',q.get('lang'));}catch(e){}
f.src=(q.get('p')||'shell.html')+'#'+q.get('h');
const measure=d=>{const W=d.documentElement.clientWidth,o=[];d.querySelectorAll('body *').forEach(e=>{const b=e.getBoundingClientRect(),cs=d.defaultView.getComputedStyle(e);
 if(b.width&&b.right>W+1&&cs.position!=='fixed'&&cs.visibility!=='hidden'&&e.offsetParent!==null){const p=e.parentElement.getBoundingClientRect();if(p.right<=W+1)o.push(e.tagName.toLowerCase()+'.'+String(e.className).trim().split(/\\s+/)[0]+' +'+Math.round(b.right-W))}});
 return {W,S:d.documentElement.scrollWidth,o:o.slice(0,5)};};
let tm=0;f.onload=()=>{clearTimeout(tm);tm=setTimeout(()=>{const w=f.contentWindow,s=w.vizNav&&w.vizNav.state;   // shell.html redirects: the last load is the page
 document.getElementById('R').textContent=JSON.stringify({page:measure(f.contentDocument),file:w.location.pathname.split('/').pop()||'index.html',hash:w.location.hash.slice(1),hw:s?s.hw:null});},7000);};
</script></body></html>"""


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):   # the app server's refresh status API (server.py): idle, no run yet
            if self.path.split("?")[0] in ("/api/refresh/status", "/api/sync-status"):
                body = (b'{"running": false, "last": null, "progress": null}' if "refresh" in self.path else
                        b'{"sync_id": 1, "label": "check", "sync_status": "synced", "partial_errors": [], "in_sync": true}')
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

        def log_error(self, fmt, *a):   # a 404 of a file the page needs is a defect: report it
            MISSING.add(self.path.split("?")[0])
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def chrome(args, timeout=120):
    base = [CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--virtual-time-budget=15000"]
    return subprocess.run(base + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


# Chrome writes 'INFO:CONSOLE:1] "msg", source: url (line)' for every console call (console.error is INFO too)
CONSOLE = re.compile(r'CONSOLE[:(]\d+\)?\] "(.*?)", source: (\S+)')


def desktop(base, h, lang, shot, page="shell.html"):
    args = ["--enable-logging=stderr", "--v=0", "--window-size=1280,1400", "--dump-dom", f"{base}/{page}?lang={lang}#{h}"]
    out = chrome(args)
    # every console message counts: the shell and the page log nothing on a healthy load
    errs = [f"{m.group(1)[:160]} @ {m.group(2).split('/')[-1].split('?')[0]}" for m in CONSOLE.finditer(out.stderr)]
    if shot:
        chrome(["--hide-scrollbars", "--window-size=1280,1400", f"--screenshot={Path(shot) / ('d_' + h.replace('/', '_') + '.png')}",
                f"{base}/{page}#{h}"])
    return errs


def mobile(base, h, lang, shot, page="shell.html", width=390):
    """The page in an iframe `width` px wide (390 = phone; WIDTHS = tablet / half-width laptop window): overflow + landing."""
    url = f"{base}/{HARNESS}?h={h}&lang={lang}&p={page}" + ("" if width == 390 else f"&w={width}")
    size = f"--window-size={max(900, width + 40)},1500"
    out = chrome([size, "--dump-dom", url])
    m = re.search(r'<pre id="R">(.*?)</pre>', out.stdout, re.S)
    if shot:
        chrome(["--hide-scrollbars", size, f"--screenshot={Path(shot) / (('m_' if width == 390 else f'w{width}_') + h.replace('/', '_') + '.png')}", url])
    import json
    return json.loads(m.group(1).replace("&quot;", '"')) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hashes", nargs="*", default=HASHES)
    ap.add_argument("--lang", default="vi")
    ap.add_argument("--shot")
    ap.add_argument("--base", help="check a running server instead of dist/ (e.g. http://127.0.0.1:8765); "
                                   "needs --site: the folder that server serves, for the same-origin 390 px harness")
    ap.add_argument("--site", type=Path, help="with --base: the site folder behind that URL (e.g. releases/<CURRENT>/site)")
    a = ap.parse_args()
    global DIST
    if a.base:
        if not a.site:
            print("--base needs --site")
            return 1
        DIST = a.site
    if not (DIST / "shell.html").exists():
        print("run backend/export_static.py first")
        return 1
    (DIST / HARNESS).write_text(HARNESS_HTML, encoding="utf-8")
    if a.base:
        class _NoServer:
            def shutdown(self):
                pass
        srv, base = _NoServer(), a.base.rstrip("/")
    else:
        srv, base = serve()
    bad = 0
    try:
        # a hash given on the command line: an old shell link, else a hash of the page itself
        cases = [("shell.html", h, *SHELL[h]) if h in SHELL else ("index.html", h, PAGES.get(h), None) for h in a.hashes]
        if a.hashes == HASHES:   # the full run also opens every destination on the page itself
            cases += [("index.html", h, t, None) for h, t in PAGES.items()]
        for page, h, want, hw in cases:
            errs = desktop(base, h, a.lang, a.shot, page)
            mob = mobile(base, h, a.lang, a.shot, page)
            over, land = [], []
            x = (mob or {}).get("page")
            if x and x["S"] > x["W"]:
                over.append(f"page {x['S']}>{x['W']} {x['o']}")
            # the 11 destinations are also measured at the widths between phone and desktop (old shell links land on the same tabs)
            wide = {w: mobile(base, h, a.lang, a.shot, page, w) for w in (WIDTHS if page == "index.html" else ())}
            for w, r in wide.items():
                y = (r or {}).get("page")
                if y is None:
                    over.append(f"{w} px: no result")
                elif y["S"] > y["W"]:
                    over.append(f"{w} px: page {y['S']}>{y['W']} {y['o']}")
            if mob and mob["file"] != "index.html":
                land.append(f"stayed on {mob['file']}")
            if mob and want and mob["hash"] != want:
                land.append(f"landed #{mob['hash']}, want #{want}")
            if mob and hw and mob["hw"] != hw:
                land.append(f"Usage side {mob['hw']}, want {hw}")
            ok = not errs and mob is not None and not over and not land
            bad += not ok
            name = ("shell#" if page == "shell.html" else "index#") + h
            print(f"{name:26s} {'OK ' if ok else 'BAD'} console={len(errs)} mobile={'no result' if mob is None else ('overflow ' + '; '.join(over) if over else 'ok')}"
                  f"{' widths=' + '/'.join(str(w) for w in wide) if wide else ''}"
                  f" lands={'?' if mob is None else '#' + mob['hash']}{' ' + '; '.join(land) if land else ''}")
            for e in errs[:4]:
                print("    ", e)
    finally:
        srv.shutdown()
        miss = sorted(m for m in MISSING if not m.endswith("favicon.ico"))
        if miss:
            print("missing files (404):", ", ".join(miss))
            bad += 1
        (DIST / HARNESS).unlink(missing_ok=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
