---
name: release-note-formalizer
description: Turn a raw, auto-generated changelog (e.g. GitHub's "What's Changed" / Generate Release Notes output, a flat list of merged PRs, or a git shortlog) into polished, organized release notes grouped by theme.
---

# Release Note Formalizer

Turn raw auto-generated changelogs into clean, theme-grouped release notes that a human can skim in thirty seconds.

## Evidence & Zero-Hallucination Contract (Fail-Closed)

- **No invented details:** Never invent CLI flags, default values, timeouts, wheel tags, Docker tags, or cache-key impacts in `Highlights` or bullets unless directly observed in the input or verified against git/GitHub.
- **Unverified claims:** If an important detail cannot be directly verified, omit it or mark it explicitly as `[NEEDS VERIFICATION]` so the human reviewer catches it before publication.
- **Zero-drop PR accounting:** Every input PR must appear in exactly one section (or be intentionally merged with a multi-part series). Never silently drop PRs or invent PR numbers not present in the input.
- **Zero-drop New Contributors:** Carry through every `@handle` in `## New Contributors` (exact union across all RCs `vPrev..vCurr`) and preserve the `**Full Changelog**: <url>` comparison link verbatim.
- **Official release cross-check:** For formal release cuts, pair with `lmcache-release-cut` for Go/No-Go verification.

## Core Workflow

1. **Parse every entry:** Extract the human-readable title, author handle, and PR number/URL.
2. **Infer categories from content:** Order by reader interest: Highlights -> Features -> Domain sections -> Bugfixes -> Refactoring -> CLI/Tooling -> Performance -> Tests -> CI/Build -> Docs.
3. **Surface a Highlights section** (3-6 bullets) when a major theme dominates.
4. **Clean titles:** Strip redundant leading tags (`[CI]`, `[Bugfix]`, etc.) once categorized; wrap code tokens, flags, and file names in backticks; link PRs as `([#NNNN](url))`.
5. **Preserve tail metadata:** Exact `## New Contributors` handles and `**Full Changelog**: <url>` unchanged.
6. **Emit a Verification Receipt** (separate from the public release body, e.g. in `GITHUB_STEP_SUMMARY`) reporting `input_pr_count`, `output_pr_count`, `dropped_prs`, `hallucinated_prs`, `contributors_match`, and `changelog_match`.
