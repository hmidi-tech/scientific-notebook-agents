#!/usr/bin/env bash
#SBATCH --job-name=sna-kuma-infer
#SBATCH --account=cs-433
#SBATCH --partition=l40s
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gpus=1
#SBATCH --cpus-per-task=8
#SBATCH --time=04:00:00
#SBATCH --output=%x-%j.out
#
# Kuma batched open-weight inference worker (Slurm, NVIDIA L40S). Produces the
# rich-v2 PROPOSE stage (model plans) for a bounded set of authorized sources,
# writing recorded responses to its OWN run directory. Compilation,
# verification, reference, evaluation and acceptance run afterwards on the host
# or on Jed (CPU), keeping GPU time to inference only.
#
# Submit from a Kuma login node by an authorized cs-433 member AFTER confirming
# an open-weight endpoint is reachable on the node and the processing context is
# authorized:
#   sbatch --export=ALL,CONFIRM_EXTERNAL=1,RICH_AUTHORIZED_ID="18913" \
#          scripts/operator/submit_kuma_inference.sbatch
#
# IMPORTANT (institutional boundaries):
#   * Never run inference on a login node; this job runs on an l40s compute node.
#   * Do NOT use /work/cs-433 as production storage.
#   * Only authorized sources (RICH_AUTHORIZED_ID) are sent to the model, and
#     only with explicit CONFIRM_EXTERNAL=1. The driver (zenodo_rich_plans_v2
#     propose) enforces the reservation ledger and the per-source RIGHTS gate.
set -euo pipefail

REPO="${SNA_REPO:-$HOME/project2ML_zenodo_batch}"
cd "$REPO"
STATE="${SNA_STATE:-data/raw/zenodo-task-factory-phase2}"
RUN="experiments/runs/kuma_propose_${SLURM_JOB_ID:-0}"

if [ "${CONFIRM_EXTERNAL:-0}" != "1" ]; then
  echo "refusing: CONFIRM_EXTERNAL=1 required to send source material to a model" >&2
  exit 3
fi
if [ -z "${RICH_AUTHORIZED_ID:-}" ]; then
  echo "refusing: RICH_AUTHORIZED_ID must list the authorized notebook ids" >&2
  exit 3
fi

module load python 2>/dev/null || true
# The endpoint for the node-local open-weight server is supplied by the
# operator via SWISSAI_BASE_URL / SWISSAI_RESEARCH_API_KEY (or an OpenAI-compatible
# local server). The propose driver reads them at call time; never logged.
mkdir -p "$RUN/rich-v2"
python -m scripts.zenodo_rich_plans_v2 prepare \
  --state "$STATE" --run "$RUN/rich-v2" \
  --rights ${SNA_RICH_RIGHTS:-experiments/runs/mass_production_05/rights.json} \
  --id ${RICH_AUTHORIZED_ID}
python -m scripts.zenodo_rich_plans_v2 propose \
  --state "$STATE" --run "$RUN/rich-v2" \
  --id ${RICH_AUTHORIZED_ID} --confirm-external \
  --ceiling "${SNA_CEILING:-26}"

echo "kuma propose finished; recorded responses in $RUN/rich-v2/responses"
echo "compile + verify + validate on host/Jed:"
echo "  python -m scripts.zenodo_rich_plans_v2 compile --state $STATE --run $RUN/rich-v2 --id ${RICH_AUTHORIZED_ID}"
