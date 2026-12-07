#!/usr/bin/env bash
# Local production profile: WSL + ml26 + Docker + Swiss AI + Codex.
# Runs the persistent controller in the background (nohup), captures logs, and
# records the PID for monitor/stop/resume. Starts bounded, then auto-scales.
#
#   export CAMPAIGN=experiments/runs/campaign_prod_01
#   export SWISSAI_RESEARCH_API_KEY=...   # never committed/echoed
#   export CONFIRM_EXTERNAL=1             # explicit external-inference authorization
#   bash scripts/operator/run_local.sh [--target N] [--hours H] [--route template|rich-v2] [--foreground]
#
# Rich-v2 with automated non-blocking verification:
#   export RICH_RIGHTS="experiments/runs/mass_production_05/rights.json"
#   export RICH_AUTHORIZED_ID="18913 19676"
#   bash scripts/operator/run_local.sh --route rich-v2 --auto-verify
set -euo pipefail
cd "$(dirname "$0")/../.."

CAMPAIGN="${CAMPAIGN:-experiments/runs/campaign_prod_01}"
STATE="${STATE:-data/raw/zenodo-task-factory-phase2}"
TARGET=1000
HOURS=12
ROUTE=template
FOREGROUND=0
AUTO_VERIFY=0
MAX_SYN="${MAX_SYNTHESIS_REQUESTS:-400}"
MAX_SOLVE="${MAX_SOLVER_ATTEMPTS:-1200}"
ACQUIRE="${ACQUIRE_PER_WAVE:-0}"
CAP="${FACTORY_CALL_CAP:-200}"
while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="$2"; shift 2;;
    --hours) HOURS="$2"; shift 2;;
    --route) ROUTE="$2"; shift 2;;
    --auto-verify) AUTO_VERIFY=1; shift;;
    --foreground) FOREGROUND=1; shift;;
    *) echo "unknown arg: $1" >&2; exit 2;;
  esac
done
SECONDS_LIMIT=$(( HOURS * 3600 ))
mkdir -p "$CAMPAIGN"

ARGS=(run
  --campaign-dir "$CAMPAIGN"
  --state "$STATE"
  --target "$TARGET"
  --wall-clock-seconds "$SECONDS_LIMIT"
  --max-synthesis-requests "$MAX_SYN"
  --max-solver-attempts "$MAX_SOLVE"
  --synthesis-route "$ROUTE"
  --acquire-per-wave "$ACQUIRE"
  --factory-call-cap "$CAP")

# External-inference authorization is explicit and opt-in.
if [ "${CONFIRM_EXTERNAL:-0}" = "1" ]; then
  ARGS+=(--confirm-external)
fi
if [ "$AUTO_VERIFY" = "1" ]; then
  ARGS+=(--auto-verify)
fi
if [ "$ROUTE" = "rich-v2" ]; then
  for f in ${RICH_RIGHTS:-}; do ARGS+=(--rich-rights "$f"); done
  if [ -n "${RICH_AUTHORIZED_ID:-}" ]; then
    ARGS+=(--rich-authorized-id ${RICH_AUTHORIZED_ID})
  fi
  for t in ${RICH_REVIEWED_ID:-}; do ARGS+=(--rich-reviewed-id "$t"); done
fi

if [ "$FOREGROUND" = "1" ]; then
  exec python scripts/zenodo_autoproduction.py "${ARGS[@]}"
fi

LOG="$CAMPAIGN/campaign.out"
nohup python scripts/zenodo_autoproduction.py "${ARGS[@]}" > "$LOG" 2>&1 &
PID=$!
echo "$PID" > "$CAMPAIGN/campaign.pid"
echo "launched local production pid=$PID campaign=$CAMPAIGN log=$LOG"
echo "monitor: bash scripts/operator/monitor.sh"
echo "stop:    kill $PID"
echo "resume:  bash scripts/operator/run_local.sh --target $TARGET --hours $HOURS --route $ROUTE"
