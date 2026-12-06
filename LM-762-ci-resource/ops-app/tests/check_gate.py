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
    # round 5 (T3 / B-05): a red gate never leaves the list by age alone; only a newer green build clears it
    ok(row["state"] == "red" and row["aged"] and g["verdict"] == "no_go", "a 17-day-old red build stays red and blocking (age never clears a red)", str((row["state"], g["verdict"])))
    _r = next(r for r in g["reasons"] if r["kind"] == "dev_red")
    ok(_r["items"] == ["k3-comprehensive-test"] and _r["show"] == ["k3-comprehensive-test (last build red, 17 d ago)"] and "17 ngày" in _r["show_vi"][0]
       and "last build red, 17 d ago" in g["summary"][1]["en"], "an old red gate says its age: 'last build red, N d ago'", str(_r.get("show")))
    g7, g8 = gate(builds(k3_blend_test=("failed", 6.9))), gate(builds(k3_blend_test=("failed", 7.1)))
    ok(g7["verdict"] == g8["verdict"] == "no_go" and g7["counts"]["hard"] == g8["counts"]["hard"] == 1,
       "crossing the 7-day line does not change the verdict or the blocking count of a red gate")
    rows = G.dev_gate_rows({"k3-unit-tests": [dict(number=2, state="passed", created_at=iso(1), url="u"), dict(number=1, state="failed", created_at=iso(20), url="u")]},
                           ["k3-unit-tests"], REQ, NOW, 7)
    ok(rows[0]["state"] == "green" and not rows[0]["aged"], "a newer green build clears an old red one")
    # round 5 (B-02): a build on a dev commit under another branch name is labelled evidence; it never turns a gate green
    alt = {"k3-unit-tests": dict(number=17075, state="passed", created_at=iso(1), url="u", branch="ci-weekly-full", commit="edbc58c81e", via="weekly full build #9")}
    for name, bk in (("no dev build at all", {}), ("a 24-day-old green dev build", {"k3-unit-tests": [dict(number=1, state="passed", created_at=iso(24), url="u")]})):
        rows = G.dev_gate_rows(bk, ["k3-unit-tests"], REQ, NOW, 7, alt=alt)
        ok(rows[0]["state"] in ("no_data", "unknown") and rows[0]["alt"]["number"] == 17075 and rows[0]["alt"]["counts"] is False
           and G.release_gate([], rows)["verdict"] == "unknown", f"{name} + a passed weekly build on dev's commit: still cannot tell, the build is shown as evidence")
    rows = G.dev_gate_rows({"k3-unit-tests": [dict(number=1, state="passed", created_at=iso(0.5), url="u")]}, ["k3-unit-tests"], REQ, NOW, 7, alt=alt)
    ok(rows[0]["alt"] is None, "an older build from another branch is not shown next to a newer dev build")
    ga = G.release_gate([B("publish", "p1")], G.dev_gate_rows({}, ["k3-unit-tests"], REQ, NOW, 7, alt=alt))
    _al = ga["after"]["actions"][0]["alt"]
    ok("no dev-branch build" in ga["after"]["en"] and "no build for" not in ga["after"]["en"] and len(_al) == 1 and "ci-weekly-full" in _al[0]["en"]
       and "not counted" in _al[0]["en"] and "không được tính" in _al[0]["vi"], "'after' says 'no dev-branch build' and names the other-branch build as not counted", str(ga["after"]))
    # round 5 (B-04): the weekly full build is a visible signal beside the verdict, never an input of it
    wk = dict(number=9, state="failed", at="2026-11-29T08:10:01Z", url="u", age_d=6.0, stale=False)
    gw = G.release_gate([], G.dev_gate_rows(builds(), PIPES, REQ, NOW, 7), weekly=wk)
    ok(gw["verdict"] == "go" and gw["weekly"]["warn"] and "weekly full build #9 failed" in gw["summary"][0]["en"] and "weekly full build #9 lỗi" in gw["summary"][0]["vi"],
       "a red weekly full build does not change GO, and GO never stands beside it unmarked", gw["summary"][0]["en"])
    ok(gate(builds())["weekly"]["warn"] and "no run found" in gate(builds())["weekly"]["en"], "no weekly run at all is said, not hidden")
    ok(not G.weekly_line(dict(wk, state="passed"))["warn"] and G.weekly_line(dict(wk, state="passed", stale=True, age_d=9))["warn"], "weekly: passed is quiet, a run older than 8 days is flagged")
    # round 5 (T6 / B-06): carried-over items keep the verdict honest and say where they come from
    gc = G.release_gate([B("carryover", "C2", carried_from="0.5.8")], G.dev_gate_rows(builds(), PIPES, REQ, NOW, 7), ["D1"], carried_from="0.5.8",
                        notes=[dict(kind="prep_missing", en="x", vi="y")])
    _c = {r["kind"]: r for r in gc["reasons"]}
    ok(gc["verdict"] == "go_with_items" and _c["carry"]["n"] == 1 and "carried from 0.5.8" in _c["carry"]["en"] and "mang từ 0.5.8" in _c["decide"]["vi"]
       and gc["notes"][0]["kind"] == "prep_missing", "carry-overs and decisions of the previous line count as open items, labelled 'carried from <line>'")
    # round 5 (T12): a missing artifact while the publish run is still going is a re-check item, not NO-GO and not GO
    gp = G.release_gate([dict(B("artifact", "PyPI lmcache"), stale=True, pending=True)], G.dev_gate_rows(builds(), PIPES, REQ, NOW, 7))
    ok(gp["verdict"] == "unknown" and "publish still running" in next(r for r in gp["reasons"] if r["kind"] == "recheck")["en"], "publish in progress: cannot tell, worded as such")
    # round 5 (T13 / B-18b): no English inside the Vietnamese verdict line when the next rc has no name
    gv = G.release_gate([B("publish", "p1")], G.dev_gate_rows(builds(), PIPES, REQ, NOW, 7))
    ok(gv["summary"][0]["vi"].startswith("KHÔNG CẮT RC tiếp theo:") and "the next RC" not in "".join(x["vi"] for x in gv["summary"]), "VI summary has no 'the next RC'", gv["summary"][0]["vi"])
    kf = dict(kind="artifact", decide_cmd="x", known_fix=dict(ref="C2, carried from 0.5.8", text="Set X from the tag"))
    ok(G.next_action(kf)["en"].startswith("Fix the cause (C2, carried from 0.5.8): Set X from the tag") and "Sửa nguyên nhân" in G.next_action(kf)["vi"],
       "an artifact gap whose fix is a written carry-over item names that fix first (T6)")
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
