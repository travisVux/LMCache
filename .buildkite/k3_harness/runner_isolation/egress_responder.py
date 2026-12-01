# SPDX-License-Identifier: Apache-2.0
"""Delete a unit-test job pod as soon as it reaches outside its egress scope.

Reads one event stream on stdin and acts on each line:

  --source proxy   Squid access log lines in the ``egress`` logformat
                   (``<client ip> <squid status>/<http status> <method> <url>``).
                   A request whose host is not in the allowlist is a violation,
                   whether or not Squid denied it, so audit mode sees it too.
  --source nflog   ``tcpdump -n -l -q -t -i nflog:100`` lines: packets that a
                   NetworkPolicy rejected (kube-router logs them to NFLOG
                   group 100). Every such packet from a job pod is a violation.

The source IP is matched to a pod in the job namespace that carries the
``buildkite.com/job-uuid`` label; that pod is deleted, which stops every
process in it, including detached ones, and fails the Buildkite job.
Uses only the standard library so it runs on a stock Python image.
"""

# Standard
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Protocol
import argparse
import json
import logging
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger("egress_responder")

JOB_LABEL = "buildkite.com/job-uuid"
BUILD_URL_ANNOTATION = "buildkite.com/build-url"
SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"
_PROXY_LINE = re.compile(
    r"^(?P<ip>\d{1,3}(?:\.\d{1,3}){3}) (?P<status>\S+) (?P<method>\S+) (?P<url>\S+)$"
)
_NFLOG_LINE = re.compile(
    r"\bIP (?P<src>\d{1,3}(?:\.\d{1,3}){3})\.\d+ > "
    r"(?P<dst>\d{1,3}(?:\.\d{1,3}){3})\.(?P<port>\d+):"
)


@dataclass(frozen=True)
class Violation:
    """One out-of-scope connection attempt.

    Attributes:
        source_ip: Pod IP that opened the connection.
        destination: ``host:port`` or ``ip:port`` it tried to reach.
        via: ``"proxy"`` or ``"nflog"``, the stream that reported it.
    """

    source_ip: str
    destination: str
    via: str


@dataclass(frozen=True)
class JobPod:
    """A Buildkite job pod in the guarded namespace.

    Attributes:
        name: Pod name.
        build_url: Value of the pod's ``buildkite.com/build-url`` annotation.
    """

    name: str
    build_url: str


class PodApi(Protocol):
    """The Kubernetes operations the responder needs."""

    def find_job_pod(self, ip: str) -> JobPod | None:
        """Return the job pod with this pod IP, or None if there is none."""
        ...

    def delete_pod(self, name: str) -> None:
        """Delete the named pod immediately; a pod already gone is not an error."""
        ...


def host_allowed(host: str, allowlist: Iterable[str]) -> bool:
    """Match a host against allowlist entries with Squid ``dstdomain`` rules.

    Args:
        host: Host name from the request, any case.
        allowlist: Entries; ``example.com`` matches only that host, while
            ``.example.com`` matches it and every subdomain.

    Returns:
        True if any entry matches.
    """
    host = host.lower().rstrip(".")
    for entry in allowlist:
        entry = entry.lower()
        if entry.startswith("."):
            if host == entry[1:] or host.endswith(entry):
                return True
        elif host == entry:
            return True
    return False


def load_allowlist(path: str) -> list[str]:
    """Read allowlist entries, one per line; blank lines and ``#`` comments skipped.

    Args:
        path: File path of the allowlist mounted from the ConfigMap.

    Returns:
        The entries in file order.
    """
    with open(path, encoding="utf-8") as f:
        lines = (line.strip() for line in f)
        return [line for line in lines if line and not line.startswith("#")]


def parse_proxy_line(line: str, allowlist: Iterable[str]) -> Violation | None:
    """Turn one proxy log line into a violation if its host is out of scope.

    Args:
        line: ``<client ip> <status> <method> <url>`` as written by the
            ``egress`` logformat; for CONNECT the url is ``host:port``.
        allowlist: Allowlist entries, see :func:`host_allowed`.

    Returns:
        A ``via="proxy"`` violation, or None for allowed hosts and for lines
        that do not have this format.
    """
    match = _PROXY_LINE.match(line.strip())
    if match is None:
        return None
    url = match["url"]
    host = (
        urllib.parse.urlsplit(url).hostname if "://" in url else url.rsplit(":", 1)[0]
    )
    if not host or host_allowed(host, allowlist):
        return None
    return Violation(source_ip=match["ip"], destination=url, via="proxy")


