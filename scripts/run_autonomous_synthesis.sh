#!/usr/bin/env bash
# Autonomous unattended scientific task production for the Zenodo D3-Gym factory.
#
# Runs the full pipeline the operator can launch directly from WSL, with no
# Kiro and no interactive Codex session:
#   notebook context -> real Codex inference (ChatGPT OAuth, default model,
#   medium reasoning, bounded budget) -> structured recipe -> independent
#   oracle -> two isolated Docker executions -> incremental batch-04 export.
#
# It reuses the existing Python factory, the authorized rights metadata, the
# ModelBackend response cache (so re-runs re-bill nothing), Docker validation
# and incremental export. No new architecture.
#
# Prerequisites (checked below): conda env `ml26`, `codex login status` logged
# in with quota available, Docker running, and an authorized rights file.
#
# Usage:
#   bash scripts/run_autonomous_synthesis.sh RIGHTS_JSON BUDGET ID [ID ...]
# Example (five eligible notebooks already prepared):
#   bash scripts/run_autonomous_synthesis.sh \
#     experiments/runs/production_five/rights.json 5 5859 18910 22642 19519

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
cd "$ROOT"

STATE="data/raw/zenodo-task-factory-phase2"
MODEL="gpt-6.2-sol"          # account default; do not force gpt-5-codex on ChatGPT auth
REASONING="medium"           # never high/xhigh
RUN="experiments/runs/autonomous_$(date -u +%Y%m%dT%H%M%SZ)"

RIGHTS="${1:?Usage: run_autonomous_synthesis.sh RIGHTS_JSON BUDGET ID [ID ...]}"
BUDGET="${2:?Provide a bounded inference budget (max new Codex calls)}"
shift 2
IDS="$*"
[ -n "$IDS" ] || { echo "Provide at least one notebook ID"; exit 2; }

echo "== Preflight =="
command -v codex >/dev/null || { echo "codex CLI not found"; exit 3; }
codex login status || { echo "Codex not logged in; run: codex login"; exit 3; }
docker info >/dev/null 2>&1 || { echo "Docker not available"; exit 3; }
test -f "$RIGHTS" || { echo "Rights file not found: $RIGHTS"; exit 3; }
mkdir -p "$RUN"

echo "== Step 1: real unattended Codex synthesis (budget $BUDGET, model $MODEL, reasoning $REASONING) =="
python scripts/zenodo_task_factory.py synthesize \
  --state "$STATE" --rights "$RIGHTS" \
  --model-synthesis --execute-models --inference-budget "$BUDGET" --model "$MODEL" \
  --model-command "$(command -v python)" scripts/zenodo_synthesis_codex_cli.py "{prompt_file}" "" "$REASONING" \
  --id $IDS --output "$RUN/proposals.json"

echo "== Step 2: independent oracle + two isolated Docker executions per proposal =="
python scripts/zenodo_task_factory.py batch \
  --state "$STATE" --recipes "$RUN/proposals.json" \
  --id $IDS --cached-only --attempts 2 --execution-seconds 40

echo "== Step 3: incremental export of validated UNATTENDED_MODEL candidates to batch-04 =="
python - "$RUN/proposals.json" <<'PY'
import json, subprocess, sys
proposals = json.load(open(sys.argv[1]))
tasks = sorted(
    f"task_zenodo_{r['id']}_{r['slug']}"
    for r in proposals
    if r.get("synthesis") == "UNATTENDED_MODEL"
)
for task in tasks:
    subprocess.run(
        [
            "python", "scripts/zenodo_task_factory.py", "export",
            "--state", "data/raw/zenodo-task-factory-phase2",
            "--output", "experiments/zenodo_d3_factory/batch-04",
            "--task", task, "--incremental",
        ],
        check=False,
    )
print(f"Requested export of {len(tasks)} UNATTENDED_MODEL task(s): {tasks}")
PY

echo "== Done. Validated model candidates are in experiments/zenodo_d3_factory/batch-04 =="
echo "   Proposals + decisions: $RUN/"
echo "   Re-runs reuse the ModelBackend cache and bill no new Codex calls for answered contexts."
