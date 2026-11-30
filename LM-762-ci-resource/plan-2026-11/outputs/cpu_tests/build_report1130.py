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
    for r in tt:
        for k in ("dco_min", "quality_min", "unit_min", "mp_min", "all_green_min", "wait_for_full_label_min", "mp_exec_min", "mp_queue_min", "merge_after_green_min", "pr_open_to_merge_h"):
            r[k] = f(r[k])
        r["cpu_min"] = max(r["dco_min"], r["quality_min"]) if r["dco_min"] is not None and r["quality_min"] is not None else None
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
    return dict(made=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), window=window, since=since, until=until, days=days, repo=WIN["repo"], p1=P1_NAME, lake_since=lake_since(),
                gpu=gpu, cpu=cpu, ttg=ttg, merges=merges, retry=retry, prs=prow, commits=com, quality=quality, track=track, hist=hist,
                cls=CLS, base=dict(gpu_build_p50=r1(pct([v for v in gpu_pr.values()], .5)), **build_gpu), f=F_)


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
        meta[r["pr"]] = [r["author"], (r["merged"] or "")[:10], r1(t["all_green_min"] / 60) if t and t["all_green_min"] is not None else None, t["commit"] if t else ""]
    for p in list(prg) + list(cpr):
        meta.setdefault(p[0], ["", "", None, ""])
    return dict(d0=since[:10], n=days, S=list(S), pl=PL, gpu=gpu, cpu=cpu, retry=retry, meta=meta,
                merged=sorted((p for p in merged_prs if p), key=int))


