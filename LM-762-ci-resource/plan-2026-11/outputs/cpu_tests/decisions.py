"""Every decision verb on the Release & CI page comes from this file (v2, phase P3).

One pure function per decision kind. The first line of each docstring is the rule in one sentence;
build_today.py checks that it equals RULE[verb][0] and shows RULE[verb] in the chip tooltip.
No I/O here: callers pass plain dicts from the local collectors.

Who decides: these are RULE decisions (solid chip). A Trace Agent finding is passed through with by="agent"
(dashed chip) and is never merged into a rule verb.

Inputs used below:
  gates  = {"dco", "quality", "unit", "mp"} -> ok / run / fail / cancel / missing / label   (4 required checks)
  level  = worst clash with a merge of the last 24 h: p0 breaks on rebase · p1 same function · p2 nearby lines
           · p3 same file · p4 no shared code
  review = GitHub reviewDecision (APPROVED / CHANGES_REQUESTED / REVIEW_REQUIRED / None)
  facts  = what the snapshot knows beyond the 4 gates (review round 5, C1-C3): {"mergeable": MERGEABLE / CONFLICTING /
           UNKNOWN, "labels": [...]}. gates["mp"] may also be "bypass": k3-multiprocess-test passed in seconds with no
           test jobs (#6731), which is not a green MP run. build_ops_tabs.py calls pr_waiting() without facts;
           requeue() below decides every queue row again with them (build_page.py wraps build_ops_tabs.analyze).
"""
import re

# verb -> (EN label, VI label, tone). tone: act = do it now · do = needs a person · ok = can go · info = watch, no action today
VERBS = {
    "cancel": ("CANCEL CI", "HUỶ CI", "act"),
    "block": ("BLOCK", "CHẶN", "act"),
    "triage": ("TRIAGE", "TRIAGE", "act"),
    "fix": ("FIX", "SỬA", "act"),
    "rebase": ("REBASE FIRST", "REBASE TRƯỚC", "do"),
    "merge": ("MERGE", "MERGE", "ok"),
    "full": ("ADD 'full' LABEL", "GẮN NHÃN 'full'", "do"),
    "mprun": ("RE-RUN MP SUITE", "CHẠY LẠI BỘ MP", "do"),
    "unknown": ("CHECK MERGE STATE", "KIỂM TRA TRẠNG THÁI MERGE", "do"),
    "nofull": ("NOT READY FOR 'full'", "CHƯA GẮN 'full' ĐƯỢC", "info"),
    "quarantine": ("QUARANTINE?", "CÁCH LY?", "do"),
    "keep": ("KEEP CI", "GIỮ CI", "info"),
    "review": ("REVIEW", "REVIEW", "info"),
    "red": ("WAIT FIX", "CHỜ SỬA", "info"),
    "dco": ("FIX DCO SIGN-OFF", "SỬA CHỮ KÝ DCO", "info"),
    "author": ("WAIT AUTHOR", "CHỜ TÁC GIẢ", "info"),
    "watch": ("WATCH", "THEO DÕI", "info"),
    "in": ("IN", "VÀO", "ok"),
    "out": ("OUT", "RA", "act"),
    "needs_test": ("NEEDS TEST", "CẦN TEST", "do"),
    "shipped": ("Shipped", "Đã phát hành", "ok"),
    "shipped_fail": ("Shipped · artifacts missing", "Đã phát hành · thiếu artifact", "do"),
    "blocked": ("BLOCKED", "BỊ CHẶN", "act"),
    "no_data": ("NO PUBLISH DATA", "CHƯA CÓ DỮ LIỆU PUBLISH", "info"),
    "publishing": ("PUBLISHING", "ĐANG PUBLISH", "info"),
}
# the Today inbox, most urgent first: running GPU waste, release blockers, new red on dev, then PR decisions
TODAY = ["cancel", "block", "triage", "fix", "rebase", "merge", "full", "quarantine"]
LVN = {"p0": 0, "p1": 1, "p2": 2, "p3": 3, "p4": 4}

