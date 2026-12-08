"""Complete CRC Stage G on Jed using the two archived reference replays."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_factory_evaluator as evaluator
from scripts import zenodo_factory_final as final
from scripts import zenodo_scitas as campaign
from scripts import zenodo_task_factory as factory
from scripts.hpc import executor
from scripts.hpc.scitas_crc_reproduction import ASSET_SHA, NOTEBOOK_ID, NOTEBOOK_SHA
from scripts.zenodo_promote_verified import verify_reference

TASK_ID = f"task_zenodo_{NOTEBOOK_ID}_crc_online_reproducibility"
PRIOR_JOB = "42588378"


def archived_reference(saved, config, receipt):
    candidates = [
        run
        for run in saved.parent.glob("docker-*")
        if (run / saved.name).is_file() and (run / saved.name).read_bytes() == saved.read_bytes()
    ]
    if len(candidates) != 1:
        raise ValueError("Expected one matching reference replay archive")
    reference = candidates[0]
    gold = (
        reference
        / "step2_executed"
        / config["task_id"]
        / "benchmark/eval_programs/gold_results"
        / config["output"]
    )
    if factory.batch.sha(gold.read_bytes()) != receipt["runs"][0]["output_sha256"]:
        raise ValueError("Archived gold checksum differs from the reference replay")
    return reference


def repair(prior_run, output):
    checkpoint = prior_run.parent.parent / "team-delivery-intake12/stage-g-crc/index.json"
    checkpoint_bytes = checkpoint.read_bytes()
    prior_task = next(
        row for row in factory.batch.parse_json(checkpoint_bytes) if row["task_id"] == TASK_ID
    )
    if (
        prior_task["slurm_job_id"] != PRIOR_JOB
        or prior_task["notebook_id"] != NOTEBOOK_ID
        or prior_task["reference"] != "REFERENCE_VALIDATED"
        or prior_task["evaluator"] != "NOT_RUN"
        or "single-column arity rule" not in prior_task["reason"]
    ):
        raise ValueError("Expected the archived CRC reference and export rejection")

    mirror = prior_run / "attempts" / TASK_ID / "state"
    task = mirror / "tasks" / TASK_ID
    status = factory.read(task / "state.json")
    config = factory.read(task / "manifest.json")
    saved = (mirror / status["receipt"]).resolve(strict=True)
    if (
        task not in saved.parents
        or config["notebook_id"] != NOTEBOOK_ID
        or config["source"]["notebook_sha256"] != NOTEBOOK_SHA
        or [asset["sha256"] for asset in config["source"]["data"]] != [ASSET_SHA]
        or not factory.recipes.BASENAME.fullmatch(config["output"])
        or config["expected_values"] != prior_task["expected_values"]
        or (config["atol"], config["rtol"]) != (factory.batch.ATOL, factory.batch.RTOL)
    ):
        raise ValueError("Archived CRC manifest differs from the pinned source or comparator")
    receipt = factory.read(saved)
    manifest_sha = factory.recipe_key(config)
    verify_reference(receipt, TASK_ID, manifest_sha, config["expected_values"])
    if (
        receipt["execution_backend"] != "apptainer"
        or receipt["isolation_probe"]["job_id"] != PRIOR_JOB
    ):
        raise ValueError("Archived reference does not match the assessed Jed allocation")
    reference = archived_reference(saved, config, receipt)

    attempt = output / "attempts" / TASK_ID
    package = attempt / "package"
    factory.export(
        mirror,
        SimpleNamespace(output=package, id=None, task=TASK_ID, action="export", incremental=False),
    )
    config, oracle, files = factory.verified_export(package, TASK_ID)
    archived_oracle = prior_run / "reviewed" / "crc_online_reproducibility" / "oracle"
    if oracle != factory.read(archived_oracle) or factory.recipe_key(config) != manifest_sha:
        raise ValueError("Exported candidate or oracle differs from the CRC archive")

    policy = factory.read(prior_run.parent / "deployment-scitas.json")["apptainer"]
    runtime = executor.assessed_apptainer(output, policy)
    if {**runtime.probe, "job_id": PRIOR_JOB} != receipt["isolation_probe"]:
        raise ValueError("Evaluator runtime assessment differs from the archived reference")
    eval_root = attempt / "evaluator"
    evaluation = eval_root / TASK_ID
    script = evaluation / "eval_script.py"
    factory.save_blob(script, evaluator.generate(config, oracle).encode())
    factory.save_blob(evaluation / "reference" / saved.name, saved.read_bytes())
    controls_dir = evaluation / "controls"
    controls_dir.mkdir()
    checks = evaluator.controls.validate(
        config, files, script, reference, controls_dir, oracle_rows=oracle, executor=runtime
    )
    stage_g = {
        "task_id": TASK_ID,
        "evaluator_kind": "FACTORY_DETERMINISTIC",
        "evaluator_sha256": checks["evaluator_sha256"],
        "controls": len(checks["controls"]),
        "passed": checks["passed"],
        "evaluator_path": str(script.relative_to(campaign.ROOT)),
        "controls_receipt": str(
            (controls_dir / "evaluator-controls.json").relative_to(campaign.ROOT)
        ),
    }
    factory.atomic_json(eval_root / "evaluator-summary.json", {"results": [stage_g]})
    signature = final.candidate_signature(
        config, oracle, (files / "task_instruction.txt").read_text(encoding="utf-8")
    )
    passed = stage_g["passed"] and stage_g["controls"] == 8
    return {
        "status": "VALIDATED" if passed else "VALIDATION_INCOMPLETE",
        "slurm_job_id": os.environ["SLURM_JOB_ID"],
        "pipeline_sha256": campaign.code_signature(),
        "adapter_sha256": campaign.sha(Path(__file__).read_bytes()),
        "runtime_boundary": runtime.probe,
        "original_reference": {
            "status": "REUSED_VERIFIED_REFERENCE",
            "slurm_job_id": PRIOR_JOB,
            "checkpoint_sha256": campaign.sha(checkpoint_bytes),
            "receipt_sha256": campaign.sha(saved.read_bytes()),
            "output_sha256": checks["reference_sha256"],
            "manifest_sha256": manifest_sha,
        },
        "tasks": [
            {
                "task_id": TASK_ID,
                "notebook_id": NOTEBOOK_ID,
                "reference": "REFERENCE_VALIDATED",
                "evaluator": "PASS" if passed else "FAIL",
                "stage_g": stage_g,
                "expected_values": config["expected_values"],
                "dedup_signature": {
                    key: signature[key]
                    for key in ("dataset_hashes", "oracle_fingerprint", "semantic_fingerprint")
                },
                "acceptance_status": "EVALUATOR_VALIDATED" if passed else "REFERENCE_VALIDATED",
                "independent_solver": "NOT_RUN",
            }
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not campaign.on_jed() or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("CRC Stage G repair requires a Jed Slurm allocation")
    prior_run = args.prior_run.resolve(strict=True)
    if prior_run.is_relative_to(campaign.ROOT):
        raise ValueError("Run the repair from a separate pinned release")
    os.umask(0o077)
    output = factory.private_root(args.output)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        report = repair(prior_run, output)
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        factory.atomic_json(
            output / "report.json",
            {"status": "BLOCKED", "reason": str(exc) or type(exc).__name__, "task_id": TASK_ID},
        )
        raise
    factory.atomic_json(output / "report.json", report)
    print(report["status"], TASK_ID, output / "report.json")
    return int(report["status"] != "VALIDATED")


if __name__ == "__main__":
    raise SystemExit(main())
