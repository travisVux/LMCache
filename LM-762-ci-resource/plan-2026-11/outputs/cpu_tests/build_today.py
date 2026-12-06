"""Today tab (#obs/today): the reviewer's decision inbox (v2, phase P3). Idempotent.

One row per item that needs a person today, most urgent first. Every verb comes from decisions.py;
the rule sentence is the chip tooltip. Reads only local files (no network):
  ops_tabs.json (Rebase risk review queue, post-merge CI, Trace Agent findings, RELEASE_PREP rows),
  observe_snapshot.json (dev builds, publish runs), ops_ci_24h.json (last 24 h of builds and jobs), entities.json.
Writes today.json and embeds it as <script id="todayData">. Run after build_ops_tabs.py, before build_entity_ui.py.
"""
import collections
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "P1"))
import decisions as DEC  # noqa: E402
from build_jobs_table import parse_label  # noqa: E402

PAGE = str(Path(__file__).resolve().parents[2] / "06_PR_TO_CI_VISUAL.html")
OUT = os.path.join(HERE, "today.json")
TA_DIR = os.path.join(HERE, "..", "trace_agent")
GH = "https://github.com/LMCache/LMCache"
VISIBLE = 15


def load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return d


def at(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return str(s)[:16].replace("T", " ")


def words(s):
    return len(s.split())


DESK = os.path.join(HERE, "release_desk.json")
DESK_EXPORT = Path(HERE).resolve().parents[2] / "ops-app" / "backend" / "export_page_data.py"


def load_desk():
    """Registry facts from ops-app (ops.db). Refresh the export when the db exists; never needs network."""
    db = DESK_EXPORT.parents[1] / "data" / "ops.db"
    if DESK_EXPORT.exists() and db.exists():
        import subprocess
        r = subprocess.run([sys.executable, "-X", "utf8", str(DESK_EXPORT)], cwd=str(DESK_EXPORT.parent),
                           capture_output=True, text=True, encoding="utf-8")
        print("today:", (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr) else "export: no output")
    return load(DESK, {}) or {}


def vcount_pre(rows, verb):
    return sum(1 for r in rows if r["verb"] == verb)


def age_h(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - t).total_seconds() / 3600
    except (TypeError, ValueError):
        return None


def build():
    ops = load(os.path.join(HERE, "ops_tabs.json"), {}) or {}
    snap = load(os.path.join(HERE, "observe_snapshot.json"), {}) or {}
    ci24 = load(os.path.join(HERE, "ops_ci_24h.json"), {}) or {}
    ent = load(os.path.join(HERE, "entities.json"), {}) or {}
    nodes = ent.get("nodes") or {}
    desk = load_desk()
    src_at = {s["key"]: s.get("at") for s in desk.get("sources") or []}
    ov, rv = ops.get("overlap") or {}, (ops.get("overlap") or {}).get("review") or {}
    rows, dec = [], {}

    def node_title(k, fallback=None):
        return (nodes.get(k) or {}).get("title") or fallback

    # Trace Agent findings per PR (all tabs): shown as a dashed chip next to the rule chip, never merged into it
    ta_by_pr = {}
    for lst in (ops.get("ta") or {}).values():
        for x in lst:
            ta_by_pr.setdefault(x["num"], x)

    def ta_of(num):
        x = ta_by_pr.get(num)
        return dict(cls=x.get("cls"), impact=x.get("impact"), tag=x.get("tag"), fix_pr=x.get("fix_pr"),
                    report=x.get("report")) if x else None

    def add(verb, key, label, title, short, ev, evl, by="rule", when=None, lvl=9, raw=True, **kw):
        assert verb in DEC.VERBS and words(short[0]) <= 8, (verb, short)
        r = dict(verb=verb, by=by, key=key if key in nodes else None, label=label, title=title, short=short, ev=ev, evl=evl,
                 at=at(when), lvl=lvl, raw=raw, **kw)
        rows.append(r)
        return r

    # ---------------------------------------------------------- PR decisions (Rebase risk review queue + running CI)
    for x in rv.get("queue") or []:
        k = f"pr:{x['num']}"
        dec[k] = dict(verb=x["verb"], short=x.get("short"), by="rule", ta=ta_of(x["num"]), clash=x.get("clash") or None)
        if x["verb"] not in DEC.TODAY:
            continue
        if x["verb"] == "rebase" and x.get("clash"):
            ev, evl = f"{GH}/pull/{x['clash'][0]['m']}/files", [f"Diff of #{x['clash'][0]['m']}", f"Diff của #{x['clash'][0]['m']}"]
        else:
            ev, evl = (x.get("url") or f"{GH}/pull/{x['num']}") + "/checks", ["Checks", "Checks"]
        add(x["verb"], k, f"#{x['num']}", x["title"], x["short"], ev, evl, lvl=DEC.LVN.get(x.get("level"), 9),
            age_d=x.get("age_d"), ta=ta_of(x["num"]))
    for x in rv.get("running") or []:
        k = f"pr:{x['num']}"
        dec[k] = dict(verb=x["verb"], short=x.get("short"), by="rule", ta=ta_of(x["num"]), clash=x.get("clash") or None)
        if x["verb"] == "cancel":
            run = (x.get("runs") or [{}])[0]
            add("cancel", k, f"#{x['num']}", x["title"], x["short"], run.get("url") or x.get("url"),
                ["Running build", "Build đang chạy"], lvl=DEC.LVN.get(x.get("level"), 9), ta=ta_of(x["num"]), save=x.get("save"))

    # ---------------------------------------------------------- dev: new red (TRIAGE) / known red (watch)
    devb = {}
    for b in (snap.get("bk") or {}).get("dev_builds") or []:
        devb[((b.get("pipeline") or {}).get("slug"), b["number"])] = b
    for b in ci24.get("bk") or []:
        if b.get("branch") == "dev":
            devb[((b.get("pipeline") or {}).get("slug"), b["number"])] = b
    by_pipe = collections.defaultdict(list)
    for (slug, _), b in devb.items():
        by_pipe[slug].append(b)
    known_red = []
    for slug, bs in sorted(by_pipe.items()):
        d = DEC.dev_pipeline(bs)
        if not d:
            continue
        b = d["build"]
        bk = f"build:{slug}/{b['number']}"
        dec[bk] = dict(verb=d["verb"], short=d["short"], by="rule")
        dec[f"ci:{slug}"] = dec[bk]
        if d["verb"] == "triage":
            add("triage", bk, f"{slug} #{b['number']}", (b.get("message") or "").splitlines()[0] if b.get("message") else slug,
                d["short"], b.get("web_url"), ["Failed build", "Build fail"], when=b.get("created_at"), pr=d.get("pr"))
        else:
            known_red.append(dict(key=bk, slug=slug, number=b["number"], url=b.get("web_url"), at=at(b.get("created_at"))))

    # ---------------------------------------------------------- flaky: fail then pass on one commit, last 24 h (QUARANTINE?)
    known = {re.sub(r"\s*\(.*$", "", x["name"]) for x in ov.get("known_flaky") or []}
    same = collections.defaultdict(list)
    for b in ci24.get("bk") or []:
        same[((b.get("pipeline") or {}).get("slug"), b.get("commit"))].append(b)
    seen = set()
    for (slug, sha), bs in same.items():
        states = {b.get("state") for b in bs}
        failed_w = {parse_label(j["name"])[0] for b in bs if b.get("state") == "failed" for j in b.get("jobs") or []
                    if j.get("name") and j.get("state") == "failed"}
        is_known = bool(failed_w) and failed_w <= known
        if DEC.quarantine(states, is_known):
            w = next(iter(failed_w)) if len(failed_w) == 1 else None
            k = f"test:gpu/{w}" if w else f"ci:{slug}"
            fb = next(b for b in bs if b.get("state") == "failed")
            if (k, sha) in seen:
                continue
            seen.add((k, sha))
            add("quarantine", k, w or slug, f"{slug} · {(sha or '')[:8]}", ["Failed, then passed on same commit", "Lỗi rồi đạt trên cùng commit"],
                fb.get("web_url"), ["Failed build", "Build fail"], when=fb.get("created_at"))
    for b in ci24.get("bk") or []:   # job retried inside one build and the build passed
        if b.get("state") != "passed":
            continue
        for j in b.get("jobs") or []:
            if j.get("retried") and j.get("name"):
                w = parse_label(j["name"])[0]
                k = f"test:gpu/{w}"
                if DEC.quarantine({"failed", "passed"}, w in known) and (k, b.get("commit")) not in seen:
                    seen.add((k, b.get("commit")))
                    add("quarantine", k, w, f"{(b.get('pipeline') or {}).get('slug')} #{b['number']}", ["Job retried, then passed", "Job chạy lại rồi đạt"],
                        b.get("web_url"), ["Build", "Build"], when=b.get("created_at"))

    # ---------------------------------------------------------- release blockers (BLOCK by Trace Agent, FIX by rule)
    health = (ops.get("ta_meta") or {}).get("health") or {}
    # stable = newest final/post tag seen in the registries (the Trace Agent's 'stable' can be days old)
    current = desk.get("stable") or health.get("stable") or (snap.get("gh") or {}).get("merged_since")
    rm = ((ops.get("coming") or {}).get("roadmap") or {}).get("src") or {}
    nxt = "v" + rm["version"] if rm.get("version") else None
    for x in sorted({x["key"]: x for lst in (ops.get("ta") or {}).values() for x in lst}.values(), key=lambda x: x["key"]):
        if DEC.block_release(x, current, nxt):
            rep = os.path.join(TA_DIR, x["report"]) if x.get("report") else None
            ev = ("outputs/trace_agent/" + x["report"]) if rep and os.path.exists(rep) else f"{GH}/pull/{x['num']}"
            k = f"pr:{x['num']}"
            r = add("block", k, f"#{x['num']}", x.get("title") or node_title(k, ""), [f"Trace Agent: blocks {x['tag']}; no fix", f"Trace Agent: chặn {x['tag']}; chưa sửa"],
                    ev, ["Trace Agent report", "Báo cáo Trace Agent"], by="agent", when=x.get("run_at"), ta=ta_of(x["num"]), src=x.get("run_at") or src_at.get("trace_agent"))
            dec.setdefault(k, {}).update(block=dict(verb="block", short=r["short"], by="agent"))
    pubs = (snap.get("gh") or {}).get("publish_tags") or {}
    # the latest tag (an RC counts: v0.5.8rc1, not only 'v0.5.8') and the stable tag users have
    pub_tags = [t for t in dict.fromkeys([desk.get("latest"), desk.get("stable")] if desk else [current, nxt]) if t]
    known_pub = []
    for tag in pub_tags:
        drun =sorted((desk.get("releases") or {}).get(tag, {}).get("runs") or [], key=lambda r: r.get("created_at") or "", reverse=True)
        runs = drun or sorted(pubs.get(tag) or [], key=lambda r: (r.get("created_at") or "", r.get("run_attempt") or 0), reverse=True)
        fin = next((r for r in runs if r.get("status") == "completed"), None)
        if DEC.fix_publish(fin):
            jobs = {}
            for r in runs:   # same job failing in the push and the release run -> one line
                for j in r.get("failed_jobs") or []:
                    jobs.setdefault((j["name"], j.get("error_line")), []).append(r.get("event"))
            c = fin.get("conclusion")
            # round 2 (decision #7): a tag whose only failed jobs are platform jobs (gating policy: known issue, not gating) is
            # not an action; it goes to one "known" line under the inbox
            plat = ((desk.get("overview") or {}).get("policy") or {}).get("platform")
            if plat and jobs and all(re.search(plat, n) for n, _ in jobs):
                known_pub.append(dict(tag=tag, jobs=sorted({n.split(" / ")[-1] for n, _ in jobs}), url=fin.get("url") or fin.get("html_url")))
                continue
            title ="; ".join(f"{n.split(' / ')[-1]} ({'+'.join(e)})" for (n, _), e in jobs.items()) or f"publish.yml {tag}"
            note = "\n".join(f"{n} [{'+'.join(e)}]: {err or '—'}" for (n, err), e in jobs.items())
            add("fix", f"release:{tag}", tag, title, [f"publish.yml {c} for {tag}", f"publish.yml của {tag}: " + {"failure": "lỗi", "cancelled": "bị huỷ", "timed_out": "quá giờ"}.get(c, str(c))],
                fin.get("url") or fin.get("html_url"), ["publish run", "run publish"], when=fin.get("created_at"),
                note=note or None, errors=[dict(job=n, events=e, line=err) for (n, err), e in jobs.items()],
                src=src_at.get("registries") if drun else snap.get("at"))
            dec[f"release:{tag}"] = dict(verb="fix", short=rows[-1]["short"], by="rule")
            if desk and tag == desk.get("latest"):   # WP-B: one home (Triage blockers); the entity card keeps the verdict
                rows.pop()
    prep = ((ops.get("coming") or {}).get("nr") or {}).get("prep") or []
    carry = [r for r in prep if DEC.fix_carry_over(r)]
    if carry:   # one row for all open carry-over blockers: same rule, same place to act (the cockpit lists each one)
        ids = [r["id"] for r in carry]
        add("fix", None, ids[0] + ("–" + ids[-1] if len(ids) > 1 else ""), carry[0]["cols"][0] + (f" (+{len(carry) - 1})" if len(carry) > 1 else ""),
            [f"{len(carry)} carry-over blockers from last release open", f"{len(carry)} blocker mang từ bản trước còn mở"],
            "#obs/coming", ["Release plan", "Kế hoạch release"], note="\n".join(f"{r['id']} · {r['cols'][0]} — {(r['cols'] + ['', ''])[2]}" for r in carry),
            src=src_at.get("release_prep"))   # age of the prep doc: shown as a stale chip when > 48 h
    decide_open = [r["id"] for r in prep if r.get("id", "").startswith("D")
                   and not re.match(r"^(decided|done|xong|đã)", (r.get("cols") + ["", "", "", ""])[3] or "", re.I)]

    # ---------------------------------------------------------- releases: verdict per tag + PRs -> features -> blockers (Releases tab)
    out_e = collections.defaultdict(list)
    for e in ent.get("edges") or []:
        out_e[e["from"]].append(e)
    ta_all = {x["key"]: x for lst in (ops.get("ta") or {}).values() for x in lst}
    published = {r["tag_name"]: r for r in (snap.get("gh") or {}).get("releases") or []}
    releases = []
    drel = desk.get("releases") or {}   # ops.db (fresh): publish runs + publish time per tag (expert review R7)
    def pub_at(n):
        return (drel.get(n["id"]) or {}).get("at") or n.get("at") or ""
    for n in sorted((n for n in nodes.values() if n["kind"] == "release" and n.get("state") != "next"), key=pub_at, reverse=True):
        tag, rk = n["id"], f"release:{n['id']}"
        prs = [e["to"] for e in out_e[rk] if e["rel"] == "contains"]
        feats = collections.Counter(e["to"] for p_ in prs for e in out_e[p_] if e["rel"] == "changes" and e["strength"] == "strong")
        runs = pubs.get(tag) or [dict(status=r.get("status"), conclusion=r.get("conclusion"), created_at=r.get("created_at"), html_url=r.get("url"), event=r.get("event"))
                                  for r in (drel.get(tag) or {}).get("runs") or []]
        runs = sorted(runs, key=lambda r: (r.get("created_at") or "", r.get("run_attempt") or 0), reverse=True)
        fin = next((r for r in runs if r.get("status") == "completed"), None)
        blockers = [dict(num=x["num"], fix_status=x.get("fix_status"), fix_pr=x.get("fix_pr"), cls=x.get("cls"))
                    for x in ta_all.values() if x.get("tag") == tag and x.get("impact") == "blocks-release"]
        d = DEC.release_verdict(fin, blockers, [r for r in runs if r.get("status") != "completed"])
        dec[rk] = dict(verb=d["verb"], short=d["short"], by=d.get("by", "rule"))
        releases.append(dict(key=rk, tag=tag, at=pub_at(n) or n.get("at"), state=n.get("state"), verb=d["verb"], by=d.get("by", "rule"), short=d["short"],
                             n_prs=len(prs), feats=[[k, c, (nodes.get(k) or {}).get("status")] for k, c in feats.most_common(5)],
                             n_feats=len(feats), blockers=blockers, published=tag in published,
                             ev=(fin or (runs[0] if runs else {})).get("html_url") or n.get("url"), evl=["publish run", "run publish"] if runs else ["GitHub release", "GitHub release"]))
    nxt_row = dict(key=f"release:{nxt}" if f"release:{nxt}" in nodes else None, tag=nxt)

    # ---------------------------------------------------------- known red: add last-known-good (ops.db keeps ~60 days of dev builds)
    for k in known_red:
        g = (desk.get("lkg") or {}).get(k["slug"]) or {}
        k.update(green_at=at((g.get("green") or {}).get("created_at")), green_num=(g.get("green") or {}).get("number"),
                 green_url=(g.get("green") or {}).get("url"), red_since=at(g.get("red_since")), red_builds=g.get("red_builds"),
                 history_from=at(g.get("history_from")))

    # ---------------------------------------------------------- Go / No-Go for the next RC + rollback target ($GOOD)
    # ONE verdict: release_gate.py computes it once (model.overview -> release_desk.json overview.gate). This tab only renders it;
    # it never decides on its own (review 2026-11-27 P1-8). A gate that is missing is not a GO: fail closed.
    gate = None
    if desk:
        og = (desk.get("overview") or {}).get("gate")
        if not og:
            og = dict(verdict="unknown", reasons=[dict(kind="recheck", n=1, items=["overview.gate"], goto="obs/today", ev=None,
                                                      en="release gate not computed (re-run export_page_data.py)",
                                                      vi="chưa tính release gate (chạy lại export_page_data.py)")],
                      known=[], unknown=[], dev=[], counts=dict(hard=0, soft=0, known=0, unknown=0), stale_days=None,
                      summary=[dict(en="CANNOT TELL: the release gate was not computed", vi="CHƯA RÕ: chưa tính release gate", href=None)] * 3)
        lt = (desk.get("releases") or {}).get(desk.get("latest")) or {}
        st = (desk.get("releases") or {}).get(desk.get("stable")) or {}
        gate = dict(next_rc=og.get("next_rc") or desk.get("next_rc") or nxt, latest=desk.get("latest"), stable=desk.get("stable"),
                    after=og.get("after"), weekly=og.get("weekly"), notes=og.get("notes") or [], as_of=og.get("as_of"),   # round 5: same gate, whole
                    verdict=og["verdict"], reasons=og["reasons"], known=og["known"], unknown=og["unknown"], dev=og["dev"],
                    counts=og["counts"], summary=og["summary"], stale_days=og.get("stale_days"),
                    latest_art=[lt.get("n_ok"), lt.get("n_expected")], stable_art=[st.get("n_ok"), st.get("n_expected")],
                    stable_missing=[m["label"] for m in st.get("missing") or []], good=desk.get("good"), core=desk.get("core"),
                    hints=desk.get("hints") or {}, sources=desk.get("sources") or [], checked=src_at.get("registries"))

    # ---------------------------------------------------------- waiting for a maintainer: green on CPU + GPU unit, MP not run ('full' missing)
    gql = {p["number"]: p for p in ((snap.get("gh") or {}).get("prs_gql") or {}).get("nodes") or []}
    ready = []
    for x in rv.get("queue") or []:
        g = x.get("gates") or {}
        # green on DCO + quality + GPU unit and the MP suite never ran; approved PRs too (they may also need a rebase)
        # every decisions.py 'full' PR is in, so the "add 'full'" count here is the inbox count (review round 2, finding 2)
        if x["verb"] == "full" or x["verb"] in ("review", "rebase", "merge") and all(g.get(k) == "ok" for k in ("dco", "quality", "unit"))                 and g.get("mp") in ("label", "missing"):
            p = gql.get(x["num"]) or {}
            ready.append(dict(num=x["num"], key=f"pr:{x['num']}" if f"pr:{x['num']}" in nodes else None, title=x["title"], author=x.get("author"),
                              age_d=x.get("age_d"), review=x.get("review"), mergeable=p.get("mergeable"), verb=x["verb"],
                              assignees=[a["login"] for a in ((p.get("assignees") or {}).get("nodes") or [])]))
    ready.sort(key=lambda r: (r.get("review") != "APPROVED", -(r.get("age_d") or 0)))   # approved first, then oldest

    # ---------------------------------------------------------- order, counts
    order = {v: i for i, v in enumerate(DEC.TODAY)}
    rows.sort(key=lambda r: (order[r["verb"]], r["lvl"], -(datetime.fromisoformat(r["at"]).timestamp() if r.get("at") else 0)))
    mci = collections.Counter(m.get("ci") for m in ov.get("merged_ci") or [])
    keep = [x for x in rv.get("running") or [] if x["verb"] == "keep"]
    watch = dict(ci_running=len(keep), post_merge=mci.get("queued", 0) + mci.get("running", 0), known_red=len(known_red))
    git_head = ((ops.get("coming") or {}).get("scope") or {}).get("head_at")
    vcount = collections.Counter(r["verb"] for r in rows)
    return dict(made=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), snap_at=snap.get("at"), ci_at=ci24.get("at"), git_at=git_head,
                current=current, next=nxt, visible=VISIBLE, rows=rows, dec=dec,
                counts=dict(decide=len(rows), by_verb=dict(vcount), watch=sum(watch.values()), watch_parts=watch,
                            done=mci.get("passed", 0), merged_24h=len(ov.get("merged_ci") or []),
                            review_queue=sum(1 for x in rv.get("queue") or [] if x["verb"] == "review"), queue=len(rv.get("queue") or []),
                            author=sum(1 for x in rv.get("queue") or [] if x["verb"] in ("red", "dco", "author")),
                            release_decisions=decide_open),
                known_red=known_red, known_pub=known_pub, releases=releases, next_release=nxt_row, gate=gate, ready=ready,
                # the PR snapshot holds every open PR opened in the last `days` days (days=None: an old snapshot, N most recently updated)
                pr_sample=dict(n=len(gql), total=((snap.get("gh") or {}).get("prs_gql") or {}).get("totalCount") or len(gql),
                               days=((snap.get("gh") or {}).get("prs_gql") or {}).get("window_days")) if gql else None,
                desk=dict(releases=desk.get("releases") or {}, matrix=desk.get("matrix") or {}, focus=desk.get("focus") or [],
                          good=desk.get("good"), core=desk.get("core"), checked=src_at.get("registries"),
                          verdict_text=(desk.get("overview") or {}).get("verdict_text"),   # round 5 B-01: the README verdict words, one source
                          # WP-B: gating artifacts (config.GATING_ARTIFACTS) split a release's gaps into gating gaps and known issues
                          gating=sorted(((desk.get("overview") or {}).get("policy") or {}).get("gating") or []),
                          pub_owner=next((b.get("owner") for b in (desk.get("overview") or {}).get("blockers") or []
                                          if b.get("kind") in ("artifact", "publish") and b.get("owner")), None)) if desk else None,
                verbs={k: list(v) for k, v in DEC.VERBS.items()}, rules=DEC.RULE, order=DEC.TODAY)


