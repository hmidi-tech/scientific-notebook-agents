#!/usr/bin/env bash
# Start/resume a static-source campaign. Defaults to offline-only operation.
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
CAMPAIGN="${CAMPAIGN:-experiments/runs/static_production_01}"
STATE="${STATE:-data/raw/zenodo-task-factory-phase2}"
if [[ "${1:-}" == "status" ]]; then
  if [[ -f "$CAMPAIGN/campaign-report.json" ]]; then
    cat "$CAMPAIGN/campaign-report.json"
  fi
  if [[ -f "$CAMPAIGN/campaign.pid" ]]; then
    PID="$(cat "$CAMPAIGN/campaign.pid")"
    if kill -0 "$PID" 2>/dev/null; then echo "Process exists: $PID"; fi
  fi
  if [[ -f "$CAMPAIGN/campaign.out" ]]; then tail -n 25 "$CAMPAIGN/campaign.out"; fi
  exit 0
fi
RIGHTS=(experiments/runs/mass_production_05/rights.json
        experiments/runs/automated_mass_production_v2/rights_v2.json)
for f in "$STATE/sources" "${RIGHTS[@]}"; do
  [[ -e "$f" ]] || { echo "Missing local prerequisite: $f" >&2; exit 2; }
done
mkdir -p "$CAMPAIGN"
ARGS=(--run "$CAMPAIGN" --state "$STATE" --rights "${RIGHTS[@]}" "$@")
if [[ "${FOREGROUND:-0}" == 1 ]]; then
  exec python -m scripts.zenodo_static_campaign "${ARGS[@]}"
fi
if [[ -f "$CAMPAIGN/campaign.pid" ]] && kill -0 "$(cat "$CAMPAIGN/campaign.pid")" 2>/dev/null; then
  echo "Campaign PID still exists; inspect status before restarting" >&2
  exit 2
fi
nohup python -m scripts.zenodo_static_campaign "${ARGS[@]}" >> "$CAMPAIGN/campaign.out" 2>&1 &
echo "$!" > "$CAMPAIGN/campaign.pid"
echo "Started pid=$!; monitor: CAMPAIGN=$CAMPAIGN bash scripts/operator/run_static.sh status"
