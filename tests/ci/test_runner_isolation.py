# SPDX-License-Identifier: Apache-2.0
"""Contract tests for the isolated Buildkite runners of k3 unit and multiprocess.

Pipeline YAML comes from the pull request under test, so these checks keep the
repository's pipelines inside the limits the isolated controllers and the
admission policy enforce, and keep the cluster manifests on that contract.

Run without loading the torch-dependent tests/conftest.py:
    python -m pytest -q --confcutdir=tests/ci tests/ci/test_runner_isolation.py
"""

# Standard
from pathlib import Path
from typing import Any, Iterator

# Third Party
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
K3_TESTS = REPO_ROOT / ".buildkite" / "k3_tests"
ISOLATION = REPO_ROOT / ".buildkite" / "k3_harness" / "runner_isolation"

UNIT_QUEUE = "k8s-unit"
MP_QUEUE = "k8s-mp"
UNIT_PIPELINE = K3_TESTS / "unit" / "pipeline.yml"
MP_PIPELINES = [
    K3_TESTS / "multiprocess" / "pipeline.yml",
    K3_TESTS / "multiprocess" / "smoke-pipeline.yml",
]
# Pipelines still on the shared k8s queue; the same admission policy caps them.
K8S_PIPELINES = [
    K3_TESTS / "blend" / "pipeline.yml",
    K3_TESTS / "rbln" / "buildkite-nightly-pipeline.yml",
]
PROXY_ENV = {"HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"}

# The hosts a unit-test job reaches: Buildkite agent API and artifact storage,
# the git checkout and base-branch merge, and PyPI for `uv pip install`.
UNIT_EGRESS_HOSTS = {
    "agent.buildkite.com",
    "buildkiteartifacts.com",
    ".buildkiteartifacts.com.s3.amazonaws.com",
    "github.com",
    "pypi.org",
    "files.pythonhosted.org",
}


def _load_all(path: Path) -> list[dict[str, Any]]:
    return [d for d in yaml.safe_load_all(path.read_text(encoding="utf-8")) if d]


def _find(docs: list[dict[str, Any]], kind: str, name: str) -> dict[str, Any]:
    matches = [d for d in docs if d["kind"] == kind and d["metadata"]["name"] == name]
    assert len(matches) == 1, f"expected one {kind}/{name}"
    return matches[0]


def _command_steps(path: Path) -> list[dict[str, Any]]:
    """Return every command step, flattening groups; skips wait/block steps."""
    steps: list[dict[str, Any]] = []
    for item in yaml.safe_load(path.read_text(encoding="utf-8"))["steps"]:
        if not isinstance(item, dict):
            continue
        for step in item.get("steps", [item]):
            if isinstance(step, dict) and "command" in step:
                steps.append(step)
    return steps


def _kubernetes_pod_specs(step: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        plugin["kubernetes"]["podSpec"]
        for plugin in step.get("plugins", [])
        if isinstance(plugin, dict) and "kubernetes" in plugin
    ]


def _walk(node: Any) -> Iterator[Any]:
    yield node
    if isinstance(node, dict):
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


def _admission_params(namespace_file: str) -> dict[str, Any]:
    data = _find(_load_all(ISOLATION / namespace_file), "ConfigMap", "ci-pod-limits")[
        "data"
    ]
    return {
        "max_gpus": int(data["maxGpusPerPod"]),
        "images": data["allowedImagePrefixes"].split(","),
        "host_paths": set(data["allowedHostPaths"].split(",")),
    }


