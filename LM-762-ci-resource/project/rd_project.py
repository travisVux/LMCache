"""Project profile loader (Track B, milestone B-M0). Python stdlib only (tomllib).

  from rd_project import load
  P = load()                      # reads project/project.toml, or the file named by env RD_PROJECT
  P.id, P.github, P.device_markers, P.lanes, P.workloads, P.dynamic_edges, P.fork

  python -X utf8 rd_project.py --check [path]       # validate and print a summary; exit 1 on any error

Rules
  - `schema = 1` is required (the contract can grow without breaking readers; a different value is an error).
  - Unknown keys are errors at every level, so a typo cannot silently drop a lane or a workload.
  - Every declared lane, workload and dynamic edge must say where it comes from (`source`), so nothing declared is
    unsourced. `reviewed` defaults to false.
  - A broken file raises ProjectError listing every problem (fail closed). Callers that must keep working without a
    profile use load_or_none(), which returns None and never guesses defaults.
  - No LMCache constant lives in this module: it knows the shape of the contract, not a project.
"""
import os
import sys
import tomllib
from pathlib import Path
from types import MappingProxyType

HERE = Path(__file__).resolve().parent
DEFAULT_PATH = HERE / "project.toml"
SCHEMA = 1
FORK_VERIFY = ("gha", "buildkite", "local", "manual")
LANE_SYSTEMS = ("gha", "buildkite")


class ProjectError(Exception):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__("; ".join(self.problems))


# a spec is {key: (type, required)} or {key: [spec]} for arrays of tables or {key: {spec}} for tables
S = str
LANE = {"id": (S, True), "system": (S, True), "job": (S, True), "select": (S, True), "source": (S, True),
        "at": (S, False), "reviewed": (bool, False), "note": (S, False)}
WORKLOAD = {"id": (S, True), "pipeline": (S, True), "gpus": (int, True), "exercises": ([S], True),
            "metric": {"name": (S, True), "rule": (S, True)}, "trigger": (S, False), "external_plugin": (bool, False),
            "source": (S, True), "at": (S, False), "reviewed": (bool, False), "note": (S, False)}
EDGE = {"from": (S, True), "to": (S, True), "why": (S, True), "source": (S, True), "at": (S, False),
        "reviewed": (bool, False)}
SPEC = {
    "schema": (int, True), "id": (S, True), "title": (S, True),
    "source": {"github": (S, True), "default_branch": (S, True), "clone": (S, True)},
    "lanes": {"fork": {"github": (S, True), "remote": (S, True), "branch_prefix": (S, True), "verify": (S, True)}},
    "tests": {"package": (S, True), "roots": ([S], True), "device_markers": ([S], True), "lane": [LANE]},
    "workload": [WORKLOAD],
    "dynamic_edge": [EDGE],
}


def _check(spec, data, path, errs):
    for k in data:
        if k not in spec:
            errs.append(f"{path}{k}: unknown key")
    for k, rule in spec.items():
        here = f"{path}{k}"
        if isinstance(rule, tuple):
            typ, required = rule
            if k not in data:
                if required:
                    errs.append(f"{here}: required")
                continue
            v = data[k]
            if isinstance(typ, list):
                if not isinstance(v, list) or not all(isinstance(x, typ[0]) for x in v):
                    errs.append(f"{here}: must be a list of {typ[0].__name__}")
            elif typ is int and (isinstance(v, bool) or not isinstance(v, int)):
                errs.append(f"{here}: must be an integer")
            elif not isinstance(v, typ):
                errs.append(f"{here}: must be {typ.__name__}")
            elif typ is str and not v.strip() and k not in ("job", "note"):
                errs.append(f"{here}: must not be empty")
        elif isinstance(rule, list):
            if k in data:
                if not isinstance(data[k], list):
                    errs.append(f"{here}: must be an array of tables")
                else:
                    for i, row in enumerate(data[k]):
                        if isinstance(row, dict):
                            _check(rule[0], row, f"{here}[{i}].", errs)
                        else:
                            errs.append(f"{here}[{i}]: must be a table")
        else:
            if k in data:
                if isinstance(data[k], dict):
                    _check(rule, data[k], here + ".", errs)
                else:
                    errs.append(f"{here}: must be a table")
            elif k in ("source",):
                errs.append(f"{here}: required")


