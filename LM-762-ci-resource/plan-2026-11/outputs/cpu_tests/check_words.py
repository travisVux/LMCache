"""Wording check (round 2026-11-29): the VI page uses the glossary terms, not the banned forms.

1. One source for the verdict words: release_gate.py (rule summary), build_nav.py (context bar) and build_today.py use the
   VI forms of i18n_vi.GLOSSARY for GO / NO-GO / CANNOT TELL.
2. Renders the generated page 06_PR_TO_CI_VISUAL.html in headless Chrome with a Vietnamese browser (--lang=vi, fresh
   profile, real-time wait), drops script / style / code / pre / .obsraw / [lang=en] text, and fails on any
   i18n_vi.BANNED_VI form ("verdict", "cổng", "chập chờn", prose "fail", old verdict words, "21d trước" ...).
Run after build_page.py / build_today.py:  python -X utf8 check_words.py [--page PATH]
Exit 1 on any finding.
"""
import argparse
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from i18n_vi import BANNED_VI, GLOSSARY  # noqa: E402

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PAGE = HERE.parents[1] / "06_PR_TO_CI_VISUAL.html"


def source_check():
    vi = {g[0]: g[2] for g in GLOSSARY}
    need = [vi["GO"], vi["NO-GO"], vi["CANNOT TELL"]]
    files = [HERE / "build_nav.py", HERE / "build_today.py", HERE.parents[2] / "ops-app" / "backend" / "release_gate.py"]
    bad = []
    for f in files:
        t = f.read_text(encoding="utf-8")
        miss = [w for w in need if w not in t]
        if miss:
            bad.append(f"{f.name}: missing glossary verdict word(s) {miss}")
    return bad


def rendered_text(page):
    with tempfile.TemporaryDirectory() as prof:
        p = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--lang=vi", "--accept-lang=vi",
                            f"--user-data-dir={prof}", "--virtual-time-budget=20000", "--window-size=1280,1400", "--dump-dom",
                            page.resolve().as_uri() + "#obs/today"], capture_output=True, timeout=240)
    d = p.stdout.decode("utf-8", "replace")
    if 'lang="vi"' not in d[:3000]:
        raise SystemExit("check_words: the page did not switch to VI (html lang is not vi)")
    d = re.sub(r"(?is)<(script|style|code|pre|textarea)\b[^>]*>.*?</\1>", " ", d)
    for _ in range(3):   # leaf elements kept in English on purpose
        d = re.sub(r'(?is)<(\w+)\b[^>]*(?:class="[^"]*\bobsraw\b[^"]*"|lang="en")[^>]*>[^<]*</\1>', " ", d)
    t = html.unescape(re.sub(r"(?s)<[^>]+>", "\n", d))
    return [ln.strip() for ln in t.splitlines() if ln.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", default=str(PAGE))
    a = ap.parse_args()
    bad = source_check()
    lines = rendered_text(Path(a.page))
    for rx, use in BANNED_VI:
        r = re.compile(rx)
        hits = [ln for ln in lines if r.search(ln)]
        for ln in hits[:5]:
            bad.append(f"banned /{rx}/ (use: {use}): {ln[:140]}")
        if len(hits) > 5:
            bad.append(f"  ... {len(hits) - 5} more for /{rx}/")
    print(f"check_words: {len(lines)} VI text lines, {len(GLOSSARY)} glossary terms, {len(BANNED_VI)} banned forms")
    for b in bad:
        print("FAIL", b)
    print("PASS" if not bad else f"FAIL ({len(bad)})")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
