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


def dev_gate_rows(builds, pipelines, required, now, stale_days, alt=None):
    """One row per dev gate pipeline. builds = {slug: [{number, state, created_at, url}, ...]} (any order; only 'passed' and
    'failed' count). state: red | green | unknown | no_data.
    A newest finished build that FAILED is red however old it is (`aged` = it is older than stale_days): a red gate leaves the
    list only when a newer build is green, never by age (review round 5, T3 / B-05). Age only downgrades a green: `unknown` =
    the newest finished build passed but is older than stale_days.
    alt = {slug: {number, state, created_at, url, branch, commit, via}}: the newest finished build of the pipeline that ran on
    a dev commit under another branch name (e.g. the weekly full build). It is attached as `alt` when it is newer than the dev
    build, as labelled evidence only: it NEVER changes the state (round 5, B-02)."""
    out = []
    for slug in pipelines:
        fin = [b for b in builds.get(slug) or [] if b.get("state") in ("passed", "failed")]
        fin.sort(key=lambda b: parse_time(b.get("created_at")) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        row = dict(slug=slug, required=slug in required, state="no_data", number=None, url=None, as_of=None, age_d=None, last_pass=None,
                   last_state=None, aged=False, alt=None)
        t = None
        if fin:
            b = fin[0]
            t = parse_time(b.get("created_at"))
            age = (now - t).total_seconds() / 86400 if t else None
            row.update(number=b.get("number"), url=b.get("url"), as_of=b.get("created_at"), age_d=None if age is None else round(age, 1),
                       last_state=b["state"])
            lp = next((x for x in fin if x["state"] == "passed"), None)
            row["last_pass"] = lp.get("created_at") if lp else None
            old = age is None or age > stale_days
            if b["state"] == "failed":
                row.update(state="red", aged=old)
            else:
                row["state"] = "unknown" if old else "green"
        a = (alt or {}).get(slug)
        ta = parse_time(a.get("created_at")) if a else None
        if ta and (t is None or ta > t):
            row["alt"] = dict(a, age_d=round((now - ta).total_seconds() / 86400, 1), counts=False)
        out.append(row)
    return out


def _age(d):
    return "no build" if d is None else (f"{d:.0f} d" if d >= 1 else "< 1 d")


def _d(n):
    """Whole days for a sentence: at least 1."""
    return max(1, int(n + 0.5))   # half up, like Math.round in the page (round 6: 24.5 d read "24" here and "25" on the chips)


def weekly_line(w):
    """The weekly full build as one visible line next to the verdict (round 5, B-04). It is a signal, not a gate input:
    the release owner has not made it one, so the page shows it and never lets a GO sit beside a red weekly unmarked.
    w = {number, state, at, url, age_d, stale} or None. -> w + {warn, en, vi}."""
    if not w:
        return dict(warn=True, state=None, en="Weekly full build: no run found", vi="Weekly full build: không thấy run nào")
    word = {"passed": ("passed", "đạt"), "failed": ("failed", "lỗi"), "timed_out": ("timed out", "quá giờ"),
            "running": ("is running", "đang chạy")}.get(w.get("state"), (str(w.get("state")), str(w.get("state"))))
    day = str(w.get("at") or "")[:10]
    en = f"Weekly full build #{w.get('number')} {word[0]}" + (f" on {day}" if day else "")
    vi = f"Weekly full build #{w.get('number')} {word[1]}" + (f" ngày {day}" if day else "")
    if w.get("stale") and w.get("age_d") is not None:
        en += f" · no newer run for {_d(w['age_d'])} d"
        vi += f" · không có run mới hơn trong {_d(w['age_d'])} ngày"
    warn = w.get("state") != "passed" or bool(w.get("stale"))
    if w.get("state") in ("failed", "timed_out"):
        en += ". It is not a gate input: check it before the cut"
        vi += ". Không phải đầu vào của gate: kiểm tra trước khi cắt"
    return dict(w, warn=warn, en=en, vi=vi)


def release_gate(blockers, dev_rows, decisions_open=(), hinted=(), next_rc=None, latest=None, stale_days=7, weekly=None, notes=(),
                 carried_from=None):
    """blockers: dicts with kind (publish | artifact | ci | pr | carryover), code/title, gating (default True), stale (bool),
    evidence (url), next ({en, vi}); policy is already applied by the caller (gating False = known issue).
    dev_rows: dev_gate_rows(). decisions_open: codes of open release decisions. hinted: the subset that looks decided.
    weekly: the newest weekly full build with a result (weekly_line), shown beside the verdict, never an input of it.
    notes: [{kind, en, vi}] things the reader must know about the inputs (an old bug source, a missing prep doc).
    carried_from: the older line whose open carry-over blockers / decisions are listed because this line has no prep doc."""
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
    # a red gate whose last build is older than stale_days still blocks: the text says how old it is (round 5, T3 / B-05)
    red_en = [r["slug"] + (f" (last build red, {_d(r['age_d'])} d ago)" if r.get("aged") and r.get("age_d") is not None else "") for r in red] + extra_ci
    red_vi = [r["slug"] + (f" (build cuối đỏ, {_d(r['age_d'])} ngày trước)" if r.get("aged") and r.get("age_d") is not None else "") for r in red] + extra_ci
    pend = any(b.get("pending") for b in recheck)
    cf_en = f" (carried from {carried_from}, not reviewed for this line)" if carried_from else ""
    cf_vi = f" (mang từ {carried_from}, chưa rà lại cho dòng này)" if carried_from else ""
    rs = [
        dict(kind="publish", n=len(names("publish")), items=names("publish"), goto="obs/release", ev=ev("publish"),
             en="gating publish errors", vi="lỗi publish có tính chặn"),
        dict(kind="artifact", n=len(names("artifact")), items=names("artifact"), goto="obs/release", ev=ev("artifact"),
             en="gating artifacts missing or wrong", vi="artifact có tính chặn bị thiếu hoặc sai"),
        dict(kind="dev_red", n=len(dev_red_items), items=dev_red_items, goto="obs/today", ev=(red[0]["url"] if red else None),
             show=red_en, show_vi=red_vi, aged=[r["slug"] for r in red if r.get("aged")],
             en="dev gate pipelines red", vi="pipeline gate trên dev đang đỏ"),
        dict(kind="block", n=len(names("pr")), items=names("pr"), goto="obs/today", ev=ev("pr"),
             en="release-blocking bugs without a merged fix", vi="bug chặn release chưa có bản sửa"),
        dict(kind="dev_unknown", n=len(unknown), goto="obs/today", ev=(unknown[0]["url"] if unknown else None),
             items=[f"{r['slug']} ({_age(r['age_d'])})" for r in unknown],
             show=[r["slug"] + (f" ({_d(r['age_d'])} d)" if r.get("age_d") is not None else " (no build)") for r in unknown],
             show_vi=[r["slug"] + (f" ({_d(r['age_d'])} ngày)" if r.get("age_d") is not None else " (chưa có build)") for r in unknown],
             en="dev gate pipelines with no recent dev-branch build (cannot tell)", vi="pipeline gate không có build gần đây trên nhánh dev (chưa rõ)"),
        dict(kind="recheck", n=len(recheck), items=[b.get("code") or b.get("title") for b in recheck], goto="obs/today", ev=None,
             en="blockers to re-check (publish still running, or stale evidence)" if pend else "blockers backed only by stale evidence (re-check)",
             vi="blocker cần kiểm lại (publish còn đang chạy, hoặc bằng chứng cũ)" if pend else "blocker chỉ dựa trên bằng chứng cũ (cần kiểm lại)"),
        dict(kind="carry", n=len(names("carryover")), items=names("carryover"), goto="obs/coming", ev=None, carried_from=carried_from,
             en="carry-over blockers open" + cf_en, vi="blocker mang từ bản trước còn mở" + cf_vi),
        dict(kind="decide", n=len(decisions_open), items=list(decisions_open), hinted=[d for d in decisions_open if d in set(hinted)],
             goto="obs/coming", ev=None, carried_from=carried_from,
             en="release decisions open" + cf_en, vi="quyết định release còn mở" + cf_vi),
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
             unknown=[dict(slug=r["slug"], state=r["state"], age_d=r["age_d"], url=r["url"], required=r["required"], alt=r.get("alt"))
                      for r in unknown],
             weekly=weekly_line(weekly), notes=list(notes), carried_from=carried_from)
    g["summary"] = summary(g, active, blockers)
    g["after"] = after(g)
    return g


def alt_line(slug, a):
    """One labelled line for a build that ran on a dev commit under another branch name. Evidence only (B-02): it does not count."""
    w = {"passed": ("passed", "đạt"), "failed": ("failed", "lỗi")}.get(a.get("state"), (str(a.get("state")), str(a.get("state"))))
    day, sha, via = str(a.get("created_at") or "")[:10], str(a.get("commit") or "")[:8], a.get("via") or ""
    return dict(slug=slug, url=a.get("url"), state=a.get("state"),
                en=f"{slug} #{a.get('number')} {w[0]} on {day}, branch {a.get('branch')}" + (f" ({via})" if via else "") + (f", dev commit {sha}" if sha else "")
                   + ". Not a dev-branch build: shown as evidence, not counted",
                vi=f"{slug} #{a.get('number')} {w[1]} ngày {day}, nhánh {a.get('branch')}" + (f" ({via})" if via else "") + (f", commit dev {sha}" if sha else "")
                   + ". Không phải build của nhánh dev: chỉ là bằng chứng, không được tính")


def alt_lines(rows):
    return [alt_line(r["slug"], r["alt"]) for r in rows if r.get("alt")]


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
        # round 5 (B-02): "no build" was false for a pipeline the weekly run builds: the gate reads builds of branch dev only, say so
        en.append(nm(lambda x, d: x["slug"] + ("" if same else f" ({d} d)" if d else ""), "and")
                  + (" has" if len(xs) == 1 else " have") + " no dev-branch build" + (de(days[0]) if same else " recently"))
        vi.append(nm(lambda x, d: x["slug"] + ("" if same else f" ({d} ngày)" if d else ""), "và")
                  + " không có build trên nhánh dev" + (dv(days[0]) if same else " gần đây"))
    if rc["n"]:
        en.append(f"{rc['n']} blocker{'s' if rc['n'] != 1 else ''} to re-check")
        vi.append(f"{rc['n']} blocker cần kiểm lại")
    # WP-B (content plan 4.1): the row "Then, to reach GO" = one verb-first action per thing the page cannot prove yet. The
    # owner is added by the caller (model.overview: CODEOWNERS of the pipeline file); an action without one says so on screen.
    acts = []
    if u["n"]:
        acts.append(dict(kind="dev_build", slugs=[x["slug"] for x in g["unknown"]], goto=None, alt=alt_lines(g["unknown"]),
                         en="Run " + nm(lambda x, d: x["slug"], "and") + " on dev" + (f": no dev-branch build{de(days[0])}" if same and days[0] else ": no recent dev-branch build"),
                         vi="Chạy " + nm(lambda x, d: x["slug"], "và") + " trên dev" + (f": không có build trên nhánh dev{dv(days[0])}" if same and days[0] else ": không có build gần đây trên nhánh dev")))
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
        "dev_unknown": ("dev gate with no recent dev-branch build", "dev gates with no recent dev-branch build"),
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
        kf = b.get("known_fix")   # round 5 (T6): the cause and the fix are already written down as a carry-over item: say it first
        if kf and kf.get("text"):
            return dict(en=f"Fix the cause ({kf['ref']}): {kf['text']}. For this release choose: .post1, upload, or known issue",
                        vi=f"Sửa nguyên nhân ({kf.get('ref_vi') or kf['ref']}): {kf['text']}. Với bản này, chọn: .post1, upload, hoặc vấn đề đã biết")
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


def _items(r, k=2, key="show"):
    """The first k items of a reason; `show` / `show_vi` (items with their age) win over the bare ids when the reason has them."""
    src = r.get(key) or r.get("show") or r["items"]
    it = src[:k]
    return ", ".join(str(x) for x in it) + (" …" if len(src) > k else "")


def summary(g, active=(), everyone=()):
    """Three lines of rule text for the Monitor. Deterministic: the same gate gives the same words. Each line is
    {en, vi, href|None}. Line 1 the verdict and why; line 2 the first thing that decides, with its evidence; line 3 what to do."""
    by = {r["kind"]: r for r in g["reasons"]}
    rc = g.get("next_rc") or "the next RC"
    rc_vi, rc_vn = g.get("next_rc") or "tiếp theo", g.get("next_rc") or "RC tiếp theo"   # round 5 (T13 / B-18b): no English inside the Vietnamese line ("KHÔNG CẮT RC tiếp theo")
    v = g["verdict"]
    wk = g.get("weekly") or {}
    wk_en = f" · weekly full build #{wk.get('number')} {'failed' if wk.get('state') == 'failed' else 'timed out'} (not a gate input)" if wk.get("state") in ("failed", "timed_out") else ""
    wk_vi = f" · weekly full build #{wk.get('number')} {'lỗi' if wk.get('state') == 'failed' else 'quá giờ'} (không phải đầu vào của gate)" if wk_en else ""
    parts_en = [_en(r) for r in g["reasons"] if r["n"] and r["kind"] in HARD]
    parts_vi = [f"{r['n']} {r['vi']}" for r in g["reasons"] if r["n"] and r["kind"] in HARD]
    kn = g["counts"]["known"]
    tail_en = f" · {kn} known issue{'s' if kn != 1 else ''} not blocking" if kn else ""
    tail_vi = f" · {kn} vấn đề đã biết không chặn" if kn else ""
    if v == "no_go":
        l1 = (f"NO-GO for {rc}: " + "; ".join(parts_en) + tail_en, f"KHÔNG CẮT RC {rc_vi}: " + "; ".join(parts_vi) + tail_vi)
    elif v == "unknown":
        u = by["dev_unknown"]
        l1 = (f"CANNOT TELL for {rc}: nothing is red, but {u['n']} dev gate{'s have' if u['n'] != 1 else ' has'} no recent dev-branch build" + tail_en if u["n"]
              else f"CANNOT TELL for {rc}: the only blockers rest on stale evidence" + tail_en,
              f"CHƯA RÕ cho {rc_vn}: không có gì đỏ, nhưng {u['n']} gate dev không có build gần đây trên nhánh dev" + tail_vi if u["n"]
              else f"CHƯA RÕ cho {rc_vn}: các blocker chỉ dựa trên bằng chứng cũ" + tail_vi)
    elif v == "go_with_items":
        n = g["counts"]["soft"]
        l1 = (f"GO for {rc} with {n} open item{'s' if n != 1 else ''}" + tail_en + wk_en, f"CẮT RC ĐƯỢC {rc_vi}, còn {n} việc mở" + tail_vi + wk_vi)
    else:
        n = len(g["dev"])
        l1 = (f"GO for {rc}: no blocker, {n} of {n} dev gates green on fresh builds" + tail_en + wk_en,
              f"CẮT RC ĐƯỢC {rc_vi}: không có blocker, {n}/{n} gate dev xanh trên build mới" + tail_vi + wk_vi)
    top = next((by[k] for k in HARD if by[k]["n"]), None) or next((by[k] for k in ("dev_unknown", "recheck") if by[k]["n"]), None)
    if top:
        l2 = (f"First: {_en(top)}: {_items(top)}", f"Trước hết: {top['n']} {top['vi']}: {_items(top, key='show_vi')}")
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
