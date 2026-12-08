"""Prepare private, hash-pinned Stage H inputs without starting a solver."""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

from scripts import zenodo_factory_creation as creation
from scripts import zenodo_factory_evaluator as evaluator
from scripts import zenodo_scitas as campaign
from scripts import zenodo_task_factory as factory
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_promote_verified import verify_reference


def queueable(task, accepted):
    return (
        task["evaluator"] == "PASS"
        and task["reference"] == "REFERENCE_VALIDATED"
        and task["task_id"] not in accepted
        and "duplicate_of" not in task
        and task.get("source_evidence_type") != "SYNTHETIC"
        and task.get("category") not in {"Completion", "Correction"}
    )


def locate_evidence(run, checkpoint, task_id):
    for key, entry in checkpoint["imports"].items():
        row = next(
            (p for p in entry["result"]["candidates"] if p["task_id"] == task_id),
            None,
        )
        if not row or row["evaluator"] != "PASS":
            continue
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            raise ValueError("Invalid worker source key")
        for receipt in (run / "workers" / key).glob("attempt-*/result.json"):
            if not receipt.is_symlink() and campaign.sha(receipt.read_bytes()) == entry["sha256"]:
                campaign.verify_manifest(receipt.parent, entry["result"]["files"])
                return receipt.parent, row
    raise ValueError(f"Missing imported worker receipt for {task_id}")


def verified_stage_g(attempt, task):
    task_id = task["task_id"]
    package = attempt / "package"
    config, oracle, _ = factory.verified_export(package, task_id)
    candidate_sha = factory.recipe_key(config)
    verify_reference(
        factory.read(package / "evidence" / f"{task_id}.json"),
        task_id,
        candidate_sha,
        config["expected_values"],
    )
    stage_g = task["stage_g"]
    control = campaign.private_path(campaign.ROOT / stage_g["controls_receipt"])
    script = campaign.private_path(campaign.ROOT / stage_g["evaluator_path"])
    if not all(path.is_relative_to(attempt / "evaluator") for path in (control, script)):
        raise ValueError("Stage G artifact is outside the candidate attempt")
    receipt = factory.read(control)
    controls = receipt["controls"]
    if (
        receipt["task_id"] != task_id
        or receipt["passed"] is not True
        or len(controls) != 8
        or len({row["name"] for row in controls}) != 8
        or any(type(row["expected"]) is not bool or row["observed"] is not row["expected"]
               for row in controls)
        or campaign.sha(script.read_bytes()) != stage_g["evaluator_sha256"]
        or receipt["evaluator_sha256"] != stage_g["evaluator_sha256"]
        or script.read_text() != evaluator.generate(config, oracle)
    ):
        raise ValueError("Stage G evaluator or controls differ from the imported evidence")
    return package, candidate_sha


def prepare(run, destination, *, exclude_ids=()):
    if destination.is_relative_to(run) or run.is_relative_to(destination):
        raise ValueError("Use a private destination separate from curator attempt directories")
    acceptance = campaign.accepted(factory.read(campaign.DEFAULT_LEDGER))
    with _CampaignLock(run / "coordinator"), _CampaignLock(destination / "prepare"):
        report = factory.read(run / "report.json")
        if report["status"] == "RUNNING":
            raise ValueError("The Stage G report has not reached a terminal state")
        checkpoint = factory.read(run / "checkpoint.json")
        entries = []
        for task in report["tasks"]:
            if task["task_id"] in exclude_ids or not queueable(task, acceptance):
                continue
            task_id = task["task_id"]
            attempt, imported = locate_evidence(run, checkpoint, task_id)
            package, candidate_sha = verified_stage_g(attempt, imported)
            staging = destination / "inputs" / task_id
            creation.export_solver(package, staging, [task_id])
            public = staging / task_id
            entries.append({
                "task_id": task_id,
                "candidate_sha256": candidate_sha,
                "evaluator_sha256": imported["stage_g"]["evaluator_sha256"],
                "public_directory": public.relative_to(destination).as_posix(),
                "public_files": campaign.manifest(
                    public, [p for p in public.rglob("*") if p.is_file()]
                ),
                "solver": "NOT_RUN",
                "scientific_review": "PENDING",
            })
        output = {
            "status": "AWAITING_INDEPENDENT_SOLVER_APPROVAL",
            "campaign": run.name,
            "prepared": len(entries),
            "inputs": entries,
        }
        factory.atomic_json(destination / "curator-queue.json", output)
        return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--exclude-id", action="append", default=[])
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", args.campaign):
        parser.error("Invalid SCITAS campaign name")
    os.umask(0o077)
    result = prepare(
        campaign.private_path(campaign.RUNS / args.campaign),
        campaign.private_path(args.destination),
        exclude_ids=set(args.exclude_id),
    )
    print(f"{result['status']} prepared={result['prepared']}")


if __name__ == "__main__":
    main()
