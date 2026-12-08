"""Verify curator-reviewed local drafts in the assessed Jed reference runtime."""

import argparse
import csv
import io
import os
import shutil
from pathlib import Path

from scripts import zenodo_factory_evaluator as evaluator
from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as factory
from scripts.hpc import executor
from scripts.hpc.scitas_mass_candidates import submit
from scripts.zenodo_promote_verified import verify_reference

DELIVERY = Path("/home/hmidi/scientific-factory/team-delivery/20261208-full-catalog-03")
TASKS = (
    "task_zenodo_5862_source_puzzle_rmsd_tversky_ols",
    "task_zenodo_5862_source_redocking_rmsd_tversky_ols",
)


def reproduce(draft, output, runtime):
    tid = draft.name
    evidence = draft / "verification"
    spec = factory.read(evidence / "deliverable-manifest.json")
    local = factory.read(evidence / "reference-manifest.json")
    if spec.pop("reference_manifest_sha256") != factory.recipe_key(local):
        raise ValueError("Archived local source manifest pin changed")
    if any(spec[field] != value for field, value in local.items()):
        raise ValueError("Curator draft science differs from local reference manifest")
    if spec["task_id"] != tid or factory.export_consistency(spec) is not None:
        raise ValueError("Task output schema or task ID is invalid")
    source = draft / "matched_tasks" / tid
    factory.batch.checked_payload(spec, source)
    for asset in spec["source"]["data"]:
        factory.recipes.valid_input(asset)
    oracle = factory.read(evidence / "oracle.json")
    projection = next(name for name in spec["files"] if name.startswith("benchmark/datasets/"))
    raw = (source / projection).read_bytes()
    columns = next(csv.reader(io.StringIO(raw.decode("utf-8"))))
    expected = factory.recipes.deterministic_oracle(
        raw, {"template": "regression", "columns": columns, "group": []}
    )
    if expected != oracle:
        raise ValueError("Independent rational oracle differs from the archived oracle")
    reference = evaluator.build_reference(tid, spec, source, expected, output, executor=runtime)
    receipt = factory.read(reference / "reference-receipt.json")
    verify_reference(receipt, tid, factory.recipe_key(spec), spec["expected_values"])
    controls = output / "controls"
    controls.mkdir()
    script = evidence / "eval_script.py"
    local_controls = factory.read(evidence / "evaluator-controls.json")
    if factory.batch.sha(script.read_bytes()) != local_controls["evaluator_sha256"]:
        raise ValueError("Evaluator checksum changed after local review")
    actual = evaluator.controls.validate(
        spec, source, script, reference, controls, oracle_rows=expected, executor=runtime
    )
    if not actual["passed"] or len(actual["controls"]) != 8:
        raise ValueError("Isolated evaluator controls failed")

    # Change a measured value while preserving table shape and the task specification.
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
    rows[1][1] = str(float(rows[1][1]) + 0.25)
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    perturbed = stream.getvalue().encode("utf-8")
    changed = factory.recipes.deterministic_oracle(
        perturbed, {"template": "regression", "columns": columns, "group": []}
    )
    if changed == expected:
        raise ValueError("Perturbation did not change the independent oracle")
    check = output / "dependency-check"
    fixture = check / "task"
    shutil.copytree(source, fixture)
    (fixture / projection).write_bytes(perturbed)
    config = {
        **spec,
        "files": {
            **spec["files"],
            projection: {
                "bytes": len(perturbed),
                "sha256": factory.batch.sha(perturbed),
            },
        },
    }
    moved = evaluator.build_reference(tid, config, fixture, changed, check, executor=runtime)
    changed_receipt = factory.read(moved / "reference-receipt.json")
    verify_reference(changed_receipt, tid, factory.recipe_key(config), config["expected_values"])
    if changed_receipt["runs"][0]["output_sha256"] == receipt["runs"][0]["output_sha256"]:
        raise ValueError("Reference output ignored the measured input perturbation")

    curator = output / "curator" / "matched_tasks" / tid
    shutil.copytree(source, curator)
    factory.atomic_json(curator / "task-manifest.json", spec)
    factory.atomic_json(curator / "reference-receipt.json", receipt)
    factory.atomic_json(curator / "evaluator-controls.json", actual)
    factory.atomic_json(curator / "input-dependence-receipt.json", changed_receipt)
    factory.atomic_json(curator / "benchmark/eval_programs/gold_results" / spec["output"], expected)
    factory.save_blob(curator / "eval_script.py", script.read_bytes())
    factory.save_blob(curator / "LICENSE.upstream", (evidence / "LICENSE.upstream").read_bytes())
    for name in spec["files"]:
        if name == "task_instruction.txt" or name.startswith("benchmark/datasets/"):
            factory.save_blob(
                output / "blinded" / "matched_tasks" / tid / name, (source / name).read_bytes()
            )
    return {
        "task_id": tid,
        "reference": "REFERENCE_VALIDATED",
        "evaluator": "PASS",
        "controls": 8,
        "input_dependence": "PASS",
        "stage_h": "QUEUE_ONLY",
        "candidate_sha256": factory.recipe_key(spec),
        "evaluator_sha256": actual["evaluator_sha256"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "_validate"))
    args = parser.parse_args()
    root = c.run_path("llm-science-04") / "reviewed-replay"
    os.umask(0o077)
    if not c.on_jed():
        parser.error("Use the Jed frontend or an allocated Jed worker")
    if args.action == "start":
        print(
            submit(
                root,
                "validate",
                [],
                2,
                worker_command=(os.sys.executable, "-m", "scripts.hpc.scitas_reviewed_replay"),
                minutes=12,
            )
        )
        return
    runtime = executor.assessed_apptainer(
        root, c.read(c.RUNS / "deployment-scitas.json")["apptainer"]
    )
    index = []
    for tid in TASKS:
        out = root / tid
        checkpoint = out / "report.json"
        if checkpoint.exists():
            report = c.read(checkpoint)
        else:
            try:
                report = reproduce(DELIVERY / "curator" / tid, out, runtime)
            except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as error:
                report = {"task_id": tid, "status": "NEEDS_REPAIR", "reason": str(error)[:240]}
            factory.atomic_json(checkpoint, report)
        index.append({**report, "slurm_job_id": os.environ["SLURM_JOB_ID"]})
    factory.atomic_json(root / "index.json", index)
    print(index)


if __name__ == "__main__":
    main()