def validate(data):
    errs = []
    _check(SPEC, data, "", errs)
    if data.get("schema") != SCHEMA and "schema" in data:
        errs.append(f"schema: this reader supports {SCHEMA}, the file says {data.get('schema')!r}")
    for i, ln in enumerate((data.get("tests") or {}).get("lane") or []):
        if isinstance(ln, dict) and ln.get("system") not in LANE_SYSTEMS:
            errs.append(f"tests.lane[{i}].system: must be one of {LANE_SYSTEMS}")
    fork = (data.get("lanes") or {}).get("fork")
    if isinstance(fork, dict) and fork.get("verify") not in FORK_VERIFY:
        errs.append(f"lanes.fork.verify: must be one of {FORK_VERIFY}")
    for name, rows in (("tests.lane", (data.get("tests") or {}).get("lane") or []),
                       ("workload", data.get("workload") or []), ("dynamic_edge", data.get("dynamic_edge") or [])):
        seen = set()
        for i, r in enumerate(rows):
            if isinstance(r, dict) and name != "dynamic_edge":
                if r.get("id") in seen:
                    errs.append(f"{name}[{i}].id: duplicate {r.get('id')!r}")
                seen.add(r.get("id"))
    return errs


def _ro(x):
    if isinstance(x, dict):
        return MappingProxyType({k: _ro(v) for k, v in x.items()})
    if isinstance(x, list):
        return tuple(_ro(v) for v in x)
    return x


class Project:
    """Read-only view of a validated profile."""

    def __init__(self, data, path):
        d = _ro(data)
        self.raw, self.path = d, Path(path)
        self.id, self.title = d["id"], d["title"]
        self.github = d["source"]["github"]
        self.default_branch = d["source"]["default_branch"]
        self.clone_rel = d["source"]["clone"]
        self.fork = d.get("lanes", {}).get("fork")
        t = d.get("tests", {})
        self.package = t.get("package", "")
        self.roots = tuple(t.get("roots", ()))
        self.device_markers = tuple(t.get("device_markers", ()))
        self.lanes = tuple(t.get("lane", ()))
        self.workloads = tuple(d.get("workload", ()))
        self.dynamic_edges = tuple(d.get("dynamic_edge", ()))

    def clone_path(self, workspace):
        return Path(workspace) / self.clone_rel

    def workloads_for_areas(self, areas):
        want = set(areas)
        return tuple(w for w in self.workloads if want & set(w["exercises"]))

    def unreviewed(self):
        rows = [("tests.lane", x) for x in self.lanes] + [("workload", x) for x in self.workloads] + \
               [("dynamic_edge", x) for x in self.dynamic_edges]
        return tuple((k, x.get("id") or f"{x.get('from')} -> {x.get('to')}") for k, x in rows if not x.get("reviewed", False))


def load(path=None):
    p = Path(path or os.environ.get("RD_PROJECT") or DEFAULT_PATH)
    try:
        data = tomllib.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ProjectError([f"{p}: file not found"])
    except tomllib.TOMLDecodeError as e:
        raise ProjectError([f"{p}: not valid TOML ({e})"])
    errs = validate(data)
    if errs:
        raise ProjectError([f"{p.name}: {e}" for e in errs])
    return Project(data, p)


def load_or_none(path=None):
    """None when the profile is missing or invalid. Never returns defaults: the caller decides what 'no profile' means."""
    try:
        return load(path)
    except ProjectError:
        return None


def main(argv):
    path = argv[argv.index("--check") + 1] if "--check" in argv and len(argv) > argv.index("--check") + 1 else None
    try:
        P = load(path)
    except ProjectError as e:
        for p in e.problems:
            print("ERROR", p)
        print(f"RESULT: FAIL ({len(e.problems)} problems)")
        return 1
    print(f"{P.id} ({P.title}) {P.github}@{P.default_branch}: {len(P.lanes)} lanes, {len(P.workloads)} workloads, "
          f"{len(P.dynamic_edges)} dynamic edges, fork={'yes' if P.fork else 'no'}, unreviewed declared entries {len(P.unreviewed())}")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
