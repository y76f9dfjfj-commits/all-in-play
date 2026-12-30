#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

git config --local core.hooksPath .githooks

echo "Git hooks installed successfully."
git config --local --get core.hooksPath
