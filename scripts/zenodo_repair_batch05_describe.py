"""Repair the ambiguous batch-05 describe task and prepare a fresh candidate.

Background
----------
``task_zenodo_22604_model_53ec7a5710`` (batch-05) summarized a *two*-column
input with the single-column ``describe`` template. The independent oracle and
the gold program both used only the first column, but the instruction listed
two columns ("Use columns knee_angle_r, vas_int_r"). A blinded solver could
not know the output width or which column to summarize, so Stage H recorded
``SOLVE_FAILED`` and the task was held at ``EVALUATOR_VALIDATED`` (never in the
accepted count).

This script does two things, both deterministic and offline except the Docker
reference runs:

1. Invalidates the affected validation evidence by writing an explicit
   invalidation record that names the ambiguity and the structural fix
   (``recipes.require_column_arity`` now rejects a two-column describe).
2. Prepares a fresh, independent candidate
   ``task_zenodo_22604_knee_angle_describe`` that describes exactly one column
   (``knee_angle_r``) with an unambiguous instruction and explicit output
   structure, then validates it with two network-disabled Docker reference
   runs against the independent exact-rational oracle plus a rejected
   SYNTHETIC negative control.

The corrected candidate reuses the checksum-pinned projected dataset already
committed under the old task's ``benchmark/datasets/`` (the raw ``.mot`` blob
is gitignored and absent in this checkout). The projection, licensing and
provenance are copied verbatim from the original candidate record.

Run:  python scripts/zenodo_repair_batch05_describe.py
"""

from __future__ import annotations

import copy
import json
import subprocess
import time
from pathlib import Path
from tempfile import mkdtemp

from scripts import zenodo_d3_batch as batch
from scripts import zenodo_factory_recipes as recipes

ROOT = Path(__file__).resolve().parent.parent
BATCH05 = ROOT / "experiments/zenodo_d3_factory/batch-05"
OLD_TASK = "task_zenodo_22604_model_53ec7a5710"
NEW_SLUG = "knee_angle_describe"
RUN_ROOT = ROOT / "experiments/runs/repair_batch05_describe"

# The projected, checksum-pinned dataset committed with the original task.
PROJECTED = BATCH05 / "matched_tasks" / OLD_TASK / "benchmark/datasets/vas_int_r.mot"
PROJECTED_SHA = "3b37d2ee6f45be4e23a4012d3741bf0de20591f0a4084bf7679c6c865dd89947"


def load_old_candidate():
    return json.loads((BATCH05 / "candidates.json").read_text())[OLD_TASK]


def corrected_recipe(old):
    """A single-column describe recipe with verbatim provenance from the old task."""
    source = old["source"]
    data = copy.deepcopy(source["data"][0])
    # Keep only the column the corrected describe actually summarizes.
    data["projection"]["mapping"] = {"knee_angle_r": "knee_angle_r"}
    return {
        "id": old["notebook_id"],
        "notebook_sha256": source["notebook_sha256"],
        "slug": NEW_SLUG,
        "cells": source["cells"],
        "template": "describe",
        "metric": "describe",
        "group": [],
        "columns": ["knee_angle_r"],
        "output": f"{NEW_SLUG}.json",
        "question": (
            "Summarize the right knee flexion angle (degrees) over the "
            "published OpenSim simulation samples."
        ),
        "title": "Describe of knee_angle_r",
        "inputs": [data],
        "domain": "Biomechanics",
        "synthesis": old["synthesis"],
        "scientific_relation": old.get("scientific_relation", "DERIVED_SUBTASK"),
        "oracle_method": old["oracle_method"],
        "output_schema": {"key": [], "values": recipes.metric_names({"template": "describe"})},
    }


def build_candidate(recipe):
    """Generate instruction/gold/oracle from the committed projected dataset.

    The projected table is already comma-delimited with the right header, so
    the recipe references it directly (no re-projection); this keeps the
    corrected candidate byte-identical to the reviewed input bytes.
    """
    projected = PROJECTED.read_bytes()
    if batch.sha(projected) != PROJECTED_SHA:
        raise SystemExit("Committed projected dataset hash changed; aborting repair")
    direct = dict(recipe)
    direct["inputs"] = [{"filename": "vas_int_r.mot"}]
    instruction, reference, oracle, datasets = recipes.deterministic_files(
        direct, {"vas_int_r.mot": projected}
    )
    return instruction, reference, oracle, datasets


def stage_payload(instruction, reference, datasets, destination):
    task = destination / f"task_zenodo_{22604}_{NEW_SLUG}"
    (task / "benchmark/datasets").mkdir(parents=True)
    (task / "pred_results").mkdir()
    (task / "task_instruction.txt").write_bytes(instruction)
    (task / "gold_program.py").write_bytes(reference)
    for name, data in datasets.items():
        (task / "benchmark/datasets" / name).write_bytes(data)
    return task


