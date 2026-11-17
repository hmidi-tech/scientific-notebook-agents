#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
# All write locations, including temporary test files, stay below this checkout.
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
python scripts/preflight.py --output reports/preflight.local.json
python -m pytest -q
if command -v ruff >/dev/null 2>&1; then
    ruff check src tests scripts
fi
python scripts/offline_demo.py --output reports/synthetic_demo.json
python scripts/d3_lifecycle_demo.py --output reports/d3_lifecycle.synthetic.json
python scripts/snapshot_evidence.py
python -c 'import json; d=json.load(open("reports/synthetic_demo.json")); assert d["evidence_type"] == "SYNTHETIC" and d["smoke_passed"]; print("SYNTHETIC offline smoke: PASS; external model calls:", d["external_model_calls"])'