HTML = r"""
<!-- R1130:HTML:START -->
<section class="card ops r11" data-view="r1130" data-tab="baseline" data-r11="baseline"></section>
<section class="card ops r11" data-view="r1130" data-tab="cpu" data-r11="cpu"></section>
<section class="card ops r11" data-view="r1130" data-tab="baseline" data-r11="retry" id="waste"></section>
<section class="card ops r11" data-view="r1130" data-tab="baseline" data-r11="prs" id="perPr"></section>
<section class="card ops r11" data-view="r1130" data-tab="green" data-r11="green"></section>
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
  const C1='var(--seq-4)',C2='var(--seq-2)',C3='var(--series-3)',CN='var(--text-muted)';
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
     [x90,`p90 ${Hs.p90} ${unit}`,x90>W_-LW?'end':'start',near?30:14,' r11-p90']].forEach(([xx,lab,anc,yy,p9])=>{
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
  function rankBars(items,{val,lab,col,fmtv,detail,kinds}){const W_=1000,rowH=26,ml=200,mr=detail?440:140,bh=14,H=items.length*rowH+6,mx=Math.max(...items.map(val),0.1),iw=W_-ml-mr;
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img'});
    items.forEach((it,i)=>{const yy=i*rowH+6,w=Math.max(2,iw*val(it)/mx),g=sv('g',{class:'r11-col'});
      const tl=sv('text',{x:ml-8,y:yy+bh-2,class:'r11-lab','text-anchor':'end'});tl.textContent=lab(it);g.append(tl);
      g.append(sv('path',{d:barPath(ml,yy,w,bh,4),fill:col(it)}));
      const tv=sv('text',{x:ml+w+6,y:yy+bh-2,class:'r11-val'});tv.textContent=fmtv(it);g.append(tv);
      if(detail){const td=sv('text',{x:W_-4,y:yy+bh-2,class:'r11-ax','text-anchor':'end'});td.textContent=detail(it);g.append(td);}
      const hit=sv('rect',{x:0,y:yy-5,width:W_,height:rowH,fill:'transparent'});g.append(hit);hover(hit,e=>{g.classList.add('on');showTip(e,[[fmtv(it),lab(it),col(it)]].concat(detail?[[detail(it),'']]:[]));});hit.addEventListener('pointerleave',()=>g.classList.remove('on'));svg.append(g);});
    return el('div',{},kinds?legend(kinds):null,svg);}
  // median -> p90 dumbbell per row (one hue, two shades) on a log axis: the rows span minutes to days
  function rangeBars(rows,unit){const W_=1000,rowH=32,ml=230,mr=130,H=rows.length*rowH+34,iw=W_-ml-mr,lo=0.05,hiV=Math.max(1,...rows.map(r=>r.p90||0)),hi=Math.pow(10,Math.ceil(Math.log10(hiV))),
      x=v=>ml+iw*(Math.log10(Math.max(lo,Math.min(v,hi)))-Math.log10(lo))/(Math.log10(hi)-Math.log10(lo)),DK=C1,LT='color-mix(in srgb, var(--series-1) 45%, var(--text-muted))';
    const tl=v=>v<1?`${Math.round(v*60)} ${T('min','phút')}`:`${fmt(v)} ${unit}`;
    const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('Median and p90 per step, log scale','Trung vị và p90 theo bước, thang log')});
    [0.1,1,10,100,1000].filter(v=>v<=hi).forEach(v=>{const xx=x(v);svg.append(sv('line',{x1:xx,x2:xx,y1:4,y2:H-24,class:'r11-grid'}));const t=sv('text',{x:xx,y:H-8,class:'r11-ax','text-anchor':'middle'});t.textContent=tl(v);svg.append(t);});
    rows.forEach((r,i)=>{const yy=i*rowH+16,g=sv('g',{class:'r11-col'});const tlab=sv('text',{x:ml-12,y:yy+4,class:'r11-lab','text-anchor':'end'});tlab.textContent=L(r.label);g.append(tlab);
      if(r.p50==null){const t=sv('text',{x:ml,y:yy+4,class:'r11-ax'});t.textContent=T('no data','không có dữ liệu');g.append(t);svg.append(g);return;}
      g.append(sv('line',{x1:x(r.p50),x2:x(r.p90),y1:yy,y2:yy,stroke:LT,'stroke-width':4,'stroke-linecap':'round'}));
      g.append(sv('circle',{cx:x(r.p90),cy:yy,r:6,fill:LT,stroke:'var(--surface-1)','stroke-width':2}));
      g.append(sv('circle',{cx:x(r.p50),cy:yy,r:6,fill:DK,stroke:'var(--surface-1)','stroke-width':2}));
      const tv=sv('text',{x:W_-4,y:yy+4,class:'r11-val','text-anchor':'end'});tv.textContent=`${tl(r.p50)} → ${tl(r.p90)}`;g.append(tv);
      const hit=sv('rect',{x:0,y:yy-rowH/2,width:W_,height:rowH,fill:'transparent'});g.append(hit);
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
  const RG={a:Math.max(0,F.n-30),b:F.n-1,p:'30'};   // WP-C (content plan 2.1 / 4.6): default = the last 30 days; CI cost and its 44-day window are gone
  try{const s=JSON.parse(localStorage.getItem('r11range')||'null');   // this viewer's last choice (a preset follows the newest data)
    if(s&&s.p&&s.p!=='custom'){RG.p=s.p;RG.a=s.p==='all'?0:Math.max(0,F.n-(+s.p||30));RG.b=F.n-1;}
    else if(s&&s.p==='custom'){const a=dix(s.a),b=dix(s.b);if(!isNaN(a)&&!isNaN(b)){RG.b=Math.max(0,Math.min(b,F.n-1));RG.a=Math.max(0,Math.min(a,RG.b));RG.p='custom';}}}catch(_){}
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
  const applyHW=()=>{const g=document.querySelector('section[data-r11="baseline"] .r11-gpu'),c=sec('cpu');if(g)g.classList.toggle('r11-hwoff',HW!=='gpu');if(c)c.classList.toggle('r11-hwoff',HW!=='cpu');
    document.querySelectorAll('.r11-hw [data-k]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.k==='hw'+HW)));};
  addEventListener('viewchange',e=>{const d=e.detail||{};if(d.v==='r1130'&&d.t==='baseline'&&d.sub){HW=d.sub==='cpu'?'cpu':'gpu';applyHW();}});
  function rangeBar(withHw){const n=F.n,PRE=[['7','Last 7 d','7 ngày qua'],['14','Last 14 d','14 ngày qua'],['30','Last 30 d','30 ngày qua'],['all','All','Tất cả']];
    const set=(a,b,p)=>{RG.a=Math.max(0,Math.min(a,n-1));RG.b=Math.max(RG.a,Math.min(b,n-1));RG.p=p;X=compute();renderRange();
      try{localStorage.setItem('r11range',JSON.stringify({p,a:dstr(RG.a),b:dstr(RG.b)}));}catch(_){}};
    const btn=([k,en,vi])=>el('button',{type:'button',class:'r11-rp'+(RG.p===k?' on':''),'aria-pressed':String(RG.p===k),'data-k':'p'+k,onclick:()=>set(k==='all'?0:n-(+k),n-1,k)},T(en,vi));
    const inp=(k,v,lab,fn)=>el('input',{type:'date',class:'r11-date','data-k':k,min:F.d0,max:dstr(n-1),value:dstr(v),'aria-label':lab,
      onchange:e=>{const i=dix(e.target.value);if(!isNaN(i))fn(i);}});
    const hwb=(k,lab)=>el('button',{type:'button','aria-pressed':String(HW===k),'data-k':'hw'+k,onclick:()=>{HW=k;applyHW();}},lab);
    return el('div',{class:'r11-range rd-ctl',role:'group','aria-label':withHw?T('Controls for this tab','Điều khiển của tab này'):T('Time range for this tab','Khoảng thời gian của tab này')},
      withHw?el('span',{class:'rd-seg r11-hw',role:'group','aria-label':T('Hardware','Phần cứng')},hwb('gpu','GPU · Buildkite'),hwb('cpu','CPU · GitHub Actions')):null,
      el('span',{class:'rd-seg'},PRE.map(btn)),
      el('span',{class:'r11-dates'},inp('from',RG.a,T('From (UTC day)','Từ (ngày UTC)'),i=>set(i,Math.max(i,RG.b),'custom')),' – ',
        inp('to',RG.b,T('To (UTC day, included)','Đến (ngày UTC, tính cả ngày này)'),i=>set(Math.min(RG.a,i),i,'custom'))),
      el('span',{class:'sp'}),
      el('span',{class:'r11-rtxt meta'},el('b',{},X.W),` · ${T(`${X.days} ${X.days===1?'day':'days'}`,`${X.days} ngày`)} · `,
        T(`data ${F.d0} → ${dstr(n-1)} (UTC)`,`dữ liệu ${F.d0} → ${dstr(n-1)} (UTC)`)));}
  function renderRange(){const a=document.activeElement,k=a&&a.dataset?a.dataset.k:null,sc=a&&a.closest?a.closest('section[data-r11]'):null;
    rBaseline();rCpu();rRetry();rPrs();rGreen();window.R11X=X;dispatchEvent(new Event('r11range'));
    if(k&&sc){const t=sc.querySelector(`.r11-range [data-k="${k}"]`);if(t)t.focus();}}

  // ================= GPU · CPU usage (v2, REDESIGN_SPEC.md 5.4): page head + one controls bar + one KPI strip per hardware
  function rBaseline(){const s=sec('baseline');if(!s)return;const G=X.gpu,C=X.cpu,MP=G.pipes['k3-multiprocess-test'],U=G.pipes['k3-unit-tests'];
    s.classList.add('r11-bare');
    const end=X.W.split(' → ')[1]||'',B=(window.RDBACKLOG||{}).top;
    // headline first: both totals in hours, one window (the controls bar below changes it)
    s.replaceChildren(pageHead(T('Usage','Mức dùng'),null,null),
      el('p',{class:'r11-hl','data-r11h':'usage'},RG.p==='custom'?T(`${X.days} days to ${end}: `,`${X.days} ngày tới ${end}: `):T(`Last ${X.days} days (to ${end}): `,`${X.days} ngày qua (tới ${end}): `),el('b',{},`${r0(G.gpu_h)} ${UG()}`),T(` (${r0(G.gpu_h_day)} a day) · `,` (${r0(G.gpu_h_day)} mỗi ngày) · `),
        el('b',{},`${r0(C.job_h)} ${UC()}`),T(` (${r0(C.job_h_day)} a day)`,` (${r0(C.job_h_day)} mỗi ngày)`),T(` for PR CI: ${fmt(G.prs)} PRs on GPU, ${fmt(C.prs)} on CPU.`,` cho CI của PR: ${fmt(G.prs)} PR trên GPU, ${fmt(C.prs)} trên CPU.`)),
      srcLine(T(`Buildkite + GitHub Actions · ${X.W} (UTC) · GPU: k3-multiprocess-test and k3-unit-tests only · CPU-h = hours of GitHub Actions jobs, one runner each (not core-hours) · `,
        `Buildkite + GitHub Actions · ${X.W} (UTC) · GPU: chỉ k3-multiprocess-test và k3-unit-tests · giờ CPU = số giờ job GitHub Actions, mỗi job một runner (không phải giờ-core) · `),jump('r1130','method','dataLimits',T('data limits →','giới hạn dữ liệu →'))),
      nextLine(B?T(`largest lever: ${B.title[0]}, about ${B.h} ${B.unit[0]} a day (estimate). `,`đòn bẩy lớn nhất: ${B.title[1]}, khoảng ${B.h} ${B.unit[1]} mỗi ngày (ước tính). `):T('pick the change that frees the most hours. ','chọn thay đổi giải phóng nhiều giờ nhất. '),
        B&&B.owner?T(`Owner: ${B.owner}. `,`Phụ trách: ${B.owner}. `):null,jump('obs','impact','proposals',T('CI optimization › Proposals →','Tối ưu CI › Đề xuất →'))));
    s.append(rangeBar(true));
    const P=[MP,U],row=(lab,fn)=>el('tr',{},el('td',{class:'wide'},lab),...P.map(p=>el('td',{class:'num','data-l':L(p.name)},fn(p))));
    const pr=o=>o&&o.p50!=null?`${fmt(o.p50)} · p90 ${fmt(o.p90)}`:'—';
    const body=el('div',{class:'r11-gpu'},el('h3',{class:'r11-sr'},T('GPU usage · Buildkite','Mức dùng GPU · Buildkite')),
      el('div',{class:'rd-kpis'},
        kpi(T('PR GPU time','GPU của PR'),'d',big(G.gpu_h),UG(),[el('b',{},big(G.gpu_h_day)),T(' a day · MP + unit',' mỗi ngày · MP + unit')]),
        kp90((G.views||{}).merged?G.views.merged.stats:G.gpu_pr,UG(),T('GPU per merged PR','GPU mỗi PR đã merge'),'d',T('run time until merge','thời gian chạy tới khi merge')),
        kpi(T('Cancelled jobs','Job bị huỷ'),'d',big(G.cancel_gpu_h),UG(),T('new push or fast-fail; not counted as retries','push mới hoặc fast-fail; không tính là chạy lại'))),
      panel(T('PR GPU hours per day','giờ GPU của PR theo ngày'),T('first try and retried attempts, UTC days','lần chạy đầu và lần chạy lại, theo ngày UTC'),null,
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
      el('div',{class:'rd-kpis'},
        kpi(T('CPU time','Thời gian CPU'),'m',big(C.job_h),UC(),[el('b',{},big(C.job_h_day)),T(` a day · ${fmt(C.jobs)} job attempts in ${fmt(C.runs)} runs`,` mỗi ngày · ${fmt(C.jobs)} lần chạy job trong ${fmt(C.runs)} run`)]),
        kp90((C.views||{}).merged?C.views.merged.stats:C.job_pr,UC(),T('CPU per merged PR','CPU mỗi PR đã merge'),'m',T('run time until merge','thời gian chạy tới khi merge'))),
      panel(T('CPU hours per day','giờ CPU theo ngày'),T('GitHub Actions jobs on PR commits (one job = one runner); skipped jobs left out','Job GitHub Actions trên commit của PR (một job = một runner); bỏ job bị skip'),null,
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
  function rGreen(){const s=sec('green');if(!s)return;const G=D.ttg,M=D.merges,XG=X.gpu,XC=X.cpu;
    const cmp=k=>(G.comps||[]).find(c=>c.key===k)||{},LB=cmp('wait_for_full_label_min'),MPc=cmp('mp_min');
    s.replaceChildren(el('div',{class:'head'},el('h2',{},T('Speed: last push → green','Tốc độ: từ push cuối tới xanh'))),
      el('p',{class:'r11-hl','data-r11h':'speed'},T('Last push → green: median ','Push cuối → xanh: trung vị '),el('b',{},`${fmt(G.all.p50)} ${T('h','giờ')}`),', p90 ',el('b',{},`${fmt(G.all.p90)} ${T('h','giờ')}`),'. ',
        LB.p90!=null?T(`Most of the p90 is the wait for the full label (p90 ${fmt(LB.p90)} h), not CI.`,`Phần lớn p90 là thời gian chờ nhãn full (p90 ${fmt(LB.p90)} giờ), không phải CI.`):null),
      srcLine(T(`Buildkite + GitHub Actions · ${W} (UTC) · ${fmt(G.n)} PRs merged into dev · time to green = last push of the PR → all 4 required checks green on that commit (DCO, Check code quality, k3-unit-tests, k3-multiprocess-test).`,
        `Buildkite + GitHub Actions · ${W} (UTC) · ${fmt(G.n)} PR merge vào dev · thời gian từ push tới xanh = lần push cuối của PR → cả 4 check bắt buộc xanh trên commit đó (DCO, Check code quality, k3-unit-tests, k3-multiprocess-test).`)),
      nextLine(T(`${G.label_share}% of PRs got the full label after the last push (${G.label_n} of ${G.green}): a person was the wait. Owner: the maintainer who adds the label. `,`${G.label_share}% PR được gắn nhãn full sau lần push cuối (${G.label_n} trên ${G.green}): thứ phải chờ là con người. Phụ trách: maintainer gắn nhãn. `),
        jump('obs','impact','proposals',T('Proposal: start the MP suite when the cheap checks are green →','Đề xuất: chạy bộ MP ngay khi các check rẻ đã xanh →'))),
      el('p',{class:'meta','data-r11h':'speed-def'},T('CI optimization uses another clock: push → GitHub Actions checks green (lint and tests, no GPU check), per push, in minutes. The two numbers answer different questions and are not compared.',
        'Tối ưu CI dùng một thước đo khác: push → các check GitHub Actions xanh (lint và test, không có check GPU), tính theo từng lần push, đơn vị phút. Hai con số trả lời hai câu hỏi khác nhau và không so với nhau.')));
    s.append(el('h3',{},T('Where the time goes (from the last push, hours)','Thời gian đi đâu (tính từ lần push cuối, giờ)')),rangeBars(G.comps,T('h','giờ')));
    s.append(el('div',{class:'ops-kpis'},
      mtile(G.no_label,T('h','giờ'),T('Last push → green, full label already on','Push cuối → xanh, đã có nhãn full')),
      mtile(G.open_to_merge,T('h','giờ'),T('PR opened → merged','PR mở → merge')),
      tile(G.not_green.length,'',T('Merged without all green','Merge khi chưa xanh đủ'),G.not_green.map(x=>'#'+x.pr+' ('+x.missing+')').join(', ')||null,G.not_green.length?'warn':'')));
    // queue wait: the one home of every queue number (GPU agents and GitHub runners), in the Usage window
    {const P=[XG.pipes['k3-multiprocess-test'],XG.pipes['k3-unit-tests']],pr=(o,u)=>o&&o.p50!=null?`${fmt(o.p50)} · p90 ${fmt(o.p90)} ${u}`:'—',mn=T('min','phút'),hh=T('h','giờ');
      const gw=((XG.wait_views||{}).merged||{}).stats,cw=((XC.wait_views||{}).merged||{}).stats,r=(a,b,c)=>el('tr',{},el('td',{class:'wide'},a),el('td',{class:'num'},b),el('td',{},c));
      s.append(el('div',{class:'rd-panel r11-queue',id:'queue'},el('div',{class:'hd'},el('h3',{},T('Queue wait','Thời gian chờ queue')),el('span',{class:'meta'},T(`median · p90 · window ${X.W}`,`trung vị · p90 · khung ${X.W}`))),
        el('div',{class:'bd tbl'},rdTable([[T('Where the wait is','Chờ ở đâu')],[T('Wait','Chờ'),'r'],[T('What it is','Là gì')]],[
          ...P.map(p=>r(T(`GPU agent · ${L(p.name)}`,`Agent GPU · ${L(p.name)}`),pr(p.job_queue,mn),T('one job: ready to run → started','một job: sẵn sàng chạy → bắt đầu'))),
          r(T('GPU agent · per merged PR','Agent GPU · mỗi PR đã merge'),pr(gw,hh),T('all jobs of the PR until merge; overlapping waits count once','mọi job của PR tới khi merge; các khoảng chờ chồng nhau tính một lần')),
          XC.queue_cq?r(T('GitHub runner · Check code quality','Runner GitHub · Check code quality'),pr(XC.queue_cq,mn),T('one job: created → started','một job: tạo → bắt đầu')):null,
          cw?r(T('GitHub runner · per merged PR','Runner GitHub · mỗi PR đã merge'),pr(cw,hh),T('all jobs of the PR until merge; overlapping waits count once','mọi job của PR tới khi merge; các khoảng chờ chồng nhau tính một lần')):null].filter(Boolean))),
        el('div',{class:'bd'},el('p',{class:'meta'},T('k3-unit-tests also waits for a free GPU inside the job (up to 60 min); Buildkite counts that as run time, so its queue looks short.','k3-unit-tests còn chờ GPU trống ngay trong job (tối đa 60 phút); Buildkite tính phần đó là thời gian chạy, nên queue của nó trông ngắn.')),
          el('details',{class:'r11-tv'},el('summary',{},T('Queue per merged PR: distribution','Chờ queue mỗi PR đã merge: phân bố')),
            el('div',{class:'label-caps r11-sh'},T('GPU agent','Agent GPU')),costChart(XG.wait_views,hh,T('Hours per PR with a job waiting for an agent','Số giờ mỗi PR có job chờ agent'),['Queue time','Thời gian chờ queue'],null),
            XC.wait_views?el('div',{class:'label-caps r11-sh'},T('GitHub runner','Runner GitHub')):null,XC.wait_views?costChart(XC.wait_views,hh,T('Hours per PR with a job waiting for a runner','Số giờ mỗi PR có job chờ runner'),['Queue time','Thời gian chờ queue'],null):null))));}
    s.append(el('h3',{style:'margin-top:14px'},T('Last push → green, per PR','Push cuối → xanh, theo từng PR')),histChart(G.hist,T('h','giờ'),T('Hours from the last push to all required checks green','Số giờ từ lần push cuối tới mọi check bắt buộc xanh')));
    // merges per week / month
    const WK=M.weeks||[];
    if(WK.length){const mx=niceMax(Math.max(...WK.map(w=>w.n))),W_=1000,H=190,ml=40,mr=8,mt=12,mb=30,iw=W_-ml-mr,ih=H-mt-mb,band=iw/WK.length,bw=Math.min(28,band*0.6),y=v=>mt+ih-ih*v/mx;
      const svg=sv('svg',{viewBox:`0 0 ${W_} ${H}`,class:'r11-svg',role:'img','aria-label':T('PRs merged per week','PR merge mỗi tuần')});
      [0,.5,1].forEach(f=>{const v=mx*f,yy=y(v);svg.append(sv('line',{x1:ml,x2:W_-mr,y1:yy,y2:yy,class:'r11-grid'}));const t=sv('text',{x:ml-6,y:yy+4,class:'r11-ax','text-anchor':'end'});t.textContent=fmt(Math.round(v));svg.append(t);});
      const inW=k=>k>=D.window[0].slice(0,10)&&k<=D.window[1];
      WK.forEach((w,i)=>{const x=ml+i*band+(band-bw)/2,h=ih*w.n/mx,g=sv('g',{class:'r11-col'});
        if(h>0)g.append(sv('path',{d:colPath(x,y(w.n),bw,h,4),fill:w.partial?'var(--text-muted)':(inW(w.k)?C1:C3)}));
        const hit=sv('rect',{x:ml+i*band,y:mt,width:band,height:ih,fill:'transparent'});g.append(hit);
        hover(hit,e=>showTip(e,[[`${w.n}`,T('PRs merged','PR merge')],[`${h1(w.p50)} h · p90 ${h1(w.p90)} h`,T('open → merge, median · p90','mở → merge, trung vị · p90')]].concat(w.partial?[[T('partial week','tuần chưa đủ'),'']]:[]),T('week of ','tuần từ ')+w.k));
        const t=sv('text',{x:x+bw/2,y:H-12,class:'r11-ax','text-anchor':'middle'});t.textContent=w.k.slice(5);svg.append(t);
        const tv=sv('text',{x:x+bw/2,y:y(w.n)-4,class:'r11-val','text-anchor':'middle'});tv.textContent=w.n;g.append(tv);svg.append(g);});
      s.append(el('h3',{style:'margin-top:14px'},T('PRs merged per week (and how long they were open)','PR merge mỗi tuần (và mở bao lâu)')),
        legend([[T('week inside the window','tuần trong khung'),C1],[T('week outside the window','tuần ngoài khung'),C3],[T('partial week','tuần chưa đủ'),'var(--text-muted)']]),svg,
        tableView([[T('Week of','Tuần từ')],[T('Merged','Merge'),'r'],[T('Open → merge median (h)','Mở → merge trung vị (giờ)'),'r'],[T('p90 (h)','p90 (giờ)'),'r']],WK.map(w=>[w.k+(w.partial?' *':''),w.n,h1(w.p50),h1(w.p90)])));}
    if((M.months||[]).length)s.append(el('details',{class:'r11-tv'},el('summary',{},T('Per month','Theo tháng')),table([[T('Month','Tháng')],[T('PRs merged','PR merge'),'r'],[T('Open → merge, h (median · p90)','Mở → merge, giờ (trung vị · p90)'),'r']],
      M.months.map(m=>el('tr',{},el('td',{},m.k+(m.partial?T(' (partial)',' (chưa đủ tháng)'):'')),el('td',{class:'r'},fmt(m.n)),el('td',{class:'r'},`${h1(m.p50)} · p90 ${h1(m.p90)}`))))));
    s.append(el('details',{class:'r11-tv'},el('summary',{},T('How the times are read','Cách đọc các mốc thời gian')),src(`Push time is not exposed by GitHub for every push, so the last push = the first check suite or Buildkite build created on the PR's last commit. Green = first success of each required check on that commit; Buildkite green = the first passed build finish (status context when no build is in the window). Merges per week / month: report_data.json (${M.start} → ${M.end}, merged PRs, by merge time UTC, weeks start on Monday).`,
      `GitHub không trả thời điểm push cho mọi lần push, nên lần push cuối = check suite hoặc build Buildkite đầu tiên tạo trên commit cuối của PR. Xanh = lần thành công đầu tiên của từng check bắt buộc trên commit đó; Buildkite xanh = lúc build đạt đầu tiên kết thúc (dùng status context khi không có build trong khung). Merge theo tuần / tháng: report_data.json (${M.start} → ${M.end}, PR đã merge, theo giờ merge UTC, tuần bắt đầu thứ Hai).`)));}

  // ================= 4 · Retry
  function rRetry(){let s=sec('retry');if(!s)return;const W=X.W,R=X.retry;
    const NV0=R.never||{},CX=X.cpu;
    s.replaceChildren(el('div',{class:'head'},el('h2',{},T('Waste: work that ran again','Lãng phí: việc phải chạy lại'))),
      el('p',{class:'r11-hl','data-r11h':'waste'},T('Failed first tries cost ','Lần chạy đầu bị lỗi tốn '),el('b',{},`${big(R.gpu_h)} ${UG()}`),T(` (${R.share_gpu}% of PR GPU) and `,` (${R.share_gpu}% GPU của PR) và `),el('b',{},`${big(R.cpu_h)} ${UC()}`),
        T(` in ${X.days} days. `,` trong ${X.days} ngày. `),NV0.gpu_h!=null?T(`${big(NV0.gpu_h)} GPU-h went to ${fmt(NV0.chains)} work items that never passed.`,`${big(NV0.gpu_h)} giờ GPU rơi vào ${fmt(NV0.chains)} việc không lần nào đạt.`):null),
      srcLine(T(`Buildkite job retries, new builds of the same commit, GitHub Actions re-runs · ${W} (UTC) · ${fmt(R.n)} cases · cause not read for GitHub Actions (its logs are not read).`,
        `Retry job Buildkite, build mới cho cùng commit, re-run GitHub Actions · ${W} (UTC) · ${fmt(R.n)} ca · không đọc nguyên nhân với GitHub Actions (không đọc log của nó).`)),
      nextLine(T('stop the automatic retry when the log shows a config or test failure: it fails the same way every time. Owner: CODEOWNERS of the pipeline file. ','tắt tự động retry khi log cho thấy lỗi config hoặc lỗi test: lần nào cũng lỗi y như vậy. Phụ trách: CODEOWNERS của file pipeline. '),
        jump('obs','impact','proposals',T('CI optimization › Proposals →','Tối ưu CI › Đề xuất →'))));
    s.append(el('div',{class:'ops-kpis'},
      tile(R.gpu_h,'GPU-h',T('GPU lost to failed first tries','GPU mất vì lần đầu lỗi'),T(`run time only; the same ${fmt(R.queue_jobs)} failed first tries also waited ${fmt(R.gpu_h_queue_add)} h in the queue (wall clock, no GPU held) · ${R.share_gpu}% of PR GPU · ${fmt(R.per_day_gpu)} GPU-h per day`,`chỉ thời gian chạy; cùng ${fmt(R.queue_jobs)} lần chạy đầu bị lỗi đó còn chờ queue ${fmt(R.gpu_h_queue_add)} giờ (giờ thực, không giữ GPU) · ${R.share_gpu}% GPU của PR · ${fmt(R.per_day_gpu)} giờ GPU mỗi ngày`),'warn'),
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

  // ================= Method & data · known data limits (the one ledger: each limit has one full row here)
  function rLimits(){const s=sec('limits');if(!s)return;const LM=D.limits||[],Q=D.quality||{};
    const fill=t=>String(t).replace('{nogpu}',fmt(Q.bk_jobs_without_gpu_count||0));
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
      [T('Range','Khoảng'),T(`Synced range ${D.window.join(' → ')} (${D.days} days, UTC). Buildkite: build created_at in the range. GitHub Actions: workflow (check suite) created in the range. Merged PRs: merged_at in the range.`,`Khoảng đồng bộ ${D.window.join(' → ')} (${D.days} ngày, UTC). Buildkite: created_at của build nằm trong khoảng. GitHub Actions: workflow (check suite) tạo trong khoảng. PR merge: merged_at nằm trong khoảng.`)],
      [T('Counted (GPU)','Phạm vi tính (GPU)'),T('Every job of the PR on k3-multiprocess-test and k3-unit-tests, all builds and retries. Not counted: other Buildkite pipelines (xpu-mp-test, amd-mp-test, k3-blend-test, …) and builds before the range start.','Mọi job của PR trên k3-multiprocess-test và k3-unit-tests, mọi build và lần chạy lại. Không tính: pipeline Buildkite khác (xpu-mp-test, amd-mp-test, k3-blend-test, …) và build trước đầu khoảng.')],
      [T('Merged PRs vs All PRs','PR đã merge vs Mọi PR'),T('Merged = PRs merged in the range that ran at least one job, cost counted until merge. All = every PR with a build in the range.','Đã merge = PR merge trong khoảng có ít nhất một job, chi phí tính tới khi merge. Mọi PR = mọi PR có build trong khoảng.')],
      ['p50 / p90',T('Median (p50) = half the values at or below; p90 = 9 in 10 at or below (what the costly PRs pay). Not averages: a few very costly PRs would pull an average up.','Trung vị (p50) = một nửa giá trị bằng hoặc thấp hơn; p90 = 9/10 bằng hoặc thấp hơn (mức PR tốn nhiều phải trả). Không dùng trung bình: vài PR rất tốn sẽ kéo trung bình lên.')],
      [T('PR build','Build PR'),T('A Buildkite build of k3-multiprocess-test or k3-unit-tests with a pull_request. Dev pushes and nightlies are left out.','Build Buildkite của k3-multiprocess-test hoặc k3-unit-tests có pull_request. Bỏ push dev và nightly.')],
      [T('Required checks','Check bắt buộc'),T('DCO, Check code quality, buildkite/k3-unit-tests, buildkite/k3-multiprocess-test (GitHub isRequired = true on the PRs of the window).','DCO, Check code quality, buildkite/k3-unit-tests, buildkite/k3-multiprocess-test (GitHub isRequired = true trên các PR trong khung).')],
      [T('Execution','Thời gian chạy'),T('Job start → job end. Buildkite: started_at → finished_at. GitHub: check run startedAt → completedAt.','Job bắt đầu → job xong. Buildkite: started_at → finished_at. GitHub: startedAt → completedAt của check run.')],
      [T('Queue','Chờ queue'),T('Buildkite: runnable_at → started_at (waiting for an agent). GitHub: job created_at → started_at from the REST jobs API (waiting for a runner; for a job with needs:, created_at is when its last dependency finished), matched to the check run by run id + job name + start time. Per PR: the waits of all its jobs merged as time intervals (overlaps count once: 20 jobs waiting the same 30 min = 30 min), wall-clock hours, no GPU factor.','Buildkite: runnable_at → started_at (chờ agent). GitHub: created_at → started_at của job từ REST jobs API (chờ runner; với job có needs:, created_at là lúc job phụ thuộc cuối xong), khớp với check run theo run id + tên job + giờ bắt đầu. Mỗi PR: các khoảng chờ của mọi job được gộp theo thời gian (chồng nhau chỉ tính một lần: 20 job cùng chờ 30 phút = 30 phút), giờ thật, không nhân số GPU.')],
      [T('GPU-h (GPU hours)','giờ GPU'),T('Run minutes × GPUs the job asks for (pod limit nvidia.com/gpu in pipeline.yml) ÷ 60. Derived, not read from a meter. Jobs with no known GPU count are left out (see the data limits).','Số phút chạy × số GPU job yêu cầu (pod limit nvidia.com/gpu trong pipeline.yml) ÷ 60. Là số suy ra, không đọc từ đồng hồ đo. Job không rõ số GPU bị bỏ (xem giới hạn dữ liệu).')],
      [T('CPU-h (CPU hours)','giờ CPU'),T('Hours of GitHub Actions jobs, one runner each. It is job time, not core-hours.','Số giờ job GitHub Actions, mỗi job một runner. Đây là thời gian job, không phải giờ-core.')],
      [T('Measured / derived','Đo được / suy ra'),T('A number is counted directly from the CI data unless its card says "derived" (computed from another number).','Một con số được đếm trực tiếp từ dữ liệu CI, trừ khi thẻ ghi "suy ra" (tính từ số khác).')],
      ['k3',T('The Buildkite GPU cluster that runs the required GPU checks.','Cụm GPU Buildkite chạy các check GPU bắt buộc.')],
      ['k3-multiprocess-test (MP)',T('Required end-to-end GPU tests; on a PR they start only after a maintainer adds the full label.','Test GPU end-to-end bắt buộc; ở PR chỉ chạy sau khi maintainer gắn nhãn full.')],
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
    s.append(src((Q.gh_made?`GitHub data read ${Q.gh_made.replace('T',' ').slice(0,16)} UTC. `:'GitHub raw payload not on this host. ')+`Report built ${D.made.replace('T',' ').slice(0,16)} UTC`+(code?` with ${code.path} sha256 ${code.sha}`:'')+'. '+
        (miss.length?`The numbers are rebuilt from the CSVs in outputs/__P1__ without the APIs; ${miss.length} raw API payloads are not on this host (${miss.map(x=>x.split('/').pop()).join(', ')}), so the CSVs themselves can only be rebuilt with the Buildkite token (Reproduce, steps 1–2).`:'Raw files are kept in outputs/__P1__/raw, so the CSVs and the numbers can be rebuilt without the APIs.'),
      (Q.gh_made?`Dữ liệu GitHub đọc lúc ${Q.gh_made.replace('T',' ').slice(0,16)} UTC. `:'Không có dữ liệu thô GitHub trên máy này. ')+`Báo cáo build lúc ${D.made.replace('T',' ').slice(0,16)} UTC`+(code?` với ${code.path} sha256 ${code.sha}`:'')+'. '+
        (miss.length?`Các số liệu được build lại từ CSV trong outputs/__P1__ không cần API; ${miss.length} file dữ liệu thô từ API không có trên máy này (${miss.map(x=>x.split('/').pop()).join(', ')}), nên chỉ build lại được chính các CSV khi có token Buildkite (Tái tạo, bước 1–2).`:'File thô giữ trong outputs/__P1__/raw, nên có thể build lại CSV và số liệu mà không cần gọi API.')));}

  function render(){rBaseline();rCpu();rGreen();rRetry();rPrs();rTrack();rLimits();rRepro();rQuality();}
  addEventListener('rdbacklog',()=>{try{rBaseline();}catch(_){}});   // the largest lever comes from the proposals backlog (build_ops_tabs.py)
  render();addEventListener('langchange',render);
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
.r11-more{margin:12px 0 0}.r11-more>summary{cursor:pointer}.r11-queue{margin:16px 0}
#limT td{vertical-align:top;font-size:var(--fs-body-sm)}#limT td.wide{min-width:220px;font-weight:var(--fw-semibold,600)}
/* R1130:CSS:END */
"""


