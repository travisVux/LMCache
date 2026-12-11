# SPDX-License-Identifier: Apache-2.0
"""CPU-only tests for the GDS L1 smoke script completion validation.

Runs the real ``gds-smoke.sh`` against a local loopback HTTP stub so that
empty, whitespace-only, non-string, or malformed completion bodies cannot
produce a silent false-green pass.

Run without loading the torch-dependent tests/conftest.py:
    python -m pytest -q --confcutdir=tests/ci tests/ci/test_gds_smoke.py
"""

# Standard
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
import json
import os
import shutil
import subprocess
import sys
import threading

# Third Party
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
GDS_SMOKE = (
    REPO_ROOT / ".buildkite/k3_tests/multiprocess/scripts/workloads/vllm/gds-smoke.sh"
)


def _find_bash() -> str:
    if sys.platform == "win32":
        git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
        if git_bash.is_file():
            return str(git_bash)
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash is required to execute gds-smoke.sh")
    assert bash is not None
    return bash


def _to_bash_path(path: Path) -> str:
    text = str(path.resolve())
    if sys.platform == "win32" and len(text) >= 2 and text[1] == ":":
        drive = text[0].lower()
        rest = text[2:].replace("\\", "/")
        return f"/{drive}{rest}"
    return text


def _run_gds_smoke(
    tmp_path: Path,
    *,
    cold_bodies: list[bytes],
    warm_bodies: list[bytes],
    log_retrieve: bool = True,
) -> subprocess.CompletedProcess[str]:
    bash = _find_bash()
    lmcache_log = tmp_path / "lmcache.log"
    lmcache_log.write_text("", encoding="utf-8")

    # Provide fast sleep and a reliable python3 wrapper pointing to sys.executable.
    stub_bin = tmp_path / "bin"
    stub_bin.mkdir()
    sleep_stub = stub_bin / "sleep"
    sleep_stub.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    sleep_stub.chmod(0o755)
    py_stub = stub_bin / "python3"
    py_exec = _to_bash_path(Path(sys.executable))
    py_stub.write_text(
        f'#!/usr/bin/env bash\nexec "{py_exec}" "$@"\n', encoding="utf-8"
    )
    py_stub.chmod(0o755)

    state: dict[str, Any] = {"phase": "cold", "cold_idx": 0, "warm_idx": 0}
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            if length:
                self.rfile.read(length)
            if self.path == "/reset_prefix_cache":
                with lock:
                    state["phase"] = "warm"
                self.send_response(200)
                self.end_headers()
                return
            if self.path == "/v1/completions":
                with lock:
                    phase = state["phase"]
                    if phase == "cold":
                        idx = state["cold_idx"]
                        state["cold_idx"] += 1
                        body = cold_bodies[min(idx, len(cold_bodies) - 1)]
                    else:
                        idx = state["warm_idx"]
                        state["warm_idx"] += 1
                        body = warm_bodies[min(idx, len(warm_bodies) - 1)]
                        if log_retrieve:
                            with lmcache_log.open("a", encoding="utf-8") as fh:
                                fh.write("Retrieved 1 chunk from GDS\n")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        env = os.environ.copy()
        stub_bin_bash = _to_bash_path(stub_bin)
        env["VLLM_PORT"] = str(port)
        env["GDS_SMOKE_PROMPTS"] = "2"
        env["LMCACHE_LOG"] = _to_bash_path(lmcache_log)
        script_path = _to_bash_path(GDS_SMOKE)
        cmd = f'export PATH="{stub_bin_bash}:$PATH"; bash "{script_path}"'
        return subprocess.run(
            [bash, "-c", cmd],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
    finally:
        server.shutdown()
        server.server_close()


def _completion(text: Any) -> bytes:
    return json.dumps({"choices": [{"text": text}]}).encode("utf-8")


def test_valid_matching_completions_pass(tmp_path: Path) -> None:
    res = _run_gds_smoke(
        tmp_path,
        cold_bodies=[_completion("alpha output"), _completion("beta output")],
        warm_bodies=[_completion("alpha output"), _completion("beta output")],
        log_retrieve=True,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "GDS smoke test passed" in res.stdout


@pytest.mark.parametrize(
    "bad_body",
    [
        b"not json at all",
        b"{}",
        json.dumps({"choices": []}).encode("utf-8"),
        _completion(""),
        _completion("   \n\t  "),
        _completion(None),
        _completion(["array-not-string"]),
    ],
)
def test_invalid_or_empty_completions_fail_even_when_identical(
    tmp_path: Path, bad_body: bytes
) -> None:
    res = _run_gds_smoke(
        tmp_path,
        cold_bodies=[bad_body, bad_body],
        warm_bodies=[bad_body, bad_body],
        log_retrieve=True,
    )
    assert res.returncode != 0, res.stdout + res.stderr
    assert "non-empty text" in res.stdout


def test_warm_empty_after_valid_cold_fails(tmp_path: Path) -> None:
    res = _run_gds_smoke(
        tmp_path,
        cold_bodies=[_completion("valid text"), _completion("valid text")],
        warm_bodies=[_completion("valid text"), _completion("")],
        log_retrieve=True,
    )
    assert res.returncode != 0, res.stdout + res.stderr
    assert "[warm]" in res.stdout


def test_mismatched_valid_completions_still_fail(tmp_path: Path) -> None:
    res = _run_gds_smoke(
        tmp_path,
        cold_bodies=[_completion("cold text"), _completion("cold text")],
        warm_bodies=[_completion("cold text"), _completion("different text")],
        log_retrieve=True,
    )
    assert res.returncode != 0, res.stdout + res.stderr
    assert "warm outputs differ from cold" in res.stdout


def test_missing_retrieve_still_fails(tmp_path: Path) -> None:
    res = _run_gds_smoke(
        tmp_path,
        cold_bodies=[_completion("alpha"), _completion("beta")],
        warm_bodies=[_completion("alpha"), _completion("beta")],
        log_retrieve=False,
    )
    assert res.returncode != 0, res.stdout + res.stderr
    assert "no LMCache retrieve recorded" in res.stdout
