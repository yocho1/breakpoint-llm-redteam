#!/usr/bin/env bash
# Run every backend quality gate; exits non-zero on the first failure. Used before each commit and in CI.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run ruff check .
uv run ruff format --check .
uv run mypy breakpoint_api
uv run pytest -q "$@"