HTML = r"""
<!-- TODAY:HTML:START -->
<section class="card" data-view="obs" data-tab="today" id="todaySec">
  <div class="head"><h2 id="tdyH">0 · Today</h2><p class="sub" id="tdySub"></p></div>
  <div id="tdyBody"></div>
</section>
<section class="card" data-view="obs" data-tab="release" id="relVerdict">
  <div class="head"><h2 id="relH">Verdict per release</h2><p class="sub" id="relSub"></p></div>
  <div id="relBody"></div>
</section>
<!-- TODAY:HTML:END -->
"""

CSS = r"""
/* TODAY:CSS:START */
.tdy-kpi{margin:2px 0 12px;font-size:14px}
.tdy-tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:4px 0 16px}
.tdy-tile{border:1px solid var(--border);border-radius:10px;padding:10px 12px;background:var(--surface-1)}
.tdy-tile .l{font-size:12px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted)}
.tdy-tile .v{font-size:28px;font-weight:700;line-height:1.15;margin:2px 0;color:var(--text-primary);font-variant-numeric:tabular-nums}
.tdy-tile .s{font-size:12px;color:var(--text-secondary);line-height:1.35;overflow-wrap:anywhere}
.tdy-tile.warn{border-color:var(--warning)}
.tdy-st{display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:650;color:var(--text-primary)}
.tdy-st i{width:8px;height:8px;border-radius:50%;background:var(--good)}
.tdy-tile.warn .tdy-st i{background:var(--warning)}
.tdy-list{border-top:1px solid var(--border)}
.tdy-row{display:grid;grid-template-columns:170px minmax(0,1.6fr) minmax(0,1.3fr) max-content;gap:4px 14px;align-items:baseline;padding:8px 4px;border-bottom:1px solid var(--border)}
.tdy-row.hd{font-size:12px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted);padding-top:6px;padding-bottom:6px}
.tdy-obj{min-width:0;display:flex;gap:8px;align-items:baseline}
#todaySec .tdy-row.hd{display:none}
.tdy-obj .t{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-secondary)}
.tdy-obj .id{font-weight:650;white-space:nowrap}
.tdy-why{color:var(--text-primary)}
.tdy-ev{font-weight:600;color:var(--accent-text);white-space:nowrap}
.tdy-v{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:750;letter-spacing:.03em;padding:2px 8px;border-radius:6px;border:1.5px solid var(--border);color:var(--text-primary);white-space:nowrap;cursor:help;margin:0 4px 2px 0;background:var(--surface-1)}
.tdy-v::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--text-muted);flex:none}
.tdy-v.t-act{border-color:var(--critical)}.tdy-v.t-act::before{background:var(--critical)}
.tdy-v.t-do{border-color:var(--warning)}.tdy-v.t-do::before{background:var(--warning)}
.tdy-v.t-ok{border-color:var(--good)}.tdy-v.t-ok::before{background:var(--good)}
.tdy-v.agent{border-style:dashed}
.tdy-v:focus-visible{outline:2px solid var(--focus);outline-offset:1px}
.tdy-more{all:unset;cursor:pointer;margin:10px 4px 0;font-size:12.5px;font-weight:600;color:var(--accent-text)}
.tdy-more:hover{text-decoration:underline}
.tdy-more:focus-visible{outline:2px solid var(--focus)}
.tdy-empty{padding:18px 4px;color:var(--text-secondary)}
.tdy-foot{margin-top:16px;display:flex;flex-direction:column;gap:6px;font-size:12.5px;color:var(--text-secondary)}
.tdy-foot button{all:unset;cursor:pointer;color:var(--accent-text);font-weight:600}
.tdy-foot button:hover{text-decoration:underline}
.tdy-foot button:focus-visible{outline:2px solid var(--focus)}
.tdy-rules{margin-top:14px;border:1px solid var(--border);border-radius:8px;padding:0 12px}
.tdy-rules>summary{cursor:pointer;padding:8px 0;font-weight:650;font-size:12.5px;color:var(--text-secondary)}
.tdy-rules dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 12px;margin:4px 0 12px;font-size:12.5px}
.tdy-rules dd{margin:0;color:var(--text-secondary)}
.tdy-tip{position:fixed;z-index:90;max-width:340px;padding:7px 10px;border-radius:8px;background:var(--surface-2);color:var(--text-primary);border:1px solid var(--border);box-shadow:0 6px 18px rgba(0,0,0,.18);font-size:12px;line-height:1.4;pointer-events:none;display:none}
/* v2 (REDESIGN_SPEC.md 3.9 / 5.2): Releases verdict = one .rd-table; chips with the .rd-chip metrics; quiet links */
.rel-feats{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;align-items:baseline}
.rel-t td.rel-tag{width:120px;white-space:nowrap}.rel-t td.rel-tag a,.rel-t td.rel-tag b{font:600 var(--fs-code)/20px var(--mono)}
.rel-t td.rel-v{width:1%;white-space:nowrap}
.rel-reg{margin-top:4px;color:var(--text-3);font-size:var(--fs-label);line-height:var(--lh-label)}
.rel-lead{margin:0 0 4px;font-size:var(--fs-body);color:var(--text-1)}.rel-next{margin:0 0 4px;color:var(--text-2)}
.rel-defect{margin:12px 0 4px;padding:10px 12px;border:1px solid var(--border);border-radius:var(--r-box);background:var(--surface-2)}.rel-defect p{margin:4px 0 0}
.rel-more>summary{cursor:pointer;color:var(--text-2);white-space:nowrap}.rel-t td.rel-n{white-space:nowrap;font-variant-numeric:tabular-nums}
.viz-root .rel-t .tdy-v,.viz-root #relVerdict .mx .tdy-v{height:20px;padding:0 8px!important;font:500 var(--fs-label)/20px var(--font)!important;letter-spacing:0!important;margin:0 6px 0 0;cursor:help;white-space:nowrap}
.viz-root .rel-t .tdy-v::before,.viz-root #relVerdict .mx .tdy-v::before{display:none!important}
#relVerdict .rel-feat a,#relVerdict .rel-t td.rel-tag a,#relVerdict .rel-t td a[data-ent]{color:var(--text-1)!important;text-decoration:none!important}
#relVerdict .rel-feat a:hover,#relVerdict .rel-t td a[data-ent]:hover{color:var(--accent-text)!important;text-decoration:underline!important}
#relVerdict .rel-reg{display:flex;align-items:center;gap:6px;min-width:0;max-width:280px;white-space:nowrap}#relVerdict .rel-miss{overflow:hidden;text-overflow:ellipsis;min-width:0}
.rel-feat{display:inline-flex;align-items:center;gap:4px;margin:0 10px 2px 0;white-space:nowrap}
.rel-feat i{width:7px;height:7px;border-radius:50%;background:var(--text-muted)}.rel-feat i.green{background:var(--text-4)}.rel-feat i.red{background:var(--critical)}
.rel-feat small,.rel-meta{color:var(--text-muted);font-size:12px}
.gng{display:grid;grid-template-columns:minmax(0,2fr) repeat(3,minmax(0,1fr));gap:10px;margin:4px 0 12px;border:1px solid var(--border);border-radius:10px;padding:10px 12px;background:var(--surface-1)}
.gng .l{font-size:12px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted);margin-bottom:4px}
.gng .v{font-size:16px;font-weight:700;color:var(--text-primary)}
.gng .s{font-size:12px;color:var(--text-secondary);line-height:1.4}
.gng ul{margin:6px 0 0;padding-left:18px;font-size:12.5px;line-height:1.55;color:var(--text-primary)}
.gng-cell{border-left:1px solid var(--border);padding-left:10px;min-width:0}
.gng-foot{grid-column:1/-1;font-size:12px;color:var(--text-muted)}
.gng-go{all:unset;cursor:pointer;color:var(--accent-text);font-weight:700;padding:0 4px}
.gng-go:focus-visible,.tdy-copy:focus-visible{outline:2px solid var(--focus)}
.tdy-hint{font-size:12px;color:var(--warning);font-weight:600}
.tdy-stale{display:inline-block;font-size:12px;font-weight:700;padding:0 6px;border-radius:5px;border:1px dashed var(--warning);color:var(--warning);white-space:nowrap;margin-left:4px}
.tdy-err{display:block;margin-top:3px;font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--critical);overflow-wrap:anywhere}
.tdy-old{color:var(--warning);font-weight:600}
.tdy-src{margin-top:4px;font-size:12px}.tdy-src>summary{cursor:pointer;color:var(--accent-text)}
.tdy-ready{margin-top:12px;border:1px solid var(--border);border-radius:8px;padding:0 12px}
.tdy-ready>summary{cursor:pointer;padding:8px 0;font-size:12.5px;color:var(--text-primary)}
.tdy-rtab{width:100%;border-collapse:collapse;font-size:var(--fs-body-sm)}
.tdy-rtab th{text-align:left;font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:var(--text-muted);padding:4px 6px;border-bottom:1px solid var(--border)}
.tdy-rtab td{padding:5px 6px;border-bottom:1px solid var(--border);vertical-align:top}
.tdy-rt{max-width:420px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tdy-rtab.mx td:not(:first-child),.tdy-rtab.mx th:not(:first-child){text-align:center}
.tdy-rtab td.cp{width:1%;text-align:right}
.mx-h{margin:18px 0 2px;font-size:14px}
.tdy-scroll{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
@media (max-width:900px){.gng{grid-template-columns:repeat(2,minmax(0,1fr))}.gng-main{grid-column:1/-1}.gng-cell{border-left:0;padding-left:0;border-top:1px solid var(--border);padding-top:6px}}
@media (max-width:520px){.gng{grid-template-columns:1fr}.tdy-rt{max-width:180px}}
@media (max-width:767px){.rel-t td.rel-tag,.rel-t td.rel-v{width:auto}.rel-t td.rel-v{grid-column:1/-1}}
@media (max-width:900px){.tdy-tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:700px){.tdy-row{grid-template-columns:auto minmax(0,1fr)}.tdy-row.hd{display:none}.tdy-why,.tdy-ev{grid-column:1/-1}.tdy-why{padding-left:2px}
  .tdy-obj{flex-wrap:wrap;row-gap:2px}.tdy-obj .t{flex:1 1 100%;white-space:normal;overflow-wrap:anywhere}}   /* v2: id and title never overlap at 375 px */
/* v2 inbox (REDESIGN_SPEC.md 5.1): a real table; rows keep class tdy-row / tdy-obj / tdy-why for the checks that read them */
.tdy-seg{margin:0 0 12px}
@media (min-width:768px){.tdy-table tr.tdy-row{display:table-row;padding:0;border:0}.tdy-table td.tdy-obj{display:table-cell}
  .tdy-table td.act{width:1%;white-space:nowrap}
  .tdy-table td.tdy-obj{width:40%;max-width:0}.tdy-table .tdy-obj .id{font-weight:600;margin-right:6px;white-space:nowrap}
  .tdy-table .tdy-obj .t{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-2);margin-top:2px}}
.tdy-table .tdy-err{display:block;margin-top:2px;font:var(--fs-code)/var(--lh-code) var(--mono);color:var(--text-2)!important}
.tdy-list{border-top:0}
@media (max-width:767px){.tdy-table .tdy-obj,.tdy-table .tdy-obj .id,.tdy-table .tdy-obj .t{min-width:0;white-space:normal;overflow-wrap:anywhere}
  .tdy-table .tdy-obj .id{display:block;font-weight:600}.tdy-table .tdy-obj .t{display:block;margin-top:2px;color:var(--text-2)}}   /* round 5: the id never runs into the title */
/* round 5: the ready-for-'full' queue becomes stacked rows below 600 px (id + title + copy, then owner / age / mergeable) */
@media (max-width:600px){.tdy-rtab:not(.mx),.tdy-rtab:not(.mx) tbody{display:block}.tdy-rtab:not(.mx) thead{display:none}
  .tdy-rtab:not(.mx) tr{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px;padding:8px 0;border-bottom:1px solid var(--divider)}
  .tdy-rtab:not(.mx) tr[hidden]{display:none}
  .tdy-rtab:not(.mx) td{display:block;padding:0;border:0;max-width:none}
  .tdy-rtab:not(.mx) td:first-child{order:0;white-space:nowrap}
  .tdy-rtab:not(.mx) td.tdy-rt{order:1;flex:1 1 0;min-width:0;white-space:normal;overflow:visible;overflow-wrap:anywhere}
  .tdy-rtab:not(.mx) td.cp{order:2;width:auto;align-self:center}
  .tdy-rtab:not(.mx) tr::after{content:"";order:3;flex-basis:100%;height:0}
  .tdy-rtab:not(.mx) td.rel-meta{order:4}.tdy-rtab:not(.mx) td.rel-meta:empty{display:none}}
/* TODAY:CSS:END */
"""

