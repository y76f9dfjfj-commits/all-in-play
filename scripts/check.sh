#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$PWD/.venv/bin:$PATH"
ruff format --check --quiet backend
ruff check --quiet --output-format concise backend
mypy backend
pytest -q --tb=short -p no:cacheprovider
cd frontend
npm run lint
npm test
npm run build
npm run e2e

