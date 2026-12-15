#!/bin/sh
# Installs locked dependencies and prepares the disposable dev PostgreSQL database.
set -eu
pip install --user uv==0.7.13
export PATH="$HOME/.local/bin:$PATH"
uv sync --frozen
npm ci --prefix frontend
uv run python infra/ci-database.py prepare
uv run python -m app.migrate