JS = r"""
<!-- TODAY:JS:START -->
<script id="todayData" type="application/json">__DATA__</script>
<script>
(function(){
  let D;try{D=JSON.parse(document.getElementById('todayData').textContent);}catch(e){return;}
  window.TODAY=D;
  const T=(en,vi)=>(window.I18N&&I18N.lang==='vi')?vi:en, L=a=>a?T(a[0],a[1]):'';
  const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
  const body=document.getElementById('tdyBody'),H=document.getElementById('tdyH'),SUB=document.getElementById('tdySub');
  let more=false;
  // one verb chip for the page: rule = solid, Trace Agent = dashed; the rule sentence is the tooltip (decisions.py)
  const chip=(verb,by)=>{const v=D.verbs[verb]||[verb,verb,'info'],rule=D.rules[verb];
    const tip=(by==='agent'?'✦ Trace Agent · ':T('Rule · ','Quy tắc · '))+(rule?L(rule):'');
    return `<span class="tdy-v t-${v[2]}${by==='agent'?' agent':''}" data-verb="${esc(verb)}" tabindex="0" data-rule="${esc(tip)}">${by==='agent'?'✦ ':''}${esc((s=>(s.charAt(0)+s.slice(1).toLowerCase()).replace(/\b(ci|dco|mp|pr|rc)\b/g,m=>m.toUpperCase()))(String(T(v[0],v[1]))))}</span>`;};   // round 3: sentence case
  window.TODAY.chip=chip;
  // v2 (REDESIGN_SPEC.md 3.6): in the inbox a verb is an ACTION, not a state - neutral tag, urgency by a priority square
  // (0 = blocks the rc, 1 = today, 2 = when you can), never by green / amber. The rule sentence stays the tooltip.
  const PRI={act:0,do:1};
  const vlab=verb=>{const v=D.verbs[verb]||[verb,verb];return (s=>(s.charAt(0)+s.slice(1).toLowerCase()).replace(/\b(ci|dco|mp|pr|rc)\b/g,m=>m.toUpperCase()))(String(T(v[0],v[1])));};
  const act=(verb,by)=>{const v=D.verbs[verb]||[verb,verb,'info'],rule=D.rules[verb];
    const tip=(by==='agent'?'✦ Trace Agent · ':T('Rule · ','Quy tắc · '))+(rule?L(rule):'');
    return `<span class="tdy-v rd-act${by==='agent'?' agent':''}" data-verb="${esc(verb)}" data-p="${PRI[v[2]]!=null?PRI[v[2]]:2}" tabindex="0" data-rule="${esc(tip)}"><i class="p" aria-hidden="true"></i>${esc(vlab(verb))}</span>`;};
  // evidence is labelled by what it is (Run, Build, Checks, Job, PR), quietly, never louder than the fact
  const evLab=s=>{const x=String(s||'');return /check/i.test(x)?'Checks':/build/i.test(x)?'Build':/\brun\b/i.test(x)?'Run':/\bjob\b/i.test(x)?'Job':/\bPR\b/.test(x)?'PR':x;};
  let filt=null;
  // WP-B (one home per fact): PR actions live on the Changes tab; this inbox keeps the rows that change the release
  const PRV=new Set(['rebase','merge','full','cancel']),ROWS=D.rows.filter(r=>!PRV.has(r.verb)),PRR=D.rows.filter(r=>PRV.has(r.verb));
  const taChip=t=>t?`<span class="tdy-v agent" tabindex="0" data-rule="${esc('✦ Trace Agent · '+(t.tag||'')+' · '+(t.impact||''))}">✦ ${esc(t.cls||'')}</span>`:'';
  const ent=(k,lab)=>k&&window.ENT?ENT.a(k,lab):`<b>${esc(lab)}</b>`;
  const ageH=()=>D.snap_at?(Date.now()-Date.parse(D.snap_at))/36e5:null;
  const fmtAge=h=>h==null?'–':h<1?T('< 1 h','< 1 giờ'):h<48?Math.round(h)+T(' h',' giờ'):Math.round(h/24)+T(' d',' ngày');
  const ut=s=>s?String(s).replace('T',' ').slice(0,16)+' UTC':'–';
  const hOf=s=>s?(Date.now()-Date.parse(/[zZ]|[+-]\d\d:\d\d$/.test(s)?s:String(s).replace(' ','T')+'Z'))/36e5:null;
  const staleChip=s=>{const h=hOf(s);return h!=null&&h>48?`<span class="tdy-stale" title="${esc(T('Source data is older than 48 h','Dữ liệu nguồn cũ hơn 48 giờ'))}">${T('data','dữ liệu')} ${fmtAge(h)}</span>`:'';};
  // Go / No-Go for the next RC + rollback target: facts from the registries (ops-app/ops.db), read from today.json
  function strip(){const g=D.gate;if(!g)return '';
    const V={no_go:['t-act',T('NO-GO for '+g.next_rc,'KHÔNG CẮT RC '+g.next_rc)],unknown:['t-do',T('CANNOT TELL for '+g.next_rc,'CHƯA RÕ cho '+g.next_rc)],go_with_items:['t-do',T('GO with open items','CẮT RC ĐƯỢC, còn việc mở')],go:['t-ok','GO']}[g.verdict]||['t-do',esc(g.verdict)];
    const rs=g.reasons.filter(r=>r.n).map(r=>`<li><b>${r.n}</b> ${esc(T(r.en,r.vi))}${r.items&&r.items.length?` <span class="rel-meta obsraw">· ${esc((T(r.show,r.show_vi)||r.items).slice(0,4).join(', '))}${r.items.length>4?' …':''}</span>`:''}`+
      `${r.hinted&&r.hinted.length?` <span class="tdy-hint">⚑ ${esc(T(r.hinted.join(', ')+' look already decided',r.hinted.join(', ')+' có vẻ đã được quyết'))}</span>`:''} <button type="button" class="gng-go" data-goto="${esc(r.goto)}">→</button></li>`).join('');
    const art=a=>a&&a[1]?`${a[0]}/${a[1]}`:'–';
    const gd=g.good;
    return `<div class="gng"><div class="gng-main"><div class="l">${T('Next RC','RC tiếp theo')} <span class="tdy-hint" title="${esc(T('One verdict from release_gate.py: fixed rules over measured data, no AI','Một kết luận từ release_gate.py: quy tắc cố định trên dữ liệu đo được, không dùng AI'))}">${T('rule verdict','kết luận theo quy tắc')}</span></div><span class="tdy-v ${V[0]}" style="font-size:13px">${esc(V[1])}</span><ul>${rs||'<li>'+T('Nothing blocks.','Không có gì chặn.')+'</li>'}</ul>`+
      (g.known&&g.known.length?`<div class="rel-meta" data-gate="known" title="${esc(g.known.map(k=>k.title||k.code).join('\n'))}">${T(g.known.length+' known issue'+(g.known.length>1?'s':'')+', not blocking: ',g.known.length+' vấn đề đã biết, không chặn: ')}<span class="obsraw">${esc(g.known.slice(0,3).map(k=>k.code).join(', '))}${g.known.length>3?' …':''}</span></div>`:'')+`</div>`+
      `<div class="gng-cell"><div class="l">${T('Latest tag','Tag mới nhất')}</div><div class="v">${ent('release:'+g.latest,g.latest)}</div><div class="s">${T('artifacts OK','artifact đạt')} <b>${art(g.latest_art)}</b></div></div>`+
      `<div class="gng-cell"><div class="l">${T('Stable (users have)','Stable (người dùng đang dùng)')}</div><div class="v">${ent('release:'+g.stable,g.stable)}</div><div class="s">${T('artifacts OK','artifact đạt')} <b>${art(g.stable_art)}</b>${g.stable_missing.length?'<br>'+T('missing','thiếu')+': <span class="obsraw">'+esc(g.stable_missing.join(', '))+'</span>':''}</div></div>`+
      `<div class="gng-cell"><div class="l">${T('Rollback target','Bản rollback')}</div><div class="v">${gd?`<a href="${esc(gd.url)}" target="_blank" rel="noopener">${esc(gd.tag)}</a>`:'–'}</div>`+
      `<div class="s" title="${esc(T('Rule: newest final/post tag whose core artifacts are present and correct: ','Quy tắc: tag final/post mới nhất có đủ artifact lõi: ')+(g.core||[]).join(', '))}">${T('newest final/post with core artifacts OK','final/post mới nhất có đủ artifact lõi')} ⓘ${gd&&gd.gaps.length?'<br>'+T('not core, missing','ngoài lõi, thiếu')+': <span class="obsraw">'+esc(gd.gaps.join(', '))+'</span>':''}</div></div>`+
      `<div class="gng-foot">${T('Registries checked','Kiểm tra registry lúc')} ${esc(ut(g.checked))} ${staleChip(g.checked)}</div></div>`;}
  function tiles(){const c=D.counts,h=ageH(),old=h!=null&&h>6;
    const src=(D.gate&&D.gate.sources)||[];
    const oldest=src.filter(s=>['snapshot','registries','trace_agent','release_prep'].includes(s.key)&&s.at).map(s=>({...s,h:hOf(s.at)})).sort((a,b)=>b.h-a.h)[0];
    const srcList=src.map(s=>{const sh=hOf(s.at);return `<div class="${sh!=null&&sh>48?'tdy-old':''}">${esc(T(s.en,s.vi))}: ${fmtAge(sh)}</div>`;}).join('');
    const kinds=D.order.filter(v=>c.by_verb[v]&&!PRV.has(v)).map(v=>`${c.by_verb[v]} ${T(D.verbs[v][0],D.verbs[v][1]).toLowerCase()}`).join(' · ');
    const t=(l,v,s,cls)=>`<div class="tdy-tile${cls?' '+cls:''}"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${s}</div></div>`;
    // round 3 (A_visual 4.5): one line of counts instead of 4 cards; the data-age card moved to the header "Data" item
    return `<p class="tdy-kpi">`+[`<span title="${esc(kinds)}"><b>${ROWS.length}</b> ${T('to decide','cần quyết')}</span>`,   // round 6 (regression review T-h): the old, clearer words
      `<span title="${esc(T(`CI running ${c.watch_parts.ci_running} · post-merge CI ${c.watch_parts.post_merge} · known issues on dev ${c.watch_parts.known_red}`,`CI đang chạy ${c.watch_parts.ci_running} · CI sau merge ${c.watch_parts.post_merge} · vấn đề đã biết trên dev ${c.watch_parts.known_red}`))}"><b>${c.watch}</b> ${T('to watch','theo dõi')}</span>`,
      `<span title="${esc(T(`of ${c.merged_24h} merged in 24 h: post-merge CI green`,`trên ${c.merged_24h} PR merge trong 24 giờ: CI sau merge xanh`))}"><b>${c.done}</b> ${T('done today','xong hôm nay')}</span>`].join(' · ')+`</p>`;}
  function row(r){
    const obj=r.key?ent(r.key,r.label):`<b>${esc(r.label)}</b>`;
    const ev=r.ev?`<a class="tdy-ev rd-ev" data-ev href="${esc(r.ev)}"${/^#/.test(r.ev)?'':' target="_blank" rel="noopener"'} title="${esc(L(r.evl))}">${esc(evLab(L(r.evl)))}${/^#/.test(r.ev)?' →':' ↗'}</a>`:'';
    const pr=/^pr:/.test(r.key||'');
    return `<tr class="tdy-row${pr?' pr':''}" data-verb="${esc(r.verb)}"><td class="act">${act(r.verb,r.by)}${r.by!=='agent'&&r.ta?' '+taChip(r.ta):''}</td>`+
      `<td class="tdy-obj"${pr?` title="${esc(r.title||'')}"`:''}><span class="id">${obj}</span><span class="t${r.raw?' obsraw':''}" title="${esc(r.note||r.title||'')}">${esc(r.title||'')}</span></td>`+
      `<td class="tdy-why wide">${esc(L(r.short))} ${staleChip(r.src)}${(r.errors||[]).filter(e=>e.line&&!/^\(no error line/.test(e.line)).map(e=>`<span class="tdy-err sub code obsraw" title="${esc(e.job)}">${esc(e.line)}</span>`).join('')}</td><td class="ev">${ev}</td></tr>`;}
  const CPI='<svg class="g" viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/></svg>',OKI='<svg class="g" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>';
  const cpBtn=c=>`<button type="button" class="rd-btn sm ghost icon tdy-copy" data-cmd="${esc(c)}" title="${esc(c)}" aria-label="${esc(T('Copy command','Chép lệnh'))}">${CPI}</button>`;   // per-row copy = a small icon button
  function copyCmd(b){const c=b.dataset.cmd,done=()=>{b.innerHTML=OKI;b.setAttribute('aria-label',T('Copied','Đã chép'));setTimeout(()=>{b.innerHTML=CPI;b.setAttribute('aria-label',T('Copy command','Chép lệnh'));},1500);};
    if(navigator.clipboard)navigator.clipboard.writeText(c).then(done,()=>prompt('',c));else prompt('',c);}
  // PRs green on CPU + GPU unit whose MP suite has not run: a maintainer reviews, then adds 'full'. Not a rule verb (they are not approved).
  // review 3 (finding 5): one classifier (decisions.py verb of each PR) for every PR count, and the PR sample size beside it
  const verbSplit=R=>{const c={};R.forEach(p=>{c[p.verb]=(c[p.verb]||0)+1;});return D.order.concat(['review']).filter((v,i,a)=>c[v]&&a.indexOf(v)===i).map(v=>`${c[v]} ${v==='full'?T('need the full label','cần gắn nhãn full'):esc(vlab(v).toLowerCase())}`).join(' · ');};
  const sample=()=>{const S=D.pr_sample;return S&&S.total>S.n?(S.days?` <span class="rel-meta" data-ux="pr-sample" title="${esc(T(`Every open PR opened in the last ${S.days} days is analysed; ${S.total-S.n} older open PRs are out of scope.`,`Phân tích mọi PR đang mở được tạo trong ${S.days} ngày qua; ${S.total-S.n} PR mở cũ hơn nằm ngoài phạm vi.`))}">· ${T(`${S.n} PRs opened in the last ${S.days} days (of ${S.total} open)`,`${S.n} PR tạo trong ${S.days} ngày qua (trên ${S.total} PR đang mở)`)}</span>`:` <span class="rel-meta" data-ux="pr-sample" title="${esc(T('The PR snapshot holds the most recently updated open PRs only (pr_pages).','Snapshot PR chỉ giữ các PR mở cập nhật gần nhất (pr_pages).'))}">· ${T(`sample: ${S.n} of ${S.total} open PRs`,`mẫu: ${S.n} / ${S.total} PR đang mở`)}</span>`):'';};
  function readyBox(){const R=D.ready||[];if(!R.length)return '';
    const cmd=n=>`gh pr edit ${n} --repo LMCache/LMCache --add-label full`;
    // GitHub leaves 'mergeable' UNKNOWN until it computes it: say so once in the header, a dash in the row; no column when no row has a value
    const hasM=R.some(p=>p.mergeable&&p.mergeable!=='UNKNOWN'),mCell=p=>hasM?`<td class="rel-meta">${p.mergeable&&p.mergeable!=='UNKNOWN'?esc(p.mergeable==='MERGEABLE'?T('Yes','Có'):p.mergeable==='CONFLICTING'?T('Conflict','Xung đột'):p.mergeable):'–'}</td>`:'';
    const rowsH=R.map(p=>`<tr><td>${p.key?ent(p.key,'#'+p.num):'<b>#'+p.num+'</b>'}</td><td class="tdy-rt obsraw">${esc(p.title)}</td><td class="rel-meta">${p.assignees&&p.assignees.length?'<b>'+esc(p.assignees.join(', '))+'</b>':esc(p.author||'')+' <small>('+T('author','tác giả')+')</small>'}${p.review==='APPROVED'?' <span class="rd-chip pass">'+T('Approved','Đã duyệt')+'</span>':''}${p.verb==='rebase'?' <span class="rd-chip attn">'+T('Rebase first','Rebase trước')+'</span>':''}</td>`+
      `<td class="rel-meta">${p.age_d!=null?Math.round(p.age_d)+T(' d',' ngày'):''}</td>${mCell(p)}`+
      `<td class="cp">${cpBtn(cmd(p.num))}</td></tr>`).join('');
    return `<details class="tdy-ready"><summary><b>${R.length}</b> ${T("PRs have not run the required k3-multiprocess-test yet","PR chưa chạy k3-multiprocess-test (bắt buộc)")}: ${verbSplit(R)}${sample()}</summary>`+
      `<div class="tdy-scroll"><table class="tdy-rtab"><thead><tr><th>PR</th><th>${T('Title','Tiêu đề')}</th><th>${T('Owner','Phụ trách')}</th><th>${T('Age','Tuổi')}</th>${hasM?`<th>${T('Mergeable','Merge được')}</th>`:''}<th></th></tr></thead><tbody>${rowsH}</tbody></table></div>`+
      `<div class="rel-meta">${T('Approved first, then oldest. Owner = GitHub assignee; most PRs have none, then the author is shown.','PR đã duyệt lên trước, rồi cũ nhất. Phụ trách = người được giao trên GitHub; đa số PR không có, khi đó hiện tác giả.')}${hasM?' '+T('Mergeable – = not computed by GitHub yet.','Merge được – = GitHub chưa tính.'):''}</div></details>`;}
  const redLine=x=>`${ent(x.key,x.slug+' #'+x.number)} <span class="rel-meta">(${x.green_at?T('last green','xanh cuối')+' '+(x.green_url?`<a href="${esc(x.green_url)}" target="_blank" rel="noopener">#${x.green_num}</a>`:'#'+x.green_num)+' '+esc(x.green_at.slice(0,10)):T('no green build since','không có build xanh từ')+' '+esc((x.history_from||'').slice(0,10))}${x.red_builds?' · '+x.red_builds+' '+T(x.red_builds===1?'red build after it':'red builds after it','build đỏ sau đó'):''})</span>`;
  function render(){
    const c=D.counts;
    H.textContent=T('Action inbox','Hộp việc hôm nay');   // v2: no section numbers in visible headings
    SUB.textContent=T(`What changes the release, most urgent first. PR actions are on the Changes tab. Source: PR and CI snapshot ${ut(D.snap_at)}.`,`Việc làm thay đổi bản phát hành, gấp nhất ở trên. Hành động với PR nằm ở tab Thay đổi. Nguồn: snapshot PR và CI ${ut(D.snap_at)}.`);   // round 3 (B_content #38)
    const hd=`<thead><tr><th>${T('Action','Hành động')}</th><th>${T('Item','Đối tượng')}</th><th>${T('Why','Vì sao')}</th><th class="ev"><span class="ux-sr">${T('Evidence','Bằng chứng')}</span></th></tr></thead>`;
    const R=filt?ROWS.filter(r=>r.verb===filt):ROWS;
    const vis=more?R:R.slice(0,D.visible),rest=R.length-vis.length;
    const cnt={};ROWS.forEach(r=>{cnt[r.verb]=(cnt[r.verb]||0)+1;});const used=D.order.filter(v=>cnt[v]);
    const seg=used.length>1?`<div class="rd-seg tdy-seg" role="group" aria-label="${esc(T('Filter by action','Lọc theo hành động'))}"><button type="button" data-f="" aria-pressed="${!filt}">${T('All','Tất cả')} <span class="n">${ROWS.length}</span></button>`+
      used.map(v=>`<button type="button" data-f="${esc(v)}" aria-pressed="${filt===v}">${esc(vlab(v))} <span class="n">${cnt[v]}</span></button>`).join('')+`</div>`:'';
    // round 2 B4: built from the PR / CI snapshot; when it is old the rows may contradict the verdict banner above
    const sH=hOf(D.snap_at),stl=sH>48?`<div class="ux-stalebox" style="margin:0 0 8px"><b>${T(`Built from the snapshot of ${ut(D.snap_at)} (${fmtAge(sH)} old).`,`Dựng từ snapshot ${ut(D.snap_at)} (đã ${fmtAge(sH)}).`)}</b> ${T('Rows may be out of date: the verdict banner and the top blocker above use the current release data and win when they disagree.','Các dòng có thể đã cũ: banner kết luận và top blocker phía trên dùng dữ liệu release hiện tại và được ưu tiên khi hai bên khác nhau.')}</div>`:'';
    const list=ROWS.length?`${stl}${seg}<div class="tdy-list tdy-scroll${sH>48?' tdy-old':''}"><table class="rd-table rd-list tdy-table">${hd}<tbody>${vis.map(row).join('')}</tbody></table></div>`+(rest>0?`<button type="button" class="tdy-more" id="tdyMore">${T(`Show ${rest} more`,`Hiện thêm ${rest}`)}</button>`:''):
      `<div class="tdy-empty">${T('No CI or PR item needs you here. The release decision is in the banner above.','Ở đây không có việc CI hay PR nào cần bạn. Quyết định release nằm ở banner phía trên.')}</div>`;   // round 5 T10: do not contradict the banner
    const foot=`<div class="tdy-foot">`+
      (c.release_decisions.length?`<div>${T(`Release owner decisions still open: ${c.release_decisions.join(', ')}`,`Quyết định của Người phụ trách release còn mở: ${c.release_decisions.join(', ')}`)} · <button type="button" data-goto="obs/coming">${T('Release plan','Kế hoạch release')} →</button></div>`:'')+
      // round 5 T11: the number is every analysed open PR, not the PRs waiting for review: say the split
      `<div data-tdy="to-changes"><b>${c.queue!=null?c.queue:PRR.length}</b> ${T('open PRs analysed','PR đang mở đã phân tích')}${c.queue!=null&&c.review_queue!=null?`: ${c.review_queue} ${T('wait for review','chờ review')} · ${PRR.length} ${T(PRR.length===1?'needs an action':'need an action','cần xử lý')}${PRR.length?' ('+verbSplit(PRR)+')':''} · ${c.author} ${T(c.author===1?'waits for the author':'wait for the author','chờ tác giả')}`:(PRR.length?': '+verbSplit(PRR):'')} · <button type="button" data-goto="obs/overlap">${T('Changes','Thay đổi')} →</button></div>`+
      `</div>`;
    const rules=`<details class="tdy-rules"><summary>${T('How each action label is chosen','Cách chọn từng nhãn hành động')}</summary><dl>`+
      Object.keys(D.rules).map(v=>`<dt>${chip(v,v==='block'?'agent':'rule')}</dt><dd>${esc(L(D.rules[v]))}</dd>`).join('')+`</dl><p class="rel-meta">${T('Source: decisions.py','Nguồn: decisions.py')}</p></details>`;
    // the Release Desk sections (build_desk.py) above already show verdict, $GOOD and blockers: no second Go/No-Go strip then
    // ready-for-'full' queue: one copy only, on Rebase risk (#ovReady, merged 2026-11-24); here a count + link
    const readyLine=()=>{const n=(D.ready||[]).length;return n?`<div class="tdy-foot"><div><b>${n}</b> ${T("PRs have not run the required k3-multiprocess-test yet","PR chưa chạy k3-multiprocess-test (bắt buộc)")}: ${verbSplit(D.ready)} · <button type="button" data-goto="obs/overlap">${T('Rebase risk','Rủi ro rebase')} →</button></div></div>`:'';};
    body.innerHTML=(document.getElementById('dkWhere')?'':strip())+tiles()+list+foot+rules;
    const m=document.getElementById('tdyMore'); if(m) m.addEventListener('click',()=>{more=true;render();});
    body.querySelectorAll('.tdy-seg [data-f]').forEach(b=>b.addEventListener('click',()=>{filt=b.dataset.f||null;more=false;render();
      const nb=body.querySelector(`.tdy-seg [data-f="${filt||''}"]`);if(nb)nb.focus();}));
    body.querySelectorAll('.tdy-copy').forEach(b=>b.addEventListener('click',()=>copyCmd(b)));
  }
  // tooltip for [data-rule] chips anywhere on the page (Today rows and entity cards)
  const tip=document.createElement('div');tip.className='tdy-tip';tip.setAttribute('role','tooltip');
  const showTip=e=>{const t=e.target.closest&&e.target.closest('[data-rule]');if(!t){tip.style.display='none';return;}
    if(!tip.isConnected)(document.querySelector('.viz-root')||document.body).appendChild(tip);
    tip.textContent=t.getAttribute('data-rule');tip.style.display='block';const r=t.getBoundingClientRect();
    let x=r.left,y=r.bottom+6;if(x+tip.offsetWidth>innerWidth-8)x=innerWidth-8-tip.offsetWidth;if(y+tip.offsetHeight>innerHeight-8)y=r.top-6-tip.offsetHeight;
    tip.style.left=Math.max(8,x)+'px';tip.style.top=y+'px';};
  document.addEventListener('pointerover',showTip);document.addEventListener('focusin',showTip);
  document.addEventListener('scroll',()=>{tip.style.display='none';},true);
  document.addEventListener('keydown',e=>{if(e.key==='Escape')tip.style.display='none';});
  // Releases tab: verdict per release, decision first (PRs -> features -> blockers -> evidence)
  // WP-B (content plan 4.4): headline first, then the source line, the standing defect ONCE, the registry check, the table
  const ownG=o=>{if(!o||!o.who)return T('no owner set','chưa có người phụ trách');const tk=String(o.who).split(/[\s,]+/).filter(Boolean),nm=tk.filter(x=>!/^\+\d+$/.test(x)),n=nm.length+tk.filter(x=>/^\+\d+$/.test(x)).reduce((a,x)=>a+(+x.slice(1)),0),g=/codeowners/.test(o.how||'');
    return `<span data-own="${g?'group':'person'}" title="${esc(o.who+(g?T(' · nobody is assigned; these are the CODEOWNERS of publish.yml',' · chưa ai được giao; đây là CODEOWNERS của publish.yml'):''))}">${g?'CODEOWNERS: ':''}<span class="obsraw">@${esc(nm[0]||'')}${n>1?' +'+(n-1):''}</span></span>`;};
  // registry detail text is data from collect_release.py: the three fixed phrases get a Vietnamese form, a wrong version shows the version
  const dtl=d=>{const w=String(d||'').match(/^Wrong version on PyPI: (\S+)\.(?:\s|$)/);if(w)return T('is ','là ')+w[1];
    return ({'no tag':T('no tag','chưa có tag'),'not on PyPI':T('not on PyPI','chưa có trên PyPI'),'per-arch tags only, no multi-arch tag':T('per-arch tags only, no multi-arch tag','chỉ có tag theo kiến trúc, chưa có tag multi-arch')})[d]||d;};
  function renderRel(){const sec=document.getElementById('relVerdict');if(!sec||!D.releases)return;
    const first=document.querySelector('section[data-view="obs"][data-tab="release"]:not(#relVerdict)');if(first&&sec.nextElementSibling!==first)first.before(sec);
    const DK=D.desk||{releases:{}},GA=new Set(DK.gating||[]),RL=D.releases,X=t=>DK.releases[t];
    // a wrong version that repeats on 3+ listed releases is ONE standing defect: shown once, not as a gap on every row (decision 1)
    const WV=/^Wrong version on PyPI: (\S+)\.(?:\s|$)/,occ={};
    RL.forEach(r=>((X(r.tag)||{}).missing||[]).forEach(m=>{if(WV.test(m.detail||''))(occ[m.code]=occ[m.code]||[]).push({tag:r.tag,ver:(m.detail.match(WV)||[])[1],label:m.label});}));
    const REC=Object.entries(occ).filter(([,v])=>v.length>=3),isRec=m=>WV.test(m.detail||'')&&REC.some(([c])=>c===m.code);
    const split=tag=>{const x=X(tag);if(!x||x.verdict==='no_data')return null;const ms=(x.missing||[]).filter(m=>!isRec(m));
      return {x,gate:ms.filter(m=>GA.has(m.code)),known:ms.filter(m=>!GA.has(m.code)),all:(x.missing||[]).filter(m=>GA.has(m.code))};};
    const nm=m=>esc(m.label)+(m.detail&&!WV.test(m.detail)?` <span class="rel-meta">(${esc(dtl(m.detail))})</span>`:'');
    const RULE=T('Status = the registry verdict: Shipped (every expected artifact present and correct) · Missing artifacts · Not shipped · Publishing · Not checked. ','Trạng thái = kết luận từ registry: Đã phát hành đủ (mọi artifact cần có đều có và đúng) · Thiếu artifact · Chưa phát hành · Đang publish · Chưa kiểm tra. ')+T('Rule: a gap gates when the artifact is on the gating list (','Quy tắc: thiếu sót có tính chặn khi artifact nằm trong danh sách chặn (')+[...GA].join(', ')+T('). Any other gap is a known issue. Checked in PyPI, GitHub Releases and Docker Hub.','). Thiếu sót khác là vấn đề đã biết. Kiểm tra trực tiếp PyPI, GitHub Releases, Docker Hub.');
    // round 5 B-01: the status word of a release is the backend verdict (model.verdict, the README verdict table) and nothing else:
    // Shipped / Missing artifacts / Not shipped / Publishing / Not checked. A recurring gap is still a gap of that release.
    // round 5 B-09: Trace Agent data (frozen) never sets the status of a release; its finding stays as a dated note in the row.
    const VT=DK.verdict_text||{shipped:['Shipped','Đã phát hành đủ'],partial:['Missing artifacts','Thiếu artifact'],publish_failed:['Not shipped','Chưa phát hành'],in_progress:['Publishing','Đang publish'],no_data:['Not checked','Chưa kiểm tra']};
    const stat=r=>{const x=X(r.tag),v=x&&VT[x.verdict]?x.verdict:'no_data',s=split(r.tag),g=s?s.all.length:0;
      // round 6 (regression review, Shipped): the verdict word stays; red only when the row has a gating gap other than the recurring defect
      const own=s?s.all.filter(m=>!isRec(m)).length:0;
      return [{shipped:'t-ok',partial:own?'t-act':'t-do',publish_failed:'t-act',in_progress:'t-do',no_data:''}[v],T(VT[v][0],VT[v][1])];};
    const recMark=m=>`<span class="rel-meta" data-ux="rec-mark" title="${esc(m.label+': '+T('wrong version · recurring defect, described once above','sai version · lỗi lặp lại, mô tả một lần ở trên'))}">${T('recurring defect','lỗi lặp lại')} ↑</span>`;
    const TAat=(((D.gate||{}).sources||[]).find(s=>s.key==='trace_agent')||{}).at;
    const hd=`<thead><tr class="rel-row hd"><th>${T('Release','Bản phát hành')} <span class="rel-meta">(${T('dates in UTC','ngày theo UTC')})</span></th><th>${T('Status','Trạng thái')}</th><th>${T('Artifacts','Artifact')}</th><th>${T('Gating gaps','Thiếu sót có tính chặn')}</th><th>${T('Known issues','Vấn đề đã biết')}</th><th>${T('Changed','Thay đổi')}</th><th class="ev"><span class="ux-sr">${T('Evidence','Bằng chứng')}</span></th></tr></thead>`;
    const row=r=>{const s=split(r.tag),st=stat(r),bl=r.blockers.map(b=>`${ent('pr:'+b.num,'#'+b.num)} <span class="rel-meta">${b.fix_pr?T('fixed by','sửa bởi')+' '+ent('pr:'+b.fix_pr,'#'+b.fix_pr):T('Trace Agent finding, no fix known to it','Trace Agent phát hiện, nó chưa thấy bản sửa')}</span> ${staleChip(TAat)}`);
      return `<tr class="rel-row"><td class="rel-tag">${ent(r.key,r.tag)}<span class="sub">${esc((r.at||'').slice(0,10))} · ${r.n_prs} PR</span></td>`+
      `<td class="rel-v"><span class="tdy-v ${st[0]}" data-verb="${esc(r.verb)}" tabindex="0" data-rule="${esc(RULE)}">${esc(st[1])}</span></td>`+
      `<td class="rel-n">${s?`${s.x.n_ok} / ${s.x.n_expected}`:'–'}</td>`+
      `<td class="wide">${s&&s.all.length?s.all.map(m=>isRec(m)?recMark(m):nm(m)).join('<br>'):'<span class="rel-meta">–</span>'}</td>`+
      `<td class="wide">${(s?s.known.map(nm):[]).concat(bl).join('<br>')||'<span class="rel-meta">–</span>'}</td>`+
      `<td>${r.n_feats?`<details class="rel-more"><summary>${r.n_feats} ${T(r.n_feats===1?'area':'areas','area')}</summary><ul class="rel-feats">${r.feats.map(([k,c,s_])=>`<li class="rel-feat"><i class="${esc(s_||'')}"></i>${ent(k,k.split(':')[1])}<small>${c}</small></li>`).join('')}${r.n_feats>5?`<li class="rel-meta">+${r.n_feats-5}</li>`:''}</ul></details>`:'<span class="rel-meta">–</span>'}</td>`+
      `<td class="ev">${r.ev?`<a class="rd-ev" data-ev href="${esc(r.ev)}" target="_blank" rel="noopener">${esc(L(r.evl))} ↗</a>`:''}</td></tr>`;};
    // headline: the newest tag, counted by the gate's own rule (standing defects included)
    const r0=RL[0],s0=r0&&split(r0.tag),g0=s0?s0.all:[];
    const st0=r0?stat(r0):null,gd0=DK.good;
    // round 5 B-16b: the rollback target is a visible line (it used to sit in a description that is hidden by default), with its own gaps
    const rollL=gd0?`<p class="rel-next" data-ux="rollback"><b>${T('Rollback target','Bản rollback')}:</b> <a class="rd-ev" href="${esc(gd0.url||'#')}" target="_blank" rel="noopener">${esc(gd0.tag)} ↗</a>${(gd0.gaps||[]).length?` · ${T('its own gaps','thiếu sót của chính nó')}: <span class="obsraw">${esc(gd0.gaps.join(', '))}</span>`:''}</p>`:'';
    const lead=s0?`<p class="rel-lead" data-ux="shipped-lead"><span class="tdy-v ${st0[0]}" data-ux="shipped-status">${esc(st0[1])}</span> <b>${esc(r0.tag)}: ${T(`${s0.x.n_ok} of ${s0.x.n_expected} artifacts published`,`đã publish ${s0.x.n_ok} / ${s0.x.n_expected} artifact`)}</b> · ${g0.length?T(`${g0.length} gating gap${g0.length>1?'s':''}`,`${g0.length} thiếu sót có tính chặn`)+' ('+g0.map(m=>esc(m.label)+(WV.test(m.detail||'')?T(': wrong version',': sai version'):'')).join(', ')+')':T('no gating gap','không thiếu artifact có tính chặn')}`+
      `${s0.known.length?' · '+T(`${s0.known.length} known issue${s0.known.length>1?'s':''}`,`${s0.known.length} vấn đề đã biết`):''}.</p>`+
      (g0.length?`<p class="rel-next" data-ux="shipped-next"><b>${T('Next','Việc tiếp theo')}:</b> ${T(`fix the gating gap${g0.length>1?'s':''} of ${esc(r0.tag)} before the next rc`,`xử lý thiếu sót có tính chặn của ${esc(r0.tag)} trước rc tiếp theo`)} · ${T('owner','phụ trách')}: ${ownG(DK.pub_owner)} · <a class="rd-ev" href="#obs/today">${T('commands in Triage','lệnh ở tab Phân loại')} →</a></p>`:''):'';
    const src=`<p class="ux-srcl" data-ux="shipped-source">${T('Source','Nguồn')}: PyPI, Docker Hub, GitHub Releases${DK.checked?' · '+T('checked','kiểm tra lúc')+' '+esc(ut(DK.checked)):''} · ${T(`newest ${RL.length} releases`,`${RL.length} bản mới nhất`)}</p>`;
    const defect=REC.map(([code,v])=>{const pkg=code.split(':')[1],newest=v[0],oldest=v[v.length-1];
      return `<div class="rel-defect" data-ux="standing-defect"><b>${T('Recurring defect','Lỗi lặp lại')} · ${esc(newest.label)}</b> <span class="tdy-v t-act">${GA.has(code)?T('gates the next rc','chặn rc tiếp theo'):T('known issue','vấn đề đã biết')}</span>`+
        `<p>${T(`${esc(pkg)} on PyPI is ${esc(newest.ver)}, not ${esc(String(newest.tag).replace(/^v/,''))}: the CLI upload job publishes a dev version. <code>pip install ${esc(pkg)}</code> gets a dev build. Every release since ${esc(oldest.tag)} has it (${v.length} of the ${RL.length} listed). Each of those rows is marked “recurring defect ↑”; it is described once, here.`,
          `${esc(pkg)} trên PyPI là ${esc(newest.ver)}, không phải ${esc(String(newest.tag).replace(/^v/,''))}: job upload CLI phát hành bản dev. <code>pip install ${esc(pkg)}</code> ra bản dev. Mọi bản phát hành từ ${esc(oldest.tag)} đều bị (${v.length} / ${RL.length} bản liệt kê). Mỗi dòng đó được đánh dấu “lỗi lặp lại ↑”; lỗi chỉ mô tả một lần, ở đây.`)}</p>`+
        `<p class="rel-meta">${T('Next','Việc tiếp theo')}: ${T(`fix the ${esc(pkg)} upload job in publish.yml`,`sửa job upload ${esc(pkg)} trong publish.yml`)} · ${T('owner','phụ trách')}: ${ownG(DK.pub_owner)} · <a class="rd-ev" href="https://pypi.org/project/${esc(pkg)}/#history" target="_blank" rel="noopener">PyPI ↗</a></p></div>`;}).join('');
    document.getElementById('relH').textContent=T('Shipped: what users got','Đã phát hành: người dùng nhận được gì');
    document.getElementById('relSub').textContent=T('Newest first. Hover a status for its rule.','Mới nhất ở trên. Rê chuột lên trạng thái để xem quy tắc.');
    document.getElementById('relBody').innerHTML=lead+rollL+src+defect+matrixBox()+
      `<h3 class="mx-h">${T('Every release','Từng bản phát hành')}</h3><div class="tdy-scroll"><table class="rd-table rd-list rel-t">${hd}<tbody>${RL.map(row).join('')}</tbody></table></div>`;}
  function matrixBox(){const M=D.desk;if(!M||!M.focus.length)return '';
    const tags=M.focus.filter(t=>M.matrix[t]);const codes=M.matrix[tags[0]].map(r=>r.code);const by={};
    tags.forEach(t=>M.matrix[t].forEach(r=>{(by[r.code]=by[r.code]||{})[t]=r;}));
    const cell=r=>{if(!r||!r.expected)return '<span class="rel-meta">—</span>';if(r.present==null)return '?';
      const k=r.ok?['t-ok','✓']:r.present?['t-do','!']:['t-act','✗'];
      return `<a class="tdy-v ${k[0]}" href="${esc(r.url||'#')}" target="_blank" rel="noopener" title="${esc([r.ref,r.detail].filter(Boolean).join(' · '))}">${k[1]}</a>${!r.ok&&r.detail?`<div class="rel-meta">${esc(dtl(r.detail))}</div>`:''}`;};
    const gd=M.good;
    return `<h3 class="mx-h">${T('Registry check, newest tags','Kiểm tra registry, các tag mới nhất')}</h3>`+
      `<p class="sub">${T('✓ present and correct · ! present but wrong (e.g. per-arch tags only, wrong version) · ✗ missing · — not expected for this kind of tag.','✓ có và đúng · ! có nhưng sai (vd. chỉ tag per-arch, sai version) · ✗ thiếu · — không yêu cầu cho loại tag này.')}`+
      (gd?` ${T('Rollback target','Bản rollback')}: <b>${esc(gd.tag)}</b>.`:'')+`</p>`+
      `<div class="tdy-scroll"><table class="tdy-rtab mx"><thead><tr><th>Artifact</th>${tags.map(t=>`<th>${esc(t)}</th>`).join('')}</tr></thead><tbody>`+
      codes.map(c=>`<tr><td>${esc(by[c][tags[0]].label)}</td>${tags.map(t=>`<td>${cell(by[c][t])}</td>`).join('')}</tr>`).join('')+`</tbody></table></div>`;}
  // Rebase risk tab: the same ready-for-'full' queue, first on the tab (approved first)
  function renderOv(){const sec=document.getElementById('ovReady');if(!sec)return;
    const first=document.querySelector('section[data-view="obs"][data-tab="overlap"]:not(#ovReady)');if(first&&sec.nextElementSibling!==first)first.before(sec);
    document.getElementById('ovReadyH').textContent=T("PR queue · ready for 'full'","Hàng đợi PR · sẵn sàng gắn 'full'");
    document.getElementById('ovReadySub').textContent=T('Green on DCO, code quality and GPU unit; the required MP suite has not run. "Rebase now" is above; the overlap pairs follow below.','Đã xanh DCO, code quality và GPU unit; bộ MP bắt buộc chưa chạy. "Rebase ngay" ở phía trên; các cặp PR chồng lấn ở bên dưới.');
    const b=document.getElementById('ovReadyBody');b.innerHTML=readyBox().replace('<details class="tdy-ready">','<details class="tdy-ready" open>');
    {const rows=[...b.querySelectorAll('tbody tr')],sc=b.querySelector('.tdy-scroll');if(rows.length>5&&sc){rows.slice(5).forEach(r=>r.hidden=true);   // round 3 (C_ia P4): top 5 + more
      const m=document.createElement('button');m.type='button';m.className='rd-btn sm';m.textContent=T(`Show ${rows.length-5} more`,`Hiện thêm ${rows.length-5}`);m.addEventListener('click',()=>{rows.forEach(r=>r.hidden=false);m.remove();});sc.after(m);}}
    b.querySelectorAll('.tdy-copy[data-cmd]').forEach(x=>x.addEventListener('click',()=>copyCmd(x)));}
  const start=()=>{render();renderRel();renderOv();addEventListener('langchange',()=>{render();renderRel();renderOv();});};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
</script>
<!-- TODAY:JS:END -->
"""


def put(page, start, end, block, anchor, before=True):
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block.strip(), page, flags=re.S)
    i = page.index(anchor) if before else page.index(anchor) + len(anchor)
    return page[:i] + block.strip() + "\n" + page[i:]


def main():
    bad = DEC.check()
    if bad:
        print("today: decisions.py rule text and docstring differ for", bad)
        return 1
    data = build()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    page = open(PAGE, encoding="utf-8").read()
    page = put(page, "/* TODAY:CSS:START */", "/* TODAY:CSS:END */", CSS, "/* NAV:CSS:START */")   # top level: not inside OBS CSS
    page = put(page, "<!-- TODAY:HTML:START -->", "<!-- TODAY:HTML:END -->", HTML, "<!-- OPS:HTML:START -->")
    js = JS.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    page = put(page, "<!-- TODAY:JS:START -->", "<!-- TODAY:JS:END -->", js, "</body>")
    open(PAGE, "w", encoding="utf-8").write(page)
    c = data["counts"]
    print(f"today: {c['decide']} to decide {c['by_verb']} · watch {c['watch']} {c['watch_parts']} · done {c['done']}/{c['merged_24h']}"
          f" · snapshot {at(data['snap_at'])} UTC · cards {len(data['dec'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
