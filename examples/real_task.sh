#!/usr/bin/env bash
# One real, rights-cleared task (Zenodo notebook 4083) end to end: integrity,
# solver view, reference run twice, exact oracle, authors' stored output and
# evaluator controls. Offline; no model calls. Options: --docker-image IMG,
# --prediction DIR (score your own pred_results).
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
PYTHON="${PYTHON:-python}"
exec "$PYTHON" examples/real_task.py "$@"
