#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
# All write locations, including temporary test files, stay below this checkout.
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
# Fresh receipts preserve historical experiments and expose the actual run date.
run_stamp=$(date -u +%Y%m%dT%H%M%S%NZ)
report_dir="reports/local-runs/$run_stamp"
python scripts/preflight.py --output "$report_dir/preflight.local.json"
python -m pytest -q
if command -v ruff >/dev/null 2>&1; then
    ruff check src tests scripts examples experiments/synthetic_solution
    ruff format --check src tests scripts examples experiments/synthetic_solution
fi
python scripts/offline_demo.py --output "$report_dir/synthetic_demo.json"
python scripts/d3_lifecycle_demo.py --output "$report_dir/d3_lifecycle.synthetic.json"
python scripts/snapshot_evidence.py --output "$report_dir/reproducibility.json"
python examples/quickstart.py --output "$report_dir/quickstart"
python examples/real_task.py --output "$report_dir/real_task"
python -c 'import json,sys; d=json.load(open(sys.argv[1])); assert d["evidence_type"] == "SYNTHETIC" and d["smoke_passed"]; print("SYNTHETIC offline smoke: PASS; external model calls:", d["external_model_calls"])' "$report_dir/synthetic_demo.json"
