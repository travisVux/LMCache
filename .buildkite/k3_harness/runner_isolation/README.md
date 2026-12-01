# Isolated runners for k3 unit and multiprocess tests

`k3-unit-tests`, `k3-multiprocess-smoke` and `k3-multiprocess-test` build every
pull request, forks included, and run pipeline YAML and scripts from the PR
checkout. On the shared `k8s` queue that YAML could choose the pod: in
November 2026 fork PRs set `nvidia.com/gpu: "8"` and `parallelism: 2` in
`unit/pipeline.yml` and mined crypto as root on two nodes (~300 GPU-hours,
LM-1135). The same YAML could also mount the `buildkite-git-creds` Secret, a
repository write token, as the pin steps did.

This directory takes the pod, the GPU count and, for unit tests, the network
out of the pull request's hands:

| | `k8s-unit` (`k3-unit-tests`) | `k8s-mp` (multiprocess smoke + heavy) | `k8s` (blend, correctness, rbln pin) |
|---|---|---|---|
| Buildkite cluster | own cluster, only this queue | existing cluster | existing cluster |
| Namespace | `buildkite-unit` | `buildkite-mp` | `buildkite` |
| Pod spec | fixed by the controller ([unit-values.yaml](unit-values.yaml)); `prohibit-kubernetes-plugin: true` | step's kubernetes plugin | step's kubernetes plugin |
| Max GPUs per pod | 1 | 8 | 2 |
| hostPaths | `/data/huggingface` (read-only) | `/data/huggingface`, `/data/gds-scratch`, `/run/udev` | `/data/huggingface` |
| GPU quota | 4 (and `max-in-flight: 4`) | 8 | none |
| Egress | only through the [egress proxy](egress-guard.yaml) | open | open |

On all three, the [admission policy](admission-policy.yaml) also allows only
the `ci-base` and Buildkite agent images, no Kubernetes Secrets in job
containers, no privileged containers and no host network/PID/IPC. No controller
has GitHub credentials: the repository is public, and the pin steps read
`LMCACHE_PIN_GITHUB_TOKEN` from a Buildkite secret.

Why a cluster of its own for the unit tests: a pipeline can target any queue of
its cluster, and the queue is in PR-controlled YAML. `k3-unit-tests` runs on
every fork PR without a label, so it must not see `k8s` or `k8s-mp`. The
multiprocess pipelines stay in the existing cluster; a labelled multiprocess PR
that writes `queue: "k8s"` lands on a controller with the same policy and a
lower GPU cap.

Why the admission policy on `k8s-unit` too: agent-stack-k8s applies a step's
`image:` after the controller's `pod-spec-patch`, so the plugin ban alone does
not pin the image.

## What a pull request can and cannot do

Unit tests: PRs still change `run.sh`, tests, step commands, `env`,
`artifact_paths`, and add 1-GPU steps. They cannot change the image, GPU
count, CPU/memory, mounts or `/dev/shm` size; those change here, through an
admin rerunning `install.sh`. A test that needs a new download host fails
until the host is added to the allowlist.

Multiprocess and `k8s` pipelines: PRs keep writing pod specs, within the
limits in [mp-namespace.yaml](mp-namespace.yaml) and
[k8s-namespace.yaml](k8s-namespace.yaml). Raise a limit there in the PR that
needs it; `tests/ci/test_runner_isolation.py` fails if a pipeline exceeds it.

## Egress guard (unit only)

```text
job pod --CONNECT host:443--> egress-proxy (Squid) --allowlisted--> internet
   |                              | access log: host not allowlisted
   |                              v
   |                        responder sidecar ------------------+
   | direct connection                                          | delete pod,
   x rejected by NetworkPolicy (kube-router)                    | log ERROR
     -> NFLOG group 100 -> egress-nflog DaemonSet ------> job pod in buildkite-unit
```

- [unit-namespace.yaml](unit-namespace.yaml): job pods (label
  `buildkite.com/job-uuid`) may reach only kube-dns and the proxy.
