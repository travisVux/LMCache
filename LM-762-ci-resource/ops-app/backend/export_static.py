"""Write a static copy (frontend + API answers as JSON files) to ops-app/dist/.

The same frontend runs without the server: it reads api/*.json when window.OPS_STATIC is set.
Use it to look at the page offline, or later to publish to GitHub Pages.
Run:  python -X utf8 export_static.py
"""
import json
import shutil

import legacy
import model
import split_page
from config import DIST, FRONTEND
from db import connect


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, default=str), encoding="utf-8")


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(FRONTEND, DIST)
    # frontend/index.html is the redirect that replaced the second nav (2026-11-29): it is published as shell.html, so an
    # old shell.html#... link opens the page on the same view and is never a 404. index.html = the page itself.
    (DIST / "index.html").rename(DIST / "shell.html")
    # frontend / data split (split_page.py): index.html keeps no data; data/<build>/*.json + manifest.json
    man = split_page.split({"index.html": legacy.PAGE.read_text(encoding="utf-8")}, DIST)
    print(f"data build {man['build']}: {len(man['files'])} files, {sum(f['bytes'] for f in man['files'].values()) / 2**20:.1f} MB; "
          + ", ".join(f"{k} {v['bytes'] / 2**10:.0f} KB ({v['scripts']} scripts)" for k, v in man["pages"].items()))
    big, n = [], 0
    for f in legacy.linked_outputs():   # the page's relative evidence links must work in the copy too
        if f.stat().st_size > 15 * 2**20:
            big.append(f.name)
            continue
        dst = DIST / f.relative_to(legacy.PLAN)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
        n += 1
    print(f"page files copied: {n}" + (f"; skipped > 15 MB: {', '.join(big)}" if big else ""))
    con = connect()
    ov = model.overview(con)
    dump(DIST / "api" / "overview.json", ov)
    dump(DIST / "api" / "history.json", model.history(con))
    dump(DIST / "api" / "impact.json", model.ci_impact(con) or {})
    for r in ov["releases"]:
        dump(DIST / "api" / "release" / f"{r['tag']}.json", model.release_detail(con, r["tag"]))
    print(f"static copy in {DIST}  ({sum(1 for _ in DIST.rglob('*.json'))} json files)")


if __name__ == "__main__":
    main()
