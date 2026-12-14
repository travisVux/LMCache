"""Data check for the CI cost tabs (Usage, Speed): the numbers the page shows = an independent recomputation from the raw tables.

The page computes its scorecard in the browser from the per-day data that build_report1130.py embeds. This check shares no
code with that builder: it reads the raw P1 export (jobs_all_30d.csv, gh_jobs_30d.csv, pr_30d.csv, ttg_30d.csv), recomputes
each number for the window the page opens with, and compares it with what the page reports (window.R11OV(), headless Chrome).
A number that differs by more than its tolerance fails the check, so a wrong aggregation never goes live unnoticed.

Usage:  python -I -X utf8 check_data.py        (exit 1 on any mismatch)
"""
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE.parents[1] / "06_PR_TO_CI_VISUAL.html"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
GPU_PIPES = ("k3-multiprocess-test", "k3-unit-tests")   # the two required GPU checks (the scope the Usage tab states)


def p1_dir():
    """Same choice as build_report1130.py: $R1130_P1, else P1_full, else the P1* export whose window ends latest."""
    out = HERE.parent
    if os.environ.get("R1130_P1"):
        return out / os.environ["R1130_P1"]
    if (out / "P1_full" / "window.json").exists():
        return out / "P1_full"
    c = [d for d in out.glob("P1*") if (d / "window.json").exists()]
    return max(c, key=lambda d: json.load(open(d / "window.json", encoding="utf-8")).get("until", ""))


def page_numbers():
    src = PAGE.read_text(encoding="utf-8")
    probe = ("<script>setTimeout(()=>{const e=document.createElement('pre');e.id='r11ovOut';"
             "try{e.textContent=JSON.stringify(window.R11OV())}catch(x){e.textContent=JSON.stringify({error:String(x)})}"
             "document.body.append(e);},3000);</script></body>")
    i = src.rindex("</body>")
    tmp = Path(tempfile.mkdtemp(prefix="check_data_")) / "page.html"
    tmp.write_text(src[:i] + probe + src[i + 7:], encoding="utf-8")
    out = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=15000", "--dump-dom", tmp.as_uri() + "#r1130/baseline"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300).stdout
    m = re.search(r'<pre id="r11ovOut">(.*?)</pre>', out, re.S)
    if not m:
        sys.exit("check_data: FAIL: the page did not report its numbers (window.R11OV missing or a JS error)")
    import html
    return json.loads(html.unescape(m.group(1)))


def pct(v, q):
    v = sorted(v)
    if not v:
        return None
    i = (len(v) - 1) * q
    lo = int(i)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def main():
    pg = page_numbers()
    if pg.get("error"):
        sys.exit("check_data: FAIL: " + pg["error"])
    a, b = pg["from"], pg["to"]
    p1 = p1_dir()
    rd = lambda n: list(csv.DictReader(open(p1 / n, encoding="utf-8")))   # noqa: E731
    fl = lambda v: float(v) if v not in ("", None) else None              # noqa: E731
    inw = lambda t: bool(t) and a <= t[:10] <= b                          # noqa: E731
    jobs = [r for r in rd("jobs_all_30d.csv") if r["is_pr"] == "1" and r["pipeline"] in GPU_PIPES and inw(r["build_created"])]
    # A first try = a job that started. Since 2026-12-09 Buildkite also reports jobs that end "failed" (exit -1) without
    # ever starting (no agent took them): they used no GPU and the page (build_report1130.py: `ran`) leaves them out,
    # so the count here must leave them out too. Counting them made n.passG differ by 4-5 and blocked every refresh.
    first = [r for r in jobs if r["started_at"] and not r["retry_source"] and r["state"] in ("passed", "failed", "timed_out")]
    q = [fl(r["queue_wait_min"]) for r in jobs if r["started_at"] and fl(r["queue_wait_min"]) is not None]
    gh = [r for r in rd("gh_jobs_30d.csv") if inw(r["suite_created"])]
    merged = [r for r in rd("pr_30d.csv") if inw(r["merged"])]
    ttg = [r for r in rd("ttg_30d.csv") if inw(r["merged_at"])]
    green = [fl(r["all_green_min"]) / 60 for r in ttg if fl(r["all_green_min"]) is not None]
    mine = {
        "gpuH": sum(fl(r["gpu_min"]) or 0 for r in jobs) / 60,
        "cpuH": sum(fl(r["exec_min"]) or 0 for r in gh) / 60,
        "merged": len(merged),
        "passG": 100 * sum(1 for r in first if r["state"] == "passed") / len(first) if first else None,
        "q50": pct(q, .5), "q90": pct(q, .9),
        "ttg": pct(green, .5), "ttg90": pct(green, .9),
        "ngN": sum(1 for r in ttg if r["not_green"]),
    }
    counts = {"passG": len(first), "q90": len(q), "ttg": len(green)}
    # tolerance: relative, for rounding in the embedded per-day data (tenths of a minute); counts must be exact
    tol = {"gpuH": .005, "cpuH": .005, "merged": 0, "passG": .002, "q50": .02, "q90": .02, "ttg": .02, "ttg90": .02, "ngN": 0}
    # minutes are shown to one decimal: a half-tenth of rounding is always allowed (2.352 shows as 2.4: 2% relative, but only 0.048 min)
    tol_abs = {"q50": .05, "q90": .05, "ttg": .05, "ttg90": .05}
    bad = []
    print(f"check_data: window {a} → {b} · raw tables {p1.name}")
    for k, v in mine.items():
        pv = pg.get(k)
        ok = v is not None and pv is not None and abs(pv - v) <= max(tol[k] * max(abs(v), 1e-9), tol_abs.get(k, 0)) + 1e-9
        print(f"  {'OK  ' if ok else 'FAIL'} {k:7} page {pv!r:>22}  raw {v!r}")
        if not ok:
            bad.append(k)
    for k, v in counts.items():
        pv = (pg.get("n") or {}).get(k)
        ok = pv == v
        print(f"  {'OK  ' if ok else 'FAIL'} n.{k:5} page {pv!r:>22}  raw {v!r}")
        if not ok:
            bad.append("n." + k)
    print("RESULT: " + ("PASS" if not bad else f"FAIL ({', '.join(bad)})"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
