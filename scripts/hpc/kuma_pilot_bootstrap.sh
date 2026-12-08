#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")/../..}"
test "$(id -un)" = hmidi
test -n "${SLURM_JOB_ID:?}"
export PYTHONPATH="$PWD/src"
export PYTHONDONTWRITEBYTECODE=1
export PIP_DISABLE_PIP_VERSION_CHECK=1
revision=aedcc2d42b622764e023cf882b6652e646b95671
runtime="$PWD/.runtime/kuma-pilot-aedcc2d"
snapshot="$runtime/$revision"
base=/home/hmidi/venvs/ml26-hpc/bin/python
torch_version=2.7.1
transformers_version=4.51.3
if [[ "${1:?expected prepare or infer}" == prepare ]]; then
  test "${SLURM_CLUSTER_NAME:?}" = jed
  mkdir -p "$runtime"
  # Separate runtime and immutable checkpoint. Neither is installed into ml26.
  "$base" -m venv "$runtime/venv"
  python="$runtime/venv/bin/python"
  export TMPDIR="$runtime/pip-tmp"
  mkdir -p "$TMPDIR" "$runtime/wheels"
  "$python" -m scripts.hpc.kuma_pilot_artifacts "$snapshot" &
  model_pid=$!
  "$python" -m pip --isolated --disable-pip-version-check     download --only-binary=:all: --no-cache-dir --index-url https://pypi.org/simple     --dest "$runtime/wheels" "torch==$torch_version"     "transformers==$transformers_version" 'accelerate==1.7.0' &
  pip_pid=$!
  trap 'kill "$model_pid" "$pip_pid" 2>/dev/null || true' EXIT
  while kill -0 "$pip_pid" 2>/dev/null; do
    if [[ "$(du -sb "$runtime/wheels" "$TMPDIR" | awk '{s += $1} END {print s}')" -gt 6442450944 ]]; then
      printf '%s\n' 'Wheel download exceeds the approved 6 GiB cap.' >&2
      exit 1
    fi
    sleep 2
  done
  wait "$pip_pid"
  test "$(du -sb "$runtime/wheels" | cut -f1)" -le 6442450944
  (
    cd "$runtime/wheels"
    sha256sum -- *.whl | sort > "$runtime/wheels.sha256"
  )
  "$python" -m pip --isolated --disable-pip-version-check install --no-index     --find-links "$runtime/wheels" "torch==$torch_version"     "transformers==$transformers_version" 'accelerate==1.7.0'
  wait "$model_pid"
  test -r "$snapshot/sha256.json"
elif [[ "$1" == infer || "$1" == repair ]]; then
  test "${SLURM_CLUSTER_NAME:?}" = kuma
  test -r "$snapshot/sha256.json"
  run=experiments/runs/kuma-pilot-01
  prompts=pilot-prompts.json
  shard=0
  max_requests=4
  if [[ "$1" == repair ]]; then
    prompts="$run/repair-prompt.json"
    shard=1
    max_requests=1
    test -r "$prompts"
  fi
  nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
  env HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
    "$runtime/venv/bin/python" -m scripts.hpc.kuma_inference_worker \
    --run "$run" --model "$snapshot" --model-revision "$revision" \
    --prompts "$prompts" --approval '2026-12-07 operator-approved pilot source-only advisory requests' \
    --torch-version "$torch_version" --transformers-version "$transformers_version" \
    --shard-index "$shard" --max-requests "$max_requests" --max-new-tokens 256 --save-completions
  "$runtime/venv/bin/python" -m scripts.hpc.verify_kuma_advice "$run" \
    --shard "$shard" --prompts "$prompts"
else
  exit 2
fi
