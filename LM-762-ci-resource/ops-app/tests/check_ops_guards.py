"""Operations guards added after the round 5 review (F1, F2, F4, F7, F10, G-02). Local and read-only.

  python -X utf8 tests/check_ops_guards.py

Nothing of the service is touched: no call to the live server (a second server object runs on a free loopback port
over a temp folder), no write to data/ops.db, releases/ or logs/, no network. Temp files go to the system temp folder.

  1. /healthz verdict  : a source refreshed by hand never turns it red; a stale or missing automatic source, a failed
                         refresh or a missing database does; a missing RELEASE_PREP.md is reported as missing
  2. /healthz over HTTP: ?strict=1 answers 200 / 503 by that verdict
  3. gzip              : text bodies are compressed when asked, with Vary, Content-Length and an own ETag; the
                         compressed bytes are kept per file + mtime; small and binary files are sent as they are
  4. release.json      : publish.git_state says dirty + how many files, and how many commits are not pushed
  5. kb proposals      : a build that differs only in its provenance is not a change
  6. digest            : the "runs not ok" line counts logs/ALERTS.log
  7. web refresh       : the Cloudflare function refuses a second request inside the cool-down (needs node; else skipped)
  8. refresh.ps1       : parses (needs powershell; else skipped)
"""
import gzip
import http.client
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import datetime as dt
from http.server import ThreadingHTTPServer
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP / "backend"))
sys.path.insert(0, str(APP / "deploy"))
import server  # noqa: E402
import publish  # noqa: E402
import kb  # noqa: E402
import digest  # noqa: E402

BAD = []


