"""Exercise the proposed Stage H Apptainer read boundary with synthetic canaries."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import zenodo_scitas as campaign
from scripts.hpc import executor
from scripts.zenodo_task_factory import atomic_json

CHECK = """
import json, os, socket, sys
from pathlib import Path

assert Path('task_instruction.txt').read_text() == 'SYNTHETIC instruction'
assert Path('benchmark/datasets/demo.csv').read_text() == 'x\\n1\\n'
for location in sys.argv[1:]:
    try:
        with open(location):
            pass
    except OSError:
        continue
    raise RuntimeError('SYNTHETIC private canary was readable')
assert not any(name in os.environ for name in (
    'TOKEN_SENTINEL', 'SSH_AUTH_SOCK', 'OPENAI_API_KEY', 'SWISSAI_RESEARCH_API_KEY'
))
assert all(name == 'lo' for _, name in socket.if_nameindex())
assert not Path('/var/run/docker.sock').exists()
print(json.dumps({'input_readable': True, 'gold_program_hidden': True,
                  'gold_result_hidden': True, 'evaluator_hidden': True,
                  'credential_canary_hidden': True, 'external_interface_absent': True}))
"""


def main():
    if not campaign.on_jed() or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Run the probe in a Jed Slurm allocation")
    os.umask(0o077)
    output = campaign.RUNS / "stage-h-isolation-probe" / os.environ["SLURM_JOB_ID"]
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    policy = campaign.read(campaign.RUNS / "deployment-scitas.json")["apptainer"]
    os.environ["TOKEN_SENTINEL"] = "SYNTHETIC"
    runtime = executor.assessed_apptainer(output, policy)
    with TemporaryDirectory(prefix="synthetic-", dir=output) as directory:
        root = Path(directory)
        public = root / "public"
        datasets = public / "benchmark/datasets"
        datasets.mkdir(parents=True)
        (datasets / "demo.csv").write_text("x\n1\n")
        (public / "task_instruction.txt").write_text("SYNTHETIC instruction")
        private_paths = [
            root / name
            for name in ("gold_program.py", "expected.json", "eval_script.py", ".credential-canary")
        ]
        for path in private_paths:
            path.write_text("SYNTHETIC private canary")
        attempted = [str(path) for path in private_paths]
        attempted.extend(str(public / ".." / path.name) for path in private_paths)
        attempted.extend(f"/task/../{path.name}" for path in private_paths)
        canary = runtime.run(public, CHECK, attempted, timeout=30, writable=False)
        if canary.returncode:
            raise ValueError(f"SYNTHETIC Stage H read-boundary probe exited {canary.returncode}")
    receipt = {
        "evidence_type": "SYNTHETIC",
        "boundary": runtime.probe,
        "checks": json.loads(canary.stdout),
        "independent_solver": "NOT_RUN",
    }
    atomic_json(output / "receipt.json", receipt)
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
