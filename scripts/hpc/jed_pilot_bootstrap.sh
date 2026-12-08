#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")/../..}"
test "$(id -un)" = hmidi
test "${SLURM_CLUSTER_NAME:?}" = jed
test -n "${SLURM_JOB_ID:?}"
export PYTHONPATH="$PWD/src"
base=/home/hmidi/venvs/ml26-hpc/bin/python
runtime="$PWD/.runtime"
mkdir -p "$runtime"
export APPTAINER_CACHEDIR="$runtime/apptainer-cache"
export APPTAINER_TMPDIR="${SLURM_TMPDIR:-$runtime}"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PYTHONDONTWRITEBYTECODE=1

"$base" -m venv "$runtime/jed"
python="$runtime/jed/bin/python"
timeout 150 "$python" -m pip --isolated --disable-pip-version-check   download --only-binary=:all: --no-cache-dir --index-url https://pypi.org/simple   --dest "$runtime/wheels" 'numpy==2.5.3' 'pandas==3.0.5'   'python-dateutil==2.9.0.post0' 'six==1.17.0'
wheel_bytes=$(du -sb "$runtime/wheels" | cut -f1)
test "$wheel_bytes" -le 60000000
"$python" -m pip --isolated --disable-pip-version-check install --no-index   --find-links "$runtime/wheels" 'numpy==2.5.3' 'pandas==3.0.5'

image="$runtime/python.sif"
if [[ ! -f "$image" ]]; then
  timeout 150 apptainer pull "$image"     docker://python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a
fi
test "$(stat -c '%s' "$image")" -le 125000000
export PRODUCTION_PYTHON="$python"
"$python" - <<'PY'
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from scripts import zenodo_scitas as c
from scripts.zenodo_promote_verified import sha
from scripts.zenodo_task_factory import atomic_json

policy = c.ROOT / ".runtime/pilot-policy.json"
image = c.ROOT / ".runtime/python.sif"
atomic_json(policy, {
    "deployment_approval_reference": "2026-12-07 operator-approved three-source SCITAS pilot",
    "apptainer": {
        "executable": "/usr/bin/apptainer",
        "image": str(image), "image_sha256": sha(image),
        "runtime_version": subprocess.check_output(["apptainer", "--version"], text=True).strip(),
        "isolation_approval_reference": "Operator-approved compute-node isolation canary and generated-reference pilot",
    },
})
args = SimpleNamespace(profile="scitas", state=c.DEFAULT_STATE, rights=[], policy=policy,
                       intake_wait_seconds=0, intake_directory=None, hours=0.10,
                       workers=2, ids=None, target=1000, experimental=False)
c.deployment(args)
run = c.RUNS / "scitas-pilot"
config = c.create_campaign(args, "pilot")
atomic_json(run / "config.json", config)
atomic_json(run / "submission.json", {"launches": [
    {"job_id": os.environ["SLURM_JOB_ID"], "status": "SUBMITTED"}
]})
report = c.coordinate(run, config)
print({k: report[k] for k in ("status", "slurm_job_id", "stages", "failures")})
if report["stages"]["evaluator_validated"] != len(config["ids"]):
    raise SystemExit("SCITAS pilot did not validate every requested source")
PY