RULE = {
    "cancel": ["CI is running, but DCO already failed or a merge in the last 24 h changed the same code: overlap level P0 or P1.",
               "CI đang chạy, nhưng DCO đã lỗi hoặc một merge trong 24 giờ qua đã đổi cùng đoạn code: mức chồng lấn P0 hoặc P1."],
    "keep": ["CI is running and no merge in the last 24 h changed the same function: overlap level P2–P4, low.",
             "CI đang chạy và không merge nào trong 24 giờ qua sửa cùng hàm: mức chồng lấn P2–P4, thấp."],
    "dco": ["DCO failed on a PR without running CI: the author must sign off before review.",
            "DCO lỗi ở PR không có CI đang chạy: tác giả phải sign-off trước khi review."],
    "rebase": ["GitHub reports a conflict with dev, or a merge in the last 24 h changed the same code. P0: breaks on rebase. P1: same function.",
               "GitHub báo xung đột với dev, hoặc một merge trong 24 giờ qua đã đổi cùng đoạn code. P0: hỏng khi rebase. P1: cùng hàm."],
    "red": ["Check code quality or k3-unit-tests is red or cancelled: wait for the author's fix push or a re-run.",
            "Check code quality hoặc k3-unit-tests đang đỏ hoặc bị huỷ: chờ tác giả push sửa hoặc chạy lại."],
    "merge": ["All 4 required checks ran and are green (a bypassed MP run does not count), GitHub says mergeable, the PR is approved, and there is no P0 or P1 overlap.",
              "Đủ 4 check bắt buộc đã chạy và xanh (MP được bỏ qua thì không tính), GitHub báo merge được, PR đã duyệt, và không có chồng lấn P0 hoặc P1."],
    "full": ["The PR is approved, GitHub says mergeable, DCO, code quality and k3-unit-tests are green, and the MP suite has not run because the 'full' label is missing.",
             "PR đã duyệt, GitHub báo merge được, DCO, code quality và k3-unit-tests xanh, và bộ MP chưa chạy vì thiếu nhãn 'full'."],
    "mprun": ["The PR is approved and mergeable and carries the 'full' label, but its k3-multiprocess-test build was bypassed (passed in seconds, no test jobs): start the MP suite again.",
              "PR đã duyệt, merge được và có nhãn 'full', nhưng build k3-multiprocess-test được bỏ qua (đạt sau vài giây, không có job test): chạy lại bộ MP."],
    "unknown": ["The PR would be in Merge, Re-run MP or Add the full label, but GitHub had not said whether it merges at snapshot time: check on GitHub first.",
                "PR lẽ ra thuộc nhóm Merge, Chạy lại MP hoặc Gắn nhãn full, nhưng lúc chụp snapshot GitHub chưa cho biết có merge được không: xem trên GitHub trước."],
    "nofull": ["The PR is approved, but a required check has not reported on the head commit or the PR carries 'skip expensive ci': do not add 'full' yet.",
             "PR đã duyệt, nhưng một check bắt buộc chưa báo kết quả trên commit head hoặc PR có nhãn 'skip expensive ci': chưa gắn 'full'."],
    "author": ["A reviewer requested changes: the author acts next.",
               "Reviewer đã yêu cầu sửa: tác giả làm tiếp."],
    "review": ["No rule above applies: the PR waits for a review.",
               "Không quy tắc nào ở trên khớp: PR chờ review."],
    "triage": ["The newest finished dev build of a pipeline failed and the build before it (another commit) passed.",
               "Build dev xong gần nhất của một pipeline bị lỗi, còn build trước đó của commit khác thì đạt."],
    "watch": ["The pipeline was already red before its newest dev build: known issue, no new cause.",
              "Pipeline đã đỏ từ trước build dev mới nhất: vấn đề đã biết, không có nguyên nhân mới."],
    "quarantine": ["In the last 24 h one commit failed and then passed the same pipeline or job, and it is not a known flaky workload.",
                   "Trong 24 giờ qua, một commit lỗi rồi đạt trên cùng pipeline hoặc job, và đó không phải workload flaky đã biết."],
    "block": ["The Trace Agent marked a PR 'blocks-release' for the current or next version and its fix is not merged.",
              "Trace Agent đánh dấu một PR 'blocks-release' cho version hiện tại hoặc tới và bản sửa chưa merge."],
    "out": ["A PR of the item is not merged into dev, so it cannot ship in this release.",
            "Một PR của mục chưa merge vào dev, nên không thể ship trong release này."],
    "needs_test": ["A PR of the item needs the MP suite but has no green k3-multiprocess-test build on the PR in local data.",
                   "Một PR của mục cần bộ MP nhưng chưa có build k3-multiprocess-test xanh trên PR trong dữ liệu local."],
    "in": ["Every PR of the item is merged into dev and each one that needs the MP suite has a green MP build.",
           "Mọi PR của mục đã merge vào dev và PR nào cần bộ MP đều có build MP xanh."],
    "blocked": ["A 'blocks-release' finding of the Trace Agent for this tag has no merged fix.",
                "Một kết quả 'blocks-release' của Trace Agent cho tag này chưa có bản sửa đã merge."],
    "shipped_fail": ["The tag is published, but its newest publish.yml run did not end green or a blocker needed a later fix.",
                     "Tag đã publish, nhưng run publish.yml mới nhất không xanh hoặc có blocker phải sửa sau."],
    "shipped": ["The tag is published, its newest publish.yml run is green and it has no blocks-release finding.",
                "Tag đã publish, run publish.yml mới nhất xanh và không có kết quả 'blocks-release'."],
    "publishing": ["A publish.yml run of this tag exists in the snapshot but has not finished.",
                   "Snapshot có run publish.yml của tag này nhưng run chưa xong."],
    "no_data": ["No finished publish.yml run of this tag is in the local snapshot.",
                "Snapshot local không có run publish.yml đã xong nào của tag này."],
    "fix": ["A carry-over blocker in RELEASE_PREP is not done, or the newest publish.yml run of the latest or stable tag failed or was cancelled.",
            "Một blocker mang sang trong RELEASE_PREP chưa xong, hoặc run publish.yml mới nhất của tag mới nhất / stable bị lỗi hoặc bị huỷ."],
}


def _d(verb, why, short, **kw):
    """One decision: verb key, long reason [en, vi] (Rebase risk tab), short reason [en, vi] (≤ 8 words, Today + card)."""
    return dict(verb=verb, why=why, short=short, rule=verb, **kw)


def _clash_m(clash):
    return f"#{clash[0]['m']}" if clash else "a merge"


