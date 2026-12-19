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
