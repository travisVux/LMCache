"""PR -> E2E trace and related-PR signals of the PR drawer (round 6). Pure functions: no file, no git, no page.

build_pr_inspector.py feeds them the Buildkite job rows (P1*/jobs_all_30d.csv + jobs_extra_30d.csv), the PR records and
the two DRAFT tables of next_release.py (F_E2E, TOPICS). check_pr_trace.py tests them with fixtures and on the real data.

Job result vocabulary (one word per workload on one commit):
  pass    every job of the workload passed on its first attempt
  flaky   a job failed, then passed on a retry in the same build
  fail    a job failed or timed out and did not pass afterwards
  cancel  cancelled, or never started because an earlier step failed (waiting_failed)
  run     running, scheduled, reserved: no result yet
  skip    Buildkite state "broken": the step was skipped by its `if:` or by the #6731 bypass
The page adds: old (rows exist, but not for the head commit), none (expected, no job row), nodata (no row of the PR in the
export), nomap (the feature has no row in F_E2E).
"""
import re
from collections import defaultdict

SEV = {"fail": 6, "flaky": 5, "cancel": 4, "run": 3, "skip": 2, "pass": 1}
_FAILED = ("failed", "timed_out")
_STATE = {"passed": "pass", "broken": "skip", "skipped": "skip", "canceled": "cancel", "canceling": "cancel", "waiting_failed": "cancel",
          "expired": "cancel"}   # anything else (running, scheduled, reserved, assigned, waiting, blocked, limited ...) = run


def _int(v):
    try:
        return int(v or 0)
    except ValueError:
        return 0


def label_state(rows):
    """Rows of ONE job label in ONE build (the first attempt and its retries) -> (state, retries)."""
    rows = sorted(rows, key=lambda r: (_int(r.get("retries_count")), r.get("runnable_at") or "", r.get("started_at") or ""))
    last, failed = rows[-1], [r for r in rows if r.get("state") in _FAILED]
    n = max(_int(r.get("retries_count")) for r in rows)
    if last.get("state") == "passed":
        return ("flaky" if failed else "pass"), n
    if failed:
        return "fail", n
    return _STATE.get(last.get("state"), "run"), n


def build_states(rows):
    """Rows of ONE build -> {workload: [state, job rows, retries]}; a workload takes the worst state of its labels."""
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r.get("workload") or r.get("label") or "?"][r.get("label") or ""].append(r)
    out = {}
    for w, labels in by.items():
        st, rt = "pass", 0
        for rs in labels.values():
            s, n = label_state(rs)
            rt = max(rt, n)
            if SEV[s] > SEV[st]:
                st = s
        out[w] = [st, sum(len(rs) for rs in labels.values()), rt]
    return out


def commit_results(rows):
    """Rows of ONE PR on ONE commit -> ({pipeline: newest build number}, {pipeline: {workload: [state, rows, retries]}})."""
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r["pipeline"]][_int(r["build_number"])].append(r)
    b, w = {}, {}
    for pipe, builds in by.items():
        num = max(builds)
        b[pipe], w[pipe] = num, build_states(builds[num])
    return b, w


def job_results(rows, head=None):
    """Every job row of ONE PR -> the `jr` record of the drawer, or None without rows.
    head = first 8 characters of the head commit when the PR snapshot knows it. Then: rows on that commit -> w; none on it ->
    old (the newest commit that has rows). Without a head the newest built commit is used and hk = 0 says so."""
    if not rows:
        return None
    by = defaultdict(list)
    for r in rows:
        by[(r.get("commit") or "")[:8]].append(r)
    newest = max(by, key=lambda c: max(r.get("build_created") or "" for r in by[c]))
    if head and head in by:
        b, w = commit_results(by[head])
        return dict(sha=head, hk=1, b=b, w=w)
    b, w = commit_results(by[newest])
    if head:
        return dict(sha=head, hk=1, b={}, w={}, osha=newest, ob=b, old=w)
    return dict(sha=newest, hk=0, b=b, w=w)


# ---------------------------------------------------------------------------------------------------- feature topics
_DOC = re.compile(r"^docs/|\.(md|rst|txt|po)$", re.I)
_TEST = re.compile(r"(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.(py|go|rs|cc|cpp)$")


