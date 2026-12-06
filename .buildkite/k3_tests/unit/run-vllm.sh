#!/usr/bin/env bash
# Opt-in CUDA connector unit tests. Run with bash on Linux x86_64 with
# the prerequisites in ../../k3_harness/ci-base.Dockerfile and a driver
# with CUDA 13.2 support.
set -euo pipefail

cd "$(dirname "$0")/../../.."

# An archived LMCache CUDA canary pin, frozen here to cover vLLM #61452 and
# #63830. Stable 0.34.0 still uses the older group and Mamba config APIs.
readonly vllm_version='0.35.0rc1.dev206+ga3c49484e'
readonly vllm_index='https://wheels.vllm.ai/a3c49484e71c8ade419e2a202c09ee28c04a00a1/cu132'
readonly report='build/junit-unit-vllm.xml'
rm -f -- "$report"

nvcc --version
env_dir="$(mktemp -d)"
trap 'rm -rf -- "$env_dir"' EXIT
uv venv --python 3.12 "$env_dir/venv"
export VIRTUAL_ENV="$env_dir/venv"
export PATH="$VIRTUAL_ENV/bin:$PATH"

# vLLM requires a newer OpenTelemetry SDK than the LMCache API and
# Prometheus exporter caps allow. Resolve that stack together in this venv.
cat > "$env_dir/overrides.txt" <<'EOF'
opentelemetry-api>=1.45.1,<=1.46.0
opentelemetry-exporter-prometheus>=0.66b1,<=0.67b0
EOF
uv pip install --only-binary vllm --extra-index-url "$vllm_index" \
    --extra-index-url https://download.pytorch.org/whl/cu130 --index-strategy unsafe-best-match \
    --overrides "$env_dir/overrides.txt" "vllm==$vllm_version" \
    -r requirements/cuda.txt -r requirements/build.txt -r requirements/test.txt

# Build against the PyTorch ABI resolved with vLLM above.
export SETUPTOOLS_SCM_PRETEND_VERSION_FOR_LMCACHE=0.0.0+ci
unset TORCH_CUDA_ARCH_LIST
uv pip install -e . --no-build-isolation --no-deps
python lmcache/v1/transport/grpc/_proto_gen/_generate.py

python - "$vllm_version" <<'PY'
import sys
from dataclasses import fields
from importlib.metadata import version

import torch
import vllm
from vllm.config import CacheConfig
from vllm.platforms import current_platform
from vllm.v1 import kv_cache_interface

import lmcache.cuda_ops

print(f"vLLM={vllm.__version__} (wheel {version('vllm')}), "
      f"PyTorch={torch.__version__}, torch CUDA={torch.version.cuda}")
if version("vllm") != sys.argv[1]:
    sys.exit(f"Expected vLLM wheel {sys.argv[1]}")
if hasattr(kv_cache_interface, "get_kv_cache_spec_kind") or not hasattr(
    kv_cache_interface, "KVCacheGroup"
):
    sys.exit("Expected vLLM's manager-based KV cache groups (#61452)")
if any(field.name == "mamba_cache_mode" for field in fields(CacheConfig)):
    sys.exit("Expected vLLM's align-only Mamba API (#63830)")
if not current_platform.is_cuda() or not torch.cuda.is_available():
    sys.exit("The CUDA unit lane requires a visible CUDA GPU")
torch.ones(1, device="cuda").item()
print(f"CUDA device: {torch.cuda.get_device_name()}")
PY

unset PYTEST_ADDOPTS
LMCACHE_TRACK_USAGE=false python -m pytest -v -rs --junitxml="$report" \
    tests/v1/test_mp_connector_unfull_chunk.py

# pytest can succeed with skipped cases. Require the align-mode constructor
# to run and allow only the two cases for the removed all-mode API to skip.
python - "$report" <<'PY'
import sys
from xml.etree import ElementTree

expected_skips = {
    "test_unfull_chunk_rejects_draft_tokens_for_all_mode_mamba",
    "test_unfull_chunk_accepts_all_mode_mamba_without_draft_tokens",
}
skipped = set()
passed = set()
for case in ElementTree.parse(sys.argv[1]).iter("testcase"):
    name = case.attrib["name"]
    skip = case.find("skipped")
    if skip is not None:
        reason = skip.get("message", "")
        if name in skipped or reason != "vLLM removed all-mode Mamba (vllm#63830)":
            sys.exit(f"Unexpected skip: {name}: {reason}")
        skipped.add(name)
    elif case.find("failure") is not None or case.find("error") is not None:
        sys.exit(f"Connector case failed: {name}")
    else:
        passed.add(name)

if skipped != expected_skips:
    sys.exit(f"Expected only {sorted(expected_skips)} to skip, got {sorted(skipped)}")
if "test_unfull_chunk_accepts_draft_tokens_for_align_mode_mamba" not in passed:
    sys.exit("The align-mode Mamba connector case did not pass")
print(f"Verified {len(passed)} passing connector cases and {len(skipped)} all-mode skips")
PY
