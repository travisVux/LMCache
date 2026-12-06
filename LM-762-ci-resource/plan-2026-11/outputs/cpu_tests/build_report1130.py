"""CI Baseline (Jira LM-1130, tab #r1130/...): reproducible PR CI baseline over the full synced range of the ETL lake.

  python -I -X utf8 build_report1130.py    # analyse local data -> report1130.json -> rewrite the R1130 blocks
  R1130_P1=P1_2026-10-17 python ...         # another export folder
  R1130_SINCE=2026-11-01 R1130_UNTIL=2026-11-16 python ...   # narrow the range on purpose (until exclusive)

Inputs (local files only, an ETL export in P1 format; see the Reproduce tab):
  ../<P1_NAME>/  = $R1130_P1, else P1_full (etl.py window over the whole lake), else the P1* export that ends latest
  since / until / days come from the first and last PR build / check suite in the data (whole UTC days), not window.json.
  File names: jobs_all.csv, gh_jobs.csv, pr.csv, pr_commit.csv, ttg.csv, retry_events.csv, raw/builds*.json
  (older exports carry a _30d suffix, e.g. jobs_all_30d.csv: both are read), join_quality.json
  ../<P1_NAME>/raw/fail_signatures.json   evidence lines for failed-then-retried attempts
  report_data.json (weekly / monthly merges), ops_ci_24h.json + ops_hist/ (last 24 h, for tracking)
Units: GPU-min = job execution minutes x GPUs the job asks for. job-min = job execution minutes (one runner / agent).
Queue (waiting for an agent / runner) is never added to execution.
"""
import collections
import csv
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))


def _pick_p1():
    """The shared baseline folder (baseline.py): the same one the Optimal CI tab reads."""
    import baseline
    return baseline.pick()


P1_NAME = _pick_p1()
P1 = os.path.normpath(os.path.join(HERE, "..", P1_NAME))
sys.path.insert(0, P1)
from build_jobs_table import GPU as GPU_MAP, parse_label  # noqa: E402  (same GPU-per-workload map as the baseline)

PAGE = str(Path(__file__).resolve().parents[2] / "06_PR_TO_CI_VISUAL.html")
OUT = os.path.join(HERE, "report1130.json")
PIPES = {"k3-multiprocess-test": ["MP suite (k3-multiprocess-test)", "Bộ MP (k3-multiprocess-test)"],
         "k3-unit-tests": ["Unit tests (k3-unit-tests)", "Unit test (k3-unit-tests)"]}
CLS = {"infra": ["infrastructure (evidence in log)", "hạ tầng (có bằng chứng trong log)"],
       "test": ["test failed (evidence in log)", "test lỗi (có bằng chứng trong log)"],
       "config": ["code / config error", "lỗi code / cấu hình"],
       "unknown": ["unknown (no evidence)", "chưa rõ (không có bằng chứng)"]}
SIG = {"git": ["git checkout failed", "git checkout lỗi"], "network": ["network / download", "mạng / tải về"],
       "interrupted": ["job killed by a signal", "job bị kill bằng signal"], "agent_lost": ["agent / pod lost", "mất agent / pod"],
       "gpu_not_free": ["no free GPU", "không có GPU trống"], "gpu_memory": ["GPU out of memory", "GPU hết bộ nhớ"],
       "disk": ["disk full", "đầy ổ đĩa"], "registry": ["image registry", "registry image"],
       "not_implemented": ["test script missing for this engine", "thiếu script test cho engine này"],
       "perf_threshold": ["performance threshold missed", "trượt ngưỡng hiệu năng"], "test_assert": ["test assertion", "assert của test"],
       "test_failed": ["test reported failed", "test báo lỗi"], "engine_start": ["engine did not start", "engine không khởi động"],
       "none": ["no signature in log", "log không có dấu hiệu"], "no log read": ["log not read", "chưa đọc log"],
       "no_log": ["log not readable", "không đọc được log"], "GitHub logs not read": ["GitHub logs not read", "chưa đọc log GitHub"],
       "startup_failure": ["workflow startup failure", "workflow lỗi khởi động"]}


def pct(a, p):
    a = sorted(x for x in a if x is not None)
    return a[min(len(a) - 1, int(p * (len(a) - 1) + .5))] if a else None


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def r1(x):
    return None if x is None else round(x, 1)


def dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def mins(a, b):
    return None if not a or not b else (dt(b) - dt(a)).total_seconds() / 60


def pf(name):
    """Path of an export file. New exports drop the fixed-window suffix (jobs_all.csv); older ones have it (jobs_all_30d.csv).
    `name` is given without the suffix: 'jobs_all.csv', 'raw/builds.json'."""
    p = os.path.join(P1, name)
    if os.path.exists(p):
        return p
    b, e = os.path.splitext(name)
    return os.path.join(P1, f"{b}_30d{e}")


def csvr(name):
    p = pf(name)
    return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []


def data_range():
    """[since, until) from the data itself (baseline.data_range: the same rule Optimal CI uses)."""
    import baseline
    return baseline.data_range(P1)


def p5090(vals, k=1.0, nd=1):
    """p50 / p90 of vals scaled by k (e.g. 1/60 for hours)."""
    a = [v * k for v in vals if v is not None]
    rr = (lambda x: None if x is None else round(x, nd))
    return dict(p50=rr(pct(a, .5)), p90=rr(pct(a, .9)), n=len(a))