def _assert_pod_spec_within(pod_spec: dict[str, Any], limits: dict[str, Any]) -> None:
    containers = pod_spec.get("containers", []) + pod_spec.get("initContainers", [])
    gpu_containers = []
    for c in containers:
        resources = c.get("resources", {})
        gpus = [
            int(resources.get(kind, {})["nvidia.com/gpu"])
            for kind in ("limits", "requests")
            if "nvidia.com/gpu" in resources.get(kind, {})
        ]
        if gpus:
            gpu_containers.append(c["name"])
            assert max(gpus) <= limits["max_gpus"], c["name"]
        if "image" in c:
            assert any(c["image"].startswith(p) for p in limits["images"]), c["image"]
    assert len(gpu_containers) <= 1, gpu_containers
    for volume in pod_spec.get("volumes", []):
        assert "secret" not in volume, volume["name"]
        if "hostPath" in volume:
            assert volume["hostPath"]["path"] in limits["host_paths"], volume
    assert not [
        n for n in _walk(pod_spec) if isinstance(n, dict) and "secretKeyRef" in n
    ]


def _unit_values() -> dict[str, Any]:
    return yaml.safe_load((ISOLATION / "unit-values.yaml").read_text(encoding="utf-8"))


def _unit_container(name: str) -> dict[str, Any]:
    patch = _unit_values()["config"]["pod-spec-patch"]
    return next(c for c in patch["containers"] if c["name"] == name)


def test_unit_steps_leave_the_pod_spec_to_the_controller() -> None:
    """Unit steps run on the locked queue and set no plugin or image override."""
    steps = _command_steps(UNIT_PIPELINE)
    assert steps
    for step in steps:
        assert step["agents"] == {"queue": UNIT_QUEUE}
        assert not _kubernetes_pod_specs(step), step["label"]
        assert "image" not in step, step["label"]


@pytest.mark.parametrize(
    ("steps_file", "queue"),
    [
        ("unit/buildkite-pipeline.yml", UNIT_QUEUE),
        ("multiprocess/buildkite-pipeline.yml", MP_QUEUE),
        ("multiprocess/buildkite-smoke-pipeline.yml", MP_QUEUE),
    ],
)
def test_ui_upload_steps_use_the_isolated_queue(steps_file: str, queue: str) -> None:
    """The Steps-editor upload job runs where the uploaded steps run."""
    doc = yaml.safe_load((K3_TESTS / steps_file).read_text(encoding="utf-8"))
    assert doc["agents"] == {"queue": queue}


@pytest.mark.parametrize("pipeline", MP_PIPELINES, ids=lambda p: p.name)
def test_multiprocess_steps_fit_the_admission_limits(pipeline: Path) -> None:
    """Every multiprocess pod spec passes the k8s-mp admission policy."""
    limits = _admission_params("mp-namespace.yaml")
    steps = _command_steps(pipeline)
    assert steps
    for step in steps:
        assert step["agents"] == {"queue": MP_QUEUE}, step["label"]
        for pod_spec in _kubernetes_pod_specs(step):
            _assert_pod_spec_within(pod_spec, limits)


@pytest.mark.parametrize("pipeline", K8S_PIPELINES, ids=lambda p: p.parent.name)
def test_shared_k8s_queue_steps_fit_the_admission_limits(pipeline: Path) -> None:
    """Steps left on the k8s queue pass its admission policy and read no Secret.

    A multiprocess PR can still choose queue k8s, so k8s needs the same caps.
    """
    limits = _admission_params("k8s-namespace.yaml")
    k8s_steps = [
        s for s in _command_steps(pipeline) if s.get("agents") == {"queue": "k8s"}
    ]
    assert k8s_steps
    for step in k8s_steps:
        for pod_spec in _kubernetes_pod_specs(step):
            _assert_pod_spec_within(pod_spec, limits)


