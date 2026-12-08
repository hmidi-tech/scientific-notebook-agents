#!/usr/bin/env bash
# Submit a bounded, offline Kuma L40S inference batch from the Kuma frontend.
set -euo pipefail
cd "$(dirname "$0")/../.."

RUN="${RUN:?set a private experiment run directory}"
MODEL="${MODEL:?set a local pinned snapshot directory}"
REVISION="${REVISION:?set the 40-hex model revision}"
PROMPTS="${PROMPTS:?set the reviewed request manifest}"
APPROVAL="${APPROVAL:?set the approval reference}"
TORCH_VERSION="${TORCH_VERSION:?set the staged torch version}"
TRANSFORMERS_VERSION="${TRANSFORMERS_VERSION:?set the staged transformers version}"
PYTHON="${PRODUCTION_PYTHON:-$HOME/venvs/ml26-hpc/bin/python}"
MAX_REQUESTS="${MAX_REQUESTS:-4}"
MAX_NEW_TOKENS="${MAX_NEW_TOKENS:-512}"

cmd=(env "PYTHONPATH=$PWD/src" "$PYTHON" -m scripts.hpc.kuma_inference_worker --run "$RUN" --model "$MODEL"
     --model-revision "$REVISION" --prompts "$PROMPTS" --approval "$APPROVAL"
     --torch-version "$TORCH_VERSION" --transformers-version "$TRANSFORMERS_VERSION"
     --max-new-tokens "$MAX_NEW_TOKENS" --max-requests "$MAX_REQUESTS" --save-completions)
printf -v body '%q ' "${cmd[@]}"
args=(--parsable --export=NIL --account=cs-433 --partition=l40s --job-name=sna-kuma-infer
      --gres=gpu:nvidia_l40s:1 --time=00:10:00 --mem=22G --cpus-per-task=4
      --chdir="$PWD" --output="$RUN/slurm-%j.log" --wrap="$body")
if [[ "${DRY_RUN:-0}" == 1 ]]; then
  printf '%q ' sbatch "${args[@]}"
  printf '\n'
  exit 0
fi
if [[ "$(id -un)" != hmidi || "$(hostname -s)" != kuma* ]]; then
  printf '%s\n' 'Submit from the Kuma frontend as hmidi@kuma.hpc.epfl.ch.' >&2
  exit 1
fi
umask 077
mkdir -p "$RUN"
exec sbatch "${args[@]}"