def check(name, cond, detail=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        BAD.append(name)


def src(key, age, manual_keys=("trace_agent", "release_prep")):
    return dict(key=key, label=key, at=None if age is None else "x", age_h=age, stale=age is not None and age > 48,
                manual=key in manual_keys, missing=age is None)


def fresh(**over):
    ages = dict(ops_db=11, observe_snapshot=11, ops_ci_24h=11, trace_agent=635.4, report1130=7, release_prep=None)
    ages.update(over)
    return [src(k, v) for k, v in ages.items()]


def t_verdict():
    print("1. /healthz verdict")
    v = server.health_verdict(fresh(), dict(status="ok"))
    check("old Trace Agent + no RELEASE_PREP.md: ok stays true", v["ok"] and v["status"] == "ok", str(v))
    check("... both are listed as known limits", {x["key"]: x["state"] for x in v["known_limits"]} == {"trace_agent": "old", "release_prep": "missing"}, str(v))
    check("... RELEASE_PREP.md is reported missing", "release_prep" in v["missing"] and v["stale"] == [])
    v = server.health_verdict(fresh(observe_snapshot=49), dict(status="ok"))
    check("automatic source older than 48 h: not ok, status stale", not v["ok"] and v["status"] == "stale" and v["stale"] == ["observe_snapshot"], str(v))
    v = server.health_verdict(fresh(ops_ci_24h=None), dict(status="ok"))
    check("automatic source with no date: not ok", not v["ok"] and v["status"] == "source missing", str(v))
    v = server.health_verdict(fresh(), dict(status="failed"))
    check("last refresh failed: not ok", not v["ok"] and v["status"] == "refresh failed", str(v))
    v = server.health_verdict(fresh(), dict(status="warn"))
    check("last refresh warn: ok, status warn", v["ok"] and v["status"] == "warn", str(v))
    v = server.health_verdict(fresh(), None, db_exists=False)
    check("no database file: not ok", not v["ok"] and v["status"] == "no database", str(v))
    v = server.health_verdict(fresh(), None)
    check("no last-refresh.json yet: ok by the sources alone", v["ok"])
    rows = server._health_sources([dict(key="trace_agent", at="2026-11-09T03:23:10Z", age_h=635.4, stale=True),
                                   dict(key="release_prep", at=None, age_h=None, stale=False),
                                   dict(key="ops_db", at="x", age_h=1.0, stale=False)])
    m = {r["key"]: r for r in rows}
    check("source rows carry manual / missing marks", m["trace_agent"]["manual"] and m["release_prep"]["missing"] and not m["ops_db"]["manual"]
          and not m["ops_db"]["missing"])


class Srv:
    """The handler of server.py on a free loopback port, serving a temp folder (never the live site)."""

    def __init__(self, site, db):
        server.H.src = server.Source(str(site), str(db))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def get(self, path, method="GET", **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request(method, path, headers=headers)
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, body

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def t_http(tmp):
    site = tmp / "site"
    (site / "data").mkdir(parents=True)
    big = ("<!doctype html><title>t</title>" + "<p>Release Desk đo lường</p>\n" * 4000).encode("utf-8")
    (site / "index.html").write_bytes(big)
    js = json.dumps({"rows": [{"n": i, "t": "value %d" % (i % 7)} for i in range(5000)]}).encode()
    (site / "data" / "a.json").write_bytes(js)
    (site / "small.css").write_bytes(b"a{color:red}")
    png = os.urandom(4000)
    (site / "x.png").write_bytes(png)
    db = tmp / "t.db"
    sqlite3.connect(db).close()
    server.LOG.disabled = True
    real_ages, real_app = server.model.source_ages, server.APP
    s = Srv(site, db)
    try:
        print("2. /healthz over HTTP (temp server, port %d)" % s.port)
        logs = tmp / "app" / "logs"
        logs.mkdir(parents=True)
        server.APP = tmp / "app"
        state = dict(rows=fresh())
        server.model.source_ages = lambda con, line=None: [dict(key=r["key"], label=r["label"], at=r["at"], age_h=r["age_h"], stale=r["stale"]) for r in state["rows"]]
        (logs / "last-refresh.json").write_text('﻿{"status":"ok","at":"2026-12-05T04:06:16Z","text":"new build is live"}', encoding="utf-8")
        st, h, b = s.get("/healthz?strict=1")
        j = json.loads(gzip.decompress(b) if h.get("content-encoding") == "gzip" else b)
        check("strict: 200 while only a manual source is old", st == 200 and j["ok"] is True and j["stale"] == [] and j["known_limits"], f"{st} {j.get('status')}")
        state["rows"] = fresh(ops_db=60)
        st, h, b = s.get("/healthz?strict=1")
        check("strict: 503 when an automatic source is stale", st == 503 and json.loads(b)["stale"] == ["ops_db"], str(st))
        st, h, b = s.get("/healthz")
        check("not strict: 200 with ok false", st == 200 and json.loads(b)["ok"] is False, str(st))
        state["rows"] = fresh()
        (logs / "last-refresh.json").write_text('{"status":"failed","at":"2026-12-05T04:06:16Z","text":"step x failed"}', encoding="utf-8")
        (logs / "ALERTS.log").write_text("2026-12-05T04:06:16Z failed [NOT SENT: OPS_ALERT_URL is not set in ops-app.env] step x failed (log: r.log)\n", encoding="utf-8")
        st, h, b = s.get("/healthz?strict=1")
        j = json.loads(b)
        check("strict: 503 after a failed refresh; the last alert line is shown to this machine", st == 503 and j["status"] == "refresh failed"
              and (j.get("alerts") or {}).get("count") == 1 and "NOT SENT" in j["alerts"]["last"], f"{st} {j.get('status')} {j.get('alerts')}")

        print("3. gzip")
        st, h, b = s.get("/index.html", **{"Accept-Encoding": "gzip, deflate, br"})
        check("html is gzip when the client accepts it", st == 200 and h.get("content-encoding") == "gzip" and gzip.decompress(b) == big, f"{st} {h.get('content-encoding')}")
        check("Content-Length is the compressed size, and it is smaller", int(h["content-length"]) == len(b) < len(big) // 5, f"{h.get('content-length')} of {len(big)}")
        check("Vary: Accept-Encoding", h.get("vary") == "Accept-Encoding", str(h.get("vary")))
        tag_gz = h.get("etag")
        st, h2, b2 = s.get("/index.html")
        check("no Accept-Encoding: the plain bytes, still Vary", st == 200 and "content-encoding" not in h2 and b2 == big and h2.get("vary") == "Accept-Encoding"
              and int(h2["content-length"]) == len(big))
        check("the two forms have different ETags", tag_gz and h2.get("etag") and tag_gz != h2["etag"] and tag_gz.endswith('-gz"'), f"{tag_gz} {h2.get('etag')}")
        for nm, tag in (("gzip", tag_gz), ("plain", h2["etag"])):
            st, h3, b3 = s.get("/index.html", **{"Accept-Encoding": "gzip", "If-None-Match": tag})
            check(f"304 on the {nm} ETag, no body, Vary kept", st == 304 and b3 == b"" and h3.get("vary") == "Accept-Encoding", str(st))
        st, h, b = s.get("/index.html", **{"Accept-Encoding": "gzip;q=0, identity"})
        check("gzip;q=0 is respected", st == 200 and "content-encoding" not in h and b == big)
        st, h, b = s.get("/index.html", "HEAD", **{"Accept-Encoding": "gzip"})
        check("HEAD: gzip headers, no body", st == 200 and h.get("content-encoding") == "gzip" and b == b"" and int(h["content-length"]) < len(big))
        n0 = len(server._GZ)
        for _ in range(3):
            st, h, b = s.get("/data/a.json", **{"Accept-Encoding": "gzip"})
        check("json is gzip and round-trips", st == 200 and h.get("content-encoding") == "gzip" and gzip.decompress(b) == js)
        check("compressed once per file version (cache +1 after 3 requests)", len(server._GZ) == n0 + 1, f"{n0} -> {len(server._GZ)}")
        js2 = js + b" "
        (site / "data" / "a.json").write_bytes(js2)
        os.utime(site / "data" / "a.json", ns=(10**18 + 5 * 10**17, 10**18 + 5 * 10**17))
        st, h, b = s.get("/data/a.json", **{"Accept-Encoding": "gzip"})
        check("a changed file is compressed again and replaces the old entry", gzip.decompress(b) == js2 and len(server._GZ) == n0 + 1, str(len(server._GZ)))
        st, h, b = s.get("/small.css", **{"Accept-Encoding": "gzip"})
        check("a small file is sent as it is", st == 200 and "content-encoding" not in h and b == b"a{color:red}")
        st, h, b = s.get("/x.png", **{"Accept-Encoding": "gzip"})
        check("a binary file is sent as it is, without Vary", st == 200 and "content-encoding" not in h and b == png and "vary" not in h)
        st, h, b = s.get("/api/db", **{"Accept-Encoding": "gzip"})
        check("an API answer still parses (gzip or not)", st == 200 and isinstance(json.loads(gzip.decompress(b) if h.get("content-encoding") == "gzip" else b), dict), str(st))
    finally:
        s.close()
        server.model.source_ages, server.APP = real_ages, real_app
    check("accepts_gzip parsing", server.accepts_gzip("br, gzip") and server.accepts_gzip("GZIP;q=0.5") and not server.accepts_gzip("br")
          and not server.accepts_gzip(None) and not server.accepts_gzip("gzip;q=0.0"))


def git(repo, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                        "-c", "init.defaultBranch=main", "-c", "core.autocrlf=false", *args], capture_output=True, text=True, env=env)
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:200]}")
    return r.stdout


