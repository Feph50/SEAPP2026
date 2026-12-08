# Source this before running SEAPP on a Linux server:  source deploy/server/env.sh
# Keeps the virtualenv, model weights, pip/torch caches and temp files inside the repository.
SEAPP_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export SEAPP_ROOT
export PIP_CACHE_DIR="$SEAPP_ROOT/.cache/pip"
export XDG_CACHE_HOME="$SEAPP_ROOT/.cache/xdg"
export TORCH_HOME="$SEAPP_ROOT/.cache/torch"
export HF_HOME="$SEAPP_ROOT/models/huggingface"
export TMPDIR="$SEAPP_ROOT/.tmp"
mkdir -p "$PIP_CACHE_DIR" "$XDG_CACHE_HOME" "$TORCH_HOME" "$TMPDIR"
export PATH="$SEAPP_ROOT/.venv/bin:$PATH"
