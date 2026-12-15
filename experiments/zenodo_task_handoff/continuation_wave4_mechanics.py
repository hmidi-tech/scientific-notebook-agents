"""Import verified Docker evidence for force-platform energetics and muscle equilibrium."""

import json
from pathlib import Path

from experiments.zenodo_task_handoff.continuation_import import (
    NOTEBOOK_DIRECTORY,
    SIBLING,
    _canonical,
    _load_task,
    _sha,
)
from experiments.zenodo_task_handoff.continuation_wave3_import import _verify_input_rights

DETERMINISTIC_03 = SIBLING / ".local/mass-candidate-1000-01/deterministic-03"
INDEX_SHA256 = "b776135b2792095b2ee32556bb5d352622bdd51f55811b5b91cd7d6dc33043bc"

DIVERSITY = {
    "force_platform_phase_work_energy_integration": (
        "Uses the velocity sign transition to segment movement and integrates mechanical power "
        "within both phases. The earlier jump-height task estimates maximum height."
    ),
    "isometric_muscle_tendon_force_balance_root": (
        "Finds the fixed-length steady-state force balance for each configuration. The earlier "
        "shortening task solves a transient initial-value problem."
    ),
}

CASES = {
    "task_zenodo_22663_countermovement_phase_energetics": {
        "method": "force_platform_phase_work_energy_integration",
        "evidence_type": "REAL",
        "input_scope": "PHYSICAL_FORCE_PLATFORM_TRACE",
        "evidence_scope": "Phase energetics from a published physical force trace.",
        "attribution": "Marcos Duarte, Biomechanical analysis of vertical jumps, BMC.",
    },
    "task_zenodo_22668_isometric_equilibrium": {
        "method": "isometric_muscle_tendon_force_balance_root",
        "evidence_type": "SYNTHETIC",
        "input_scope": "AUTHOR_WRITTEN_MECHANICAL_MODEL_CONFIGURATION",
        "evidence_scope": "Steady-state model predictions from published author-written inputs.",
        "attribution": "Marcos Duarte and Renato Watanabe, Muscle simulation, BMC.",
    },
}


def _verified_task(directory, notebook_directory, task, case, index):
    candidate = directory / task / "curator/matched_tasks" / task
    validated = directory / "validated" / task
    curator = validated / "curator/matched_tasks" / task
    gold = "benchmark/eval_programs/gold_results/" + index["output"]
    if _sha((candidate / gold).read_bytes()) != index["gold_results_sha256"]:
        raise ValueError("The archived independent output differs from the validation index")

    def read(name):
        return ((candidate if name == gold else curator) / name).read_bytes()

    row, files = _load_task(
        read,
        task,
        case["method"],
        notebook_directory,
        {
            "source_run_group": "deterministic-03",
            "source_run_index_sha256": INDEX_SHA256,
            "source_run_index_row": index,
        },
        directory / "validated",
    )
    receipts = row["validation_receipt"]
    if (
        receipts["reference"]["manifest_sha256"] != index["candidate_sha256"]
        or receipts["evaluator_controls"]["evaluator_sha256"] != index["evaluator_sha256"]
        or len(receipts["evaluator_controls"]["controls"]) != index["controls"]
    ):
        raise ValueError("The Docker and evaluator receipts do not match the validation index")

    row["dataset"].update(
        input_scope=case["input_scope"],
        attribution=case["attribution"],
        verified_exact_input_rights=_verify_input_rights(row, files),
    )
    row["evidence_type"] = case["evidence_type"]
    row["evidence_scope"] = case["evidence_scope"]
    files["provenance.json"] = _canonical(row) + b"\n"
    return row, files


def load(deterministic_directory=DETERMINISTIC_03, notebook_directory=NOTEBOOK_DIRECTORY):
    """Return verified historical evidence and exclusions without running task code."""
    directory = Path(deterministic_directory)
    notebook_directory = Path(notebook_directory)
    accepted = []
    excluded = [
        {
            "task_id": "task_zenodo_22668_thelen_constitutive_curves",
            "status": "RELATED_MODEL_COMPONENTS_NOT_SELECTED",
            "reason": "The task tabulates constituent equations already used by the retained "
            "shortening and equilibrium tasks. It adds no state inference or physical estimate.",
        }
    ]
    try:
        payload = (directory / "index.json").read_bytes()
        if _sha(payload) != INDEX_SHA256:
            raise ValueError("The historical validation index differs from the audited bytes")
        entries = {row["task_id"]: row for row in json.loads(payload)["tasks"]}
    except (OSError, KeyError, ValueError) as error:
        excluded.extend(
            {"task_id": task, "status": "SOURCE_ARCHIVE_UNAVAILABLE", "reason": str(error)}
            for task in CASES
        )
        return accepted, excluded

    for task, case in CASES.items():
        try:
            accepted.append(
                _verified_task(directory, notebook_directory, task, case, entries[task])
            )
        except (OSError, KeyError, IndexError, ValueError, StopIteration) as error:
            excluded.append(
                {"task_id": task, "status": "INVALID_ARCHIVED_EVIDENCE", "reason": str(error)}
            )
    return accepted, excluded