def parse_nflog_line(line: str) -> Violation | None:
    """Turn one tcpdump NFLOG line into a violation.

    Args:
        line: A ``tcpdump -n -q -t`` line, e.g.
            ``IP 10.42.0.17.53712 > 103.199.106.122.3360: tcp 0``.

    Returns:
        A ``via="nflog"`` violation, or None for lines that are not IPv4
        packets (banners, IPv6).
    """
    match = _NFLOG_LINE.search(line)
    if match is None:
        return None
    return Violation(
        source_ip=match["src"],
        destination=f"{match['dst']}:{match['port']}",
        via="nflog",
    )


class Responder:
    """Deletes the job pod behind each violation, once per pod."""

    def __init__(self, api: PodApi, dry_run: bool) -> None:
        """Create a responder.

        Args:
            api: Kubernetes access for the guarded namespace.
            dry_run: Audit mode: log the pod that would be deleted at WARNING,
                delete nothing. Otherwise each deletion is logged at ERROR.
        """
        self._api = api
        self._dry_run = dry_run
        self._handled: set[str] = set()

    def handle(self, violation: Violation) -> JobPod | None:
        """Act on one violation.

        Args:
            violation: The connection attempt to act on.

        Returns:
            The job pod that was deleted (or would be, in dry run), or None
            when the source is not a job pod or that pod was already handled.
        """
        pod = self._api.find_job_pod(violation.source_ip)
        if pod is None or pod.name in self._handled:
            return None
        self._handled.add(pod.name)
        # A kill is an incident to alert on; in dry run it is a finding to review.
        level, action = (
            (logging.WARNING, "would delete")
            if self._dry_run
            else (logging.ERROR, "deleting")
        )
        logger.log(
            level,
            "%s pod %s: %s reached %s outside the egress allowlist (%s)",
            action,
            pod.name,
            violation.source_ip,
            violation.destination,
            pod.build_url,
        )
        if not self._dry_run:
            self._api.delete_pod(pod.name)
        return pod


class KubePodApi:
    """PodApi over the in-cluster Kubernetes API, as the pod's service account."""

    def __init__(self, namespace: str) -> None:
        """Create a client for one namespace.

        Args:
            namespace: Namespace holding the guarded job pods.
        """
        self._namespace = namespace
        with open(f"{SA_DIR}/token", encoding="utf-8") as f:
            self._token = f.read().strip()
        self._ssl = ssl.create_default_context(cafile=f"{SA_DIR}/ca.crt")

    def find_job_pod(self, ip: str) -> JobPod | None:
        """Return the job pod with this pod IP, or None if there is none."""
        query = urllib.parse.urlencode(
            {"labelSelector": JOB_LABEL, "fieldSelector": f"status.podIP={ip}"}
        )
        items = self._request("GET", f"pods?{query}")["items"]
        if not items:
            return None
        meta = items[0]["metadata"]
        return JobPod(
            meta["name"], meta.get("annotations", {}).get(BUILD_URL_ANNOTATION, "")
        )

    def delete_pod(self, name: str) -> None:
        """Delete the named pod immediately; a pod already gone is not an error."""
        try:
            self._request("DELETE", f"pods/{name}?gracePeriodSeconds=0")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise

    def _request(self, method: str, path: str) -> dict[str, Any]:
        url = (
            f"https://kubernetes.default.svc/api/v1/namespaces/{self._namespace}/{path}"
        )
        req = urllib.request.Request(
            url, method=method, headers={"Authorization": f"Bearer {self._token}"}
        )
        with urllib.request.urlopen(req, context=self._ssl, timeout=10) as resp:
            return json.load(resp)


def main(argv: list[str] | None = None) -> int:
    """Read events from stdin until EOF and respond to each violation.

    Args:
        argv: Command-line arguments; defaults to ``sys.argv[1:]``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", choices=["proxy", "nflog"], required=True)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--allowlist", default="/etc/egress/allowlist.txt")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )

    parse: Callable[[str], Violation | None]
    if args.source == "proxy":
        allowlist = load_allowlist(args.allowlist)
        parse = lambda line: parse_proxy_line(line, allowlist)  # noqa: E731
    else:
        parse = parse_nflog_line
    responder = Responder(KubePodApi(args.namespace), dry_run=args.dry_run)
    logger.info(
        "watching %s events for namespace %s (dry_run=%s)",
        args.source,
        args.namespace,
        args.dry_run,
    )
    for line in sys.stdin:
        violation = parse(line)
        if violation is None:
            continue
        try:
            responder.handle(violation)
        except (urllib.error.URLError, OSError):
            logger.exception("failed to respond to %s", violation)
    return 0


if __name__ == "__main__":
    sys.exit(main())
