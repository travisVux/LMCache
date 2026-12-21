# SPDX-License-Identifier: Apache-2.0
"""CPU-only tests for the optional k3 multiprocess smoke pipeline.

Run without loading the torch-dependent tests/conftest.py:
    python -m pytest -q --confcutdir=tests/ci \
        tests/ci/test_multiprocess_smoke_pipeline.py
"""

# Future
from __future__ import annotations

# Standard
from pathlib import Path
from typing import Any
import os
import subprocess

# Third Party
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
MP_DIR = REPO_ROOT / ".buildkite/k3_tests/multiprocess"
SMOKE_PIPELINE = MP_DIR / "smoke-pipeline.yml"
SMOKE_UPLOAD_PIPELINE = MP_DIR / "buildkite-smoke-pipeline.yml"
BK_WEB_SETUP = MP_DIR / "BK_WEB_SETUP.md"
HELPERS = REPO_ROOT / ".buildkite/k3_tests/common_scripts/helpers.sh"
PATH_FILTER = REPO_ROOT / ".buildkite/k3_tests/common_scripts/path-filter.sh"
UPLOAD_PIPELINE = REPO_ROOT / ".buildkite/k3_tests/common_scripts/upload-pipeline.sh"
SMOKE_PIPELINE_REL = ".buildkite/k3_tests/multiprocess/smoke-pipeline.yml"


def _clean_env(**overrides: str) -> dict[str, str]:
    """Strip inherited Buildkite/weekly-build flags so host env cannot skew tests."""
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("BUILDKITE_", "CI_WEEKLY_"))
    }
    env.update(overrides)
    return env