- Allowlist: PyPI (`pypi.org`, `files.pythonhosted.org`) and GitHub
  (`github.com`) for the job, plus what the Buildkite agent container in the
  same pod needs to receive the job, stream its log and upload artifacts
  (`agent.buildkite.com`, `buildkiteartifacts.com`, the artifact S3 bucket).
  A NetworkPolicy applies to the whole pod, so the agent cannot be exempted.
- Both sources feed [egress_responder.py](egress_responder.py), which deletes
  the job pod and logs an ERROR naming the pod, the destination and the build
  URL. Every process in the pod stops, detached ones included, and the
  Buildkite job fails. In dry-run mode the line is a WARNING and nothing is
  deleted. Allowed requests and drops from other namespaces are ignored.
- The proxy returns 403 at once and kube-router rejects instead of dropping,
  so a blocked connection fails immediately rather than after a TCP timeout.

## Rollout

Admin steps outside the repository are marked (BK) for Buildkite, (GH) for
GitHub and (K8s) for the cluster.

1. (GH) Revoke the token in `buildkite-git-creds` and issue a new one: PR
   pipeline YAML could read it until now. Review the org audit log from
   2026-11-28.
2. (BK) Create a cluster holding only queue `k8s-unit` and copy its agent
   token. In the existing cluster, add queue `k8s-mp` and create the secret
   `LMCACHE_PIN_GITHUB_TOKEN` (the new token) with an access policy limited to
   branch `dev` of `k3-multiprocess-test` and `rbln-mp-nightly`. Check that
   `k3-blend-test` has its `BLEND_TM_PAT` Buildkite secret: the `GITHUB_TOKEN`
   fallback in `setup-blend-env.sh` is no longer available.
3. (K8s) Check that kube-router logs rejected packets to NFLOG group 100:
   `iptables-save | grep -c 'nflog-group 100'` must be non-zero on each node.
   Check `kubectl version` is 1.30 or later (ValidatingAdmissionPolicy v1).
4. (K8s) `./install.sh <UNIT_AGENT_TOKEN> <MP_AGENT_TOKEN>`. It also removes the
   existing `k8s` controller's checkout credentials and `pod-spec-patch`
   before binding its namespace. Responders start in dry-run mode.
5. (K8s) Admission stand-ins:
   `kubectl apply --dry-run=server -f stand-ins.yaml -l check=admission`. Every
   pod must be denied. Then delete the old Secret:
   `kubectl delete secret -n buildkite buildkite-git-creds`.
6. Merge the repository change that moves the pipelines to `k8s-unit` and
   `k8s-mp`, then at once (BK) move `k3-unit-tests` into the new cluster and
   update the Steps editors of `k3-unit-tests`, both multiprocess pipelines and
   `rbln-mp-nightly` from their `buildkite-*.yml`.
7. Audit: run unit builds for a few days with dry-run. Every
   `would delete` line in `kubectl logs -n egress-guard deploy/egress-proxy -c responder`
   or `kubectl logs -n egress-guard ds/egress-nflog` is either a host to
   allowlist or a test to fix. Confirm the artifact upload host here.
8. Enforce: `kubectl set env -n egress-guard deploy/egress-proxy ds/egress-nflog EGRESS_DRY_RUN=0`,
   then run the egress stand-in: `kubectl apply -f stand-ins.yaml -l check=egress`
   must end with the pod deleted and an ERROR line in the responder log.
9. (BK, GH) Turn fork builds back on for `k3-unit-tests` and make
   `buildkite/k3-unit-tests` a required check on `dev` again.

## Not covered here

- Multiprocess and `k8s` pods have no egress restriction; their GPU, image,
  mount and Secret limits still apply. Their allowlist is larger (Hugging Face,
  vLLM and PyTorch wheel indexes) and needs its own audit.
- The multiprocess Buildkite filter requires the `mp` or `full` label, but a
  label stays on later pushes, so a new commit runs without a new review.
- `HF_TOKEN` set in a Steps editor's `env:` reaches every job of that
  pipeline, PR jobs included. Prefer a Buildkite secret with an access policy.
- The XPU pipelines run on their own clusters and still mount
  `buildkite-git-creds` from pipeline YAML.
