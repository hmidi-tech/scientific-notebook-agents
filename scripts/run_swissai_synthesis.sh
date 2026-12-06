#!/usr/bin/env bash
# Unattended scientific task synthesis through the Swiss AI Research Platform.
#
# This is the HTTP sibling of run_autonomous_synthesis.sh (Codex CLI). It drives
# the same Python factory, the same authorized rights metadata, the same
# ModelBackend response cache, the same independent oracle and the same two
# network-disabled Docker reference executions. Only the inference transport
# differs: an OpenAI-compatible call to the Swiss AI endpoint instead of a
# local Codex subprocess.
#
# The API key is read by the Python client from the environment variable
# SWISSAI_RESEARCH_API_KEY at call time. It is NEVER placed on a command line,
# in a log, in the ModelBackend cache, in the prompt payload, or in Git.
#
# Prerequisites (checked below): conda env `ml26`, SWISSAI_RESEARCH_API_KEY
# exported, `requests` installed, Docker running, and an authorized rights file.
#
# Usage:
#   SWISSAI_RESEARCH_API_KEY=... \
#     bash scripts/run_swissai_synthesis.sh RIGHTS_JSON BUDGET MODEL ID [ID ...]
#
# Example (verified model, two eligible notebooks, budget 2):
#   SWISSAI_RESEARCH_API_KEY=... bash scripts/run_swissai_synthesis.sh \
#     experiments/runs/production_five/rights.json 2 \
#     SwissAI-Research/Qwen/Qwen3.8-27B 5859 18910

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
cd "$ROOT"

STATE="data/raw/zenodo-task-factory-phase2"
RUN="experiments/runs/swissai_$(date -u +%Y%m%dT%H%M%SZ)"

RIGHTS="${1:?Usage: run_swissai_synthesis.sh RIGHTS_JSON BUDGET MODEL ID [ID ...]}"
BUDGET="${2:?Provide a bounded inference budget (max new provider calls)}"
MODEL="${3:?Provide a Swiss AI model id, e.g. SwissAI-Research/Qwen/Qwen3.8-27B}"
shift 3
IDS="$*"
[ -n "$IDS" ] || { echo "Provide at least one notebook ID"; exit 2; }

echo "== Preflight =="
: "${SWISSAI_RESEARCH_API_KEY:?Export SWISSAI_RESEARCH_API_KEY before running (never pass it as an argument)}"
python -c "import requests" 2>/dev/null || { echo "requests not installed in ml26"; exit 3; }
docker info >/dev/null 2>&1 || { echo "Docker not available"; exit 3; }
test -f "$RIGHTS" || { echo "Rights file not found: $RIGHTS"; exit 3; }
mkdir -p "$RUN"

echo "== Step 1: Swiss AI synthesis (budget $BUDGET, model $MODEL, thinking off) =="
# --backend-provider swissai selects the HTTP transport. Thinking stays off by
# default so the model returns usable JSON (thinking returns null content).
python scripts/zenodo_task_factory.py synthesize \
  --state "$STATE" --rights "$RIGHTS" \
  --model-synthesis --execute-models --inference-budget "$BUDGET" \
  --backend-provider swissai --model "$MODEL" \
  --id $IDS --output "$RUN/proposals.json"

echo "== Step 2: independent oracle + two isolated Docker executions per proposal =="
python scripts/zenodo_task_factory.py batch \
  --state "$STATE" --recipes "$RUN/proposals.json" \
  --id $IDS --cached-only --attempts 2 --execution-seconds 40

echo "== Step 3: incremental export of every reference-validated candidate =="
# Export each candidate (any provenance) whose task reached REFERENCE_VALIDATED,
# not only UNATTENDED_MODEL ones. The export reads each task's own state, so a
# candidate that failed preparation or reference replay is skipped; deterministic
# AUTOMATIC_TEMPLATE candidates are no longer excluded solely for not being
# model-synthesized. Provenance stays truthful in each manifest.
python - "$RUN/proposals.json" "$STATE" <<'PY'
import json, subprocess, sys
from pathlib import Path

proposals = json.load(open(sys.argv[1]))
state_root = Path(sys.argv[2])
exported, skipped = [], []
for recipe in proposals:
    task = f"task_zenodo_{recipe['id']}_{recipe['slug']}"
    status_path = state_root / "tasks" / task / "state.json"
    status = json.loads(status_path.read_text()) if status_path.exists() else {}
    if status.get("state") != "REFERENCE_VALIDATED":
        skipped.append((task, status.get("state", "NO_STATE")))
        continue
    subprocess.run(
        [
            "python", "scripts/zenodo_task_factory.py", "export",
            "--state", str(state_root),
            "--output", "experiments/zenodo_d3_factory/batch-06",
            "--task", task, "--incremental",
        ],
        check=False,
    )
    exported.append((task, recipe.get("synthesis")))
print(f"Exported {len(exported)} reference-validated task(s): {exported}")
if skipped:
    print(f"Skipped {len(skipped)} not reference-validated: {skipped}")
PY

echo "== Done. Swiss AI results are recorded as an EXPERIMENTAL backend; Codex"
echo "   remains the official independent solver until Antonio approves otherwise."
echo "   Proposals + decisions: $RUN/   (cache: $STATE/model-synthesis-cache)"
