"""Re-validate locally converted packages inside the assessed Jed Apptainer boundary.

Reuses ``scitas_validate_curated_inbox.validate`` unchanged: two isolated
reference runs, eight evaluator controls and the input-dependence replay.
"""

import argparse
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as f
from scripts.hpc import executor
from scripts.hpc.scitas_validate_curated_inbox import validate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("inbox", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--policy", type=Path, help="pinned Apptainer policy for this runtime")
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Validation requires a Jed allocation")
    os.umask(0o077)
    args.output.mkdir(parents=True, exist_ok=True)
    policy = (
        c.read(args.policy)
        if args.policy
        else c.read(c.RUNS / "deployment-scitas.json")["apptainer"]
    )
    runtime = executor.assessed_apptainer(args.output, policy)
    tasks = sorted(
        p
        for p in args.inbox.glob("task_zenodo_*")
        if p.is_dir()
        and not (args.output / p.name / "result.json").is_file()
        and not (args.output / p.name / "failure.json").is_file()
    )
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs = {pool.submit(validate, t, args.output / t.name, runtime): t for t in tasks}
        for item in as_completed(jobs):
            task = jobs[item]
            try:
                print(item.result(), flush=True)
            except Exception as error:  # noqa: BLE001 - retained for repair
                failure = {
                    "task_id": task.name,
                    "status": "NEEDS_REPAIR",
                    "reason": f"{type(error).__name__}: {str(error)[:240]}",
                }
                f.atomic_json(args.output / task.name / "failure.json", failure)
                print(failure, flush=True)


if __name__ == "__main__":
    main()