def put(page, start, end, block, anchor, before=True):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor) if before else page.index(anchor) + len(anchor)
    return page[:i] + ("" if before else "\n") + block.strip() + ("\n" if before else "") + page[i:]


# Known data limits: the ONE ledger (Method & data, #dataLimits). A view that depends on a limit names it once in its source
# line and links here. Fields: what is missing · since · effect on a verdict or a number · who can lift it and how (EN, VI).
LIMITS_AT = "2026-11-29"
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
    dict(id="pr-sample", what=["PR analysis covers every open PR opened in the last 30 days, not the older open PRs", "Phân tích PR gồm mọi PR đang mở được tạo trong 30 ngày qua, không gồm PR mở cũ hơn"],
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
    dict(id="gpu-scope", what=["GPU-h counts k3-multiprocess-test and k3-unit-tests only (xpu, amd, rbln, blend, coordinator pipelines are not included)", "giờ GPU chỉ tính k3-multiprocess-test và k3-unit-tests (không gồm pipeline xpu, amd, rbln, blend, coordinator)"],
         since=["by design", "theo thiết kế"],
         effect=["Total GPU use is higher than Usage shows.", "Tổng mức dùng GPU cao hơn số ở Mức dùng."],
         lift=["Engineer: add the pipelines to the etl.", "Kỹ sư: thêm các pipeline đó vào etl."]),
    dict(id="gpu-count", what=["{nogpu} jobs have no known GPU count; the wait for a GPU inside a k3-unit-tests job counts as run time", "{nogpu} job không rõ số GPU; thời gian chờ GPU bên trong job k3-unit-tests bị tính là thời gian chạy"],
         since=["by design", "theo thiết kế"],
         effect=["A small undercount of GPU-h; the queue of k3-unit-tests looks short.", "giờ GPU bị đếm thiếu một ít; queue của k3-unit-tests trông ngắn."],
         lift=["Engineer: read the GPU count from the pod spec of each job.", "Kỹ sư: đọc số GPU từ pod spec của từng job."]),
    dict(id="gha-logs", what=["GitHub Actions logs are not read", "Không đọc log GitHub Actions"],
         since=["by design", "theo thiết kế"],
         effect=["The cause of every CPU re-run stays “unknown”.", "Nguyên nhân của mọi lần chạy lại CPU vẫn là “chưa rõ”."],
         lift=["Engineer: read the failed-step log in the etl.", "Kỹ sư: đọc log của bước lỗi trong etl."]),
    dict(id="test-inventory", what=["The test inventory is from one CI job on commit 05d8eb84", "Danh mục test lấy từ một job CI trên commit 05d8eb84"],
         since=["2026-11-06", "2026-11-06"],
         effect=["Tests added later are not in the Test explorer.", "Test thêm sau đó không có trong Test explorer."],
         lift=["Engineer: rebuild cpu_tests.json in the daily refresh.", "Kỹ sư: build lại cpu_tests.json trong lần làm mới hằng ngày."]),
    dict(id="branch-protection", what=["Branch protection of dev was read on 2026-11-09", "Branch protection của dev được đọc ngày 2026-11-09"],
         since=["2026-11-09", "2026-11-09"],
         effect=["The list of required checks may be out of date.", "Danh sách check bắt buộc có thể đã cũ."],
         lift=["Engineer: read it in the daily sync.", "Kỹ sư: đọc nó trong lần đồng bộ hằng ngày."]),
    dict(id="workload-window", what=["GPU figures per MP workload come from the first export (2026-10-05 → 2026-11-04)", "Số GPU theo từng workload MP lấy từ bản xuất đầu tiên (2026-10-05 → 2026-11-04)"],
         since=["2026-11-04", "2026-11-04"],
         effect=["The workload table in Gates & tests is a second window; it prints its dates and is not summed with Usage.", "Bảng workload ở Gate & test là một khung thứ hai; bảng ghi rõ ngày và không cộng với Mức dùng."],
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


def main():
    data = analyze()
    data["limits"], data["limits_at"] = LIMITS, LIMITS_AT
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