def docker_reference(task_dir, output, oracle, expected_values):
    """Two isolated runs + a negative control, mirroring execute_reference."""
    command = batch.docker_command(task_dir, output)
    runs = []
    previous = None
    for _ in range(2):
        started = time.monotonic()
        completed = subprocess.run(command, capture_output=True, timeout=40, check=False)
        if completed.returncode:
            raise SystemExit(
                f"Docker exited {completed.returncode}: "
                f"{completed.stderr.decode(errors='replace')[-400:]}"
            )
        report = batch.parse_json(completed.stdout)
        prediction = report["output"].encode("utf-8")
        rows = batch.parse_json(prediction)
        check = batch.verify_rows(
            "task_zenodo_22604_" + NEW_SLUG,
            rows,
            oracle,
            config={"expected_rows": len(oracle)},
        )
        if not check["passed"] or sum(len(r["values"]) for r in rows) != expected_values:
            raise SystemExit(f"Corrected candidate failed the independent oracle: {check}")
        if previous is not None and prediction != previous:
            raise SystemExit("Reference reruns produced different output bytes")
        previous = prediction
        runs.append(
            {
                "elapsed_seconds": round(time.monotonic() - started, 6),
                "exit_code": completed.returncode,
                "python": report["python"],
                "output_sha256": batch.sha(prediction),
                "check": check,
            }
        )
    # Negative control: perturb the first value beyond tolerance; must be rejected.
    wrong = copy.deepcopy(oracle)
    first = wrong[0]["values"][0]
    wrong[0]["values"][0] += max(0.01, 10 * (batch.ATOL + batch.RTOL * abs(first)))
    negative = batch.verify_rows(
        "task_zenodo_22604_" + NEW_SLUG, wrong, oracle, config={"expected_rows": len(oracle)}
    )
    if negative["passed"]:
        raise SystemExit("A deliberately altered value passed the oracle")
    return runs, {"evidence_type": "SYNTHETIC", **negative}, previous


def write_invalidation():
    record = {
        "invalidated_task": OLD_TASK,
        "batch": "batch-05",
        "reason": (
            "AMBIGUOUS_INSTRUCTION: the describe instruction named two columns "
            "(knee_angle_r, vas_int_r) but the single-column describe template, "
            "its independent oracle and the gold program all summarized only the "
            "first column. A blinded solver could not infer the output width or "
            "intended column, so Stage H recorded SOLVE_FAILED."
        ),
        "structural_fix": (
            "recipes.require_column_arity now rejects a describe/summary recipe "
            "with other than one column (and the relational templates with other "
            "than two), so this ambiguity can no longer be synthesized."
        ),
        "evidence_status": "INVALIDATED",
        "superseded_by": f"task_zenodo_22604_{NEW_SLUG}",
        "note": (
            "The original candidate files are preserved as an audit record. Its "
            "reference and evaluator evidence no longer substantiate acceptance; "
            "the task remains EVALUATOR_VALIDATED (never FINAL_ACCEPTED)."
        ),
    }
    out = BATCH05 / "evidence" / f"{OLD_TASK}.INVALIDATED.json"
    out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return out


def main():
    old = load_old_candidate()
    recipe = corrected_recipe(old)
    instruction, reference, oracle, datasets = build_candidate(recipe)
    expected_values = sum(len(row["values"]) for row in oracle)

    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    work = Path(mkdtemp(dir=RUN_ROOT, prefix="candidate-"))
    task_dir = stage_payload(instruction, reference, datasets, work)
    runs, negative, prediction = docker_reference(
        task_dir, recipe["output"], oracle, expected_values
    )

    invalidation = write_invalidation()
    evidence = {
        "task_id": f"task_zenodo_22604_{NEW_SLUG}",
        "notebook_id": 22604,
        "supersedes": OLD_TASK,
        "status": "REFERENCE_VALIDATED",
        "evidence_type": "TESTED_REAL",
        "template": "describe",
        "columns": ["knee_angle_r"],
        "expected_rows": len(oracle),
        "expected_values": expected_values,
        "image": batch.IMAGE,
        "absolute_tolerance": batch.ATOL,
        "relative_tolerance": batch.RTOL,
        "dataset_sha256": PROJECTED_SHA,
        "instruction_sha256": batch.sha(instruction),
        "gold_program_sha256": batch.sha(reference),
        "output_sha256": batch.sha(prediction),
        "oracle": oracle,
        "runs": runs,
        "negative_control": negative,
        "instruction_text": instruction.decode("utf-8"),
    }
    evidence_path = BATCH05 / "evidence" / f"task_zenodo_22604_{NEW_SLUG}.json"
    evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "invalidated": str(invalidation.relative_to(ROOT)),
                "new_candidate_evidence": str(evidence_path.relative_to(ROOT)),
                "reference_runs": len(runs),
                "values_checked": expected_values * len(runs),
                "negative_control_rejected": not negative["passed"],
                "status": evidence["status"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
