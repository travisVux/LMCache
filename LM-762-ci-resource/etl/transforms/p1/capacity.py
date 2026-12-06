"""Step 2b: GPU capacity, per-suite queue and node health from jobs_all_30d.csv + jobs_extra_30d.csv -> capacity.json.
Runs in the P1 folder after build_jobs_table.py. Python stdlib only.

What it answers (CI Baseline > Usage > Capacity & queues, and the CI impact tab):
  suites     unit / smoke / heavy / blend / weekly, before and after #6731 (and inside degraded windows): builds per day,
             job run time, queue wait (runnable -> started), GPU-h per day, peak GPUs held at the same time
  nodes      per UTC day and node: jobs started, GPU-h; a node that starts no job while the other is busy is "silent"
  occupancy  per node: GPUs held over time (mean, peak, share of time full); time above the node size = a data check
  degraded   windows when the cluster was not the normal two nodes: a silent node, or long jobs of unknown size
             (the CI impact tab leaves them out of the after window and shows them on their own)
  gpu_check  GPU count per workload in build_jobs_table.GPU against the pod specs of the pipeline.yml files on origin/dev
  abnormal   jobs that ran on the GPU queue with a label that no pipeline.yml on origin/dev has (abnormal_jobs.json)

GPU counts are per step from pod specs (pipeline.yml), not read from the pod that ran: the Buildkite API does not return
the pod spec of a job. A job whose label is not in any pipeline.yml has an unknown size: it is listed, never counted as 0.
"""
import bisect
import collections
import csv
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from build_jobs_table import GPU, parse_label

SPLIT = "2026-11-24T11:19:05Z"          # #6731 merged: k3-multiprocess-smoke on every PR, heavy bypassed
NODE_GPUS = 8                           # nominal GPUs per node (k3_tests/weekly/README.md: 16 on two nodes); not read from the node
SILENT_WIN_H, SILENT_MIN_JOBS, SILENT_SHARE = 12, 20, 0.05   # a node silent = <5% of the GPU-job starts of the last 12 h while >=20 started
LONG_ODD_MIN = 60                       # a job of unknown size that ran this long makes its window degraded
PIPES = [".buildkite/k3_tests/unit/pipeline.yml", ".buildkite/k3_tests/multiprocess/pipeline.yml",
         ".buildkite/k3_tests/multiprocess/smoke-pipeline.yml", ".buildkite/k3_tests/blend/pipeline.yml"]
SUITE_OF = {"k3-unit-tests": "unit", "k3-multiprocess-smoke": "smoke", "k3-multiprocess-test": "heavy", "k3-blend-test": "blend"}
SUITES = ["unit", "smoke", "heavy", "blend", "weekly"]
GPU_RX = re.compile(r'nvidia\.com/gpu"?\s*:\s*"?(\d+)')


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def pct(v, p):
    v = sorted(x for x in v if x is not None)
    if not v:
        return None
    k = (len(v) - 1) * p
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return round(v[f] + (v[c] - v[f]) * (k - f), 1)


# ------------------------------------------------------------------ pod specs on origin/dev
def yaml_steps(text):
    """[(label, gpus)] of every step: nvidia.com/gpu in the step, or in the anchor its podSpec points to; else 0.
    An anchor can be top level (x-pod-1gpu: &pod-1gpu) or inside a step (podSpec: &pod-2gpu): its block is every
    following line indented deeper than the line that defines it."""
    lines, anchors = text.splitlines(), {}
    for i, ln in enumerate(lines):
        m = re.search(r":\s*&([\w-]+)\s*$", ln)
        if not m:
            continue
        ind, g = len(ln) - len(ln.lstrip()), 0
        for ln2 in lines[i + 1:]:
            if not ln2.strip() or ln2.strip().startswith("#"):
                continue
            if len(ln2) - len(ln2.lstrip()) <= ind:
                break
            mg = GPU_RX.search(ln2)
            if mg:
                g = int(mg.group(1))
                break
        anchors[m.group(1)] = g
    out = []
    for i, ln in enumerate(lines):
        m = re.match(r'^(\s*)- label:\s*["\']?(.*?)["\']?\s*$', ln)
        if not m:
            continue
        ind, g = len(m.group(1)), None
        for ln2 in lines[i + 1:]:
            s = ln2.strip()
            if not s or s.startswith("#"):
                continue
            if len(ln2) - len(ln2.lstrip()) <= ind:
                break
            mg, ma = GPU_RX.search(ln2), re.search(r"podSpec:\s*[*&]([\w-]+)", ln2)
            if mg:
                g = int(mg.group(1))
                break
            if ma:
                g = anchors.get(ma.group(1), 0)
                break
        out.append((m.group(2), g or 0))
    return out


