"""Browser-free test of the PR -> E2E trace and of the related-PR signals of the PR drawer (round 6).

Part 1  FIXTURES (invented rows, marked FIXTURE): the pure functions of pr_trace.py.
        one-feature and multi-feature PRs, CPU / GPU mapping, every result state (passed, flaky, failed, cancelled, running,
        skipped, ran on an older commit, not run, no data, no test mapped), a related PR with and without evidence,
        a cited CI build with and without a named workload.
Part 2  REAL DATA: pr_inspector.json against the job CSVs, read again here with a second, independent implementation.
        - every job result of every PR is recomputed from the CSV rows and compared
        - every test of the feature -> test table is a known workload with a CPU / GPU count
        - the owner's cases: #6928 fault_tolerance flaky in build 7326 (1 GPU), #6928 <-> #7182 (the fix names build 7326),
          #6417 <-> #6424 related by feature with no shared file and k3-blend-test "not run" on both, #7071 and #7069
          weak (not related), #6432 related to #6424 by code (remove_chunks)
Ends with the list of states that only a fixture covers today (no real row in the export).

  python -I -X utf8 check_pr_trace.py        exit 1 on any failure
"""
import csv
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pr_trace as PT  # noqa: E402

BAD = []


def ok(cond, what):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        BAD.append(what)


def job(label, state, retries=0, retried=False, pipeline="k3-multiprocess-test", build=100, commit="aaaaaaaa11", workload=None,
        created="2026-12-01T00:00:00Z", gpus="1", pr="1"):
    """FIXTURE: one Buildkite job row with the columns the builder reads."""
    return dict(pipeline=pipeline, build_number=str(build), pr=pr, commit=commit, build_created=created, label=label,
                workload=workload or label, gpus=gpus, state=state, retried=str(retried), retries_count=str(retries),
                runnable_at=f"2026-12-01T00:0{retries}:00Z", started_at="")


