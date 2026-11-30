"""release_gate: the ONE release verdict. Pure functions, Python stdlib only, no I/O, no clock of its own.

Why one function: before this module the "can we cut the next RC" answer was computed in three places with three rules
(model.py status, build_today.py gate, build_ops_tabs.py checklist). They disagreed (review 2026-11-27, P0-1, P0-2, P1-8).
Now model.overview() calls release_gate() once, the result travels in release_desk.json, and the Today strip, the decision
banner, the nav pill and the Coming release checklist only render it.

Verdict, first match wins (fail closed: absence of evidence is never green):
  no_go          something that decides is wrong: a gating publish error, a gating artifact missing, a dev gate pipeline
                 that is red on fresh evidence, a release-blocking bug without a fix
  unknown        nothing is red, but the page cannot tell: a dev gate has no recent build (older than stale_days) or no
                 build at all, or the only red evidence is stale. Never reported as GO.
  go_with_items  nothing blocks, but a carry-over blocker or a release decision is still open
  go             nothing blocks, every dev gate is green on fresh evidence

Not blocking, listed apart as `known`: blockers the gating policy marks non-gating (platform wheels, optional images, an
artifact that waits on an open decision, a recorded known_issue / accept decision, a blocker of another line).

No AI text ever enters this module: it reads facts and returns rule text.
"""
import re
from datetime import datetime, timezone

VERDICTS = ("no_go", "unknown", "go_with_items", "go")
STATUS_OF = {"no_go": "red", "unknown": "unverified", "go_with_items": "amber", "go": "green"}   # the older 4-state ladder of the banner
HARD = ("publish", "artifact", "dev_red", "block")
SOFT = ("carry", "decide")