def norm_label(label):
    fill = {"inference_engine": "vllm", "request_transport": "grpc", "mode": "lmcache_driven", "async_scheduling": "0"}
    return re.sub(r"\{\{\s*matrix\.(\w+)\s*\}\}", lambda m: fill.get(m.group(1), "x"), label)


def gpu_check():
    clone = Path.cwd().resolve().parents[3] / "third_party" / "LMCache"
    if not (clone / ".git").exists():
        return None
    ref = "origin/dev"
    sha = subprocess.run(["git", "-C", str(clone), "rev-parse", "--short=10", ref], capture_output=True, text=True).stdout.strip()
    pod = collections.defaultdict(set)
    for p in PIPES:
        txt = subprocess.run(["git", "-C", str(clone), "show", f"{ref}:{p}"], capture_output=True, text=True, encoding="utf-8").stdout
        for label, g in yaml_steps(txt):
            if label.startswith((":test_tube: Verify", ":pushpin:", ":pipeline:", ":fast_forward:")):
                continue
            pod[parse_label(norm_label(label))[0]].add(g)
    both = sorted(set(pod) & set(GPU))
    return dict(ref=ref, sha=sha, files=PIPES, workloads=len(pod),
                mismatch=[dict(workload=w, map=GPU[w], pod_spec=sorted(pod[w])) for w in both if GPU[w] not in pod[w]],
                not_in_map=sorted(set(pod) - set(GPU)), map_only=sorted(set(GPU) - set(pod) - {"docker_e2e"}),
                pod={w: sorted(v) for w, v in pod.items()})


# ------------------------------------------------------------------ time helpers
def merge(iv):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def overlap(iv, a, b):
    return sum(max(timedelta(0), min(b, y) - max(a, x)).total_seconds() for x, y in iv) / 86400


def inside(iv, t):
    return any(x <= t < y for x, y in iv)


def timeline(rows):
    ev = []
    for r in rows:
        if r["g"] and r["sa"] and r["fa"] and r["fa"] > r["sa"]:
            ev += [(r["sa"], r["g"]), (r["fa"], -r["g"])]
    ev.sort()
    T, V, cur = [], [], 0
    for t, d in ev:
        cur += d
        if T and T[-1] == t:
            V[-1] = cur
        else:
            T.append(t)
            V.append(cur)
    return T, V


def busy_dist(TV, spans):
    """time-weighted {GPUs held: seconds} over the spans [(a, b)]"""
    T, V = TV
    h = collections.Counter()
    for a, b in spans:
        i = bisect.bisect_right(T, a) - 1
        cur, t0, j = (V[i] if i >= 0 else 0), a, i + 1
        while j < len(T) and T[j] < b:
            h[cur] += (T[j] - t0).total_seconds()
            t0, cur, j = T[j], V[j], j + 1
        h[cur] += (b - t0).total_seconds()
    return h


def spans_minus(a, b, iv):
    """[a, b) minus the intervals iv"""
    out, t = [], a
    for x, y in merge([(max(a, x), min(b, y)) for x, y in iv if y > a and x < b]):
        if x > t:
            out.append((t, x))
        t = max(t, y)
    if t < b:
        out.append((t, b))
    return out


