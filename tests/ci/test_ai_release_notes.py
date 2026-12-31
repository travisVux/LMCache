# SPDX-License-Identifier: Apache-2.0
"""Unit and security-contract tests for optional AI release notes formalizer."""

# Future
from __future__ import annotations

# Standard
from pathlib import Path
from types import ModuleType
from unittest import mock
import importlib.util
import sys

# Third Party
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / ".github" / "scripts" / "ai_release_notes.py"
PROMOTE_WORKFLOW_PATH = (
    REPO_ROOT / ".github" / "workflows" / "promote_stable_release.yml"
)
SKILLS_DIR = REPO_ROOT / ".claude" / "skills"


def _load_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ai_release_notes", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {SCRIPT_PATH}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ai_release_notes"] = mod
    spec.loader.exec_module(mod)
    return mod


ai = _load_module()

SAMPLE_RAW_NOTES = """## What's Changed
* [Feat] Add async storage backend by @alice in https://github.com/LMCache/LMCache/pull/7001
* [Bugfix] Fix worker timeout handling by @bob in https://github.com/LMCache/LMCache/pull/7002

## New Contributors
* @alice made their first contribution in https://github.com/LMCache/LMCache/pull/7001

**Full Changelog**: https://github.com/LMCache/LMCache/compare/v0.5.9...v0.5.10
"""

SAMPLE_GOOD_AI_NOTES = """# LMCache v0.5.10 Release Notes

## Features
- Add async storage backend ([#7001](https://github.com/LMCache/LMCache/pull/7001))

## Bugfixes
- Fix worker timeout handling ([#7002](https://github.com/LMCache/LMCache/pull/7002))

## New Contributors
@alice — thank you!

**Full Changelog**: https://github.com/LMCache/LMCache/compare/v0.5.9...v0.5.10
"""


def test_verifier_passes_clean_formalized_notes() -> None:
    receipt = ai.verify_formalized_notes(SAMPLE_RAW_NOTES, SAMPLE_GOOD_AI_NOTES)
    assert receipt.passed is True
    assert receipt.input_pr_count == 2
    assert receipt.output_pr_count == 2
    assert receipt.dropped_prs == ()
    assert receipt.hallucinated_prs == ()
    assert receipt.dropped_contributors == ()
    assert receipt.changelog_match is True
    assert receipt.unsafe_html_detected is False


def test_verifier_rejects_dropped_pr_hallucinated_pr_and_dropped_contributor() -> None:
    bad_notes = """# LMCache v0.5.10 Release Notes
- Add async storage backend ([#7001](https://github.com/LMCache/LMCache/pull/7001))
- Invented change ([#9999](https://github.com/LMCache/LMCache/pull/9999))

## New Contributors
None

**Full Changelog**: https://github.com/LMCache/LMCache/compare/v0.5.9...v0.5.10
"""
    receipt = ai.verify_formalized_notes(SAMPLE_RAW_NOTES, bad_notes)
    assert receipt.passed is False
    assert receipt.dropped_prs == ("7002",)
    assert receipt.hallucinated_prs == ("9999",)
    assert receipt.dropped_contributors == ("alice",)


def test_verifier_rejects_markers_changelog_phishing_and_code_fence() -> None:
    bad_notes = (
        SAMPLE_GOOD_AI_NOTES.replace(
            "v0.5.9...v0.5.10",
            "v0.5.8...v0.5.10",
        )
        + "\n[NEEDS VERIFICATION] [Fix](https://evil.invalid/pwn) <img src=x>\n"
    )
    receipt = ai.verify_formalized_notes(SAMPLE_RAW_NOTES, bad_notes)
    assert receipt.passed is False
    assert receipt.changelog_match is False
    assert receipt.unsafe_html_detected is True
    assert "https://evil.invalid/pwn" in receipt.unauthorized_urls
    assert len(receipt.unresolved_markers) == 1

    fenced = f"```markdown\n{SAMPLE_GOOD_AI_NOTES}\n```"
    fenced_receipt = ai.verify_formalized_notes(SAMPLE_RAW_NOTES, fenced)
    assert fenced_receipt.passed is False
    assert fenced_receipt.wrapped_in_code_fence is True