def _iter_leaf_steps(pipeline_doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten top-level and grouped steps from a Buildkite pipeline document."""
    leaf_steps: list[dict[str, Any]] = []
    for entry in pipeline_doc.get("steps", []):
        if isinstance(entry, dict) and "steps" in entry:
            leaf_steps.extend(entry["steps"])
        elif isinstance(entry, dict):
            leaf_steps.append(entry)
    return leaf_steps


def _step_gpu_limit(step: dict[str, Any]) -> int:
    """Return the requested nvidia.com/gpu limit for a Buildkite K8s step."""
    for plugin in step.get("plugins", []):
        if not isinstance(plugin, dict) or "kubernetes" not in plugin:
            continue
        pod_spec = plugin["kubernetes"].get("podSpec", {})
        for container in pod_spec.get("containers", []):
            limits = container.get("resources", {}).get("limits", {})
            if "nvidia.com/gpu" in limits:
                return int(limits["nvidia.com/gpu"])
    return 0


def _run_should_skip(
    changed_files: list[str],
    *,
    labels: str = "",
) -> subprocess.CompletedProcess[str]:
    """Execute should_skip_ci for smoke-pipeline.yml with mocked changed files."""
    files_payload = "\n".join(changed_files)
    script = f"""
set -uo pipefail
source {HELPERS.as_posix()!r}
source {PATH_FILTER.as_posix()!r}
_path_filter_get_changed_files() {{
    printf '%s\\n' {files_payload!r}
}}
should_skip_ci {SMOKE_PIPELINE_REL!r}
"""
    env = _clean_env(
        BUILDKITE_PULL_REQUEST="1234",
        BUILDKITE_BRANCH="feature/smoke-test",
        BUILDKITE_PULL_REQUEST_LABELS=labels,
        BUILDKITE_SOURCE="webhook",
        BUILDKITE_BUILD_CHECKOUT_PATH=REPO_ROOT.as_posix(),
    )
    return subprocess.run(
        ["bash", "-c", script],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )


def test_buildkite_smoke_bootstrap_uploads_smoke_pipeline() -> None:
    """The Buildkite Steps editor file uploads smoke-pipeline.yml via wrapper."""
    doc = yaml.safe_load(SMOKE_UPLOAD_PIPELINE.read_text(encoding="utf-8"))
    steps = _iter_leaf_steps(doc)
    assert len(steps) == 1
    cmd = steps[0]["command"]
    assert "upload-pipeline.sh" in cmd
    assert SMOKE_PIPELINE_REL in cmd


def test_smoke_pipeline_only_uses_zero_or_one_gpu() -> None:
    """Every smoke step must stay within the lightweight 0/1-GPU budget."""
    doc = yaml.safe_load(SMOKE_PIPELINE.read_text(encoding="utf-8"))
    steps = _iter_leaf_steps(doc)
    assert len(steps) == 8

    gpu_counts = [_step_gpu_limit(step) for step in steps]
    assert all(count <= 1 for count in gpu_counts)
    assert gpu_counts.count(1) == 7
    assert gpu_counts.count(0) == 1

    for step in steps:
        setup_script = step.get("env", {}).get("BK_SETUP_ENV_SCRIPT")
        if setup_script:
            assert (REPO_ROOT / setup_script).is_file(), setup_script
    assert (REPO_ROOT / ".github/scripts/run-cpu-e2e-validation.sh").is_file()


def test_bk_web_setup_documents_optional_smoke_label_trigger() -> None:
    """Web UI setup docs specify the non-draft smoke-label filter and optionality."""
    text = BK_WEB_SETUP.read_text(encoding="utf-8")
    assert (
        'build.pull_request.labels includes "smoke" && build.pull_request.draft != true'
    ) in text
    assert "k3-multiprocess-smoke" in text
    assert "buildkite-smoke-pipeline.yml" in text


def test_upload_pipeline_runs_smoke_even_with_skip_expensive_ci(
    tmp_path: Path,
) -> None:
    """Explicit smoke runs upload even when skip expensive ci is also present."""
    log_file = tmp_path / "buildkite-agent.log"
    stub = tmp_path / "buildkite-agent"
    stub.write_text(
        f"#!/usr/bin/env bash\nprintf '%s\\n' \"$*\" >> {log_file.as_posix()!r}\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)

    env = _clean_env(
        PATH=f"{tmp_path.as_posix()}:{os.environ.get('PATH', '')}",
        BUILDKITE_PULL_REQUEST="1234",
        BUILDKITE_BRANCH="feature/smoke-test",
        BUILDKITE_PULL_REQUEST_LABELS="smoke,skip expensive ci",
        BUILDKITE_SOURCE="schedule",
        LMCACHE_PR_BASE_MERGE="never",
    )

    smoke_res = subprocess.run(
        ["bash", UPLOAD_PIPELINE.as_posix(), SMOKE_PIPELINE_REL],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )
    assert smoke_res.returncode == 0, smoke_res.stderr
    assert (
        f"pipeline upload {SMOKE_PIPELINE_REL}"
        in log_file.read_text(encoding="utf-8").splitlines()
    )

    log_file.write_text("", encoding="utf-8")
    heavy_rel = ".buildkite/k3_tests/multiprocess/pipeline.yml"
    heavy_res = subprocess.run(
        ["bash", UPLOAD_PIPELINE.as_posix(), heavy_rel],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )
    assert heavy_res.returncode == 0, heavy_res.stderr
    heavy_calls = log_file.read_text(encoding="utf-8").splitlines()
    assert not any(call.startswith("pipeline upload ") for call in heavy_calls)


@pytest.mark.parametrize(
    ("changed_files", "labels", "expect_skip"),
    [
        (["README.md"], "smoke", True),
        (["tests/v1/test_foo.py"], "smoke", True),
        ([".buildkite/k3_tests/unit/pipeline.yml"], "smoke", True),
        (["lmcache/v1/multiprocess/server.py"], "smoke", False),
        ([".buildkite/k3_tests/multiprocess/smoke-pipeline.yml"], "smoke", False),
        (["README.md"], "smoke,force-ci", False),
    ],
)
def test_path_filter_classifies_smoke_pipeline_as_multiprocess(
    changed_files: list[str],
    labels: str,
    expect_skip: bool,
) -> None:
    """path-filter.sh applies multiprocess relevance rules to smoke-pipeline.yml."""
    result = _run_should_skip(changed_files, labels=labels)
    assert (result.returncode == 0) is expect_skip, (
        f"rc={result.returncode}, stderr={result.stderr}"
    )