def topic_evidence(title, files, nfiles, topic, share=0.25):
    """Evidence that a PR belongs to a topic -> [strength, [[kind, text], ...]] or None.
    files = file records of the drawer ([path, status, +, -, functions, classes, ...]); nfiles = the PR's true file count.
    kinds: title, symbol (a function / class outside tests), home (source file in the feature's own module),
    test, doc, path (the file name mentions the feature)."""
    ev, hit_files, core = [], set(), False
    m = re.search(topic["title"], title or "", re.I)
    if m:
        ev.append(["title", m.group(0)])
    sym, home, pth = (re.compile(topic[k], re.I) for k in ("symbol", "home", "path"))
    for f in files:
        p = f[0]
        base = p.rsplit("/", 1)[-1]
        is_doc, is_test = bool(_DOC.search(p)), bool(_TEST.search(p))
        for s in list(f[4]) + list(f[5]):
            if sym.search(s):
                hit_files.add(p)
                if is_test:
                    ev.append(["tsym", base + ":" + s])
                else:
                    core = True
                    ev.append(["symbol", base + ":" + s])
        if home.search(p) and not is_doc and not is_test:
            core = True
            hit_files.add(p)
            ev.append(["home", p])
        elif home.search(p) or pth.search(p):
            hit_files.add(p)
            ev.append(["doc" if is_doc else "test" if is_test else "path", p])
    if not ev:
        return None
    total = max(nfiles or 0, len(files), 1)
    strong = bool(m) or (core and len(hit_files) / total >= share)
    rank = {"title": 0, "symbol": 1, "home": 2, "doc": 3, "test": 4, "tsym": 5, "path": 6}
    ev.sort(key=lambda e: rank[e[0]])
    kinds = []
    for e in ev:
        if e[0] not in kinds:
            kinds.append(e[0])
    # keep at most 4 items, one per kind first (a reader checks kinds, not a list of 6 test files)
    keep = [next(e for e in ev if e[0] == k) for k in kinds][:4]
    for e in ev:
        if len(keep) >= 4:
            break
        if e not in keep and e[0] in ("symbol", "home"):
            keep.append(e)
    keep.sort(key=lambda e: rank[e[0]])
    score = sum({"title": 3, "symbol": 3, "home": 2}.get(k, 1) for k in kinds)
    return ["strong" if strong else "weak", keep, score, len(hit_files)]


def feature_related(tp_by_pr, cap=12):
    """{PR: {topic: [strength, evidence, score, n]}} -> {PR: dict(fr=[[other, topic]], frn, fw=[[other, topic]], fwn)}.
    fr = PRs that are strong on a topic this PR is strong on (highest evidence score first); fw = the weak ones."""
    by_topic = defaultdict(lambda: dict(strong=[], weak=[]))
    for n, tps in tp_by_pr.items():
        for t, v in tps.items():
            by_topic[t][v[0]].append(n)
    out = {}
    for n, tps in tp_by_pr.items():
        fr, fw = [], []
        for t, v in tps.items():
            if v[0] != "strong":
                continue
            fr += [[m, t] for m in by_topic[t]["strong"] if m != n]
            fw += [[m, t] for m in by_topic[t]["weak"] if m != n]
        if fr or fw:
            fr.sort(key=lambda x: (-tp_by_pr[x[0]][x[1]][2], int(x[0])))
            fw.sort(key=lambda x: int(x[0]))
            out[n] = dict(fr=[[int(m), t] for m, t in fr[:cap]], frn=len(fr), fw=[[int(m), t] for m, t in fw[:cap]], fwn=len(fw))
    return out


# ---------------------------------------------------------------------------------------------------- build references
_BUILD_URL = re.compile(r"buildkite\.com/[\w-]+/([\w-]+)/builds/(\d{2,6})")
_BUILD_WORD = re.compile(r"\b[Bb]uilds?\s*#?\s*(\d{3,6})\b")


def build_refs(text):
    """CI builds a text names -> [(pipeline or None, number)]: "Build 7326", "build #7326", a buildkite.com build URL."""
    out = []
    for p, n in _BUILD_URL.findall(text or ""):
        if (p, int(n)) not in out:
            out.append((p, int(n)))
    for n in _BUILD_WORD.findall(_BUILD_URL.sub(" ", text or "")):
        if (None, int(n)) not in out and not any(x[1] == int(n) for x in out):
            out.append((None, int(n)))
    return out