def part1():
    print("PART 1 · fixtures (invented rows)")
    S = PT.label_state
    ok(S([job("a", "passed")]) == ("pass", 0), "one job passed -> pass")
    ok(S([job("a", "failed", 0, True), job("a", "passed", 1)]) == ("flaky", 1), "failed, then passed on retry 1 -> flaky")
    ok(S([job("a", "passed", 1), job("a", "failed", 0, True)]) == ("flaky", 1), "the same two rows in the other order -> flaky (order comes from retries_count)")
    ok(S([job("a", "failed", 0, True), job("a", "failed", 1)])[0] == "fail", "failed, failed again on retry -> fail (not flaky)")
    ok(S([job("a", "timed_out")])[0] == "fail", "timed out -> fail")
    ok(S([job("a", "failed", 0, True), job("a", "canceled", 1)])[0] == "fail", "failed, retry cancelled -> fail")
    ok(S([job("a", "canceled")])[0] == "cancel" and S([job("a", "waiting_failed")])[0] == "cancel", "cancelled / waiting_failed -> cancel")
    ok(S([job("a", "broken")])[0] == "skip", "Buildkite 'broken' -> skipped by the pipeline")
    ok(S([job("a", "reserved")])[0] == "run" and S([job("a", "running")])[0] == "run", "reserved / running -> run")
    B = PT.build_states([job("vllm / w / grpc", "passed", workload="w"), job("sglang / w / grpc", "failed", 0, True, workload="w"),
                         job("sglang / w / grpc", "passed", 1, workload="w"), job("x", "passed")])
    ok(B["w"] == ["flaky", 3, 1] and B["x"] == ["pass", 1, 0], "a workload takes the worst state of its labels (one label flaky -> flaky)")

    rows = [job("a", "passed", commit="1111111100", build=10, created="2026-12-01T00:00:00Z"),
            job("a", "failed", commit="2222222200", build=11, created="2026-12-02T00:00:00Z"),
            job("a", "passed", commit="2222222200", build=12, created="2026-12-02T01:00:00Z")]
    r = PT.job_results(rows, "22222222")
    ok(r["hk"] == 1 and r["b"] == {"k3-multiprocess-test": 12} and r["w"]["k3-multiprocess-test"]["a"][0] == "pass", "head commit: the newest build of each pipeline on it")
    r = PT.job_results(rows, "33333333")
    ok(r["w"] == {} and r["osha"] == "22222222" and r["old"]["k3-multiprocess-test"]["a"][0] == "pass", "head has no rows -> 'old' = the newest commit that has rows")
    r = PT.job_results(rows, None)
    ok(r["hk"] == 0 and r["sha"] == "22222222", "no head in the snapshot -> the newest built commit, flagged hk = 0")
    ok(PT.job_results([], "22222222") is None, "no rows -> no record (the page prints 'no result data')")

    # trace table: one feature, several features, CPU / GPU, every state
    D = dict(areas=dict(blend=dict(F=["F13"]), datapath=dict(F=["F04", "F05"]), vllm=dict(F=["F01"]), coord=dict(F=["F09"])),
             fe=dict(F13=[["k3-blend-test", "blend_compat", 1], ["k3-blend-test", "blend_coordinator_match", 1]],
                     F05=[["k3-multiprocess-smoke", "lazy_offload", 0]], F01=[["k3-multiprocess-smoke", "cpu_e2e_validation", 0]]),
             wl=dict(blend_compat=[1], blend_coordinator_match=[2], lazy_offload=[1], cpu_e2e_validation=[0]),
             topics=dict(cacheblend=["F13", "CacheBlend", "CacheBlend"]))
    f_ = lambda path, area, fn=(): [path, "modified", 1, 0, list(fn), [], area, 1, []]   # noqa: E731
    one = dict(ar=[["blend", "strong"]], f=[f_("lmcache/v1/multiprocess/modules/blend/matcher.py", "blend")],
               jr=dict(sha="a", hk=1, b={"k3-unit-tests": 5}, w={"k3-unit-tests": {"unit_tests": ["pass", 1, 0]}}))
    t = PT.trace_rows(one, D)
    ok({r["f"] for r in t if r["f"]} == {"F13"} and [r["st"] for r in t if r["f"]] == ["none", "none"], "one-feature PR: F13 -> 2 blend tests, both 'not run' (the PR has rows, none for them)")
    ok([r["w"] for r in t if not r["f"]] == ["unit_tests"], "the unit-test job is listed although no feature maps to it")
    many = dict(ar=[["datapath", "strong"], ["vllm", "strong"], ["coord", "weak"]], f=[f_("lmcache/v1/x.py", "datapath"), f_("tests/v1/test_c.py", "tests")],
                jr=dict(sha="a", hk=1, b={"k3-multiprocess-smoke": 7, "k3-multiprocess-test": 8},
                        w={"k3-multiprocess-smoke": {"lazy_offload": ["flaky", 2, 1], "cpu_e2e_validation": ["pass", 3, 0], "http_api": ["pass", 1, 0]},
                           "k3-multiprocess-test": {"fault_tolerance": ["fail", 2, 1], "dsv4_flash_tp": ["skip", 2, 0], "p2p": ["pass", 2, 0],
                                                    "deadlock": ["cancel", 1, 0], "vllm_bench": ["run", 1, 0]}}))
    t = PT.trace_rows(many, D)
    by = {(r["f"], r["w"]): r["st"] for r in t}
    ok(sorted({r["f"] for r in t if r["f"]}) == ["F01", "F04", "F05"], "multi-feature PR: F01, F04, F05 from the strong areas; F09 (tests only) is not traced")
    ok(by[("F04", None)] == "nomap", "F04 has no row in the feature -> test table -> 'no test mapped' (a row, not a blank)")
    ok(by[("F05", "lazy_offload")] == "flaky" and by[("F01", "cpu_e2e_validation")] == "pass", "mapped tests carry their result (flaky, passed)")
    ok({w: s for (f, w), s in by.items() if f is None} == {"fault_tolerance": "fail", "dsv4_flash_tp": "skip", "deadlock": "cancel", "vllm_bench": "run"},
       "failed / skipped / cancelled / running jobs are listed with no feature mapped; passed unmapped jobs (http_api, p2p) are not")
    ok([PT.hw_word(w, D) for w in ("cpu_e2e_validation", "blend_compat", "blend_coordinator_match", "nope")] == ["CPU", "GPU x1", "GPU x2", "?"], "CPU / GPU x n mapping; an unknown workload prints '?'")
    nodata = dict(ar=[["blend", "strong"]], f=[])
    ok([r["st"] for r in PT.trace_rows(nodata, D)] == ["nodata", "nodata"], "a PR with no job row at all -> 'no result data'")
    oldp = dict(ar=[["blend", "strong"]], f=[], jr=dict(sha="b", hk=1, b={}, w={}, osha="a", ob={"k3-blend-test": 3}, old={"k3-blend-test": {"blend_compat": ["pass", 1, 0]}}))
    ok([r["st"] for r in PT.trace_rows(oldp, D)] == ["old", "none"], "rows only for an older commit -> 'ran on an older commit'; the other test 'not run'")
    topic_only = dict(ar=[["datapath", "strong"]], f=[f_("lmcache/v1/client/worker_transfer.py", "datapath")], tp=dict(cacheblend=["strong", [["title", "CacheBlend"]], 3, 1]), jr=one["jr"])
    t = PT.trace_rows(topic_only, D)
    ok(next(r["via"] for r in t if r["f"] == "F13") == "topic:cacheblend", "a feature reached through a topic only (no file in its code area) is traced, with the topic as the link")

    # feature topics
    import next_release as NR
    TP = NR.TOPICS["cacheblend"]
    E = lambda title, files, n=None: PT.topic_evidence(title, files, n or len(files), TP, NR.TOPIC_SHARE)   # noqa: E731
    ok(E("[Feature][CB] Add matching", [f_("a/x.py", "x")])[0] == "strong", "title tag [CB] -> strong")
    ok(E("[MP] Add a field", [f_("tests/v1/test_x.py", "tests", ["test_blend_namespace"])])[0] == "weak", "only a test name mentions blend -> weak")
    ok(E("[CLI] Fix", [f_("lmcache/cli/config.py", "cli", ["server_runs_blend_module"])] + [f_(f"lmcache/cli/f{i}.py", "cli") for i in range(9)])[0] == "weak",
       "one function named after the feature in 1 of 10 files -> weak (under the 25% share)")
    ok(E("[MP] Keep gaps", [f_("lmcache/v1/multiprocess/modules/blend/lookup.py", "blend"), f_("lmcache/v1/a.py", "x")])[0] == "strong", "edits the feature's own module in half of its files -> strong")
    ok(E("[Docs] typo", [f_("docs/index.md", "")]) is None, "no signal -> no topic at all")
    tp = {"1": {"cacheblend": E("[CB] a", [f_("a/x.py", "x")])}, "2": {"cacheblend": E("CacheBlend transfers", [f_("b/y.py", "y", ["register_blend_rope"])])},
          "3": {"cacheblend": E("[CLI] Fix", [f_("tests/t.py", "tests", ["test_blend_x"])])}}
    R = PT.feature_related(tp)
    ok([x[0] for x in R["1"]["fr"]] == [2] and [x[0] for x in R["2"]["fr"]] == [1], "related WITH evidence: two strong PRs, no shared file -> related by feature, both ways")
    ok([x[0] for x in R["1"]["fw"]] == [3] and "3" not in R, "related WITHOUT strong evidence: the weak PR is folded (fw), never a relation, and gets no list of its own")

    # cited builds
    ok(PT.build_refs("# Build 7326 hit the 10s timeout") == [(None, 7326)] and PT.build_refs("see https://buildkite.com/lmcache/k3-blend-test/builds/5261#x") == [("k3-blend-test", 5261)]
       and PT.build_refs("rebuild the image, 60s timeout") == [], "build references: 'Build 7326', a Buildkite URL, none")
    bp = {("k3-multiprocess-test", 7326): "10", ("k3-blend-test", 7326): "11"}
    st = {("k3-multiprocess-test", 7326): {"fault_tolerance": ["flaky", 2, 1], "p2p": ["pass", 1, 0]}, ("k3-blend-test", 7326): {"blend_compat": ["pass", 1, 0]}}
    c = PT.cited_builds("20", "[CI] Give fault_tolerance the 60s timeout", [("diff", "pipeline.yml", "# Build 7326 hit the timeout")], bp, lambda p, b: st.get((p, b)))
    ok(c == [[10, "k3-multiprocess-test", 7326, "fault_tolerance", "flaky", "diff", "pipeline.yml"]], "a number that exists in two pipelines: the build whose flaky workload the PR names wins")
    c = PT.cited_builds("20", "[CI] tune", [("message", "", "Build 7326 was slow")], bp, lambda p, b: st.get((p, b)))
    ok(sorted(x[0] for x in c) == [10, 11] and all(x[3] == "" for x in c), "no workload named: every candidate build is kept, with no workload claimed")
    ok(PT.cited_builds("10", "t", [("message", "", "Build 7326")], {("k3-multiprocess-test", 7326): "10"}, lambda p, b: {}) == [], "a PR that names its own build is not related to itself")