def test_unit_controller_fixes_a_one_gpu_pod_without_credentials() -> None:
    """The unit controller rejects plugin overrides and holds no repo token."""
    values = _unit_values()
    config = values["config"]
    assert config["prohibit-kubernetes-plugin"] is True
    assert config["tags"] == [f"queue={UNIT_QUEUE}"]
    assert "default-checkout-params" not in config
    assert "git-credentials-secret" not in config
    _assert_pod_spec_within(
        config["pod-spec-patch"], _admission_params("unit-namespace.yaml")
    )
    worker = _unit_container("container-0")
    assert worker["resources"]["limits"]["nvidia.com/gpu"] == "1"
    hf_mount = next(m for m in worker["volumeMounts"] if m["name"] == "hf-cache")
    assert hf_mount["readOnly"] is True
    assert {"name": "HF_HUB_OFFLINE", "value": "1"} in worker["env"]


@pytest.mark.parametrize("container", ["agent", "checkout", "container-0"])
def test_unit_containers_send_external_traffic_through_the_proxy(
    container: str,
) -> None:
    """Agent, checkout and test containers use the proxy but keep loopback local."""
    env = {e["name"]: e["value"] for e in _unit_container(container)["env"]}
    assert PROXY_ENV <= env.keys()
    for name in ("NO_PROXY", "no_proxy"):
        assert {"localhost", "127.0.0.1", "::1"} <= set(env[name].split(","))


def test_mp_controller_holds_no_repository_credentials() -> None:
    """Multiprocess pods get no GitHub token: PR pipeline YAML can read any env."""
    values = yaml.safe_load((ISOLATION / "mp-values.yaml").read_text(encoding="utf-8"))
    config = values["config"]
    assert config["tags"] == [f"queue={MP_QUEUE}"]
    assert "default-checkout-params" not in config
    assert "git-credentials-secret" not in config
    assert not [n for n in _walk(config) if isinstance(n, dict) and "secretKeyRef" in n]


def test_proxy_allowlist_is_the_unit_test_scope() -> None:
    """The proxy allows exactly the hosts a unit-test job needs."""
    docs = _load_all(ISOLATION / "egress-guard.yaml")
    allowlist = _find(docs, "ConfigMap", "egress-allowlist")["data"]["allowlist.txt"]
    hosts = {
        line.strip()
        for line in allowlist.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    assert hosts == UNIT_EGRESS_HOSTS


def test_unit_job_pods_reach_only_dns_and_the_proxy() -> None:
    """Job pods may resolve names and reach the proxy; nothing else leaves."""
    docs = _load_all(ISOLATION / "unit-namespace.yaml")
    policy = _find(docs, "NetworkPolicy", "unit-job-egress")["spec"]
    assert policy["podSelector"] == {
        "matchExpressions": [{"key": "buildkite.com/job-uuid", "operator": "Exists"}]
    }
    assert policy["policyTypes"] == ["Egress"]
    targets = {
        (
            tuple(sorted(rule["to"][0]["podSelector"]["matchLabels"].items())),
            tuple(sorted(p["port"] for p in rule["ports"])),
        )
        for rule in policy["egress"]
    }
    assert len(policy["egress"]) == 2
    assert targets == {
        ((("app", "egress-proxy"),), (3128,)),
        ((("k8s-app", "kube-dns"),), (53, 53)),
    }


@pytest.mark.parametrize("namespace", ["buildkite-unit", "buildkite-mp", "buildkite"])
def test_admission_policy_denies_in_every_ci_namespace(namespace: str) -> None:
    """Each CI namespace binds the pod-limit policy to its own limits, in Deny mode."""
    docs = _load_all(ISOLATION / "admission-policy.yaml")
    bindings = [
        d
        for d in docs
        if d["kind"] == "ValidatingAdmissionPolicyBinding"
        and d["spec"]["matchResources"]["namespaceSelector"]["matchLabels"]
        == {"kubernetes.io/metadata.name": namespace}
    ]
    assert len(bindings) == 1
    spec = bindings[0]["spec"]
    assert spec["policyName"] == "ci-job-pod-limits"
    assert spec["paramRef"] == {
        "name": "ci-pod-limits",
        "namespace": namespace,
        "parameterNotFoundAction": "Deny",
    }
    assert spec["validationActions"] == ["Deny"]