# the overlap code stays, with its meaning in front (wording round 2): P0 breaks on rebase, P1 same function
LVW = {"p0": ["Rebase breaks with", "Vỡ khi rebase với"], "p1": ["Same function as", "Cùng hàm với"]}


# ---------------------------------------------------------------- PR with CI running
def cancel_ci(gates, level):
    """CI is running, but DCO already failed or a merge in the last 24 h changed the same code: overlap level P0 or P1."""
    return gates.get("dco") == "fail" or level in ("p0", "p1")


def keep_ci(gates, level):
    """CI is running and no merge in the last 24 h changed the same function: overlap level P2–P4, low."""
    return not cancel_ci(gates, level)


def pr_running(gates, level, clash=()):
    """Decision for an open PR whose CI is running: cancel_ci, else keep_ci."""
    if gates.get("dco") == "fail":
        return _d("cancel", ["The DCO sign-off check failed: the PR must be pushed again anyway.", "Check chữ ký DCO lỗi: đằng nào PR cũng phải push lại."],
                  ["DCO sign-off failed; PR must be pushed again", "Chữ ký DCO lỗi; PR phải push lại"])
    if cancel_ci(gates, level):
        m, L = _clash_m(clash), level.upper()
        return _d("cancel", ["Tests code that the merge changed. Rebase, then one run.", "Đang test code đã bị merge thay đổi. Rebase rồi chạy một lần."],
                  [f"{LVW[level][0]} {m} ({L}): stale run", f"{LVW[level][1]} {m} ({L}): đang test code cũ"])
    return _d("keep", ["No clash with the merges, or only nearby lines: let it finish.", "Không đụng các merge, hoặc chỉ gần dòng: để chạy xong."],
              ["No real clash; let it finish", "Không đụng thật; để chạy xong"])


# ---------------------------------------------------------------- PR without running CI (precedence = order of the checks below)
def dco_fail(gates):
    """DCO failed on a PR without running CI: the author must sign off before review."""
    return gates.get("dco") == "fail"


def rebase_first(level, mergeable=None):
    """GitHub reports a conflict with dev, or a merge in the last 24 h changed the same code. P0: breaks on rebase. P1: same function."""
    return mergeable == "CONFLICTING" or level in ("p0", "p1")


def wait_fix(gates):
    """Check code quality or k3-unit-tests is red or cancelled: wait for the author's fix push or a re-run."""
    return gates.get("quality") in ("fail", "cancel") or gates.get("unit") in ("fail", "cancel")


# review round 5 (C1-C3). Labels that start the full k3-multiprocess-test run (build_ops_tabs.LABEL_TRIGGERED, #6731), and the
# label that switches the expensive suites off on purpose. gates["mp"] == "bypass": the build passed in seconds with no test jobs.
MP_LABELS = ("full", "force-ci", "mp")
SKIP_LABEL = "skip expensive ci"
CPU_UNIT = ("dco", "quality", "unit")


def merge(gates, level, review, mergeable="MERGEABLE"):
    """All 4 required checks ran and are green (a bypassed MP run does not count), GitHub says mergeable, the PR is approved, and there is no P0 or P1 overlap."""
    return review == "APPROVED" and all(v == "ok" for v in gates.values()) and level not in ("p0", "p1") and mergeable == "MERGEABLE"


def add_full(gates, review, mergeable="MERGEABLE", labels=()):
    """The PR is approved, GitHub says mergeable, DCO, code quality and k3-unit-tests are green, and the MP suite has not run because the 'full' label is missing."""
    return (review == "APPROVED" and mergeable == "MERGEABLE" and all(gates.get(k) == "ok" for k in CPU_UNIT)
            and gates.get("mp") in ("label", "bypass") and not set(MP_LABELS) & set(labels) and SKIP_LABEL not in labels)


def mp_rerun(gates, review, mergeable="MERGEABLE", labels=()):
    """The PR is approved and mergeable and carries the 'full' label, but its k3-multiprocess-test build was bypassed (passed in seconds, no test jobs): start the MP suite again."""
    return (review == "APPROVED" and mergeable == "MERGEABLE" and all(gates.get(k) == "ok" for k in CPU_UNIT)
            and gates.get("mp") == "bypass" and bool(set(MP_LABELS) & set(labels)) and SKIP_LABEL not in labels)


def merge_unknown(gates, level, review, mergeable, labels=()):
    """The PR would be in Merge, Re-run MP or Add the full label, but GitHub had not said whether it merges at snapshot time: check on GitHub first."""
    return mergeable not in ("MERGEABLE", "CONFLICTING") and (merge(gates, level, review) or mp_rerun(gates, review, labels=labels)
                                                              or add_full(gates, review, labels=labels))


def hold_full(gates, review, labels=()):
    """The PR is approved, but a required check has not reported on the head commit or the PR carries 'skip expensive ci': do not add 'full' yet."""
    return review == "APPROVED" and (any(v == "missing" for v in gates.values()) or (SKIP_LABEL in labels and gates.get("mp") != "ok"))


def wait_author(review):
    """A reviewer requested changes: the author acts next."""
    return review == "CHANGES_REQUESTED"


GATE_NAME = {"dco": "DCO", "quality": "Check code quality", "unit": "k3-unit-tests", "mp": "k3-multiprocess-test"}


