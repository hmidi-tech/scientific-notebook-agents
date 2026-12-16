#!/usr/bin/env bash
# SYNTHETIC end-to-end quickstart: task construction, reference execution,
# independent oracle and evaluator controls. Offline; no model calls.
# Pass --docker-image <local image> to execute references in the Docker sandbox.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
PYTHON="${PYTHON:-python}"
exec "$PYTHON" examples/quickstart.py "$@"
