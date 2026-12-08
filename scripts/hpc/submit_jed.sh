#!/usr/bin/env bash
# Submit the Jed (CPU) distributed source-grounded extraction workers as a
# Slurm array. Each array task takes a distinct static shard and writes an
# isolated manifest; the central aggregator reconciles them afterwards.
#
# Constraints (fixed per the resource-integration brief):
#   account   : cs-433
#   partition : academic
#   venv      : $HOME/venvs/ml26-hpc   (existing Python 3.12 environment)
#
# Usage (operator terminal on Jed, after authorization):
#   RUN=experiments/runs/jed_campaign IDS="11264 18923" SHARDS=2 \
#     bash scripts/hpc/submit_jed.sh
#
# Dry preview (prints the sbatch command and exits; submits nothing):
#   DRY_RUN=1 ... bash scripts/hpc/submit_jed.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
REPO="$PWD"

RUN="${RUN:-experiments/runs/jed_campaign}"
IDS="${IDS:?set IDS to the authorized notebook id list, e.g. \"11264 18923\"}"
SHARDS="${SHARDS:-2}"
VENV="${VENV:-$HOME/venvs/ml26-hpc}"
TIME_LIMIT="${TIME_LIMIT:-02:00:00}"
MEM="${MEM:-8G}"
CPUS="${CPUS:-2}"
EXEC_SECONDS="${EXEC_SECONDS:-30}"
mkdir -p "$RUN/manifests" "$RUN/slurm-logs"

# Worker body: activate the existing venv, scrub external credentials, run one
# shard offline. $SLURM_ARRAY_TASK_ID selects the shard (0-based).
read -r -d '' BODY <<EOF || true
set -euo pipefail
cd "$REPO"
source "$VENV/bin/activate"
unset SWISSAI_RESEARCH_API_KEY SWISSAI_BASE_URL OPENAI_API_KEY CODEX_API_KEY ANTHROPIC_API_KEY || true
python -m scripts.hpc.jed_extraction_worker \
  --run "$RUN" --ids $IDS \
  --shard-index "\$SLURM_ARRAY_TASK_ID" --shard-count "$SHARDS" \
  --execution-seconds "$EXEC_SECONDS"
EOF

SBATCH=(sbatch
  --account=cs-433
  --partition=academic
  --job-name=zenodo-jed-extract
  --array="0-$((SHARDS - 1))"
  --time="$TIME_LIMIT"
  --mem="$MEM"
  --cpus-per-task="$CPUS"
  --output="$RUN/slurm-logs/jed_%A_%a.out"
  --wrap "$BODY")

if [ "${DRY_RUN:-0}" = "1" ]; then
  printf 'DRY RUN — would submit:\n'
  printf '%q ' "${SBATCH[@]}"; printf '\n'
  exit 0
fi
command -v sbatch >/dev/null || { echo "sbatch not found; run on Jed" >&2; exit 3; }
exec "${SBATCH[@]}"
