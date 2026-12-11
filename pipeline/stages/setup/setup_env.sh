#!/usr/bin/env bash
# Installs the vLLM environment from the locked package list (once per GPU machine; about 12 GB).
# Usage: stages/setup/setup_env.sh /path/to/python3.12 /path/to/new-env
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
