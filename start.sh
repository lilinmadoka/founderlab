#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PY=""
for cand in "$HOME/.local/bin/python3.13" python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    PY="$cand"
    break
  fi
done
echo "Starting FounderLab v0.3.1 with $PY on http://127.0.0.1:${PORT:-8765}"
exec "$PY" app.py --host 127.0.0.1 --port "${PORT:-8765}"
