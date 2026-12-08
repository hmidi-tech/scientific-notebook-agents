#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
if [[ "${1:-}" == pair ]]; then
    shift
    exec "${PRODUCTION_PYTHON:-python}" -m scripts.hpc.scitas_pair "$@"
fi
if [[ "${1:-}" == discover ]]; then
    shift
    exec "${PRODUCTION_PYTHON:-python}" -m scripts.hpc.scitas_discovery "$@"
fi
if [[ "${1:-}" == stage-h-prepare ]]; then
    shift
    exec "${PRODUCTION_PYTHON:-python}" -m scripts.hpc.scitas_stage_h "$@"
fi
if [[ "${1:-}" == factory ]]; then
    shift
    exec "${PRODUCTION_PYTHON:-python}" -m scripts.hpc.scitas_factory "$@"
fi
if [[ "${1:-}" == produce ]]; then
    shift
    exec "${PRODUCTION_PYTHON:-python}" -m scripts.zenodo_production_supervisor "$@"
fi
if [[ "${1:-}" == convert ]]; then
    shift
    exec "${PRODUCTION_PYTHON:-python}" -m scripts.zenodo_conversion_coordinator "$@"
fi
if [[ "${1:-}" == mass ]]; then
    shift
    exec "${PRODUCTION_PYTHON:-python}" -m scripts.hpc.scitas_mass_candidates "$@"
fi
exec "${PRODUCTION_PYTHON:-python}" -m scripts.zenodo_scitas "$@"
