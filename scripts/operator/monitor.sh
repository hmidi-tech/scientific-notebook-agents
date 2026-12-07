#!/usr/bin/env bash
# Read-only campaign monitor. Prints the authoritative status, spend and the
# exact resume command. Spends nothing.
#
#   CAMPAIGN=experiments/runs/campaign_prod_01 bash scripts/operator/monitor.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
CAMPAIGN="${CAMPAIGN:-experiments/runs/campaign_prod_01}"
STATE="${STATE:-data/raw/zenodo-task-factory-phase2}"
TARGET="${TARGET:-1000}"

python scripts/zenodo_autoproduction.py status \
  --campaign-dir "$CAMPAIGN" --state "$STATE" --target "$TARGET"

if [ -f "$CAMPAIGN/campaign.pid" ]; then
  PID="$(cat "$CAMPAIGN/campaign.pid")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "controller RUNNING pid=$PID"
  else
    echo "controller NOT running (last pid=$PID)"
  fi
fi
if [ -f "$CAMPAIGN/review-queue-latest.json" ]; then
  echo "--- review queue (latest) ---"
  cat "$CAMPAIGN/review-queue-latest.json"
fi