def parse_time(s):
    """ISO time (Z or +00:00, with or without fractions) -> aware UTC datetime, None when it is not a time."""
    if not s or not isinstance(s, str):
        return None
    try:
        t = datetime.fromisoformat(s.strip().replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        return None
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def dev_gate_rows(builds, pipelines, required, now, stale_days):
    """One row per dev gate pipeline. builds = {slug: [{number, state, created_at, url}, ...]} (any order; only 'passed' and
    'failed' count). state: red | green | unknown | no_data. `unknown` = the newest finished build is older than stale_days."""
    out = []
    for slug in pipelines:
        fin = [b for b in builds.get(slug) or [] if b.get("state") in ("passed", "failed")]
        fin.sort(key=lambda b: parse_time(b.get("created_at")) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        row = dict(slug=slug, required=slug in required, state="no_data", number=None, url=None, as_of=None, age_d=None, last_pass=None)
        if fin:
            b = fin[0]
            t = parse_time(b.get("created_at"))
            age = (now - t).total_seconds() / 86400 if t else None
            row.update(number=b.get("number"), url=b.get("url"), as_of=b.get("created_at"), age_d=None if age is None else round(age, 1))
            lp = next((x for x in fin if x["state"] == "passed"), None)
            row["last_pass"] = lp.get("created_at") if lp else None
            if age is None or age > stale_days:
                row["state"] = "unknown"
            else:
                row["state"] = "red" if b["state"] == "failed" else "green"
        out.append(row)
    return out


def _age(d):
    return "no build" if d is None else (f"{d:.0f} d" if d >= 1 else "< 1 d")


def release_gate(blockers, dev_rows, decisions_open=(), hinted=(), next_rc=None, latest=None, stale_days=7):
    """blockers: dicts with kind (publish | artifact | ci | pr | carryover), code/title, gating (default True), stale (bool),
    evidence (url), next ({en, vi}); policy is already applied by the caller (gating False = known issue).
    dev_rows: dev_gate_rows(). decisions_open: codes of open release decisions. hinted: the subset that looks decided."""
    active = [b for b in blockers if b.get("gating", True) and not b.get("stale")]
    recheck = [b for b in blockers if b.get("gating", True) and b.get("stale") and b.get("kind") != "ci"]
    known = [b for b in blockers if not b.get("gating", True)]

    def names(kind):
        return [b.get("code") or b.get("title") for b in active if b.get("kind") == kind]

    def ev(kind):
        return next((b.get("evidence") for b in active if b.get("kind") == kind and b.get("evidence")), None)

    red = [r for r in dev_rows if r["state"] == "red"]
    # a `ci` blocker from the blocker table counts only through the gate rows, except for a pipeline the rows do not know
    row_slugs = {r["slug"] for r in dev_rows}
    extra_ci = [b.get("code") for b in active if b.get("kind") == "ci" and b.get("code") not in row_slugs]
    dev_red_items = [r["slug"] for r in red] + extra_ci
    unknown = [r for r in dev_rows if r["state"] in ("unknown", "no_data")]
    rs = [
        dict(kind="publish", n=len(names("publish")), items=names("publish"), goto="obs/release", ev=ev("publish"),
             en="gating publish errors", vi="lỗi publish có tính chặn"),
        dict(kind="artifact", n=len(names("artifact")), items=names("artifact"), goto="obs/release", ev=ev("artifact"),
             en="gating artifacts missing or wrong", vi="artifact có tính chặn bị thiếu hoặc sai"),
        dict(kind="dev_red", n=len(dev_red_items), items=dev_red_items, goto="obs/today", ev=(red[0]["url"] if red else None),
             en="dev gate pipelines red", vi="pipeline gate trên dev đang đỏ"),
        dict(kind="block", n=len(names("pr")), items=names("pr"), goto="obs/today", ev=ev("pr"),
             en="release-blocking bugs without a merged fix", vi="bug chặn release chưa có bản sửa"),
        dict(kind="dev_unknown", n=len(unknown), goto="obs/today", ev=(unknown[0]["url"] if unknown else None),
             items=[f"{r['slug']} ({_age(r['age_d'])})" for r in unknown],
             en="dev gate pipelines with no recent build (cannot tell)", vi="pipeline gate trên dev không có build gần đây (chưa rõ)"),
        dict(kind="recheck", n=len(recheck), items=[b.get("code") or b.get("title") for b in recheck], goto="obs/today", ev=None,
             en="blockers backed only by stale evidence (re-check)", vi="blocker chỉ dựa trên bằng chứng cũ (cần kiểm lại)"),
        dict(kind="carry", n=len(names("carryover")), items=names("carryover"), goto="obs/coming", ev=None,
             en="carry-over blockers open", vi="blocker mang từ bản trước còn mở"),
        dict(kind="decide", n=len(decisions_open), items=list(decisions_open), hinted=[d for d in decisions_open if d in set(hinted)],
             goto="obs/coming", ev=None, en="release decisions open", vi="quyết định release còn mở"),
    ]
    count = {r["kind"]: r["n"] for r in rs}
    hard = sum(count[k] for k in HARD)
    soft = sum(count[k] for k in SOFT)
    if hard:
        verdict = "no_go"
    elif count["dev_unknown"] or count["recheck"]:
        verdict = "unknown"
    elif soft:
        verdict = "go_with_items"
    else:
        verdict = "go"
    g = dict(verdict=verdict, status=STATUS_OF[verdict], reasons=rs, dev=dev_rows, next_rc=next_rc, latest=latest, stale_days=stale_days,
             known=[dict(kind=b.get("kind"), code=b.get("code"), title=b.get("title"), policy=b.get("policy"), evidence=b.get("evidence"))
                    for b in known],
             counts=dict(hard=hard, soft=soft, known=len(known), unknown=len(unknown)),
             unknown=[dict(slug=r["slug"], state=r["state"], age_d=r["age_d"], url=r["url"], required=r["required"]) for r in unknown])
    g["summary"] = summary(g, active, blockers)
    g["after"] = after(g)
    return g


def after(g):
    """What the verdict becomes once every hard item is fixed, as {verdict, en, vi} (None unless no_go). Fixing the blockers
    does not make the page say GO while a dev gate has no recent build: the banner says so in one line (review 2026-11-29)."""
    if g["verdict"] != "no_go":
        return None
    by = {r["kind"]: r for r in g["reasons"]}
    u, rc = by["dev_unknown"], by["recheck"]
    v = "unknown" if (u["n"] or rc["n"]) else ("go_with_items" if g["counts"]["soft"] else "go")
    word = {"unknown": ("CANNOT TELL", "CHƯA RÕ"), "go_with_items": ("GO with open items", "CẮT RC ĐƯỢC · CÒN VIỆC"), "go": ("GO", "CẮT RC ĐƯỢC")}[v]
    en, vi = [], []
    if u["n"]:
        # round 3 wording: one plain sentence, no arrow syntax ("k3-unit-tests and k3-comprehensive-test have no build for 18 days")
        xs, tail = g["unknown"][:3], (" …" if len(g["unknown"]) > 3 else "")
        days = [None if x["age_d"] is None else max(1, round(x["age_d"])) for x in xs]
        same = len(set(days)) == 1
        nm = lambda f, a: (", ".join(f(x, d) for x, d in zip(xs[:-1], days[:-1])) + f" {a} " + f(xs[-1], days[-1]) if len(xs) > 1 else f(xs[0], days[0])) + tail
        de = lambda d: f" for {d} day{'s' if d != 1 else ''}" if d else ""
        dv = lambda d: f" trong {d} ngày" if d else ""
        en.append(nm(lambda x, d: x["slug"] + ("" if same else f" ({d} d)" if d else ""), "and")
                  + (" has" if len(xs) == 1 else " have") + " no build" + (de(days[0]) if same else " recently"))
        vi.append(nm(lambda x, d: x["slug"] + ("" if same else f" ({d} ngày)" if d else ""), "và")
                  + " không có build" + (dv(days[0]) if same else " gần đây"))
    if rc["n"]:
        en.append(f"{rc['n']} blocker{'s' if rc['n'] != 1 else ''} to re-check")
        vi.append(f"{rc['n']} blocker cần kiểm lại")
    # WP-B (content plan 4.1): the row "Then, to reach GO" = one verb-first action per thing the page cannot prove yet. The
    # owner is added by the caller (model.overview: CODEOWNERS of the pipeline file); an action without one says so on screen.
    acts = []
    if u["n"]:
        acts.append(dict(kind="dev_build", slugs=[x["slug"] for x in g["unknown"]], goto=None,
                         en="Run " + nm(lambda x, d: x["slug"], "and") + " on dev" + (f": no build{de(days[0])}" if same and days[0] else ": no recent build"),
                         vi="Chạy " + nm(lambda x, d: x["slug"], "và") + " trên dev" + (f": không có build{dv(days[0])}" if same and days[0] else ": không có build gần đây")))
    if rc["n"]:
        acts.append(dict(kind="recheck", slugs=[], goto="obs/today", en=f"Re-check {rc['n']} blocker{'s' if rc['n'] != 1 else ''} that rest{'s' if rc['n'] == 1 else ''} on old evidence",
                         vi=f"Kiểm lại {rc['n']} blocker chỉ dựa trên bằng chứng cũ"))
    if re.search(r"rc\d+$", str(g.get("latest") or "")):   # rc gates G1-G8 are recorded by hand (Runbook Phase 3): the page cannot read them
        acts.append(dict(kind="rc_gates", slugs=[], goto="obs/coming", en=f"Record rc gates G1–G8 for {g['latest']}", vi=f"Ghi kết quả gate rc G1–G8 cho {g['latest']}"))
    return dict(verdict=v, actions=acts, en=f"Once fixed: {word[0]}" + (". " + "; ".join(en) if en else ""),   # R3-1 word budget: compact, no arrow
                vi=f"Sau khi sửa, kết luận sẽ là {word[1]}" + (": " + "; ".join(vi) if vi else ""))


# singular / plural English nouns for the summary (Vietnamese has no plural)
NOUN = {"publish": ("gating publish error", "gating publish errors"),
        "artifact": ("gating artifact missing or wrong", "gating artifacts missing or wrong"),
        "dev_red": ("dev gate red", "dev gates red"),
        "block": ("release-blocking bug without a merged fix", "release-blocking bugs without a merged fix"),
        "dev_unknown": ("dev gate with no recent build", "dev gates with no recent build"),
        "recheck": ("blocker backed only by stale evidence", "blockers backed only by stale evidence"),
        "carry": ("carry-over blocker open", "carry-over blockers open"),
        "decide": ("release decision open", "release decisions open")}


def _en(r):
    return f"{r['n']} {NOUN[r['kind']][0 if r['n'] == 1 else 1]}"


def has_error_line(b):
    """A publish blocker whose job log gave an error line (collect_release.py writes '(no error line found)' otherwise)."""
    d = (b.get("detail") or "").strip()
    return bool(d) and not d.startswith("(no error line")


def _run_id(b):
    m = re.search(r"/actions/runs/(\d+)", str(b.get("evidence") or ""))
    return m.group(1) if m else None


def same_run_error(b, others=()):
    """For a publish job with no error line: another publish job of the same workflow run that did log an error."""
    r = _run_id(b)
    return next((x for x in others if r and x is not b and x.get("kind") == "publish" and has_error_line(x)
                 and any(f"/runs/{r}/" in str(u) for u in (x.get("runs") or []) + [x.get("evidence") or ""])), None)


def next_action(b, others=()):
    """What to do about one blocker, as {en, vi}. Mirrors the banner's 'Do next' (ux_ui.py nextShort) for the same blocker.
    others: all blockers, so a publish job with no error line can name the job of the same run that failed."""
    k = b.get("kind")
    if k == "artifact" and b.get("decide_cmd") and not b.get("decided"):
        return dict(en="Choose: publish a fix release (.post1), upload the missing file, or accept as a known issue", vi="Chọn: phát hành bản sửa (.post1), upload file còn thiếu, hoặc chấp nhận là vấn đề đã biết")
    # round 3 (decision 3): one imperative, naming the tag and the artifact; the owner is added by the page
    tm = re.match(r"(v\d[\w.]*)", str(b.get("title") or ""))
    tag_en, tag_vi = (f" for {tm.group(1)}", f" cho {tm.group(1)}") if tm else ("", "")
    s = same_run_error(b, others) if k == "publish" and b.get("cmd") and not has_error_line(b) else None
    if s:
        code = str(s.get("code") or "other")
        what = re.sub(r"^Build ", "", code.split(" / ")[-1]) if " / " in code else re.sub(r"^Build ", "", code) + " job"
        if s.get("gating", True) is False:
            return dict(en=f"Re-run the publish job{tag_en} after checking it does not need the {what}",
                        vi=f"Chạy lại job publish{tag_vi} sau khi kiểm tra nó không cần {what}")
        return dict(en=f"Fix the {what} build, then re-run the publish job{tag_en}",
                    vi=f"Sửa build {what}, rồi chạy lại job publish{tag_vi}")
    if k == "publish" and b.get("cmd") and not has_error_line(b):
        return dict(en=f"Read the failed job log, fix it, then re-run the publish job{tag_en}",
                    vi=f"Đọc log job lỗi, sửa, rồi chạy lại job publish{tag_vi}")
    if k == "publish" and b.get("cmd"):
        return dict(en=f"Fix the build error, then re-run the publish job{tag_en}", vi=f"Sửa lỗi build, rồi chạy lại job publish{tag_vi}")
    if b.get("next"):
        return dict(en=b["next"]["en"], vi=b["next"].get("vi") or b["next"]["en"])
    if k == "ci":
        return dict(en="Open the red dev build, find the failing job, fix or revert the cause", vi="Mở build dev đỏ, tìm job lỗi, sửa hoặc revert nguyên nhân")
    if k == "pr":
        return dict(en="Merge the fix for the blocking bug, or re-check whether dev is still red", vi="Merge bản sửa cho bug chặn, hoặc kiểm lại xem dev còn đỏ không")
    return None


def _items(r, k=2):
    it = r["items"][:k]
    return ", ".join(str(x) for x in it) + (" …" if len(r["items"]) > k else "")


def summary(g, active=(), everyone=()):
    """Three lines of rule text for the Monitor. Deterministic: the same gate gives the same words. Each line is
    {en, vi, href|None}. Line 1 the verdict and why; line 2 the first thing that decides, with its evidence; line 3 what to do."""
    by = {r["kind"]: r for r in g["reasons"]}
    rc = g.get("next_rc") or "the next RC"
    v = g["verdict"]
    parts_en = [_en(r) for r in g["reasons"] if r["n"] and r["kind"] in HARD]
    parts_vi = [f"{r['n']} {r['vi']}" for r in g["reasons"] if r["n"] and r["kind"] in HARD]
    kn = g["counts"]["known"]
    tail_en = f" · {kn} known issue{'s' if kn != 1 else ''} not blocking" if kn else ""
    tail_vi = f" · {kn} vấn đề đã biết không chặn" if kn else ""
    if v == "no_go":
        l1 = (f"NO-GO for {rc}: " + "; ".join(parts_en) + tail_en, f"KHÔNG CẮT RC {rc}: " + "; ".join(parts_vi) + tail_vi)
    elif v == "unknown":
        u = by["dev_unknown"]
        l1 = (f"CANNOT TELL for {rc}: nothing is red, but {u['n']} dev gate{'s have' if u['n'] != 1 else ' has'} no recent build" + tail_en if u["n"]
              else f"CANNOT TELL for {rc}: the only blockers rest on stale evidence" + tail_en,
              f"CHƯA RÕ cho {rc}: không có gì đỏ, nhưng {u['n']} gate dev không có build gần đây" + tail_vi if u["n"]
              else f"CHƯA RÕ cho {rc}: các blocker chỉ dựa trên bằng chứng cũ" + tail_vi)
    elif v == "go_with_items":
        n = g["counts"]["soft"]
        l1 = (f"GO for {rc} with {n} open item{'s' if n != 1 else ''}" + tail_en, f"CẮT RC ĐƯỢC {rc}, còn {n} việc mở" + tail_vi)
    else:
        n = len(g["dev"])
        l1 = (f"GO for {rc}: no blocker, {n} of {n} dev gates green on fresh builds" + tail_en,
              f"CẮT RC ĐƯỢC {rc}: không có blocker, {n}/{n} gate dev xanh trên build mới" + tail_vi)
    top = next((by[k] for k in HARD if by[k]["n"]), None) or next((by[k] for k in ("dev_unknown", "recheck") if by[k]["n"]), None)
    if top:
        l2 = (f"First: {_en(top)}: {_items(top)}", f"Trước hết: {top['n']} {top['vi']}: {_items(top)}")
        href = top.get("ev")
    else:
        l2 = ("Nothing blocks: no gating error, every dev gate is green on a fresh build",
              "Không có gì chặn: không lỗi có tính chặn, mọi gate dev xanh trên build mới")
        href = None
    want = {"publish": "publish", "artifact": "artifact", "dev_red": "ci", "block": "pr"}.get(top["kind"]) if top else None
    pick = next((b for b in active if b.get("kind") == want), None)
    nxt = next_action(pick, everyone) if pick else None
    if v == "no_go" and nxt:
        l3 = (nxt["en"], nxt["vi"])
    elif v == "no_go":
        l3 = ("Fix the first item, then refresh. The verdict is recomputed from the data, never edited by hand",
              "Sửa việc đầu tiên rồi refresh: kết luận được tính lại từ dữ liệu, không sửa tay")
    elif v == "unknown":
        slugs = ", ".join(u["slug"] for u in g["unknown"][:3]) or "the stale items"
        l3 = (f"Run or check {slugs} on dev, then refresh. Until then this page will not say GO",
              f"Chạy hoặc kiểm tra {slugs} trên dev rồi refresh. Chừng nào chưa có thì trang không báo CẮT RC ĐƯỢC")
    elif v == "go_with_items":
        l3 = ("Close or accept the open items listed in Coming release", "Đóng hoặc chấp nhận các việc mở trong Release sắp tới")
    else:
        l3 = ("Cut the RC when the Release owner agrees", "Cắt RC khi Người phụ trách release đồng ý")
    return [dict(en=l1[0], vi=l1[1], href=None), dict(en=l2[0], vi=l2[1], href=href), dict(en=l3[0], vi=l3[1], href=None)]
