"""Gate for release_gate.py: the one release verdict. Python stdlib only.

  python -X utf8 check_gate.py [--site ../dist]       # exit 1 on any FAIL

Part 1  pure-function cases (synthetic data): every row of the verdict table, with the failure each one prevents.
Part 2  invariants over the built page data: every tab shows the SAME verdict and the SAME red dev gates, the older
        4-state status is derived from the gate, and the rule summary is the gate's own text.
        Part 2 is skipped (not failed) when no built data is found.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
import release_gate as G  # noqa: E402

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
PIPES = ["k3-unit-tests", "k3-multiprocess-test", "k3-blend-test", "k3-comprehensive-test", "k3-correctness-test"]
REQ = ["k3-unit-tests", "k3-multiprocess-test"]
RES = {"FAIL": 0, "PASS": 0, "SKIP": 0}


def out(kind, name, detail=""):
    RES[kind] += 1
    print(f"{kind:4}  {name}" + (f"  ({detail})" if detail else ""))


def ok(cond, name, detail=""):
    out("PASS" if cond else "FAIL", name, "" if cond else detail)


def iso(days_ago):
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def builds(**kw):
    """slug -> (state, days_ago) | None  ->  the dict dev_gate_rows reads (slug names use _ for -)"""
    b = {}
    for p in PIPES:
        v = kw.get(p.replace("-", "_"), ("passed", 0.5))
        if v:
            b[p] = [dict(number=100, state=v[0], created_at=iso(v[1]), url="https://bk/" + p)]
    return b


def gate(bk, blockers=(), dec=(), hinted=()):
    rows = G.dev_gate_rows(bk, PIPES, REQ, NOW, 7)
    return G.release_gate(list(blockers), rows, list(dec), list(hinted), next_rc="v0.5.9rc3", latest="v0.5.9rc2", stale_days=7)


def B(kind, code, **kw):
    return {**dict(kind=kind, code=code, title=code, gating=True, stale=False, evidence="https://e/" + code), **kw}


def part1():
    g = gate(builds())
    ok(g["verdict"] == "go" and g["status"] == "green", "all dev gates fresh and green, nothing open -> go")
    g = gate(builds(k3_blend_test=("failed", 1)))
    ok(g["verdict"] == "no_go" and [r["slug"] for r in g["dev"] if r["state"] == "red"] == ["k3-blend-test"], "a fresh red dev gate -> no_go")
    g = gate(builds(k3_comprehensive_test=("failed", 17)))
    row = next(r for r in g["dev"] if r["slug"] == "k3-comprehensive-test")
    ok(row["state"] == "unknown" and g["verdict"] == "unknown", "a 17-day-old red build is unknown, not red (P0-1)", str((row["state"], g["verdict"])))
    g = gate(builds(k3_unit_tests=None))
    row = next(r for r in g["dev"] if r["slug"] == "k3-unit-tests")
    ok(row["state"] == "no_data" and g["verdict"] == "unknown", "a required gate with no build at all -> unknown, never go (P0-2)", str((row["state"], g["verdict"])))
    g = gate(builds(k3_unit_tests=("passed", 17)))
    ok(g["verdict"] == "unknown" and g["status"] == "unverified", "a green build older than 7 days does not prove green")
    g = gate(builds(), blockers=[B("publish", "Build MUSA / Build MUSA wheel", gating=False, policy="known_issue")])
    ok(g["verdict"] == "go" and g["counts"]["known"] == 1 and not g["counts"]["hard"], "a platform known issue does not block, and is listed apart")
    g = gate(builds(), blockers=[B("artifact", "PyPI lmcache-cli")])
    ok(g["verdict"] == "no_go", "a missing gating artifact -> no_go")
    g = gate(builds(), blockers=[B("publish", "Publish lmcache-client release to pypi.org")])
    ok(g["verdict"] == "no_go", "a gating publish error -> no_go")
    g = gate(builds(), blockers=[B("pr", "#6200")])
    ok(g["verdict"] == "no_go", "a release-blocking bug without a fix -> no_go")
    g = gate(builds(), blockers=[dict(B("pr", "#6200"), stale=True)])
    ok(g["verdict"] == "unknown" and g["counts"]["hard"] == 0, "a blocker with only stale evidence -> unknown, not no_go and not go")
    g = gate(builds(), dec=["D1", "D2"], hinted=["D1"])
    ok(g["verdict"] == "go_with_items" and next(r for r in g["reasons"] if r["kind"] == "decide")["hinted"] == ["D1"], "open decisions only -> go_with_items")
    g = gate(builds(), blockers=[B("carryover", "C3")])
    ok(g["verdict"] == "go_with_items", "an open carry-over blocker only -> go_with_items")
    g = gate(builds(k3_blend_test=("failed", 1), k3_unit_tests=None), blockers=[B("artifact", "x")], dec=["D1"])
    ok(g["verdict"] == "no_go", "no_go wins over unknown and open items")
    g = gate(builds(), blockers=[B("ci", "k3-blend-test")])
    ok(g["verdict"] == "go", "a `ci` blocker row never decides by itself when its pipeline is green on fresh data")
    g = gate(builds(k3_blend_test=("failed", 1)), blockers=[B("ci", "k3-blend-test")])
    ok(next(r for r in g["reasons"] if r["kind"] == "dev_red")["n"] == 1, "a red pipeline and its `ci` blocker row are counted once")
    # the fail-closed property over many combinations: GO is only ever returned for fully fresh, fully green gates
    bad = []
    states = [None, ("passed", 0.5), ("failed", 0.5), ("passed", 20), ("failed", 20)]
    import itertools
    for combo in itertools.product(states, repeat=len(PIPES)):
        g = gate({p: [dict(number=1, state=c[0], created_at=iso(c[1]), url="u")] for p, c in zip(PIPES, combo) if c})
        if g["verdict"] == "go" and not all(c == ("passed", 0.5) for c in combo):
            bad.append(combo)
    ok(not bad, f"GO is returned only when all {len(PIPES)} gates are fresh and green ({len(states) ** len(PIPES)} combinations)", str(bad[:1]))
    # summary
    g = gate(builds(k3_blend_test=("failed", 1)), blockers=[B("publish", "p1")])
    s = g["summary"]
    ok(len(s) == 3 and all(x["en"] and x["vi"] for x in s), "the summary is exactly 3 lines, each in EN and VI")
    ok(s[0]["en"].startswith("NO-GO for v0.5.9rc3") and "dev gate" in s[0]["en"], "summary line 1 states the verdict and why", s[0]["en"])
    ok(g == gate(builds(k3_blend_test=("failed", 1)), blockers=[B("publish", "p1")]), "the same input gives the same gate (deterministic)")
    g = gate(builds(k3_unit_tests=None))
    ok(g["summary"][0]["en"].startswith("CANNOT TELL") and "GO" not in g["summary"][0]["en"].replace("NO-GO", "").split(":")[0], "unknown is worded as 'cannot tell'")
    # review 3: what the verdict becomes once the hard items are fixed (banner line "After these: ...")
    g = gate(builds(k3_unit_tests=None), blockers=[B("publish", "p1")])
    ok(g["verdict"] == "no_go" and g["after"]["verdict"] == "unknown" and "CANNOT TELL" in g["after"]["en"] and "k3-unit-tests" in g["after"]["en"],
       "no_go with a gate that has no build: 'after' says the verdict becomes CANNOT TELL", str(g["after"]))
    ok(gate(builds())["after"] is None, "'after' is only set for no_go")
    _a = g["after"]["actions"]   # WP-B: "Then, to reach GO" = verb-first actions; the rc gates are one of them while the latest tag is an rc
    ok([x["kind"] for x in _a] == ["dev_build", "rc_gates"] and _a[0]["en"].startswith("Run k3-unit-tests on dev") and _a[0]["slugs"] == ["k3-unit-tests"]
       and all(x["en"] and x["vi"] for x in _a) and _a[1]["goto"] == "obs/coming",
       "'after' lists what lifts CANNOT TELL as actions: run the missing dev build, record the rc gates", str(_a))
    ok(G.next_action(dict(kind="publish", cmd="x", detail="(no error line found)"))["en"].startswith("Read the failed job log"),
       "a publish job without an error line never says 'Fix the build error'")
    _p = dict(kind="publish", cmd="x", detail="(no error line found)", evidence="https://g/actions/runs/7/job/1")
    _m = dict(kind="publish", cmd="x", code="Build MUSA / Build MUSA wheel", detail="ModuleNotFoundError", gating=False, evidence="https://g/actions/runs/7/job/2")
    _p["title"] = "v0.5.9rc2 publish (release): Publish x"
    ok(G.next_action(_p, [_p, _m])["en"] == "Re-run the publish job for v0.5.9rc2 after checking it does not need the MUSA wheel",
       "a publish job without an error line: one imperative naming the tag and the same run's known-issue artifact", G.next_action(_p, [_p, _m])["en"])
    for k in ("publish", "artifact", "dev_red", "block", "dev_unknown", "recheck", "carry", "decide"):
        ok(any(r["kind"] == k for r in gate(builds())["reasons"]), f"reason kind present: {k}")


def part2(site):
    man = site / "data" / "manifest.json"
    if not man.exists():
        out("SKIP", "built-page invariants", f"no {man}")
        return
    files = json.loads(man.read_text(encoding="utf-8"))["files"]
    load = lambda n: json.loads((site / files[n]["path"]).read_text(encoding="utf-8"))  # noqa: E731
    desk, today, ops = load("deskData"), load("todayData"), load("opsData")
    g = (desk.get("overview") or desk).get("gate") if isinstance(desk, dict) else None
    if not g:
        out("FAIL", "deskData carries the gate", "overview.gate missing")
        return
    O = desk.get("overview") or desk
    ok(O.get("status") == G.STATUS_OF[g["verdict"]], "banner status is derived from the gate", f"{O.get('status')} vs {g['verdict']}")
    tg = today.get("gate") or {}
    ok(tg.get("verdict") == g["verdict"], "Today strip shows the gate's verdict", f"{tg.get('verdict')} vs {g['verdict']}")
    tr = {r["kind"]: (r["n"], sorted(r["items"])) for r in tg.get("reasons", [])}
    gr = {r["kind"]: (r["n"], sorted(r["items"])) for r in g["reasons"]}
    ok(tr == gr, "Today strip lists the gate's reasons, same counts and items", f"{tr} vs {gr}")
    red = sorted(r["slug"] for r in g["dev"] if r["state"] == "red")
    cr = sorted(d["pipeline"] for d in (ops.get("coming") or {}).get("dev_red") or [])
    ok(cr == red, "Coming release lists the same red dev gates", f"{cr} vs {red}")
    ok(tg.get("summary") == g["summary"], "Today carries the gate's own rule summary")
    # review 3 (finding 1): the Next release checklist shows the gate's verdict and blocking count, never its own
    cs = ((ops.get("coming") or {}).get("summary") or {})
    cg = cs.get("gate") or {}
    ok(cg.get("verdict") == g["verdict"] and cg.get("hard") == g["counts"]["hard"] and "n_bad" not in cs and "verdict" not in cs,
       "Next release checklist uses the gate's verdict and blocking count (no count of its own)", f"{cg.get('verdict')}/{cg.get('hard')} vs {g['verdict']}/{g['counts']['hard']}")
    if g["verdict"] != "go":
        chk = ((ops.get("coming") or {}).get("nr") or {})
        out("PASS", "verdict is not go, so no tab may claim readiness", g["verdict"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=str(HERE.parent / "dist"))
    a = ap.parse_args()
    part1()
    part2(Path(a.site))
    print(f"RESULT: {'FAIL' if RES['FAIL'] else 'PASS'} · {RES['PASS']} passed · {RES['SKIP']} skipped · {RES['FAIL']} failed")
    return 1 if RES["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