# ---------------------------------------------------------------- part 2: an independent recomputation from the CSVs
def recompute(rows):
    """Second implementation (written apart from pr_trace.py): {pipeline: {workload: state}} of the newest build per pipeline."""
    out = {}
    pipes = defaultdict(lambda: defaultdict(list))
    for r in rows:
        pipes[r["pipeline"]][int(r["build_number"])].append(r)
    for pipe, builds in pipes.items():
        labels = defaultdict(list)
        for r in builds[max(builds)]:
            labels[(r["workload"] or r["label"] or "?", r["label"])].append(r)
        res = {}
        for (w, _), rs in labels.items():
            states = [r["state"] for r in sorted(rs, key=lambda r: (int(r["retries_count"] or 0), r["runnable_at"], r["started_at"]))]
            had_fail = any(s in ("failed", "timed_out") for s in states)
            if states[-1] == "passed":
                s = "flaky" if had_fail else "pass"
            elif had_fail:
                s = "fail"
            else:
                s = {"broken": "skip", "skipped": "skip", "canceled": "cancel", "canceling": "cancel", "waiting_failed": "cancel", "expired": "cancel"}.get(states[-1], "run")
            order = ["pass", "skip", "run", "cancel", "flaky", "fail"]
            if w not in res or order.index(s) > order.index(res[w]):
                res[w] = s
        out[pipe] = res
    return out


