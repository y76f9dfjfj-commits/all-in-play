#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
for tool in uv node npm; do
  command -v "$tool" >/dev/null || { echo "Установите $tool (см. README)" >&2; exit 1; }
done
uv sync --frozen --python 3.12
cd frontend
npm ci --no-fund --no-audit
npm run build