def test_empty_env_vars_default_safely_without_crashing(tmp_path: Path) -> None:
    raw_file = tmp_path / "raw_notes.md"
    out_file = tmp_path / "final_notes.md"
    raw_file.write_text(SAMPLE_RAW_NOTES, encoding="utf-8")

    with (
        mock.patch.dict(
            "os.environ",
            {
                "LLM_PROVIDER": "",
                "OPENAI_BASE_URL": "",
                "LLM_MODEL": "",
                "ANTHROPIC_API_KEY": "fake-key",
            },
            clear=True,
        ),
        mock.patch.object(ai, "call_anthropic", return_value=SAMPLE_GOOD_AI_NOTES),
    ):
        used = ai.formalize_release_notes(
            raw_notes_path=raw_file,
            output_path=out_file,
            skills_dir=SKILLS_DIR,
            stable_tag="v0.5.10",
            rc_tag="v0.5.10rc1",
        )
    assert used is True


def test_formalize_falls_back_cleanly_when_api_key_missing_or_hallucinating(
    tmp_path: Path,
) -> None:
    raw_file = tmp_path / "raw_notes.md"
    out_file = tmp_path / "final_notes.md"
    raw_file.write_text(SAMPLE_RAW_NOTES, encoding="utf-8")

    # 1. Missing API key -> fallback to raw notes, ai_used=False.
    with mock.patch.dict("os.environ", {}, clear=True):
        used = ai.formalize_release_notes(
            raw_notes_path=raw_file,
            output_path=out_file,
            skills_dir=SKILLS_DIR,
            stable_tag="v0.5.10",
            rc_tag="v0.5.10rc1",
        )
    assert used is False
    assert out_file.read_text(encoding="utf-8") == SAMPLE_RAW_NOTES

    # 2. Hallucinating LLM output -> verifier rejects -> fallback to raw notes.
    with (
        mock.patch.dict(
            "os.environ",
            {"ANTHROPIC_API_KEY": "fake-key", "LLM_PROVIDER": "anthropic"},
            clear=True,
        ),
        mock.patch.object(ai, "call_anthropic", return_value="Invented #9999"),
    ):
        used_bad = ai.formalize_release_notes(
            raw_notes_path=raw_file,
            output_path=out_file,
            skills_dir=SKILLS_DIR,
            stable_tag="v0.5.10",
            rc_tag="v0.5.10rc1",
        )
    assert used_bad is False
    assert out_file.read_text(encoding="utf-8") == SAMPLE_RAW_NOTES

    # 3. Clean LLM output -> verifier passes -> ai_used=True.
    with (
        mock.patch.dict(
            "os.environ",
            {"OPENAI_API_KEY": "fake-key", "LLM_PROVIDER": "openai"},
            clear=True,
        ),
        mock.patch.object(ai, "call_openai", return_value=SAMPLE_GOOD_AI_NOTES),
    ):
        used_ok = ai.formalize_release_notes(
            raw_notes_path=raw_file,
            output_path=out_file,
            skills_dir=SKILLS_DIR,
            stable_tag="v0.5.10",
            rc_tag="v0.5.10rc1",
        )
    assert used_ok is True
    assert "# LMCache v0.5.10 Release Notes" in out_file.read_text(encoding="utf-8")


def test_ai_job_security_isolation_and_skills_present() -> None:
    assert (SKILLS_DIR / "release-note-formalizer" / "SKILL.md").is_file()
    assert (SKILLS_DIR / "lmcache-release-cut" / "SKILL.md").is_file()
    promote_wf = yaml.safe_load(PROMOTE_WORKFLOW_PATH.read_text(encoding="utf-8"))
    ai_job = promote_wf["jobs"]["ai-prepare-notes"]
    assert ai_job["permissions"] == {"contents": "read"}
    assert ai_job["environment"] == "release-ai-notes"
    assert "RELEASE_AUTOMATION_TOKEN" not in yaml.safe_dump(ai_job)
    assert promote_wf[True]["workflow_dispatch"]["inputs"]["use_ai_notes"][
        "default"
    ] is (False)
