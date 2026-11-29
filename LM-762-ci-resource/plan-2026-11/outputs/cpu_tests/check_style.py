"""Style lint for the served CSS (round 4, "Slate Ledger"). Usage: python check_style.py [--site ../../../ops-app/dist] [-v]

Reads every <style> block of the served index.html (and any served *.css) and checks two rules of the design system:
  F  font sizes: a px font size must be one of the type tokens 28 / 20 / 16 / 14 / 13 / 12 px (or 12.5 px = --fs-code).
     Use var(--fs-display|title|heading|body|body-sm|label|code) instead of a literal.
  A  accents: no coloured left / top edge (border-left / border-top 2 px+ in a colour, or an inset 2 px+ box-shadow bar).
     A surface is a .rd-panel (1 px var(--border)); state is a .rd-chip, never a coloured edge.
Older builders still carry literals, so the check is a RATCHET: it fails when a count goes ABOVE the recorded baseline
(new debt) and asks to lower the baseline when a count drops. Target: 0 / 0.
"""
import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOWED = {"12", "12.5", "13", "14", "16", "20", "28"}
# recorded 2026-11-29 (round 4). Lower these when you remove literals; never raise them.
BASELINE = {"F": 24, "A": 17}   # F 123 -> 24 (round 5); the rest sit in the static <style> of 06_PR_TO_CI_VISUAL.html   # A left: build_pr_map.py (classic PR map), build_impact.py, build_report1130.py, section9_html.py (.sdesc / .callout)

NEUTRAL = r"(?:var\(--(?:border|border-strong|divider|grid|surface-\d|bg)\)|transparent|none|currentColor|#30363d|#21262d)"
RE_FS = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", re.I)
RE_FONT = re.compile(r"(?<![-\w])font\s*:\s*([^;}\"']+)", re.I)
RE_EDGE = re.compile(r"border-(?:left|top)\s*:\s*([2-9](?:\.\d+)?)px\s+(?:solid|dashed)\s+([^;}!]+)", re.I)
RE_EDGEC = re.compile(r"border-(?:left|top)-color\s*:\s*([^;}!]+)", re.I)
RE_BAR = re.compile(r"box-shadow\s*:\s*inset\s+([2-9])px\s+0\s+0\s+([^;},]+)", re.I)


def PSEUDO(css, i):
    """CSS triangles (arrowheads) are drawn with borders on ::before / ::after: not an accent edge."""
    return '::' in rule_of(css, i) or ':after' in rule_of(css, i) or ':before' in rule_of(css, i)


def css_of(site):
    out = []
    for f in [os.path.join(site, "index.html")] + glob.glob(os.path.join(site, "*.css")):
        if not os.path.exists(f):
            continue
        s = open(f, encoding="utf-8", errors="replace").read()
        if f.endswith(".css"):
            out.append((os.path.basename(f), s))
        else:
            out += [(os.path.basename(f), m) for m in re.findall(r"<style[^>]*>(.*?)</style>", s, re.S | re.I)]
    return out


def rule_of(css, i):
    a = css.rfind("}", 0, i) + 1
    b = css.find("{", a)
    return re.sub(r"\s+", " ", css[a:b]).strip()[:90]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.path.join(HERE, "..", "..", "..", "ops-app", "dist"))
    ap.add_argument("-v", action="store_true", help="list every finding")
    a = ap.parse_args()
    blocks = css_of(a.site)
    if not blocks:
        print("FAIL: no served CSS found under", a.site)
        return 1
    F, A = [], []
    for name, css in blocks:
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        for m in RE_FS.finditer(css):
            if m.group(1) not in ALLOWED:
                F.append((m.group(1) + "px", rule_of(css, m.start())))
        for m in RE_FONT.finditer(css):
            sz = re.search(r"(?:^|\s)(\d+(?:\.\d+)?)px(?:\s*/|\s|$)", m.group(1))
            if sz and sz.group(1) not in ALLOWED:
                F.append((sz.group(1) + "px", rule_of(css, m.start())))
        for m in RE_EDGE.finditer(css):
            if not re.match(NEUTRAL, m.group(2).strip()) and not PSEUDO(css, m.start()):
                A.append((m.group(0)[:60], rule_of(css, m.start())))
        for m in RE_EDGEC.finditer(css):
            if not re.match(NEUTRAL, m.group(1).strip()) and not PSEUDO(css, m.start()):
                A.append((m.group(0)[:60], rule_of(css, m.start())))
        for m in RE_BAR.finditer(css):
            if not re.match(NEUTRAL, m.group(2).strip()):
                A.append((m.group(0)[:60], rule_of(css, m.start())))
    ok = True
    for k, L, what in (("F", F, "px font sizes outside the token set"), ("A", A, "coloured left / top accents")):
        n, base = len(L), BASELINE[k]
        state = "PASS" if n <= base else "FAIL"
        ok &= n <= base
        print(f"{k} {state}: {n} {what} (baseline {base}{', lower it to ' + str(n) if n < base else ''})")
        if a.v or n > base:
            sizes = {}
            for v, r in L:
                sizes.setdefault(v, []).append(r)
            for v, rs in sorted(sizes.items(), key=lambda x: -len(x[1])):
                print(f"   {v:>8} x{len(rs):<3} e.g. {' | '.join(rs[:3])}")
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
