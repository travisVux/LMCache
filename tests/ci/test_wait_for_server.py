# SPDX-License-Identifier: Apache-2.0
"""CPU-only tests for PID-aware, deadline-bounded wait_for_server in helpers.sh.

Run without loading the torch-dependent tests/conftest.py:
    python -m pytest -q --confcutdir=tests/ci tests/ci/test_wait_for_server.py
"""

# Standard
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
import shutil
import socket
import subprocess
import sys
import threading
import time

# Third Party
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HELPERS_SH = REPO_ROOT / ".buildkite/k3_tests/common_scripts/helpers.sh"


def _find_bash() -> str:
    if sys.platform == "win32":
        git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
        if git_bash.is_file():
            return str(git_bash)
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash is required to execute helpers.sh")
    assert bash is not None
    return bash


def _to_bash_path(path: Path) -> str:
    text = str(path.resolve())
    if sys.platform == "win32" and len(text) >= 2 and text[1] == ":":
        drive = text[0].lower()
        rest = text[2:].replace("\\", "/")
        return f"/{drive}{rest}"
    return text


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _run_bash(script: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    bash = _find_bash()
    helpers = _to_bash_path(HELPERS_SH)
    full = f'set -euo pipefail\nsource "{helpers}"\n{script}\n'
    return subprocess.run(
        [bash, "-c", full],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _start_http_server(
    path: str = "/health", delay_s: float = 0.0
) -> tuple[ThreadingHTTPServer, int]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            if delay_s:
                time.sleep(delay_s)
            if self.path == path:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")
            else:
                self.send_response(404)
                self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port


def test_healthy_delayed_child_becomes_ready(tmp_path: Path) -> None:
    log_file = _to_bash_path(tmp_path / "server.log")
    py_exec = _to_bash_path(Path(sys.executable))
    port = _free_port()
    script = f"""
engine_ready_urls() {{ echo "http://127.0.0.1:$1/health"; }}
"{py_exec}" -c '
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
time.sleep(1.0)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
HTTPServer(("127.0.0.1", {port}), H).serve_forever()
' > "{log_file}" 2>&1 &
child=$!
trap 'kill "$child" 2>/dev/null || true' EXIT
wait_for_server "{port}" 15 "{log_file}" "$child"
"""
    res = _run_bash(script)
    assert res.returncode == 0, res.stdout + res.stderr
    assert f"ready on port {port}" in res.stdout


def test_dead_child_fails_fast_and_dumps_log(tmp_path: Path) -> None:
    log_file = _to_bash_path(tmp_path / "dead.log")
    port = _free_port()
    script = f"""
(echo "FATAL_STARTUP_MARKER" > "{log_file}"; sleep 0.2; exit 42) &
child=$!
wait_for_server "{port}" 60 "{log_file}" "$child"
"""
    start = time.monotonic()
    res = _run_bash(script)
    elapsed = time.monotonic() - start
    assert res.returncode != 0
    assert elapsed < 10.0, f"expected fail-fast, took {elapsed:.1f}s"
    assert "exited before becoming ready" in res.stderr
    assert "FATAL_STARTUP_MARKER" in res.stderr


def test_child_exits_while_http_200_or_preoccupied_port_fails(tmp_path: Path) -> None:
    server, port = _start_http_server(path="/health", delay_s=0.4)
    log_file = _to_bash_path(tmp_path / "race.log")
    try:
        script = f"""
engine_ready_urls() {{ echo "http://127.0.0.1:$1/health"; }}
(echo "RACE_EXIT_MARKER" > "{log_file}"; sleep 0.1; exit 7) &
child=$!
wait_for_server "{port}" 15 "{log_file}" "$child"
"""
        res = _run_bash(script)
        assert res.returncode != 0, res.stdout + res.stderr
        assert "exited" in res.stderr
        assert "RACE_EXIT_MARKER" in res.stderr
    finally:
        server.shutdown()
        server.server_close()


def test_stalled_endpoint_respects_monotonic_deadline(tmp_path: Path) -> None:
    log_file = _to_bash_path(tmp_path / "stall.log")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(5)
    port = int(sock.getsockname()[1])
    stop = threading.Event()
    conns: list[socket.socket] = []

    def accept_and_stall() -> None:
        sock.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = sock.accept()
                conns.append(conn)
            except TimeoutError:
                continue
            except OSError:
                break

    thread = threading.Thread(target=accept_and_stall, daemon=True)
    thread.start()
    try:
        script = f"""
engine_ready_urls() {{ echo "http://127.0.0.1:$1/health"; }}
echo "STALL_LOG_MARKER" > "{log_file}"
sleep 30 &
child=$!
trap 'kill "$child" 2>/dev/null || true' EXIT
wait_for_server "{port}" 2 "{log_file}" "$child"
"""
        start = time.monotonic()
        res = _run_bash(script)
        elapsed = time.monotonic() - start
        assert res.returncode != 0
        assert elapsed < 10.0, f"stalled probe exceeded deadline: {elapsed:.1f}s"
        assert "failed to start" in res.stderr
        assert "STALL_LOG_MARKER" in res.stderr
    finally:
        stop.set()
        for conn in conns:
            conn.close()
        sock.close()


def test_two_url_stalled_first_url_does_not_exceed_deadline(
    tmp_path: Path,
) -> None:
    """When URL #1 consumes the full deadline, URL #2 must not run or pass."""
    log_file = _to_bash_path(tmp_path / "two_url.log")
    second_url_hits = 0

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            nonlocal second_url_hits
            if self.path == "/health":
                time.sleep(5.0)
                return
            if self.path == "/v1/models":
                second_url_hits += 1
                time.sleep(1.0)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")
                return
            self.send_response(404)
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        script = f"""
engine_ready_urls() {{
    echo "http://127.0.0.1:$1/health"
    echo "http://127.0.0.1:$1/v1/models"
}}
echo "TWO_URL_DEADLINE_MARKER" > "{log_file}"
sleep 30 &
child=$!
trap 'kill "$child" 2>/dev/null || true' EXIT
wait_for_server "{port}" 2 "{log_file}" "$child"
"""
        start = time.monotonic()
        res = _run_bash(script)
        elapsed = time.monotonic() - start
        assert res.returncode != 0, res.stdout + res.stderr
        assert elapsed < 6.0, f"two-URL wait exceeded deadline: {elapsed:.1f}s"
        assert second_url_hits == 0
        assert "failed to start" in res.stderr
        assert "TWO_URL_DEADLINE_MARKER" in res.stderr
    finally:
        server.shutdown()
        server.server_close()


def test_legacy_three_arg_call_still_works(tmp_path: Path) -> None:
    server, port = _start_http_server(path="/v1/models")
    log_file = _to_bash_path(tmp_path / "legacy.log")
    try:
        res_ok = _run_bash(f'wait_for_server "{port}" 5 "{log_file}"')
        assert res_ok.returncode == 0, res_ok.stdout + res_ok.stderr
    finally:
        server.shutdown()
        server.server_close()

    dead_port = _free_port()
    res_fail = _run_bash(
        f'echo "LEGACY_FAIL" > "{log_file}"\n'
        f'wait_for_server "{dead_port}" 1 "{log_file}"'
    )
    assert res_fail.returncode != 0
    assert "LEGACY_FAIL" in res_fail.stderr