def cited_builds(num, title, texts, build_pr, build_wl):
    """Builds of OTHER PRs that PR `num` cites -> [[other PR, pipeline, build, workload, state, where, file]].
    texts = [(where, file, text)] with where = "message" (commit message) or "diff" (a line the PR adds).
    build_pr = {(pipeline, number): PR}; build_wl = callable (pipeline, number) -> {workload: [state, rows, retries]}.
    A bare number can exist in several pipelines: the build whose non-passing workload the PR names (title or text) wins;
    with no such name every candidate is kept. Workload and state stay empty when the PR names no failing workload."""
    out, seen = [], set()
    for where, path, text in texts:
        for pipe, n in build_refs(text):
            cands = [(p, b) for (p, b), pr in build_pr.items() if b == n and (pipe is None or p == pipe) and str(pr) != str(num)]
            rows = []
            for p, b in cands:
                st = build_wl(p, b) or {}
                named = [w for w, v in st.items() if v[0] != "pass" and re.search(r"(?<![\w])" + re.escape(w) + r"(?![\w])", (title or "") + "\n" + text)]
                rows.append((p, b, named, st))
            if any(r[2] for r in rows):
                rows = [r for r in rows if r[2]]
            for p, b, named, st in rows:
                if (p, b) in seen:
                    continue
                seen.add((p, b))
                w = named[0] if named else ""
                out.append([int(build_pr[(p, b)]), p, b, w, st[w][0] if w else "", where, path or ""])
    return out


# ---------------------------------------------------------------------------------------------------- the trace table
_CODE_SKIP = re.compile(r"^tests/|^docs/|\.(md|rst|txt)$", re.I)


def trace_rows(p, D):
    """Reference of the drawer's trace table (pr_inspector_ui.py traceOf), for the tests: the rows of one PR record `p`
    of pr_inspector.json `D` -> [dict(f, pipe, w, st, via)] in table order. via = "area:<id>" | "topic:<id>" | "".
    f = None for a job that is listed although no feature maps to it (it did not pass, or it is the unit-test job)."""
    files = p.get("f") or []
    code_f = [f for f in files if not _CODE_SKIP.search(f[0])]
    areas = []
    for a in [x[0] for x in p.get("ar") or []] + [f[6] for f in code_f if f[6]]:
        if a in D["areas"] and a not in areas:
            areas.append(a)
    strong = {x[0] for x in p.get("ar") or [] if x[1] == "strong"} | {f[6] for f in code_f if f[6]}
    via = {}
    for a in [a for a in areas if a in strong]:
        for f in D["areas"][a].get("F") or []:
            via.setdefault(f, "area:" + a)
    for t, v in (p.get("tp") or {}).items():
        f = (D.get("topics") or {}).get(t, [None])[0]
        if f and v[0] == "strong" and f not in via:
            via[f] = "topic:" + t
    jr = p.get("jr")
    w_, old = (jr or {}).get("w") or {}, (jr or {}).get("old") or {}
    rows, seen = [], set()
    for f in sorted(via):
        tests = (D.get("fe") or {}).get(f) or []
        if not tests:
            rows.append(dict(f=f, pipe=None, w=None, st="nomap", via=via[f]))
        for pipe, w, _conf in tests:
            seen.add((pipe, w))
            x = (w_.get(pipe) or {}).get(w)
            st = x[0] if x else "old" if (old.get(pipe) or {}).get(w) else "none" if jr else "nodata"
            rows.append(dict(f=f, pipe=pipe, w=w, st=st, via=via[f]))
    for pipe, ws in w_.items():
        for w, x in ws.items():
            if (pipe, w) not in seen and (w == "unit_tests" or x[0] != "pass"):
                rows.append(dict(f=None, pipe=pipe, w=w, st=x[0], via=""))
    return rows


def hw_word(w, D):
    """"CPU", "GPU x<n>" or "?" for a workload, as the drawer prints it."""
    x = (D.get("wl") or {}).get(w)
    return "?" if not x or x[0] is None else "CPU" if x[0] == 0 else f"GPU x{x[0]}"