def pr_waiting(gates, level, review, clash=(), facts=None):
    """Decision for an open PR without running CI, first match wins:
    dco_fail → rebase_first → wait_fix → merge_unknown → merge → mp_rerun → add_full → hold_full (verb nofull) → wait_author → review.
    facts=None (a caller without the snapshot): mergeable and labels are not tested, as before round 5."""
    near = level in ("p2", "p3")
    f = facts or {}
    mg, labels = (f.get("mergeable") or "UNKNOWN", f.get("labels") or ()) if facts is not None else ("MERGEABLE", ())
    if dco_fail(gates):
        return _d("dco", ["DCO sign-off missing. Ask the author to sign off the commits before review.", "Thiếu chữ ký DCO. Nhờ tác giả ký (sign-off) các commit trước khi review."],
                  ["DCO sign-off missing; author signs off", "Thiếu chữ ký DCO; tác giả ký lại"])
    if rebase_first(level, mg):
        if level not in ("p0", "p1"):   # GitHub's own conflict flag outranks the diff rules
            return _d("rebase", ["GitHub reports a conflict with dev. Rebase and resolve it before review / 'full'.", "GitHub báo xung đột với dev. Rebase và gỡ xung đột trước khi review / gắn 'full'."],
                      ["Conflict with dev (GitHub): rebase first", "Xung đột với dev (GitHub): rebase trước"])
        m, L = _clash_m(clash), level.upper()
        return _d("rebase", ["A merge changed the same code. Rebase before review / 'full'.", "Một merge đã đổi cùng đoạn code. Rebase trước khi review / gắn 'full'."],
                  [f"{LVW[level][0]} {m} ({L}): rebase first", f"{LVW[level][1]} {m} ({L}): rebase trước"])
    if wait_fix(gates):
        if "fail" not in (gates.get("quality"), gates.get("unit")):   # cancelled is not failed: a re-run may be enough
            return _d("red", ["A required check was cancelled. Re-run it, or wait for the next push.", "Một check bắt buộc đã bị huỷ. Chạy lại, hoặc chờ lần push tới."],
                      ["Required check cancelled; re-run it", "Check bắt buộc bị huỷ; chạy lại"])
        return _d("red", ["A required check is red. Wait for a fix push.", "Một check bắt buộc đang đỏ. Chờ push sửa."],
                  ["Required check red; wait for fix", "Check bắt buộc đỏ; chờ bản sửa"])
    if merge_unknown(gates, level, review, mg, labels):
        return _d("unknown", ["Approved and its checks allow the next step, but GitHub had not said whether it merges with dev when the snapshot was taken. Open the PR on GitHub and read the merge box first.",
                              "Đã duyệt và các check cho phép bước tiếp, nhưng lúc chụp snapshot GitHub chưa cho biết PR có merge được với dev không. Mở PR trên GitHub và xem ô merge trước."],
                  ["Mergeability not known at snapshot; check GitHub", "Chưa rõ merge được lúc snapshot; xem GitHub"])
    if merge(gates, level, review, mg):
        return _d("merge", ["All 4 checks green and approved. Rebase once first (nearby edits)." if near else "All 4 checks green and approved.",
                            "Đủ 4 check xanh và đã duyệt. Rebase một lần trước (sửa gần nhau)." if near else "Đủ 4 check xanh và đã duyệt."],
                  ["4 checks green, approved; rebase once" if near else "4 checks green, approved, no clash",
                   "4 check xanh, đã duyệt; rebase một lần" if near else "4 check xanh, đã duyệt, không đụng"])
    if mp_rerun(gates, review, mg, labels):
        return _d("mprun", ["Approved, 3 of 4 checks green. k3-multiprocess-test was bypassed (passed in seconds, no test jobs) although a 'full' label is on: start the MP suite again before merge.",
                            "Đã duyệt, 3 / 4 check xanh. k3-multiprocess-test được bỏ qua (đạt sau vài giây, không có job test) dù đã có nhãn 'full': chạy lại bộ MP trước khi merge."],
                  ["MP bypassed with 'full' on; re-run MP", "MP được bỏ qua dù có 'full'; chạy lại MP"])
    if add_full(gates, review, mg, labels):
        by = gates.get("mp") == "bypass"
        return _d("full", ["Approved; the MP suite was bypassed, not run. Add 'full' to start it." if by else "Approved; MP suite has not run. Add 'full' to start it.",
                           "Đã duyệt; bộ MP được bỏ qua, chưa chạy. Gắn 'full' để chạy." if by else "Đã duyệt; bộ MP chưa chạy. Gắn 'full' để chạy."],
                  ["Approved; MP suite not run yet", "Đã duyệt; bộ MP chưa chạy"])
    if hold_full(gates, review, labels):
        miss = [GATE_NAME[k] for k in ("dco", "quality", "unit", "mp") if gates.get(k) == "missing"]
        if SKIP_LABEL in labels:
            return _d("nofull", [f"Approved, but the PR carries the label '{SKIP_LABEL}'" + (f" and {', '.join(miss)} did not report on the head commit" if miss else "") + ". Do not add 'full' while that label is on.",
                               f"Đã duyệt, nhưng PR có nhãn '{SKIP_LABEL}'" + (f" và {', '.join(miss)} chưa báo kết quả trên commit head" if miss else "") + ". Chưa gắn 'full' khi còn nhãn đó."],
                      ["Approved; 'skip expensive ci' label is on", "Đã duyệt; đang có nhãn 'skip expensive ci'"])
        return _d("nofull", [f"Approved, but {', '.join(miss)} did not report on the head commit. Push or re-run it before 'full' or merge.",
                           f"Đã duyệt, nhưng {', '.join(miss)} chưa báo kết quả trên commit head. Push hoặc chạy lại trước khi gắn 'full' hoặc merge."],
                  ["Approved; a required check not reported", "Đã duyệt; một check bắt buộc chưa báo"])
    if wait_author(review):
        return _d("author", ["Changes requested: waiting for the author.", "Đã yêu cầu sửa: chờ tác giả."],
                  ["Changes requested; waiting for author", "Đã yêu cầu sửa; chờ tác giả"])
    cpu_ok = gates.get("dco") == "ok" and gates.get("quality") == "ok"
    why = ["CPU checks green. Review now; add 'full' when it looks good." if cpu_ok else "Waiting for checks to finish, then review.",
           "Check CPU xanh. Review ngay; gắn 'full' khi ổn." if cpu_ok else "Chờ check chạy xong rồi review."]
    if near:
        why = [why[0] + " Rebase once before merge.", why[1] + " Rebase một lần trước merge."]
    return _d("review", why, ["CPU checks green; review now" if cpu_ok else "Checks still running; review after",
                              "Check CPU xanh; review ngay" if cpu_ok else "Check còn chạy; review sau"])


