"""Export the checksum-verified intake-12 Stage G queue in private SCITAS storage."""

from __future__ import annotations

import os
from pathlib import Path

from scripts import zenodo_factory_evaluator as evaluator
from scripts import zenodo_scitas as campaign
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_stage_h as stage_h
from scripts.zenodo_promote_verified import verify_reference


def evidence(reports, signatures, accepted):
    seen = set()
    for path in reports:
        run = path.parent
        checkout = next(parent for parent in run.parents if parent.parent == campaign.ROOT.parent)
        if not path.is_relative_to(checkout / campaign.RUNS.relative_to(campaign.ROOT)):
            raise ValueError("Report is outside the SCITAS release")
        report = factory.read(path)
        checkpoint = factory.read(run / "checkpoint.json")
        if report["status"] != "SUPPLY_EXHAUSTED" or not report["slurm_job_id"]:
            raise ValueError("Campaign lacks terminal Slurm evidence")
        for task in report["tasks"]:
            task_id = task["task_id"]
            if task_id not in signatures or not stage_h.queueable(task, accepted):
                continue
            signature = task["dedup_signature"]
            if signatures[task_id] != signature:
                raise ValueError(f"Task signature changed for {task_id}")
            key = factory.recipe_key(signature)
            if key in seen:
                continue
            seen.add(key)
            attempt, imported = stage_h.locate_evidence(run, checkpoint, task_id)
            yield checkout, report["slurm_job_id"], attempt, imported


def verified_task(checkout, attempt, task):
    task_id = task["task_id"]
    package = attempt / "package"
    config, oracle, source = factory.verified_export(package, task_id)
    reference = factory.read(package / "evidence" / f"{task_id}.json")
    verify_reference(reference, task_id, factory.recipe_key(config), config["expected_values"])

    stage_g = task["stage_g"]
    controls_path = (checkout / stage_g["controls_receipt"]).resolve(strict=True)
    evaluator_path = (checkout / stage_g["evaluator_path"]).resolve(strict=True)
    if not all(
        path.is_relative_to(attempt / "evaluator") for path in (controls_path, evaluator_path)
    ):
        raise ValueError(f"Evaluator evidence is outside the task attempt for {task_id}")
    controls = factory.read(controls_path)
    script = evaluator_path.read_bytes()
    cases = controls["controls"]
    if (
        controls["task_id"] != task_id
        or controls["passed"] is not True
        or len(cases) != 8
        or len({case["name"] for case in cases}) != 8
        or any(
            type(case["expected"]) is not bool or case["observed"] is not case["expected"]
            for case in cases
        )
        or factory.batch.sha(script) != stage_g["evaluator_sha256"]
        or controls["evaluator_sha256"] != stage_g["evaluator_sha256"]
        or script.decode() != evaluator.generate(config, oracle)
    ):
        raise ValueError(f"Evaluator controls do not match the archived result for {task_id}")
    return config, oracle, source, script, controls, reference


def export(destination):
    root = factory.private_root(destination)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    inventory = campaign.RUNS / "factory/inventory-1000-01"
    replay = campaign.RUNS / "inventory-kuma-01"
    plan = factory.read(inventory / "plan.json")
    accepted = campaign.accepted(factory.read(campaign.DEFAULT_LEDGER))
    signatures = dict(plan["prior_stage_g"])
    reports = []
    for row in plan["prior_reports"]:
        report = Path(row["path"])
        if factory.batch.sha(report.read_bytes()) != row["sha256"]:
            raise ValueError("Prior Stage G report differs from the intake plan")
        reports.append(report)
    later = sorted(inventory.glob("wave-*/stage-g/report.json")) + [replay / "report.json"]
    for report in later:
        signatures.update(
            {
                task["task_id"]: task["dedup_signature"]
                for task in factory.read(report)["tasks"]
                if stage_h.queueable(task, accepted)
            }
        )
    index = []
    for checkout, job, attempt, imported in evidence(reports + later, signatures, accepted):
        task_id = imported["task_id"]
        config, oracle, source, script, controls, reference = verified_task(
            checkout, attempt, imported
        )
        curator = root / "curator" / "matched_tasks" / task_id
        solver = root / "blinded-inputs" / "matched_tasks" / task_id
        for name in sorted(config["files"]):
            content = (source / name).read_bytes()
            factory.save_blob(curator / name, content)
            if name == "task_instruction.txt" or name.startswith("benchmark/datasets/"):
                factory.save_blob(solver / name, content)
        factory.atomic_json(curator / "task-manifest.json", config)
        factory.atomic_json(curator / "evaluator-controls.json", controls)
        factory.atomic_json(curator / "reference-receipt.json", reference)
        factory.atomic_json(
            curator / "benchmark/eval_programs/gold_results" / config["output"], oracle
        )
        factory.save_blob(curator / "eval_script.py", script)
        index.append(
            {
                "task_id": task_id,
                "notebook_id": config["notebook_id"],
                "acceptance_status": "EVALUATOR_VALIDATED",
                "independent_solver": "NOT_RUN",
                "scientific_review": "PENDING",
                "candidate_sha256": factory.recipe_key(config),
                "evaluator_sha256": factory.batch.sha(script),
                "slurm_job_id": job,
                "source_release": checkout.name,
                "dedup_signature_sha256": factory.recipe_key(signatures[task_id]),
            }
        )
    if len(index) != len({factory.recipe_key(value) for value in signatures.values()}):
        raise ValueError("Some unique Stage G candidates were not exported")
    factory.atomic_json(root / "index.json", sorted(index, key=lambda row: row["task_id"]))
    with (root / "SHA256SUMS").open("x", encoding="utf-8") as stream:
        for file in sorted(root.rglob("*")):
            if file.is_file() and file.name != "SHA256SUMS":
                stream.write(f"{factory.batch.sha(file.read_bytes())}  {file.relative_to(root)}\n")
    return len(index)


if __name__ == "__main__":
    os.umask(0o077)
    path = campaign.ROOT / "experiments/runs/team-delivery-intake12/stage-g-release"
    print(f"verified_stage_g_exports={export(path)}")
