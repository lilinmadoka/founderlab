#!/usr/bin/env bash
# Optional live inference route tested against Qwen2.5 GGUF.
set -euo pipefail
cache="${FOUNDERLAB_MODEL_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/founderlab}"
py="${PYTHON:-python3}"
"$py" -c 'import sys; assert sys.version_info >= (3,10), "FounderLab requires Python 3.10 or newer"'
model="$cache/qwen2.5-1.5b-instruct-q4_k_m.gguf"
flavor=cpu
gpu_layers="${FOUNDERLAB_GPU_LAYERS:-0}"
backend_index='https://abetlen.github.io/llama-cpp-python/whl/cpu'
if [ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] && [ "${FOUNDERLAB_MODEL_BACKEND:-auto}" != cpu ]; then
  flavor=metal
  gpu_layers="${FOUNDERLAB_GPU_LAYERS:--1}"
  backend_index='https://abetlen.github.io/llama-cpp-python/whl/metal'
fi
venv="$cache/venv"
if [ "$flavor" = metal ]; then venv="$cache/venv-metal"; fi
url='https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf'
sha='6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e'
mkdir -p "$cache"
if [ ! -s "$model" ]; then
  echo 'Downloading 1.12 GB of published open-weight model data.'
  curl --fail --location --retry 2 --output "$model.partial" "$url"
  mv "$model.partial" "$model"
fi
"$py" - "$model" "$sha" <<'PY'
from pathlib import Path
import hashlib, sys
p = Path(sys.argv[1])
with p.open('rb') as f:
    h = hashlib.sha256()
    for chunk in iter(lambda: f.read(1024 * 1024), b''):
        h.update(chunk)
    actual = h.hexdigest()
if actual != sys.argv[2]:
    raise SystemExit('Model file SHA-256 does not match the pinned public weight file; check or remove ' + str(p))
PY
if [ ! -x "$venv/bin/python" ]; then
  "$py" -m venv "$venv"
fi
if ! "$venv/bin/python" -c 'import llama_cpp.server' >/dev/null 2>&1; then
  "$venv/bin/python" -m pip install 'llama-cpp-python[server]==0.3.38' --only-binary=llama-cpp-python --extra-index-url "$backend_index" || {
    echo "No usable $flavor build installed. On Apple Silicon try supported Python 3.10–3.12, Ollama, or FOUNDERLAB_MODEL_BACKEND=cpu." >&2
    exit 1
  }
fi
if [ "$flavor" = metal ] && [ "$gpu_layers" != 0 ]; then
  "$venv/bin/python" -c 'from llama_cpp import llama_supports_gpu_offload; assert llama_supports_gpu_offload(), "Installed build cannot offload; use Ollama or explicitly choose the CPU backend."'
fi
exec "$venv/bin/python" -m llama_cpp.server --model "$model" --model_alias qwen2.5-1.5b-instruct --host 127.0.0.1 --port "${FOUNDERLAB_MODEL_PORT:-18081}" --n_ctx "${FOUNDERLAB_MODEL_CONTEXT:-4096}" --n_gpu_layers "$gpu_layers" --n_threads "${FOUNDERLAB_MODEL_THREADS:-4}" --verbose false