# ------------------------------------------------------------------ main
def main():
    rows = []
    for fn in ("jobs_all_30d.csv", "jobs_extra_30d.csv"):
        if os.path.exists(fn):
            rows += list(csv.DictReader(open(fn, encoding="utf-8")))
    odd = json.load(open("abnormal_jobs.json", encoding="utf-8")) if os.path.exists("abnormal_jobs.json") else []
    chk = gpu_check()
    known_wl = set(chk["pod"]) | set(GPU) if chk else set(GPU)
    for r in rows:
        r["sa"], r["fa"], r["ra"], r["bc"] = ts(r["started_at"]), ts(r["finished_at"]), ts(r["runnable_at"]), ts(r["build_created"])
        r["g"] = int(r["gpus"]) if r["gpus"] not in ("", None) else None
        r["wait"] = (r["sa"] - r["ra"]).total_seconds() / 60 if r["sa"] and r["ra"] else None
        r["exec"] = (r["fa"] - r["sa"]).total_seconds() / 60 if r["sa"] and r["fa"] else None
        r["suite"] = "weekly" if r["branch"] == "ci-weekly-full" else SUITE_OF.get(r["pipeline"], "other")
    ran = [r for r in rows if r["sa"]]
    t0 = min(r["ra"] or r["bc"] for r in rows)
    end = max(r["sa"] for r in ran)
    split = ts(SPLIT)
    cnt = collections.Counter(r["node"] for r in ran if r["node"])
    nodes = sorted(n for n, c in cnt.items() if c >= 100)

    # ---- degraded windows: silent node (hourly, trailing 12 h) and long jobs of unknown size
    starts = sorted((r["sa"], r["node"]) for r in ran if r["g"])
    S = [t for t, _ in starts]
    bad, why = [], collections.defaultdict(set)
    h = t0.replace(minute=0, second=0, microsecond=0) + timedelta(hours=SILENT_WIN_H)
    while h <= end + timedelta(hours=1):
        i, j = bisect.bisect_left(S, h - timedelta(hours=SILENT_WIN_H)), bisect.bisect_left(S, h)
        win = [n for _, n in starts[i:j]]
        c = collections.Counter(win)
        if len(win) >= SILENT_MIN_JOBS and sum(c[n] for n in nodes) >= 0.8 * len(win) and len(nodes) >= 2:
            quiet = [n for n in nodes if c[n] <= SILENT_SHARE * len(win)]
            if quiet:
                bad.append((h - timedelta(hours=1), h))
                for n in quiet:
                    why[(h - timedelta(hours=1))].add(f"node {n} silent")
        h += timedelta(hours=1)
    for o in odd:
        if (o.get("wall_min") or 0) >= LONG_ODD_MIN and o.get("started_at") and o.get("finished_at"):
            a, b = ts(o["started_at"]), ts(o["finished_at"])
            bad.append((a, b))
            why[a].add("long jobs of unknown GPU size" + (" (fork PRs)" if o.get("fork") else ""))
    deg = merge(bad)
    degraded = []
    for a, b in deg:
        w = sorted(set().union(*[v for k, v in why.items() if a <= k < b] or [set()]))
        degraded.append(dict(start=iso(a), end=iso(min(b, end)), hours=round((min(b, end) - a).total_seconds() / 3600, 1), why=w))

    # ---- periods: before / after #6731, degraded windows taken out of both and shown on their own
    P = {"pre": spans_minus(t0, split, deg), "post": spans_minus(split, end, deg), "degraded": [(max(a, t0), min(b, end)) for a, b in deg]}
    days = {k: sum((b - a).total_seconds() for a, b in v) / 86400 for k, v in P.items()}

    def period(t):
        if t is None:
            return None
        if inside(deg, t):
            return "degraded"
        return "pre" if t < split else "post"
    for r in rows:
        r["period"] = period(r["ra"] or r["bc"])

    suites = {}
    for s in SUITES:
        for p in P:
            G = [r for r in ran if r["suite"] == s and r["period"] == p]
            if not G or days[p] < 0.04:
                continue
            gj = [r for r in G if r["g"]]
            cj = [r for r in G if r["g"] == 0]
            w = [r["wait"] for r in gj if r["wait"] is not None]
            hist = busy_dist(timeline(G), [(min(r["sa"] for r in G), max(r["fa"] or r["sa"] for r in G))])   # the suite's own jobs, whole run
            suites.setdefault(s, {})[p] = dict(
                builds_day=round(len({(r["pipeline"], r["build_number"]) for r in G}) / days[p], 1),
                pr_builds_day=round(len({(r["pipeline"], r["build_number"]) for r in G if r["is_pr"] == "1"}) / days[p], 1),
                jobs=len(G), gpu_jobs=len(gj),
                exec_p50=pct([r["exec"] for r in G if r["state"] in ("passed", "failed")], .5),
                exec_p90=pct([r["exec"] for r in G if r["state"] in ("passed", "failed")], .9),
                wait_p50=pct(w, .5), wait_p90=pct(w, .9), wait_over5=round(100 * sum(x > 5 for x in w) / len(w)) if w else None,
                cpu_wait_p90=pct([r["wait"] for r in cj if r["wait"] is not None], .9) if cj else None,
                gpu_h_day=round(sum((r["exec"] or 0) * r["g"] for r in gj) / 60 / days[p], 1),
                peak_gpus=max((k for k, v in hist.items() if v > 0), default=0),
                shapes=dict(collections.Counter(str(r["g"]) for r in gj)))

    # ---- occupancy per node and for the cluster (time-weighted)
    occ = {}
    for n in nodes + ["cluster"]:
        TV = timeline([r for r in ran if (r["node"] == n) or (n == "cluster")])
        cap = NODE_GPUS * (len(nodes) if n == "cluster" else 1)
        for p, sp in P.items():
            sp2 = [(max(a, ts("2026-11-24T00:00:00Z")), b) for a, b in sp if b > ts("2026-11-24T00:00:00Z")] if n != "cluster" else sp
            hd = busy_dist(TV, sp2) if sp2 else collections.Counter()
            tot = sum(hd.values())
            if not tot:
                continue
            occ.setdefault(n, {})[p] = dict(mean=round(sum(k * v for k, v in hd.items()) / tot, 2), peak=max(k for k, v in hd.items() if v > 0),
                                            full_pct=round(100 * sum(v for k, v in hd.items() if k >= cap) / tot, 1),
                                            over_pct=round(100 * sum(v for k, v in hd.items() if k > cap) / tot, 2), capacity=cap)

    # ---- per node per UTC day (days with node data)
    # jobs = every job started on the node; gpu_jobs = the ones that need a GPU. A node that still runs CPU-only pods but
    # no GPU job has lost its GPUs in Kubernetes (device plugin / GPU operator), not the node itself.
    daily = collections.defaultdict(lambda: {n: [0, 0.0, 0] for n in nodes})
    seen = collections.Counter()
    for r in ran:
        day = r["sa"].strftime("%Y-%m-%d")
        seen[(day, bool(r["node"]))] += 1
        if r["node"] in nodes and r["g"] is not None:
            d = daily[day][r["node"]]
            d[0] += 1
            d[1] += (r["exec"] or 0) * r["g"] / 60
            d[2] += 1 if r["g"] else 0
    node_days = []
    for d in sorted(daily)[-28:]:
        if seen[(d, True)] < 0.8 * (seen[(d, True)] + seen[(d, False)]):
            continue   # most jobs of that day have no node recorded: a per-node bar would look like an idle node
        v = daily[d]
        tg = sum(x[2] for x in v.values())
        node_days.append(dict(day=d, **{n: dict(jobs=v[n][0], gpu_jobs=v[n][2], gpu_h=round(v[n][1], 1)) for n in nodes},
                              silent=[n for n in nodes if tg >= SILENT_MIN_JOBS and v[n][2] <= SILENT_SHARE * tg],
                              cpu_only=[n for n in nodes if v[n][0] > 0 and v[n][2] == 0]))
    no_node = sum(1 for r in ran if not r["node"])
    last = end - timedelta(hours=SILENT_WIN_H)
    c = collections.Counter(r["node"] for r in ran if r["g"] and r["sa"] >= last)
    tot = sum(c.values())
    silent_now = [n for n in nodes if tot >= SILENT_MIN_JOBS and c[n] <= SILENT_SHARE * tot]
    last_start = {n: iso(max(r["sa"] for r in ran if r["node"] == n)) for n in nodes}

    # ---- abnormal jobs: label in no pipeline.yml on origin/dev (and no GPU count)
    def label_known(o):
        return parse_label(o["label"])[0] in known_wl
    ab = [o for o in odd if not label_known(o)]
    ab_h = round(sum(o.get("wall_min") or 0 for o in ab) / 60, 1)

    out = dict(made=iso(datetime.now(timezone.utc)), data_start=iso(t0), data_end=iso(end), split=SPLIT, split_pr=6731,
               node_gpus=NODE_GPUS, nodes=nodes, days={k: round(v, 2) for k, v in days.items()},
               rules=dict(silent=f"a node starting <{int(SILENT_SHARE * 100)}% of the GPU jobs of the last {SILENT_WIN_H} h while >={SILENT_MIN_JOBS} started",
                          long_unknown=f"a job of unknown GPU size running >= {LONG_ODD_MIN} min",
                          scope="all builds of k3-unit-tests, k3-multiprocess-smoke, k3-multiprocess-test, k3-blend-test (PR and dev); weekly = branch ci-weekly-full"),
               degraded=degraded, suites=suites, occupancy=occ, node_days=node_days, silent_now=silent_now, last_start=last_start,
               rows_without_node=no_node, rows_ran=len(ran), gpu_check=chk,
               abnormal=dict(n=len(ab), job_h=ab_h, fork=sum(1 for o in ab if o.get("fork")),
                             owners=dict(collections.Counter(o.get("fork_owner") or "-" for o in ab).most_common(8)),
                             jobs=[dict(o, workload=parse_label(o["label"])[0]) for o in sorted(ab, key=lambda o: -(o.get("wall_min") or 0))[:60]]))
    tmp = "capacity.json.tmp"
    json.dump(out, open(tmp, "w", encoding="utf-8"), indent=1)
    os.replace(tmp, "capacity.json")
    print(f"capacity.json: {len(ran)} jobs ran, nodes {nodes}, degraded {len(degraded)} window(s) "
          f"({sum(d['hours'] for d in degraded):.0f} h), silent now {silent_now or '-'}, abnormal {len(ab)} jobs ({ab_h} job-h), "
          f"gpu map mismatches {len(chk['mismatch']) if chk else 'n/a'}")


if __name__ == "__main__":
    main()
