"""Golden comparison of a built page: per-block sha256 with build-time stamps normalised. Python stdlib only.

  python -X utf8 golden_page.py save  <baseline.json> [--page P] [--site ../dist]
  python -X utf8 golden_page.py check <baseline.json> [--page P] [--site ../dist]    # exit 1 when a block changed

Why: two offline builds of the same inputs differ only in timestamps the build itself writes (measured: 10 of 8,873
lines, same byte length). Every timestamp at or after (build time - 15 min) is replaced by <build>, so what is left is
content. Collector snapshot times are older and are kept, so a data change still shows.

Blocks: every marker block of the page (`<!-- X:START -->...<!-- X:END -->`, `/* X:START */...` and `X:START ... X:END`
comments), the rest of the page outside any block ("outside"), and every JSON file listed in dist/data/manifest.json.
The point is to say WHICH blocks a change touched, e.g. an IA change may change the nav and the Inspector blocks and
nothing else.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent
PAGE = APP.parent / "plan-2026-11" / "06_PR_TO_CI_VISUAL.html"
TS = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?Z?")
MARK = re.compile(r"(?:<!--|/\*)\s*([A-Za-z0-9_:.-]+):START\s*(?:-->|\*/)(.*?)(?:<!--|/\*)\s*\1:END\s*(?:-->|\*/)", re.S)


def built_at(text):
    m = re.search(r'data-built="([^"]+)"', text)
    if not m:
        raise SystemExit("golden_page: no data-built stamp in the page (not a built page?)")
    return dt.datetime.fromisoformat(m.group(1).replace("Z", "+00:00")).astimezone(dt.timezone.utc)


def normalise(s, built):
    cut = built - dt.timedelta(minutes=15)

    def rep(m):
        v = m.group(0).rstrip("Z").replace(" ", "T")
        try:
            t = dt.datetime.fromisoformat(v)
        except ValueError:
            return m.group(0)
        t = t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t
        return "<build>" if t >= cut else m.group(0)
    return TS.sub(rep, s)


def h(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def blocks(page_path, site):
    text = Path(page_path).read_text(encoding="utf-8")
    built = built_at(text)
    out = {}
    rest = text
    for m in MARK.finditer(text):
        out["page:" + m.group(1)] = h(normalise(m.group(2), built))
        rest = rest.replace(m.group(0), "", 1)
    out["page:outside"] = h(normalise(rest, built))
    man = Path(site) / "data" / "manifest.json"
    if man.exists():
        mf = json.loads(man.read_text(encoding="utf-8"))
        for name, info in sorted((mf.get("files") or {}).items()):
            p = Path(site) / info["path"]
            if p.exists():
                out["data:" + name] = h(normalise(p.read_text(encoding="utf-8"), built))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["save", "check"])
    ap.add_argument("baseline")
    ap.add_argument("--page", default=str(PAGE))
    ap.add_argument("--site", default=str(APP / "dist"))
    a = ap.parse_args()
    cur = blocks(a.page, a.site)
    if a.mode == "save":
        Path(a.baseline).write_text(json.dumps(cur, indent=1, sort_keys=True), encoding="utf-8")
        print(f"saved {len(cur)} block hashes to {a.baseline}")
        return 0
    base = json.loads(Path(a.baseline).read_text(encoding="utf-8"))
    changed = sorted(k for k in set(base) | set(cur) if base.get(k) != cur.get(k))
    if changed:
        for k in changed:
            print(("CHANGED " if k in base and k in cur else "ADDED   " if k in cur else "REMOVED ") + k)
        print(f"RESULT: {len(changed)} of {len(set(base) | set(cur))} blocks differ")
        return 1
    print(f"RESULT: identical ({len(cur)} blocks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