def hist_bins(vals, n=12, step=0.5):
    """equal-width bins up to the p95; everything above goes in the last bin."""
    if not vals:
        return None
    top = pct(vals, .95) or max(vals)
    w = max(top / n, step)
    w = round(w / step) * step or step
    bins = [dict(lo=round(i * w, 1), hi=round((i + 1) * w, 1), n=0) for i in range(n)]
    for v in vals:
        bins[min(n - 1, int(v // w))]["n"] += 1
    bins[-1]["open"] = True
    return dict(bins=bins, p50=r1(pct(vals, .5)), p90=r1(pct(vals, .9)), n=len(vals))


def union_min(iv):
    """minutes covered by the union of (start, end) datetime intervals: overlapping waits count once."""
    tot_s, cs, ce = 0.0, None, None
    for a, b in sorted(iv):
        if ce is None or a > ce:
            if ce is not None:
                tot_s += (ce - cs).total_seconds()
            cs, ce = a, b
        else:
            ce = max(ce, b)
    if ce is not None:
        tot_s += (ce - cs).total_seconds()
    return tot_s / 60


def sha12(path):
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()[:12]
    except OSError:
        return None


def lake_since():
    """Earliest partition day in etl/lake/state.db: start of the full-range sync (Reproduce, step 1)."""
    import sqlite3
    db = os.path.join(HERE, "..", "..", "..", "etl", "lake", "state.db")
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        d = con.execute("SELECT MIN(day) FROM partition WHERE day IS NOT NULL AND day <> ''").fetchone()[0]
        con.close()
        return (d or "")[:10] or None
    except sqlite3.Error:
        return None


def analyze():
    WIN = json.load(open(os.path.join(P1, "window.json"), encoding="utf-8"))
    since, until = data_range()   # from the data (min / max timestamp), not a fixed window
    inwin = lambda t: bool(t) and since <= t.replace(".000Z", "Z") < until if t else False
    days = (dt(until) - dt(since)).days
    window = [since[:10], (dt(until) - timedelta(days=1)).strftime("%Y-%m-%d")]
    jobs = [r for r in csvr("jobs_all.csv") if r["is_pr"] == "1" and inwin(r["build_created"])]
    ran = [r for r in jobs if r["started_at"]]
    by_id = {r["job_id"]: r for r in csvr("jobs_all.csv")}

    # ---------------- GPU baseline (Buildkite), per pipeline + together
    builds = {}
    for slug, fn in (("k3-multiprocess-test", "builds.json"), ("k3-unit-tests", "builds_k3-unit-tests.json")):
        p = pf(os.path.join("raw", fn))
        if os.path.exists(p):
            builds[slug] = [b for b in json.load(open(p, encoding="utf-8")) if b.get("pull_request") and inwin(b["created_at"])]
        else:   # expert review C1: the raw build file is missing, but every PR build is in the jobs CSV: count from there, never 0
            agg = {}
            for r in jobs:
                if r["pipeline"] != slug or not r["pr"]:
                    continue
                x = agg.setdefault(r["build_number"], dict(number=int(r["build_number"]), state=r["build_state"], created_at=r["build_created"],
                                                          finished_at=None, pull_request=dict(id=r["pr"]), _from="jobs_all.csv"))
                if r["finished_at"] and (x["finished_at"] or "") < r["finished_at"]:
                    x["finished_at"] = r["finished_at"]
            builds[slug] = list(agg.values())
    pipes = {}
    for slug, name in PIPES.items():
        rs = [r for r in ran if r["pipeline"] == slug]
        bs = builds.get(slug, [])
        by_pr = collections.defaultdict(set)
        gpr = collections.defaultdict(float)
        for b in bs:
            by_pr[str(b["pull_request"]["id"])].add(b["number"])
        for r in rs:
            gpr[r["pr"]] += f(r["gpu_min"]) or 0
        passed = [b for b in bs if b["state"] == "passed" and b.get("finished_at")]
        fin = [r for r in rs if r["state"] in ("passed", "failed", "timed_out")]
        first = [r for r in fin if not r["retry_source"]]
        gm = sum(f(r["gpu_min"]) or 0 for r in rs)
        pipes[slug] = dict(name=name, builds=len(bs), builds_ran=len({r["build_number"] for r in rs}), prs=len(by_pr), jobs=len(rs),
                           gpu_h=round(gm / 60, 1), gpu_h_day=round(gm / 60 / days, 1), job_h=round(sum(f(r["wall_min"]) or 0 for r in rs) / 60, 1),
                           builds_pr=p5090([len(v) for v in by_pr.values()], 1, 0), gpu_pr=p5090(list(gpr.values()), 1 / 60),
                           job_exec=p5090([f(r["wall_min"]) for r in fin]), job_queue=p5090([f(r["queue_wait_min"]) for r in rs]),
                           build_e2e=p5090([mins(b["created_at"], b["finished_at"]) for b in passed]),
                           build_run=p5090([mins(b["started_at"], b["finished_at"]) for b in passed if b.get("started_at")]),
                           first_fail_pct=round(100 * sum(r["state"] != "passed" for r in first) / len(first), 1) if first else None,
                           by_state=dict(collections.Counter(b["state"] for b in bs)))
    per_build = collections.defaultdict(float)
    for r in ran:
        per_build[(r["pipeline"], r["build_number"])] += f(r["gpu_min"]) or 0
    build_gpu = dict(mp_build_gpu_p50=r1(pct([v for (pl, _), v in per_build.items() if pl == "k3-multiprocess-test"], .5)),
                     unit_build_gpu_p50=r1(pct([v for (pl, _), v in per_build.items() if pl == "k3-unit-tests"], .5)))
    gpu_pr = collections.defaultdict(float)
    daily = collections.defaultdict(lambda: [0.0, 0.0])
    for r in ran:
        g = f(r["gpu_min"]) or 0
        gpu_pr[r["pr"]] += g
        daily[r["build_created"][:10]][1 if r["retried"] == "True" else 0] += g
    tot = sum(gpu_pr.values())
    dl = [(dt(since) + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days)]
    gpu = dict(window=window, days=days, gpu_h=round(tot / 60, 1), gpu_h_day=round(tot / 60 / days, 1), prs=len(gpu_pr),
               gpu_pr=p5090(list(gpu_pr.values()), 1 / 60), pipes=pipes,
               series=[dict(d=d, a=round(daily[d][0] / 60, 1), b=round(daily[d][1] / 60, 1)) for d in dl],
               pr_hist=hist_bins([v / 60 for v in gpu_pr.values()]),
               cancel_gpu_h=round(sum(f(r["gpu_min"]) or 0 for r in ran if r["state"] == "canceled") / 60, 1))

    # ---------------- what one PR costs: merged PRs (cost until merge) or all PRs. Two separate charts:
    #   run time   = GPU-h (job run time x GPUs)
    #   queue time = wall-clock hours the PR had at least one job waiting for an agent (Buildkite runnable_at -> started_at).
    # The jobs of a build (and the MP + unit builds of one push) wait side by side: their waits are merged as time
    # intervals per PR, never added up (adding would count the same hour once per waiting job). No GPU factor: GPUs are not held while waiting.
    merged_prs = {r["pr"] for r in csvr("pr.csv") if r.get("merged")}
    waits = collections.defaultdict(list)
    for r in ran:
        if r["runnable_at"]:
            waits[r["pr"]].append((dt(r["runnable_at"]), dt(r["started_at"])))
    pr_wait = {pr: union_min(waits.get(pr, [])) for pr in gpu_pr}   # minutes

    def cost_views(d, step):
        out = {}
        for sc, keep in (("merged", lambda k: k in merged_prs), ("all", lambda k: True)):
            vals = [v / 60 for k, v in d.items() if keep(k)]
            out[sc] = dict(hist=hist_bins(vals, step=step), stats=p5090(vals, 1, 1), total=round(sum(vals), 1), prs=len(vals))
        return out
    gpu["views"] = cost_views(gpu_pr, 0.5)
    gpu["wait_views"] = cost_views(pr_wait, 0.5)

    # ---------------- CPU baseline (GitHub Actions jobs on PR commits)
    gj = [r for r in csvr("gh_jobs.csv") if inwin(r["suite_created"])]
    for r in gj:
        r["x"] = f(r["exec_min"]) or 0.0
    # runner queue per job from the REST jobs API (fetch_gh_job_queue.py): created_at (job queued, after its `needs:`) -> started_at.
    # Matched to the GraphQL check run by (run id, job name, started_at); copies of a job in a later re-run attempt (started < created) are not used.
    rq_path = pf(os.path.join("raw", "gh_run_jobs.jsonl"))
    created = {}
    fetched_runs = set()
    if os.path.exists(rq_path):
        for line in open(rq_path, encoding="utf-8"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            fetched_runs.add(str(o["run_id"]))
            for j in o["jobs"]:
                if j.get("created_at") and j.get("started_at") and j["started_at"] >= j["created_at"]:
                    created[(str(o["run_id"]), j["name"], j["started_at"])] = j["created_at"]
                    created.setdefault((str(o["run_id"]), None, j["started_at"]), j["created_at"])
    for r in gj:
        rid = r["run_url"].rstrip("/").rsplit("/", 1)[1]
        c = created.get((rid, r["job"], r["started"])) or created.get((rid, None, r["started"]))
        r["ca"] = c
        r["q"] = mins(c, r["started"]) if c else None
    gj_runs = {r["run_url"] for r in gj}
    q_cov = dict(runs=len(gj_runs), runs_fetched=sum(1 for u in gj_runs if u.rstrip("/").rsplit("/", 1)[1] in fetched_runs),
                 jobs=len(gj), jobs_matched=sum(1 for r in gj if r["q"] is not None))
    q_ok = q_cov["runs"] and q_cov["runs_fetched"] / q_cov["runs"] >= 0.98
    cpr = collections.defaultdict(float)
    runs_pr = collections.defaultdict(set)
    cday = collections.defaultdict(lambda: [0.0, 0.0])
    wf = collections.defaultdict(lambda: dict(min=0.0, jobs=0, rerun=0, rerun_min=0.0, ex=[], sd=[], rq=[], runs=set()))
    for r in gj:
        wf[r["workflow"]]["rq"].append(r["q"])
    for r in gj:
        cpr[r["pr"]] += r["x"]
        runs_pr[r["pr"]].add(r["run_url"])
        cday[r["suite_created"][:10]][1 if r["replaced"] == "1" else 0] += r["x"]
        w = wf[r["workflow"]]
        w["min"] += r["x"]; w["jobs"] += 1; w["runs"].add(r["run_url"])
        w["ex"].append(r["x"]); w["sd"].append(f(r["start_delay_min"]))
        if r["replaced"] == "1":
            w["rerun"] += 1; w["rerun_min"] += r["x"]
    ctot = sum(cpr.values())
    rer = sum(r["x"] for r in gj if r["replaced"] == "1")
    cq = [r for r in gj if r["job"] == "Check code quality"]
    pcs = csvr("pr_commit.csv")
    push_pr = collections.Counter(r["pr"] for r in pcs if inwin(r["first_ci_at"]) and int(r["gha_jobs"] or 0) + int(r["mp_builds"] or 0) + int(r["unit_builds"] or 0) > 0)
    # round 2 G3: runner class split (job name says "macos" / "windows"; the rest runs on Linux), for per-class $ rates
    os_min = collections.Counter()
    for r in gj:
        n = (r["job"] or "").lower()
        os_min["macOS" if "macos" in n else "Windows" if "windows" in n else "Linux"] += r["x"]
    cpu = dict(job_h=round(ctot / 60, 1), job_h_day=round(ctot / 60 / days, 1), jobs=len(gj), runs=len({r["run_url"] for r in gj}), prs=len(cpr),
               os_h={k: round(v / 60, 1) for k, v in os_min.items()},
               job_pr=p5090(list(cpr.values()), 1 / 60), runs_pr=p5090([len(v) for v in runs_pr.values()], 1, 0),
               pushes_pr=p5090(list(push_pr.values()), 1, 0),
               exec_all=p5090([r["x"] for r in gj]), delay_all=p5090([f(r["start_delay_min"]) for r in gj]),
               exec_cq=p5090([r["x"] for r in cq]), delay_cq=p5090([f(r["start_delay_min"]) for r in cq]),
               queue_cq=p5090([r["q"] for r in cq]) if q_ok else None, queue_all=p5090([r["q"] for r in gj]) if q_ok else None, queue_cov=q_cov,
               rerun_h=round(rer / 60, 1), rerun_share=round(100 * rer / ctot, 1) if ctot else None, rerun_jobs=sum(1 for r in gj if r["replaced"] == "1"),
               series=[dict(d=d, a=round(cday[d][0] / 60, 1), b=round(cday[d][1] / 60, 2)) for d in dl],
               workflows=sorted([dict(name=k, job_h=round(v["min"] / 60, 1), share=round(100 * v["min"] / ctot, 1) if ctot else 0, jobs=v["jobs"], runs=len(v["runs"]),
                                      exec=p5090(v["ex"]), delay=p5090(v["sd"]), queue=p5090(v["rq"]) if q_ok else None,
                                      rerun=v["rerun"], rerun_h=round(v["rerun_min"] / 60, 1)) for k, v in wf.items()],
                                key=lambda x: -x["job_h"]),
               pr_hist=hist_bins([v / 60 for v in cpr.values()], step=0.5))
    cpu["views"] = cost_views(cpr, 0.5)
    if q_ok:   # queue time per PR = union of the runner waits of all its jobs (all workflows run side by side)
        cw = collections.defaultdict(list)
        for r in gj:
            if r["q"] is not None:
                cw[r["pr"]].append((dt(r["ca"]), dt(r["started"])))
        cpu["wait_views"] = cost_views({pr: union_min(cw.get(pr, [])) for pr in cpr}, 0.5)

    # ---------------- time to green (merged PRs) + merges per week / month
    tt = csvr("ttg.csv")
    mp_ran_builds = {r["build_number"] for r in by_id.values() if r["pipeline"] == "k3-multiprocess-test" and r["started_at"]}
    for r in tt:
        for k in ("dco_min", "quality_min", "unit_min", "mp_min", "all_green_min", "wait_for_full_label_min", "mp_exec_min", "mp_queue_min", "merge_after_green_min", "pr_open_to_merge_h"):
            r[k] = f(r[k])
        r["cpu_min"] = max(r["dco_min"], r["quality_min"]) if r["dco_min"] is not None and r["quality_min"] is not None else None
        # round 5 D4: did the k3-multiprocess-test build that turned the required check green run any test job?
        # 1 = it has a job that started (jobs_all.csv), 0 = no job row ran (the check went green without tests), None = no build known
        mb = re.search(r"/builds/(\d+)", r.get("mp_build") or "")
        r["mp_ran"] = (1 if mb.group(1) in mp_ran_builds else 0) if mb else None
    green = [r for r in tt if r["all_green_min"] is not None]
    lab = [r for r in green if (r["wait_for_full_label_min"] or 0) > 1]
    comp = lambda k, en, vi, rows=green, scale=1 / 60: dict(key=k, label=[en, vi], note=NOTE.get(k), **p5090([r[k] for r in rows], scale))
    NOTE = {"cpu_min": ["DCO + Check code quality", "DCO + Check code quality"],
            "wait_for_full_label_min": ["Only PRs whose 'full' label came after the last push", "Chỉ PR được gắn 'full' sau lần push cuối"],
            "mp_queue_min": ["MP build created → started", "Build MP tạo → bắt đầu"], "mp_exec_min": ["MP build started → finished", "Build MP bắt đầu → xong"],
            "merge_after_green_min": ["All checks green → merge", "Mọi check xanh → merge"]}
    ttg = dict(n=len(tt), green=len(green), not_green=[dict(pr=r["pr"], missing=r["not_green"]) for r in tt if r["not_green"]],
               all=p5090([r["all_green_min"] for r in green], 1 / 60), hist=hist_bins([r["all_green_min"] / 60 for r in green], step=1),
               label_n=len(lab), label_share=round(100 * len(lab) / len(green)) if green else None,
               comps=[comp("cpu_min", "CPU checks green", "Check CPU xanh"),
                      comp("unit_min", "k3-unit-tests green", "k3-unit-tests xanh"),
                      comp("mp_min", "k3-multiprocess-test green", "k3-multiprocess-test xanh"),
                      comp("wait_for_full_label_min", "↳ wait for 'full' label", "↳ chờ nhãn 'full'", lab),
                      comp("mp_queue_min", "↳ MP build queued", "↳ build MP chờ chạy"),
                      comp("mp_exec_min", "↳ MP build running", "↳ build MP chạy"),
                      comp("merge_after_green_min", "Green → merged", "Xanh → merge")],
               open_to_merge=p5090([r["pr_open_to_merge_h"] for r in tt], 1),
               no_label=p5090([r["all_green_min"] for r in green if (r["wait_for_full_label_min"] or 0) <= 1], 1 / 60))
    RD = json.load(open(os.path.join(HERE, "report_data.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "report_data.json")) else {}
    mp_ = [x for x in RD.get("merged_prs") or [] if x.get("m")]
    wk, mo = collections.defaultdict(list), collections.defaultdict(list)
    for x in mp_:
        m = dt(x["m"])
        lat = (m - dt(x["c"])).total_seconds() / 3600 if x.get("c") else None
        wk[(m - timedelta(days=m.weekday())).strftime("%Y-%m-%d")].append(lat)
        mo[m.strftime("%Y-%m")].append(lat)
    rd_end = RD.get("end") or ""
    mk = lambda d, k, full: dict(k=k, n=len(d[k]), p50=r1(pct(d[k], .5)), p90=r1(pct(d[k], .9)), partial=not full)
    # review C8: a week is complete when its LAST day (start + 6) is inside the window (rd_end is the last day, inclusive)
    weeks = [mk(wk, k, (dt(k + "T00:00:00Z") + timedelta(days=6)).strftime("%Y-%m-%d") <= rd_end[:10]) for k in sorted(wk)]
    months = [mk(mo, k, k < rd_end[:7]) for k in sorted(mo)]
    if weeks and weeks[0]["k"] < (RD.get("start") or ""):
        weeks[0]["partial"] = True
    if months and months[0]["k"] < (RD.get("start") or "")[:7] + "x" and (RD.get("start") or "")[8:10] != "01":
        months[0]["partial"] = True
    merges = dict(weeks=weeks, months=months, start=RD.get("start"), end=rd_end, window_n=len(tt),
                  window_lat=p5090([r["pr_open_to_merge_h"] for r in tt], 1))

    # ---------------- retry: first attempt failed, then the same work ran again
    ev = csvr("retry_events.csv")
    for e in ev:
        e["lost"] = f(e["lost_gpu_min"]) if e["system"] == "Buildkite" else f(e["lost_min"])
    def first_att(rows_):
        out = collections.defaultdict(lambda: [0, 0])
        for k, ok in rows_:
            out[k][0] += 1
            out[k][1] += 0 if ok else 1
        return out
    den = first_att(((("Buildkite", r["pipeline"], r["workload"]), r["state"] == "passed") for r in ran
                     if r["state"] in ("passed", "failed", "timed_out") and not r["retry_source"]))
    den.update(first_att(((("GitHub Actions", r["workflow"], r["step"]), r["conclusion"] == "SUCCESS") for r in gj
                          if r["attempt"] == "1" and r["conclusion"] in ("SUCCESS", "FAILURE", "TIMED_OUT", "STARTUP_FAILURE"))))
    steps = collections.defaultdict(lambda: dict(n=0, ok=0, again=0, lost=0.0, cls=collections.Counter(), kinds=collections.Counter()))
    for e in ev:
        for st in e["step"].split(","):
            k = (e["system"], e["pipeline"], st)
            s = steps[k]
            s["n"] += 1
            s["ok"] += e["then"] == "passed"
            s["again"] += e["then"] in ("failed", "failure", "timed_out")
            s["lost"] += (e["lost"] or 0) / max(1, len(e["step"].split(",")))
            s["cls"][e["cls"]] += 1
            s["kinds"][e["kind"]] += 1
    step_rows = []
    for (sy, pl, st), s in steps.items():
        d = den.get((sy, pl, st), [0, 0])
        step_rows.append(dict(system=sy, pipeline=pl, step=st, first=d[0], first_fail=d[1], fail_pct=round(100 * d[1] / d[0], 1) if d[0] else None,
                              n=s["n"], ok=s["ok"], again=s["again"], lost_h=round(s["lost"] / 60, 1), unit="GPU-h" if sy == "Buildkite" else "CPU-h",
                              cls=dict(s["cls"]), kinds=dict(s["kinds"])))
    step_rows.sort(key=lambda x: (x["system"] != "Buildkite", -x["lost_h"]))
    bycls = {}
    for c in CLS:
        es = [e for e in ev if e["cls"] == c]
        bycls[c] = dict(n=len(es), ok=sum(e["then"] == "passed" for e in es),
                        gpu_h=round(sum(e["lost"] or 0 for e in es if e["system"] == "Buildkite") / 60, 1),
                        cpu_h=round(sum(e["lost"] or 0 for e in es if e["system"] != "Buildkite") / 60, 1))
    sigs = collections.defaultdict(lambda: dict(n=0, cls="", line="", gpu=0.0))
    for e in ev:
        s = sigs[e["evidence"]]
        s["n"] += 1; s["cls"] = e["cls"]; s["gpu"] += (e["lost"] or 0) if e["system"] == "Buildkite" else 0
        if e["evidence_line"] and not s["line"]:
            s["line"] = e["evidence_line"]
    bk_ev = [e for e in ev if e["system"] == "Buildkite"]
    gh_ev = [e for e in ev if e["system"] != "Buildkite"]
    retry = dict(n=len(ev), bk=len(bk_ev), gh=len(gh_ev), ok=sum(e["then"] == "passed" for e in ev),
                 bk_ok=sum(e["then"] == "passed" for e in bk_ev), gh_ok=sum(e["then"] == "passed" for e in gh_ev),
                 gpu_h=round(sum(e["lost"] or 0 for e in bk_ev) / 60, 1), cpu_h=round(sum(e["lost"] or 0 for e in gh_ev) / 60, 1),
                 share_gpu=round(100 * sum(e["lost"] or 0 for e in bk_ev) / tot, 1) if tot else None,
                 kinds=dict(collections.Counter(e["kind"] for e in ev)), auto=sum(1 for e in ev if e["retry_type"] == "automatic"),
                 bycls=bycls, steps=step_rows[:40],
                 sigs=sorted([dict(sig=k, name=SIG.get(k, [k, k]), cls=v["cls"], n=v["n"], gpu_h=round(v["gpu"] / 60, 1), line=v["line"]) for k, v in sigs.items()], key=lambda x: -x["n"]),
                 per_day_gpu=round(sum(e["lost"] or 0 for e in bk_ev) / 60 / days, 2))
    # queued time of the failed attempts that ran again (Buildkite job retries); "lost" above is run time only
    # expert review C4: queued time is latency, not GPU use (GPUs are not held while a job waits): wall-clock hours, no GPU factor
    # round 2 G7: the same job set as gpu_h above = the FIRST tries that failed and were retried (retries_count 0);
    # before, the queue summed every retried failed try (later tries included), a different population
    qset = [r for r in ran if r["retried"] == "True" and r["state"] in ("failed", "timed_out") and (r.get("retries_count") or "0") == "0"]
    retry["gpu_h_queue_add"] = round(sum((f(r["queue_wait_min"]) or 0) for r in qset) / 60, 1)
    retry["queue_jobs"] = len(qset)
    retry["queue_gpu_h"] = round(sum(f(r["gpu_min"]) or 0 for r in qset) / 60, 1)  # cross-check: should match gpu_h
    # retries that never pass: every attempt of the same work (pipeline, PR, commit, job label) across job retries and new builds
    sig_by_job = {}
    sp = os.path.join(P1, "raw", "fail_signatures.json")
    if os.path.exists(sp):
        sig_by_job = json.load(open(sp, encoding="utf-8"))
    chains = collections.defaultdict(list)
    for r in ran:
        if r["state"] in ("passed", "failed", "timed_out"):
            chains[(r["pipeline"], r["pr"], r["commit"], r["label"])].append(r)
    tb = {k: dict(tries=k, passed=0, never=0, gpu_never=0.0, gpu_never_q=0.0, hours=[]) for k in (1, 2, 3, 4, 5)}
    top = collections.defaultdict(lambda: dict(chains=0, tries=0, gpu=0.0, gpu_q=0.0, hours=[], sig=collections.Counter(), cls=collections.Counter(), prs=set()))
    for key, rs in chains.items():
        rs.sort(key=lambda r: r["started_at"])
        n, ok = len(rs), any(r["state"] == "passed" for r in rs)
        b = tb[min(n, 5)]
        if ok:
            b["passed"] += 1
            continue
        g = sum(f(r["gpu_min"]) or 0 for r in rs)
        gq = sum((f(r["queue_wait_min"]) or 0) for r in rs)   # queued minutes, wall clock (C4), reported apart from GPU
        hrs = (mins(rs[0]["started_at"], rs[-1]["finished_at"] or rs[-1]["started_at"]) or 0) / 60
        b["never"] += 1; b["gpu_never"] += g; b["gpu_never_q"] += gq; b["hours"].append(hrs)
        if n >= 2:
            t = top[(key[0], rs[0]["workload"] or key[3])]
            t["chains"] += 1; t["tries"] += n; t["gpu"] += g; t["gpu_q"] += gq; t["hours"].append(hrs); t["prs"].add(key[1])
            for r in rs:
                sg = sig_by_job.get(r["job_id"])
                if sg:
                    t["sig"][sg.get("sig")] += 1; t["cls"][sg.get("cls")] += 1
    NONRETRY = ("config", "test")   # the same failure on every try: retrying does not help (infra = may pass on retry)
    tops = []
    for (pl, wl), t in top.items():
        cls = t["cls"].most_common(1)[0][0] if t["cls"] else "unknown"
        sig = t["sig"].most_common(1)[0][0] if t["sig"] else None
        tops.append(dict(pipeline=pl, workload=wl, chains=t["chains"], tries=t["tries"], prs=len(t["prs"]), gpu_h=round(t["gpu"] / 60, 1),
                         gpu_h_q=round(t["gpu_q"] / 60, 1), hours=p5090(t["hours"], 1, 1), sig=sig, sig_name=SIG.get(sig, [sig, sig]) if sig else None,
                         cls=cls, nonretry=cls in NONRETRY))
    tops.sort(key=lambda x: -x["gpu_h"])
    multi = [b for k, b in tb.items() if k >= 2]
    retry["never"] = dict(
        bins=[dict(tries=b["tries"], passed=b["passed"], never=b["never"], gpu_h=round(b["gpu_never"] / 60, 1), gpu_h_q=round(b["gpu_never_q"] / 60, 1),
                   hours=p5090(b["hours"], 1, 1)) for b in tb.values()],
        top=tops[:15], chains=sum(b["never"] for b in multi), gpu_h=round(sum(b["gpu_never"] for b in multi) / 60, 1),
        gpu_h_q=round(sum(b["gpu_never_q"] for b in multi) / 60, 1),
        nonretry_gpu_h=round(sum(t["gpu_h"] for t in tops if t["nonretry"]), 1), nonretry_chains=sum(t["chains"] for t in tops if t["nonretry"]))

    # ---------------- per PR (all PRs with CI in the window) + their commits
    prs = csvr("pr.csv")
    ttg_by = {r["pr"]: r for r in tt}
    com = collections.defaultdict(list)
    for r in pcs:
        if not inwin(r["first_ci_at"]):
            continue
        bn = lambda u: int(u.rsplit("/", 1)[1]) if u else 0
        com[r["pr"]].append([r["commit"], r["first_ci_at"][:16].replace("T", " "), int(r["gha_workflow_runs"]), f(r["gha_job_min"]), int(r["gha_rerun_jobs"]),
                             int(r["mp_builds"]), int(r["unit_builds"]), f(r["gpu_min"]), int(r["bk_retried_jobs"]), bn(r["last_mp_build"]), bn(r["last_unit_build"])])
    prow = []
    for r in prs:
        if r["pr"] not in com:
            continue
        t = ttg_by.get(r["pr"])
        prow.append([int(r["pr"]), r["author"], (r["merged"] or "")[:10], int(r["pushes_with_ci"]), int(r["gha_workflow_runs"]), f(r["gha_job_min"]),
                     int(r["gha_rerun_jobs"]), int(r["mp_builds"]), int(r["unit_builds"]), f(r["gpu_min"]), int(r["bk_retried_jobs"]),
                     int(r["mp_same_commit_retriggers"]) + int(r["unit_same_commit_retriggers"]), r1(t["all_green_min"] / 60) if t and t["all_green_min"] is not None else None,
                     t["commit"] if t else ""])
    prow.sort(key=lambda x: -(x[9] or 0))

    # ---------------- data quality + reproducibility
    Q = json.load(open(os.path.join(P1, "join_quality.json"), encoding="utf-8")) if os.path.exists(os.path.join(P1, "join_quality.json")) else {}
    G = None
    ctx = collections.Counter()
    gp = pf(os.path.join("raw", "gh_checks.json"))
    if os.path.exists(gp):
        G = json.load(open(gp, encoding="utf-8"))
        for p in G["prs"]:
            for c in p["commit_nodes"]:
                for x in (c.get("status") or {}).get("contexts", []):
                    if inwin(x["createdAt"]):
                        ctx[(x["context"].replace("buildkite/", ""), bool(x["isRequired"]))] += 1
    other = sorted([dict(name=k[0], n=v) for k, v in ctx.items() if not k[1]], key=lambda x: -x["n"])
    inputs = []
    RAW = ("raw/builds.json", "raw/builds_k3-unit-tests.json", "raw/gh_checks.json", "raw/gh_run_jobs.jsonl")
    for rel in ("window.json",) + RAW + ("raw/fail_signatures.json", "jobs_all.csv", "gh_jobs.csv", "pr_commit.csv", "pr.csv", "ttg.csv", "retry_events.csv"):
        p = pf(rel)
        if os.path.exists(p):
            inputs.append(dict(path=f"outputs/{P1_NAME}/" + os.path.relpath(p, P1).replace(os.sep, "/"), sha=sha12(p), kb=round(os.path.getsize(p) / 1024),
                               made=datetime.fromtimestamp(os.path.getmtime(p), timezone.utc).strftime("%Y-%m-%d %H:%M")))
    # round 2 G5: say which raw API payloads are NOT on this host, and pin the code version of the numbers
    raw_missing = [f"outputs/{P1_NAME}/" + rel for rel in RAW if not os.path.exists(pf(rel))]
    code = []
    for rel, p in (("outputs/cpu_tests/build_report1130.py", os.path.abspath(__file__)), ("../etl/etl.py", os.path.join(HERE, "..", "..", "..", "etl", "etl.py"))):
        if os.path.exists(p):
            code.append(dict(path=rel, sha=sha12(p), kb=round(os.path.getsize(p) / 1024),
                             made=datetime.fromtimestamp(os.path.getmtime(p), timezone.utc).strftime("%Y-%m-%d %H:%M")))
    sigf = json.load(open(os.path.join(P1, "raw", "fail_signatures.json"), encoding="utf-8")) if os.path.exists(os.path.join(P1, "raw", "fail_signatures.json")) else {}
    quality = dict(Q, other_pipelines=other, inputs=inputs, raw_missing=raw_missing, code=code, gh_made=(G or {}).get("made"), fail_logs=len(sigf),
                   gh_made_latest=(G or {}).get("made_latest"), required_seen=_required_seen(G),   # E9 / E10 (review round 5)
                   gpu_map={k: v for k, v in GPU_MAP.items()}, orphans=len((G or {}).get("orphan_commits") or {}),
                   unfinished=sum(1 for bs in builds.values() for b in bs if b["state"] in ("running", "scheduled", "creating", "canceling", "failing")))

    # ---------------- tracking: last 24 h of the same sources, same units
    track = None
    O = json.load(open(os.path.join(HERE, "ops_ci_24h.json"), encoding="utf-8")) if os.path.exists(os.path.join(HERE, "ops_ci_24h.json")) else None
    if O:
        first_ = min((r["created_at"] for r in O.get("gha") or [] if r.get("created_at")), default=O.get("since"))
        span = max(1.0, (dt(O["at"]) - dt(first_)).total_seconds() / 3600) if O.get("at") and first_ else 24.0
        k = 24 / span
        jm = lambda j: max(0.0, mins(j.get("started_at"), j.get("finished_at") or j.get("completed_at")) or 0.0)
        def gpus(slug, name):
            if slug == "k3-unit-tests":
                return 1 if "Unit Tests" in (name or "") else None
            return GPU_MAP.get(parse_label(name or "")[0])
        now = {}
        for slug in PIPES:
            bs = [b for b in O.get("bk") or [] if (b.get("pipeline") or {}).get("slug") == slug and b.get("pull_request")]
            js = [(j, gpus(slug, j.get("name"))) for b in bs for j in b.get("jobs") or [] if j.get("type") == "script" and j.get("started_at")]
            js = [(j, g) for j, g in js if g is not None]
            now[slug] = dict(builds=len(bs), gpu=sum(jm(j) * g for j, g in js), retried=sum(jm(j) * g for j, g in js if j.get("retried")),
                             failed=sum(jm(j) * g for j, g in js if j.get("state") in ("failed", "timed_out")), n_ret=sum(1 for j, g in js if j.get("retried")),
                             n_fail=sum(1 for j, g in js if j.get("state") in ("failed", "timed_out")),
                             q=[mins(j.get("runnable_at") or j.get("scheduled_at"), j["started_at"]) for j, g in js if g])
        gh = [r for r in O.get("gha") or [] if (r.get("event") or "").startswith("pull_request")]
        gjs = [(r, j) for r in gh for j in r.get("jobs") or [] if j.get("started_at") and j.get("conclusion") not in ("skipped", None)]
        c_tot = sum(jm(j) for r, j in gjs)
        c_rer = sum(jm(j) for r, j in gjs if (j.get("run_attempt") or 1) > 1)
        cq_now = [jm(j) for r, j in gjs if j.get("name") == "Check code quality"]
        b_ret = sum(e["lost"] or 0 for e in bk_ev if e["kind"] == "job retry") / days
        b_fail = sum(f(r["gpu_min"]) or 0 for r in ran if r["state"] in ("failed", "timed_out")) / days
        n_ret = sum(v["n_ret"] for v in now.values())
        n_fail = sum(v["n_fail"] for v in now.values())
        rows = []
        for slug, v in now.items():
            sh = "MP" if slug == "k3-multiprocess-test" else "Unit"
            rows.append(dict(key=f"gpu_{sh}", label=[f"{sh} PR GPU-min per day", f"Phút GPU {sh} của PR mỗi ngày"], base=round(pipes[slug]["gpu_h_day"] * 60), now=round(v["gpu"] * k), unit="GPU-min", better="down"))
            rows.append(dict(key=f"builds_{sh}", label=[f"{sh} PR builds per day", f"Build {sh} của PR mỗi ngày"], base=round(pipes[slug]["builds"] / days, 1), now=round(v["builds"] * k, 1), unit="", better="down"))
        rows += [dict(key="retry_gpu", label=["Retried GPU-min per day (MP + Unit)", "Phút GPU bị chạy lại mỗi ngày (MP + Unit)"], base=round(b_ret), now=round(sum(v["retried"] for v in now.values()) * k), unit="GPU-min", better="down"),
                 dict(key="failed_gpu", label=["Failed GPU-min per day (MP + Unit)", "Phút GPU lỗi mỗi ngày (MP + Unit)"], base=round(b_fail), now=round(sum(v["failed"] for v in now.values()) * k), unit="GPU-min", better="down"),
                 dict(key="queue_p50", label=["Queue wait per GPU job (median)", "Chờ queue mỗi job GPU (trung vị)"], base=pipes["k3-multiprocess-test"]["job_queue"]["p50"], now=r1(pct(now["k3-multiprocess-test"]["q"], .5)), unit="min", better="down"),
                 dict(key="queue_p90", label=["Queue wait per GPU job (p90)", "Chờ queue mỗi job GPU (p90)"], base=pipes["k3-multiprocess-test"]["job_queue"]["p90"], now=r1(pct(now["k3-multiprocess-test"]["q"], .9)), unit="min", better="down"),
                 dict(key="cpu_jobmin", label=["CPU job-min per day (GitHub Actions, PRs)", "Phút job CPU mỗi ngày (GitHub Actions, PR)"], base=round(cpu["job_h_day"] * 60), now=round(c_tot * k), unit="job-min", better="down"),
                 dict(key="cpu_rerun", label=["CPU re-run share of job-min", "Tỉ lệ chạy lại trên phút job CPU"], base=cpu["rerun_share"], now=round(100 * c_rer / c_tot, 1) if c_tot else None, unit="%", better="down"),
                 dict(key="cq_exec", label=["Check code quality run time (median)", "Thời gian chạy Check code quality (trung vị)"], base=cpu["exec_cq"]["p50"], now=r1(pct(cq_now, .5)), unit="min", better="down")]
        track = dict(at=O.get("at"), span_h=round(span, 1), n_retried=n_ret, n_failed=n_fail, rows=rows, no_bk=not O.get("bk"))
        if not O.get("bk"):   # GitHub-only collect (no Buildkite token): GPU "now" would read 0, which is not a measurement
            for r_ in rows:
                if not r_["key"].startswith("cpu_") and r_["key"] != "cq_exec":
                    r_.update(now=None, na=["n/a: no Buildkite data in this collect (no token)", "không áp dụng: lần thu thập này không có dữ liệu Buildkite (thiếu token)"])
        if n_ret == 0 and n_fail:
            for r_ in rows:
                if r_["key"] == "retry_gpu":
                    r_.update(now=None, na=["n/a: no job carries the 'retried' flag in this window", "không áp dụng: không job nào có cờ 'retried' trong khung này"])
    hist = []
    hd = os.path.join(HERE, "ops_hist")
    if os.path.isdir(hd):
        for fn in sorted(os.listdir(hd)):
            h = json.load(open(os.path.join(hd, fn), encoding="utf-8"))
            rr = h.get("rows") or {}
            hist.append(dict(date=h.get("date"), mp=(rr.get("k3-multiprocess-test") or {}).get("total"), unit=(rr.get("k3-unit-tests") or {}).get("total"),
                             gpu_rerun=(h.get("tot") or {}).get("GPU_rerun"), cpu_rerun=(h.get("tot") or {}).get("CPU_rerun")))
    # ---------------- per-day data for the range filter (GPU / CPU / Retry / PRs tabs recompute in the browser)
    F_ = range_data(since, days, ran, builds, gj, q_ok, merged_prs, pcs, com, prs, ttg_by, ev, sig_by_job)
    F_["gpu"]["smoke"] = smoke_days(since, days, inwin)   # round 5 D5: PR work outside the Usage GPU scope, shown next to the trend
    return dict(made=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), window=window, since=since, until=until, days=days, repo=WIN["repo"], p1=P1_NAME, lake_since=lake_since(),
                gpu=gpu, cpu=cpu, ttg=ttg, merges=merges, retry=retry, prs=prow, commits=com, quality=quality, track=track, hist=hist,
                cls=CLS, base=dict(gpu_build_p50=r1(pct([v for v in gpu_pr.values()], .5)), **build_gpu), f=F_)


SMOKE = "k3-multiprocess-smoke"


def smoke_days(since, days, inwin, rows=None):
    """Round 5 D5: PR GPU-min of k3-multiprocess-smoke per UTC day (index 0 = `since`) and the (pr, day) pairs that ran it.
    The Usage GPU scope is k3-multiprocess-test + k3-unit-tests; since #6731 part of the PR work runs in the smoke
    pipeline (jobs_extra.csv), so a fall of the Usage total is partly a move out of scope. The page shows the
    with-smoke figure next to the trend; the headline numbers keep their scope. Same rules as the GPU side: PR builds
    created in the window, jobs that started, GPU-min = run minutes x GPUs."""
    t0 = dt(since)
    day, prd = collections.defaultdict(float), set()
    for r in (csvr("jobs_extra.csv") if rows is None else rows):
        if r.get("pipeline") != SMOKE or r.get("is_pr") != "1" or not r.get("started_at") or not inwin(r.get("build_created")):
            continue
        d = (dt(r["build_created"][:10] + "T00:00:00Z") - t0).days
        if 0 <= d < days:
            day[d] += f(r.get("gpu_min")) or 0
            if (r.get("pr") or "").isdigit():
                prd.add((int(r["pr"]), d))
    return dict(day={d: round(v, 1) for d, v in sorted(day.items())}, pr=sorted(prd))


def _dz(vals):
    """a distribution in tenths, sorted and delta-encoded (p50 / p90 do not need the order): compact JSON."""
    a = sorted(int(round(round(v, 1) * 10)) for v in vals if v is not None)   # round(v, 1) first: the same tenth as p5090 shows
    return [a[0]] + [y - x for x, y in zip(a, a[1:])] if a else []


def _merge_iv(iv):
    """union of (start, end) intervals in tenths of a minute -> sorted, non-overlapping [[s, e], ...]."""
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def range_data(since, days, ran, builds, gj, q_ok, merged_prs, pcs, com, prs, ttg_by, ev, sig_by_job):
    """Everything the GPU, CPU, Retry and PRs tabs need, per UTC day (index 0 = `since`), so the page can recompute every
    number for any [from, to] range. Additive values are summed per day; distributions are per-day arrays (_dz);
    per-PR waits are interval lists merged per day (the browser merges them again across the range)."""
    t0 = dt(since)
    di = lambda t: (dt(t[:10] + "T00:00:00Z") - t0).days if t else None
    tm = lambda t: int(round((dt(t) - t0).total_seconds() / 6)) if t else None   # tenths of a minute since `since`
    t10 = lambda v: None if v is None else int(round(v * 10))
    S = {}   # string table

    def sid(s):
        s = s or ""
        if s not in S:
            S[s] = len(S)
        return S[s]
    PL = list(PIPES)
    dd = lambda: collections.defaultdict(list)
    # ---- GPU: per (pipeline, day) sums + distributions; per (pr, day) GPU-min / builds; per PR waits
    pday = {pl: collections.defaultdict(lambda: [0, 0, 0, 0, 0, 0]) for pl in PL}   # gpu a, gpu b(retried), cancel gpu, first, first fail, jobs
    pex, pq = {pl: dd() for pl in PL}, {pl: dd() for pl in PL}
    bran = {pl: collections.defaultdict(set) for pl in PL}
    prg = collections.defaultdict(lambda: [0.0, 0.0, 0, 0, False])   # (pr, day) -> gpu MP, gpu Unit, builds MP, builds Unit, ran
    wv = collections.defaultdict(list)
    for r in ran:
        pl, d, g = r["pipeline"], di(r["build_created"]), f(r["gpu_min"]) or 0
        x = pday[pl][d]
        x[1 if r["retried"] == "True" else 0] += g
        x[2] += g if r["state"] == "canceled" else 0
        x[5] += 1
        if r["state"] in ("passed", "failed", "timed_out"):
            pex[pl][d].append(f(r["wall_min"]))
            if not r["retry_source"]:
                x[3] += 1; x[4] += r["state"] != "passed"
        pq[pl][d].append(f(r["queue_wait_min"]))
        bran[pl][d].add(r["build_number"])
        k = prg[(r["pr"], d)]
        k[PL.index(pl)] += g; k[4] = True
        if r["runnable_at"]:
            wv[(r["pr"], d)].append((tm(r["runnable_at"]), tm(r["started_at"])))
    bday = {pl: collections.defaultdict(int) for pl in PL}
    be2e, brun = {pl: dd() for pl in PL}, {pl: dd() for pl in PL}
    for pl in PL:
        for b in builds.get(pl, []):
            d = di(b["created_at"])
            bday[pl][d] += 1
            prg[(str(b["pull_request"]["id"]), d)][2 + PL.index(pl)] += 1
            if b["state"] == "passed" and b.get("finished_at"):
                be2e[pl][d].append(mins(b["created_at"], b["finished_at"]))
                if b.get("started_at"):
                    brun[pl][d].append(mins(b["started_at"], b["finished_at"]))
    gpu = dict(
        pipes={pl: dict(day={d: [round(v[0], 1), round(v[1], 1), round(v[2], 1), v[3], v[4], v[5], bday[pl].get(d, 0), len(bran[pl].get(d, ()))]
                             for d, v in pday[pl].items()} | {d: [0, 0, 0, 0, 0, 0, n, 0] for d, n in bday[pl].items() if d not in pday[pl]},
                       ex={d: _dz(v) for d, v in pex[pl].items()}, q={d: _dz(v) for d, v in pq[pl].items()},
                       e2e={d: _dz(v) for d, v in be2e[pl].items()}, run={d: _dz(v) for d, v in brun[pl].items()}) for pl in PL},
        # [pr, day, GPU-min MP x10, GPU-min unit x10, MP builds, unit builds, ran a job (1/0)]
        pr=[[int(p), d, t10(v[0]), t10(v[1]), v[2], v[3], int(v[4])] for (p, d), v in sorted(prg.items(), key=lambda kv: (int(kv[0][0]), kv[0][1]))],
        wait={p: [[d] + iv for d, ivs in sorted(((d, _merge_iv(v)) for (pp, d), v in wv.items() if pp == p)) for iv in ivs]
              for p in sorted({p for p, _ in wv}, key=int)})
    # ---- CPU: per day; per workflow per day; per (pr, day); per PR runner waits
    cday = collections.defaultdict(lambda: [0.0, 0.0, 0, 0, 0])   # job-min first, job-min re-run, jobs, re-run jobs, queue-matched jobs
    cruns = collections.defaultdict(set)
    wfd = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0, set(), 0, 0.0]))
    wex, wq, wsd = (collections.defaultdict(dd) for _ in range(3))
    cqx, cqq, cqd = dd(), dd(), dd()
    cpr = collections.defaultdict(lambda: [0.0, set()])
    cw = collections.defaultdict(list)
    for r in gj:
        d, x = di(r["suite_created"]), r["x"]
        c = cday[d]
        c[1 if r["replaced"] == "1" else 0] += x
        c[2] += 1; c[3] += r["replaced"] == "1"; c[4] += r["q"] is not None
        cruns[d].add(r["run_url"])
        w = wfd[r["workflow"]][d]
        w[0] += x; w[1] += 1; w[2].add(r["run_url"])
        if r["replaced"] == "1":
            w[3] += 1; w[4] += x
        wex[r["workflow"]][d].append(x)
        if q_ok and r["q"] is not None:
            wq[r["workflow"]][d].append(r["q"])
        if not q_ok:
            wsd[r["workflow"]][d].append(f(r["start_delay_min"]))
        if r["job"] == "Check code quality":
            cqx[d].append(x)
            (cqq if q_ok else cqd)[d].append(r["q"] if q_ok else f(r["start_delay_min"]))
        k = cpr[(r["pr"], d)]
        k[0] += x; k[1].add(r["run_url"])
        if q_ok and r["q"] is not None:
            cw[(r["pr"], d)].append((tm(r["ca"]), tm(r["started"])))
    cpu = dict(q_ok=bool(q_ok),
               day={d: [round(v[0], 1), round(v[1], 1), v[2], v[3], v[4], len(cruns[d])] for d, v in cday.items()},
               wf={w: dict(day={d: [round(v[0], 1), v[1], len(v[2]), v[3], round(v[4], 1)] for d, v in dv.items()},
                           ex={d: _dz(v) for d, v in wex[w].items()}, q={d: _dz(v) for d, v in wq[w].items()}, sd={d: _dz(v) for d, v in wsd[w].items()})
                   for w, dv in wfd.items()},
               cq=dict(ex={d: _dz(v) for d, v in cqx.items()}, q={d: _dz(v) for d, v in cqq.items()}, sd={d: _dz(v) for d, v in cqd.items()}),
               # [pr, day, job-min x10, workflow runs]
               pr=[[int(p), d, t10(v[0]), len(v[1])] for (p, d), v in sorted(cpr.items(), key=lambda kv: (int(kv[0][0]), kv[0][1]))],
               wait={p: [[d] + iv for d, ivs in sorted(((d, _merge_iv(v)) for (pp, d), v in cw.items() if pp == p)) for iv in ivs]
                     for p in sorted({p for p, _ in cw}, key=int)})
    # ---- Retry: events, first-attempt counts, queue of the retried first tries, work-item chains
    sys_ = lambda s: 0 if s == "Buildkite" else 1
    evr = []
    for e in ev:
        d = di(e.get("at") or "")
        if d is None or not 0 <= d < days:
            continue
        evr.append([d, sid(e["kind"]), sys_(e["system"]), sid(e["pipeline"]), sid(e["step"]), sid(e["then"]), int(e["retry_type"] == "automatic"),
                    sid(e["cls"]), sid(e["evidence"]), round(e["lost"] or 0, 2), int(e["evidence_line"] != "" and e["evidence_line"] is not None)])
    line_of = {}
    for e in ev:
        if e["evidence_line"] and e["evidence"] not in line_of:
            line_of[e["evidence"]] = e["evidence_line"]
    den = collections.defaultdict(lambda: [0, 0])
    for r in ran:
        if r["state"] in ("passed", "failed", "timed_out") and not r["retry_source"]:
            x = den[(di(r["build_created"]), 0, sid(r["pipeline"]), sid(r["workload"]))]
            x[0] += 1; x[1] += r["state"] != "passed"
    for r in gj:
        if r["attempt"] == "1" and r["conclusion"] in ("SUCCESS", "FAILURE", "TIMED_OUT", "STARTUP_FAILURE"):
            x = den[(di(r["suite_created"]), 1, sid(r["workflow"]), sid(r["step"]))]
            x[0] += 1; x[1] += r["conclusion"] != "SUCCESS"
    qd = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in ran:
        if r["retried"] == "True" and r["state"] in ("failed", "timed_out") and (r.get("retries_count") or "0") == "0":
            x = qd[di(r["build_created"])]
            x[0] += 1; x[1] += f(r["queue_wait_min"]) or 0; x[2] += f(r["gpu_min"]) or 0
    chains = collections.defaultdict(list)
    for r in ran:
        if r["state"] in ("passed", "failed", "timed_out"):
            chains[(r["pipeline"], r["pr"], r["commit"], r["label"])].append(r)
    fails, pass1, passn = [], collections.Counter(), []
    for key, rs in chains.items():
        rs.sort(key=lambda r: r["started_at"])
        if all(r["state"] == "passed" for r in rs):
            if len(rs) == 1:
                pass1[di(rs[0]["build_created"])] += 1
            else:
                passn.append([di(r["build_created"]) for r in rs])
            continue
        at = []
        for r in rs:
            sg = sig_by_job.get(r["job_id"]) or {}
            at.append([di(r["build_created"]), int(r["state"] == "passed"), t10(f(r["gpu_min"]) or 0), t10(f(r["queue_wait_min"]) or 0),
                       tm(r["started_at"]), tm(r["finished_at"] or r["started_at"]), sid(sg.get("sig") or ""), sid(sg.get("cls") or "")])
        fails.append([PL.index(key[0]), sid(rs[0]["workload"] or key[3]), int(key[1] or 0), at])
    retry = dict(ev=evr, line={k: v for k, v in line_of.items()},
                 den=[[d, s, p, st, a, b] for (d, s, p, st), (a, b) in den.items()],
                 q={d: [v[0], round(v[1], 1), round(v[2], 1)] for d, v in qd.items()},
                 fails=fails, pass1=dict(pass1), passn=passn)
    # ---- PRs: commit rows carry the day (first CI) and same-commit rebuilds; PR metadata for the table
    for r in pcs:
        if r["pr"] in com:
            for c in com[r["pr"]]:
                if c[0] == r["commit"] and len(c) == 11:
                    c.append(int(r["mp_same_commit_retriggers"] or 0) + int(r["unit_same_commit_retriggers"] or 0))
    meta = {}
    for r in prs:
        t = ttg_by.get(r["pr"])
        hh = lambda v: None if v is None else round(v / 60, 2)
        meta[r["pr"]] = [r["author"], (r["merged"] or "")[:10], r1(t["all_green_min"] / 60) if t and t["all_green_min"] is not None else None, t["commit"] if t else ""]
        if t:   # 4 cpu checks, 5 unit, 6 mp, 7 wait for the full label, 8 mp queued, 9 mp running, 10 green -> merge, 11 open -> merge (all hours), 12 required check not green,
            # 13 the MP build behind the green check ran a test job (1 / 0, None = unknown; round 5 D4)
            meta[r["pr"]] += [hh(t.get("cpu_min")), hh(t["unit_min"]), hh(t["mp_min"]), hh(t["wait_for_full_label_min"]), hh(t["mp_queue_min"]), hh(t["mp_exec_min"]),
                              hh(t["merge_after_green_min"]), t["pr_open_to_merge_h"], t.get("not_green") or "", t.get("mp_ran")]
    for p in list(prg) + list(cpr):
        meta.setdefault(p[0], ["", "", None, ""])
    return dict(d0=since[:10], n=days, S=list(S), pl=PL, gpu=gpu, cpu=cpu, retry=retry, meta=meta,
                merged=sorted((p for p in merged_prs if p), key=int))


HTML = r"""
<!-- R1130:HTML:START -->
<section class="card ops r11" data-view="r1130" data-tab="baseline" data-r11="baseline"></section>
<section class="card ops r11" data-view="r1130" data-tab="baseline" data-r11="cap" id="capacity"></section>
<section class="card ops r11" data-view="r1130" data-tab="cpu" data-r11="cpu"></section>
<section class="card ops r11" data-view="r1130" data-tab="baseline" data-r11="retry" id="waste"></section>
<section class="card ops r11" data-view="r1130" data-tab="baseline" data-r11="prs" id="perPr"></section>
<section class="card ops r11" data-view="r1130" data-tab="green" data-r11="green"></section>
<section class="card ops r11" data-view="obs" data-tab="impact" data-r11="trend" id="ciTrend"></section>
<section class="card ops r11" data-view="r1130" data-tab="repro" data-r11="sources" id="dataSources"></section>
<section class="card ops r11" data-view="r1130" data-tab="repro" data-r11="limits" id="dataLimits"></section>
<section class="card ops r11" data-view="r1130" data-tab="repro" data-r11="repro"></section>
<section class="card ops r11" data-view="r1130" data-tab="quality" data-r11="quality"></section>
<!-- R1130:HTML:END -->
"""

JS = r"""
<!-- R1130:JS:START -->
<script id="r11Data" type="application/json">__DATA__</script>
<script>
(function(){
  let D=null;try{D=JSON.parse(document.getElementById('r11Data').textContent);}catch(e){return;}
  window.rdReqSeen=(D.quality||{}).required_seen||null;   // E10: Gates & tests prints it next to the required-check list (build_gates.py reqLine)
  const V=()=>(window.I18N&&I18N.lang==='vi')?1:0,T=(en,vi)=>V()?vi:en,L=a=>Array.isArray(a)?(a[V()]||a[0]):(a||'');
  const el=(t,a={},...k)=>{const e=document.createElement(t);for(const[x,v]of Object.entries(a)){if(v==null)continue;if(x==='class')e.className=v;else if(x==='style')e.style.cssText=v;else if(x.startsWith('on'))e.addEventListener(x.slice(2),v);else e.setAttribute(x,v);}k.flat().forEach(c=>{if(c==null||c===false)return;e.append(c.nodeType?c:document.createTextNode(String(c)));});return e;};
  const fmt=n=>n==null?'—':Number(n).toLocaleString('en-US');
  const h1=n=>n==null?'—':fmt(Math.round(n*10)/10);
  const sec=k=>document.querySelector(`section[data-r11="${k}"]`);
  const head=(n,en,vi,sen,svi)=>el('div',{class:'head'},el('h2',{},T(en,vi)),sen?el('p',{class:'sub'},T(sen,svi)):null);   // v2 (5.6): no section numbers in visible headings
  // ---------- v2 (REDESIGN_SPEC.md 3.10 / 3.11 / 5.4): panels, KPI strip with provenance, real tables with right-aligned numbers
  const PV={m:['measured','đo được','Counted directly from the Buildkite / GitHub Actions data of the window.','Đếm trực tiếp từ dữ liệu Buildkite / GitHub Actions trong khung.'],
    d:['derived','suy ra','Computed: job run minutes × GPUs per job (static map from pipeline.yml), not read from a meter.','Tính ra: phút chạy của job × số GPU mỗi job (bảng tĩnh từ pipeline.yml), không đọc từ đồng hồ đo.']};
  const prov=k=>el('span',{class:'rd-prov '+(k==='d'?'derived':'measured'),title:T(PV[k][2],PV[k][3])},T(PV[k][0],PV[k][1]));
  const kpi=(l,pk,v,u,d,tag)=>el('div',{class:'rd-kpi'},el('div',{class:'l'},el('span',{class:'label-caps'},l),pk==='d'?prov(pk):null),
    el('div',{class:'v'},v==null?'—':(typeof v==='number'?fmt(v):v),u?el('span',{class:'unit'},' '+u):null,tag?el('span',{class:'unit q'},' ('+tag+')'):null),d?el('div',{class:'d'},d):null);
  const kp90=(o,u,l,pk,note)=>!o||o.p90==null?kpi(l,pk,null,u,note):kpi(l,pk,o.p90,u,[T('median ','trung vị '),el('b',{},`${fmt(o.p50)}${u?' '+u:''}`),note?' · '+note:''],'p90');
  const kp50=(o,u,l,pk)=>!o||o.p50==null?kpi(l,pk,null,u):kpi(l,pk,o.p50,u,['p90 ',el('b',{},`${fmt(o.p90)}${u?' '+u:''}`),' · ',T('9 in 10 at or below','9/10 bằng hoặc thấp hơn')],T('median','trung vị'));
  const panel=(title,meta,acts,...body)=>el('div',{class:'rd-panel'},el('div',{class:'hd'},el('h3',{},title),meta?el('span',{class:'meta'},meta):null,acts?el('div',{class:'acts'},acts):null),el('div',{class:'bd'},...body));
  const rdTable=(cols,rows)=>{const t=el('table',{class:'rd-table'});t.append(el('thead',{},el('tr',{},cols.map(c=>el('th',{class:c[1]==='r'?'num':''},c[0])))));const b=el('tbody');rows.forEach(r=>b.append(r));t.append(b);return t;};
  const pageHead=(title,sub,acts)=>el('div',{class:'head r11-ph'},el('div',{class:'r11-pht'},el('h2',{},title),acts||null),sub?el('p',{class:'rd-page-sub'},sub):null);
  const table=(cols,rows)=>{const t=el('table',{class:'obs-t'});t.append(el('thead',{},el('tr',{},cols.map(c=>el('th',{class:c[1]||''},c[0])))));const b=el('tbody');rows.forEach(r=>b.append(r));t.append(b);return el('div',{class:'obs-scroll'},t);};
  const tile=(v,u,l,sub,cls)=>el('div',{class:'r11-stat'+(cls?' '+cls:'')},el('div',{class:'l'},l),
    el('div',{class:'v'},v==null?'—':(typeof v==='number'?fmt(v):v),u?el('span',{class:'u'},' '+u):null),sub?el('div',{class:'s'},sub):null);
  // median tile: big median, p90 as a second figure, and a thin meter (track = p90, fill = median) that shows the skew
  const mtile=(o,u,l,cls)=>{if(!o||o.p50==null)return tile(null,u,l,null,cls);const w=o.p90?Math.max(3,Math.min(100,100*o.p50/o.p90)):100;
    return el('div',{class:'r11-stat'+(cls?' '+cls:'')},el('div',{class:'l'},l),
      el('div',{class:'v'},fmt(o.p50),u?el('span',{class:'u'},u):null,el('span',{class:'tag'},T('median','trung vị'))),
      el('div',{class:'r11-meter',title:T(`median ${fmt(o.p50)} of p90 ${fmt(o.p90)}`,`trung vị ${fmt(o.p50)} trên p90 ${fmt(o.p90)}`)},el('i',{style:`width:${w}%`})),
      el('div',{class:'p9'},el('b',{},`p90 ${fmt(o.p90)}${u?' '+u:''}`),el('span',{},T('9 in 10 at or below','9/10 bằng hoặc thấp hơn'))));};
  // cost tile: p90 is the big number (what the costly PRs pay), the median is the second figure
  const ctile=(o,u,l,sub,cls)=>{if(!o||o.p90==null)return tile(null,u,l,sub,cls);const w=o.p90?Math.max(3,Math.min(100,100*o.p50/o.p90)):100;
    return el('div',{class:'r11-stat'+(cls?' '+cls:'')},el('div',{class:'l'},l),
      el('div',{class:'v'},fmt(o.p90),u?el('span',{class:'u'},u):null,el('span',{class:'tag'},'p90')),
      el('div',{class:'r11-meter',title:T(`median ${fmt(o.p50)} of p90 ${fmt(o.p90)}`,`trung vị ${fmt(o.p50)} trên p90 ${fmt(o.p90)}`)},el('i',{style:`width:${w}%`})),
      el('div',{class:'p9'},el('b',{},`${T('median','trung vị')} ${fmt(o.p50)}${u?' '+u:''}`),el('span',{},T('half the PRs at or below','một nửa số PR bằng hoặc thấp hơn'))),
      sub?el('div',{class:'s'},sub):null);};
  const src=(en,vi)=>el('p',{class:'ops-src'},T(en,vi));
  // WP-C: one unit family (GPU-h, CPU-h); totals of 1,000 and more carry no decimal; one definitions link per section
  const big=n=>n==null?'—':fmt(Math.abs(n)>=1000?Math.round(n):Math.round(n*10)/10),r0=n=>n==null?'—':fmt(Math.round(n));
  const UG=()=>T('GPU-h','giờ GPU'),UC=()=>T('CPU-h','giờ CPU');
  const goTo=(v,t,id)=>e=>{if(e)e.preventDefault();if(window.vizNav)vizNav.show(v,t);if(id)setTimeout(()=>{const x=document.getElementById(id);if(x)x.scrollIntoView({block:'start'});},120);};
  const jump=(v,t,id,txt)=>el('a',{href:'#'+v+'/'+t,class:'ux-ev',onclick:goTo(v,t,id)},txt);
  const srcLine=(...k)=>el('p',{class:'meta r11-srcl','data-ux':'source'},el('b',{},T('Source: ','Nguồn: ')),...k);
  const nextLine=(...k)=>el('p',{class:'r11-next'},el('b',{},T('Next: ','Việc tiếp theo: ')),...k);
  const defs=()=>el('p',{class:'meta'},T('Definitions (GPU-h, CPU-h, queue, median / p90, merged vs all PRs) and what the data cannot show: ','Định nghĩa (giờ GPU, giờ CPU, chờ queue, trung vị / p90, PR đã merge so với mọi PR) và những gì dữ liệu không cho thấy: '),
    jump('r1130','method','dataLimits',T('Method & data →','Phương pháp & dữ liệu →')));
  const W=D.window.join(' → '),BK='https://buildkite.com/lmcache/',GH=`https://github.com/${D.repo}`;
  const link=(href,txt)=>el('a',{href,target:'_blank',rel:'noopener'},txt);
  // ---------- chart kit (SVG, theme tokens, hover tooltip on every mark, table view for every chart)
  const NS='http://www.w3.org/2000/svg';
  const sv=(t,a={})=>{const e=document.createElementNS(NS,t);for(const[k,v]of Object.entries(a))e.setAttribute(k,v);return e;};
  // the tooltip lives inside .viz-root: the colour tokens (light / dark) are defined there, not on <body>
  let tip=document.getElementById('r11tip');if(!tip){tip=el('div',{id:'r11tip',class:'r11-tip',role:'tooltip'});(document.querySelector('.viz-root')||document.body).append(tip);}
  let CAP=null;   // round 2 E6: when set, showTip only records the text (accessible name of a chart mark)
  const showTip=(e,rows,title)=>{if(CAP){CAP.t=[title,...rows.map(([v,lab])=>`${v} ${lab||''}`.trim())].filter(Boolean).join(' · ');return;}tip.replaceChildren(...[title?el('div',{class:'tt'},title):null,...rows.map(([v,lab,col])=>el('div',{class:'tr'},col?el('i',{style:`background:${col}`}):null,el('b',{},v),' ',el('span',{},lab)))].filter(Boolean));   // replaceChildren(null) would print "null"
    tip.style.display='block';const r=e.target.getBoundingClientRect?e.target.getBoundingClientRect():{left:e.clientX,top:e.clientY,width:0};
    let x=(e.clientX||r.left+r.width/2)+14,y=(e.clientY||r.top)+14;const w=tip.offsetWidth,h=tip.offsetHeight;if(x+w>innerWidth-8)x=x-w-28;if(y+h>innerHeight-8)y=y-h-28;tip.style.left=x+'px';tip.style.top=y+'px';};
  const hideTip=()=>{tip.style.display='none';};
  const hover=(node,fn)=>{node.setAttribute('tabindex','0');node.setAttribute('role','img');
    requestAnimationFrame(()=>{CAP={t:''};try{fn({clientX:0,clientY:0,target:node,currentTarget:node});}catch(_){}if(CAP.t)node.setAttribute('aria-label',CAP.t);CAP=null;});node.addEventListener('pointermove',e=>fn(e));node.addEventListener('focus',e=>fn(e));node.addEventListener('pointerleave',hideTip);node.addEventListener('blur',hideTip);};
  const C1='var(--seq-4)',C2='var(--seq-3)',C3='var(--series-3)',CN='var(--text-muted)';
  const CLSC={test:C1,infra:C2,config:C3,unknown:CN};
  const colPath=(x,y,w,h,r)=>{r=Math.min(r,h,w/2);return `M${x},${y+h}V${y+r}Q${x},${y} ${x+r},${y}H${x+w-r}Q${x+w},${y} ${x+w},${y+r}V${y+h}Z`;};
  const barPath=(x,y,w,h,r)=>{r=Math.min(r,w,h/2);return `M${x},${y}H${x+w-r}Q${x+w},${y} ${x+w},${y+r}V${y+h-r}Q${x+w},${y+h} ${x+w-r},${y+h}H${x}Z`;};
  const niceMax=v=>{const p=Math.pow(10,Math.floor(Math.log10(v||1))),m=v/p;return (m<=1?1:m<=2?2:m<=2.5?2.5:m<=5?5:10)*p;};
  const legend=items=>el('div',{class:'r11-leg'},items.map(([lab,col])=>el('span',{},el('i',{style:`background:${col}`}),lab)));
  const tableView=(cols,rows)=>el('details',{class:'r11-tv'},el('summary',{},T('Show as table','Xem dạng bảng')),table(cols,rows.map(r=>el('tr',{},r.map((c,i)=>el('td',{class:i?'r':'r11-wf'},c))))));
  // phone: draw at the real width (1 unit = 1 px) so axis labels keep their size instead of shrinking a 1000-wide chart to 3 px text
  const CW=()=>{const w=window.innerWidth||1000;return w<700?Math.max(280,w-100):1000;},NARROW=()=>CW()<700;
  // stacked daily columns: a = first try, b = re-run / retried (same unit)
  function dailyChart(series,u,la,lb){const W_=CW(),H=200,ml=40,mr=8,mt=10,mb=26,iw=W_-ml-mr,ih=H-mt-mb,n=series.length,band=iw/n,bw=Math.min(24,band*0.7);
    const mx=niceMax(Math.max(...series.map(d=>d.a+d.b),0.1)),y=v=>mt+ih-ih*v/mx,svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':`${la} / ${lb}`});
    [0,.5,1].forEach(f=>{const v=mx*f,yy=y(v);svg.append(sv('line',{x1:ml,x2:W_-mr,y1:yy,y2:yy,class:'r11-grid'}));const t=sv('text',{x:ml-6,y:yy+4,class:'r11-ax','text-anchor':'end'});t.textContent=fmt(Math.round(v));svg.append(t);});
    series.forEach((d,i)=>{const x=ml+i*band+(band-bw)/2,tot=d.a+d.b,g=sv('g',{class:'r11-col'});
      const hF=ih*d.a/mx,hR=ih*d.b/mx,gap=hR>0&&hF>0?2:0;
      if(hR>0){g.append(sv('path',{d:colPath(x,y(tot),bw,hR,4),fill:C2}));}
      if(hF>0){g.append(sv('path',{d:hR>0?`M${x},${mt+ih}V${y(d.a)+gap}H${x+bw}V${mt+ih}Z`:colPath(x,y(d.a),bw,hF,4),fill:C1}));}
      const hit=sv('rect',{x:ml+i*band,y:mt,width:band,height:ih,fill:'transparent'});g.append(hit);
      hover(hit,e=>{g.classList.add('on');showTip(e,[[`${h1(tot)} ${u}`,T('total','tổng')],[`${h1(d.a)} ${u}`,la,C1],[`${h1(d.b)} ${u}`,lb,C2]],d.d);});
      hit.addEventListener('pointerleave',()=>g.classList.remove('on'));hit.addEventListener('blur',()=>g.classList.remove('on'));
      if(i%7===0||(i===n-1&&(n-1)%7>=4)){const t=sv('text',{x:x+bw/2,y:H-8,class:'r11-ax','text-anchor':'middle'});t.textContent=d.d.slice(5);svg.append(t);}
      svg.append(g);});
    return el('div',{},legend([[la,C1],[lb,C2]]),svg,
      tableView([[T('Day','Ngày')],[la,'r'],[lb,'r']],series.map(d=>[d.d,h1(d.a),h1(d.b)])));}
  // histogram with p50 / p90 rules
  function histChart(Hs,unit,what){if(!Hs)return null;const W_=CW(),LW=NARROW()?150:260,H=200,ml=40,mr=8,mt=40,mb=26,iw=W_-ml-mr,ih=H-mt-mb,b=Hs.bins,band=iw/b.length,bw=Math.min(24,band*0.8);
    const mx=niceMax(Math.max(...b.map(x=>x.n))),y=v=>mt+ih-ih*v/mx,top=b[b.length-1].hi,xv=v=>ml+iw*Math.min(v,top)/top;
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':what});
    [0,.5,1].forEach(f=>{const v=mx*f,yy=y(v);svg.append(sv('line',{x1:ml,x2:W_-mr,y1:yy,y2:yy,class:'r11-grid'}));const t=sv('text',{x:ml-6,y:yy+4,class:'r11-ax','text-anchor':'end'});t.textContent=fmt(Math.round(v));svg.append(t);});
    b.forEach((x,i)=>{const xx=ml+i*band+(band-bw)/2,h=ih*x.n/mx,g=sv('g',{class:'r11-col'});if(h>0)g.append(sv('path',{d:colPath(xx,y(x.n),bw,h,4),fill:C1}));
      const hit=sv('rect',{x:ml+i*band,y:mt,width:band,height:ih,fill:'transparent'});g.append(hit);
      hover(hit,e=>{g.classList.add('on');showTip(e,[[`${x.n} PR`,x.open?`${x.lo}+ ${unit}`:`${x.lo}–${x.hi} ${unit}`]]);});
      hit.addEventListener('pointerleave',()=>g.classList.remove('on'));svg.append(g);
      if(i%(NARROW()?4:2)===0){const t=sv('text',{x:ml+i*band,y:H-8,class:'r11-ax','text-anchor':'middle'});t.textContent=x.lo;svg.append(t);}});
    const x50=xv(Hs.p50),x90=xv(Hs.p90),near=x90-x50<LW-30;
    [[x50,T(`median ${Hs.p50} ${unit}`,`trung vị ${Hs.p50} ${unit}`),(near&&x50>LW)||x50>W_-LW?'end':'start',14,''],
     [x90,`p90 ${Hs.p90} ${unit}`,x90>W_-LW?'end':'start',near||NARROW()?30:14,' r11-p90']].forEach(([xx,lab,anc,yy,p9])=>{
      svg.append(sv('line',{x1:xx,x2:xx,y1:yy+4,y2:mt+ih,class:'r11-rule'+p9}));
      const t=sv('text',{x:anc==='end'?xx-5:xx+5,y:yy,class:'r11-ax r11-rl'+(p9?' r11-p90t':''),'text-anchor':anc});t.textContent=lab;svg.append(t);});
    return el('div',{},svg,el('div',{class:'meta'},T(`${what}, ${Hs.n} PRs. Solid = p90, dashed = median. Last bin = ${b[b.length-1].lo} ${unit} and more.`,`${what}, ${Hs.n} PR. Liền = p90, nét đứt = trung vị. Cột cuối = ${b[b.length-1].lo} ${unit} trở lên.`)),
      tableView([[unit],['PR','r']],b.map(x=>[x.open?`${x.lo}+`:`${x.lo}–${x.hi}`,x.n])));}
  // what one PR costs: one measure per chart (run time OR queue time, never mixed); switch merged PRs / all PRs
  function costChart(Vw,unit,what,head,note){if(!Vw||!Vw.merged)return null;const st={s:'merged'},box=el('div',{class:'r11-cost'});
    const draw=()=>{const v=Vw[st.s];
      const btn=(val,lab)=>el('button',{type:'button',class:'r11-sw'+(st.s===val?' on':''),'aria-pressed':String(st.s===val),onclick:()=>{st.s=val;draw();}},lab);
      box.replaceChildren(el('div',{class:'r11-sws'},
          el('span',{class:'r11-swg rd-seg',role:'group','aria-label':T('Which PRs','PR nào')},btn('merged',T('Merged PRs (until merge)','PR đã merge (tới khi merge)')),btn('all',T('All PRs','Mọi PR')))),
        el('div',{class:'r11-qnote'},el('b',{},L(head)),note?' · '+L(note):'',
          v.stats.p50!=null?el('span',{class:'meta'},' · '+T(`median ${fmt(v.stats.p50)} · p90 ${fmt(v.stats.p90)} ${unit} · total ${big(v.total)} ${unit} over ${fmt(v.prs)} PRs`,`trung vị ${fmt(v.stats.p50)} · p90 ${fmt(v.stats.p90)} ${unit} · tổng ${big(v.total)} ${unit} trên ${fmt(v.prs)} PR`)):null),
        histChart(v.hist,unit,`${what} · ${st.s==='merged'?T('PRs merged in the window','PR merge trong khung'):T('all PRs with a build in the window','mọi PR có build trong khung')}`));};
    draw();return box;}
  // retries that never pass: stacked columns by number of tries (passed in the end / never passed)
  function triesChart(N){const bins=N.bins,W_=CW(),H=210,ml=40,mr=8,mt=12,mb=30,iw=W_-ml-mr,ih=H-mt-mb,band=iw/bins.length,bw=Math.min(70,band*0.5);
    const mx=niceMax(Math.max(...bins.map(b=>b.never),1)),y=v=>mt+ih-ih*v/mx,CK='var(--critical)';   // only the never-passed items: passed ones (thousands) would hide them
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('Work items by number of tries and final result','Việc theo số lần thử và kết quả cuối')});
    [0,.5,1].forEach(f=>{const v=mx*f,yy=y(v);svg.append(sv('line',{x1:ml,x2:W_-mr,y1:yy,y2:yy,class:'r11-grid'}));const t=sv('text',{x:ml-6,y:yy+4,class:'r11-ax','text-anchor':'end'});t.textContent=fmt(Math.round(v));svg.append(t);});
    bins.forEach((b,i)=>{const x=ml+i*band+(band-bw)/2,tot=b.never,g=sv('g',{class:'r11-col'}),hN=ih*b.never/mx;
      if(hN>0)g.append(sv('path',{d:colPath(x,y(tot),bw,hN,4),fill:CK}));
      const lab=b.tries===5?T('5+ tries','5+ lần'):T(`${b.tries} ${b.tries===1?'try':'tries'}`,`${b.tries} lần`);
      const tv=sv('text',{x:x+bw/2,y:y(tot)-5,class:'r11-val','text-anchor':'middle'});tv.textContent=b.never?(NARROW()?fmt(b.never):`${fmt(b.never)} · ${fmt(b.gpu_h)} GPU-h`):'';g.append(tv);
      const hit=sv('rect',{x:ml+i*band,y:mt,width:band,height:ih,fill:'transparent'});g.append(hit);
      hover(hit,e=>{g.classList.add('on');showTip(e,[[fmt(b.passed),T('passed in the end','cuối cùng đạt'),C1],[fmt(b.never),T('never passed','không bao giờ đạt'),CK],
        [`${fmt(b.gpu_h)} GPU-h`,T('spent on the never-passed ones, run time','tốn cho các việc không đạt, thời gian chạy')],[`${fmt(b.gpu_h_q)} h`,T('queued before those tries (wall clock; GPUs are not held while waiting)','chờ queue trước các lần thử đó (giờ thực; GPU không bị giữ khi chờ)')],
        [b.hours.p50==null?'—':`${fmt(b.hours.p50)} h · p90 ${fmt(b.hours.p90)} h`,T('first try → last try, median · p90','lần đầu → lần cuối, trung vị · p90')]],lab);});
      hit.addEventListener('pointerleave',()=>g.classList.remove('on'));
      const t=sv('text',{x:x+bw/2,y:H-10,class:'r11-ax','text-anchor':'middle'});t.textContent=lab;svg.append(t);svg.append(g);});
    return el('div',{},el('div',{class:'meta'},T('Bars: work items that never passed, by how many times they were tried (label: items · GPU-h, run time). 1 try = failed once and nobody ran it again. Hover a bar for the items that passed in the end and the hours from the first to the last try.','Cột: số việc không bao giờ đạt, theo số lần đã thử (nhãn: số việc · GPU-h, thời gian chạy). 1 lần = lỗi một lần và không ai chạy lại. Rê chuột lên cột để xem số việc cuối cùng đạt và số giờ từ lần thử đầu tới lần cuối.')),svg,
      tableView([[T('Tries','Số lần thử')],[T('Passed in the end','Cuối cùng đạt'),'r'],[T('Never passed','Không đạt'),'r'],[T('GPU-h never passed · h queued','GPU-h không đạt · giờ chờ queue'),'r'],[T('Hours first → last try (median · p90)','Giờ lần đầu → lần cuối (trung vị · p90)'),'r']],
        bins.map(b=>[b.tries===5?'5+':String(b.tries),fmt(b.passed),fmt(b.never),`${fmt(b.gpu_h)} · ${fmt(b.gpu_h_q)}`,b.hours.p50==null?'—':`${fmt(b.hours.p50)} · ${fmt(b.hours.p90)}`])));}
  // ranked horizontal bars (largest first)
  function rankBars(items,{val,lab,col,fmtv,detail,kinds}){const NW=NARROW(),W_=NW?CW():1000,rowH=NW?40:26,ml=NW?0:200,mr=NW?140:(detail?440:140),bh=14,H=items.length*rowH+6,mx=Math.max(...items.map(val),0.1),iw=W_-ml-mr;
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img'});
    items.forEach((it,i)=>{const y0=i*rowH+6,yy=NW?y0+16:y0,w=Math.max(2,iw*val(it)/mx),g=sv('g',{class:'r11-col'});
      const tl=NW?sv('text',{x:0,y:y0+10,class:'r11-lab'}):sv('text',{x:ml-8,y:yy+bh-2,class:'r11-lab','text-anchor':'end'});tl.textContent=lab(it);g.append(tl);
      g.append(sv('path',{d:barPath(ml,yy,w,bh,4),fill:col(it)}));
      const tv=sv('text',{x:ml+w+6,y:yy+bh-2,class:'r11-val'});tv.textContent=fmtv(it);g.append(tv);
      if(detail&&!NW){const td=sv('text',{x:W_-4,y:yy+bh-2,class:'r11-ax','text-anchor':'end'});td.textContent=detail(it);g.append(td);}
      const hit=sv('rect',{x:0,y:y0-5,width:W_,height:rowH,fill:'transparent'});g.append(hit);hover(hit,e=>{g.classList.add('on');showTip(e,[[fmtv(it),lab(it),col(it)]].concat(detail?[[detail(it),'']]:[]));});hit.addEventListener('pointerleave',()=>g.classList.remove('on'));svg.append(g);});
    return el('div',{},kinds?legend(kinds):null,svg);}
  // median -> p90 dumbbell per row (one hue, two shades) on a log axis: the rows span minutes to days
  function rangeBars(rows,unit){const NW=NARROW(),W_=NW?CW():1000,rowH=NW?46:32,ml=NW?10:230,mr=NW?10:130,H=rows.length*rowH+34,iw=W_-ml-mr,lo=0.05,hiV=Math.max(1,...rows.map(r=>r.p90||0)),hi=Math.pow(10,Math.ceil(Math.log10(hiV))),
      x=v=>ml+iw*(Math.log10(Math.max(lo,Math.min(v,hi)))-Math.log10(lo))/(Math.log10(hi)-Math.log10(lo)),DK=C1,LT='color-mix(in srgb, var(--series-1) 45%, var(--text-muted))';
    const tl=v=>v<1/60?T('< 1 min','< 1 phút'):v<1?`${Math.round(v*60)} ${T('min','phút')}`:`${fmt(v)} ${unit}`;   // D15: under a minute is said, not drawn as a value
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('Median and p90 per step, log scale','Trung vị và p90 theo bước, thang log')});
    (NW?[0.1,10,1000]:[0.1,1,10,100,1000]).filter(v=>v<=hi).forEach(v=>{const xx=x(v);svg.append(sv('line',{x1:xx,x2:xx,y1:4,y2:H-24,class:'r11-grid'}));const t=sv('text',{x:xx,y:H-8,class:'r11-ax','text-anchor':'middle'});t.textContent=tl(v);svg.append(t);});
    rows.forEach((r,i)=>{const y0=i*rowH+16,yy=NW?y0+16:y0,g=sv('g',{class:'r11-col'});const tlab=NW?sv('text',{x:0,y:y0,class:'r11-lab'}):sv('text',{x:ml-12,y:yy+4,class:'r11-lab','text-anchor':'end'});tlab.textContent=L(r.label);g.append(tlab);
      if(r.p50==null){const t=sv('text',{x:ml,y:yy+4,class:'r11-ax'});t.textContent=T('no data','không có dữ liệu');g.append(t);svg.append(g);return;}
      g.append(sv('line',{x1:x(r.p50),x2:x(r.p90),y1:yy,y2:yy,stroke:LT,'stroke-width':4,'stroke-linecap':'round'}));
      g.append(sv('circle',{cx:x(r.p90),cy:yy,r:6,fill:LT,stroke:'var(--surface-1)','stroke-width':2}));
      g.append(sv('circle',{cx:x(r.p50),cy:yy,r:6,fill:DK,stroke:'var(--surface-1)','stroke-width':2}));
      const tv=sv('text',{x:W_-4,y:NW?y0:yy+4,class:'r11-val','text-anchor':'end'});tv.textContent=`${tl(r.p50)} → ${tl(r.p90)}`;g.append(tv);
      const hit=sv('rect',{x:0,y:y0-12,width:W_,height:rowH,fill:'transparent'});g.append(hit);
      hover(hit,e=>showTip(e,[[tl(r.p50),T('median (p50): half the PRs at or below','trung vị (p50): một nửa số PR bằng hoặc thấp hơn'),DK],[tl(r.p90),T('p90: 9 in 10 PRs at or below','p90: 9/10 PR bằng hoặc thấp hơn'),LT],[`${r.n}`,T('PRs','PR')]].concat(r.note?[[L(r.note),'']]:[]),L(r.label)));svg.append(g);});
    return el('div',{},legend([[T('median (p50)','trung vị (p50)'),DK],[T('p90 (9 in 10 at or below)','p90 (9/10 bằng hoặc thấp hơn)'),LT]]),svg,
      el('div',{class:'meta'},T('Log scale: each grid step is 10× the one before, so minutes and days fit on one axis. Right column: median → p90.','Thang log: mỗi vạch lớn gấp 10 lần vạch trước, để phút và ngày nằm trên cùng một trục. Cột phải: trung vị → p90.')),
      tableView([[T('Step','Bước')],[T('Median (p50)','Trung vị (p50)'),'r'],['p90','r'],['PRs','r']],rows.map(r=>[L(r.label),r.p50==null?'—':tl(r.p50),r.p90==null?'—':tl(r.p90),r.n])));}
  // dumbbell: baseline (100%) -> now, one shared axis indexed to the baseline
  function dumbbells(rows){const W_=1000,rowH=32,ml=300,mr=70,H=rows.length*rowH+30,vals=rows.map(r=>r.base?100*r.now/r.base:null).filter(v=>v!=null),hi=niceMax(Math.max(150,...vals)),iw=W_-ml-mr,x=v=>ml+iw*Math.min(v,hi)/hi;
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('Now as a percent of the baseline','Hiện tại tính theo % của baseline')});
    [0,50,100,150,hi].filter((v,i,a)=>a.indexOf(v)===i&&v<=hi).forEach(v=>{const xx=x(v);svg.append(sv('line',{x1:xx,x2:xx,y1:4,y2:H-22,class:v===100?'r11-rule':'r11-grid'}));const t=sv('text',{x:xx,y:H-6,class:'r11-ax','text-anchor':'middle'});t.textContent=v+'%';svg.append(t);});
    rows.forEach((r,i)=>{const yy=i*rowH+18,idx=r.base&&r.now!=null?100*r.now/r.base:null,g=sv('g',{class:'r11-col'});
      const tl=sv('text',{x:ml-10,y:yy+4,class:'r11-lab','text-anchor':'end'});tl.textContent=L(r.label);g.append(tl);
      if(idx==null){const t=sv('text',{x:ml,y:yy+4,class:'r11-ax'});t.textContent=r.na?L(r.na):T('no data yet','chưa có dữ liệu');g.append(t);svg.append(g);return;}
      const same=Math.abs(idx-100)<5,col=same?'var(--text-muted)':'var(--series-1)';   // round 2 G1: one sample, no better / worse colour
      g.append(sv('line',{x1:x(100),x2:x(idx),y1:yy,y2:yy,stroke:col,'stroke-width':2,'stroke-linecap':'round'}));
      g.append(sv('circle',{cx:x(100),cy:yy,r:5,fill:'var(--text-muted)',stroke:'var(--surface-1)','stroke-width':2}));
      g.append(sv('circle',{cx:x(idx),cy:yy,r:6,fill:col,stroke:'var(--surface-1)','stroke-width':2}));
      const left=idx<100&&x(idx)-70>ml,tv=sv('text',{x:idx>=100?x(Math.min(idx,hi))+12:left?x(idx)-12:x(100)+12,y:yy+4,class:'r11-val','text-anchor':idx>=100||!left?'start':'end'});tv.textContent=`${Math.round(idx)}%`;g.append(tv);
      const hit=sv('rect',{x:0,y:yy-14,width:W_,height:rowH,fill:'transparent'});g.append(hit);
      hover(hit,e=>showTip(e,[[`${fmt(r.now)} ${r.unit}`,T('now','hiện tại'),col],[`${fmt(r.base)} ${r.unit}`,T('baseline','baseline'),'var(--text-muted)'],[`${Math.round(idx)}%`,T('of baseline','so với baseline')]],L(r.label)));svg.append(g);});
    return el('div',{},legend([[T('baseline (100%)','baseline (100%)'),'var(--text-muted)'],[T('now (one sample, % of baseline)','hiện tại (một mẫu, % baseline)'),'var(--series-1)']]),svg);}
  const csvDl=(name,cols,rows)=>{const q=v=>{v=v==null?'':String(v);return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v;};
    const b=new Blob([[cols.join(','),...rows.map(r=>r.map(q).join(','))].join('\n')],{type:'text/csv'});const a=el('a',{href:URL.createObjectURL(b),download:name});document.body.append(a);a.click();a.remove();};

  // ---------- range filter (GPU / CPU / Retry / PRs): every number on those tabs is recomputed here from D.f (one entry per UTC day)
  const F=D.f,DAY0=Date.parse(F.d0+'T00:00:00Z'),dstr=i=>new Date(DAY0+i*864e5).toISOString().slice(0,10),dix=s=>Math.round((Date.parse(s+'T00:00:00Z')-DAY0)/864e5);
  const NL=Date.parse(D.made)<Date.parse(D.until)&&F.n>1?F.n-2:F.n-1,RG={a:Math.max(0,NL-29),b:NL,p:'30'};   // WP-C (content plan 2.1 / 4.6): default = the last 30 days; CI cost and its 44-day window are gone
  try{const s=JSON.parse(localStorage.getItem('r11range')||'null');   // this viewer's last choice (a preset follows the newest data)
    if(s&&s.p&&s.p!=='custom'){RG.p=s.p;RG.a=s.p==='all'?0:Math.max(0,NL+1-(+s.p||30));RG.b=NL;}   // round 5 D14: a stored choice ends on the last full day too, as the buttons do
    else if(s&&s.p==='custom'){const a=dix(s.a),b=dix(s.b);if(!isNaN(a)&&!isNaN(b)){RG.b=Math.max(0,Math.min(b,NL));RG.a=Math.max(0,Math.min(a,RG.b));RG.p='custom';}}}catch(_){}
  const rnd=(x,nd=1)=>x==null?null:Math.round(x*Math.pow(10,nd))/Math.pow(10,nd);
  const pctJ=(a,p)=>{a=a.filter(x=>x!=null).sort((x,y)=>x-y);return a.length?a[Math.min(a.length-1,Math.floor(p*(a.length-1)+.5))]:null;};
  const p59=(vals,k=1,nd=1)=>{const a=vals.filter(v=>v!=null).map(v=>v*k);return {p50:rnd(pctJ(a,.5),nd),p90:rnd(pctJ(a,.9),nd),n:a.length};};
  const undz=z=>{const o=[];let s=0;(z||[]).forEach((v,i)=>{s=i?s+v:v;o.push(s/10);});return o;};
  const inR=d=>d>=RG.a&&d<=RG.b;
  const dsum=(obj,len)=>{const t=new Array(len).fill(0);for(const[d,v]of Object.entries(obj||{}))if(inR(+d))v.forEach((x,i)=>t[i]+=x);return t;};
  const dcat=obj=>{let o=[];for(const[d,z]of Object.entries(obj||{}))if(inR(+d))o=o.concat(undz(z));return o;};
  const histJ=(vals,n=12,step=.5)=>{if(!vals.length)return null;const top=pctJ(vals,.95)||Math.max(...vals);let w=Math.max(top/n,step);w=Math.round(w/step)*step||step;
    const bins=Array.from({length:n},(_,i)=>({lo:rnd(i*w),hi:rnd((i+1)*w),n:0}));vals.forEach(v=>bins[Math.min(n-1,Math.floor(v/w))].n++);bins[n-1].open=true;
    return {bins,p50:rnd(pctJ(vals,.5)),p90:rnd(pctJ(vals,.9)),n:vals.length};};
  const unionJ=iv=>{let t=0,cs=null,ce=null;iv.slice().sort((x,y)=>x[0]-y[0]||x[1]-y[1]).forEach(([a,b])=>{if(ce==null||a>ce){if(ce!=null)t+=ce-cs;cs=a;ce=b;}else ce=Math.max(ce,b);});if(ce!=null)t+=ce-cs;return t/10;};
  const MERGED=new Set(F.merged.map(String));
  const costJ=(m,step)=>{const o={};[['merged',k=>MERGED.has(k)],['all',()=>true]].forEach(([sc,keep])=>{const vals=Object.entries(m).filter(([k])=>keep(k)).map(([,v])=>v/60);
    o[sc]={hist:histJ(vals,12,step),stats:p59(vals,1,1),total:rnd(vals.reduce((s,v)=>s+v,0)),prs:vals.length};});return o;};
  const waitsJ=(W_,keys)=>{const m={};keys.forEach(p=>{m[p]=unionJ(((W_||{})[p]||[]).filter(x=>inR(x[0])).map(x=>[x[1],x[2]]));});return m;};
  const SGN=Object.fromEntries((D.retry.sigs||[]).map(x=>[x.sig,x.name]));
  function compute(){const days=RG.b-RG.a+1,S_=F.S,dl=[];for(let i=RG.a;i<=RG.b;i++)dl.push(i);
    // ---- GPU
    const pipes={};let gA=0;
    const sumD=(pl,i)=>{const v=(F.gpu.pipes[pl].day||{})[i];return v||[0,0,0,0,0,0,0,0];};
    const prG={},prB={};F.gpu.pr.forEach(([p,d,gm,gu,bm,bu,ran])=>{if(!inR(d))return;const k=String(p);if(ran){prG[k]=(prG[k]||0)+(gm+gu)/10;}
      if(bm)(prB[k]=prB[k]||[0,0])[0]+=bm;if(bu)(prB[k]=prB[k]||[0,0])[1]+=bu;});
    F.pl.forEach((pl,ix)=>{const P=F.gpu.pipes[pl],t=dsum(P.day,8),gm=t[0]+t[1],bp=Object.values(prB).map(x=>x[ix]).filter(x=>x>0);
      pipes[pl]={name:D.gpu.pipes[pl].name,builds:t[6],builds_ran:t[7],prs:bp.length,jobs:t[5],gpu_h:rnd(gm/60),gpu_h_day:rnd(gm/60/days),
        builds_pr:p59(bp,1,0),job_exec:p59(dcat(P.ex)),job_queue:p59(dcat(P.q)),build_e2e:p59(dcat(P.e2e)),build_run:p59(dcat(P.run)),
        first_fail_pct:t[3]?rnd(100*t[4]/t[3]):null};gA+=gm;});
    const tot=Object.values(prG).reduce((s,v)=>s+v,0);
    const gpu={days,gpu_h:rnd(tot/60),gpu_h_day:rnd(tot/60/days),prs:Object.keys(prG).length,gpu_pr:p59(Object.values(prG),1/60),pipes,
      series:dl.map(i=>{let a=0,b=0;F.pl.forEach(pl=>{const v=sumD(pl,i);a+=v[0];b+=v[1];});return {d:dstr(i),a:rnd(a/60),b:rnd(b/60)};}),
      cancel_gpu_h:rnd(F.pl.reduce((s,pl)=>s+dsum(F.gpu.pipes[pl].day,8)[2],0)/60),views:costJ(prG,.5),wait_views:costJ(waitsJ(F.gpu.wait,Object.keys(prG)),.5)};
    // ---- CPU
    const C_=F.cpu,ct=dsum(C_.day,6),ctot=ct[0]+ct[1],cpr={},crn={};
    C_.pr.forEach(([p,d,m,r])=>{if(!inR(d))return;const k=String(p);cpr[k]=(cpr[k]||0)+m/10;crn[k]=(crn[k]||0)+r;});
    const push={};Object.entries(D.commits).forEach(([p,cs])=>cs.forEach(c=>{if(inR(dix(c[1].slice(0,10)))&&(c[2]+c[5]+c[6])>0)push[p]=(push[p]||0)+1;}));
    const HQ=!!C_.q_ok;
    const wfs=Object.entries(C_.wf).map(([name,w])=>{const t=dsum(w.day,5);return {name,job_h:rnd(t[0]/60),min:t[0],share:ctot?rnd(100*t[0]/ctot):0,jobs:t[1],runs:t[2],
      exec:p59(dcat(w.ex)),delay:p59(dcat(w.sd)),queue:HQ?p59(dcat(w.q)):null,rerun:t[3],rerun_h:rnd(t[4]/60)};}).filter(w=>w.jobs).sort((x,y)=>y.min-x.min);
    const cpu={job_h:rnd(ctot/60),job_h_day:rnd(ctot/60/days),jobs:ct[2],runs:ct[5],prs:Object.keys(cpr).length,job_pr:p59(Object.values(cpr),1/60),
      runs_pr:p59(Object.values(crn),1,0),pushes_pr:p59(Object.values(push),1,0),exec_cq:p59(dcat(C_.cq.ex)),
      queue_cq:HQ?p59(dcat(C_.cq.q)):null,delay_cq:p59(dcat(C_.cq.sd)),queue_all:HQ?{}:null,queue_cov:D.cpu.queue_cov,
      rerun_h:rnd(ct[1]/60),rerun_share:ctot?rnd(100*ct[1]/ctot):null,rerun_jobs:ct[3],
      series:dl.map(i=>{const v=(C_.day||{})[i]||[0,0];return {d:dstr(i),a:rnd(v[0]/60),b:rnd(v[1]/60,2)};}),workflows:wfs,views:costJ(cpr,.5),
      wait_views:HQ?costJ(waitsJ(C_.wait,Object.keys(cpr)),.5):null};
    // ---- Retry
    const R_=F.retry,ev=R_.ev.filter(e=>inR(e[0])).map(e=>({kind:S_[e[1]],bk:!e[2],pipeline:S_[e[3]],step:S_[e[4]],then:S_[e[5]],auto:e[6],cls:S_[e[7]],evidence:S_[e[8]],lost:e[9]}));
    const bk=ev.filter(e=>e.bk),gh=ev.filter(e=>!e.bk),L_=a=>a.reduce((s,e)=>s+(e.lost||0),0),cnt=(a,f_)=>a.reduce((o,e)=>{const k=f_(e);o[k]=(o[k]||0)+1;return o;},{});
    const bycls={};Object.keys(D.cls).forEach(c=>{const es=ev.filter(e=>e.cls===c);bycls[c]={n:es.length,ok:es.filter(e=>e.then==='passed').length,gpu_h:rnd(L_(es.filter(e=>e.bk))/60),cpu_h:rnd(L_(es.filter(e=>!e.bk))/60)};});
    const den={};R_.den.forEach(([d,s,p,st,a,b])=>{if(!inR(d))return;const k=`${s}|${S_[p]}|${S_[st]}`;const x=den[k]=den[k]||[0,0];x[0]+=a;x[1]+=b;});
    const st={};ev.forEach(e=>{const parts=e.step.split(',');parts.forEach(s=>{const k=`${e.bk?0:1}|${e.pipeline}|${s}`;const x=st[k]=st[k]||{system:e.bk?'Buildkite':'GitHub Actions',pipeline:e.pipeline,step:s,n:0,ok:0,again:0,lost:0,cls:{},kinds:{}};
      x.n++;x.ok+=e.then==='passed';x.again+=['failed','failure','timed_out'].includes(e.then);x.lost+=(e.lost||0)/Math.max(1,parts.length);x.cls[e.cls]=(x.cls[e.cls]||0)+1;x.kinds[e.kind]=(x.kinds[e.kind]||0)+1;});});
    const steps=Object.entries(st).map(([k,x])=>{const d=den[k]||[0,0];return Object.assign(x,{first:d[0],first_fail:d[1],fail_pct:d[0]?rnd(100*d[1]/d[0]):null,lost_h:rnd(x.lost/60),unit:x.system==='Buildkite'?'GPU-h':'CPU-h'});})
      .sort((x,y)=>(x.system!=='Buildkite')-(y.system!=='Buildkite')||y.lost_h-x.lost_h).slice(0,40);
    const sg={};ev.forEach(e=>{const s=sg[e.evidence]=sg[e.evidence]||{n:0,cls:'',gpu:0};s.n++;s.cls=e.cls;s.gpu+=e.bk?(e.lost||0):0;});
    const qd=dsum(R_.q,3);
    // retries that never pass: one work item = pipeline + PR commit + job label; only the tries inside the range count
    const tb={};[1,2,3,4,5].forEach(k=>tb[k]={tries:k,passed:0,never:0,gpu_never:0,gpu_never_q:0,hours:[]});
    for(const[d,n]of Object.entries(R_.pass1))if(inR(+d))tb[1].passed+=n;
    R_.passn.forEach(ds=>{const k=ds.filter(inR).length;if(k)tb[Math.min(k,5)].passed++;});
    const top={};R_.fails.forEach(([pi,wl,pr,at])=>{const rs=at.filter(x=>inR(x[0]));if(!rs.length)return;const n=rs.length,ok=rs.some(x=>x[1]),b=tb[Math.min(n,5)];
      if(ok){b.passed++;return;}const g=rs.reduce((s,x)=>s+x[2],0)/10,gq=rs.reduce((s,x)=>s+x[3],0)/10,hrs=(rs[rs.length-1][5]-rs[0][4])/600;
      b.never++;b.gpu_never+=g;b.gpu_never_q+=gq;b.hours.push(hrs);
      if(n>=2){const key=F.pl[pi]+'|'+S_[wl],t=top[key]=top[key]||{pipeline:F.pl[pi],workload:S_[wl],chains:0,tries:0,gpu:0,gpu_q:0,hours:[],sig:{},cls:{},prs:new Set()};
        t.chains++;t.tries+=n;t.gpu+=g;t.gpu_q+=gq;t.hours.push(hrs);t.prs.add(pr);rs.forEach(x=>{if(S_[x[6]]){t.sig[S_[x[6]]]=(t.sig[S_[x[6]]]||0)+1;t.cls[S_[x[7]]]=(t.cls[S_[x[7]]]||0)+1;}});}});
    const most=o=>{let k=null,m=0;for(const[x,v]of Object.entries(o))if(v>m){k=x;m=v;}return k;};
    const tops=Object.values(top).map(t=>{const cls=most(t.cls)||'unknown',sig=most(t.sig);return {pipeline:t.pipeline,workload:t.workload,chains:t.chains,tries:t.tries,prs:t.prs.size,
      gpu_h:rnd(t.gpu/60),gpu_h_q:rnd(t.gpu_q/60),hours:p59(t.hours,1,1),sig,sig_name:sig?(SGN[sig]||[sig,sig]):null,cls,nonretry:['config','test'].includes(cls)};}).sort((x,y)=>y.gpu_h-x.gpu_h);
    const multi=[2,3,4,5].map(k=>tb[k]);
    const retry={n:ev.length,bk:bk.length,gh:gh.length,ok:ev.filter(e=>e.then==='passed').length,bk_ok:bk.filter(e=>e.then==='passed').length,gh_ok:gh.filter(e=>e.then==='passed').length,
      gpu_h:rnd(L_(bk)/60),cpu_h:rnd(L_(gh)/60),share_gpu:tot?rnd(100*L_(bk)/tot):null,kinds:cnt(ev,e=>e.kind),auto:ev.filter(e=>e.auto).length,bycls,steps,
      sigs:Object.entries(sg).map(([k,v])=>({sig:k,name:SGN[k]||[k,k],cls:v.cls,n:v.n,gpu_h:rnd(v.gpu/60),line:(R_.line||{})[k]||''})).sort((x,y)=>y.n-x.n),
      per_day_gpu:rnd(L_(bk)/60/days,2),gpu_h_queue_add:rnd(qd[1]/60),queue_jobs:qd[0],queue_gpu_h:rnd(qd[2]/60),
      never:{bins:[1,2,3,4,5].map(k=>{const b=tb[k];return {tries:k,passed:b.passed,never:b.never,gpu_h:rnd(b.gpu_never/60),gpu_h_q:rnd(b.gpu_never_q/60),hours:p59(b.hours,1,1)};}),
        top:tops.slice(0,15),chains:multi.reduce((s,b)=>s+b.never,0),gpu_h:rnd(multi.reduce((s,b)=>s+b.gpu_never,0)/60),gpu_h_q:rnd(multi.reduce((s,b)=>s+b.gpu_never_q,0)/60),
        nonretry_gpu_h:rnd(tops.filter(t=>t.nonretry).reduce((s,t)=>s+t.gpu_h,0)),nonretry_chains:tops.filter(t=>t.nonretry).reduce((s,t)=>s+t.chains,0)}};
    // ---- PRs: commit rows whose first CI is in the range, summed per PR
    const commits={},prs=[];
    Object.entries(D.commits).forEach(([p,cs])=>{const k=cs.filter(c=>inR(dix(c[1].slice(0,10))));if(k.length)commits[p]=k;});
    Object.entries(commits).forEach(([p,cs])=>{const m=F.meta[p]||['','',null,''],s=i=>cs.reduce((a,c)=>a+(c[i]||0),0);
      prs.push([+p,m[0],m[1],cs.length,s(2),rnd(s(3)),s(4),s(5),s(6),rnd(s(7)),s(8),s(11),m[2],m[3]]);});
    prs.sort((x,y)=>(y[9]||0)-(x[9]||0));
    return {W:`${dstr(RG.a)} → ${dstr(RG.b)}`,days,gpu,cpu,retry,prs,commits};}
  let X=compute();window.R11X=X;   // ux_ui.py tabQ (the Question / Answer box) answers for the same range
  setTimeout(()=>dispatchEvent(new Event('r11range')),0);
  // v2 (5.4): the GPU · CPU usage sub-tab has ONE controls bar: GPU / CPU switch + window, at the top of the tab.
  // #r1130/cpu (old tab) opens it on CPU; the URL keeps the old #view/tab form.
  let HW=/^#r1130\/cpu\b/.test(location.hash)?'cpu':'gpu';
  {const s0=window.vizNav&&vizNav.state;if(s0&&s0.v==='r1130'&&s0.sub==='cpu')HW='cpu';}
  const applyHW=()=>{const g=document.querySelector('section[data-r11="baseline"] .r11-gpu'),c=sec('cpu'),k=sec('cap');if(g)g.classList.toggle('r11-hwoff',HW!=='gpu');if(c)c.classList.toggle('r11-hwoff',HW!=='cpu');
    if(k)k.classList.toggle('r11-hwoff',HW!=='gpu');   // the GPU queue section belongs to the GPU side only
    document.querySelectorAll('.r11-hw [data-k]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.k==='hw'+HW)));};
  addEventListener('viewchange',e=>{const d=e.detail||{};if(d.v==='r1130'&&d.t==='baseline'&&d.sub){HW=d.sub==='cpu'?'cpu':'gpu';applyHW();}});
  function rangeBar(withHw){const n=F.n,PRE=[['7','Last 7 d','7 ngày qua'],['14','Last 14 d','14 ngày qua'],['30','Last 30 d','30 ngày qua'],['all','All','Tất cả']];
    // round 5 D14: the day that is still filling cannot be chosen as a full day (date inputs and typed dates stop at the last full day NL)
    const set=(a,b,p)=>{RG.a=Math.max(0,Math.min(a,NL));RG.b=Math.max(RG.a,Math.min(b,NL));RG.p=p;X=compute();renderRange();
      try{localStorage.setItem('r11range',JSON.stringify({p,a:dstr(RG.a),b:dstr(RG.b)}));}catch(_){}};
    const btn=([k,en,vi])=>el('button',{type:'button',class:'r11-rp'+(RG.p===k?' on':''),'aria-pressed':String(RG.p===k),'data-k':'p'+k,onclick:()=>set(k==='all'?0:NL+1-(+k),NL,k)},T(en,vi));
    const inp=(k,v,lab,fn)=>el('input',{type:'date',class:'r11-date','data-k':k,min:F.d0,max:dstr(NL),value:dstr(v),'aria-label':lab,
      onchange:e=>{const i=dix(e.target.value);if(!isNaN(i))fn(i);}});
    const hwb=(k,lab)=>el('button',{type:'button','aria-pressed':String(HW===k),'data-k':'hw'+k,onclick:()=>{HW=k;applyHW();}},lab);
    return el('div',{class:'r11-range rd-ctl',role:'group','aria-label':withHw?T('Controls for this tab','Điều khiển của tab này'):T('Time range for this tab','Khoảng thời gian của tab này')},
      withHw?el('span',{class:'rd-seg r11-hw',role:'group','aria-label':T('Hardware','Phần cứng')},hwb('gpu','GPU · Buildkite'),hwb('cpu','CPU · GitHub Actions')):null,
      el('span',{class:'rd-seg'},PRE.map(btn)),
      el('span',{class:'r11-dates'},inp('from',RG.a,T('From (UTC day)','Từ (ngày UTC)'),i=>set(i,Math.max(i,RG.b),'custom')),' – ',
        inp('to',RG.b,T('To (UTC day, included)','Đến (ngày UTC, tính cả ngày này)'),i=>set(Math.min(RG.a,i),i,'custom'))),
      el('span',{class:'sp'}),
      el('span',{class:'r11-rtxt meta'},el('b',{},X.W),` · ${T(`${X.days} ${X.days===1?'day':'days'}`,`${X.days} ngày`)} · `,
        T(`data ${F.d0} → ${dstr(n-1)} (UTC)`,`dữ liệu ${F.d0} → ${dstr(n-1)} (UTC)`),NL<n-1?T(` · ${dstr(n-1)} is still filling: the buttons and the date fields stop at ${dstr(NL)}`,` · ngày ${dstr(n-1)} chưa đủ dữ liệu: các nút chọn nhanh và ô ngày dừng ở ${dstr(NL)}`):''));}
  function renderRange(){const a=document.activeElement,k=a&&a.dataset?a.dataset.k:null,sc=a&&a.closest?a.closest('section[data-r11]'):null;
    rBaseline();rCpu();rRetry();rPrs();rGreen();window.R11X=X;dispatchEvent(new Event('r11range'));
    if(k&&sc){const t=sc.querySelector(`.r11-range [data-k="${k}"]`);if(t)t.focus();}}

  // ================= Overview (2026-12-04): CI health scorecard, what stands out, trend around the CI change.
  // Practice it follows: overview first, details on demand; each KPI = value + change vs the window before + trend;
  // unit costs (per PR) next to totals; median / p90, no means of durations; a marked change date with before / after
  // levels; n shown and small samples not judged. One metric engine (ovM) for any day range [a, b], built once from the
  // per-day data D.f, so the window, the window before it, the 7-day blocks and before / after share one definition.
  const OVD=(()=>{const a=Array.from({length:F.n},()=>({g:0,gr:0,gc:0,f:0,ff:0,c:0,cr:0,cf:0,cff:0,lg:0,lc:0,mg:0,pd:0,pg:[],pc:[],q:[],mr:[],tg:[],u:null,sg:0,sp:[]}));
    F.pl.forEach(pl=>{const P=F.gpu.pipes[pl];
      for(const[d,v]of Object.entries(P.day||{})){const x=a[+d];if(!x)continue;x.g+=v[0]+v[1];x.gr+=v[1];x.gc+=v[2];x.f+=v[3];x.ff+=v[4];}
      for(const[d,z]of Object.entries(P.q||{})){const x=a[+d];if(x)x.q=x.q.concat(undz(z));}});
    F.gpu.pr.forEach(r=>{if(r[6]&&a[r[1]])a[r[1]].pg.push(r[0]);});
    // round 5 D5: k3-multiprocess-smoke PR work (outside the Usage GPU scope): sg = GPU-min, sp = PRs that ran it, per day
    {const SM=F.gpu.smoke||{};for(const[d,v]of Object.entries(SM.day||{})){if(a[+d])a[+d].sg=v;}(SM.pr||[]).forEach(r=>{if(a[r[1]])a[r[1]].sp.push(r[0]);});}
    for(const[d,v]of Object.entries(F.cpu.day||{})){const x=a[+d];if(x){x.c+=v[0]+v[1];x.cr+=v[1];}}
    F.cpu.pr.forEach(r=>{if(a[r[1]])a[r[1]].pc.push(r[0]);});
    F.retry.den.forEach(r=>{const x=a[r[0]];if(x&&r[1]===1){x.cf+=r[4];x.cff+=r[5];}});
    F.retry.ev.forEach(e=>{const x=a[e[0]];if(x){if(e[2])x.lc+=e[9];else x.lg+=e[9];}});
    for(const m of Object.values(F.meta)){if(!m[1])continue;const x=a[dix(m[1])];if(x){x.mg++;x.mr.push(m);if(m[2]!=null)x.tg.push(m[2]);}}
    a.forEach(x=>{x.pd=new Set(x.pg).size;});
    const C=D.cap;if(C&&C.node_days)C.node_days.forEach(d=>{const x=a[dix(d.day)];if(x)x.u=(C.nodes||[]).reduce((t,k)=>t+((d[k]||{}).gpu_h||0),0);});
    return a;})();
  const OVK=['g','gr','gc','f','ff','c','cr','cf','cff','lg','lc','mg','pd'],OVCAP=D.cap?(D.cap.node_gpus||0)*(D.cap.nodes||[]).length*24:0;
  const ovM=(a,b)=>{a=Math.max(0,a);b=Math.min(F.n-1,b);if(b<a)return null;const o={};OVK.forEach(k=>o[k]=0);const pg=new Set(),pc=new Set(),qs=[],ts=[];let u=0,ud=0;
    let sg=0;const pgs=new Set();
    for(let i=a;i<=b;i++){const x=OVD[i];OVK.forEach(k=>o[k]+=x[k]);x.pg.forEach(p=>{pg.add(p);pgs.add(p);});x.sp.forEach(p=>pgs.add(p));sg+=x.sg;x.pc.forEach(p=>pc.add(p));qs.push(x.q);ts.push(x.tg);if(x.u!=null){u+=x.u;ud++;}}
    const q=[].concat(...qs),t=[].concat(...ts),n=b-a+1,rows=[];for(let i=a;i<=b;i++)OVD[i].mr.forEach(m=>rows.push(m));
    const green=rows.filter(m=>m[2]!=null),lab=green.filter(m=>(m[7]||0)>1/60),nl=green.filter(m=>!((m[7]||0)>1/60)),ng=rows.filter(m=>m[12]),col=(a_,i)=>a_.map(m=>m[i]).filter(v=>v!=null);
    return {rows,green,lab,ng,ttgNL:pctJ(col(nl,2),.5),ttgNL90:pctJ(col(nl,2),.9),o2m:pctJ(col(rows,11),.5),o2m90:pctJ(col(rows,11),.9),labShare:green.length?100*lab.length/green.length:null,lw50:pctJ(col(lab,7),.5),lw90:pctJ(col(lab,7),.9),ngN:rows.length?ng.length:null,
      smokeH:sg/60,gpuDayS:(o.g+sg)/60/n,gpuPrS:pgs.size?(o.g+sg)/60/pgs.size:null,prsGS:pgs.size,
      a,b,days:n,gpuH:o.g/60,cpuH:o.c/60,lostG:o.lg/60,merged:o.mg,prsG:pg.size,prsC:pc.size,q50:pctJ(q,.5),ttg90:pctJ(t,.9),utilDays:ud,
      gpuDay:o.g/60/n,gpuPr:pg.size?o.g/60/pg.size:null,cpuDay:o.c/60/n,cpuPr:pc.size?o.c/60/pc.size:null,ttg:pctJ(t,.5),q90:pctJ(q,.9),mergeDay:o.mg/n,prsDay:o.pd/n,
      passG:o.f?100*(1-o.ff/o.f):null,passC:o.cf?100*(1-o.cff/o.cf):null,wasteG:o.g?100*o.lg/o.g:null,rerunC:o.c?100*o.cr/o.c:null,util:ud&&OVCAP?100*u/(OVCAP*ud):null,
      n:{ttgNL:nl.length,o2m:rows.length,labShare:green.length,ngN:rows.length,gpuDay:n,gpuPr:pg.size,cpuDay:n,cpuPr:pc.size,ttg:t.length,q90:q.length,mergeDay:n,prsDay:n,passG:o.f,passC:o.cf,wasteG:o.f,rerunC:n,util:ud}};};
  // check_data.py reads this: the scorecard numbers of the current window, to compare with an independent recomputation from the raw tables
  window.R11OV=()=>{const m=ovM(RG.a,RG.b),k=['gpuH','cpuH','lostG','merged','q50','q90','ttg','ttg90','passG','passC','o2m','ngN','labShare','lw50','lw90','ttgNL'],o={from:dstr(RG.a),to:dstr(RG.b),n:m.n};k.forEach(x=>o[x]=m[x]);return o;};
  // dir: -1 = lower is better, 1 = higher is better, 0 = context (never judged). pt = a share, compared in percentage points. min = sample needed to judge.
  const uMin=()=>T('min','phút'),uH=()=>T('h','giờ'),uP=()=>'%',uN=()=>'';
  const OVM={
    gpuDay:{l:['GPU hours a day','Giờ GPU mỗi ngày'],u:UG,dir:-1,min:3,x:m=>T(`${big(m.gpuH)} GPU-h in ${m.days} days`,`${big(m.gpuH)} giờ GPU trong ${m.days} ngày`),
      d:['Job run minutes × GPUs the job asks for, MP suite + unit tests on PRs, per calendar day.','Số phút chạy của job × số GPU job yêu cầu, bộ MP + unit test trên PR, tính theo ngày lịch.'],r:['A total: it falls whenever fewer PRs come in, so read it with the per-PR number (FinOps: unit cost next to total cost).','Là tổng: nó giảm mỗi khi ít PR hơn, nên đọc cùng số theo mỗi PR (FinOps: chi phí đơn vị đi cạnh tổng chi phí).']},
    gpuPr:{l:['GPU hours per PR','Giờ GPU mỗi PR'],u:UG,dir:-1,min:10,x:m=>T(`${fmt(m.prsG)} PRs ran a GPU job`,`${fmt(m.prsG)} PR có chạy job GPU`),
      d:['GPU hours of the window ÷ PRs that ran at least one GPU job in it. Failed and retried runs are included.','Giờ GPU của khung ÷ số PR có chạy ít nhất một job GPU trong khung. Tính cả lần chạy lỗi và chạy lại.'],r:['The unit cost: does not move with PR traffic, so it is the number that shows a CI change (FinOps “cost per outcome”).','Chi phí đơn vị: không đổi theo lượng PR, nên đây là số cho thấy tác dụng của thay đổi CI (FinOps “chi phí trên mỗi kết quả”).']},
    cpuDay:{l:['CPU hours a day','Giờ CPU mỗi ngày'],u:UC,dir:-1,min:3,x:m=>T(`${big(m.cpuH)} CPU-h in ${m.days} days · ${big(m.cpuPr)} per PR (${fmt(m.prsC)} PRs)`,`${big(m.cpuH)} giờ CPU trong ${m.days} ngày · ${big(m.cpuPr)} mỗi PR (${fmt(m.prsC)} PR)`),
      d:['Hours of GitHub Actions jobs on PR commits (one job = one runner), per calendar day.','Số giờ job GitHub Actions trên commit của PR (một job = một runner), tính theo ngày lịch.'],r:['GitHub splits usage (minutes by workflow) from performance (run time, queue time); no published target.','GitHub tách mức dùng (phút theo workflow) khỏi hiệu năng (thời gian chạy, chờ); không có mục tiêu công bố.']},
    cpuPr:{l:['CPU hours per PR','Giờ CPU mỗi PR'],u:UC,dir:-1,min:10,d:['CPU hours of the window ÷ PRs with a GitHub Actions job in it.','Giờ CPU của khung ÷ số PR có job GitHub Actions trong khung.'],r:['Unit cost on the CPU side.','Chi phí đơn vị ở phía CPU.']},
    ttg:{l:['Last push → all checks green','Push cuối → mọi check xanh'],u:uH,dir:-1,min:10,tag:['median','trung vị'],x:m=>T(`p90 ${h1(m.ttg90)} h · ${fmt(m.n.ttg)} PRs merged in the window`,`p90 ${h1(m.ttg90)} giờ · ${fmt(m.n.ttg)} PR merge trong khung`),
      d:['PRs merged in the window: last push → the four required checks green on that commit. Includes waiting for the full label.','PR merge trong khung: lần push cuối → bốn check bắt buộc xanh trên commit đó. Gồm cả thời gian chờ nhãn full.'],r:['GPU-heavy CI elsewhere: PyTorch flags a median above 2 h; Chromium aims at a 40 min median. Median and p90, never the mean.','CI nặng GPU ở nơi khác: PyTorch cảnh báo khi trung vị trên 2 giờ; Chromium nhắm trung vị 40 phút. Dùng trung vị và p90, không dùng trung bình.']},
    q90:{l:['Wait for a GPU agent','Chờ agent GPU'],u:uMin,dir:-1,min:50,tag:['p90','p90'],x:m=>T(`median ${h1(m.q50)} min · ${fmt(m.n.q90)} jobs`,`trung vị ${h1(m.q50)} phút · ${fmt(m.n.q90)} job`),
      d:['One GPU job: ready to run → started, MP suite + unit tests. 9 in 10 jobs wait this long or less.','Một job GPU: sẵn sàng chạy → bắt đầu, bộ MP + unit test. 9/10 job chờ bằng hoặc ít hơn.'],r:['Buildkite: queue wait is the signal of capacity; USE method: a steady wait means the pool is saturated, or jobs do not reach the free capacity; read it next to cluster use.','Buildkite: thời gian chờ queue là tín hiệu về năng lực; phương pháp USE: chờ đều đặn nghĩa là cụm đã bão hoà, hoặc job không tới được phần năng lực còn trống; đọc cùng với mức dùng cụm.']},
    ttgNL:{l:['Last push → green, full label already on','Push cuối → xanh, đã có nhãn full'],u:uH,dir:-1,min:10,tag:['median','trung vị'],x:m=>T(`p90 ${h1(m.ttgNL90)} h · ${fmt(m.n.ttgNL)} PRs`,`p90 ${h1(m.ttgNL90)} giờ · ${fmt(m.n.ttgNL)} PR`),
      d:['The same clock, only for PRs that did not wait for the full label after their last push.','Cùng thước đo đó, chỉ tính PR không phải chờ nhãn full sau lần push cuối.'],r:['What CI itself takes, without the wait for a person. DORA: fast feedback is about 10 minutes for the cheap tests; PyTorch flags a median above 2 h.','Phần thời gian của riêng CI, không gồm thời gian chờ người. DORA: phản hồi nhanh là khoảng 10 phút cho các test rẻ; PyTorch cảnh báo khi trung vị trên 2 giờ.']},
    o2m:{l:['PR opened → merged','PR mở → merge'],u:uH,dir:-1,min:10,tag:['median','trung vị'],x:m=>T(`p90 ${h1(m.o2m90)} h · ${fmt(m.n.o2m)} PRs merged`,`p90 ${h1(m.o2m90)} giờ · ${fmt(m.n.o2m)} PR đã merge`),
      d:['PRs merged in the window: creation → merge. Includes review and rework, not only CI.','PR merge trong khung: lúc tạo → lúc merge. Gồm cả review và sửa lại, không chỉ CI.'],r:['DORA “lead time for changes”, PR part. CI is a small share of it: compare with last push → green.','“Lead time for changes” của DORA, phần PR. CI chỉ chiếm một phần nhỏ: so với push cuối → xanh.']},
    labShare:{l:['Merged PRs that waited for the full label','PR đã merge phải chờ nhãn full'],u:uP,dir:-1,pt:1,min:10,x:m=>m.lw50==null?'':T(`that wait: median ${h1(m.lw50)} h · p90 ${h1(m.lw90)} h`,`thời gian chờ đó: trung vị ${h1(m.lw50)} giờ · p90 ${h1(m.lw90)} giờ`),
      d:['PRs whose full label was added more than 1 minute after their last push ÷ merged PRs that went green.','Số PR được gắn nhãn full sau lần push cuối hơn 1 phút ÷ số PR đã merge có đủ xanh.'],r:['A manual gate: the wait is a person, not a machine. No published band.','Gate thủ công: thứ phải chờ là con người, không phải máy. Không có ngưỡng công bố.']},
    ngN:{l:['Merged without all required checks green','Merge khi chưa xanh đủ check bắt buộc'],u:uN,dir:-1,abs:1,min:3,x:m=>T(`of ${fmt(m.n.ngN)} PRs merged in the window`,`trên ${fmt(m.n.ngN)} PR merge trong khung`),
      d:['Merged PRs where at least one of the four required checks was not green on the merged commit.','PR đã merge mà ít nhất một trong bốn check bắt buộc không xanh trên commit được merge.'],r:['A release control: expected 0 when the required checks protect the branch.','Một điểm kiểm soát phát hành: kỳ vọng bằng 0 khi các check bắt buộc bảo vệ nhánh.']},
    mergeDay:{l:['PRs merged a day','PR merge mỗi ngày'],u:uN,dir:0,min:3,x:m=>T(`${fmt(m.merged)} merged in the window`,`${fmt(m.merged)} PR merge trong khung`),
      d:['PRs merged into dev per calendar day (by merge time, UTC).','Số PR merge vào dev mỗi ngày lịch (theo giờ merge, UTC).'],r:['Throughput: context only. A cost that falls together with it may just be less work.','Thông lượng: chỉ để đối chiếu. Chi phí giảm cùng với nó có thể chỉ là ít việc hơn.']},
    prsDay:{l:['PRs running GPU CI a day','PR chạy CI GPU mỗi ngày'],u:uN,dir:0,min:3,d:['PRs with at least one GPU job that day, averaged over the days.','Số PR có ít nhất một job GPU trong ngày, lấy trung bình theo ngày.'],r:['Traffic: context for every total on this page.','Lượng PR: để đối chiếu với mọi con số tổng trên trang.']},
    passG:{l:['GPU jobs that pass on the first try','Job GPU đạt ngay lần đầu'],u:uP,dir:1,pt:1,min:50,x:m=>T(`${fmt(m.n.passG)} first tries`,`${fmt(m.n.passG)} lần chạy đầu`),
      d:['First attempts of GPU jobs that passed ÷ first attempts that finished (passed, failed or timed out).','Số lần chạy đầu của job GPU đạt ÷ số lần chạy đầu đã kết thúc (đạt, lỗi hoặc quá giờ).'],r:['CircleCI: above 90% is healthy. PyTorch drops a blocking job above 15% failures.','CircleCI: trên 90% là khoẻ. PyTorch gỡ job khỏi nhóm bắt buộc khi lỗi trên 15%.']},
    passC:{l:['CPU jobs that pass on the first try','Job CPU đạt ngay lần đầu'],u:uP,dir:1,pt:1,min:50,x:m=>T(`${fmt(m.n.passC)} first attempts`,`${fmt(m.n.passC)} lần chạy đầu`),
      d:['First attempts of GitHub Actions jobs that succeeded ÷ first attempts that finished.','Số lần chạy đầu của job GitHub Actions thành công ÷ số lần chạy đầu đã kết thúc.'],r:['Same band as the GPU side (above 90%).','Cùng ngưỡng với phía GPU (trên 90%).']},
    wasteG:{l:['GPU hours on failed tries that ran again','Giờ GPU cho lần lỗi phải chạy lại'],u:uP,dir:-1,pt:1,min:50,x:m=>T(`${big(m.lostG)} GPU-h of ${big(m.gpuH)}`,`${big(m.lostG)} trên ${big(m.gpuH)} giờ GPU`),
      d:['Run time of first tries that failed and then ran again ÷ all PR GPU hours. A first try that failed and nobody ran again is not counted.','Thời gian chạy của các lần đầu bị lỗi rồi phải chạy lại ÷ toàn bộ giờ GPU của PR. Lần đầu bị lỗi mà không ai chạy lại thì không tính.'],r:['Avoidable spend. No published band; Google reports about 1.5% of test runs flaky.','Chi phí tránh được. Không có ngưỡng công bố; Google ghi nhận khoảng 1,5% lần chạy test là flaky.']},
    rerunC:{l:['CPU hours spent on re-runs','Giờ CPU dùng cho chạy lại'],u:uP,dir:-1,pt:1,min:3,d:['Hours of re-run attempts of GitHub Actions jobs ÷ all CPU hours.','Số giờ của các lần chạy lại job GitHub Actions ÷ toàn bộ giờ CPU.'],r:['Retry overhead on the CPU side.','Phần chi cho chạy lại ở phía CPU.']},
    util:{l:['GPU cluster in use','Mức dùng cụm GPU'],u:uP,dir:0,pt:1,min:3,x:m=>T(`of ${fmt(OVCAP)} GPU-h a day rented · ${m.utilDays} days with node data`,`trên ${fmt(OVCAP)} giờ GPU thuê mỗi ngày · ${m.utilDays} ngày có dữ liệu node`),
      d:['GPU hours of all jobs on the cluster (every pipeline) ÷ GPU hours rented (GPUs × 24 h), on days with node data.','Giờ GPU của mọi job trên cụm (mọi pipeline) ÷ giờ GPU đã thuê (số GPU × 24 giờ), trên những ngày có dữ liệu node.'],r:['Fixed rent: the money question is use, not GPU-h × price. Buildkite: under 70% is spare capacity, over 95% a capacity problem. A daily average hides the busy hours: read it with the wait.','Thuê cố định: câu hỏi về tiền là mức dùng, không phải giờ GPU × giá. Buildkite: dưới 70% là còn dư, trên 95% là thiếu năng lực. Trung bình ngày che giờ cao điểm: đọc cùng thời gian chờ.']}};
  OVM.q90.form='band';OVM.wasteG.form='area';OVM.prsDay.form='cols';OVM.passG.ref=[90];OVM.passC.ref=[90];OVM.util.ref=[70,95];   // chart form by the job of the number; ref = published reference, not a target
  const ovF=(k,v)=>v==null?'—':OVM[k].pt?Number(v).toLocaleString('en-US',{minimumFractionDigits:1,maximumFractionDigits:1}):OVM[k].u===uN?fmt(Math.round(v*10)/10):big(v);
  const ovU=k=>{const u=OVM[k].u();return u==='%'?'%':(u?' '+u:'');};
  const ovOK=(k,m)=>m&&m[k]!=null&&(m.n[k]||0)>=OVM[k].min;
  // change of a metric between two periods; cls good / bad / flat / ctx. Under 5% (1 point for a share) reads as no change.
  const ovDelta=(k,cur,prev)=>{if(!ovOK(k,cur)||!ovOK(k,prev))return null;const M_=OVM[k],a=prev[k],b=cur[k];let d,txt,flat;
    if(M_.abs){d=b-a;flat=d===0;txt=`${d>=0?'+':'−'}${fmt(Math.abs(d))}`;}
    else if(M_.pt){d=b-a;flat=Math.abs(d)<1;txt=`${d>=0?'+':'−'}${fmt(Math.abs(Math.round(d*10)/10))} ${T('pt','điểm')}`;}
    else{if(!a)return null;d=100*(b-a)/a;flat=Math.abs(d)<5;txt=`${d>=0?'+':'−'}${fmt(Math.abs(Math.round(d)))}%`;}
    const cls=flat?'flat':M_.dir===0?'ctx':d*M_.dir>0?'good':'bad';
    return {d,txt,cls,arrow:flat?'→':d>0?'▲':'▼',word:cls==='good'?T('better','tốt hơn'):cls==='bad'?T('worse','xấu hơn'):cls==='flat'?T('no real change','gần như không đổi'):''};};
  const ovChip=d=>d?el('span',{class:'r11-dl '+d.cls},el('span',{'aria-hidden':'true'},d.arrow+' '),d.txt,d.word?' '+d.word:''):null;
  const OVB=(()=>{const o=[];for(let e=F.n-1;e-6>=0;e-=7)o.unshift(ovM(e-6,e));return o;})();   // 7-day blocks ending on the last data day: every block has each weekday once
  const OVSP=(()=>{const c=D.cap;if(!c||!c.split)return null;const i=dix(c.split.slice(0,10));return i>7&&i<F.n-2?i:null;})();   // day of the CI change
  const OVPR=D.cap&&D.cap.split_pr?'#'+D.cap.split_pr:'';
  const OVDG=((D.cap||{}).degraded||[]).map(d=>{const t0=Date.parse(F.d0+'T00:00:00Z');return [(Date.parse(d.start)-t0)/864e5,(Date.parse(d.end)-t0)/864e5];}).filter(d=>d[1]>d[0]);   // degraded windows as day positions
  const ovTipAt=(svg,xs,fn)=>{svg.addEventListener('pointermove',e=>{const r=svg.getBoundingClientRect(),vb=svg.viewBox.baseVal,px=(e.clientX-r.left)*vb.width/r.width;let bi=0,bd=1e9;xs.forEach((x,i)=>{if(x==null)return;const dd=Math.abs(x-px);if(dd<bd){bd=dd;bi=i;}});fn(e,bi);});svg.addEventListener('pointerleave',()=>{hideTip();fn(null,-1);});};
  // a share reads best against its whole: one thin bar on a 0–100 track, tick marks = the published reference
  function ovMeter(k,v){const M_=OVM[k];if(!M_.pt||v==null)return null;const W_=132,H=14,x=p=>W_*Math.max(0,Math.min(100,p))/100,rf=M_.ref||[];
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-meter'});
    svg.append(sv('rect',{x:0,y:4,width:W_,height:6,rx:3,class:'trk'}));
    if(v>0)svg.append(sv('rect',{x:0,y:4,width:Math.max(4,x(v)),height:6,rx:3,fill:'var(--series-1)'}));
    rf.forEach(p=>svg.append(sv('line',{x1:x(p),x2:x(p),y1:0,y2:H,class:'ref'})));
    hover(svg,e=>showTip(e,[[`${ovF(k,v)}%`,L(M_.l),'var(--series-1)']].concat(rf.length?[[rf.join('–')+'%',T('published reference, not an agreed target','mốc tham khảo đã công bố, không phải mục tiêu đã thống nhất')]]:[])));
    return svg;}
  // round 5 D5: the Usage GPU scope leaves out k3-multiprocess-smoke. When smoke work exists in either period, the change of a
  // GPU total is partly work that moved out of scope: the chip then carries no better / worse, and the with-smoke figure is shown.
  const OVS={gpuDay:'gpuDayS',gpuPr:'gpuPrS'};
  function ovScope(k,cur,prev){const ks=OVS[k];if(!ks||cur[ks]==null||!((cur.smokeH||0)>0||((prev||{}).smokeH||0)>0))return null;
    const p=prev&&prev[ks]?100*(cur[ks]-prev[ks])/prev[ks]:null,pt=p==null?'':Math.abs(p)<5?T('no real change','gần như không đổi'):`${p>0?'+':'−'}${fmt(Math.abs(Math.round(p)))}%`,day=((D.cap||{}).split||'').slice(0,10);
    return T(`Scope changed${day?` on ${day}`:''}${OVPR?` (${OVPR})`:''}: PR work moved to k3-multiprocess-smoke, which this number does not count (${big(cur.smokeH)} GPU-h in the window). With smoke: ${big(cur[ks])}${ovU(k)}${p==null?'':`, ${pt} against ${big(prev[ks])} before`}.`,
      `Phạm vi đã đổi${day?` từ ${day}`:''}${OVPR?` (${OVPR})`:''}: việc của PR chuyển sang k3-multiprocess-smoke, phần mà con số này không tính (${big(cur.smokeH)} giờ GPU trong khung). Tính cả smoke: ${big(cur[ks])}${ovU(k)}${p==null?'':`, ${pt} so với ${big(prev[ks])} trước đó`}.`);}
  function ovRow(k,cur,prev){const M_=OVM[k],sc=ovScope(k,cur,prev),v=cur[k];let d=ovDelta(k,cur,prev);
    if(d&&sc)d=Object.assign({},d,{cls:'ctx',word:T('scope changed','phạm vi đã đổi')});
    return el('div',{class:'r11-m','data-ov':k},el('div',{class:'ml'},L(M_.l)),
      el('div',{class:'mv'},ovF(k,v),v==null?null:el('span',{class:'unit'},ovU(k)),M_.tag&&v!=null?el('span',{class:'unit q'},' ('+L(M_.tag)+')'):null),ovMeter(k,v),
      el('div',{class:'md'},d?[ovChip(d),T(` · was ${ovF(k,prev[k])}${ovU(k)}`,` · trước là ${ovF(k,prev[k])}${ovU(k)}`)]:
        el('span',{},v==null?T('no data in this window','khung này không có dữ liệu'):!prev?T('no earlier days to compare with','không có ngày trước đó để so'):T('not enough earlier data to compare','chưa đủ dữ liệu trước đó để so'))),
      M_.x&&v!=null?el('div',{class:'mx'},M_.x(cur)):null,sc?el('div',{class:'mx','data-ov-scope':k},sc):null);}
  const ovPrev=()=>{const days=RG.b-RG.a+1,pa=Math.max(0,RG.a-days);return RG.a-pa>=7?ovM(pa,RG.a-1):null;};
  const ovScore=(PIL,cur,prev,id)=>el('div',{class:'r11-sc','data-ov':id},PIL.map(([t,ks])=>el('div',{class:'r11-pil'},el('h4',{class:'label-caps'},t),ks.map(k=>ovRow(k,cur,prev)))));
  const ovCapTxt=prev=>prev?T(`Each number is for the window above (${X.W}). The change is against the ${prev.days} days before it (${dstr(prev.a)} → ${dstr(prev.b)}); under 5% (1 point for a share) reads as no change. `,`Mỗi con số là của khung thời gian ở trên (${X.W}). Mức thay đổi so với ${prev.days} ngày trước đó (${dstr(prev.a)} → ${dstr(prev.b)}); dưới 5% (1 điểm với tỉ lệ) coi như không đổi. `):
    T(`Each number is for the window above (${X.W}). There are no earlier days in the data to compare with. `,`Mỗi con số là của khung thời gian ở trên (${X.W}). Dữ liệu không có ngày trước đó để so. `);
  const ovDefs=keys=>el('details',{class:'r11-tv r11-defs'},el('summary',{},T(`What each number means, and what published practice says (${keys.length})`,`Ý nghĩa từng con số, và thực hành đã công bố nói gì (${keys.length})`)),
    table([[T('Number','Con số')],[T('How it is counted','Cách tính')],[T('Better when','Tốt hơn khi')],[T('How to read it (published practice)','Cách đọc (thực hành đã công bố)')]],
      keys.map(k=>el('tr',{},el('td',{},el('b',{},L(OVM[k].l))),el('td',{},L(OVM[k].d)),el('td',{},OVM[k].dir<0?T('lower','thấp hơn'):OVM[k].dir>0?T('higher','cao hơn'):T('context, not judged','để đối chiếu, không đánh giá')),el('td',{},L(OVM[k].r))))),
    src('Sources of the practice: DORA (continuous integration, lead time), CircleCI (success rate, duration), Buildkite cluster insights (queue wait, agent utilisation), GitHub Actions metrics, PyTorch CI HUD metrics and blocking-job policy, FinOps Foundation (unit cost, GPU utilisation), the USE method. Their thresholds are reference points, not targets this project has agreed.',
      'Nguồn của các thực hành: DORA (continuous integration, lead time), CircleCI (tỉ lệ thành công, thời lượng), Buildkite cluster insights (chờ queue, mức dùng agent), GitHub Actions metrics, PyTorch CI HUD và chính sách job bắt buộc, FinOps Foundation (chi phí đơn vị, mức dùng GPU), phương pháp USE. Các ngưỡng đó là mốc tham khảo, không phải mục tiêu dự án đã thống nhất.'));
  const ovList=(items,id)=>{const ST={crit:['✖','Critical','Nghiêm trọng'],fix:['▲','Look at','Cần xem'],watch:['●','Note','Lưu ý'],ok:['✓','Good','Tốt']};
    return el('ul',{class:'cap-acts r11-ins','data-ov':id},items.map(([st,find,act])=>el('li',{class:'cap-'+st},el('span',{class:'cap-chip'},el('span',{'aria-hidden':'true'},ST[st][0]),' ',T(ST[st][1],ST[st][2])),el('span',{class:'cap-find'},find),act?el('span',{class:'cap-do'},act):null)));};
  // what stands out: rule-based, each line = status + the number + where to look. Never more than six.
  function ovInsights(cur,prev){const out=[],C=D.cap,sh=n=>String(n).replace(/^.*-(\d+)$/,'-$1'),f=(k,m)=>`${ovF(k,m[k])}${ovU(k)}`;
    capActs().forEach(a=>{if(a[0]!=='ok')out.push([a[0],a[1],[el('b',{},T('Do: ','Làm: ')),a[2],' ',jump('r1130','baseline','capacity',T('GPU queue and capacity ↓','Hàng đợi GPU và năng lực ↓'))]]);});
    const NV=X.retry.never;if(NV&&NV.chains&&NV.top&&NV.top[0]){const t=NV.top[0];
      out.push(['fix',T(`${big(NV.gpu_h)} GPU-h went to ${fmt(NV.chains)} work items that were retried and never passed; the largest is ${t.workload} (${fmt(t.gpu_h)} GPU-h, ${t.prs} PRs).`,`${big(NV.gpu_h)} giờ GPU rơi vào ${fmt(NV.chains)} việc được chạy lại mà không lần nào đạt; lớn nhất là ${t.workload} (${fmt(t.gpu_h)} giờ GPU, ${t.prs} PR).`),
        jump('r1130','baseline','waste',T('Waste: work that ran again ↓','Lãng phí: việc phải chạy lại ↓'))]);}
    {const rows=X.prs.filter(r=>r[9]>0).sort((a,b)=>b[9]-a[9]),tot=rows.reduce((t,r)=>t+r[9],0),k=Math.min(10,rows.length),top=rows.slice(0,k).reduce((t,r)=>t+r[9],0);
      if(rows.length>=30&&tot)out.push(['watch',T(`${k} PRs used ${Math.round(100*top/tot)}% of the GPU hours (${fmt(rows.length)} PRs ran GPU CI): the median PR is cheap, a few are not.`,`${k} PR dùng ${Math.round(100*top/tot)}% giờ GPU (${fmt(rows.length)} PR có chạy CI GPU): PR trung vị thì rẻ, một số ít thì không.`),
        jump('r1130','baseline','perPr',T('Costliest PRs ↓','PR tốn CI nhất ↓'))]);}
    {const w=X.cpu.workflows.slice(0,2);if(w.length===2&&w[0].share+w[1].share>=40)
      out.push(['watch',T(`Two workflows use ${Math.round(w[0].share+w[1].share)}% of the CPU hours: ${w[0].name} (${w[0].share}%) and ${w[1].name} (${w[1].share}%).`,`Hai workflow dùng ${Math.round(w[0].share+w[1].share)}% giờ CPU: ${w[0].name} (${w[0].share}%) và ${w[1].name} (${w[1].share}%).`),
        el('a',{href:'#r1130/cpu',class:'ux-ev',onclick:e=>{e.preventDefault();HW='cpu';applyHW();const x=document.getElementById('breakdown');if(x)x.scrollIntoView({block:'start'});}},T('CPU breakdown ↓','Chi tiết CPU ↓'))]);}
    if(cur.util!=null&&cur.q90!=null&&cur.util<50&&cur.q90>=30)out.push(['fix',T(`GPU jobs wait ${f('q90',cur)} (p90) while only ${f('util',cur)} of the rented GPU hours are used: the wait is not a shortage of GPU hours.`,`Job GPU chờ ${f('q90',cur)} (p90) trong khi chỉ ${f('util',cur)} số giờ GPU đã thuê được dùng: chờ không phải vì thiếu giờ GPU.`),
      [el('b',{},T('Do: ','Làm: ')),T('before renting more GPUs, check how jobs reach the nodes: on each node, kubectl get pods (Pending), and whether Buildkite jobs sit in state reserved for the node that has no GPU. ','trước khi thuê thêm GPU, kiểm tra cách job tới được node: trên từng node, kubectl get pods (Pending), và xem job Buildkite có nằm ở trạng thái reserved cho node không có GPU hay không. '),jump('r1130','baseline','capacity',T('GPU queue and capacity ↓','Hàng đợi GPU và năng lực ↓'))]]);
    const rank={crit:0,fix:1,watch:2,ok:3};
    return out.map((x,i)=>[x,i]).sort((a,b)=>rank[a[0][0]]-rank[b[0][0]]||a[1]-b[1]).map(x=>x[0]).slice(0,7);}
  // one small chart per metric: 7-day rolling value, the change date, and the level before and after it (all on one zero-based axis)
  function ovTrend(k){const B=null,A=null;const M_=OVM[k],form=M_.form||'line',W_=320,H=132,ml=34,mr=8,mt=10,mb=20,iw=W_-ml-mr,ih=H-mt-mb,n=NL+1,i0=6,s0=form==='cols'?0:i0,pad=form==='cols'?3:0,roll=[],lo=[];
    if(form==='cols')for(let i=0;i<n;i++){const m=ovM(i,i);roll.push(m&&m[k]!=null?m[k]:null);}
    else for(let i=i0;i<n;i++){const m=ovM(i-6,i),ok_=ovOK(k,m);roll.push(ok_?m[k]:null);lo.push(ok_&&form==='band'?m.q50:null);}
    const ok=roll.filter(v=>v!=null),bv=ovOK(k,B)?B[k]:null,av=ovOK(k,A)?A[k]:null,mx=Math.min(M_.pt?100:Infinity,niceMax(Math.max(0.1,...ok,bv||0,av||0)*(M_.pt?1:1.05))),x=i=>ml+pad+(iw-2*pad)*(i-s0)/Math.max(1,n-1-s0),y=v=>mt+ih-ih*Math.min(v,mx)/mx;
    const runs=a=>{const o=[];let st=-1;a.forEach((v,j)=>{if(v!=null&&st<0)st=j;if((v==null||j===a.length-1)&&st>=0){o.push([st,v==null?j-1:j]);st=-1;}});return o;},pts=(a,j0,j1,rev)=>{const p=[];for(let j=j0;j<=j1;j++)p.push(`${x(j+s0).toFixed(1)},${y(a[j]).toFixed(1)}`);return rev?p.reverse():p;};
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg r11-tr',role:'img','aria-label':form==='cols'?T(`${L(M_.l)}: one column a day, ${dstr(0)} to ${dstr(n-1)}`,`${L(M_.l)}: mỗi ngày một cột, ${dstr(0)} tới ${dstr(n-1)}`):T(`${L(M_.l)}: 7-day rolling value, ${dstr(i0)} to ${dstr(n-1)}`,`${L(M_.l)}: giá trị trượt 7 ngày, ${dstr(i0)} tới ${dstr(n-1)}`)});
    [0,1].forEach(f_=>{const v=mx*f_,yy=y(v);svg.append(sv('line',{x1:ml,x2:W_-mr,y1:yy,y2:yy,class:'r11-grid'}));const t=sv('text',{x:ml-6,y:yy+4,class:'r11-ax','text-anchor':'end'});t.textContent=fmt(v);svg.append(t);});
    if(form==='cols'){const bw=Math.max(2,Math.min(6,(iw-2*pad)/n-2));roll.forEach((v,j)=>{if(v>0)svg.append(sv('rect',{x:x(j)-bw/2,y:y(v),width:bw,height:mt+ih-y(v),rx:Math.min(1.5,bw/2),fill:'var(--series-1)'}));});}
    if(form==='area')runs(roll).forEach(([a,b])=>svg.append(sv('path',{d:`M${x(a+s0).toFixed(1)},${y(0)}L${pts(roll,a,b).join('L')}L${x(b+s0).toFixed(1)},${y(0)}Z`,class:'r11-area'})));
    if(form==='band'){runs(lo).forEach(([a,b])=>{svg.append(sv('path',{d:`M${pts(roll,a,b).join('L')}L${pts(lo,a,b,true).join('L')}Z`,class:'r11-area'}));
      svg.append(sv('path',{d:'M'+pts(lo,a,b).join('L'),fill:'none',stroke:'var(--series-1)','stroke-width':1,'stroke-linejoin':'round'}));});}
    if(M_.pt&&M_.ref&&M_.ref[0]<mx){const yr=y(M_.ref[0]);svg.append(sv('line',{x1:ml,x2:W_-mr,y1:yr,y2:yr,class:'r11-rule'}));const t=sv('text',{x:ml+3,y:yr+11,class:'r11-reft'});t.textContent=T(`${M_.ref[0]}% reference`,`mốc ${M_.ref[0]}%`);svg.append(t);}
    OVDG.forEach(([a,b])=>{const xa=x(Math.max(s0,a)),xb=x(Math.min(n-1,b));if(xb>xa)svg.append(sv('rect',{x:xa,y:mt,width:xb-xa,height:ih,class:'r11-deg'}));});
    if(OVSP!=null){const xs=x(OVSP);svg.append(sv('line',{x1:xs,x2:xs,y1:mt-4,y2:mt+ih,class:'r11-rule'}));const t=sv('text',{x:xs,y:H-5,class:'r11-ax','text-anchor':'middle'});t.textContent=dstr(OVSP).slice(5);svg.append(t);
      if(bv!=null)svg.append(sv('line',{x1:x(s0),x2:x(OVSP-1),y1:y(bv),y2:y(bv),class:'r11-lvl b'}));
      if(av!=null)svg.append(sv('line',{x1:x(OVSP+1),x2:x(n-1),y1:y(av),y2:y(av),class:'r11-lvl a'}));}
    [[s0,'start'],[n-1,'end']].forEach(([i,anc])=>{const t=sv('text',{x:x(i),y:H-5,class:'r11-ax','text-anchor':anc});t.textContent=dstr(i).slice(5);svg.append(t);});
    if(form!=='cols')runs(roll).forEach(([a,b])=>svg.append(sv('path',{d:'M'+pts(roll,a,b).join('L'),fill:'none',stroke:'var(--series-1)','stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'})));
    const dot=sv('circle',{r:4,fill:'var(--series-1)',stroke:'var(--surface-1)','stroke-width':2,style:'display:none'});svg.append(dot);
    ovTipAt(svg,roll.map((v,j)=>v==null?null:x(j+s0)),(e,j)=>{if(j<0||roll[j]==null){dot.style.display='none';return;}dot.style.display='';dot.setAttribute('cx',x(j+s0));dot.setAttribute('cy',y(roll[j]));
      showTip(e,[[`${ovF(k,roll[j])}${ovU(k)}`,form==='cols'?T('that day','ngày đó'):form==='band'?T('p90, 7 days to this day','p90, 7 ngày tính tới ngày này'):T('7 days to this day','7 ngày tính tới ngày này'),'var(--series-1)']].concat(form==='band'&&lo[j]!=null?[[`${h1(lo[j])}${ovU(k)}`,T('median','trung vị')]]:[]),form==='cols'?dstr(j):`${dstr(j+i0-6)} → ${dstr(j+i0)}`);});
    const last=ok.length?ok[ok.length-1]:null;
    return el('div',{class:'r11-tc','data-ovt':k},el('div',{class:'r11-tcl'},L(M_.l),form==='band'?T(' (median to p90)',' (trung vị tới p90)'):form==='cols'?T(' (each day)',' (từng ngày)'):M_.tag?` (${L(M_.tag)})`:''),
      el('div',{class:'r11-tcv'},last==null?el('span',{class:'was'},T('no data','không có dữ liệu')):[el('span',{class:'was'},form==='cols'?T('latest 7 days, a day ','7 ngày gần nhất, mỗi ngày '):form==='band'?T('latest 7 days, p90 ','7 ngày gần nhất, p90 '):T('latest 7 days ','7 ngày gần nhất ')),el('b',{},ovF(k,form==='cols'?(ovM(n-7,n-1)||{})[k]:last)),el('span',{class:'unit'},ovU(k))]),svg);}
  function ovRender(s){const cur=ovM(RG.a,RG.b),prev=ovPrev();
    const PIL=[[T('Cost','Chi phí'),['gpuDay','gpuPr','cpuDay']],[T('Reliability','Độ tin cậy'),['passG','passC']],[T('Waste','Lãng phí'),['wasteG','rerunC']],[T('Capacity','Năng lực'),['util','q90']]];
    s.append(el('h3',{class:'r11-h',id:'health'},T('What CI consumes, at a glance','CI tiêu thụ gì, trong một màn hình')),
      el('p',{class:'meta r11-cap'},ovCapTxt(prev),T('Bar = the share on a 0–100% scale; a tick on it = a published reference (first-try pass 90%, cluster use 70–95%), not a target this project has agreed. ','Thanh = tỉ lệ trên thang 0–100%; vạch trên thanh = mốc tham khảo đã công bố (đạt lần đầu 90%, mức dùng cụm 70–95%), không phải mục tiêu dự án đã thống nhất. '),
        jump('r1130','flow',null,T('How long a PR waits: Speed →','PR phải chờ bao lâu: Tốc độ →')),' · ',jump('obs','impact','ciTrend',T('Over time, and whether the CI change worked: CI optimization →','Theo thời gian, và thay đổi CI có hiệu quả không: Tối ưu CI →'))),
      ovScore(PIL,cur,prev,'scorecard'),ovDefs([].concat(...PIL.map(p=>p[1]))));
    const ins=ovInsights(cur,prev);
    if(ins.length)s.append(el('h3',{class:'r11-h'},T('What stands out, and what to do','Điểm đáng chú ý, và việc cần làm')),ovList(ins,'insights'));}

  // ================= CI optimization › over time: the run charts behind the before / after numbers of that tab
  function rTrendTab(){const s=sec('trend');if(!s)return;const anchor=document.getElementById('imGpu');if(anchor&&s.previousElementSibling!==anchor)anchor.after(s);
    const all=`${F.d0} → ${dstr(NL)}`,TK=['gpuDay','gpuPr','cpuPr','q90','ttg','passG','wasteG','prsDay'];let IM=null;try{IM=JSON.parse(document.getElementById('impactData').textContent);}catch(_){}
    if((!IM||!anchor)&&document.readyState==='loading'&&!rTrendTab.w){rTrendTab.w=1;document.addEventListener('DOMContentLoaded',()=>{try{rTrendTab();}catch(_){}} ,{once:true});}
    const v1=IM&&(IM.versions||[]).slice(-1)[0],ex=v1&&(IM.excluded||{})[v1.id],cal=v1?(Date.parse(v1.until)-Date.parse(v1.since))/864e5:null;
    s.replaceChildren(...[head(0,'Over time: the same numbers, day by day','Theo thời gian: cũng các con số đó, theo từng ngày'),
      el('p',{class:'meta r11-cap'},T(`All the data (${all}). A line point is the 7 days to that day, so every point has each weekday once. `,`Toàn bộ dữ liệu (${all}). Mỗi điểm trên đường là 7 ngày tính tới ngày đó, nên điểm nào cũng có đủ các thứ trong tuần. `),
        OVSP!=null?T(`Dashed line = the CI change ${OVPR} merged on ${dstr(OVSP)}. `,`Vạch đứt = thay đổi CI ${OVPR} merge ngày ${dstr(OVSP)}. `):'',
        OVDG.length?T('Grey band = degraded hours (a GPU node down, runaway jobs). ','Dải xám = các giờ suy giảm (một node GPU ngừng, job chạy quá lâu). '):'',
        T('These charts count every day and PR builds only; the before → after numbers above leave the degraded hours out and add post-merge builds, so read the direction here and the size there.','Các biểu đồ này tính mọi ngày và chỉ build của PR; các số trước → sau ở trên bỏ các giờ suy giảm và tính thêm build sau merge, nên ở đây đọc chiều hướng, ở trên đọc độ lớn.')),
      ex&&cal?ovList([[ex.days>=1?'watch':'ok',T(`The proof clock counts healthy days only: ${h1(cal)} calendar days since the change took effect, ${h1(ex.days)} of them degraded and left out, ${h1(v1.days)} counted towards the ${IM.min_days} needed.`,`Đồng hồ chứng minh chỉ đếm ngày bình thường: ${h1(cal)} ngày lịch từ khi thay đổi có hiệu lực, trong đó ${h1(ex.days)} ngày suy giảm bị loại, còn ${h1(v1.days)} ngày được tính trên ${IM.min_days} ngày cần có.`),
        ex.days>=1?[el('b',{},T('Do: ','Làm: ')),T('bring the GPU node back; until then the proof date keeps moving out. ','khôi phục node GPU; chừng nào chưa xong thì ngày có bằng chứng còn lùi tiếp. '),jump('r1130','baseline','capacity',T('Usage › GPU queue and capacity →','Tiêu thụ › Hàng đợi GPU và năng lực →'))]:null]],'clock'):null,
      el('p',{class:'meta r11-cap'},T('Chart form follows the number: a line for a cost or a time, a band from the median up to p90 for the queue wait, a filled area for a share, one column a day for PR traffic. The thin line at 90% is a published reference, not an agreed target.','Dạng biểu đồ theo đúng loại con số: đường cho chi phí hoặc thời gian, dải từ trung vị lên p90 cho thời gian chờ queue, vùng tô cho tỉ lệ, mỗi ngày một cột cho lượng PR. Đường mảnh ở 90% là mốc tham khảo đã công bố, không phải mục tiêu đã thống nhất.')),
      legend([[T('7-day rolling value','giá trị trượt 7 ngày'),'var(--series-1)']].concat(OVDG.length?[[T('degraded hours','giờ suy giảm'),'var(--text-muted)']]:[])),
      el('div',{class:'r11-tg','data-ov':'trend'},TK.map(k=>ovTrend(k))),
      el('div',{class:'dk-scroll'},tableView([[T('7 days to','7 ngày tính tới')]].concat(TK.map(k=>[L(OVM[k].l)+ovU(k),'r'])),(()=>{const o=[];for(let e=NL;e-6>=0;e-=7){const m=ovM(e-6,e);o.unshift([dstr(e)].concat(TK.map(k=>ovOK(k,m)?ovF(k,m[k]):'—')));}return o;})()))].filter(Boolean));}

  // ================= GPU · CPU usage (v2, REDESIGN_SPEC.md 5.4): page head + one controls bar + one KPI strip per hardware
  function rBaseline(){const s=sec('baseline');if(!s)return;const G=X.gpu,C=X.cpu,MP=G.pipes['k3-multiprocess-test'],U=G.pipes['k3-unit-tests'];
    s.classList.add('r11-bare');
    const end=X.W.split(' → ')[1]||'',B=(window.RDBACKLOG||{}).top;
    // headline first: both totals in hours, one window (the controls bar below changes it)
    s.replaceChildren(pageHead(T('Usage','Tiêu thụ'),null,null),
      srcLine(T(`Buildkite + GitHub Actions · ${X.W} (UTC) · GPU: k3-multiprocess-test and k3-unit-tests only · CPU-h = hours of GitHub Actions jobs, one runner each (not core-hours) · `,
        `Buildkite + GitHub Actions · ${X.W} (UTC) · GPU: chỉ k3-multiprocess-test và k3-unit-tests · giờ CPU = số giờ job GitHub Actions, mỗi job một runner (không phải giờ-core) · `),jump('r1130','method','dataLimits',T('data limits →','giới hạn dữ liệu →'))),
      // round 5 D8 / D11: "CI cost" here is machine hours; no price exists in the data, so none is shown. The fixed-rent fact is said where it is seen.
      (()=>{const m=ovM(RG.a,RG.b)||{},u=m.util;return el('p',{class:'meta r11-cap','data-ov':'unit-note'},el('b',{},T('Unit: ','Đơn vị: ')),
        T(`machine hours, not money. No price is recorded for the GPU nodes or the GitHub runners, so this group shows no currency. `,`giờ máy, không phải tiền. Không có giá nào được ghi cho các node GPU hay runner GitHub, nên nhóm này không hiện số tiền. `),
        OVCAP?T(`The GPU nodes are a fixed rent: ${fmt(OVCAP)} GPU-h a day${u!=null?`, ${ovF('util',u)}% used in this window (${fmt(m.utilDays)} days with node data)`:''}. A freed GPU-hour shortens the queue; it saves money only if a node is returned.`,
          `Các node GPU là tiền thuê cố định: ${fmt(OVCAP)} giờ GPU mỗi ngày${u!=null?`, dùng ${ovF('util',u)}% trong khung này (${fmt(m.utilDays)} ngày có dữ liệu node)`:''}. Một giờ GPU được giải phóng chỉ rút ngắn hàng đợi; chỉ tiết kiệm tiền khi trả bớt node.`):'');})(),
      nextLine(B?T(`largest lever: ${B.title[0]}, about ${B.h} ${B.unit[0]} a day${B.stat||''} (estimate). `,`đòn bẩy lớn nhất: ${B.title[1]}, khoảng ${B.h} ${B.unit[1]} mỗi ngày${B.stat||''} (ước tính). `):T('pick the change that frees the most hours. ','chọn thay đổi giải phóng nhiều giờ nhất. '),
        B&&B.owner?T(`Owner: ${B.owner}. `,`Phụ trách: ${B.owner}. `):null,jump('obs','impact','proposals',T('CI optimization › Proposals →','Tối ưu CI › Đề xuất →'))));
    s.append(rangeBar(false));
    try{ovRender(s);}catch(e){console.error('r1130 overview',e);}
    // the breakdown: one hardware side at a time (the scorecard above always shows both)
    {const hwb=(k,lab)=>el('button',{type:'button','aria-pressed':String(HW===k),'data-k':'hw'+k,onclick:()=>{HW=k;applyHW();}},lab);
      s.append(el('div',{class:'r11-bk',id:'breakdown'},el('h3',{class:'r11-h'},T('Breakdown: where the hours go','Chi tiết: giờ máy đi đâu')),
        el('span',{class:'rd-seg r11-hw',role:'group','aria-label':T('Hardware','Phần cứng')},hwb('gpu','GPU · Buildkite'),hwb('cpu','CPU · GitHub Actions')),
        el('span',{class:'meta'},T('same window as above','cùng khung thời gian ở trên'))));}
    const P=[MP,U],row=(lab,fn)=>el('tr',{},el('td',{class:'wide'},lab),...P.map(p=>el('td',{class:'num','data-l':L(p.name)},fn(p))));
    const pr=o=>o&&o.p50!=null?`${fmt(o.p50)} · p90 ${fmt(o.p90)}`:'—';
    const body=el('div',{class:'r11-gpu'},el('h3',{class:'r11-sr'},T('GPU usage · Buildkite','Mức dùng GPU · Buildkite')),
      panel(T('PR GPU hours per day','giờ GPU của PR theo ngày'),T(`first try and retried attempts, UTC days · not in the columns: ${big(G.cancel_gpu_h)} GPU-h of cancelled jobs (new push or fast-fail)`,`lần chạy đầu và lần chạy lại, theo ngày UTC · không nằm trong cột: ${big(G.cancel_gpu_h)} giờ GPU của job bị huỷ (push mới hoặc fast-fail)`),null,
        dailyChart(G.series,UG(),T('first try','lần chạy đầu'),T('retried attempts','lần chạy lại'))),
      el('div',{class:'rd-panel'},el('div',{class:'hd'},el('h3',{},T('Per pipeline','Theo pipeline')),
          el('span',{class:'meta'},T(`PR builds of the two required GPU checks: ${fmt(MP.builds)} MP and ${fmt(U.builds)} unit-test builds`,`Build PR của hai check GPU bắt buộc: ${fmt(MP.builds)} build MP và ${fmt(U.builds)} build unit test`))),
        el('div',{class:'bd tbl'},(t=>(t.classList.add('rd-list','r11-pp'),t))(rdTable([[T('Per pipeline (median · p90)','Theo pipeline (trung vị · p90)')],...P.map(p=>[L(p.name),'r'])],[
          row(T('GPU hours','giờ GPU'),p=>`${big(p.gpu_h)} (${big(p.gpu_h_day)} ${T('a day','mỗi ngày')})`),
          row(T('PR builds','Build PR'),p=>fmt(p.builds)),
          row(T('Builds per PR','Số build mỗi PR'),p=>pr(p.builds_pr)),
          row(T('Job run, min','Job chạy, phút'),p=>pr(p.job_exec)),
          row(T('First-try job failure rate','Tỉ lệ job lỗi lần đầu'),p=>p.first_fail_pct==null?'—':p.first_fail_pct+'%')])))),
      panel(T('GPU cost of one PR until it merges','Chi phí GPU của một PR tới khi merge'),T('run time; the wait for an agent is on Speed','thời gian chạy; thời gian chờ agent nằm ở Tốc độ'),null,
        costChart(G.views,UG(),T('GPU hours per PR, run time','giờ GPU mỗi PR, thời gian chạy'),['Run time','Thời gian chạy'],null)));
    s.append(body);applyHW();}

  // ================= CPU usage: shown under the same controls bar when the switch is on CPU
  function rCpu(){const s=sec('cpu');if(!s)return;const C=X.cpu;
    s.classList.add('r11-bare');
    const WF=C.workflows.slice(0,10),HQ=!!C.queue_all,qd=w=>HQ&&w.queue?w.queue:w.delay,d1=x=>fmt(Math.round(10*x/Math.max(1,X.days))/10);
    s.replaceChildren(el('h2',{class:'r11-sr'},T('CPU usage · GitHub Actions','Mức dùng CPU · GitHub Actions')),
      panel(T('CPU hours per day','giờ CPU theo ngày'),T(`${fmt(C.jobs)} job attempts in ${fmt(C.runs)} runs on PR commits (one job = one runner); skipped jobs left out`,`${fmt(C.jobs)} lần chạy job trong ${fmt(C.runs)} run trên commit của PR (một job = một runner); bỏ job bị skip`),null,
        dailyChart(C.series,UC(),T('first attempt','lần chạy đầu'),T('re-run attempts','lần chạy lại'))),
      panel(T('CPU hours by workflow','giờ CPU theo workflow'),T('top 10 · total, per day, share','10 đầu · tổng, mỗi ngày, tỉ lệ'),null,
        rankBars(WF,{val:w=>w.job_h,lab:w=>w.name,col:()=>C1,fmtv:w=>`${big(w.job_h)} h · ${w.share}%`,detail:w=>T(`${d1(w.job_h)} CPU-h a day · median run ${h1(w.exec.p50)} min`,`${d1(w.job_h)} giờ CPU mỗi ngày · trung vị chạy ${h1(w.exec.p50)} phút`)}),
        tableView([['Workflow'],[UC(),'r'],[T('CPU-h a day','giờ CPU mỗi ngày'),'r'],['%','r'],[T('Runs','Run'),'r'],[T('Jobs','Job'),'r'],[T('Run time, min (median · p90)','Chạy, phút (trung vị · p90)'),'r'],[T('Re-run jobs','Job chạy lại'),'r']],
          C.workflows.map(w=>[w.name,big(w.job_h),d1(w.job_h),w.share+'%',fmt(w.runs),fmt(w.jobs),`${h1(w.exec.p50)} · p90 ${h1(w.exec.p90)}`,w.rerun]))),
      panel(T('CPU cost of one PR until it merges','Chi phí CPU của một PR tới khi merge'),T('run time; the wait for a runner is on Speed','thời gian chạy; thời gian chờ runner nằm ở Tốc độ'),null,
        costChart(C.views,UC(),T('CPU hours per PR, run time (GitHub Actions jobs on the PR commits)','giờ CPU mỗi PR, thời gian chạy (job GitHub Actions trên commit của PR)'),['Run time','Thời gian chạy'],null),
        el('details',{class:'rd-fold r11-more'},el('summary',{},T('Runs and pushes per PR','Số run và push mỗi PR')),el('div',{class:'rd-kpis'},
          kp50(C.runs_pr,'',T('Workflow runs per PR','Workflow run mỗi PR'),'m'),
          kp50(C.pushes_pr,'',T('Pushes per PR','Push mỗi PR'),'m'),
          kp50(C.exec_cq,T('min','phút'),T('Code quality: run','Code quality: chạy'),'m')))),
      defs());
    applyHW();}

  // ================= 3 · Time to green + merges
  function rGreen(){const s=sec('green');if(!s)return;s.classList.add('r11-bare');
    const cur=ovM(RG.a,RG.b),prev=ovPrev(),XG=X.gpu,XC=X.cpu,hh=T('h','giờ'),C=D.cap;
    const PIL=[[T('How long a PR waits','PR phải chờ bao lâu'),['ttg','o2m']],[T('What it waits for: a person or a machine','Chờ cái gì: người hay máy'),['labShare','ttgNL']],[T('Flow and control','Dòng chảy và kiểm soát'),['mergeDay','ngN']]];
    s.replaceChildren(pageHead(T('Speed','Tốc độ'),null,null),
      srcLine(T(`Buildkite + GitHub Actions · ${X.W} (UTC) · ${fmt(cur.rows.length)} PRs merged into dev in the window · last push → green = last push of the PR → all 4 required checks green on that commit (DCO, Check code quality, k3-unit-tests, k3-multiprocess-test).`,
        `Buildkite + GitHub Actions · ${X.W} (UTC) · ${fmt(cur.rows.length)} PR merge vào dev trong khung · push cuối → xanh = lần push cuối của PR → cả 4 check bắt buộc xanh trên commit đó (DCO, Check code quality, k3-unit-tests, k3-multiprocess-test).`)),
      rangeBar(false),
      el('h3',{class:'r11-h'},T('How long a change waits for CI, at a glance','Một thay đổi phải chờ CI bao lâu, trong một màn hình')),
      el('p',{class:'meta r11-cap'},ovCapTxt(prev),jump('r1130','baseline',null,T('What CI consumes: Usage →','CI tiêu thụ gì: Tiêu thụ →')),' · ',jump('obs','impact','ciTrend',T('Over time, and whether the CI change worked: CI optimization →','Theo thời gian, và thay đổi CI có hiệu quả không: Tối ưu CI →'))),
      ovScore(PIL,cur,prev,'speed'),ovDefs([].concat(...PIL.map(p=>p[1]))));
    // what stands out on speed: the bottleneck, the control gap, the capacity cause (one line, the detail is on Usage)
    const ins=[];
    if((C&&(C.silent_now||[]).length)&&cur.q90!=null){const tot=(C.nodes||[]).length*C.node_gpus,left=tot-C.silent_now.length*C.node_gpus;
      ins.push(['crit',T(`A GPU job waits ${h1(cur.q90)} min (p90) for an agent, and the cluster runs on ${left} of ${tot} GPUs.`,`Một job GPU chờ agent ${h1(cur.q90)} phút (p90), và cụm chỉ còn ${left}/${tot} GPU.`),jump('r1130','baseline','capacity',T('What to do: Usage › GPU queue and capacity →','Việc cần làm: Tiêu thụ › Hàng đợi GPU và năng lực →'))]);}
    if(cur.labShare!=null&&cur.lw90!=null&&cur.ttgNL90!=null&&cur.labShare>=20&&cur.lw90>cur.ttgNL90)
      ins.push(['fix',T(`${Math.round(cur.labShare)}% of merged PRs waited for the full label after their last push: median ${h1(cur.lw50)} h, p90 ${h1(cur.lw90)} h. With the label already on, CI itself takes a median of ${h1(cur.ttgNL)} h (p90 ${h1(cur.ttgNL90)} h): the long wait is a person, not a machine.`,
          `${Math.round(cur.labShare)}% PR đã merge phải chờ nhãn full sau lần push cuối: trung vị ${h1(cur.lw50)} giờ, p90 ${h1(cur.lw90)} giờ. Khi nhãn đã có sẵn, riêng CI mất trung vị ${h1(cur.ttgNL)} giờ (p90 ${h1(cur.ttgNL90)} giờ): thứ phải chờ lâu là con người, không phải máy.`),
        [el('b',{},T('Do: ','Làm: ')),T('start the MP suite when the cheap checks are green, without a label. Owner: the maintainer who adds the label. Not in the proposals list yet.','chạy bộ MP ngay khi các check rẻ đã xanh, không cần nhãn. Phụ trách: maintainer gắn nhãn. Chưa có trong danh sách đề xuất.')]]);
    // round 5 D4: the required check k3-multiprocess-test can go green from a build that ran no test job. Say how many, and
    // give the times of the PRs whose MP suite really ran apart from the others (m[13]: 1 = a test job ran, 0 = none).
    const mpR=cur.green.filter(m=>m[13]===1),mpN=cur.green.filter(m=>m[13]===0),mpK=mpR.length+mpN.length,mdn=(a_,i,p)=>pctJ(a_.map(m=>m[i]).filter(v=>v!=null),p||.5);
    if(mpN.length&&mpK){const noL=a_=>a_.filter(m=>!((m[7]||0)>1/60)),rL=noL(mpR),nL=noL(mpN),sh=x=>Math.round(100*x/mpK),run=mdn(mpR,9);
      ins.splice(ins.length&&ins[0][0]==='crit'?1:0,0,['fix',T(`${fmt(mpN.length)} of ${fmt(mpK)} merged PRs (${sh(mpN.length)}%) got the required check k3-multiprocess-test green from a build that ran no test job. The MP suite really ran for ${fmt(mpR.length)} PRs (${sh(mpR.length)}%): build run time median ${run==null?'—':fmt(Math.round(run*600)/10)} min, last push → green median ${h1(mdn(mpR,2))} h (p90 ${h1(mdn(mpR,2,.9))} h). For the PRs with no test job it was ${h1(mdn(mpN,2))} h (p90 ${h1(mdn(mpN,2,.9))} h). The headline medians above mix the two groups`+
          (rL.length&&nL.length?`; with the full label already on, CI took a median of ${h1(mdn(rL,2))} h when the suite ran (${fmt(rL.length)} PRs) and ${h1(mdn(nL,2))} h when it did not (${fmt(nL.length)} PRs).`:'.'),
          `${fmt(mpN.length)} trên ${fmt(mpK)} PR đã merge (${sh(mpN.length)}%) có check bắt buộc k3-multiprocess-test xanh từ một build không chạy job test nào. Bộ MP thật sự chạy ở ${fmt(mpR.length)} PR (${sh(mpR.length)}%): thời gian chạy build trung vị ${run==null?'—':fmt(Math.round(run*600)/10)} phút, push cuối → xanh trung vị ${h1(mdn(mpR,2))} giờ (p90 ${h1(mdn(mpR,2,.9))} giờ). Với các PR không có job test, con số này là ${h1(mdn(mpN,2))} giờ (p90 ${h1(mdn(mpN,2,.9))} giờ). Các trung vị ở trên gộp cả hai nhóm`+
          (rL.length&&nL.length?`; khi nhãn full đã có sẵn, CI mất trung vị ${h1(mdn(rL,2))} giờ nếu bộ MP có chạy (${fmt(rL.length)} PR) và ${h1(mdn(nL,2))} giờ nếu không chạy (${fmt(nL.length)} PR).`:'.')),
        [el('b',{},T('Do: ','Làm: ')),T('read the "suite ran" figures as the real CI time. Since #6731 the heavy tier is skipped on ordinary PRs by rule, but this page cannot tell whether every build without a test job was that rule: open a few of them in Buildkite. If it is not intended, it is a release-control gap, not a speed number.',
          'đọc các số "bộ MP có chạy" như thời gian CI thật. Từ #6731 tầng nặng được bỏ qua theo quy tắc trên PR thường, nhưng trang này không biết được mọi build không có job test có đúng là do quy tắc đó không: mở vài build như vậy trên Buildkite. Nếu không phải chủ đích thì đây là lỗ hổng kiểm soát release, không phải con số tốc độ.')]]);}
    if(cur.ng.length)ins.push(['fix',[T(`${fmt(cur.ng.length)} of ${fmt(cur.rows.length)} merged PRs went in without all four required checks green: `,`${fmt(cur.ng.length)} trên ${fmt(cur.rows.length)} PR đã merge khi chưa xanh đủ bốn check bắt buộc: `),
        ...Object.entries(F.meta).filter(([p,m])=>cur.ng.includes(m)).slice(0,8).flatMap(([p,m],i)=>[i?', ':'',link(`${GH}/pull/${p}`,'#'+p),` (${m[12]})`]),cur.ng.length>8?' …':'','.'],
        [el('b',{},T('Do: ','Làm: ')),T('confirm each one was a deliberate bypass; a required check should block the merge.','xác nhận từng PR là bỏ qua có chủ đích; check bắt buộc lẽ ra phải chặn merge.')]]);
    // round 5 D12: the GitHub runner wait per merged PR is named here, with the workflows whose jobs wait longest (cause not measured)
    {const cwS=((XC.wait_views||{}).merged||{}).stats,cq=XC.queue_cq,top=(XC.workflows||[]).filter(w=>w.queue&&w.queue.p90!=null&&w.queue.n>=30).sort((a,b)=>b.queue.p90-a.queue.p90).slice(0,3);
      if(cwS&&cwS.p50!=null&&cwS.p50>=1)ins.push(['fix',T(`A merged PR had jobs waiting for a GitHub runner for a median of ${fmt(cwS.p50)} h in total (p90 ${fmt(cwS.p90)} h)${cq&&cq.p50!=null?`, although one job waits a median of ${fmt(cq.p50)} min`:''}: the wait adds up over the many jobs and pushes of a PR.${top.length?` Jobs wait longest (p90) in: ${top.map(w=>`${w.name} ${fmt(w.queue.p90)} min`).join(', ')}.`:''} The cause (runner limit, approval for fork PRs, re-runs) is not measured here.`,
          `Một PR đã merge có job phải chờ runner GitHub tổng cộng trung vị ${fmt(cwS.p50)} giờ (p90 ${fmt(cwS.p90)} giờ)${cq&&cq.p50!=null?`, dù một job chỉ chờ trung vị ${fmt(cq.p50)} phút`:''}: thời gian chờ cộng dồn qua nhiều job và nhiều lần push của PR.${top.length?` Job chờ lâu nhất (p90) ở: ${top.map(w=>`${w.name} ${fmt(w.queue.p90)} phút`).join(', ')}.`:''} Nguyên nhân (giới hạn runner, duyệt cho PR từ fork, chạy lại) chưa được đo ở đây.`),
        [el('b',{},T('Do: ','Làm: ')),T('fewer CPU hours per PR shorten this queue: ','ít giờ CPU mỗi PR hơn thì hàng đợi này ngắn lại: '),jump('obs','impact','proposals',T('the CPU proposals →','các đề xuất CPU →'))]]);}
    if(ins.length)s.append(el('h3',{class:'r11-h'},T('What stands out, and what to do','Điểm đáng chú ý, và việc cần làm')),ovList(ins,'speed-insights'));
    // where the time goes: every step of last push -> green, for the PRs merged in the window
    // D15: every row says how many PRs it is over (the rows do not share one population)
    const st=(lab,i,rows,note)=>{const v=rows.map(m=>m[i]).filter(x=>x!=null);return {label:[`${lab[0]} · ${fmt(v.length)}`,`${lab[1]} · ${fmt(v.length)}`],note:note||null,p50:pctJ(v,.5),p90:pctJ(v,.9),n:v.length};};
    s.append(panel(T('Where the time goes, from the last push','Thời gian đi đâu, tính từ lần push cuối'),T(`median → p90, hours · ${fmt(cur.green.length)} merged PRs that went green · the number after each step = PRs in that row`,`trung vị → p90, giờ · ${fmt(cur.green.length)} PR đã merge có đủ xanh · số sau mỗi bước = số PR của dòng đó`),null,
      rangeBars([st(['CPU checks green','Check CPU xanh'],4,cur.green,['DCO + Check code quality','DCO + Check code quality']),st(['k3-unit-tests green','k3-unit-tests xanh'],5,cur.green),st(['k3-multiprocess-test green','k3-multiprocess-test xanh'],6,cur.green),
        st(["↳ wait for 'full' label","↳ chờ nhãn 'full'"],7,cur.lab,["Only PRs whose 'full' label came after the last push","Chỉ PR được gắn 'full' sau lần push cuối"]),st(['↳ MP build queued','↳ build MP chờ chạy'],8,cur.green,['MP build created → started','Build MP tạo → bắt đầu']),
        st(['↳ MP build running (suite ran)','↳ build MP chạy (bộ MP có chạy)'],9,mpK?mpR:cur.green,mpK?['MP build started → finished, only PRs whose MP build ran a test job','Build MP bắt đầu → xong, chỉ PR có build MP chạy job test']:['MP build started → finished','Build MP bắt đầu → xong']),st(['Green → merged','Xanh → merge'],10,cur.green,['All checks green → merge','Mọi check xanh → merge'])],hh)));
    // round 5 D16: the slowest merged PRs of the window, with links
    {const slow=Object.entries(F.meta).filter(([p,m])=>m[2]!=null&&cur.green.includes(m)).sort((x,y)=>y[1][2]-x[1][2]).slice(0,5);
      if(slow.length)s.append(el('p',{class:'meta r11-cap','data-ov':'slowest'},el('b',{},T('Slowest 5, last push → green: ','5 PR chậm nhất, push cuối → xanh: ')),
        ...slow.flatMap(([p,m],i)=>[i?' · ':'',link(`${GH}/pull/${p}`,'#'+p),` ${h1(m[2])} ${hh}`+(m[13]===0?T(' (no MP test job)',' (không có job test MP)'):'')])));}
    // queue wait: the one home of every queue number (GPU agents and GitHub runners), in the Usage window
    {const P=[XG.pipes['k3-multiprocess-test'],XG.pipes['k3-unit-tests']],pr=(o,u)=>o&&o.p50!=null?`${fmt(o.p50)} · p90 ${fmt(o.p90)} ${u}`:'—',mn=T('min','phút'),hh=T('h','giờ');
      const gw=((XG.wait_views||{}).merged||{}).stats,cw=((XC.wait_views||{}).merged||{}).stats,r=(a,b,c)=>el('tr',{},el('td',{class:'wide'},a,el('div',{class:'meta'},c)),el('td',{class:'num'},b));
      s.append(el('div',{class:'rd-panel r11-queue',id:'queue'},el('div',{class:'hd'},el('h3',{},T('Queue wait','Thời gian chờ queue')),el('span',{class:'meta'},T(`median · p90 · window ${X.W}`,`trung vị · p90 · khung ${X.W}`))),
        el('div',{class:'bd tbl'},rdTable([[T('Where the wait is, and what is measured','Chờ ở đâu, và đo cái gì')],[T('Wait','Chờ'),'r']],[
          ...P.map(p=>r(T(`GPU agent · ${L(p.name)}`,`Agent GPU · ${L(p.name)}`),pr(p.job_queue,mn),T('one job: ready to run → started','một job: sẵn sàng chạy → bắt đầu'))),
          r(T('GPU agent · per merged PR','Agent GPU · mỗi PR đã merge'),pr(gw,hh),T('all jobs of the PR until merge; overlapping waits count once','mọi job của PR tới khi merge; các khoảng chờ chồng nhau tính một lần')),
          XC.queue_cq?r(T('GitHub runner · Check code quality','Runner GitHub · Check code quality'),pr(XC.queue_cq,mn),T('one job: created → started','một job: tạo → bắt đầu')):null,
          cw?r(T('GitHub runner · per merged PR','Runner GitHub · mỗi PR đã merge'),pr(cw,hh),T('all jobs of the PR until merge; overlapping waits count once','mọi job của PR tới khi merge; các khoảng chờ chồng nhau tính một lần')):null].filter(Boolean))),
        el('div',{class:'bd'},el('p',{class:'meta'},T('k3-unit-tests also waits for a free GPU inside the job (up to 60 min); Buildkite counts that as run time, so its queue looks short.','k3-unit-tests còn chờ GPU trống ngay trong job (tối đa 60 phút); Buildkite tính phần đó là thời gian chạy, nên queue của nó trông ngắn.')),
          el('details',{class:'r11-tv'},el('summary',{},T('Queue per merged PR: distribution','Chờ queue mỗi PR đã merge: phân bố')),
            el('div',{class:'label-caps r11-sh'},T('GPU agent','Agent GPU')),costChart(XG.wait_views,hh,T('Hours per PR with a job waiting for an agent','Số giờ mỗi PR có job chờ agent'),['Queue time','Thời gian chờ queue'],null),
            XC.wait_views?el('div',{class:'label-caps r11-sh'},T('GitHub runner','Runner GitHub')):null,XC.wait_views?costChart(XC.wait_views,hh,T('Hours per PR with a job waiting for a runner','Số giờ mỗi PR có job chờ runner'),['Queue time','Thời gian chờ queue'],null):null))));}
    // throughput: merges per week from the same fresh data (weeks start on Monday, UTC), the window highlighted
    {const WK=[],t0=Date.parse(F.d0+'T00:00:00Z');let w=null;
      for(let i=0;i<F.n;i++){const d=new Date(t0+i*864e5),mon=(d.getUTCDay()+6)%7;if(!w||mon===0){w={k:dstr(i-mon<0?0:i-mon),a:i,b:i,n:0,v:[],partial:i-mon<0};WK.push(w);}w.b=i;w.n+=OVD[i].mg;OVD[i].mr.forEach(m=>{if(m[11]!=null)w.v.push(m[11]);});}
      if(w&&w.b-w.a<6&&!w.partial)w.partial=true;if(WK[0]&&WK[0].b-WK[0].a<6)WK[0].partial=true;
      WK.forEach(x=>{x.p50=pctJ(x.v,.5);x.p90=pctJ(x.v,.9);x.inw=x.b>=RG.a&&x.a<=RG.b;});
      if(WK.length){const mx=niceMax(Math.max(1,...WK.map(x=>x.n))),W_=CW(),H=190,ml=40,mr=8,mt=16,mb=30,iw=W_-ml-mr,ih=H-mt-mb,band=iw/WK.length,bw=Math.min(28,band*0.6),y=v=>mt+ih-ih*v/mx;
        const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('PRs merged per week','PR merge mỗi tuần')});
        [0,.5,1].forEach(f=>{const v=mx*f,yy=y(v);svg.append(sv('line',{x1:ml,x2:W_-mr,y1:yy,y2:yy,class:'r11-grid'}));const t=sv('text',{x:ml-6,y:yy+4,class:'r11-ax','text-anchor':'end'});t.textContent=fmt(Math.round(v));svg.append(t);});
        WK.forEach((x,i)=>{const xx=ml+i*band+(band-bw)/2,h=ih*x.n/mx,g=sv('g',{class:'r11-col'});
          if(h>0)g.append(sv('path',{d:colPath(xx,y(x.n),bw,h,4),fill:x.inw?C1:C3,opacity:x.partial?.4:1}));
          const hit=sv('rect',{x:ml+i*band,y:mt,width:band,height:ih,fill:'transparent'});g.append(hit);
          hover(hit,e=>showTip(e,[[`${x.n}`,T('PRs merged','PR merge')]].concat(x.p50!=null?[[`${h1(x.p50)} h · p90 ${h1(x.p90)} h`,T('opened → merged, median · p90','mở → merge, trung vị · p90')]]:[]).concat(x.partial?[[T('partial week','tuần chưa đủ'),'']]:[]),T('week of ','tuần từ ')+x.k));
          if(!NARROW()||WK.length<7||(WK.length-1-i)%2===0){const t=sv('text',{x:xx+bw/2,y:H-12,class:'r11-ax','text-anchor':'middle'});t.textContent=x.k.slice(5);svg.append(t);}
          const tv=sv('text',{x:xx+bw/2,y:y(x.n)-4,class:'r11-val','text-anchor':'middle'});tv.textContent=x.n+(x.partial?' *':'');g.append(tv);svg.append(g);});
        s.append(panel(T('PRs merged per week','PR merge mỗi tuần'),T(`all the data, ${F.d0} → ${dstr(F.n-1)} · weeks start on Monday (UTC)`,`toàn bộ dữ liệu, ${F.d0} → ${dstr(F.n-1)} · tuần bắt đầu thứ Hai (UTC)`),null,
          legend([[T('week inside the window','tuần trong khung'),C1],[T('week outside the window','tuần ngoài khung'),C3]]),svg,el('div',{class:'meta'},T('* and paler = partial week (the data starts or ends inside it).','* và màu nhạt = tuần chưa đủ (dữ liệu bắt đầu hoặc kết thúc giữa tuần).')),
          tableView([[T('Week of','Tuần từ')],[T('Merged','Merge'),'r'],[T('Opened → merged, median (h)','Mở → merge, trung vị (giờ)'),'r'],[T('p90 (h)','p90 (giờ)'),'r']],WK.map(x=>[x.k+(x.partial?' *':''),x.n,x.p50==null?'—':h1(x.p50),x.p90==null?'—':h1(x.p90)]))));}}
    s.append(el('details',{class:'r11-tv'},el('summary',{},T('How the times are read','Cách đọc các mốc thời gian')),src('Push time is not exposed by GitHub for every push, so the last push = the first check suite or Buildkite build created on the last commit of the PR. Green = first success of each required check on that commit; Buildkite green = the first passed build finish (status context when no build is in the window). A PR belongs to the day it was merged (UTC). Every number on this tab is recomputed for the window chosen above.',
      'GitHub không trả thời điểm push cho mọi lần push, nên lần push cuối = check suite hoặc build Buildkite đầu tiên tạo trên commit cuối của PR. Xanh = lần thành công đầu tiên của từng check bắt buộc trên commit đó; Buildkite xanh = lúc build đạt đầu tiên kết thúc (dùng status context khi không có build trong khung). Một PR thuộc về ngày nó được merge (UTC). Mọi con số trên tab này được tính lại cho khung thời gian chọn ở trên.')));}

  // ================= 4 · Retry
  function rRetry(){let s=sec('retry');if(!s)return;const W=X.W,R=X.retry;
    const NV0=R.never||{},CX=X.cpu;
    s.replaceChildren(el('div',{class:'head'},el('h2',{},T('Waste: work that ran again','Lãng phí: việc phải chạy lại'))),
      srcLine(T(`Buildkite job retries, new builds of the same commit, GitHub Actions re-runs · ${W} (UTC) · ${fmt(R.n)} cases · cause not read for GitHub Actions (its logs are not read).`,
        `Retry job Buildkite, build mới cho cùng commit, re-run GitHub Actions · ${W} (UTC) · ${fmt(R.n)} ca · không đọc nguyên nhân với GitHub Actions (không đọc log của nó).`)),
      nextLine(T('stop the automatic retry when the log shows a config or test failure: it fails the same way every time. Owner: CODEOWNERS of the pipeline file. ','tắt tự động retry khi log cho thấy lỗi config hoặc lỗi test: lần nào cũng lỗi y như vậy. Phụ trách: CODEOWNERS của file pipeline. '),
        jump('obs','impact','proposals',T('CI optimization › Proposals →','Tối ưu CI › Đề xuất →'))));
    s.append(el('div',{class:'ops-kpis'},
      tile(R.gpu_h_queue_add,T('h','giờ'),T('Queue time of failed first GPU tries','Thời gian chờ queue của lần chạy GPU đầu bị lỗi'),T(`${fmt(R.queue_jobs)} failed first tries, wall clock, no GPU held · their run time (${fmt(R.gpu_h)} GPU-h, ${R.share_gpu}% of PR GPU) is in the scorecard above`,`${fmt(R.queue_jobs)} lần chạy đầu bị lỗi, giờ thực, không giữ GPU · thời gian chạy của chúng (${fmt(R.gpu_h)} giờ GPU, ${R.share_gpu}% GPU của PR) nằm ở bảng điểm phía trên`),'warn'),
      tile(R.cpu_h,UC(),T('CPU lost to failed first tries','CPU mất vì lần đầu lỗi'),T(`all CPU re-runs, also manual ones: ${big(CX.rerun_h)} CPU-h (${CX.rerun_share}% of CPU, ${fmt(CX.rerun_jobs)} job attempts)`,`mọi lần chạy lại CPU, kể cả chạy tay: ${big(CX.rerun_h)} giờ CPU (${CX.rerun_share}% CPU, ${fmt(CX.rerun_jobs)} lần chạy job)`)),
      tile(`${Math.round(100*R.bk_ok/Math.max(1,R.bk))}%`,'',T('Buildkite: passed next try','Buildkite: đạt lần sau'),T(`${R.bk_ok} of ${R.bk}`,`${R.bk_ok} trên ${R.bk}`)),
      tile(`${Math.round(100*R.gh_ok/Math.max(1,R.gh))}%`,'',T('GitHub Actions: passed on re-run','GitHub Actions: đạt khi chạy lại'),T(`${R.gh_ok} of ${R.gh}`,`${R.gh_ok} trên ${R.gh}`))));
    // goal (LM-1115): stop retrying work that cannot pass. One work item = one job label of one PR commit, across job retries and new builds.
    const NV=R.never;if(NV){
      s.append(el('h3',{},T('Retries that never pass','Retry không bao giờ đạt')),
        el('div',{class:'ops-kpis'},
          tile(NV.chains,'',T('Work items tried 2+ times, never passed','Việc thử 2+ lần, không lần nào đạt'),T('same PR commit and job label, across job retries and new builds','cùng commit PR và nhãn job, qua lần chạy lại job và build mới'),'warn'),
          tile(NV.gpu_h,'GPU-h',T('GPU spent on them','GPU tốn cho chúng'),T(`run time only · they also waited ${fmt(NV.gpu_h_q)} h in the queue (wall clock)`,`chỉ thời gian chạy · còn chờ queue ${fmt(NV.gpu_h_q)} giờ (giờ thực)`),'warn'),
          tile(NV.nonretry_gpu_h,'GPU-h',T('…of which the failure cannot pass on retry','…trong đó lỗi không thể đạt khi chạy lại'),T(`${NV.nonretry_chains} items · log signature is a config or test failure, the same on every try`,`${NV.nonretry_chains} việc · dấu hiệu log là lỗi config hoặc test, giống nhau ở mọi lần thử`),'warn')),
        triesChart(NV),
        el('h4',{style:'margin:12px 0 4px'},T('Where it happens (2+ tries, never passed; costliest first)','Xảy ra ở đâu (2+ lần thử, không đạt; tốn nhất trước)')),
        table([[T('Pipeline · job','Pipeline · job')],[T('Items','Việc'),'r'],[T('Tries','Lần thử'),'r'],['PRs','r'],[T('GPU-h run · h queued','GPU-h chạy · giờ chờ'),'r'],[T('Hours first → last try (median · p90)','Giờ lần đầu → lần cuối (trung vị · p90)'),'r'],[T('Most common log signature','Dấu hiệu log thường gặp nhất')]],
          NV.top.map(x=>el('tr',{},el('td',{},`${x.pipeline} · ${x.workload}`),el('td',{class:'r'},x.chains),el('td',{class:'r'},x.tries),el('td',{class:'r'},x.prs),el('td',{class:'r'},`${fmt(x.gpu_h)} · ${fmt(x.gpu_h_q)}`),
            el('td',{class:'r'},x.hours.p50==null?'—':`${fmt(x.hours.p50)} · ${fmt(x.hours.p90)}`),
            el('td',{},x.sig_name?L(x.sig_name):'—',' ',el('span',{class:'r11-cls'},el('span',{class:'r11-dot',style:`background:${CLSC[x.cls]||CN}`}),x.cls),x.nonretry?el('span',{class:'r11-nr'},T('retry will not help','retry không giúp được')):null)))),
        src('A work item fails "for good" when no try of it passed in the window. "Retry will not help" = the most common log signature is a config error (for example a test script missing for the engine) or a test failure, which repeats on every try; infrastructure failures (git, agent lost, network) can pass on a retry. Run time only unless the column says queued.',
          'Một việc lỗi "hẳn" khi không lần thử nào đạt trong khung. "Retry không giúp được" = dấu hiệu log thường gặp nhất là lỗi config (ví dụ thiếu script test cho engine) hoặc test lỗi, lặp lại ở mọi lần thử; lỗi hạ tầng (git, mất agent, mạng) có thể đạt khi chạy lại. Chỉ thời gian chạy, trừ cột ghi có chờ queue.'));}
    const BC=Object.entries(R.bycls).map(([k,v])=>Object.assign({k},v)).filter(c=>c.n);
    const s0=s;s=el('details',{class:'rd-fold r11-more'},el('summary',{},T('Evidence: by class, log signature, pipeline and step','Bằng chứng: theo loại, dấu hiệu log, pipeline và bước')));s0.append(s);
    s.append(el('h3',{},T('By evidence class','Theo loại bằng chứng')),
      rankBars(BC,{val:c=>c.n,lab:c=>L(D.cls[c.k]),col:c=>CLSC[c.k],fmtv:c=>`${c.n} ${T('cases','ca')}`,detail:c=>`${fmt(c.gpu_h)} GPU-h · ${fmt(c.cpu_h)} CPU-h · ${Math.round(100*c.ok/c.n)}% ${T('passed next','đạt lần sau')}`,
        kinds:Object.keys(D.cls).map(k=>[L(D.cls[k]),CLSC[k]])}));
    s.append(el('h3',{style:'margin-top:14px'},T('Evidence found in the logs','Bằng chứng tìm thấy trong log')),table([[T('Signature','Dấu hiệu')],[T('Class','Loại')],[T('Cases','Ca'),'r'],['GPU-h','r'],[T('Example line from a log','Dòng ví dụ trong log')]],
      R.sigs.map(x=>el('tr',{},el('td',{},L(x.name)),el('td',{},el('span',{class:'r11-dot',style:`background:${CLSC[x.cls]||CN}`}),L(D.cls[x.cls]||x.cls)),el('td',{class:'r'},x.n),el('td',{class:'r'},fmt(x.gpu_h)),el('td',{},x.line?el('code',{class:'r11-line'},x.line):'—')))));
    s.append(el('h3',{style:'margin-top:14px'},T('By pipeline and step','Theo pipeline và bước')),table([[T('System · pipeline / workflow','Hệ thống · pipeline / workflow')],[T('Step','Bước')],[T('First attempts','Lần chạy đầu'),'r'],[T('Failed first','Lỗi lần đầu'),'r'],[T('Ran again','Chạy lại'),'r'],[T('Passed next','Pass lần sau'),'r'],[T('Failed again','Lỗi tiếp'),'r'],[T('Lost','Mất'),'r'],[T('Evidence','Bằng chứng')]],
      R.steps.map(x=>el('tr',{},el('td',{class:'r11-wf'},`${x.system} · ${x.pipeline}`),el('td',{},x.step),el('td',{class:'r'},fmt(x.first)),el('td',{class:'r'},x.fail_pct==null?'—':`${x.first_fail} (${x.fail_pct}%)`),el('td',{class:'r'},x.n),el('td',{class:'r'},x.ok),el('td',{class:'r'},x.again),el('td',{class:'r'},`${fmt(x.lost_h)} ${x.unit}`),
        el('td',{},Object.entries(x.cls).sort((a,b)=>b[1]-a[1]).map(([k,v])=>el('span',{class:'r11-cls'},el('span',{class:'r11-dot',style:`background:${CLSC[k]}`}),`${k} ${v}`)))))));
    s.append(src(`Evidence = the failure region of the Buildkite log (the 120 lines before the agent's error line, last 400 KB, read by __P1__/sample_fail_logs.py; only the matched line is kept). "Performance threshold missed" and "test reported failed" that then pass on the same commit point to a timing-sensitive or flaky test, but a busy shared GPU can cause the same, so treat them as test-side evidence, not proof. GitHub Actions logs are not read: every GitHub re-run stays unknown. Kinds: ${Object.entries(R.kinds).map(([k,v])=>k+' '+v).join(', ')}.`,
      `Bằng chứng = vùng lỗi của log Buildkite (120 dòng trước dòng lỗi của agent, trong 400 KB cuối, đọc bằng P1/sample_fail_logs.py; chỉ giữ dòng khớp). "Trượt ngưỡng hiệu năng" và "test báo lỗi" mà chạy lại trên cùng commit thì pass cho thấy test nhạy thời gian hoặc flaky, nhưng GPU dùng chung bị bận cũng gây ra như vậy, nên coi là bằng chứng phía test, chưa phải kết luận. Log GitHub Actions không được đọc: mọi lần chạy lại trên GitHub để "chưa rõ". Loại: ${Object.entries(R.kinds).map(([k,v])=>k+' '+v).join(', ')}.`));}

  // ================= 5 · Per PR × commit
  let PRS={q:'',sort:9,all:false,open:new Set()};
  function rPrs(){const s=sec('prs');if(!s)return;s.id='perPr';const W=X.W,P=X.prs,Cm=X.commits;
    s.replaceChildren(head('5','Costliest PRs','PR tốn CI nhất',
      `${fmt(P.length)} PRs ran CI in ${W}; the costliest in GPU hours first. Open a row for its commits and builds.`,
      `${fmt(P.length)} PR có chạy CI trong ${W}; PR tốn giờ GPU nhất đứng đầu. Mở một dòng để xem commit và build.`));
    const HR=i=>i===5||i===9,hv=(v,i)=>v==null?'—':fmt(HR(i)?Math.round(v/6)/10:v);
    const COLS=[['PR'],[T('Author','Tác giả')],[T('Merged','Merge')],[T('Pushes','Push'),'r'],[T('GHA runs','Run GHA'),'r'],[UC(),'r'],[T('GHA re-runs','GHA chạy lại'),'r'],[T('MP builds','Build MP'),'r'],[T('Unit builds','Build unit'),'r'],[UG(),'r'],[T('BK retried jobs','Job BK chạy lại'),'r'],[T('Same-commit rebuilds','Build lại cùng commit'),'r'],[T('Last push → green (h)','Push cuối → xanh (giờ)'),'r']];
    const SORTS=[[9,UG()],[5,UC()],[10,T('retries','lần chạy lại')],[12,T('last push → green','push cuối → xanh')],[0,'PR']];
    const ctl=el('div',{class:'r11-ctl'},
      el('input',{type:'search',placeholder:T('Filter by PR number or author','Lọc theo số PR hoặc tác giả'),value:PRS.q,oninput:e=>{PRS.q=e.target.value.trim().toLowerCase();draw();}}),
      el('label',{},T('Sort by ','Sắp theo '),el('select',{onchange:e=>{PRS.sort=+e.target.value;draw();}},SORTS.map(([k,n])=>el('option',{value:k,...(k===PRS.sort?{selected:''}:{})},n)))),
      el('button',{type:'button',class:'tr-btn sm',onclick:()=>csvDl(`lm1130_pr_${X.W.replace(/ → /,'_')}.csv`,['pr','author','merged','pushes_with_ci','gha_workflow_runs','gha_job_min','gha_rerun_jobs','mp_builds','unit_builds','gpu_min','bk_retried_jobs','same_commit_rebuilds','time_to_green_h','head_commit'],P)},T('Download PRs (CSV)','Tải PR (CSV)')),
      el('button',{type:'button',class:'tr-btn sm',onclick:()=>csvDl(`lm1130_pr_commit_${X.W.replace(/ → /,'_')}.csv`,['pr','commit','first_ci_at_utc','gha_workflow_runs','gha_job_min','gha_rerun_jobs','mp_builds','unit_builds','gpu_min','bk_retried_jobs','last_mp_build','last_unit_build','same_commit_rebuilds'],Object.entries(Cm).flatMap(([p,cs])=>cs.map(c=>[p,...c]))) },T('Download commits (CSV)','Tải commit (CSV)')));
    const box=el('div');s.append(ctl,box);
    function draw(){let rows=P.filter(r=>!PRS.q||String(r[0]).includes(PRS.q)||(r[1]||'').toLowerCase().includes(PRS.q));
      const k=PRS.sort;rows=rows.slice().sort((a,b)=>k===0?b[0]-a[0]:((b[k]??-1)-(a[k]??-1)));const shown=PRS.all?rows:rows.slice(0,10);
      const t=el('table',{class:'obs-t r11-prs'});t.append(el('thead',{},el('tr',{},el('th',{}),COLS.map(c=>el('th',{class:c[1]||''},c[0])))));const tb=el('tbody');
      shown.forEach(r=>{const op=PRS.open.has(r[0]);
        tb.append(el('tr',{class:'r11-pr'+(op?' on':''),onclick:()=>{op?PRS.open.delete(r[0]):PRS.open.add(r[0]);draw();}},el('td',{},el('button',{type:'button',class:'r11-x','aria-expanded':String(op),'aria-label':T('show commits','xem commit')},op?'−':'+')),
          el('td',{},link(`${GH}/pull/${r[0]}`,'#'+r[0])),el('td',{},r[1]),el('td',{},r[2]||'—'),...[3,4,5,6,7,8,9,10,11,12].map(i=>el('td',{class:'r'},hv(r[i],i)))));
        if(op){const cs=Cm[String(r[0])]||[];
          const ccols=[[T('Commit (first CI, UTC)','Commit (CI đầu tiên, UTC)')],[T('GHA runs','Run GHA'),'r'],[UC(),'r'],[T('GHA re-runs','GHA chạy lại'),'r'],[T('MP builds','Build MP'),'r'],[T('Unit builds','Build unit'),'r'],[UG(),'r'],[T('BK retried','BK retry'),'r'],[T('Last builds','Build cuối')]];
          const crow=c=>{const sha=el('td',{},link(`${GH}/pull/${r[0]}/commits/${c[0]}`,el('code',{},c[0].slice(0,10))),' ',el('span',{class:'meta'},c[1]),c[0]===r[13]?el('b',{class:'r11-head'},T(' merged head',' head khi merge')):null);
            const nums=[2,3,4,5,6,7,8].map(i=>el('td',{class:'r'},c[i]==null?'—':fmt(i===3||i===7?Math.round(c[i]/6)/10:c[i])));
            const bl=el('td',{},c[9]?link(`${BK}k3-multiprocess-test/builds/${c[9]}`,'MP #'+c[9]):null,c[9]&&c[10]?' · ':null,c[10]?link(`${BK}k3-unit-tests/builds/${c[10]}`,'unit #'+c[10]):null);
            return el('tr',{},sha,...nums,bl);};
          tb.append(el('tr',{class:'r11-sub'},el('td',{colspan:COLS.length+1},table(ccols,cs.map(crow)))));}});
      t.append(tb);box.replaceChildren(el('div',{class:'obs-scroll'},t),rows.length>10?el('button',{type:'button',class:'tr-btn sm',style:'margin-top:8px',onclick:()=>{PRS.all=!PRS.all;draw();}},PRS.all?T('Show top 10','Chỉ hiện 10 dòng đầu'):T(`Show all ${rows.length}`,`Hiện cả ${rows.length}`)):null);}
    draw();
    s.append(src('Buildkite build pages and GitHub pages are public: the links open without a login. Retries counted per PR = Buildkite job retries + GitHub Actions re-run attempts + extra builds of the same commit.','Trang build Buildkite và trang GitHub là công khai: link mở được khi chưa đăng nhập. Số retry mỗi PR = retry job Buildkite + lần chạy lại GitHub Actions + build thêm cho cùng commit.'));}

  // ================= 6 · Track
  function rTrack(){const s=sec('track');if(!s)return;const K=D.track;
    s.replaceChildren(head('6','Track against the baseline','Theo dõi so với baseline',`The last 24 h of the same sources next to the ${D.days}-day baseline, in the same units (GPU-min uses the same GPU-per-workload map as the baseline).`,`24 giờ gần nhất của cùng nguồn đặt cạnh baseline ${D.days} ngày, cùng đơn vị (phút GPU dùng cùng bảng số GPU mỗi workload như baseline).`));
    if(!K){s.append(el('div',{class:'ops-empty'},T('No 24 h data yet: run observe_ops_collect.py.','Chưa có dữ liệu 24 giờ: chạy observe_ops_collect.py.')));return;}
    if(K.n_retried===0&&K.n_failed)s.append(el('div',{class:'ops-verdict',style:'border-left-color:var(--warning)'},T(`No job was marked "retried" by Buildkite in the last ${K.span_h} h, while ${K.n_failed} GPU jobs failed. If automatic retries were turned off, retry waste now shows up as failed jobs: read "Failed GPU-min per day".`,
      `Không có job nào được Buildkite đánh dấu "retried" trong ${K.span_h} giờ qua, trong khi có ${K.n_failed} job GPU lỗi. Nếu chạy lại tự động đã bị tắt, lãng phí do chạy lại giờ nằm ở job fail: đọc dòng "Phút GPU lỗi mỗi ngày".`)));
    const t1=new Date(K.at),t0=new Date(t1-K.span_h*36e5),DN=[['Sun','CN'],['Mon','T2'],['Tue','T3'],['Wed','T4'],['Thu','T5'],['Fri','T6'],['Sat','T7']];
    const wk=d=>T(...DN[d.getUTCDay()]),hm=d=>d.toISOString().slice(11,16),wend=[t0,t1].some(d=>d.getUTCDay()%6===0);
    s.append(el('div',{class:'ops-verdict',style:'border-left-color:var(--warning)'},T(`One sample: ${wk(t0)} ${t0.toISOString().slice(0,10)} ${hm(t0)} → ${wk(t1)} ${hm(t1)} UTC${wend?' (weekend: fewer PRs than an average day)':''}. Changes below are shown without better / worse colour: compare a 7-day average with the baseline before calling a change.`,
      `Một mẫu: ${wk(t0)} ${t0.toISOString().slice(0,10)} ${hm(t0)} → ${wk(t1)} ${hm(t1)} UTC${wend?' (cuối tuần: ít PR hơn ngày thường)':''}. Thay đổi bên dưới không tô màu tốt / xấu: so trung bình 7 ngày với baseline trước khi kết luận.`)));
    s.append(el('h3',{},T(`Now (last ${K.span_h} h) as a percent of the ${D.days}-day baseline`,`Hiện tại (${K.span_h} giờ gần nhất) tính theo % baseline ${D.days} ngày`)),dumbbells(K.rows));
    s.append(table([[T('Metric','Metric')],[T(`Baseline (${D.days} d)`,`Baseline (${D.days} ngày)`),'r'],[T(`Now (last ${K.span_h} h)`,`Hiện tại (${K.span_h} giờ gần nhất)`),'r'],[T('Change','Thay đổi'),'r']],K.rows.map(r=>{
      const ch=r.base&&r.now!=null?Math.round(100*(r.now-r.base)/r.base):null,good=ch==null?null:(r.better==='up'?ch>0:ch<0);
      return el('tr',{},el('td',{},L(r.label)),el('td',{class:'r'},`${fmt(r.base)} ${r.unit}`),el('td',{class:'r'},r.now==null?(r.na?L(r.na):'—'):`${fmt(r.now)} ${r.unit}`),el('td',{class:'r'},ch==null?'—':el('b',{style:'color:var(--text-secondary)',title:good==null?'':good?T('lower / higher in the good direction, from one sample','theo hướng tốt, từ một mẫu'):T('in the bad direction, from one sample','theo hướng xấu, từ một mẫu')},`${ch>0?'+':''}${ch}%`)));})));
    if((D.hist||[]).length)s.append(el('h3',{style:'margin-top:14px'},T('Daily history (one row per collector day, job-min)','Lịch sử theo ngày (mỗi ngày chạy collector một dòng, phút job)')),table([[T('Day','Ngày')],[T('MP job-min','Phút job MP'),'r'],[T('Unit job-min','Phút job unit'),'r'],[T('GPU re-run min','Phút GPU chạy lại'),'r'],[T('CPU re-run min','Phút CPU chạy lại'),'r']],D.hist.map(h=>el('tr',{},el('td',{},h.date),el('td',{class:'r'},fmt(h.mp)),el('td',{class:'r'},fmt(h.unit)),el('td',{class:'r'},fmt(h.gpu_rerun)),el('td',{class:'r'},fmt(h.cpu_rerun))))));
    s.append(src('One day is noisy: compare a 7-day average with the baseline before calling a change. 24 h CPU = GitHub Actions runs with a pull_request event; the baseline counts jobs on PR commits, which is the same set in practice. To change the range, sync a new export (Reproduce) or set R1130_SINCE / R1130_UNTIL.','Một ngày còn nhiễu: so trung bình 7 ngày với baseline trước khi kết luận. CPU 24 giờ = run GitHub Actions có sự kiện pull_request; baseline đếm job trên commit của PR, thực tế là cùng tập. Muốn đổi khoảng, đồng bộ bản xuất mới (Tái tạo) hoặc đặt R1130_SINCE / R1130_UNTIL.'));}

  // ================= Method & data · sources and freshness of the WHOLE page + how the page decides (review round 5: E8, E15)
  // Daily sources come from deskData.overview.ages (the list /healthz and the header use). The frozen inputs are not in that
  // list, so they are named here with the date of their DATA (not the file time): inventory (build_page.py -> window.rdSnap),
  // required-check list, workload GPU-h window and the hand-written gate table (gates.py -> gatesData).
  const blk=id=>{try{return JSON.parse(document.getElementById(id).textContent)||{};}catch(e){return {};}};
  function rSources(){const s=sec('sources');if(!s)return;const Q=D.quality||{},O=blk('deskData').overview||{},GD=blk('gatesData'),R=GD.rel,S=window.rdSnap,WL=GD.wl_cost||{},C=GD.cfg||{};
    const A=Object.fromEntries((O.ages||[]).map(a=>[a.key,a])),day=x=>x?String(x).replace('T',' ').slice(0,16)+(/Z$|[+-]00:?00$/.test(String(x))?' UTC':''):'—';
    const ageH=x=>{const t=Date.parse(x);return isNaN(t)?null:(Date.now()-t)/36e5;},ageT=h=>h==null||h<0?'':h<48?T(`${Math.max(1,Math.round(h))} h old`,`cũ ${Math.max(1,Math.round(h))} giờ`):T(`${Math.round(h/24)} days old`,`cũ ${Math.round(h/24)} ngày`);
    const K={d:T('daily refresh','làm mới hằng ngày'),f:T('frozen snapshot','bản chụp cố định'),h:T('by hand','làm tay'),c:T('constant, checked at each build','hằng số, đối chiếu ở mỗi lần build')};
    const RS=Q.required_seen,PS=D.pr_scope,part=D.made&&D.until&&D.made<D.until;
    const rows=[
      [A.ops_db?A.ops_db.label:'ops.db',T('Triage, Next rc, Shipped: release verdict, artifacts, blockers','Phân loại, rc tiếp theo, Đã phát hành: kết luận release, artifact, blocker'),'—',(A.ops_db||{}).at,'d','—'],
      [A.observe_snapshot?A.observe_snapshot.label:'observe_snapshot.json',T('Triage inbox, Changes, PR drawer','Hộp việc của Phân loại, Thay đổi, ngăn PR'),T(`open PRs opened in the last ${(PS&&PS.days)||30} days`,`PR đang mở được tạo trong ${(PS&&PS.days)||30} ngày qua`),(A.observe_snapshot||{}).at,'d',
        PS?T(`${fmt(PS.n)} of ${fmt(PS.total)} open PRs are analysed; the older ones are not`,`phân tích ${fmt(PS.n)} trên ${fmt(PS.total)} PR đang mở; PR cũ hơn thì không`):T('older open PRs are not analysed','PR mở cũ hơn không được phân tích')],
      [A.ops_ci_24h?A.ops_ci_24h.label:'ops_ci_24h.json',T('Speed: the last-24-hours tracking','Tốc độ: phần theo dõi 24 giờ gần nhất'),T('last 24 h','24 giờ gần nhất'),(A.ops_ci_24h||{}).at,'d',T('one day is noisy','một ngày còn nhiễu')],
      [T('CI cost export (outputs/__P1__) → report1130.json','Bản xuất chi phí CI (outputs/__P1__) → report1130.json'),T('Usage, Speed, this tab','Tiêu thụ, Tốc độ, tab này'),W,D.made,'d',
        (Q.gh_made_latest?T(`GitHub half read up to ${day(Q.gh_made_latest)}. `,`Phần GitHub đọc tới ${day(Q.gh_made_latest)}. `):'')+(part?T(`The last day (${D.window[1]}) is partial.`,`Ngày cuối (${D.window[1]}) chưa trọn.`):'')||'—'],
      [A.trace_agent?A.trace_agent.label:'Trace Agent',T('Shipped: the release trace','Đã phát hành: phần trace của release'),T('up to v0.5.7','tới v0.5.7'),(A.trace_agent||{}).at,'h',T('runs by hand; no trace for later releases','chạy tay; không có trace cho các bản sau')],
      [A.release_prep?A.release_prep.label:'RELEASE_PREP.md',T('Next rc: Phase 1 items','rc tiếp theo: các mục Giai đoạn 1'),'—',(A.release_prep||{}).at,'h',(A.release_prep||{}).at?'—':T('no prep document for this line yet','chưa có tài liệu chuẩn bị cho dòng này')],
      [T('Unit-test inventory (cpu_tests.json)','Danh mục unit test (cpu_tests.json)'),T('Unit test explorer, Feature matrix, Setup matrix, CPU-excluded suites, Change impact counts, “Which unit tests run where”','Tra cứu unit test, Ma trận feature, Ma trận setup, Suite bị loại khỏi CPU, số đếm ở Tác động thay đổi, “Unit test nào chạy ở đâu”'),
        T(`one CI job on PR commit ${S?S.commit:'05d8eb84'}`,`một job CI trên commit PR ${S?S.commit:'05d8eb84'}`),S?S.at:'2026-11-06','f',S&&S.drift?L(S.drift):T('tests added, moved or deleted later are not shown','test thêm, chuyển chỗ hoặc xoá sau đó không hiển thị')],
      [T('Required-check list (report_model.py)','Danh sách check bắt buộc (report_model.py)'),T('Gates & tests, Speed (last push → green), PR status rows','Gate & test, Tốc độ (push cuối → xanh), các dòng trạng thái PR'),'—','2026-11-09','c',
        !RS?T('no cross-check in this build','lần build này không đối chiếu được'):RS.same?T(`same as the isRequired flags of GitHub, last seen ${String(RS.at).slice(0,10)}`,`khớp với cờ isRequired của GitHub, lần gần nhất ${String(RS.at).slice(0,10)}`):T(`DIFFERS from the isRequired flags of GitHub (${String(RS.at).slice(0,10)})`,`KHÁC với cờ isRequired của GitHub (${String(RS.at).slice(0,10)})`)],
      [T('GPU hours per MP workload (first CI cost export)','Giờ GPU theo workload MP (bản xuất chi phí CI đầu tiên)'),T('Gates & tests: the workload table','Gate & test: bảng workload'),WL.since?`${WL.since} → ${WL.last}`:'—',WL.last,'f',T('before the smoke / heavy split of the MP suite; never summed with Usage','trước khi tách bộ MP thành smoke / nặng; không bao giờ cộng với Tiêu thụ')],
      [T('Job table, tiers and label rules (gates.py)','Bảng job, tầng test và quy tắc nhãn (gates.py)'),T('Gates & tests','Gate & test'),C.ref?T(`compared with dev at commit ${C.ref}`,`đối chiếu với dev ở commit ${C.ref}`):'—',C.at,'h',
        T('a CI change on dev after that day is not in the table until gates.py is edited; only “Runs in” of the workload table is read from dev at each build','thay đổi CI trên dev sau ngày đó chưa có trong bảng cho tới khi sửa gates.py; chỉ cột “Chạy ở” của bảng workload được đọc từ dev ở mỗi lần build')]];
    const tr=r=>{const h=ageH(r[3]),old=h!=null&&(r[4]==='d'?h>48:h>14*24),at=el('td',{},r[3]?day(r[3]):'—');if(ageT(h))at.append(el('div',{class:'meta',style:old?'color:var(--warning);font-weight:600':''},ageT(h)));
      return el('tr',{},el('td',{class:'wide'},r[0]),el('td',{},r[1]),el('td',{},r[2]),at,el('td',{},K[r[4]]),el('td',{},r[5]));};
    s.replaceChildren(el('div',{class:'head'},el('h2',{},T('Sources and freshness','Nguồn và độ mới')),el('p',{class:'sub'},T('Every input of the page: what it feeds, its window, when its data was last refreshed, and its known limit. A daily source older than 48 h and a snapshot older than 14 days are marked.','Mọi đầu vào của trang: nó cấp dữ liệu cho phần nào, khung thời gian, dữ liệu được làm mới lần cuối khi nào, và giới hạn đã biết. Nguồn hằng ngày cũ hơn 48 giờ và bản chụp cũ hơn 14 ngày được đánh dấu.'))),
      el('div',{class:'obs-scroll'},(t=>(t.id='srcT',t))(rdTable([[T('Source','Nguồn')],[T('Feeds','Cấp cho')],[T('Window','Khung')],[T('Data last refreshed','Dữ liệu làm mới lần cuối')],[T('Kind','Loại')],[T('Known limit','Giới hạn đã biết')]],rows.map(tr)))),
      srcLine(T('daily sources: the same list as the header and /healthz (release_desk.json) · snapshots: the date of the data, not the time the file was written · the header badge and /healthz do not track the snapshots.','nguồn hằng ngày: cùng danh sách với phần đầu trang và /healthz (release_desk.json) · bản chụp: ngày của dữ liệu, không phải giờ ghi file · huy hiệu ở đầu trang và /healthz không theo dõi các bản chụp.')));
    // ---- how the page decides: one row per rule family, with the tab that shows the rule in full
    const N=R?R.stale_days:7,gl=(h,t)=>el('a',{href:h,class:'ux-ev',onclick:e=>{e.preventDefault();location.hash=h;}},t);
    const dec=[
      [T('Release verdict','Kết luận release'),T('One verdict by fixed rules (release_gate.py), first match wins. NO-GO: a gating publish error, a gating artifact missing, a dev gate pipeline whose newest finished build failed, or a release-blocking bug without a fix. CANNOT TELL: nothing is red, but a dev gate has no recent build or a blocker rests only on old evidence. GO with open items: nothing blocks, but a carry-over blocker or a release decision is open. GO: nothing blocks and every dev gate is green on a recent build.',
        'Một kết luận theo quy tắc cố định (release_gate.py), khớp điều kiện nào trước thì dùng điều kiện đó. KHÔNG CẮT RC: có lỗi publish có tính chặn, thiếu artifact có tính chặn, một pipeline gate dev có build chạy xong mới nhất bị lỗi, hoặc bug chặn release chưa có bản sửa. CHƯA RÕ: không có gì đỏ, nhưng một gate dev không có build gần đây hoặc một blocker chỉ dựa trên bằng chứng cũ. CẮT RC ĐƯỢC · CÒN VIỆC: không có gì chặn, nhưng còn blocker mang từ bản trước hoặc quyết định release còn mở. CẮT RC ĐƯỢC: không có gì chặn và mọi gate dev xanh trên build gần đây.'),gl('#obs/today',T('Triage','Hôm nay'))],
      [T('Dev gate','Gate dev'),(R?T(`${R.pipelines.length} pipelines on the dev branch: ${R.pipelines.join(', ')}. `,`${R.pipelines.length} pipeline trên nhánh dev: ${R.pipelines.join(', ')}. `):'')+
        T(`The newest finished build decides. Failed: red and a blocker at any age, until a newer build passes. Passed and at most ${N} days old: green. Passed but older than ${N} days, or no finished build: no recent build, which gives CANNOT TELL.`,`Build chạy xong mới nhất quyết định. Lỗi: đỏ và là blocker dù cũ bao lâu, cho tới khi có build mới hơn đạt. Đạt và không cũ quá ${N} ngày: xanh. Đạt nhưng cũ hơn ${N} ngày, hoặc chưa có build nào chạy xong: không có build gần đây, dẫn tới CHƯA RÕ.`),gl('#gates/release',T('Gates & tests','Gate & test'))],
      [T('Artifacts: gating, known issue, waits on a decision','Artifact: có tính chặn, vấn đề đã biết, chờ quyết định'),T('Gating = what users get from pip install lmcache and the main image','Có tính chặn = thứ người dùng nhận từ pip install lmcache và image chính')+(R?` (${R.gating_artifacts.join(', ')})`:'')+
        T(': a gap blocks. Known issue = platform wheels and optional images: a gap is listed and does not block. Waits on a decision = an artifact whose need is still an open decision in the release prep document.',': thiếu là chặn. Vấn đề đã biết = wheel theo nền tảng và image tuỳ chọn: thiếu thì được liệt kê, không chặn. Chờ quyết định = artifact mà việc có cần hay không vẫn là một quyết định còn mở trong tài liệu chuẩn bị release.'),gl('#obs/release',T('Shipped','Đã phát hành'))],
      [T('Old data (48 h)','Dữ liệu cũ (48 giờ)'),T(`A source older than 48 h is marked old in the header and on the rows it feeds. This limit is separate from the ${N}-day limit of the dev gates.`,`Nguồn cũ hơn 48 giờ được đánh dấu là cũ ở đầu trang và trên các dòng dùng nó. Giới hạn này tách biệt với giới hạn ${N} ngày của gate dev.`),gl('#r1130/method',T('table above','bảng phía trên'))],
      [T('Merge gate','Gate merge'),T('The required checks of dev, enforced by GitHub. A green k3-multiprocess-test is not always a real run of the heavy suite.','Các check bắt buộc của dev, do GitHub thực thi. k3-multiprocess-test xanh không phải lúc nào cũng là bộ nặng đã chạy thật.'),gl('#gates/tiers',T('Gates & tests','Gate & test'))],
      [T('rc gates G1–G8','Gate rc G1–G8'),T('Recorded by hand in the tracker issue; the page cannot read them and does not use them in the verdict.','Ghi tay trong issue theo dõi; trang không đọc được và không dùng chúng trong kết luận.'),gl('#obs/coming',T('Next rc','rc tiếp theo'))],
      [T('Weekly full build','Weekly full build'),T('Shown as one line next to the verdict. It is a signal, not an input of the verdict.','Hiển thị thành một dòng cạnh kết luận. Đây là tín hiệu, không phải đầu vào của kết luận.'),gl('#obs/weekly',T('Weekly full build','Weekly full build'))],
      [T('Overlap level p0–p3','Mức chồng lấn p0–p3'),T('How much an open PR shares code with a recent merge: Critical (p0), High (p1, same function), Medium (p2, nearby lines), Low (p3, same file).','PR đang mở dùng chung code với một merge gần đây tới mức nào: Nghiêm trọng (p0), Cao (p1, cùng hàm), Trung bình (p2, dòng gần nhau), Thấp (p3, cùng file).'),gl('#obs/overlap',T('Changes','Thay đổi'))]];
    s.append(el('h3',{style:'margin-top:16px'},T('How the page decides','Trang quyết định như thế nào')),
      el('div',{class:'obs-scroll'},(t=>(t.id='decT',t))(rdTable([[T('Rule','Quy tắc')],[T('Definition','Định nghĩa')],[T('Shown on','Hiển thị ở')]],dec.map(r=>el('tr',{},el('td',{},el('b',{},r[0])),el('td',{class:'wide'},r[1]),el('td',{},r[2])))))),
      srcLine(T('ops-app/backend/release_gate.py and config.py (read when the page is built) · the cost definitions are further down, under Reproduce the numbers.','ops-app/backend/release_gate.py và config.py (đọc lúc dựng trang) · các định nghĩa về chi phí ở phía dưới, trong phần Tái tạo số liệu.')));}

  // ================= Method & data · known data limits (the one ledger: each limit has one full row here)
  function rLimits(){const s=sec('limits');if(!s)return;const LM=D.limits||[],Q=D.quality||{};
    // E10 / E11: numbers of the build inside two limit rows (required-check cross-check, PR scope)
    const PS=D.pr_scope,RS=Q.required_seen,rsDay=RS?String(RS.at||'').slice(0,10):'',rsN=RS?RS.names.map(x=>x.replace(/^buildkite\//,'')).join(', '):'';
    const fill=t=>String(t).replace('{nogpu}',fmt(Q.bk_jobs_without_gpu_count||0))
      .replace('{prscope}',PS?`: ${fmt(PS.n)} of ${fmt(PS.total)} open PRs today`:'').replace('{prscope_vi}',PS?`: hôm nay là ${fmt(PS.n)} trên ${fmt(PS.total)} PR đang mở`:'')
      .replace('{reqseen}',!RS?'not possible in this build, the GitHub payload is not on this host':RS.same?`same list, last seen ${rsDay}`:`DIFFERENT on ${rsDay} (${rsN}); read the branch protection again`)
      .replace('{reqseen_vi}',!RS?'bản build này không so được, không có dữ liệu thô GitHub trên máy này':RS.same?`khớp, lần gần nhất ${rsDay}`:`KHÁC vào ngày ${rsDay} (${rsN}); cần đọc lại branch protection`);
    s.replaceChildren(el('div',{class:'head'},el('h2',{},T('What the data cannot show','Những gì dữ liệu không cho thấy'))),
      el('p',{class:'r11-hl','data-r11h':'limits'},T(`${LM.length} known data limits. Each one is stated here in full: what is missing, since when, what it does to a verdict or a number, and who can lift it.`,`${LM.length} giới hạn dữ liệu đã biết. Mỗi giới hạn được ghi đầy đủ ở đây: thiếu gì, từ khi nào, ảnh hưởng gì tới kết luận hay con số, và ai có thể gỡ.`)),
      srcLine(T(`one table in build_report1130.py, reviewed ${D.limits_at||''} · a view that depends on a limit names it once, in its source line.`,`một bảng trong build_report1130.py, rà soát ${D.limits_at||''} · view nào phụ thuộc một giới hạn thì nêu một lần, ở dòng nguồn.`)),
      el('div',{class:'obs-scroll'},(t=>(t.id='limT',t))(rdTable([[T('What is missing','Thiếu gì')],[T('Since','Từ khi nào')],[T('Effect','Ảnh hưởng')],[T('Who can lift it, and how','Ai gỡ được, bằng cách nào')]],
        LM.map(r=>el('tr',{'data-limit':r.id},el('td',{class:'wide'},fill(L(r.what))),el('td',{},L(r.since)),el('td',{},fill(L(r.effect))),el('td',{},L(r.lift))))))));}

  // ================= 7 · Reproduce + definitions
  function rRepro(){const s=sec('repro');if(!s)return;const Q=D.quality;
    s.replaceChildren(head('7','Reproduce the numbers','Tái tạo số liệu',`Run from LM-762-ci-resource/plan-2026-11/, in this order. Step 1 calls the Buildkite / GitHub APIs through the ETL (read-only; Buildkite token from the environment, GitHub through the gh CLI; raw payloads kept in etl/lake). The rest only read local files. Range = first → last PR build / check suite in outputs/__P1__: ${D.since} → ${D.until} (end excluded); R1130_SINCE / R1130_UNTIL narrow it.`,
      `Chạy từ LM-762-ci-resource/plan-2026-11/, theo thứ tự này. Bước 1 gọi API Buildkite / GitHub qua ETL (chỉ đọc; token Buildkite từ biến môi trường, GitHub qua gh CLI; dữ liệu thô giữ trong etl/lake). Các bước còn lại chỉ đọc file local. Khoảng = build / check suite PR đầu → cuối trong outputs/__P1__: ${D.since} → ${D.until} (không gồm mốc cuối); R1130_SINCE / R1130_UNTIL để thu hẹp.`));
    const L0=(D.lake_since||D.since).slice(0,10),TM=new Date(Date.now()+864e5).toISOString().slice(0,10);
    const steps=[[T('Sync the lake over its whole range (earliest day in etl/lake/state.db → tomorrow, UTC): only missing, changed or failed partitions are fetched (bk_builds, gh_prs, gh_commits, gh_run_jobs)','Đồng bộ lake trên toàn khoảng (ngày sớm nhất trong etl/lake/state.db → ngày mai, UTC): chỉ lấy partition còn thiếu, đã đổi hoặc lỗi (bk_builds, gh_prs, gh_commits, gh_run_jobs)'),`python -X utf8 ../etl/etl.py update --since ${L0} --until ${TM}`],
      [T('Export the full range in P1 format and run the P1 transforms','Xuất toàn khoảng theo định dạng P1 và chạy các bước transform P1'),`python -X utf8 ../etl/etl.py window --since ${L0} --until ${TM} --out outputs/P1_full`],
      [T('If a partition failed (API timeout, 5xx): retry only the failed ones, then repeat step 2','Nếu có partition lỗi (API timeout, 5xx): thử lại riêng phần lỗi, rồi chạy lại bước 2'),'python -X utf8 ../etl/etl.py retry && python -X utf8 ../etl/etl.py status'],
      [T('Rebuild this report (reads P1_full when present)','Build lại báo cáo này (đọc P1_full nếu có)'),'python -I -X utf8 outputs/cpu_tests/build_report1130.py'],
      [T('Rebuild the page','Build lại trang'),'python -I -X utf8 outputs/cpu_tests/build_page.py']];
    s.append(el('ol',{class:'r11-steps'},steps.map(([t,c])=>el('li',{},el('div',{},t),el('code',{class:'obsraw'},c),' ',el('button',{type:'button',class:'tr-btn sm',onclick:e=>{try{navigator.clipboard.writeText(c);e.target.textContent='✓';}catch(x){}}},T('Copy','Chép'))))));
    s.append(el('h3',{},T('Definitions','Định nghĩa')),table([[T('Term','Thuật ngữ')],[T('Rule','Quy tắc')]],[
      [T('Range','Khoảng'),T(`Synced range ${D.window.join(' → ')} (${D.days} days, UTC). Buildkite: build created_at in the range. GitHub Actions: workflow (check suite) created in the range. Merged PRs: merged_at in the range.`,`Khoảng đồng bộ ${D.window.join(' → ')} (${D.days} ngày, UTC). Buildkite: created_at của build nằm trong khoảng. GitHub Actions: workflow (check suite) tạo trong khoảng. PR merge: merged_at nằm trong khoảng.`)+
        // E17: the range ends at the next UTC midnight, the data at build time
        (D.made&&D.until&&D.made<D.until?T(` The last day (${D.window[1]}) is partial: the data ends when the report was built, ${D.made.replace('T',' ').slice(0,16)} UTC.`,` Ngày cuối (${D.window[1]}) chưa trọn: dữ liệu dừng ở lúc build báo cáo, ${D.made.replace('T',' ').slice(0,16)} UTC.`):'')],
      [T('Counted (GPU)','Phạm vi tính (GPU)'),T('Every job of the PR on k3-multiprocess-test and k3-unit-tests, all builds and retries. Not counted: other Buildkite pipelines (xpu-mp-test, amd-mp-test, k3-blend-test, …) and builds before the range start.','Mọi job của PR trên k3-multiprocess-test và k3-unit-tests, mọi build và lần chạy lại. Không tính: pipeline Buildkite khác (xpu-mp-test, amd-mp-test, k3-blend-test, …) và build trước đầu khoảng.')],
      [T('Merged PRs vs All PRs','PR đã merge vs Mọi PR'),T('Merged = PRs merged in the range that ran at least one job, cost counted until merge. All = every PR with a build in the range.','Đã merge = PR merge trong khoảng có ít nhất một job, chi phí tính tới khi merge. Mọi PR = mọi PR có build trong khoảng.')],
      ['p50 / p90',T('Median (p50) = half the values at or below; p90 = 9 in 10 at or below (what the costly PRs pay). Not averages: a few very costly PRs would pull an average up.','Trung vị (p50) = một nửa giá trị bằng hoặc thấp hơn; p90 = 9/10 bằng hoặc thấp hơn (mức PR tốn nhiều phải trả). Không dùng trung bình: vài PR rất tốn sẽ kéo trung bình lên.')],
      [T('PR build','Build PR'),T('A Buildkite build of k3-multiprocess-test or k3-unit-tests with a pull_request. Dev pushes and nightlies are left out.','Build Buildkite của k3-multiprocess-test hoặc k3-unit-tests có pull_request. Bỏ push dev và nightly.')],
      [T('Required checks','Check bắt buộc'),T('DCO, Check code quality, buildkite/k3-unit-tests, buildkite/k3-multiprocess-test. The list is a constant in the builders (report_model.py), taken from the branch protection of dev on 2026-11-09; it is not read from GitHub on each build. ','DCO, Check code quality, buildkite/k3-unit-tests, buildkite/k3-multiprocess-test. Danh sách là hằng số trong các script dựng trang (report_model.py), lấy từ branch protection của dev ngày 2026-11-09; không đọc lại từ GitHub ở mỗi lần build. ')+
        (Q.required_seen?(Q.required_seen.same?T(`Cross-check of this build: the isRequired flags GitHub returned for PR checks give the same list, last seen ${String(Q.required_seen.at).slice(0,10)}.`,`Đối chiếu ở lần build này: cờ isRequired mà GitHub trả về cho check của PR cho cùng danh sách, lần gần nhất ${String(Q.required_seen.at).slice(0,10)}.`)
          :T(`Cross-check of this build: the isRequired flags GitHub returned on ${String(Q.required_seen.at).slice(0,10)} give a DIFFERENT list (${Q.required_seen.names.join(', ')}). Read the branch protection again.`,`Đối chiếu ở lần build này: cờ isRequired mà GitHub trả về ngày ${String(Q.required_seen.at).slice(0,10)} cho danh sách KHÁC (${Q.required_seen.names.join(', ')}). Cần đọc lại branch protection.`))
          :T('No cross-check in this build: the GitHub payload is not on this host.','Lần build này không đối chiếu được: không có dữ liệu thô GitHub trên máy này.'))],
      [T('Execution','Thời gian chạy'),T('Job start → job end. Buildkite: started_at → finished_at. GitHub: check run startedAt → completedAt.','Job bắt đầu → job xong. Buildkite: started_at → finished_at. GitHub: startedAt → completedAt của check run.')],
      [T('Queue','Chờ queue'),T('Buildkite: runnable_at → started_at (waiting for an agent). GitHub: job created_at → started_at from the REST jobs API (waiting for a runner; for a job with needs:, created_at is when its last dependency finished), matched to the check run by run id + job name + start time. Per PR: the waits of all its jobs merged as time intervals (overlaps count once: 20 jobs waiting the same 30 min = 30 min), wall-clock hours, no GPU factor.','Buildkite: runnable_at → started_at (chờ agent). GitHub: created_at → started_at của job từ REST jobs API (chờ runner; với job có needs:, created_at là lúc job phụ thuộc cuối xong), khớp với check run theo run id + tên job + giờ bắt đầu. Mỗi PR: các khoảng chờ của mọi job được gộp theo thời gian (chồng nhau chỉ tính một lần: 20 job cùng chờ 30 phút = 30 phút), giờ thật, không nhân số GPU.')],
      [T('GPU-h (GPU hours)','giờ GPU'),T('Run minutes × GPUs the job asks for (pod limit nvidia.com/gpu in pipeline.yml) ÷ 60. Derived, not read from a meter. Jobs with no known GPU count are left out (see the data limits).','Số phút chạy × số GPU job yêu cầu (pod limit nvidia.com/gpu trong pipeline.yml) ÷ 60. Là số suy ra, không đọc từ đồng hồ đo. Job không rõ số GPU bị bỏ (xem giới hạn dữ liệu).')],
      [T('CPU-h (CPU hours)','giờ CPU'),T('Hours of GitHub Actions jobs, one runner each. It is job time, not core-hours.','Số giờ job GitHub Actions, mỗi job một runner. Đây là thời gian job, không phải giờ-core.')],
      [T('Measured / derived','Đo được / suy ra'),T('A number is counted directly from the CI data unless its card says "derived" (computed from another number).','Một con số được đếm trực tiếp từ dữ liệu CI, trừ khi thẻ ghi "suy ra" (tính từ số khác).')],
      ['k3',T('The Buildkite GPU cluster that runs the required GPU checks.','Cụm GPU Buildkite chạy các check GPU bắt buộc.')],
      ['k3-multiprocess-test (MP)',T('Required end-to-end GPU check. On a PR its build starts only when the PR has the label mp or full (auto-merge adds full). Since #6731 that build bypasses the heavy tier on an ordinary PR and reports green in about 5 s; the heavy suite really runs only with the label force-ci, with MP_FULL_ON_PR=true on the pipeline, or when the PR changes shared CI files, SGLang or long_doc_qa paths. The label skip expensive ci also makes it report green without running. Label table: Gates & tests.','Check GPU end-to-end bắt buộc. Ở PR, build chỉ khởi động khi PR có nhãn mp hoặc full (auto-merge tự gắn full). Từ #6731, build đó bỏ qua tầng nặng trên PR thường và báo xanh sau khoảng 5 s; bộ nặng chỉ thật sự chạy khi có nhãn force-ci, khi pipeline đặt MP_FULL_ON_PR=true, hoặc khi PR đổi file CI dùng chung, path SGLang hay long_doc_qa. Nhãn skip expensive ci cũng làm nó báo xanh mà không chạy. Bảng nhãn: Gate & test.')],
      [T('Superseded run','Run bị thay thế'),T('A run cancelled because a newer push started the same workflow.','Run bị huỷ vì một push mới hơn chạy lại cùng workflow.')],
      [T('Trigger','Lần trigger'),T('Per PR: pushes with CI (distinct commits that got a check suite or build), GitHub workflow runs, Buildkite builds per pipeline.','Mỗi PR: số lần push có CI (commit khác nhau có check suite hoặc build), số workflow run GitHub, số build Buildkite theo pipeline.')],
      [T('Ran again','Chạy lại'),T('A first attempt that failed and then ran again: Buildkite retried job (automatic or manual), a new build of the same commit after a failed one, or a GitHub Actions re-run attempt.','Lần chạy đầu lỗi rồi được chạy lại: job Buildkite bị chạy lại (tự động hoặc tay), build mới cho cùng commit sau build lỗi, hoặc lần re-run trên GitHub Actions.')],
      [T('Evidence class','Loại bằng chứng'),T('infrastructure / test / code-config only when a known line is in the failure region of the log; unknown otherwise (incl. all GitHub re-runs).','hạ tầng / test / code-cấu hình chỉ khi có dòng nhận diện trong vùng lỗi của log; ngược lại là chưa rõ (gồm mọi lần chạy lại trên GitHub).')],
      [T('Last push → green','Push cuối → xanh'),T('Last push (first check suite / build on the PR\'s last commit) → the latest of the four required checks\' first success on that commit.','Lần push cuối (check suite / build đầu tiên trên commit cuối của PR) → thời điểm muộn nhất trong bốn lần thành công đầu tiên của các check bắt buộc trên commit đó.')],
      [T('Merge latency','Độ trễ merge'),T('PR created → merged, hours.','PR tạo → merge, giờ.')]].map(([a,b])=>el('tr',{},el('td',{},el('b',{},a)),el('td',{},b)))));
    s.append(el('h3',{style:'margin-top:14px'},T('Input files of this build (sha256, first 12)','File đầu vào của lần build này (sha256, 12 ký tự đầu)')),table([[T('File','File')],['sha256','r'],['KB','r'],[T('Written (UTC)','Ghi lúc (UTC)'),'r']],Q.inputs.map(x=>el('tr',{},el('td',{},el('code',{},x.path)),el('td',{class:'r'},el('code',{},x.sha)),el('td',{class:'r'},fmt(x.kb)),el('td',{class:'r'},x.made))).concat(
      (Q.code||[]).map(x=>el('tr',{},el('td',{},el('code',{},x.path),' ',el('span',{class:'meta'},T('(code of this build)','(code của lần build này)'))),el('td',{class:'r'},el('code',{},x.sha)),el('td',{class:'r'},fmt(x.kb)),el('td',{class:'r'},x.made))))));
    if((Q.raw_missing||[]).length)s.append(el('p',{class:'meta'},T(`Not on this host (raw API payloads): `,`Không có trên máy này (dữ liệu thô từ API): `),el('span',{class:'obsraw'},Q.raw_missing.join(', ')),
      T(`. Steps 1–2 fetch them again and need the Buildkite token. Step 4 alone ("Rebuild this report") rebuilds every number from the CSVs above, without the APIs.`,`. Bước 1–2 lấy lại chúng và cần token Buildkite. Riêng bước 4 ("Build lại báo cáo này") build lại mọi số từ các CSV ở trên, không cần API.`)));}

  // ================= 8 · Data quality
  function rQuality(){const s=sec('quality');if(!s)return;const Q=D.quality;
    s.replaceChildren(head('8','Data quality & coverage','Chất lượng & độ phủ dữ liệu','What is in, what is not, and where the numbers are weaker. Read this before you quote a number.','Cái gì có, cái gì không, và chỗ nào số liệu yếu hơn. Đọc phần này trước khi trích dẫn một con số.'));
    const li=(st,en,vi)=>el('li',{},el('span',{class:'r11-q '+st},st==='ok'?'OK':st==='gap'?T('gap','thiếu'):T('note','lưu ý')),' ',T(en,vi));
    s.append(el('h3',{},T('Coverage','Độ phủ')),el('ul',{class:'r11-ql'},
      li('ok',`Required GPU checks: k3-multiprocess-test and k3-unit-tests, all PR builds in the window (with retried job attempts). Unfinished builds at fetch time: ${Q.unfinished}.`,`Check GPU bắt buộc: k3-multiprocess-test và k3-unit-tests, mọi build PR trong khung (kể cả lần job bị chạy lại). Build chưa xong lúc lấy dữ liệu: ${Q.unfinished}.`),
      li('ok',`GitHub: ${fmt(Q.prs_in_github_list)} PRs open at some time in the window, every commit, every check run incl. re-run attempts (${fmt(Q.gha_job_attempts)} GitHub Actions job attempts that ran).`,`GitHub: ${fmt(Q.prs_in_github_list)} PR mở trong khung, mọi commit, mọi check run kể cả lần chạy lại (${fmt(Q.gha_job_attempts)} lần chạy job GitHub Actions có chạy).`),
      li('ok',`Force-pushed commits: ${fmt(Q.commits_force_pushed_away)} (PR, commit) pairs had Buildkite builds on a commit that is no longer in the PR; their GitHub checks were read by SHA (${fmt(Q.orphans)} commits). Without GitHub checks: ${fmt(Q.commits_without_github_checks||0)}.`,`Commit bị force-push: ${fmt(Q.commits_force_pushed_away)} cặp (PR, commit) có build Buildkite trên commit không còn trong PR; check GitHub của chúng được đọc theo SHA (${fmt(Q.orphans)} commit). Không có check GitHub: ${fmt(Q.commits_without_github_checks||0)}.`),
      Q.other_pipelines.length?li('gap',`Other Buildkite pipelines that report on PRs are not in this baseline (not required checks): ${Q.other_pipelines.slice(0,10).map(x=>x.name+' '+x.n).join(', ')} (status updates in the window).`,`Các pipeline Buildkite khác có báo trên PR không nằm trong baseline này (không phải check bắt buộc): ${Q.other_pipelines.slice(0,10).map(x=>x.name+' '+x.n).join(', ')} (số lần cập nhật status trong khung).`)
        :li('gap','Other Buildkite pipelines that report on PRs are not in this baseline (not required checks). Which ones, and how often, is unknown here: it needs the GitHub raw payload, which is not on this host.','Các pipeline Buildkite khác có báo trên PR không nằm trong baseline này (không phải check bắt buộc). Không biết là những pipeline nào và bao nhiêu lần: cần dữ liệu thô GitHub, không có trên máy này.'),
      li('gap','Dev-branch pushes and nightlies are left out by design (PR baseline).','Push lên dev và nightly bị bỏ có chủ đích (baseline của PR).')));
    s.append(el('h3',{},T('Fields that are missing or weaker','Trường bị thiếu hoặc yếu hơn')),el('ul',{class:'r11-ql'},
      (D.cpu.queue_cov&&D.cpu.queue_all)?li('ok',`GitHub Actions runner queue: from the REST jobs API (created_at → started_at), ${fmt(D.cpu.queue_cov.runs_fetched)} of ${fmt(D.cpu.queue_cov.runs)} workflow runs fetched, ${fmt(D.cpu.queue_cov.jobs_matched)} of ${fmt(D.cpu.queue_cov.jobs)} job attempts matched.`,`Thời gian chờ runner GitHub Actions: từ REST jobs API (created_at → started_at), đã lấy ${fmt(D.cpu.queue_cov.runs_fetched)} trên ${fmt(D.cpu.queue_cov.runs)} workflow run, khớp ${fmt(D.cpu.queue_cov.jobs_matched)} trên ${fmt(D.cpu.queue_cov.jobs)} lần chạy job.`)
        :li('gap','GitHub Actions runner queue: not fetched yet (etl.py update --source gh_run_jobs). Usage shows "start delay" (workflow created → job start) instead, which also holds the wait for earlier jobs.','Thời gian chờ runner GitHub Actions: chưa lấy (etl.py update --source gh_run_jobs). Tab CPU hiện "độ trễ bắt đầu" (tạo workflow → job bắt đầu), gồm cả chờ các job trước.'),
      li('gap','Push time: GitHub does not record every push. The last push = the first check suite or build created on the commit (usually seconds after the push).','Thời điểm push: GitHub không ghi mọi lần push. Lần push cuối = check suite hoặc build đầu tiên tạo trên commit (thường vài giây sau push).'),
      li('note',`GPU count per job comes from a static map of pod specs (unchanged in the window). Jobs with no known count are left out of GPU-h: ${fmt(Q.bk_jobs_without_gpu_count)} jobs, ${fmt(Math.round((Q.bk_job_min_without_gpu_count||0)/6)/10)} hours of job time${Q.bk_unknown_gpu_workloads?` (${Q.bk_unknown_gpu_workloads})`:''}.`,`Số GPU mỗi job lấy từ bảng tĩnh theo pod spec (không đổi trong khung). Job không rõ số GPU bị bỏ khỏi giờ GPU: ${fmt(Q.bk_jobs_without_gpu_count)} job, ${fmt(Math.round((Q.bk_job_min_without_gpu_count||0)/6)/10)} giờ chạy job${Q.bk_unknown_gpu_workloads?` (${Q.bk_unknown_gpu_workloads})`:''}.`),
      li('note','k3-unit-tests waits for a free GPU inside the job (pick-free-gpu.sh, up to 60 min). That wait is counted as execution, because Buildkite cannot see it.','k3-unit-tests chờ GPU trống bên trong job (pick-free-gpu.sh, tối đa 60 phút). Thời gian chờ này bị tính là chạy, vì Buildkite không thấy được.'),
      li('note',`Retry evidence: ${fmt(Q.fail_logs_read)} failed-attempt logs read, ${fmt(Q.fail_logs_unreadable)} could not be read (counted as unknown). GitHub Actions logs are not read.`,`Bằng chứng chạy lại: đọc được ${fmt(Q.fail_logs_read)} log của lần lỗi, ${fmt(Q.fail_logs_unreadable)} log không đọc được (tính là chưa rõ). Log GitHub Actions không được đọc.`),
      li('note',`Time to green: ${fmt(Q.ttg_not_green)} merged PRs never had all four checks green on the merged commit (listed on Speed); ${fmt(Q.ttg_bk_green_from_status_context||0)} Buildkite green times come from the status context because the passing build was before the window.`,`Thời gian tới xanh: ${fmt(Q.ttg_not_green)} PR đã merge chưa từng xanh đủ bốn check trên commit được merge (liệt kê ở Tốc độ); ${fmt(Q.ttg_bk_green_from_status_context||0)} mốc xanh Buildkite lấy từ status context vì build đạt nằm trước khung.`)));
    s.append(el('h3',{},T('GPU count per workload (from pipeline.yml)','Số GPU mỗi workload (từ pipeline.yml)')),el('p',{class:'meta'},Object.entries(Q.gpu_map).map(([k,v])=>`${k} ${v}`).join(' · ')));
    const miss=Q.raw_missing||[],code=(Q.code||[])[0];
    // E9: `made` is the FIRST fetch of the payload; `made_latest` is the last time it was read from GitHub (the freshness of the data)
    const ghAt=x=>String(x).replace('T',' ').slice(0,16);
    s.append(src((Q.gh_made_latest?`GitHub data read up to ${ghAt(Q.gh_made_latest)} UTC (first fetched ${ghAt(Q.gh_made)} UTC). `:Q.gh_made?`GitHub data first fetched ${ghAt(Q.gh_made)} UTC; the time of the last read is not recorded. `:'GitHub raw payload not on this host. ')+`Report built ${D.made.replace('T',' ').slice(0,16)} UTC`+(code?` with ${code.path} sha256 ${code.sha}`:'')+'. '+
        (miss.length?`The numbers are rebuilt from the CSVs in outputs/__P1__ without the APIs; ${miss.length} raw API payloads are not on this host (${miss.map(x=>x.split('/').pop()).join(', ')}), so the CSVs themselves can only be rebuilt with the Buildkite token (Reproduce, steps 1–2).`:'Raw files are kept in outputs/__P1__/raw, so the CSVs and the numbers can be rebuilt without the APIs.'),
      (Q.gh_made_latest?`Dữ liệu GitHub đọc tới ${ghAt(Q.gh_made_latest)} UTC (lấy lần đầu ${ghAt(Q.gh_made)} UTC). `:Q.gh_made?`Dữ liệu GitHub lấy lần đầu ${ghAt(Q.gh_made)} UTC; không ghi lại thời điểm đọc gần nhất. `:'Không có dữ liệu thô GitHub trên máy này. ')+`Báo cáo build lúc ${D.made.replace('T',' ').slice(0,16)} UTC`+(code?` với ${code.path} sha256 ${code.sha}`:'')+'. '+
        (miss.length?`Các số liệu được build lại từ CSV trong outputs/__P1__ không cần API; ${miss.length} file dữ liệu thô từ API không có trên máy này (${miss.map(x=>x.split('/').pop()).join(', ')}), nên chỉ build lại được chính các CSV khi có token Buildkite (Tái tạo, bước 1–2).`:'File thô giữ trong outputs/__P1__/raw, nên có thể build lại CSV và số liệu mà không cần gọi API.')));}

  // ---------- compact view (2026-12-03): numbers first. KPI strips and number tables stay open; charts, prose and long
  // lists go into closed <details> at the end of the section. FOLD_OPEN keeps what the reader opened across re-renders.
  const FOLD_OPEN={};
  function fold(host,nodes,key,label){nodes=nodes.filter((n,i,a)=>n&&a.indexOf(n)===i&&!n.closest('details.r11-autofold'));if(!host||!nodes.length)return null;
    const d=el('details',{class:'rd-fold r11-autofold','data-fold':key},el('summary',{},`${label} (${nodes.length})`));
    if(FOLD_OPEN[key])d.open=true;d.addEventListener('toggle',()=>{FOLD_OPEN[key]=d.open;});nodes.forEach(n=>d.append(n));host.append(d);return d;}
  const chartsOf=s=>[...s.querySelectorAll('.rd-panel')].filter(p=>p.querySelector('svg')&&!p.querySelector('table'));
  const notesOf=s=>[...s.querySelectorAll('.r11-srcl,.r11-next,.head > p.sub,.rd-panel p.sub,:scope > p.sub')];
  function compact(s,key,host){if(!s)return;fold(host||s,chartsOf(s),key+'-charts',T('Charts','Biểu đồ'));fold(s,notesOf(s),key+'-notes',T('Notes','Ghi chú'));}
  function foldAll(s,key,label){if(!s)return;fold(s,[...s.children].slice(1),key,label);}
  // ---------- GPU queue: what to fix first (capacity.json, ETL transform capacity.py). Dataviz review 2026-12-03:
  // one question per block, numbers first, every chart has a target or capacity rule and a table twin; long lists folded.
  const PR_TARGET=5;   // min, p90 wait for a GPU on the PR-fast lane (unit + smoke): the LM-1135 start gate
  function waitChart(rows){const W_=CW(),nar=NARROW(),rowH=34,ml=nar?118:250,mr=nar?70:170,mt=22,H=rows.length*rowH+mt+26,iw=W_-ml-mr;
    const mx=niceMax(Math.max(PR_TARGET*4,...rows.map(r=>Math.max(r.before||0,r.after||0)))),x=v=>ml+iw*Math.min(v,mx)/mx;
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('Wait for a GPU, p90, before and after, per suite','Chờ GPU p90 trước và sau, theo suite')});
    [0,.25,.5,.75,1].forEach(f=>{const v=mx*f,xx=x(v);svg.append(sv('line',{x1:xx,x2:xx,y1:mt-6,y2:H-22,class:'r11-grid'}));const t=sv('text',{x:xx,y:H-6,class:'r11-ax','text-anchor':'middle'});t.textContent=fmt(Math.round(v));svg.append(t);});
    const tx=x(PR_TARGET);svg.append(sv('line',{x1:tx,x2:tx,y1:mt-6,y2:H-22,class:'r11-rule'}));
    const tt=sv('text',{x:tx+4,y:mt-10,class:'r11-ax'});tt.textContent=T(`PR target ${PR_TARGET} min`,`mục tiêu PR ${PR_TARGET} phút`);svg.append(tt);
    rows.forEach((r,i)=>{const yy=mt+i*rowH+12,g=sv('g',{class:'r11-col'}),over=r.pr&&r.after!=null&&r.after>PR_TARGET;
      const tl=sv('text',{x:ml-10,y:yy+4,class:'r11-lab','text-anchor':'end'});tl.textContent=r.lab;g.append(tl);
      if(r.before!=null&&r.after!=null)g.append(sv('line',{x1:x(r.before),x2:x(r.after),y1:yy,y2:yy,stroke:'var(--text-muted)','stroke-width':2,'stroke-linecap':'round'}));
      if(r.before!=null)g.append(sv('circle',{cx:x(r.before),cy:yy,r:5,fill:'var(--text-muted)',stroke:'var(--surface-1)','stroke-width':2}));
      if(r.after!=null){g.append(sv('circle',{cx:x(r.after),cy:yy,r:6,fill:over?'var(--warn)':C1,stroke:'var(--surface-1)','stroke-width':2}));
        const tv=sv('text',{x:x(r.after),y:yy-10,class:'r11-val','text-anchor':'middle'});   // above its dot: never on the row label or the other dot
        tv.textContent=`${fmt(r.after)}${over?' ▲':''}`;g.append(tv);}
      if(r.deg!=null){const td=sv('text',{x:W_-4,y:yy+4,class:'r11-ax','text-anchor':'end'});td.textContent=T(`degraded ${fmt(r.deg)}`,`suy giảm ${fmt(r.deg)}`);g.append(td);}
      const hit=sv('rect',{x:0,y:yy-15,width:W_,height:rowH,fill:'transparent'});g.append(hit);
      hover(hit,e=>showTip(e,[[r.after==null?'—':`${fmt(r.after)} ${T('min','phút')}`,T(`after #${D.cap.split_pr}`,`sau #${D.cap.split_pr}`),over?'var(--warn)':C1],
        [r.before==null?'—':`${fmt(r.before)} ${T('min','phút')}`,T(`before #${D.cap.split_pr}`,`trước #${D.cap.split_pr}`),'var(--text-muted)'],
        [r.deg==null?'—':`${fmt(r.deg)} ${T('min','phút')}`,T('in degraded windows','trong khoảng suy giảm')]].concat(r.pr?[[`${PR_TARGET} ${T('min','phút')}`,T('PR target','mục tiêu PR')]]:[]),r.lab));
      svg.append(g);});
    return el('div',{},legend([[T(`before #${D.cap.split_pr}`,`trước #${D.cap.split_pr}`),'var(--text-muted)'],[T(`after #${D.cap.split_pr}, healthy days`,`sau #${D.cap.split_pr}, ngày bình thường`),C1],[T('▲ over the PR target','▲ vượt mục tiêu PR'),'var(--warn)']]),svg,
      tableView([[T('Suite','Suite')],[T('Before','Trước'),'r'],[T('After','Sau'),'r'],[T('Degraded','Suy giảm'),'r']],rows.map(r=>[r.lab,r.before==null?'—':fmt(r.before),r.after==null?'—':fmt(r.after),r.deg==null?'—':fmt(r.deg)])));}
  function nodeChart(days,nodes,cap,sh){const W_=CW(),nar=NARROW(),ml=nar?44:60,mr=8,rowH=104,ih=66,top=22,n=days.length,band=(W_-ml-mr)/Math.max(1,n),bw=Math.min(24,band*0.6),H=nodes.length*rowH+28;
    const mx=niceMax(Math.max(cap,...days.flatMap(d=>nodes.map(k=>(d[k]||{}).gpu_h||0)))),svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('GPU hours per day, one row per node','Giờ GPU mỗi ngày, mỗi node một hàng')});
    nodes.forEach((k,ni)=>{const y0=ni*rowH+top,y=v=>y0+ih-ih*v/mx,base=y0+ih;
      const nt=sv('text',{x:0,y:y0-8,class:'r11-lab'});nt.textContent=T(`node ${sh(k)}`,`node ${sh(k)}`);svg.append(nt);
      svg.append(sv('line',{x1:ml,x2:W_-mr,y1:base,y2:base,class:'r11-grid'}));
      svg.append(sv('line',{x1:ml,x2:W_-mr,y1:y(cap),y2:y(cap),class:'r11-rule'}));
      const ct=sv('text',{x:ml-6,y:y(cap)+4,class:'r11-ax','text-anchor':'end'});ct.textContent=fmt(cap);svg.append(ct);
      days.forEach((d,i)=>{const v=(d[k]||{}).gpu_h||0,jb=(d[k]||{}).jobs||0,xx=ml+i*band+(band-bw)/2,g=sv('g',{class:'r11-col'}),silent=(d.silent||[]).includes(k),part=NL<F.n-1&&d.day===dstr(F.n-1);   // round 5 D14: the day still filling is drawn faded and named
        if(v>0)g.append(sv('path',Object.assign({d:colPath(xx,y(v),bw,base-y(v),4),fill:C1},part?{'fill-opacity':0.35,stroke:C1,'stroke-dasharray':'3 2'}:{})));
        if(silent){const st=sv('text',{x:xx+bw/2,y:base-4,class:'r11-ax','text-anchor':'middle'});st.textContent='✖';g.append(st);}
        const hit=sv('rect',{x:ml+i*band,y:y0,width:band,height:ih,fill:'transparent'});g.append(hit);
        hover(hit,e=>showTip(e,[[`${h1(v)} GPU-h`,T(`of ${fmt(cap)} possible`,`trên ${fmt(cap)} có thể`),C1],[fmt((d[k]||{}).gpu_jobs),T('GPU jobs started','job GPU bắt đầu')],[fmt(jb),T('jobs started in all','tổng job bắt đầu')]].concat(silent?[['✖',T('no GPU job: GPUs not offered','không có job GPU: GPU không được cấp')]]:[]).concat(part?[['…',T('day still filling: not a full day','ngày chưa đủ dữ liệu: chưa phải trọn ngày')]]:[]),`${sh(k)} · ${d.day}`));
        svg.append(g);});});
    days.forEach((d,i)=>{if(i%2&&i!==n-1)return;const pt=NL<F.n-1&&d.day===dstr(F.n-1),t=sv('text',pt?{x:W_-2,y:H-6,class:'r11-ax','text-anchor':'end'}:{x:ml+i*band+band/2,y:H-6,class:'r11-ax','text-anchor':'middle'});t.textContent=d.day.slice(5)+(pt?T(' (partial)',' (chưa đủ)'):'');svg.append(t);});
    return el('div',{},legend([[T(`GPU hours used per day (rule = ${fmt(cap)}: ${D.cap.node_gpus} GPUs × 24 h)`,`Giờ GPU dùng mỗi ngày (vạch = ${fmt(cap)}: ${D.cap.node_gpus} GPU × 24 giờ)`),C1],[T('✖ no GPU job that day','✖ không có job GPU trong ngày'),'var(--text-muted)']]),svg,
      tableView([[T('Day','Ngày')]].concat(nodes.map(k=>[`${sh(k)} GPU-h`,'r'])).concat(nodes.map(k=>[`${sh(k)} ${T('jobs','job')}`,'r'])),days.map(d=>[d.day].concat(nodes.map(k=>h1((d[k]||{}).gpu_h))).concat(nodes.map(k=>fmt((d[k]||{}).jobs))))));}
  // GPU queue findings (status, finding, what to do): shown once, in "What stands out" at the top of Usage
  function capActs(){const C=D.cap;if(!C)return [];
    const N=C.nodes||[],sh=n=>String(n).replace(/^.*-(\d+)$/,'-$1'),SU=C.suites||{},A=C.abnormal||{};
    const NAME={unit:['Unit','Unit'],smoke:['Smoke','Smoke'],heavy:['Heavy (MP)','Heavy (MP)'],blend:['Blend','Blend'],weekly:['Weekly full build','Weekly full build']};
    const post=k=>(SU[k]||{}).post||{};
    // ---- 1. what to do: one row per finding, status = icon + word + colour, the number in the sentence, the lever after "Do"
    const acts=[];
    const silentRun=k=>{let d0=null;for(const d of (C.node_days||[]).slice().reverse()){if((d.silent||[]).includes(k))d0=d.day;else break;}return d0;};
    const lastND=(C.node_days||[]).slice(-1)[0]||{};
    (C.silent_now||[]).forEach(k=>{const cpu=(lastND.cpu_only||[]).includes(k),since=silentRun(k);
      acts.push(['crit',cpu?T(`Node ${sh(k)} has run no GPU job since ${since||'—'}, but it still runs CPU-only pods: its ${C.node_gpus} GPUs are gone from Kubernetes, the cluster has ${C.node_gpus} of ${C.node_gpus*N.length}.`,
                                `Node ${sh(k)} không chạy job GPU nào từ ${since||'—'}, nhưng vẫn chạy pod chỉ dùng CPU: ${C.node_gpus} GPU của nó đã biến mất khỏi Kubernetes, cụm còn ${C.node_gpus}/${C.node_gpus*N.length} GPU.`):
          T(`Node ${sh(k)} has taken no jobs since ${since||'—'}: the cluster runs on ${C.node_gpus} of ${C.node_gpus*N.length} GPUs.`,`Node ${sh(k)} không nhận job từ ${since||'—'}: cụm chỉ còn ${C.node_gpus}/${C.node_gpus*N.length} GPU.`),
        cpu?T(`On ${sh(k)}: kubectl describe node (allocatable nvidia.com/gpu), the NVIDIA device-plugin and GPU-operator pods, nvidia-smi on the host. Until it is back every GPU wait on this page is on half the GPUs.`,
              `Trên ${sh(k)}: kubectl describe node (allocatable nvidia.com/gpu), pod NVIDIA device-plugin và GPU-operator, nvidia-smi trên host. Trước khi sửa, mọi thời gian chờ GPU trên trang này là trên nửa số GPU.`):
          T('Bring the node back (kubectl get nodes; GPU operator pods). Until then every GPU wait on this page is on half the GPUs.','Khôi phục node (kubectl get nodes; pod GPU operator). Trước khi sửa, mọi thời gian chờ GPU trên trang này là trên nửa số GPU.')]);});
    if(A.fork)acts.push(['crit',T(`${fmt(A.fork)} jobs from fork PRs ran steps that are in no pipeline.yml (${h1(A.job_h)} job-hours in all, the longest ${fmt(Math.round(Math.max(...(A.jobs||[]).map(j=>j.wall_min||0))/60*10)/10)} h).`,`${fmt(A.fork)} job từ PR fork chạy step không có trong pipeline.yml nào (tổng ${h1(A.job_h)} giờ-job, dài nhất ${fmt(Math.round(Math.max(...(A.jobs||[]).map(j=>j.wall_min||0))/60*10)/10)} giờ).`),
      T('Do not let a fork PR change the steps Buildkite runs: upload pipeline.yml from the base branch, or require approval for fork builds.','Không để PR fork đổi step mà Buildkite chạy: upload pipeline.yml từ nhánh gốc, hoặc bắt duyệt build từ fork.')]);
    const pf=['unit','smoke'].map(k=>[k,post(k).wait_p90]).filter(x=>x[1]!=null),worst=pf.sort((a,b)=>b[1]-a[1])[0];
    if(worst)acts.push([worst[1]>PR_TARGET?'fix':'ok',T(`PR-fast lane: ${L(NAME[worst[0]])} waits ${fmt(worst[1])} min p90 for a GPU on healthy days (target ≤ ${PR_TARGET}); ${pf.map(([k,v])=>`${L(NAME[k])} ${fmt(v)}`).join(', ')}.`,
        `Làn PR nhanh: ${L(NAME[worst[0]])} chờ GPU ${fmt(worst[1])} phút p90 vào ngày bình thường (mục tiêu ≤ ${PR_TARGET}); ${pf.map(([k,v])=>`${L(NAME[k])} ${fmt(v)}`).join(', ')}.`),
      worst[1]>PR_TARGET?T('Give unit + smoke priority on the shared queue (LM-1135 pilot: second agent-stack + non-preempting PriorityClass). A queue name alone adds no GPU.','Ưu tiên unit + smoke trên hàng đợi chung (pilot LM-1135: agent-stack thứ hai + PriorityClass không preempt). Chỉ đổi tên queue thì không thêm GPU.'):
        T('No queue split needed for the PR lane.','Không cần tách queue cho làn PR.')]);
    const tot=['unit','smoke','heavy','blend','weekly'].reduce((a,k)=>a+(post(k).gpu_h_day||0),0),hv=post('heavy').gpu_h_day||0,full=(((C.occupancy||{}).cluster||{}).post||{}).full_pct;
    if(tot)acts.push([full!=null&&full>=10?'watch':'ok',T(`Heavy holds ${h1(hv)} of ${h1(tot)} GPU-h a day (${Math.round(100*hv/tot)}%); all ${C.node_gpus*N.length} GPUs were held ${full==null?'—':full+'%'} of the healthy time after #${C.split_pr}.`,
        `Heavy giữ ${h1(hv)}/${h1(tot)} giờ GPU mỗi ngày (${Math.round(100*hv/tot)}%); cả ${C.node_gpus*N.length} GPU bị giữ kín ${full==null?'—':full+'%'} thời gian bình thường sau #${C.split_pr}.`),
      T('The cheapest wait cut is fewer heavy GPU-hours: run the preemption_correctness reference once, fix the flaky retries (CI optimization › Proposals).','Cách giảm chờ rẻ nhất là bớt giờ GPU của heavy: chạy phần tham chiếu của preemption_correctness một lần, sửa các lần retry flaky (Tối ưu CI › Đề xuất).')]);
    return acts;}
  function rCap(){const s=sec('cap');if(!s)return;const C=D.cap;s.innerHTML='';
    if(!C){s.append(head(0,'GPU queue and capacity','Hàng đợi GPU và năng lực','No capacity data in this baseline export (capacity.json is missing).','Bản xuất baseline này không có dữ liệu năng lực (thiếu capacity.json).'));return;}
    const N=C.nodes||[],sh=n=>String(n).replace(/^.*-(\d+)$/,'-$1'),dd=t=>t?String(t).slice(5,16).replace('T',' '):'—',SU=C.suites||{},A=C.abnormal||{};
    const NAME={unit:['Unit','Unit'],smoke:['Smoke','Smoke'],heavy:['Heavy (MP)','Heavy (MP)'],blend:['Blend','Blend'],weekly:['Weekly full build','Weekly full build']};
    const post=k=>(SU[k]||{}).post||{},pre=k=>(SU[k]||{}).pre||{},deg=k=>(SU[k]||{}).degraded||{};
    s.append(head(0,'GPU queue and capacity','Hàng đợi GPU và năng lực',
      `Shared k8s GPU queue, all five pipelines, to ${dd(C.data_end)} UTC. “After” = after #${C.split_pr}, degraded windows left out.`,
      `Hàng đợi GPU k8s dùng chung, cả năm pipeline, tới ${dd(C.data_end)} UTC. “Sau” = sau #${C.split_pr}, đã bỏ các khoảng suy giảm.`));
    const tot=['unit','smoke','heavy','blend','weekly'].reduce((a,k)=>a+(post(k).gpu_h_day||0),0);
    // ---- 2. who waits (dumbbell, PR target rule)
    const wr=['unit','smoke','heavy','blend','weekly'].filter(k=>SU[k]).map(k=>({lab:L(NAME[k]),pr:k==='unit'||k==='smoke',before:pre(k).wait_p90==null?null:pre(k).wait_p90,after:post(k).wait_p90==null?null:post(k).wait_p90,deg:deg(k).wait_p90==null?null:deg(k).wait_p90}));
    s.append(panel(T('Who waits for a GPU? (p90, minutes)','Ai đang chờ GPU? (p90, phút)'),T('runnable → started, GPU jobs','runnable → started, job dùng GPU'),null,waitChart(wr)));
    // ---- 3. where the GPU hours go (ranked bars, one hue)
    const gr=['unit','smoke','heavy','blend','weekly'].filter(k=>post(k).gpu_h_day).map(k=>({lab:L(NAME[k]),v:post(k).gpu_h_day})).sort((a,b)=>b.v-a.v);
    s.append(panel(T('GPU hours by lane, per day','Giờ GPU theo lane, mỗi ngày'),T(`healthy days since the CI change · ${h1(tot)} GPU-h a day of ${fmt(C.node_gpus*N.length*24)} rented`,`các ngày bình thường từ khi đổi CI · ${h1(tot)} giờ GPU mỗi ngày trên ${fmt(C.node_gpus*N.length*24)} đã thuê`),null,
      rankBars(gr,{val:it=>it.v,lab:it=>it.lab,col:()=>C1,fmtv:it=>`${h1(it.v)} GPU-h · ${Math.round(100*it.v/tot)}%`})));
    // ---- 4. are both nodes working (small multiples, capacity rule)
    // the latest run of consecutive days only: a gap in the node data must not look like idle days on a day axis
    const ND=(()=>{const a=(C.node_days||[]).slice(-14),o=[];for(let i=a.length-1;i>=0;i--){if(o.length&&(new Date(o[0].day)-new Date(a[i].day))/864e5!==1)break;o.unshift(a[i]);}return o;})();
    if(ND.length&&N.length)s.append(panel(T('Are both nodes working? (GPU-h per day)','Cả hai node có chạy không? (giờ GPU mỗi ngày)'),T('last 14 days with node data','14 ngày gần nhất có dữ liệu node'),null,nodeChart(ND,N,C.node_gpus*24,sh)));
    // ---- 5. everything else, folded
    const PER={pre:[`before #${C.split_pr}`,`trước #${C.split_pr}`],post:[`after #${C.split_pr}`,`sau #${C.split_pr}`],degraded:['degraded','suy giảm']};
    const num=v=>el('td',{class:'num'},v==null?'—':fmt(v)),pp=(a,b)=>el('td',{class:'num'},a==null?'—':`${fmt(a)} / ${fmt(b)}`);
    const why=y=>/silent/.test(y)?T(y.replace(/^node (\S+) silent$/,(m,n)=>`node ${sh(n)} took no jobs`),y.replace(/^node (\S+) silent$/,(m,n)=>`node ${sh(n)} không nhận job`)):
      /unknown GPU/.test(y)?T('long jobs of unknown GPU size'+(/fork/.test(y)?' (fork PRs)':''),'job dài không rõ số GPU'+(/fork/.test(y)?' (PR fork)':'')):y;
    const more=[];
    more.push(panel(T('All numbers per suite','Mọi con số theo suite'),T(`days: before ${h1((C.days||{}).pre)} · after ${h1((C.days||{}).post)} · degraded ${h1((C.days||{}).degraded)}`,`số ngày: trước ${h1((C.days||{}).pre)} · sau ${h1((C.days||{}).post)} · suy giảm ${h1((C.days||{}).degraded)}`),null,
      rdTable([[T('Suite','Suite')],[T('Period','Giai đoạn')],[T('Builds / day','Build / ngày'),'r'],[T('GPU-h / day','Giờ GPU / ngày'),'r'],[T('Run p50 / p90','Chạy p50 / p90'),'r'],[T('Wait p50 / p90','Chờ p50 / p90'),'r'],[T('Waited > 5 min','Chờ > 5 phút'),'r'],[T('Peak GPUs','GPU tối đa'),'r']],
        ['unit','smoke','heavy','blend','weekly'].flatMap(k=>['pre','post','degraded'].filter(p=>(SU[k]||{})[p]).map(p=>{const x=SU[k][p];
          return el('tr',{class:p==='degraded'?'cap-bad':''},el('td',{},L(NAME[k])),el('td',{},T(...PER[p])),num(x.builds_day),num(x.gpu_h_day),pp(x.exec_p50,x.exec_p90),pp(x.wait_p50,x.wait_p90),el('td',{class:'num'},x.wait_over5==null?'—':x.wait_over5+'%'),num(x.peak_gpus));})))));
    const DG=C.degraded||[];
    more.push(panel(T('Degraded windows','Khoảng suy giảm'),T(`${fmt(DG.length)} · ${h1(DG.reduce((a,d)=>a+d.hours,0))} h`,`${fmt(DG.length)} · ${h1(DG.reduce((a,d)=>a+d.hours,0))} giờ`),null,
      rdTable([[T('From (UTC)','Từ (UTC)')],[T('To (UTC)','Đến (UTC)')],[T('Hours','Giờ'),'r'],[T('Why','Lý do')]],DG.map(d=>el('tr',{},el('td',{},dd(d.start)),el('td',{},dd(d.end)),num(d.hours),el('td',{},(d.why||[]).map(why).join(', ')))))));
    const oc=[];N.concat(['cluster']).forEach(n=>['pre','post','degraded'].forEach(p=>{const x=((C.occupancy||{})[n]||{})[p];if(!x)return;
      oc.push(el('tr',{},el('td',{},n==='cluster'?T('cluster','cả cụm'):sh(n)),el('td',{},T(...PER[p])),num(x.capacity),num(x.mean),num(x.peak),el('td',{class:'num'},x.full_pct+'%'),el('td',{class:'num'},x.over_pct+'%')));}));
    more.push(panel(T('GPUs held over time','GPU được giữ theo thời gian'),T('time-weighted','theo thời gian'),null,
      rdTable([[T('Node','Node')],[T('Period','Giai đoạn')],[T('GPUs','GPU'),'r'],[T('Mean held','Trung bình giữ'),'r'],[T('Peak','Tối đa'),'r'],[T('Time full','Thời gian đầy'),'r'],[T('Above size (data check)','Vượt cỡ (kiểm dữ liệu)'),'r']],oc)));
    const J=A.jobs||[];
    if(J.length)more.push(panel(T('Jobs outside the pipelines','Job ngoài pipeline'),T(`${fmt(A.n)} jobs · ${h1(A.job_h)} job-hours · longest first`,`${fmt(A.n)} job · ${h1(A.job_h)} giờ-job · dài nhất trước`),null,
      rdTable([[T('Started (UTC)','Bắt đầu (UTC)')],[T('Build','Build')],[T('Step label','Nhãn step')],[T('From','Nguồn')],[T('Node','Node')],[T('Ran (min)','Chạy (phút)'),'r']],
        J.slice(0,25).map(j=>el('tr',{class:j.fork?'cap-bad':''},el('td',{},dd(j.started_at)),el('td',{},j.url?el('a',{href:j.url,target:'_blank',rel:'noopener'},`${j.pipeline} #${j.build}`):`${j.pipeline} #${j.build}`),
          el('td',{},String(j.label).slice(0,60)),el('td',{},j.fork?T(`fork PR · ${j.fork_owner}`,`PR fork · ${j.fork_owner}`):(j.pr?T('PR (same repo)','PR (cùng repo)'):(j.branch||'—'))),el('td',{},j.node?sh(j.node):'—'),num(j.wall_min))))));
    const G=C.gpu_check;
    more.push(el('p',{class:'sub','data-cap':'gpu-check'},
      (G?T(`GPUs per job come from the pod specs of ${G.files.length} pipeline.yml files on ${G.ref} (${G.sha}): ${G.workloads} workloads, ${G.mismatch.length?G.mismatch.length+' mismatch(es)':'no mismatch'} with the map. `,
          `Số GPU mỗi job lấy từ pod spec của ${G.files.length} file pipeline.yml trên ${G.ref} (${G.sha}): ${G.workloads} workload, ${G.mismatch.length?G.mismatch.length+' chỗ lệch':'không lệch'} so với bảng. `):'')+
      T(`A node is counted as ${C.node_gpus} GPUs (not read from the node). Degraded = ${(C.rules||{}).silent}; or ${(C.rules||{}).long_unknown}. Per node only from 24 Nov (${fmt(C.rows_without_node)} older jobs have no node).`,
        `Mỗi node tính ${C.node_gpus} GPU (không đọc từ node). Suy giảm = node nhận dưới 5% số job GPU của 12 giờ gần nhất khi đã có ít nhất 20 job; hoặc job không rõ số GPU chạy từ 60 phút. Theo node chỉ từ 24/11 (${fmt(C.rows_without_node)} job cũ hơn không ghi node).`)));
    fold(s,more,'cap-more',T('All numbers, degraded windows, jobs outside the pipelines','Mọi con số, khoảng suy giảm, job ngoài pipeline'));
  }
  function compactAll(){
    const b=sec('baseline');if(b)compact(b,'usage',b.querySelector('.r11-gpu'));   // charts stay inside the GPU block (the GPU / CPU switch hides it)
    compact(sec('cpu'),'cpu');compact(sec('retry'),'retry');
    foldAll(sec('prs'),'prs',T('PR list','Danh sách PR'));}
  function render(){[rBaseline,rCap,rCpu,rGreen,rTrendTab,rRetry,rPrs,rTrack,rSources,rLimits,rRepro,rQuality,compactAll].forEach(f=>{try{f();}catch(e){console.error('r1130 '+f.name,e);}});}
  document.addEventListener('DOMContentLoaded',()=>{try{rSources();}catch(e){console.error('r1130 rSources',e);}});   // data blocks of later scripts (deskData, gatesData, the inventory snapshot) are filled by then
  addEventListener('rdbacklog',()=>{try{rBaseline();}catch(_){}});   // the largest lever comes from the proposals backlog (build_ops_tabs.py)
  render();addEventListener('langchange',render);
  {let nw=NARROW(),tm=0;addEventListener('resize',()=>{clearTimeout(tm);tm=setTimeout(()=>{if(NARROW()!==nw){nw=NARROW();render();}},200);});}
})();
</script>
<!-- R1130:JS:END -->
"""

CSS = r"""
/* R1130:CSS:START */
.r11-steps{margin:6px 0 12px;padding-left:20px;font-size:13px}
.r11-steps li{margin-bottom:8px}
.r11-steps code{font-size:12px}
.r11-svg{width:100%;height:auto;display:block;overflow:visible}
@media (max-width:767px){.rd-table.rd-list.r11-pp tr{grid-template-columns:minmax(0,1fr)}.rd-table.rd-list.r11-pp td.wide{font-weight:var(--fw-semibold)}
  .rd-table.rd-list.r11-pp td.num{display:flex;justify-content:space-between;gap:12px;color:var(--text-1)}.rd-table.rd-list.r11-pp td.num::before{content:attr(data-l);color:var(--text-3)}}
.r11-grid{stroke:var(--grid);stroke-width:1}
.r11-rule{stroke:var(--text-muted);stroke-width:1;stroke-dasharray:3 3}
.r11-ax{font-size:12px;fill:var(--text-3);font-variant-numeric:tabular-nums}
.r11-rl{fill:var(--text-secondary);font-weight:600}
.r11-lab{font-size:12px;fill:var(--text-primary)}
.r11-val{font-size:12px;fill:var(--text-secondary);font-variant-numeric:tabular-nums}
.r11-col.on path,.r11-col.on circle{filter:brightness(1.12)}
.r11-col rect:focus{outline:none}.r11-col rect:focus-visible{stroke:var(--text-muted);stroke-width:1}
.r11-leg{display:flex;flex-wrap:wrap;gap:14px;font-size:var(--fs-label);color:var(--text-2);margin:4px 0 6px}
.r11-leg span{display:inline-flex;align-items:center;gap:6px}.r11-leg i{width:10px;height:10px;border-radius:3px;display:inline-block}
.r11-tv{margin-top:6px;font-size:12px}.r11-tv summary{cursor:pointer;color:var(--text-secondary)}
.r11-tip{position:fixed;z-index:50;display:none;pointer-events:none;background:var(--surface-1);border:1px solid var(--border);border-radius:8px;padding:6px 9px;font-size:12px;box-shadow:0 4px 14px rgba(0,0,0,.18);max-width:300px}
.r11-tip .tt{color:var(--text-muted);margin-bottom:3px}.r11-tip .tr{display:flex;align-items:center;gap:6px}.r11-tip .tr b{color:var(--text-primary)}.r11-tip .tr span{color:var(--text-secondary)}
.r11-tip i{width:10px;height:2px;border-radius:1px;display:inline-block}
.r11-dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:middle}
.r11-cls{display:inline-flex;align-items:center;margin-right:10px;font-size:12px;white-space:nowrap}
.r11-line{font-size:12px;white-space:pre-wrap;word-break:break-word;color:var(--text-secondary)}
.r11-ctl{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:6px 0 10px;font-size:13px}
.r11-ctl input[type=search]{min-width:220px;padding:5px 8px;border:1px solid var(--border);border-radius:6px;background:var(--surface-1);color:var(--text-primary)}
.r11-ctl select{padding:4px 6px;border:1px solid var(--border);border-radius:6px;background:var(--surface-1);color:var(--text-primary)}
.r11-prs tr.r11-pr{cursor:pointer}.r11-prs tr.r11-pr.on td{background:var(--surface-2,transparent)}
.r11-x{border:1px solid var(--border);background:transparent;color:var(--text-secondary);border-radius:4px;width:20px;height:20px;line-height:16px;padding:0;cursor:pointer}
.r11-sub>td{padding:4px 0 10px 28px}.r11-head{color:var(--text-secondary);font-size:12px;margin-left:6px}
.r11-ql{margin:4px 0 12px;padding-left:18px;font-size:13px}.r11-ql li{margin-bottom:6px}
.r11-q{display:inline-block;min-width:38px;text-align:center;font-size:12px;font-weight:600;border-radius:4px;padding:0 5px;border:1px solid var(--border);color:var(--text-secondary)}
.r11-q.gap{border-left:3px solid var(--warning);color:var(--text-primary)}.r11-q.ok{border-left:3px solid var(--good)}
.r11-stat{background:var(--surface-1);border:1px solid var(--border);border-radius:10px;padding:12px 14px;min-width:0;display:flex;flex-direction:column;gap:4px}
.r11-stat.warn{border-color:var(--warning)}
.r11-stat .l{font-size:12.5px;color:var(--text-secondary);line-height:1.3}
.r11-stat .v{font-size:28px;font-weight:600;color:var(--text-primary);line-height:1.15;font-variant-numeric:tabular-nums;display:flex;align-items:baseline;gap:5px;flex-wrap:wrap}
.r11-stat .v .u{font-size:13px;font-weight:500;color:var(--text-muted)}
.r11-stat .v .tag{font-size:12px;font-weight:500;color:var(--text-secondary);border:1px solid var(--border);border-radius:999px;padding:0 7px;line-height:17px}
.r11-stat .s{font-size:12px;color:var(--text-muted);line-height:1.35}
.r11-stat .p9{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;font-size:12px;color:var(--text-muted)}
.r11-stat .p9 b{font-size:13px;font-weight:600;color:var(--text-primary);font-variant-numeric:tabular-nums}
.r11-meter{height:4px;border-radius:2px;background:color-mix(in srgb, var(--series-1) 25%, var(--surface-1));margin:3px 0 1px;overflow:hidden}
.r11-meter i{display:block;height:100%;border-radius:2px;background:var(--series-1)}
.r11-sws{display:flex;flex-wrap:wrap;gap:8px 12px;margin:4px 0 8px}
.r11-qnote{font-size:12.5px;color:var(--text-secondary);border-left:3px solid var(--border);padding:4px 10px;margin:0 0 6px;border-radius:2px}
.r11-qnote b{color:var(--text-primary)}
.r11-qnote.on{border-left-color:var(--warning);background:color-mix(in oklab,var(--warning) 12%,transparent)}
.r11-p90{stroke:var(--text-primary);stroke-dasharray:none;stroke-width:1.5}
.r11-p90t{fill:var(--text-primary);font-weight:700}
.r11-nr{display:inline-block;margin-left:6px;font-size:12px;font-weight:650;padding:0 6px;border-radius:5px;border:1px solid var(--critical);color:var(--crit-text)}
.r11-ext{float:right;margin:2px 0 0 12px}
.r11-dates{display:inline-flex;flex-wrap:wrap;align-items:center;gap:6px;color:var(--text-secondary)}
.r11-date{box-sizing:border-box;height:32px;padding:0 8px;border:1px solid var(--border-strong);border-radius:var(--r-ctl);background:var(--surface-1);color:var(--text-1);font:var(--fs-body-sm)/1 var(--font);font-variant-numeric:tabular-nums;min-width:0;max-width:150px}
.r11-date:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.r11-range{margin:0 0 16px}
.r11-rtxt b{color:var(--text-1);font-variant-numeric:tabular-nums}
/* v2 (REDESIGN_SPEC.md 5.4): the GPU · CPU usage sections are one page (no card around them), the switch hides one side */
.viz-root section.card.r11.r11-bare{background:none;border:0;box-shadow:none;padding:0;overflow:visible}
body:not([data-all="1"]) .r11-hwoff{display:none!important}
.r11-sr{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.r11-ph{margin:0 0 4px}.r11-pht{display:flex;align-items:center;flex-wrap:wrap;gap:8px 12px}.r11-pht h2{margin:0;font:600 var(--fs-title,20px)/28px var(--font)}
.r11-pht .r11-ext{float:none;margin:0 0 0 auto}
section[data-r11="baseline"] .ux-costhome{display:none}
.r11-bare .rd-panel{margin:0 0 20px}.r11-bare .rd-panel>.hd{flex-wrap:wrap;row-gap:2px}
.r11-sh{margin:4px 0 6px}.r11-sh~.r11-sh{margin-top:18px}
.r11-sws .rd-seg button.r11-sw{font-size:var(--fs-label)}
.r11-hl{margin:0 0 6px;font:var(--fs-body-lg,16px)/1.45 var(--font);color:var(--text-1);max-width:92ch}.r11-hl b{font-weight:var(--fw-semibold,600);font-variant-numeric:tabular-nums}
.r11-srcl{margin:0 0 4px;max-width:110ch;font-size:var(--fs-label);color:var(--text-3)}.r11-srcl b{font-weight:var(--fw-semibold,600)}.r11-next{margin:0 0 14px;font-size:var(--fs-body-sm);color:var(--text-1);max-width:110ch}
.r11-more{margin:12px 0 0}.r11-more>summary{cursor:pointer}.r11-queue{margin:16px 0}.r11-queue table{table-layout:fixed;width:100%}.r11-queue th:last-child,.r11-queue td.num{width:42%;white-space:normal;overflow-wrap:anywhere}.r11-queue td.wide{overflow-wrap:anywhere}
#limT td{vertical-align:top;font-size:var(--fs-body-sm)}#limT td.wide{min-width:220px;font-weight:var(--fw-semibold,600)}
.r11 .cap-alert{margin:0 0 10px;padding:8px 12px;border:1px solid var(--bad-border);border-radius:6px;font-size:var(--fs-body-sm);color:var(--text-1);max-width:110ch}
.r11 .cap-bad td{background:rgba(217,83,79,.08)}
.r11 .cap-acts{list-style:none;margin:4px 0 14px;padding:0;display:grid;gap:8px;max-width:120ch}
.r11 .cap-acts li{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;padding:10px 12px;border:1px solid var(--grid);border-radius:6px;background:var(--surface-1);font-size:var(--fs-body-sm);color:var(--text-1)}
.r11 .cap-acts li.cap-crit{border-color:var(--bad-border)}.r11 .cap-acts li.cap-fix{border-color:var(--warn-border)}.r11 .cap-acts li.cap-crit .cap-chip{color:var(--bad)}.r11 .cap-acts li.cap-fix .cap-chip{color:var(--warn)}.r11 .cap-acts li.cap-ok .cap-chip{color:var(--ok)}
.r11 .cap-chip{grid-row:span 2;align-self:start;font-weight:var(--fw-semibold,600);white-space:nowrap;color:var(--text-1)}
.r11 .cap-find{font-weight:var(--fw-semibold,600)}.r11 .cap-do{color:var(--text-2)}
@media (max-width:700px){.r11 .cap-acts li{grid-template-columns:1fr}.r11 .cap-chip{grid-row:auto}}.r11 [data-cap="gpu-check"]{margin-top:10px}
.r11[data-r11="cap"] .rd-panel{margin-top:12px}.r11[data-r11="cap"] .rd-table{display:block;overflow-x:auto}
/* overview (2026-12-04): scorecard by pillar, what stands out, small-multiple trend */
.r11-h{margin:26px 0 4px;font:var(--fw-semibold,600) var(--fs-heading,16px)/var(--lh-heading,24px) var(--font);color:var(--text-1)}
.r11-cap{margin:0 0 12px;max-width:120ch}
.r11-sc{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:var(--sp-4,16px);margin:0 0 8px;align-items:start}
.r11-pil{background:var(--surface-1);border:1px solid var(--border);border-radius:var(--r-box,8px);padding:14px 16px 4px;min-width:0}
.r11-pil h4{margin:0 0 2px;color:var(--text-2)}
.r11-m{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:end;gap:2px 10px;padding:10px 0 12px;border-top:1px solid var(--divider)}
.r11-pil h4+.r11-m{border-top:0}
.r11-m .ml{grid-column:1/-1;font-size:var(--fs-body-sm,13px);color:var(--text-2);line-height:1.3}
.r11-m .mv{font:var(--fw-semibold,600) var(--fs-title,20px)/1.2 var(--font);color:var(--text-1);font-variant-numeric:tabular-nums;white-space:nowrap;letter-spacing:-.01em}
.r11-m .mv .unit,.r11-tcv .unit{font-size:var(--fs-body-sm,13px);font-weight:var(--fw-medium,500);color:var(--text-2);letter-spacing:0}
.r11-m .md,.r11-m .mx{grid-column:1/-1;font-size:var(--fs-label,12px);line-height:1.4;color:var(--text-3);font-variant-numeric:tabular-nums}
.r11-meter{width:132px;height:14px;display:block;align-self:center}.r11-meter .trk{fill:var(--divider)}.r11-meter .ref{stroke:var(--text-1);stroke-width:1.5}
.r11-area{fill:var(--series-1);opacity:.16}.r11-deg{fill:var(--text-muted);opacity:.2}.r11-reft{fill:var(--text-3);font-size:12px}
.r11-dl{font-weight:var(--fw-semibold,600);white-space:nowrap;color:var(--text-2)}.r11-dl.good{color:var(--good)}.r11-dl.bad{color:var(--crit-text,var(--critical))}
.r11-defs{margin:0 0 4px}.r11-defs td{vertical-align:top;font-size:var(--fs-body-sm,13px)}.r11-defs td:first-child{min-width:170px}
.r11 .r11-ins{margin-top:8px}
.r11-tg{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:var(--sp-4,16px);margin:4px 0 6px}
.r11-tc{background:var(--surface-1);border:1px solid var(--border);border-radius:var(--r-box,8px);padding:12px 14px 8px;min-width:0}
.r11-tcl{font-size:var(--fs-body-sm,13px);color:var(--text-2);line-height:1.3;min-height:17px}
.r11-tcv{margin:2px 0 6px;font-size:var(--fs-body-sm,13px);color:var(--text-3);font-variant-numeric:tabular-nums;display:flex;flex-wrap:wrap;align-items:baseline;gap:0 4px}
.r11-tcv b{font:var(--fw-semibold,600) 20px/1.2 var(--font);color:var(--text-1)}.r11-tcv .r11-dl{font-size:var(--fs-label,12px);margin-left:4px}
.r11-lvl{stroke-width:1.5}.r11-lvl.b{stroke:var(--text-muted);stroke-dasharray:4 3}.r11-lvl.a{stroke:var(--text-1)}
.r11-bk{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;margin:30px 0 14px;padding-top:18px;border-top:1px solid var(--divider)}.r11-bk .r11-h{margin:0}
/* R1130:CSS:END */
"""


def put(page, start, end, block, anchor, before=True):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor) if before else page.index(anchor) + len(anchor)
    return page[:i] + ("" if before else "\n") + block.strip() + ("\n" if before else "") + page[i:]


# Known data limits: the ONE ledger (Method & data, #dataLimits). A view that depends on a limit names it once in its source
# line and links here. Fields: what is missing · since · effect on a verdict or a number · who can lift it and how (EN, VI).
LIMITS_AT = "2026-12-03"
LIMITS = [
    dict(id="dev-builds", what=["k3-unit-tests and k3-comprehensive-test have no finished build on dev", "k3-unit-tests và k3-comprehensive-test không có build nào chạy xong trên dev"],
         since=["2026-11-11", "2026-11-11"],
         effect=["After the blockers are fixed the verdict can be CANNOT TELL at best.", "Sau khi sửa hết blocker, kết luận tốt nhất cũng chỉ là CHƯA RÕ."],
         lift=["CI owner: run both pipelines on dev.", "Người phụ trách CI: chạy cả hai pipeline trên dev."]),
    dict(id="rc-gates", what=["rc gates G1–G8 are recorded by hand (Runbook Phase 3)", "Các gate rc G1–G8 được ghi tay (Runbook Giai đoạn 3)"],
         since=["always", "từ đầu"],
         effect=["The page cannot prove an rc on its own: a gate without a record reads “not recorded”.", "Trang không tự chứng minh được một rc: gate chưa ghi sẽ hiện “chưa ghi”."],
         lift=["Release manager: write the evidence link in the tracker issue.", "Release manager: ghi link bằng chứng vào issue theo dõi."]),
    dict(id="trace", what=["The Trace Agent runs by hand; its last run covers v0.5.7", "Trace Agent chạy tay; lần chạy gần nhất chỉ tới v0.5.7"],
         since=["2026-11-09", "2026-11-09"],
         effect=["No trace for 0.5.8 or 0.5.9. The trace archive is frozen, not a blocker.", "Không có trace cho 0.5.8 hay 0.5.9. Kho trace đã đóng băng, không phải blocker."],
         lift=["Owner: decide to run it per rc, or retire it.", "Owner: quyết định chạy theo từng rc, hoặc bỏ hẳn."]),
    dict(id="pr-sample", what=["PR analysis covers every open PR opened in the last 30 days, not the older open PRs{prscope}", "Phân tích PR gồm mọi PR đang mở được tạo trong 30 ngày qua, không gồm PR mở cũ hơn{prscope_vi}"],
         since=["collector setting pr_window_days (30)", "thiết lập pr_window_days của collector (30)"],
         effect=["Counts in Changes, Rebase now and the Triage inbox are of that window; overlap for older open PRs is unknown.", "Số đếm ở Thay đổi, Rebase ngay và hộp việc của Phân loại là trong khung đó; không biết phần chồng lấn của PR mở cũ hơn."],
         lift=["Engineer: raise pr_window_days, or close stale PRs.", "Kỹ sư: tăng pr_window_days, hoặc đóng các PR cũ không còn làm."]),
    dict(id="owners", what=["Most PRs have no assignee; owners of blockers and proposals come from CODEOWNERS", "Đa số PR không có assignee; người phụ trách blocker và đề xuất lấy từ CODEOWNERS"],
         since=["always", "từ đầu"],
         effect=["“Owner” is often the author, or a group of people.", "“Phụ trách” thường là tác giả, hoặc một nhóm người."],
         lift=["Team: assign owners on GitHub.", "Nhóm: gán người phụ trách trên GitHub."]),
    dict(id="proof-days", what=["The before / after proof of a CI change needs 14 days after it", "Bằng chứng trước / sau của một thay đổi CI cần 14 ngày sau thay đổi"],
         since=["2026-11-25", "2026-11-25"],
         effect=["Every CI optimization figure is “so far” until day 14 (earliest 9 Dec 2026).", "Mọi số ở Tối ưu CI là “tạm tính” cho tới ngày 14 (sớm nhất 2026-12-09)."],
         lift=["Time.", "Thời gian."]),
    dict(id="post-merge", what=["No post-merge dev build since the CI change; post-merge CPU has one 24 h sample", "Chưa có build dev sau merge kể từ thay đổi CI; CPU sau merge chỉ có một mẫu 24 giờ"],
         since=["2026-11-25", "2026-11-25"],
         effect=["6.3 GPU-h a day of the “before” side is left out of the comparison.", "6,3 giờ GPU mỗi ngày của phía “trước” bị bỏ khỏi phép so sánh."],
         lift=["Time; CI owner: let the dev pipelines run.", "Thời gian; người phụ trách CI: cho pipeline dev chạy."]),
    dict(id="gpu-scope", what=["Usage counts PR builds of k3-multiprocess-test and k3-unit-tests only; Capacity & queues adds k3-multiprocess-smoke, k3-blend-test, dev and weekly builds (xpu, amd, rbln, coordinator run on other queues and are not included)",
                               "Tiêu thụ chỉ tính build PR của k3-multiprocess-test và k3-unit-tests; Năng lực & hàng đợi thêm k3-multiprocess-smoke, k3-blend-test, build dev và weekly (xpu, amd, rbln, coordinator chạy trên hàng đợi khác, không tính)"],
         since=["by design", "theo thiết kế"],
         effect=["Usage GPU-h is lower than the shared k8s queue really carries; read Capacity & queues for the whole queue.", "giờ GPU ở tab Tiêu thụ thấp hơn tải thật của hàng đợi k8s; xem Năng lực & hàng đợi cho cả hàng đợi."],
         lift=["Engineer: move Usage onto the same five-pipeline scope.", "Kỹ sư: chuyển tab Tiêu thụ sang cùng phạm vi năm pipeline."]),
    dict(id="gpu-count", what=["{nogpu} jobs have no known GPU count: their step labels are in no pipeline.yml on origin/dev (fork PRs that changed the pipeline, one-off diagnostics). The Buildkite API does not return the pod spec a job ran with; the wait for a GPU inside a k3-unit-tests job counts as run time",
                               "{nogpu} job không rõ số GPU: nhãn step không nằm trong pipeline.yml nào trên origin/dev (PR fork đã sửa pipeline, job chẩn đoán một lần). API Buildkite không trả pod spec mà job đã chạy; thời gian chờ GPU bên trong job k3-unit-tests bị tính là thời gian chạy"],
         since=["by design", "theo thiết kế"],
         effect=["Not a small gap: some of these jobs ran 5–6 hours. They are listed with their job-hours in Capacity & queues › Jobs outside the pipelines and are never counted as 0 GPU there; the windows they ran in are left out of the CI impact numbers.",
                 "Không phải phần thiếu nhỏ: có job chạy 5–6 giờ. Chúng được liệt kê kèm giờ-job ở Năng lực & hàng đợi › Job ngoài pipeline, không bao giờ tính là 0 GPU ở đó; các khoảng chúng chạy bị loại khỏi số của CI impact."],
         lift=["CI owner: do not let a PR from a fork change the steps Buildkite runs (upload pipeline.yml from the base branch); engineer: record nvidia.com/gpu of the pod in the job meta-data.",
               "Người phụ trách CI: không để PR từ fork đổi step mà Buildkite chạy (upload pipeline.yml từ nhánh gốc); kỹ sư: ghi nvidia.com/gpu của pod vào meta-data của job."]),
    dict(id="node-size", what=["Node size is nominal (8 GPUs each, from k3_tests/weekly/README.md), not read from the nodes; CPU and memory allocatable are not collected",
                               "Cỡ node là số danh nghĩa (8 GPU mỗi node, theo k3_tests/weekly/README.md), không đọc từ node; không thu thập CPU và bộ nhớ allocatable"],
         since=["by design", "theo thiết kế"],
         effect=["“Time full” is against 8 GPUs; a wait caused by CPU or memory requests (unit asks 32 CPU / 96Gi, CPU-only smoke 256Gi) cannot be told apart from a wait for a GPU.",
                 "“Thời gian đầy” tính theo 8 GPU; không phân biệt được chờ do request CPU hay bộ nhớ (unit xin 32 CPU / 96Gi, smoke chỉ-CPU 256Gi) với chờ GPU."],
         lift=["Engineer: snapshot kubectl get nodes (allocatable) in the daily refresh.", "Kỹ sư: chụp kubectl get nodes (allocatable) trong lần làm mới hằng ngày."]),
    dict(id="gha-logs", what=["GitHub Actions logs are not read", "Không đọc log GitHub Actions"],
         since=["by design", "theo thiết kế"],
         effect=["The cause of every CPU re-run stays “unknown”.", "Nguyên nhân của mọi lần chạy lại CPU vẫn là “chưa rõ”."],
         lift=["Engineer: read the failed-step log in the etl.", "Kỹ sư: đọc log của bước lỗi trong etl."]),
    dict(id="test-inventory", what=["The test inventory is from one CI job on commit 05d8eb84", "Danh mục test lấy từ một job CI trên commit 05d8eb84"],
         since=["2026-11-06", "2026-11-06"],
         effect=["Tests added, moved or deleted later are not in the unit test explorer, the feature matrix or the change-impact counts. Each of those blocks prints the snapshot date and how far dev has moved.",
                 "Test thêm, chuyển chỗ hoặc xoá sau đó không có trong Tra cứu unit test, ma trận feature hay số đếm ở phần tác động thay đổi. Mỗi khối đó ghi ngày chụp và dev đã thay đổi bao nhiêu."],
         lift=["Engineer: rebuild cpu_tests.json in the daily refresh. It needs the log of a new green Test job, so it cannot be rebuilt offline.",
               "Kỹ sư: build lại cpu_tests.json trong lần làm mới hằng ngày. Việc này cần log của một job Test xanh mới, nên không build lại offline được."]),
    dict(id="branch-protection", what=["Branch protection of dev was read on 2026-11-09", "Branch protection của dev được đọc ngày 2026-11-09"],
         since=["2026-11-09", "2026-11-09"],
         effect=["The list of required checks is a constant. Each build compares it with the isRequired flags GitHub returns for PR checks: {reqseen}.",
                 "Danh sách check bắt buộc là hằng số. Mỗi lần build so nó với cờ isRequired mà GitHub trả về cho check của PR: {reqseen_vi}."],
         lift=["Engineer: read it in the daily sync.", "Kỹ sư: đọc nó trong lần đồng bộ hằng ngày."]),
    dict(id="workload-window", what=["GPU figures per MP workload come from the first export (2026-10-05 → 2026-11-04)", "Số GPU theo từng workload MP lấy từ bản xuất đầu tiên (2026-10-05 → 2026-11-04)"],
         since=["2026-11-04", "2026-11-04"],
         effect=["The workload table in Gates & tests is a second window; it prints its dates and is not summed with Usage.", "Bảng workload ở Gate & test là một khung thứ hai; bảng ghi rõ ngày và không cộng với tab Tiêu thụ."],
         lift=["Engineer: recompute cost_by_workload from the current window.", "Kỹ sư: tính lại cost_by_workload từ khung hiện tại."]),
    dict(id="kb", what=["Area guides and PR briefs are generated text; no proposal has been accepted by a person", "Hướng dẫn area và tóm tắt PR là văn bản sinh tự động; chưa đề xuất nào được người duyệt"],
         since=["2026-11-24", "2026-11-24"],
         effect=["Not a reviewed source: the PR drawer labels it “Generated, not reviewed”.", "Không phải nguồn đã rà soát: ngăn PR ghi nhãn “Sinh tự động, chưa rà soát”."],
         lift=["Owner of the knowledge-base workstream.", "Người phụ trách mảng knowledge base."]),
    dict(id="prep-doc", what=["No release prep document for 0.5.9; no research report yet", "Chưa có tài liệu chuẩn bị bản phát hành 0.5.9; chưa có báo cáo nghiên cứu"],
         since=["–", "–"],
         effect=["Phase 1 items are empty; the Research view is not shown.", "Các mục Giai đoạn 1 để trống; view Research không hiển thị."],
         lift=["Release manager.", "Release manager."]),
]


REQUIRED_CONST = ["DCO", "Check code quality", "buildkite/k3-multiprocess-test", "buildkite/k3-unit-tests"]   # = report_model.REQUIRED_CHECKS["names"]


def _required_seen(G, days=7):
    """E10 (review round 5): the required checks as GitHub itself flags them: isRequired on the status contexts and check runs
    of PR commits, kept when seen in the last `days` days of the fetched payload (raw/gh_checks.json). The page prints it next
    to the hand-kept list, so a change of branch protection shows up on the next build. None without the raw payload."""
    if not G:
        return None
    last = {}
    for p in G.get("prs") or []:
        for c in p.get("commit_nodes") or []:
            for x in (c.get("status") or {}).get("contexts") or []:
                if x.get("isRequired") and x.get("createdAt"):
                    last[x["context"]] = max(last.get(x["context"], ""), x["createdAt"])
            for s in (c.get("checkSuites") or {}).get("nodes") or []:
                for r in (s.get("checkRuns") or {}).get("nodes") or []:
                    t = r.get("startedAt") or r.get("completedAt")
                    if r.get("isRequired") and t:
                        last[r["name"]] = max(last.get(r["name"], ""), t)
    if not last:
        return None
    at = max(last.values())
    cut = (datetime.fromisoformat(at.replace("Z", "+00:00")) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    names = sorted(k for k, v in last.items() if v >= cut)
    return dict(names=names, at=at, days=days, same=sorted(names) == sorted(REQUIRED_CONST))


def _pr_scope():
    """E11: how many open PRs the PR analysis covers, from the collector snapshot. -> {n, total, days} or None."""
    try:
        g = (json.load(open(os.path.join(HERE, "observe_snapshot.json"), encoding="utf-8")).get("gh") or {}).get("prs_gql") or {}
        return dict(n=len(g["nodes"]), total=int(g["totalCount"]), days=g.get("window_days"))
    except (OSError, KeyError, TypeError, ValueError):
        return None


def capacity():
    """P1/capacity.json (ETL transform capacity.py) without the full pod map; None when the export has none."""
    p = os.path.join(P1, "capacity.json")
    if not os.path.exists(p):
        return None
    c = json.load(open(p, encoding="utf-8"))
    if c.get("gpu_check"):
        c["gpu_check"].pop("pod", None)
    return c


def main():
    data = analyze()
    data["cap"] = capacity()
    data["limits"], data["limits_at"] = LIMITS, LIMITS_AT
    data["pr_scope"] = _pr_scope()   # E11: the numbers of the pr-sample limit row
    # summary keys stay readable (indent 1); the per-day range data "f" is one compact line (it is 5x larger indented)
    head = json.dumps({k: v for k, v in data.items() if k != "f"}, ensure_ascii=False, indent=1)
    open(OUT, "w", encoding="utf-8").write(head[:-2] + ',\n "f": ' + json.dumps(data["f"], ensure_ascii=False, separators=(",", ":")) + "\n}")
    page = open(PAGE, encoding="utf-8").read()
    page = put(page, "/* R1130:CSS:START */", "/* R1130:CSS:END */", CSS, "@media (max-width:980px)")
    page = put(page, "<!-- R1130:HTML:START -->", "<!-- R1130:HTML:END -->", HTML, "<!-- ONBOARD:HTML:START -->")
    page = put(page, "<!-- R1130:JS:START -->", "<!-- R1130:JS:END -->", JS.replace("__P1__", P1_NAME).replace("__DATA__", json.dumps({k: v for k, v in data.items() if k != "prs"}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")), "</body>")
    open(PAGE, "w", encoding="utf-8").write(page)
    g, c, t, r = data["gpu"], data["cpu"], data["ttg"], data["retry"]
    print(f"r1130: {data['window']} GPU {g['gpu_h']} GPU-h ({g['prs']} PRs); CPU {c['job_h']} CPU-h ({c['prs']} PRs); "
          f"time to green p50 {t['all']['p50']} h p90 {t['all']['p90']} h ({t['green']}/{t['n']}); ran again {r['n']} ({r['gpu_h']} GPU-h, {r['cpu_h']} CPU-h); PR rows {len(data['prs'])}")


if __name__ == "__main__":
    main()