# ---------------------------------------------------------------- review round 5: the queue decided again with the snapshot facts
# A "same function" match is a NAME match inside one file. These names exist in most classes and test files, so a match on
# them alone says "same file", not "same function" (C7): dunder methods and the usual entry / fixture names.
GENERIC_FN = re.compile(r"^(__\w+__|main|setup|teardown|setUp|tearDown|setup_(method|class|module)|teardown_(method|class|module)|wrapper|inner|decorator)$")
QUEUE_ORDER = {"merge": 0, "mprun": 1, "full": 2, "unknown": 3, "nofull": 4, "review": 5, "rebase": 6, "red": 7, "dco": 8, "author": 9}
_SAME_FN = re.compile(r"([\w.\-]+):(\w+)\(\)")


def generic_fn(name):
    """True for a function name that is too common to mean "the same function" (__init__, main, setup, ...)."""
    return bool(GENERIC_FN.match(name or ""))


def soften_clash(item):
    """One overlap item {level, same: [en, vi]} of the 24 h comparison, corrected in place (C7). Returns True when it changed.
    p1 whose every matched function name is generic -> p3 (same file). A 'file.py:fn()' printed twice (same basename in
    two folders) is printed once with the count."""
    same = item.get("same")
    if not (isinstance(same, list) and len(same) == 2 and isinstance(same[0], str)):
        return False
    changed = False
    if item.get("level") == "p1" and same[0].startswith("Same function:"):
        hits = _SAME_FN.findall(same[0].split(". ")[0])
        src = [(f, fn) for f, fn in hits if not f.startswith("test_")]
        if src and all(generic_fn(fn) for _, fn in src):
            files = ", ".join(sorted({f for f, _ in src}))
            names = ", ".join(sorted({fn for _, fn in src}))
            item["level"] = "p3"
            item["same"] = same = [f"Same file: {files}. Only a common method name matches ({names}), which is not counted as the same function.",
                                   f"Cùng file: {files}. Chỉ trùng tên method phổ biến ({names}), không tính là cùng hàm."]
            changed = True
    for i in (0, 1):
        seen = {}
        for m in _SAME_FN.finditer(same[i]):
            seen[m.group(0)] = seen.get(m.group(0), 0) + 1
        for k, n in seen.items():
            if n > 1:
                note = f"{k} (in {n} files of that name)" if i == 0 else f"{k} (trong {n} file cùng tên)"
                txt = re.sub(r"(?:(?<![\w.\-])" + re.escape(k) + r"(?:, )?){2,}", lambda m_, note=note: note + (", " if m_.group(0).endswith(", ") else ""), same[i])
                if txt != same[i]:
                    same[i] = txt
                    changed = True
    return changed


def soften_groups(groups):
    """The same correction for the overlap groups (ops_tabs.json overlap.groups: the drawer and the PR map read them)."""
    n = 0
    for g in groups or []:
        hit = [soften_clash(i) for i in g.get("items") or []]
        if any(hit):
            n += 1
            g["level"] = min((i.get("level", "p4") for i in g["items"]), key=lambda l: LVN.get(l, 9), default="p4")
            g["items"].sort(key=lambda i: LVN.get(i.get("level"), 9))
            g["verb"], g["decision"] = clash_action(g["level"], g.get("p_sub"), bool(g.get("inactive")))
            g["stop_now"] = g["level"] in ("p0", "p1") and g.get("p_sub") == "ci_run" and not g.get("inactive")
    return n


