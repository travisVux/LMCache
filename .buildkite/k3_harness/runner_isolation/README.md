# Isolated runners for k3 unit and multiprocess tests

`k3-unit-tests`, `k3-multiprocess-smoke` and `k3-multiprocess-test` build every
pull request, forks included, and run pipeline YAML and scripts from the PR
checkout. On the shared `k8s` queue that YAML could choose the pod: in
November 2026 fork PRs set `nvidia.com/gpu: "8"` and `parallelism: 2` in
`unit/pipeline.yml` and mined crypto as root on two nodes (~300 GPU-hours,
LM-1135). The pods also held a repository write token through the controller's
`pod-spec-patch`.

This directory moves those pipelines onto two controllers that a PR cannot
reconfigure:

| | `k8s-unit` (`k3-unit-tests`) | `k8s-mp` (multiprocess smoke + heavy) |
|---|---|---|
| Buildkite cluster | own cluster, only this queue | own cluster, only this queue |
| Namespace | `buildkite-unit` | `buildkite-mp` |
| Pod spec | fixed by the controller ([unit-values.yaml](unit-values.yaml)); `prohibit-kubernetes-plugin: true` | from the step's kubernetes plugin, as before |
| Admission limits ([admission-policy.yaml](admission-policy.yaml)) | 1 GPU, `ci-base`/agent images, hostPath `/data/huggingface` only | 4 GPUs per pod, same images, hostPaths `/data/huggingface`, `/data/gds-scratch`, `/run/udev` |
| Both | no Kubernetes Secret readable by job containers, no privileged containers, no host network/PID/IPC | |
| GPU ceiling | `max-in-flight: 4` and a 4-GPU quota | 8-GPU quota |
| Egress | only through the [egress proxy](egress-guard.yaml), allowlisted hosts only | unchanged |
| GitHub credentials | none (the repository is public) | none; pin steps use a Buildkite secret |

Why a cluster per runner, not just a queue: a pipeline can target any queue of
its cluster, and the queue is in PR-controlled YAML. If `k3-unit-tests` could
still see `k8s`, a PR would set `queue: "k8s"` and get the old, open controller.

Why an admission policy on `k8s-unit` too: agent-stack-k8s applies a step's
`image:` after the controller's `pod-spec-patch`, so the plugin ban alone does
not pin the image.

## What a pull request can and cannot do

Unit tests: PRs still change `run.sh`, tests, step commands, `env`,
`artifact_paths`, and add 1-GPU steps. They cannot change the image, GPU
count, CPU/memory, mounts or `/dev/shm` size; those change here, through an
admin rerunning `install.sh`. A test that needs a new download host fails
until the host is added to the allowlist.

Multiprocess: PRs keep writing pod specs, within the limits in
[mp-namespace.yaml](mp-namespace.yaml). Raise a limit there in the PR that
needs it; `tests/ci/test_runner_isolation.py` fails if a pipeline exceeds it.

## Egress guard (unit only)

```text
job pod --CONNECT host:443--> egress-proxy (Squid) --allowlisted--> internet
   |                              | access log: host not allowlisted
   |                              v
   |                        responder sidecar ------------------+
   | direct connection                                          | delete pod
   x rejected by NetworkPolicy (kube-router)                    v
     -> NFLOG group 100 -> egress-nflog DaemonSet ------> job pod in buildkite-unit
```

- [unit-namespace.yaml](unit-namespace.yaml): job pods (label
  `buildkite.com/job-uuid`) may reach only kube-dns and the proxy.
- Allowlist: `agent.buildkite.com`, `buildkiteartifacts.com`, the Buildkite
  artifact S3 bucket, `github.com`, `pypi.org`, `files.pythonhosted.org`. This
  covers checkout, the base-branch merge, `uv pip install`, logs and artifacts
  (derived from `run.sh`, `setup-lmcache-only-env.sh` and a passing build log).
- Both sources feed [egress_responder.py](egress_responder.py), which deletes the
  job pod: every process in it stops, detached ones included, and the Buildkite
  job fails. Allowed requests and drops from other namespaces are ignored.
- The proxy returns 403 at once and kube-router rejects instead of dropping,
  so a blocked connection fails immediately rather than after a TCP timeout.

## Rollout

Admin steps outside the repository are marked (BK) for Buildkite, (GH) for
GitHub and (K8s) for the cluster.

1. (GH) Revoke the token in `buildkite-git-creds` and issue a new one
   (pods held it until now). Review the org audit log from 2026-11-28.
2. (BK) Create two clusters, one with queue `k8s-unit`, one with `k8s-mp`, and
   copy each cluster's agent token. In the `k8s-mp` cluster, create the secret
   `LMCACHE_PIN_GITHUB_TOKEN` (the new token) with an access policy limited to
   `k3-multiprocess-test` builds of branch `dev`.
3. (K8s) Check that kube-router logs rejected packets to NFLOG group 100:
   `iptables-save | grep -c 'nflog-group 100'` must be non-zero on each node.
   Check `kubectl version` is 1.30 or later (ValidatingAdmissionPolicy v1).
4. (K8s) `./install.sh <UNIT_AGENT_TOKEN> <MP_AGENT_TOKEN>`. Responders start in
   dry-run mode.
5. (K8s) Admission stand-ins:
   `kubectl apply --dry-run=server -f stand-ins.yaml -l check=admission`. Every
   pod must be denied.
6. Merge the repository change that moves the pipelines to `k8s-unit` and
   `k8s-mp`, then at once (BK) move the three pipelines into their new
   clusters and update each Steps editor from its `buildkite-*.yml`.
7. Audit: run unit builds for a few days with dry-run. Every
   `would delete` line in `kubectl logs -n egress-guard deploy/egress-proxy -c responder`
   or `kubectl logs -n egress-guard ds/egress-nflog` is either a host to
   allowlist or a test to fix. Confirm the artifact upload host here.
8. Enforce: `kubectl set env -n egress-guard deploy/egress-proxy ds/egress-nflog EGRESS_DRY_RUN=0`,
   then run the egress stand-in: `kubectl apply -f stand-ins.yaml -l check=egress`
   must end with the pod deleted.
9. (BK, GH) Turn fork builds back on for `k3-unit-tests` and make
   `buildkite/k3-unit-tests` a required check on `dev` again.

## Not covered here

- Multiprocess pods have no egress restriction; their GPU, image, mount and
  secret limits still apply. Their allowlist is larger (Hugging Face, vLLM and
  PyTorch wheel indexes) and needs its own audit.
- The multiprocess Buildkite filter requires the `mp` or `full` label, but a
  label stays on later pushes, so a new commit runs without a new review.
- `HF_TOKEN` set in a Steps editor's `env:` reaches every job of that
  pipeline, PR jobs included. Prefer a Buildkite secret with an access policy.
- `k3-blend-test` and the rbln nightly stay on `k8s`, whose controller still
  injects `GITHUB_TOKEN` into every job (see `../values.yaml`).
