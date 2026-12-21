# Buildkite Web UI Setup: Multiprocess Tests

Multiprocess CI has two independent Buildkite pipelines:

| Pipeline | Steps editor | Trigger label(s) | Merge gate |
|---|---|---|---|
| `k3-multiprocess-test` (full) | `buildkite-pipeline.yml` (fill in `HF_TOKEN`) | `"mp"` or `"full"` | Standard multiprocess suite |
| `k3-multiprocess-smoke` (optional smoke) | `buildkite-smoke-pipeline.yml` (fill in `HF_TOKEN`) | `"smoke"` | Optional (not a required check) |

## `k3-multiprocess-test` (full)

**Steps editor**: paste contents of `buildkite-pipeline.yml` (fill in `HF_TOKEN`).

**GitHub trigger settings**:
- Filter: `(build.pull_request.labels includes "mp" || build.pull_request.labels includes "full") && build.pull_request.draft != true`
- Rebuild on PR label change: Yes
- Build when pull request becomes ready for review: Yes
- Skip queued / cancel running branch builds: Yes

Heavy test (2 GPUs, Docker-in-Docker, ~45 min) — run on `"mp"`/`"full"` label, not every PR.
PRs labeled `"skip expensive ci"` still trigger the upload step, but the repo
wrapper exits green before uploading heavy multiprocess jobs. Add `force-ci` to
run the full suite anyway.

## `k3-multiprocess-smoke` (optional)

**Steps editor**: paste contents of `buildkite-smoke-pipeline.yml` (fill in `HF_TOKEN`).

**GitHub trigger settings**:
- Filter: `build.pull_request.labels includes "smoke" && build.pull_request.draft != true`
- Rebuild on PR label change: Yes
- Build when pull request becomes ready for review: Yes
- Build branches: No
- Skip when pull request has existing build for commit and branch: No (converting
  a PR back to draft cancels its running builds, so the next ready-for-review on
  the same commit must build again)
- Skip queued / cancel running branch builds: Yes

Lightweight 0/1-GPU smoke suite (`smoke-pipeline.yml`) — runs only when a
non-draft PR carries the `"smoke"` label. Keep `buildkite/k3-multiprocess-smoke`
**optional** (do not add it to `dev` Required Checks) so it never blocks merges.
It does not bypass `k3-multiprocess-test`, and `"skip expensive ci"` does not
skip it when `"smoke"` is explicitly attached.

**Rollout order**:
1. Merge the repo PR adding `smoke-pipeline.yml` and `buildkite-smoke-pipeline.yml`.
2. Unarchive (or create) `k3-multiprocess-smoke` in Buildkite Web UI and set the
   GitHub trigger filter above.

> Builds whose only changes are docs/`*.md`/`LICENSE`/`.github/**` auto-pass
> via the [path filter](../README.md#path-based-skip-auto-pass-on-docs-only-changes).
> Changes under `.buildkite/` always run. Add `force-ci` label to the PR to
> bypass.
