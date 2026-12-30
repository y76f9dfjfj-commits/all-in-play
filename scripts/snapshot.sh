#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -s frontend/dist/index.html ]] || { echo "Сначала соберите интерфейс" >&2; exit 1; }
mkdir -p data/builds
file="data/builds/all-in-play-$(date +%Y%m%d-%H%M%S).tar.gz"
tar --exclude='__pycache__' --exclude='*.pyc' -czf "$file" backend frontend/{src,tests,e2e,dist,public,index.html,package*.json,*.ts,eslint.config.js,tsconfig.json} scripts pyproject.toml uv.lock .gitignore .env.example ./*.md
tar -tzf "$file" >/dev/null
echo "$file"