def part2():
    print("PART 2 · real data")
    D = json.load(open(HERE / "pr_inspector.json", encoding="utf-8"))
    P = D["prs"]
    folder = HERE.parent / (D.get("jr_src") or "P1_full")
    rows = []
    for name in ("jobs_all_30d.csv", "jobs_extra_30d.csv"):
        with open(folder / name, encoding="utf-8", newline="") as fh:
            rows += list(csv.DictReader(fh))
    by_pr = defaultdict(list)
    for r in rows:
        if r["pr"]:
            by_pr[r["pr"]].append(r)
    print(f"  {len(rows)} job rows, {len(by_pr)} PRs with rows; window {D.get('jr_from', '')[:10]} -> {D.get('jr_at', '')[:16]}")
    ok(D.get("jr_at") == max(r["build_created"] for r in rows), "jr_at = the newest build in the CSVs")

    # every job result recomputed
    diff, n, states = [], 0, Counter()
    for num, p in P.items():
        jr = p.get("jr")
        if not by_pr.get(num):
            if jr:
                diff.append(f"#{num}: jr without rows")
            continue
        if num not in P or not jr:
            diff.append(f"#{num}: rows but no jr")
            continue
        sha = jr.get("osha") or jr["sha"]
        mine = recompute([r for r in by_pr[num] if r["commit"].startswith(sha)])
        theirs = {pipe: {w: v[0] for w, v in ws.items()} for pipe, ws in (jr.get("old") or jr["w"]).items()}
        n += 1
        if mine != theirs:
            diff.append(f"#{num} {sha}")
        if jr["hk"] and not jr.get("old") and not any(r["commit"].startswith(jr["sha"]) for r in by_pr[num]):
            diff.append(f"#{num}: head {jr['sha']} has no row")
        if jr.get("old") and any(r["commit"].startswith(jr["sha"]) for r in by_pr[num]):
            diff.append(f"#{num}: marked old although the head has rows")
        for ws in jr["w"].values():
            states.update(v[0] for v in ws.values())
        if jr.get("old"):
            states["old"] += 1
    ok(not diff, f"job results of {n} PRs equal the independent recomputation" + (f" · differs: {diff[:6]}" if diff else ""))
    missing_jr = [n_ for n_ in by_pr if n_ in P and "jr" not in P[n_]]
    ok(not missing_jr, f"every PR of the index that has job rows carries them ({len(missing_jr)} missing)")

    # the DRAFT feature -> test table
    wl, fe = D["wl"], D["fe"]
    unknown = [(f, w) for f, ts in fe.items() for _, w, _ in ts if w not in wl or wl[w][0] is None]
    seen_w = {(r["pipeline"], r["workload"]) for r in rows}
    never = [(f, p_, w) for f, ts in fe.items() for p_, w, _ in ts if (p_, w) not in seen_w]
    ok(not unknown, f"every test of the feature -> test table has a CPU / GPU count ({unknown})")
    ok(not never, f"every (pipeline, workload) of the table ran at least once in the window ({never})")
    ok([f for f, ts in fe.items() if any(c for _, _, c in ts)] == ["F13"], "only F13 -> k3-blend-test is marked confirmed; the rest is draft")
    ok(wl["cpu_e2e_validation"][0] == 0 and wl["blend_compat"][0] == 1 and wl["blend_coordinator_match"][0] == 2 and wl["fault_tolerance"][0] == 1,
       "CPU / GPU: cpu_e2e_validation = CPU, blend_compat = 1 GPU, blend_coordinator_match = 2 GPU, fault_tolerance = 1 GPU")
    nomap = sorted(f for f in D["F"] if f not in fe)
    print(f"  features with no test mapped (printed as such on the page): {' '.join(nomap)}")

    # owner case 1: the flaky job of #6928 and its fix #7182
    print("  case · #6928 fault_tolerance, build 7326, fix #7182")
    ft = [r for r in rows if r["pipeline"] == "k3-multiprocess-test" and r["build_number"] == "7326" and r["workload"] == "fault_tolerance"]
    ok(len(ft) == 2 and {(r["state"], r["retried"], r["retries_count"]) for r in ft} == {("failed", "True", "0"), ("passed", "False", "1")} and {r["pr"] for r in ft} == {"6928"} and {r["gpus"] for r in ft} == {"1"},
       "CSV: build 7326 of #6928 has fault_tolerance failed (retried) then passed (retry 1), 1 GPU")
    p = P.get("6928") or {}
    jr = p.get("jr") or {}
    ok(jr.get("b", {}).get("k3-multiprocess-test") == 7326 and jr.get("w", {}).get("k3-multiprocess-test", {}).get("fault_tolerance", [None])[0] == "flaky" and jr.get("sha") == ft[0]["commit"][:8],
       "#6928: fault_tolerance = flaky on the head commit, build 7326")
    t = PT.trace_rows(p, D)
    ok(any(r["w"] == "fault_tolerance" and r["st"] == "flaky" and r["f"] is None for r in t), "#6928 trace: fault_tolerance listed as flaky with 'no feature mapped'")
    ok(len({r["f"] for r in t if r["f"]}) > 1, f"#6928 is a multi-feature PR ({len({r['f'] for r in t if r['f']})} features traced)")
    bx = [b for b in p.get("bx") or [] if b[1] == 7182]
    ok(bx and bx[0][:6] == ["cited", 7182, "k3-multiprocess-test", 7326, "fault_tolerance", "flaky"], f"#6928 is related to #7182: {bx[:1]}")
    bx2 = [b for b in (P.get("7182") or {}).get("bx") or [] if b[1] == 6928]
    ok(bx2 and bx2[0][0] == "cites" and bx2[0][6] == "diff" and bx2[0][7].endswith("multiprocess/pipeline.yml"), f"#7182 names build 7326 in a line it adds to pipeline.yml (signal = diff): {bx2[:1]}")
    clone = HERE.parents[3] / "third_party" / "LMCache"
    try:
        txt = subprocess.run(["git", "-C", str(clone), "show", (P["7182"].get("sha") or "a6b4c59d")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60).stdout
    except (OSError, subprocess.SubprocessError, KeyError):
        txt = ""
    if txt:
        ok(any(ln.startswith("+") and "Build 7326" in ln for ln in txt.splitlines()), "clone: the merge commit of #7182 adds a line with 'Build 7326'")
    else:
        print("  skip the clone is not readable: the 'Build 7326' line of #7182 is not checked against git")
    ok("jr" not in (P.get("7182") or {}) and all(r["st"] in ("nodata", "nomap") for r in PT.trace_rows(P.get("7182") or {}, D)), "#7182 has no job row in the export: its trace says 'no result data' / 'no test mapped', never a blank")

    # owner case 2: CacheBlend
    print("  case · CacheBlend #6417, #6424, #6432, #7071, #7069")
    a, b = P.get("6417") or {}, P.get("6424") or {}
    ok((a.get("tp") or {}).get("cacheblend", [""])[0] == "strong" and (b.get("tp") or {}).get("cacheblend", [""])[0] == "strong", "#6417 and #6424 are both strong on the topic CacheBlend")
    ok(6424 in [x[0] for x in a.get("fr") or []] and 6417 in [x[0] for x in b.get("fr") or []], "#6417 <-> #6424 related by feature, both ways")
    ok(not ({f[0] for f in a.get("f") or []} & {f[0] for f in b.get("f") or []}) and 6417 not in [c["m"] for c in b.get("oc") or []], "they share no file and are not a code relation")
    ok(not ({x[0] for x in a.get("ar") or []} & {x[0] for x in b.get("ar") or []}), "they share no code area either (datapath vs blend)")
    ok([x[0] for x in b.get("fr") or []].index(6417) < 4 and [x[0] for x in a.get("fr") or []].index(6424) < 5, "each is among the first rows of the other's related table (5 rows shown)")
    for num, p in (("6417", a), ("6424", b)):
        t = [r for r in PT.trace_rows(p, D) if r["pipe"] == "k3-blend-test"]
        ok(sorted(r["w"] for r in t) == ["blend_compat", "blend_coordinator_match"] and all(r["st"] == "none" for r in t), f"#{num}: both k3-blend-test jobs are 'not run'")
        ok(not any(r["pr"] == num and r["pipeline"] == "k3-blend-test" for r in rows), f"#{num}: the CSVs hold no k3-blend-test row of it")
    ok(next(r["via"] for r in PT.trace_rows(a, D) if r["f"] == "F13") == "topic:cacheblend" and next(r["via"] for r in PT.trace_rows(b, D) if r["f"] == "F13") == "area:blend",
       "F13 reaches #6417 through the topic (title) and #6424 through its code area")
    ok(len({r["f"] for r in PT.trace_rows(b, D) if r["f"]}) == 1, "#6424 is a one-feature PR (F13)")
    for num, why in (("7071", "a CLI fix"), ("7069", "a test name only")):
        tp = ((P.get(num) or {}).get("tp") or {}).get("cacheblend")
        ok(tp and tp[0] == "weak", f"#{num} ({why}) is weak on CacheBlend: {tp and tp[1][:2]}")
        ok(not any(int(num) in [x[0] for x in p.get("fr") or []] for p in P.values()) and "fr" not in (P.get(num) or {}), f"#{num} is in no feature relation")
    ok(7071 in [x[0] for x in b.get("fw") or []], "#7071 is in the folded weak group of #6424")
    oc = next((c for c in b.get("oc") or [] if c["m"] == 6432), None)
    ok(oc and "remove_chunks" in oc["funcs"], f"#6432 is related to #6424 by code: both edit remove_chunks() ({oc and oc['files'][:1]})")
    bad_fr = [(n_, x) for n_, p in P.items() for x in p.get("fr") or [] if ((P.get(str(x[0])) or {}).get("tp") or {}).get(x[1], [""])[0] != "strong"]
    ok(not bad_fr, f"every feature relation points at a PR that is strong on that topic ({bad_fr[:3]})")
    ok(all(p["st"] in ("open", "draft") for p in P.values() if p.get("tp")), "topics are computed for open and draft PRs only")

    # silent cuts
    cut = [n_ for n_, p in P.items() if (p.get("nf") or 0) > len(p["f"]) and p["f"] and not p.get("fcut")]
    ok(P["6928"].get("fcut") == 92 and len(P["6928"]["f"]) == D.get("max_files", 60) and not cut, f"a cut file list carries its true count (#6928: 60 of 92; unmarked cuts: {cut[:5]})")
    ok(all(v.get("nopen", 0) >= len(v.get("open") or []) for v in D["areas"].values()), "areas keep the PR count before the cut at 20 (nopen)")

    # which states only a fixture covers
    states.update(r["st"] for p in P.values() if p["st"] in ("open", "draft") for r in PT.trace_rows(p, D) if r["st"] in ("none", "nodata", "nomap"))
    need = ["pass", "flaky", "fail", "cancel", "run", "skip", "old", "none", "nodata", "nomap"]
    print("  real rows per state: " + ", ".join(f"{s} {states.get(s, 0)}" for s in need))
    await_ = [s for s in need if not states.get(s)]
    cb = sum(1 for p in P.values() for b_ in p.get("bx") or [] if b_[0] == "cites")
    print(f"  cited builds in real data: {cb} (#7182 -> #6928 with a workload; the others name no failing workload)")
    print("  fixture-only today (no real case in the data): " + (", ".join(await_) + "; " if await_ else "")
          + "a build number that exists in two pipelines; a Buildkite build URL in a commit; a build cited in a commit message (the real cases are lines added to a file)")


def main():
    part1()
    part2()
    print("RESULT:", "PASS" if not BAD else f"FAIL ({len(BAD)}): " + "; ".join(BAD[:8]))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