def requeue(review, facts, merged_at=None):
    """Decide every row of the Changes queue again with the snapshot facts; build_ops_tabs.py decides without them.
    review    = ops_tabs.json overlap.review ({"queue", "running", "by_merged", "verbs"}), changed in place and returned.
    facts     = {PR number: {"mergeable", "labels", "mp" (gate state override, e.g. "bypass"), "assignees", "updated"}}.
    merged_at = {merged PR number: ISO time}: a PR updated after the merge is told to check before it rebases (C7c).
    Each row gets mg / labels / owner / owner_by, so the page can print what the decision used. No I/O."""
    LV = LVN
    for grp in ("queue", "running"):
        for x in review.get(grp) or []:
            f = facts.get(x.get("num")) or facts.get(str(x.get("num")))
            for c in x.get("clash") or []:
                soften_clash(c)
            if x.get("clash") is not None:
                x["clash"] = [c for c in x["clash"] if c.get("level") != "p4"]
                x["level"] = min((c["level"] for c in x["clash"]), key=lambda l: LV.get(l, 9), default="p4")
            who = (f or {}).get("assignees") or []
            x["owner"], x["owner_by"] = (", ".join(who), "assignee") if who else (x.get("author"), "author")
            if f is None:      # not in the snapshot: nothing to add, the first decision stays
                continue
            x["mg"], x["labels"] = f.get("mergeable") or "UNKNOWN", list(f.get("labels") or [])
            if f.get("mp") and (x.get("gates") or {}).get("mp") == "ok":
                x["gates"] = dict(x["gates"], mp=f["mp"])
            d = pr_running(x.get("gates") or {}, x["level"], x.get("clash") or ()) if grp == "running" else \
                pr_waiting(x.get("gates") or {}, x["level"], x.get("review"), x.get("clash") or (), facts=f)
            if grp == "running" and d["verb"] != "cancel":
                x["save"] = 0
            x["verb"], x["why"], x["short"] = d["verb"], list(d["why"]), list(d["short"])
            if d["verb"] == "rebase" and merged_at and f.get("updated"):
                later = [c["m"] for c in x.get("clash") or [] if c.get("level") in ("p0", "p1") and _after(f["updated"], merged_at.get(c["m"]))]
                if later:
                    ms = ", ".join(f"#{m}" for m in later)
                    x["why"] = [x["why"][0] + f" The PR was updated after {ms} merged (a push or a comment: the snapshot does not say which). If the branch already contains it, no rebase is needed for it.",
                                x["why"][1] + f" PR được cập nhật sau khi {ms} merge (push hoặc bình luận: snapshot không cho biết). Nếu nhánh đã chứa merge đó thì không cần rebase vì nó."]
                    x["after"] = later
    if review.get("queue"):
        review["queue"].sort(key=lambda x: (QUEUE_ORDER.get(x["verb"], 9), LV.get(x["level"], 9), -(x.get("age_d") or 0)))
    if review.get("running"):
        review["running"].sort(key=lambda x: (x["verb"] != "cancel", LV.get(x["level"], 9)))
    rows = {x["num"]: x for grp in ("queue", "running") for x in review.get(grp) or []}
    for m in review.get("by_merged") or []:
        for side in ("ready", "running"):
            keep = []
            for r in m.get(side) or []:
                x = rows.get(r.get("num"))
                c = next((c for c in (x or {}).get("clash") or [] if c.get("m") == m.get("num")), None)
                if x is None:
                    keep.append(r)
                elif c is not None:
                    keep.append(dict(r, level=c["level"], verb=x["verb"]))
            m[side] = keep
    verbs = {}
    for x in rows.values():
        verbs[x["verb"]] = verbs.get(x["verb"], 0) + 1
    review["verbs"] = verbs
    review["save"] = sum(x.get("save") or 0 for x in review.get("running") or [])
    review["mg"] = {}
    for x in review.get("queue") or []:
        review["mg"][x.get("mg") or "UNKNOWN"] = review["mg"].get(x.get("mg") or "UNKNOWN", 0) + 1
    return review


def _after(a, b):
    """True when ISO time a is later than ISO time b (any UTC offset); False when either is missing or unreadable."""
    from datetime import datetime, timezone
    try:
        ta, tb = (datetime.fromisoformat(str(t).replace("Z", "+00:00")) for t in (a, b))
        ta, tb = (t if t.tzinfo else t.replace(tzinfo=timezone.utc) for t in (ta, tb))
        return ta > tb
    except (TypeError, ValueError):
        return False


# ---------------------------------------------------------------- Rebase risk section A: action per (clash level × PR state)
CLASH_TEXT = {
    "fix": ["Fix calls to the removed symbol, then rebase.", "Sửa chỗ gọi symbol đã xoá, rồi rebase."],
    "stale": ["Tests stale code. Rebase, re-run once.", "Đang test code cũ. Rebase, chạy lại 1 lần."],
    "predates": ["Green CI predates the merge. Rebase, re-run.", "CI xanh có trước merge. Rebase, chạy lại."],
    "nextpush": ["Rebase in the next fix push.", "Rebase trong lần push sửa tới."],
    "nofull": ["No 'full', no merge. Rebase first.", "Chưa gắn 'full', chưa merge. Rebase trước."],
    "finish": ["Let it finish. Rebase before merge.", "Để chạy xong. Rebase trước merge."],
    "diffs": ["Rebase before 'full'. Read both diffs.", "Rebase trước khi gắn 'full'. Đọc cả hai diff."],
    "once": ["Rebase once before merge.", "Rebase một lần trước merge."],
    "none": ["No action.", "Không cần làm gì."],
    "resume": ["Rebase when work resumes.", "Rebase khi làm tiếp."]}


