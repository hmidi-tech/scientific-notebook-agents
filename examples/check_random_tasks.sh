#!/usr/bin/env bash
# Re-check a seeded random sample of the frozen 1,064-task collection in the
# Docker sandbox. Needs the private handoff archive and Docker; no models.
# Usage: bash examples/check_random_tasks.sh --archive PATH [--seed 42] [--per-family 2]
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
PYTHON="${PYTHON:-python}"
exec "$PYTHON" examples/check_random_tasks.py "$@"
