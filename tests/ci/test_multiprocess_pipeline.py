# SPDX-License-Identifier: Apache-2.0
"""Tests for the steps of the k3-multiprocess pipeline.

Run without loading the torch-dependent tests/conftest.py:
    python -m pytest -q --confcutdir=tests/ci tests/ci/test_multiprocess_pipeline.py
"""

# Standard
from typing import Any

# Third Party
import yaml

# First Party
from tests.import_utils import repo_path

PIPELINE_PATH = repo_path(".buildkite", "k3_tests", "multiprocess", "pipeline.yml")


def _collect_steps(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten top-level and grouped Buildkite steps."""
    collected: list[dict[str, Any]] = []
    for item in doc.get("steps", []):
        if isinstance(item, dict) and "steps" in item:
            collected.extend(item["steps"])
        elif isinstance(item, dict):
            collected.append(item)
    return collected


def test_client_wheel_gates_merge_for_vllm_and_sglang() -> None:
    """client_wheel runs once per engine on 1 GPU and fails the build.

    k3-multiprocess-test is a required check, so a failing step blocks the
    merge. vLLM only tolerates exit 42, which client-wheel.sh returns when
    engine_driven alone fails; any other failure, including lmcache_driven,
    fails the build. SGLang tolerates no failure, including one caused by its
    pinned nightly wheel.
    """
    pipeline = yaml.safe_load(PIPELINE_PATH.read_text(encoding="utf-8"))
    steps = [
        s
        for s in _collect_steps(pipeline)
        if "run.sh client_wheel" in str(s.get("command", ""))
    ]
    by_engine = {s["env"]["INFERENCE_ENGINE"]: s for s in steps}
    assert len(steps) == 2
    assert set(by_engine) == {"vllm", "sglang"}

    for step in steps:
        # One job per engine, not a matrix that could fan out (#7030).
        assert "matrix" not in step
        pod_spec = step["plugins"][0]["kubernetes"]["podSpec"]
        limits = pod_spec["containers"][0]["resources"]["limits"]
        assert limits["nvidia.com/gpu"] == "1"

    assert by_engine["vllm"]["soft_fail"] == [{"exit_status": 42}]
    assert "soft_fail" not in by_engine["sglang"]


FAST_GROUP_KEY = "mp-fast"
FAST_WORKLOADS = {
    "client_wheel",
    "lm_eval",
    "cpu_e2e_validation",
    "restart_recovery",
    "cache_stats",
    "lazy_offload",
    "http_api",
}


def _workload(step: dict[str, Any]) -> str:
    """Name the workload a step runs: its run.sh argument or the CPU e2e script."""
    command = str(step.get("command", ""))
    if "run-cpu-e2e-validation.sh" in command:
        return "cpu_e2e_validation"
    return command.split("run.sh ", 1)[1].split()[0]


def _groups(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the top-level group steps of a pipeline document."""
    return [item for item in doc["steps"] if isinstance(item, dict) and "group" in item]


def test_fast_group_holds_the_quick_workloads_on_at_most_one_gpu() -> None:
    """The fast group runs the former smoke workloads, each on 0 or 1 GPU."""
    pipeline = yaml.safe_load(PIPELINE_PATH.read_text(encoding="utf-8"))
    fast = [g for g in _groups(pipeline) if g.get("key") == FAST_GROUP_KEY]
    assert len(fast) == 1

    steps = fast[0]["steps"]
    assert {_workload(s) for s in steps} == FAST_WORKLOADS
    for step in steps:
        pod_spec = step["plugins"][0]["kubernetes"]["podSpec"]
        limits = pod_spec["containers"][0]["resources"]["limits"]
        assert limits.get("nvidia.com/gpu", "0") in {"0", "1"}


def test_heavy_groups_start_only_after_the_fast_group_passes() -> None:
    """Every group that runs on the same builds as the fast group depends on it.

    A hard failure in the fast group then leaves the heavy jobs unrun, while a
    soft-failed or retried-then-passed fast job still lets them start.
    """
    pipeline = yaml.safe_load(PIPELINE_PATH.read_text(encoding="utf-8"))
    groups = _groups(pipeline)
    fast = next(g for g in groups if g.get("key") == FAST_GROUP_KEY)

    same_builds = [g for g in groups if g is not fast and g.get("if") == fast.get("if")]
    assert same_builds
    for group in same_builds:
        assert group.get("depends_on") == FAST_GROUP_KEY, group["group"]
        assert not group.get("allow_dependency_failure", False), group["group"]
        assert not {_workload(s) for s in group["steps"]} & FAST_WORKLOADS
