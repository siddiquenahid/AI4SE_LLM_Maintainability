#!/usr/bin/env bash
# Build the vLLM environment from the hash-locked requirements (once per GPU machine or shared home directory).
#
# usage: stages/setup/setup_env.sh /path/to/python3.12 /path/to/new-env
#
# The environment is model-independent: models are plugged in later (models/<name>.json + `run.py add-model`),
# so it only has to be rebuilt when the study moves to a newer vLLM. requirements.lock pins vLLM 0.34.0,
# PyTorch 2.14 (CUDA 13.0), Transformers 5.22 and all 199 packages by sha256, resolved for Linux x86_64,
# glibc >= 2.35 (Ubuntu 22.04 or newer) and CPython 3.12. Binary wheels only; about 12 GB installed.
# Needs an NVIDIA driver >= 580 (CUDA 13.0). Uses uv when it is on PATH (faster), else pip.
# The environment that produced the runs before 2026-11-23 (vLLM 0.11.2) is in legacy/vllm-0.11.2.lock.
set -euo pipefail
PY=${1:?usage: setup_env.sh PYTHON3.12 ENV_DIR}
ENV=${2:?usage: setup_env.sh PYTHON3.12 ENV_DIR}
LOCK=${LOCK:-$(cd "$(dirname "$0")" && pwd)/requirements.lock}
"$PY" -c 'import sys; assert sys.version_info[:2] == (3, 12), "requirements.lock was resolved for CPython 3.12, not %s" % sys.version.split()[0]'
[ -e "$ENV" ] && { echo "refusing to overwrite existing $ENV"; exit 1; }
UV=${UV:-$(command -v uv || true)}
if [ -n "$UV" ]; then
  "$UV" venv --python "$PY" "$ENV"
  "$UV" pip install --python "$ENV/bin/python" --no-deps --require-hashes --only-binary :all: -r "$LOCK"
else
  "$PY" -m venv "$ENV"
  "$ENV/bin/python" -m pip install --no-cache-dir --no-deps --require-hashes --only-binary=:all: -r "$LOCK"
fi
"$ENV/bin/python" - <<'PYEOF'
import torch, vllm, transformers
print('vllm', vllm.__version__, '| torch', torch.__version__, '| transformers', transformers.__version__,
      '| CUDA available:', torch.cuda.is_available())
PYEOF
echo "done. vLLM environment: $ENV/bin/python"