def clash_action(level, sub, inactive=False):
    """Action for one open PR from its worst clash level and its state (Rebase risk matrix).
    Returns (verb, [en, vi]); verbs: stop / block / hold / rebase / keep / later / go / idle."""
    if inactive:
        return ("idle", CLASH_TEXT["resume"]) if level != "p4" else ("go", CLASH_TEXT["none"])
    run, ready, red = sub == "ci_run", sub == "ready", sub == "ci_fail"
    T = CLASH_TEXT
    if level == "p0":
        return ("stop" if run else "block" if ready else "rebase"), T["fix"]
    if level == "p1":
        return ("stop", T["stale"]) if run else ("block", T["predates"]) if ready else ("rebase", T["nextpush"]) if red else ("hold", T["nofull"])
    if level == "p2":
        return ("keep", T["finish"]) if run else ("rebase", T["nextpush"]) if red else ("later", T["diffs"])
    if level == "p3":
        return ("keep", T["finish"]) if run else ("later", T["once"])
    return "go", T["none"]


# ---------------------------------------------------------------- dev health
def new_red(newest, previous):
    """The newest finished dev build of a pipeline failed and the build before it (another commit) passed."""
    return bool(newest) and newest.get("state") == "failed" and bool(previous) and previous.get("state") == "passed"


def known_red(newest, previous):
    """The pipeline was already red before its newest dev build: known issue, no new cause."""
    return bool(newest) and newest.get("state") == "failed" and not new_red(newest, previous)


def dev_pipeline(builds):
    """Decision for one pipeline from its dev builds (any order): triage on new_red, watch on known_red, else None.
    Returns the decision plus the newest failed build and the PR named in its commit message."""
    fin = sorted((b for b in builds if b.get("state") in ("passed", "failed")), key=lambda b: b.get("created_at") or "", reverse=True)
    if not fin or fin[0].get("state") != "failed":
        return None
    newest = fin[0]
    prev = next((b for b in fin[1:] if b.get("commit") != newest.get("commit")), None)
    m = re.search(r"\(#(\d+)\)\s*$", (newest.get("message") or "").splitlines()[0] if newest.get("message") else "")
    pr = int(m.group(1)) if m else None
    after = f" after #{pr}" if pr else ""
    if new_red(newest, prev):
        return _d("triage", ["New red on dev: the build before passed.", "Đỏ mới trên dev: build trước đó đạt."],
                  [f"New red{after}; build before passed", f"Đỏ mới{(' sau #' + str(pr)) if pr else ''}; build trước đạt"],
                  build=newest, pr=pr)
    return _d("watch", ["Red before this build too: known issue.", "Đã đỏ từ trước build này: vấn đề đã biết."],
              ["Red before too; known issue", "Đã đỏ từ trước; vấn đề đã biết"], build=newest, pr=pr)


# ---------------------------------------------------------------- flaky
def quarantine(states, known):
    """In the last 24 h one commit failed and then passed the same pipeline or job, and it is not a known flaky workload."""
    return "failed" in states and "passed" in states and not known


# ---------------------------------------------------------------- release
def _ver(tag):
    m = re.search(r"(\d+\.\d+\.\d+)", tag or "")
    return m.group(1) if m else None


def block_release(item, current, nxt):
    """The Trace Agent marked a PR 'blocks-release' for the current or next version and its fix is not merged."""
    return item.get("impact") == "blocks-release" and item.get("fix_status") not in ("merged", "fixed") \
        and _ver(item.get("tag")) in {_ver(current), _ver(nxt)} - {None}


def fix_carry_over(row):
    """A carry-over blocker in RELEASE_PREP is not done, or the newest publish.yml run of the latest or stable tag failed or was cancelled."""
    return row.get("id", "").startswith("C") and not re.match(r"^(merged|done|fixed|xong|đã)", (row.get("cols") or ["", "", ""])[2] or "", re.I)


def fix_publish(run):
    """A carry-over blocker in RELEASE_PREP is not done, or the newest publish.yml run of the latest or stable tag failed or was cancelled."""
    return bool(run) and run.get("status") == "completed" and run.get("conclusion") in ("failure", "cancelled")


# ---------------------------------------------------------------- next release: one scope item of the ROADMAP
MP_TIERS = ("L2", "CE", "AO", "FULL")   # tiers that only the k3-multiprocess-test suite runs (same list as mpReq in next_release.js)


def mp_required(pr):
    """The PR's change class needs a tier that only the MP suite runs."""
    return any(t in MP_TIERS for t in (pr.get("cpu_tiers") or []) + (pr.get("gpu_tiers") or []))


def item_out(missing):
    """A PR of the item is not merged into dev, so it cannot ship in this release."""
    return bool(missing)


def item_needs_test(prs):
    """A PR of the item needs the MP suite but has no green k3-multiprocess-test build on the PR in local data."""
    return any(mp_required(p) and (p.get("mp_ev") or {}).get("state") != "passed" for p in prs)


def item_in(prs, missing):
    """Every PR of the item is merged into dev and each one that needs the MP suite has a green MP build."""
    return not item_out(missing) and not item_needs_test(prs)


