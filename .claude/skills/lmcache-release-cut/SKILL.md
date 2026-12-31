---
name: lmcache-release-cut
description: Fail-closed Go/No-Go verification checklist for LMCache release tags (vX.Y.Z / rc).
---

# LMCache Release Gate & Cut

Never re-tag or overwrite an existing release.

## Evidence-Only Release Notes & Comms Gate (Fail-Closed)

**Hard rule:** Never assert any version rationale, CLI flag, default value, wheel platform, Docker image tag, variant release status, or contributor count unless you ran the verification command against `<tag>` in the current session and observed the output. Anything unverified MUST be labeled **`[UNVERIFIED]`** — never guessed.

1. **Scope & Versioning Rationale:** Confirm breaking changes from `git log --oneline <vPrev>..<tag>`.
2. **Breaking Changes, Upgrade Order & Defaults:** Inspect `<tag>` directly for operator flags (`operator/internal/resources/`), removed transports, and client timeouts (`DEFAULT_MQ_TIMEOUT`).
3. **Import Path & Compatibility Shims:** Run `git diff --diff-filter=D --name-only <vPrev>..<tag> -- lmcache/` and inspect `pyproject_client.toml` for kept compatibility shims.
4. **Cache-Key / Compatibility Audit:** Inspect every PR in `<vPrev>..<tag>` touching `lmcache.tag.`, `request_configs`, `IPCCacheServerKey`, or `ObjectKeyIdentity`.
5. **Wheel, Platform & glibc Check:** Query live PyPI JSON (`https://pypi.org/pypi/lmcache/json`, `https://pypi.org/pypi/lmcache-client/json`) for exact wheel tags (`manylinux_2_28`, `macosx_*_arm64`).
6. **Live Variant & Docker Parity:** Check `gh release view <tag>-<variant> --json assets` for hardware variants (`rocm`, `rocm-torch210`, `xpu`, `rbln`, `musa`) and `gh run view <publish_run_id> --json jobs` for `publish.yml`.
7. **Docs Drift Check:** Grep `docs/` at `<tag>` for stale notes.
8. **New Contributors (Zero-Drop Audit):** Take the union of `New Contributors` across all RCs (`rc1..rcN`) and `<vPrev>..<tag>`; verify every discrepancy via `gh pr list -R LMCache/LMCache --author <user> --state merged` before dropping any handle.
9. **Live Release Edit Guardrail:** Before editing or creating a live GitHub Release, verify the authenticated GitHub account, obtain explicit maintainer approval (e.g. via the `release-stable` Environment), and re-read `gh release view <tag>` afterward to confirm live state.
