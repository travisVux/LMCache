# SPDX-License-Identifier: Apache-2.0
"""Contract test for the maintainer gate in the k3-unit-tests Steps editor.

The upload step runs the pull request's own scripts and pipeline.yml on a GPU
agent, so a fork PR must wait for a maintainer before it.

Run without loading the torch-dependent tests/conftest.py:
    python -m pytest -q --confcutdir=tests/ci tests/ci/test_unit_fork_gate.py
"""

# Standard
from pathlib import Path

# Third Party
import yaml

STEPS_FILE = (
    Path(__file__).resolve().parents[2]
    / ".buildkite"
    / "k3_tests"
    / "unit"
    / "buildkite-pipeline.yml"
)


def test_fork_prs_wait_for_a_maintainer_before_the_upload_step() -> None:
    """A fork-only block step comes first and keeps the required check pending."""
    steps = yaml.safe_load(STEPS_FILE.read_text(encoding="utf-8"))["steps"]
    gate, upload = steps[0], steps[1]

    assert "block" in gate
    assert gate["if"] == "build.pull_request.repository.fork == true"
    # The default, "passed", would turn buildkite/k3-unit-tests green before
    # any test ran.
    assert gate["blocked_state"] == "running"
    assert "upload-pipeline.sh" in upload["command"]
    assert len(steps) == 2
