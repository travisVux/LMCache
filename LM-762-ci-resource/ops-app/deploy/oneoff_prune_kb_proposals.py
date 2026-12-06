"""ONE-OFF clean-up of superseded knowledge-base proposals in ops.db (round 5 review, F10 / F11). Python stdlib only.

NOT part of the refresh. Nothing calls this script; a person runs it once, by hand, after reading the dry run.

Why: until 2026-12-05 every refresh stored a new proposal with the full document text for every document it touched,
because the per-run provenance was part of the compared facts (fixed in backend/kb.py, stable_hash). The old rows are
closed ('superseded') and no page or export reads them, but they are most of ops.db and of every backup, release
folder and D1 push.

  python -X utf8 oneoff_prune_kb_proposals.py --db FILE                    # DRY RUN (default): prints, changes nothing
  python -X utf8 oneoff_prune_kb_proposals.py --db FILE --keep 3 --apply   # delete, then print the result
  python -X utf8 oneoff_prune_kb_proposals.py --db FILE --apply --vacuum   # also give the space back to the disk

What it would delete: rows of kb_proposal with status 'superseded', except the newest --keep (default 3) per document.
Never touched: open, accepted and rejected proposals; any proposal a kb_version row names (proposal_id); every other
table. --db has no default on purpose: name the file, and try a copy first.

Before --apply on the real data/ops.db: no refresh may be running, and today's backup must exist (deploy/backup.py).
After it: the next D1 push closes the same rows in the web database (one row write each; see OPS_D1_DAILY_WRITES).
"""
import argparse
import sqlite3
import sys
from pathlib import Path

SIZE = "length(CAST(new_body_md AS BLOB)) + length(CAST(diff AS BLOB)) + length(CAST(new_facts_json AS BLOB)) + length(CAST(changes_json AS BLOB))"
# superseded proposals ranked newest first inside their document; rn > keep = would go
PICK = f"""
SELECT proposal_id, doc_id, created_at, {SIZE} AS bytes FROM (
  SELECT p.*, ROW_NUMBER() OVER (PARTITION BY doc_id ORDER BY proposal_id DESC) AS rn
  FROM kb_proposal p WHERE p.status = 'superseded'
    AND p.proposal_id NOT IN (SELECT proposal_id FROM kb_version WHERE proposal_id IS NOT NULL)
) WHERE rn > ?
"""


def mb(n):
    return f"{(n or 0) / 2**20:.1f} MB"


def summary(con, title):
    print(title)
    tot = 0
    for st, n, b in con.execute(f"SELECT status, COUNT(*), SUM({SIZE}) FROM kb_proposal GROUP BY status ORDER BY status"):
        print(f"  {st:11} {n:6} rows  {mb(b):>9}")
        tot += n
    print(f"  {'all':11} {tot:6} rows")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", required=True, help="the SQLite file (no default: try a copy first)")
    ap.add_argument("--keep", type=int, default=3, help="superseded proposals kept per document, newest first (default 3)")
    ap.add_argument("--apply", action="store_true", help="really delete (without it: dry run)")
    ap.add_argument("--vacuum", action="store_true", help="with --apply: VACUUM afterwards (needs free disk = the file size)")
    a = ap.parse_args()
    db = Path(a.db).resolve()
    if not db.is_file():
        print(f"no such file: {db}")
        return 2
    if a.keep < 0:
        print("--keep must be 0 or more")
        return 2
    # dry run opens the file read-only, so it cannot change it even by mistake
    con = sqlite3.connect(str(db), timeout=30) if a.apply else sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)
    try:
        size0 = db.stat().st_size
        print(f"{'APPLY' if a.apply else 'DRY RUN (nothing is changed; add --apply to delete)'} · {db.name} · {mb(size0)} · keep {a.keep} superseded per document")
        summary(con, "kb_proposal now:")
        rows = con.execute(PICK, (a.keep,)).fetchall()
        n, b = len(rows), sum(r[3] or 0 for r in rows)
        docs = len({r[1] for r in rows})
        print(f"would delete: {n} superseded proposals of {docs} documents, about {mb(b)} of text"
              + (f" (created {min(r[2] for r in rows)[:10]} .. {max(r[2] for r in rows)[:10]})" if rows else ""))
        kept = con.execute("SELECT COUNT(*) FROM kb_proposal WHERE status='superseded'").fetchone()[0] - n
        print(f"would keep:   {kept} superseded proposals, and every open / accepted / rejected one")
        per = {}
        for r in rows:
            per[r[1]] = per.get(r[1], 0) + 1
        for d, c in sorted(per.items(), key=lambda x: -x[1])[:5]:
            print(f"  most rows: {d:28} {c}")
        if not a.apply:
            return 0
        if not rows:
            print("nothing to delete")
        else:
            with con:   # one transaction: all of it or nothing
                con.execute("CREATE TEMP TABLE _prune(id INTEGER PRIMARY KEY)")
                con.executemany("INSERT INTO _prune(id) VALUES (?)", [(r[0],) for r in rows])
                cur = con.execute("DELETE FROM kb_proposal WHERE status='superseded' AND proposal_id IN (SELECT id FROM _prune)")
                if cur.rowcount != n:
                    raise RuntimeError(f"expected to delete {n} rows, the database says {cur.rowcount}: rolled back")
            print(f"deleted {n} rows")
            summary(con, "kb_proposal after:")
        bad = con.execute("PRAGMA integrity_check").fetchone()[0]
        print("integrity_check:", bad)
        if a.vacuum:
            con.execute("VACUUM")
            print(f"VACUUM done: file {mb(size0)} -> {mb(db.stat().st_size)}")
        else:
            print("file size is unchanged until VACUUM (run again with --apply --vacuum, or let the freed pages be reused)")
        return 0 if bad == "ok" else 1
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