def t_git_state(tmp):
    print("4. release.json: dirty flag (temp git repository)")
    if not shutil.which("git"):
        print("  skipped: git not found")
        return
    remote, repo = tmp / "remote.git", tmp / "repo"
    remote.mkdir()
    repo.mkdir()
    git(remote, "init", "--bare", "-q")
    git(repo, "init", "-q")
    (repo / "a.txt").write_text("one\n", encoding="utf-8")
    (repo / "b.txt").write_text("one\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "first")
    s = publish.git_state(repo)
    check("clean tree, no upstream: dirty false, unpushed unknown", s == dict(dirty=False, modified=0, untracked=0, unpushed=None), str(s))
    git(repo, "remote", "add", "origin", str(remote))
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    git(repo, "push", "-q", "-u", "origin", branch)
    check("pushed: unpushed 0", publish.git_state(repo)["unpushed"] == 0, str(publish.git_state(repo)))
    (repo / "a.txt").write_text("two\n", encoding="utf-8")
    git(repo, "commit", "-q", "-am", "second")
    (repo / "b.txt").write_text("changed\n", encoding="utf-8")
    (repo / "new1.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "sub").mkdir()
    (repo / "sub" / "new2.py").write_text("x = 2\n", encoding="utf-8")
    s = publish.git_state(repo)
    check("1 modified + 2 untracked + 1 commit not pushed", s == dict(dirty=True, modified=1, untracked=2, unpushed=1), str(s))
    s = publish.git_state(tmp / "nowhere")
    check("no repository: every value unknown, no error", s == dict(dirty=None, modified=None, untracked=None, unpushed=None), str(s))
    src_txt = (APP / "deploy" / "publish.py").read_text(encoding="utf-8")
    check("publish writes dirty / dirty_files / unpushed into release.json", "meta.update(dirty=gs[\"dirty\"], dirty_files=" in src_txt and "unpushed=gs[\"unpushed\"]" in src_txt)


def t_kb():
    print("5. kb proposals: provenance alone is not a change")
    a = dict(pr="1", title="t", open_overlap=["b", "a"], sha="abc", prov=dict(data_at="2026-12-04 15:42", upstream="eb8e5d6f98"))
    b = dict(a, prov=dict(data_at="2026-12-05 03:41", upstream="c81b9bb10a"))
    c = dict(b, sha="def")
    check("same facts, newer provenance: same stable hash (the full hash differs)", kb.stable_hash(a) == kb.stable_hash(b) and kb.h(a) != kb.h(b))
    check("a real fact change: different stable hash", kb.stable_hash(b) != kb.stable_hash(c))
    check("the facts handed in are not changed", "prov" in a and a["open_overlap"] == ["b", "a"])
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript("""
CREATE TABLE kb_doc(doc_id TEXT PRIMARY KEY, kind TEXT, subject TEXT, title TEXT, status TEXT, current_version INTEGER, created_at TEXT, updated_at TEXT, last_seen TEXT);
CREATE TABLE kb_version(doc_id TEXT, version INTEGER, body_md TEXT, facts_json TEXT, facts_hash TEXT, author TEXT, reason TEXT, created_at TEXT, proposal_id INTEGER, decided_by TEXT, facts_made TEXT);
CREATE TABLE kb_proposal(proposal_id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id TEXT, base_version INTEGER, trigger TEXT, changes_json TEXT, diff TEXT, new_body_md TEXT,
  new_facts_json TEXT, new_facts_hash TEXT, status TEXT DEFAULT 'open', created_at TEXT, decided_at TEXT, source TEXT DEFAULT 'build', input_made TEXT, decided_by TEXT,
  decision_reason TEXT, superseded_by INTEGER);
CREATE TABLE kb_link(doc_id TEXT, ref TEXT, rel TEXT, PRIMARY KEY(doc_id, ref, rel));""")
    up = lambda f, now: kb.upsert_doc(con, "rfc:1", "rfc", "pr:1", "t", f, "# body\n", [], now)   # noqa: E731
    n = lambda: con.execute("SELECT COUNT(*) FROM kb_proposal").fetchone()[0]   # noqa: E731
    check("first build creates the document", up(a, "t1") == "created")
    check("next run, provenance only: same, no proposal", up(b, "t2") == "same" and n() == 0)
    check("a real change: one proposal", up(c, "t3") == "proposed" and n() == 1)
    d = dict(c, prov=dict(data_at="2026-12-06 03:41", upstream="0123456789"))
    check("the same change on the next run: already open, no new row", up(d, "t4") == "proposed (already open)" and n() == 1, str(n()))
    check("another real change: the old proposal is superseded by one new row", up(dict(d, sha="ghi"), "t5") == "proposed" and n() == 2
          and con.execute("SELECT COUNT(*) FROM kb_proposal WHERE status='open'").fetchone()[0] == 1)
    con.close()


def t_digest(tmp):
    print("6. digest: runs not ok")
    logs = tmp / "dlogs"
    logs.mkdir()
    now = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)
    (logs / "ALERTS.log").write_text(
        "﻿2026-11-20T00:10:00Z failed [NOT SENT: x] old (log: a.log)\n"
        "2026-12-01T00:10:00Z warn [NOT SENT: x] D1 (log: b.log)\n"
        "2026-12-02T00:10:00Z warn [NOT SENT: x] D1 (log: c.log)\n"
        "2026-12-03T00:10:00Z failed [sent to OPS_ALERT_URL] check_sync (log: d.log)\n"
        "2026-12-03T00:10:00Z failed [ALERT POST FAILED: WebException] the line above did not reach OPS_ALERT_URL\n"
        "not a line\n", encoding="utf-8")
    old = os.environ.pop("OPS_ALERT_URL", None)
    try:
        ln = digest.ops_line(logs, now)
        check("counts the last 7 days, says the channel is not set", "1 failed, 2 warn" in ln and "NOT SET" in ln, ln)
        os.environ["OPS_ALERT_URL"] = "https://example.invalid/x"
        check("says set when it is, without showing the URL", digest.ops_line(logs, now).endswith("alert channel: set"))
        check("no file: none", "none" in digest.ops_line(tmp / "nope", now))
    finally:
        os.environ.pop("OPS_ALERT_URL", None)
        if old is not None:
            os.environ["OPS_ALERT_URL"] = old


NODE_TEST = r"""
import { pathToFileURL } from "node:url";
const mod = await import(pathToFileURL(process.argv[2]).href);
const kv = (init) => { const m = new Map(Object.entries(init)); return { m,
  get: async (k, t) => (m.has(k) ? (t === "json" ? JSON.parse(m.get(k)) : m.get(k)) : null),
  put: async (k, v) => { m.set(k, v); } }; };
const post = async (env, h = { "X-Release-Desk": "refresh" }) => {
  const r = await mod.onRequestPost({ request: new Request("https://x.example/api/refresh", { method: "POST", headers: h }), env });
  return [r.status, await r.json()]; };
const iso = (minAgo) => new Date(Date.now() - minAgo * 60000).toISOString();
const out = {};
let env = { RD_CTL: kv({}) };
out.first = (await post(env))[0];                                   // 202, queued
out.accepted_written = env.RD_CTL.m.has("accepted") && env.RD_CTL.m.has("request");
env.RD_CTL.m.delete("request");                                     // the PC picked it up; status key not written yet
out.second = await post(env);                                       // 429: the function's own clock
env = { RD_CTL: kv({ status: JSON.stringify({ state: "done", at: iso(20) }) }) };
out.after_done_20 = await post(env);                                // 429 (was allowed with the 15 min cool-down)
env = { RD_CTL: kv({ status: JSON.stringify({ state: "failed", at: iso(61) }), accepted: JSON.stringify({ at: iso(90) }) }) };
out.after_61 = (await post(env))[0];                                // 202
env = { RD_CTL: kv({ status: JSON.stringify({ state: "running", at: iso(1) }) }) };
out.running = (await post(env))[0];                                 // 409
env = { RD_CTL: kv({ accepted: JSON.stringify({ at: iso(30) }), status: JSON.stringify({ state: "odd", at: iso(30) }) }) };
out.unknown_state = (await post(env))[0];                           // 429: no longer depends on the state name
env = { RD_CTL: kv({ accepted: JSON.stringify({ at: iso(5) }), request: JSON.stringify({ at: iso(5) }) }) };
out.already_queued = (await post(env))[0];                          // 202, the same request
out.no_header = (await post({ RD_CTL: kv({}) }, {}))[0];            // 403
out.no_kv = (await post({}))[0];                                    // 503
console.log(JSON.stringify(out));
"""


def t_refresh_js(tmp):
    print("7. web refresh cool-down (Cloudflare function, run in node with a fake KV)")
    node = shutil.which("node")
    if not node:
        print("  skipped: node not found")
        return
    f = tmp / "t.mjs"
    f.write_text(NODE_TEST, encoding="utf-8")
    mod = tmp / "refresh.mjs"
    shutil.copy2(APP / "deploy" / "pages-functions" / "functions" / "api" / "refresh.js", mod)
    r = subprocess.run([node, str(f), str(mod)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("node ran the function", False, (r.stderr or r.stdout)[-300:])
        return
    check("first request is queued and the function records it", o["first"] == 202 and o["accepted_written"], str(o))
    check("second request right after: 429 with minutes to wait", o["second"][0] == 429 and 55 <= o["second"][1]["retry_after_min"] <= 60, str(o["second"]))
    check("20 min after a finished run: still 429 (60 min cool-down)", o["after_done_20"][0] == 429 and 38 <= o["after_done_20"][1]["retry_after_min"] <= 41, str(o["after_done_20"]))
    check("61 min after the last run: queued", o["after_61"] == 202, str(o))
    check("running: 409", o["running"] == 409, str(o))
    check("a status the function does not know cannot skip the cool-down", o["unknown_state"] == 429, str(o))
    check("already queued: 202; no header: 403; no KV: 503", (o["already_queued"], o["no_header"], o["no_kv"]) == (202, 403, 503), str(o))


def t_ps1():
    print("8. refresh.ps1 parses")
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        print("  skipped: powershell not found")
        return
    f = APP / "deploy" / "refresh.ps1"
    cmd = ("$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('%s',[ref]$t,[ref]$e);"
           "if($e.Count){$e|%%{$_.ToString()};exit 1}else{'parse ok'}") % str(f).replace("'", "''")
    r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", cmd], capture_output=True, text=True, timeout=120)
    check("no parse error", r.returncode == 0 and "parse ok" in r.stdout, (r.stdout + r.stderr)[-300:])
    txt = f.read_text(encoding="utf-8-sig")
    check("a warn run is not silent (ALERTS.log + pop-up)", "ALERTS.log" in txt and "@('failed', 'busy', 'warn')" in txt)
    check("orphan part logs are handled at the start of a run", "Clear-OrphanParts" in txt)
    check("ci impact is computed again after the ETL of the same run", txt.find("'ci_impact_recompute'") > txt.find("$fail += @(Wait-Steps $par)") > 0)


def main():
    tmp = Path(tempfile.mkdtemp(prefix="check_ops_guards_"))
    try:
        t_verdict()
        t_http(tmp)
        t_git_state(tmp)
        t_kb()
        t_digest(tmp)
        t_refresh_js(tmp)
        t_ps1()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("RESULT:", "PASS" if not BAD else f"FAIL ({len(BAD)}): " + "; ".join(BAD))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
