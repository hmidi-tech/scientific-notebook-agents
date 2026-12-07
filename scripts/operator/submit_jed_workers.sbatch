#!/usr/bin/env bash
#SBATCH --job-name=sna-jed-validate
#SBATCH --account=cs-433
#SBATCH --partition=academic
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=06:00:00
#SBATCH --output=%x-%j.out
#
# Jed CPU validation worker (Slurm). Runs the OFFLINE controller profile:
# acquisition, deterministic extraction and eligible reference/evaluator
# validation with NO external inference. Each array/worker writes to its OWN
# campaign directory; a single aggregator (zenodo_factory_final) reconciles all
# workers into the authoritative ledger afterwards. Never runs on a login node.
#
# Submit from a Jed login node by an authorized cs-433 member:
#   sbatch scripts/operator/submit_jed_workers.sbatch
#
# IMPORTANT (institutional boundaries):
#   * Compute happens on an allocated compute node, never the login node.
#   * Do NOT use /work/cs-433 as production storage. Use $SCRATCH or the repo.
#   * Untrusted notebook code runs ONLY inside the validated Docker isolation
#     backend; if Docker is unavailable on the node, the worker stays in the
#     deterministic-extraction + schema-validation stages that need no container.
set -euo pipefail

REPO="${SNA_REPO:-$HOME/project2ML_zenodo_batch}"
cd "$REPO"

# Per-worker campaign dir keyed by job id so workers never share writable state.
WORKER_ID="${SLURM_ARRAY_TASK_ID:-${SLURM_JOB_ID:-0}}"
CAMPAIGN="experiments/runs/jed_worker_${WORKER_ID}"
STATE="${SNA_STATE:-data/raw/zenodo-task-factory-phase2}"

module load python 2>/dev/null || true
# Offline profile: no key, no external inference. Bounded wall clock.
CAMPAIGN="$CAMPAIGN" STATE="$STATE" \
  bash scripts/operator/run_offline.sh --target "${SNA_TARGET:-1000}" --hours 6

echo "jed worker ${WORKER_ID} finished; campaign=$CAMPAIGN"
echo "aggregate with: python scripts/zenodo_factory_final.py  (single aggregator)"
