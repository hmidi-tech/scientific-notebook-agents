"""Apply the existing isolated reference and evaluator checks to ready packages."""

import os
import shutil
from concurrent.futures import ProcessPoolExecutor, as_completed

from scripts import zenodo_factory_evaluator as ev
from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as f
from scripts.hpc import executor
from scripts.hpc.scitas_science_stream import locations
from scripts.zenodo_promote_verified import verify_reference


def validate(path, output, runtime):
    output.mkdir(parents=True, exist_ok=True)
    report = output / "result.json"
    if report.is_file():
        return f.read(report)
    tid = path.name
    source = path / "curator/matched_tasks" / tid
    config = f.read(source / "task-manifest.json")
    if config["task_id"] != tid or f.export_consistency(config) is not None:
        raise ValueError("Curator package output contract differs")
    f.batch.checked_payload(config, source)
    for item in config["source"]["data"]:
        f.recipes.valid_input(item)
    oracle = f.read(source / "benchmark/eval_programs/gold_results" / config["output"])
    reference = ev.build_reference(tid, config, source, oracle, output, executor=runtime)
    receipt = f.read(reference / "reference-receipt.json")
    verify_reference(receipt, tid, f.recipe_key(config), config["expected_values"])
    controls_dir = output / "controls"
    controls_dir.mkdir()
    script = source / "eval_script.py"
    checks = ev.controls.validate(
        config, source, script, reference, controls_dir, oracle_rows=oracle, executor=runtime
    )
    if not checks["passed"] or len(checks["controls"]) != 8:
        raise ValueError("Evaluator controls failed in the reference runtime")
    perturbation = path / "input-control"
    manifest = f.read(perturbation / "manifest.json")
    name = manifest["filename"]
    relative = f"benchmark/datasets/{name}"
    edited = (perturbation / name).read_bytes()
    if (
        f.batch.sha(edited) != manifest["sha256"]
        or config["files"][relative]["sha256"] != manifest["original_sha256"]
    ):
        raise ValueError("Dependency fixture does not match the pinned dataset")
    mock = output / "dependence"
    fixture = mock / "input"
    for name in config["files"]:
        f.save_blob(fixture / name, edited if name == relative else (source / name).read_bytes())
    changed = {
        **config,
        "files": {
            **config["files"],
            relative: {
                "bytes": len(edited),
                "sha256": f.batch.sha(edited),
            },
        },
    }
    expected = f.read(perturbation / "oracle.json")
    replay = ev.build_reference(tid, changed, fixture, expected, mock, executor=runtime)
    dependency = f.read(replay / "reference-receipt.json")
    verify_reference(dependency, tid, f.recipe_key(changed), config["expected_values"])
    if dependency["runs"][0]["output_sha256"] == receipt["runs"][0]["output_sha256"]:
        raise ValueError("Reference ignored the independent input perturbation")
    curated = output / "curator/matched_tasks" / tid
    shutil.copytree(source, curated)
    shutil.copytree(path / "blinded", output / "blinded")
    f.atomic_json(curated / "reference-receipt.json", receipt)
    f.atomic_json(curated / "evaluator-controls.json", checks)
    f.atomic_json(curated / "input-dependence-receipt.json", dependency)
    result = {
        "task_id": tid,
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "execution_boundary": runtime.backend if runtime else "PINNED_NETWORK_DISABLED_DOCKER",
        "reference": "REFERENCE_VALIDATED",
        "evaluator": "PASS",
        "controls": 8,
        "input_dependence": "PASS",
        "stage_h": "QUEUE_ONLY",
        "candidate_sha256": f.recipe_key(config),
        "evaluator_sha256": checks["evaluator_sha256"],
    }
    f.atomic_json(report, result)
    return result


def main():
    if not c.on_jed() or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Curator validation requires an existing Jed allocation")
    os.umask(0o077)
    root, _ = locations()
    base = root / "curated-inbox-validation"
    base.mkdir(parents=True, exist_ok=True)
    runtime = executor.assessed_apptainer(
        base, c.read(c.RUNS / "deployment-scitas.json")["apptainer"]
    )
    tasks = sorted(path for path in (root / "curated-inbox").glob("task_zenodo_*") if path.is_dir())
    reviewed = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        pending = {pool.submit(validate, task, base / task.name, runtime): task for task in tasks}
        for item in as_completed(pending):
            task = pending[item]
            try:
                result = item.result()
            except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as error:
                result = {
                    "task_id": task.name,
                    "status": "NEEDS_REPAIR",
                    "reason": str(error)[:240],
                }
                f.atomic_json(base / task.name / "failure.json", result)
            reviewed.append(result)
            f.atomic_json(base / "index.json", reviewed)
            print(result, flush=True)


if __name__ == "__main__":
    main()
