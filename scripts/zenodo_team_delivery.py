"""Build private, checksum-pinned curator and blinded exports of accepted tasks."""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

from scripts import zenodo_accepted_inventory as inventory
from scripts import zenodo_factory_final as final
from scripts import zenodo_task_factory as factory
from scripts.zenodo_promote_verified import verify_reference, verify_solver


def verified_task(record, package):
    task_id = record["task_id"]
    if record["batch"] == "pilot":
        config, oracle, source = final.load_candidate(package, task_id)
        reference = package / "evidence" / f"{config['notebook_id']}-reference.json"
        reference_manifest = factory.batch.sha((package / "candidates.json").read_bytes())
    else:
        config, oracle, source = factory.verified_export(package, task_id)
        reference = package / "evidence" / f"{task_id}.json"
        reference_manifest = factory.recipe_key(config)
    candidate_sha = factory.recipe_key(config)
    expected_values = config["expected_values"]
    verify_reference(factory.read(reference), task_id, reference_manifest, expected_values)

    validation = record["validation"]
    controls_path = factory.ROOT / validation["evaluator_receipt"]
    solver_path = factory.ROOT / validation["solver_receipt"]
    controls = factory.read(controls_path)
    evaluator = (controls_path.parent.parent / "eval_script.py").read_bytes()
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
        or controls["evaluator_sha256"] != factory.batch.sha(evaluator)
        or validation["oracle_fingerprint"] != final.oracle_fingerprint(oracle)
    ):
        raise ValueError(f"Evaluator or oracle differs from acceptance evidence for {task_id}")
    solver = factory.read(solver_path)
    verify_solver(solver, task_id, candidate_sha, expected_values)
    submission = solver["attempts"][-1]["verification"]
    report = {
        "acceptance_status": record["acceptance_status"],
        "candidate_sha256": candidate_sha,
        "reference": factory.read(reference)["status"],
        "stage_g": {"passed": True, "controls": len(cases)},
        "stage_h": {
            "historical_status": solver["status"],
            "historical_workspace_check": solver["isolation_probe"]["isolation_verified"],
            "attempts": len(solver["attempts"]),
            "compared_values": submission["oracle_check"]["compared_values"],
            "output_sha256": submission["output_sha256"],
        },
        "historical_receipts_sha256": {
            kind: factory.batch.sha(path.read_bytes())
            for kind, path in (
                ("reference", reference),
                ("evaluator", controls_path),
                ("solver", solver_path),
            )
        },
    }
    return config, oracle, source, evaluator, controls, report


def export(destination):
    root = factory.private_root(destination)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    curator = root / "curator"
    blinded = root / "solver"
    accepted = inventory.build_inventory()["tasks"]
    ledger = factory.read(inventory.LEDGER)
    if len(accepted) != len({row["task_id"] for row in accepted}):
        raise ValueError("Historical acceptance ledger contains duplicate accepted IDs")

    blinded_count = 0
    for record in accepted:
        task_id = record["task_id"]
        config, oracle, source, evaluator, controls, report = verified_task(
            record, inventory.PACKAGES[record["batch"]]
        )
        task = curator / "matched_tasks" / task_id
        public = blinded / "matched_tasks" / task_id
        can_prepare = record["training_permission_status"] == "ELIGIBLE_PENDING_REVIEW"
        for name in sorted(config["files"]):
            is_input = name == "task_instruction.txt" or re.fullmatch(
                r"benchmark/datasets/[A-Za-z0-9_][A-Za-z0-9_.-]{0,65}", name
            )
            if not is_input and name != "gold_program.py":
                raise ValueError(f"Unexpected task artifact for {task_id}")
            data = (source / name).read_bytes()
            factory.save_blob(task / name, data)
            if can_prepare and is_input:
                factory.save_blob(public / name, data)
        blinded_count += can_prepare
        factory.atomic_json(task / "task-manifest.json", config)
        factory.atomic_json(task / "provenance.json", record)
        factory.atomic_json(task / "verification.json", report)
        factory.atomic_json(task / "evaluator-controls.json", controls)
        factory.save_blob(task / "eval_script.py", evaluator)
        factory.atomic_json(
            task / "benchmark" / "eval_programs" / "gold_results" / config["output"], oracle
        )

    factory.atomic_json(curator / "acceptance-ledger.json", ledger)
    result = {
        "status": "PRIVATE_EXPORT_PREPARED",
        "final_accepted": len(accepted),
        "blinded_prepared": blinded_count,
        "independent_solves_this_export": "NOT_RUN",
        "source_ledger_sha256": factory.batch.sha(inventory.LEDGER.read_bytes()),
    }
    factory.atomic_json(root / "summary.json", result)
    with (root / "SHA256SUMS").open("x", encoding="utf-8") as stream:
        for tree in (curator, blinded):
            for file in sorted(tree.rglob("*")):
                if file.is_file():
                    path = file.relative_to(root).as_posix()
                    stream.write(f"{factory.batch.sha(file.read_bytes())}  {path}\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    print(export(args.destination))


if __name__ == "__main__":
    main()
