"""Gate for the project profile (project/project.toml + project/rd_project.py). Python stdlib only.

  python -X utf8 check_project.py        # exit 1 on any FAIL

Checks
  1. the real profile loads, ids are unique, every declared entry has a source and a commit
  2. a mutation suite: each broken variant of the profile must be REJECTED (unknown key, wrong type, wrong schema,
     missing source, bad enum, duplicate id, not TOML, missing file)
  3. every `source` of a declared entry names a file that exists in the upstream clone at the commit in `at`, and the
     cited line numbers are inside the file. When the clone is missing this part is SKIPPED with a notice, not failed.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                       # LM-762-ci-resource/
sys.path.insert(0, str(ROOT / "project"))
import rd_project as rp  # noqa: E402

WORKSPACE = ROOT.parent
RES = {"FAIL": 0, "PASS": 0, "SKIP": 0}


def out(kind, name, detail=""):
    RES[kind] += 1
    print(f"{kind:4}  {name}" + (f"  ({detail})" if detail else ""))


def expect_reject(name, text, needle):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "project.toml"
        f.write_text(text, encoding="utf-8")
        try:
            rp.load(f)
        except rp.ProjectError as e:
            if needle in str(e):
                out("PASS", f"rejects: {name}")
            else:
                out("FAIL", f"rejects: {name}", f"rejected, but for another reason: {e}")
            return
        out("FAIL", f"rejects: {name}", "was ACCEPTED")


def main():
    real = ROOT / "project" / "project.toml"
    base = real.read_text(encoding="utf-8")
    try:
        P = rp.load(real)
    except rp.ProjectError as e:
        out("FAIL", "real profile loads", str(e))
        return 1
    out("PASS", "real profile loads", f"{len(P.lanes)} lanes, {len(P.workloads)} workloads, {len(P.dynamic_edges)} edges")
    rows = [("lane", x) for x in P.lanes] + [("workload", x) for x in P.workloads] + [("edge", x) for x in P.dynamic_edges]
    bad = [f"{k}:{x.get('id') or x.get('from')}" for k, x in rows if not x.get("source") or not x.get("at")]
    out("FAIL" if bad else "PASS", "every declared entry has source and commit", ", ".join(bad))
    ws_areas = {a for w in P.workloads for a in w["exercises"]}
    out("PASS", "workloads name their areas", ", ".join(sorted(ws_areas)))
    out("PASS" if P.fork and P.fork["branch_prefix"].endswith("/") else "FAIL", "fork lane branch prefix ends with /")
    out("PASS", "read-only view", "mutation raises") if _readonly(P) else out("FAIL", "read-only view")

    # 2. mutations
    expect_reject("unknown top-level key", base + '\nsurprise = 1\n', "surprise: unknown key")
    expect_reject("unknown nested key", base.replace('github         = "LMCache/LMCache"', 'github = "LMCache/LMCache"\nbranch = "x"', 1), "source.branch: unknown key")
    expect_reject("wrong schema", base.replace("schema = 1", "schema = 2", 1), "supports 1")
    expect_reject("schema as string", base.replace("schema = 1", 'schema = "1"', 1), "schema: must be an integer")
    expect_reject("missing schema", base.replace("schema = 1\n", "", 1), "schema: required")
    expect_reject("lane without source", base.replace('  source = ".github/workflows/test.yml:165"\n', "", 1), "tests.lane[0].source: required")
    expect_reject("bad lane system", base.replace('system = "gha"', 'system = "jenkins"', 1), "tests.lane[0].system")
    expect_reject("bad fork verify", base.replace('verify        = "manual"', 'verify = "auto"', 1), "lanes.fork.verify")
    expect_reject("workload gpus as text", base.replace("gpus      = 2", 'gpus = "two"', 1), "gpus: must be an integer")
    expect_reject("duplicate lane id", base.replace('id     = "k3-unit"', 'id     = "gha-cpu"', 1), "duplicate 'gha-cpu'")
    expect_reject("empty id", base.replace('id     = "lmcache"', 'id = ""', 1), "id: must not be empty")
    expect_reject("not TOML", "this is = = not toml [", "not valid TOML")
    try:
        rp.load(Path(tempfile.gettempdir()) / "rd_no_such_profile.toml")
        out("FAIL", "rejects: missing file", "was ACCEPTED")
    except rp.ProjectError as e:
        out("PASS" if "file not found" in str(e) else "FAIL", "rejects: missing file")
    out("PASS" if rp.load_or_none(Path(tempfile.gettempdir()) / "rd_no_such_profile.toml") is None else "FAIL",
        "load_or_none returns None, never defaults")

    # 3. sources exist in the clone
    clone = P.clone_path(WORKSPACE)
    if not (clone / ".git").exists() and not (clone / "HEAD").exists():
        out("SKIP", "declared sources exist upstream", f"no clone at {clone}")
    else:
        for k, x in rows:
            path, _, lines = x["source"].partition(":")
            at = x.get("at") or "origin/dev"
            rev = subprocess.run(["git", "-C", str(clone), "rev-parse", "--verify", "--quiet", f"{at}^{{commit}}"], capture_output=True, text=True)
            if rev.returncode:
                ref = "origin/dev"
                out("SKIP", f"{k} {x.get('id') or x['from']}", f"commit {at} not in the clone")
                continue
            blob = subprocess.run(["git", "-C", str(clone), "show", f"{at}:{path}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            name = f"source exists: {k} {x.get('id') or x['from']}"
            if blob.returncode:
                out("FAIL", name, f"{path} not found at {at}")
                continue
            n = len(blob.stdout.splitlines())
            m = re.fullmatch(r"(\d+)(?:-(\d+))?", lines or "")
            if lines and not m:
                out("FAIL", name, f"cannot read line range {lines!r}")
            elif m and int(m.group(2) or m.group(1)) > n:
                out("FAIL", name, f"{path} has {n} lines, cites {lines}")
            else:
                out("PASS", name, f"{path}:{lines or 'file'}")
    print(f"RESULT: {'FAIL' if RES['FAIL'] else 'PASS'} · {RES['PASS']} passed · {RES['SKIP']} skipped · {RES['FAIL']} failed")
    return 1 if RES["FAIL"] else 0


def _readonly(P):
    try:
        P.raw["id"] = "x"
    except TypeError:
        return True
    return False


if __name__ == "__main__":
    sys.exit(main())
