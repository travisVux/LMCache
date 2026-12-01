# SPDX-License-Identifier: Apache-2.0
"""Contract tests for the egress responder of the isolated unit-test runner.

Run without loading the torch-dependent tests/conftest.py:
    python -m pytest -q --confcutdir=tests/ci tests/ci/test_egress_responder.py
"""

# Standard
from pathlib import Path
from types import ModuleType
from typing import Any
import importlib.util
import sys

# Third Party
import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / ".buildkite"
    / "k3_harness"
    / "runner_isolation"
    / "egress_responder.py"
)
ALLOWLIST = ["github.com", ".buildkiteartifacts.com.s3.amazonaws.com", "pypi.org"]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("egress_responder", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["egress_responder"] = module
    spec.loader.exec_module(module)
    return module


er = _load()


class FakePodApi:
    """Records deletions; knows a fixed set of job pod IPs."""

    def __init__(self, pods: dict[str, str]) -> None:
        self.pods = pods
        self.deleted: list[str] = []

    def find_job_pod(self, ip: str) -> Any:
        name = self.pods.get(ip)
        return er.JobPod(name=name, build_url="https://bk/b/1") if name else None

    def delete_pod(self, name: str) -> None:
        self.deleted.append(name)


@pytest.mark.parametrize(
    ("host", "allowed"),
    [
        ("github.com", True),
        ("api.github.com", False),  # exact entry, no subdomains
        ("evilgithub.com", False),
        ("buildkiteartifacts.com.s3.amazonaws.com", True),  # dotted entry
        ("x.buildkiteartifacts.com.s3.amazonaws.com", True),
        ("other.s3.amazonaws.com", False),
        ("PyPI.org", True),
    ],
)
def test_host_allowed_matches_squid_dstdomain(host: str, allowed: bool) -> None:
    """Plain entries match one host; a leading dot also matches subdomains."""
    assert er.host_allowed(host, ALLOWLIST) is allowed


def test_proxy_request_outside_the_allowlist_is_a_violation() -> None:
    """A CONNECT to an unlisted host is reported with the client pod IP."""
    line = "10.42.0.17 TCP_DENIED/403 CONNECT pool.example.net:443"
    assert er.parse_proxy_line(line, ALLOWLIST) == er.Violation(
        source_ip="10.42.0.17", destination="pool.example.net:443", via="proxy"
    )


@pytest.mark.parametrize(
    "line",
    [
        "10.42.0.17 TCP_TUNNEL/200 CONNECT github.com:443",
        "garbage",
        "",
    ],
)
def test_allowed_or_unparsable_proxy_lines_are_ignored(line: str) -> None:
    """Allowed requests and lines the log format does not produce raise nothing."""
    assert er.parse_proxy_line(line, ALLOWLIST) is None


@pytest.mark.parametrize(
    ("line", "destination"),
    [
        ("IP 10.42.0.17.53712 > 103.199.106.122.3360: tcp 0", "103.199.106.122:3360"),
        ("IP 10.42.0.17.40000 > 8.8.8.8.53: UDP, length 30", "8.8.8.8:53"),
    ],
)
def test_dropped_packet_is_a_violation(line: str, destination: str) -> None:
    """A packet the network policy dropped names its pod source and target."""
    assert er.parse_nflog_line(line) == er.Violation(
        source_ip="10.42.0.17", destination=destination, via="nflog"
    )


def test_non_ipv4_nflog_lines_are_ignored() -> None:
    """tcpdump banners and non-IPv4 packets are not violations."""
    assert er.parse_nflog_line("listening on nflog:100, link-type NFLOG") is None


def test_a_job_pod_is_deleted_once_per_violation_burst() -> None:
    """Repeated violations from one pod delete it once and report it."""
    api = FakePodApi({"10.42.0.17": "buildkite-abc"})
    responder = er.Responder(api, dry_run=False)
    v = er.Violation("10.42.0.17", "103.199.106.122:3360", "nflog")

    assert responder.handle(v) == er.JobPod("buildkite-abc", "https://bk/b/1")
    assert responder.handle(v) is None
    assert api.deleted == ["buildkite-abc"]


def test_traffic_from_a_non_job_ip_deletes_nothing() -> None:
    """Drops from pods outside the job namespace are not acted on."""
    api = FakePodApi({})
    responder = er.Responder(api, dry_run=False)
    assert responder.handle(er.Violation("10.42.9.9", "1.2.3.4:80", "nflog")) is None
    assert api.deleted == []


def test_dry_run_reports_without_deleting() -> None:
    """In audit mode the responder names the pod but leaves it running."""
    api = FakePodApi({"10.42.0.17": "buildkite-abc"})
    responder = er.Responder(api, dry_run=True)
    v = er.Violation("10.42.0.17", "huggingface.co:443", "proxy")
    assert responder.handle(v) == er.JobPod("buildkite-abc", "https://bk/b/1")
    assert api.deleted == []


@pytest.mark.parametrize(("dry_run", "level"), [(False, "ERROR"), (True, "WARNING")])
def test_each_kill_is_logged_with_pod_destination_and_build(
    dry_run: bool, level: str, caplog: pytest.LogCaptureFixture
) -> None:
    """A kill is an ERROR naming pod, destination and build; dry run warns."""
    api = FakePodApi({"10.42.0.17": "buildkite-abc"})
    responder = er.Responder(api, dry_run=dry_run)
    with caplog.at_level("WARNING", logger="egress_responder"):
        responder.handle(er.Violation("10.42.0.17", "pool.example.net:443", "proxy"))
    [record] = caplog.records
    assert record.levelname == level
    for text in ("buildkite-abc", "pool.example.net:443", "https://bk/b/1"):
        assert text in record.getMessage()
