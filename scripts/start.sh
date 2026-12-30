#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python || ! -f frontend/dist/index.html ]]; then
  echo "Сначала выполните ./scripts/setup.sh" >&2
  exit 1
fi
exec .venv/bin/python -m backend.main