def scope_item(prs, missing):
    """Decision for one ROADMAP scope item, first match wins: item_out → item_needs_test → item_in.
    prs = merged PR dicts of the item (with mp_ev = newest MP build of the PR); missing = item PR numbers not merged."""
    if item_out(missing):
        n = ", ".join(f"#{x}" for x in missing[:2])
        return _d("out", ["Not merged into dev.", "Chưa merge vào dev."], [f"{n} not merged into dev", f"{n} chưa merge vào dev"])
    bad = [p for p in prs if mp_required(p) and (p.get("mp_ev") or {}).get("state") != "passed"]
    if bad:
        n = ", ".join(f"#{p['num']}" for p in bad[:2])
        red = any((p.get("mp_ev") or {}).get("state") == "failed" for p in bad)
        return _d("needs_test", ["MP suite needed; no green MP build on the PR.", "Cần bộ MP; PR chưa có build MP xanh."],
                  [f"{n}: newest MP build red" if red else f"{n}: no green MP build in local data",
                   f"{n}: build MP mới nhất đỏ" if red else f"{n}: dữ liệu local không có build MP xanh"])
    if any(mp_required(p) for p in prs):
        return _d("in", ["Merged; MP green on the PR.", "Đã merge; MP xanh trên PR."], ["Merged; MP green on the PR", "Đã merge; MP xanh trên PR"])
    return _d("in", ["Merged; the change class does not need the MP suite.", "Đã merge; nhóm thay đổi không cần bộ MP."],
              ["Merged; MP suite not needed by rule", "Đã merge; quy tắc không yêu cầu MP"])


# ---------------------------------------------------------------- one release tag
def release_blocked(blockers):
    """A 'blocks-release' finding of the Trace Agent for this tag has no merged fix."""
    return any(b.get("fix_status") not in ("merged", "fixed") for b in blockers)


def release_no_data(run):
    """No finished publish.yml run of this tag is in the local snapshot."""
    return not run


def release_shipped(run, blockers):
    """The tag is published, its newest publish.yml run is green and it has no blocks-release finding."""
    return bool(run) and run.get("conclusion") == "success" and not blockers


def release_with_failures(run, blockers):
    """The tag is published, but its newest publish.yml run did not end green or a blocker needed a later fix."""
    return bool(run) and not release_blocked(blockers) and not release_shipped(run, blockers)


def release_publishing(run, pending):
    """A publish.yml run of this tag exists in the snapshot but has not finished."""
    return not run and bool(pending)


# VI prose for a GitHub run conclusion (the raw state stays English in EN)
CONC_VI = {"failure": "lỗi", "cancelled": "bị huỷ", "timed_out": "quá giờ", "success": "xanh"}


def release_verdict(run, blockers, pending=None):
    """Verdict for one release tag, first match wins: release_blocked → release_no_data → release_shipped → release_with_failures.
    run = newest finished publish.yml run of the tag; blockers = Trace Agent findings with impact 'blocks-release'."""
    if release_blocked(blockers):
        n = ", ".join(f"#{b['num']}" for b in blockers if b.get("fix_status") not in ("merged", "fixed"))
        return _d("blocked", ["Open blocker found by the Trace Agent.", "Blocker còn mở do Trace Agent tìm ra."], [f"{n} blocks it; no fix merged", f"{n} chặn; chưa có bản sửa"], by="agent")
    if release_publishing(run, pending):
        st = pending[0].get("status") or "pending"
        return _d("publishing", ["Publish run not finished.", "Run publish chưa xong."], [f"Publish run {st} since {(pending[0].get('created_at') or '')[11:16]} UTC",
                  f"Run publish {st} từ {(pending[0].get('created_at') or '')[11:16]} UTC"])
    if release_no_data(run):
        return _d("no_data", ["No publish run in local data.", "Dữ liệu local không có run publish."], ["No publish run in local data", "Dữ liệu local không có run publish"])
    if release_shipped(run, blockers):
        return _d("shipped", ["Published; publish run green.", "Đã publish; run publish xanh."], ["Publish run green; no blocker", "Run publish xanh; không có blocker"])
    c = run.get("conclusion") or "?"
    fixed = [f"#{b['num']}" for b in blockers]
    return _d("shipped_fail", ["Published with a failure.", "Đã publish nhưng có lỗi."],
              [f"Publish run {c}" + (f"; {fixed[0]} fixed later" if fixed else ""), f"Run publish {CONC_VI.get(c, c)}" + (f"; {fixed[0]} sửa sau" if fixed else "")])


def check():
    """Keep the tooltip text and the code in step: every rule function's first docstring line is a RULE text."""
    fns = {"cancel": cancel_ci, "keep": keep_ci, "dco": dco_fail, "rebase": rebase_first, "red": wait_fix, "merge": merge,
           "full": add_full, "mprun": mp_rerun, "unknown": merge_unknown, "nofull": hold_full, "author": wait_author, "triage": new_red, "watch": known_red, "quarantine": quarantine,
           "block": block_release, "fix": fix_carry_over, "out": item_out, "needs_test": item_needs_test, "in": item_in,
           "blocked": release_blocked, "no_data": release_no_data, "shipped": release_shipped, "shipped_fail": release_with_failures,
           "publishing": release_publishing}
    bad = [v for v, f in fns.items() if f.__doc__.strip().splitlines()[0] != RULE[v][0]]
    bad += [v for v in RULE if v not in VERBS]
    return bad
