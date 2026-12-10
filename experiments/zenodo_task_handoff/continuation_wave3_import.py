"""Import historical jump and muscle-model validations with explicit evidence scopes."""

from pathlib import Path

from experiments.zenodo_task_handoff.continuation_import import (
    DETERMINISTIC_DIRECTORY,
    NOTEBOOK_DIRECTORY,
    _canonical,
    _indexed_rights,
    _load_deterministic,
    _sha,
)

DIVERSITY = {
    "force_platform_flight_time_impulse_jump_height_comparison": (
        "Compares flight-time, impulse and measured-trajectory estimators on one force trace."
    ),
    "prescribed_length_muscle_fiber_initial_value_model": (
        "Solves a fiber force-balance ODE under prescribed musculotendon shortening."
    ),
}

CASES = {
    "task_zenodo_22663_jump_height_estimators": {
        "method": "force_platform_flight_time_impulse_jump_height_comparison",
        "evidence_type": "REAL",
        "input_scope": "PHYSICAL_FORCE_PLATFORM_TRACE",
        "evidence_scope": "Jump-height calculations from a published physical force trace.",
        "attribution": "Marcos Duarte, Biomechanical analysis of vertical jumps, BMC.",
    },
    "task_zenodo_22668_ramp_shortening_response": {
        "method": "prescribed_length_muscle_fiber_initial_value_model",
        "evidence_type": "SYNTHETIC",
        "input_scope": "AUTHOR_WRITTEN_MECHANICAL_MODEL_CONFIGURATION",
        "evidence_scope": "Simulated muscle response from published author-written model inputs.",
        "attribution": "Marcos Duarte and Renato Watanabe, Muscle simulation, BMC.",
    },
}

MODEL_VARIANTS = (
    "task_zenodo_22668_hat_excitation_force_kinetics",
    "task_zenodo_22668_pulse_train_force_summation",
)


def _verify_input_rights(row, files):
    source_license = row["source_code_license"]
    if source_license["archived_spdx"] != "cc-by-4.0":
        raise ValueError("The recorded source-code license is not CC BY 4.0")
    notice_hash = _sha(files["LICENSE.upstream"])
    if source_license["sha256"] != notice_hash:
        raise ValueError("The source-code notice differs from the audited notice")
    evidence = []
    for asset in row["dataset"]["files"]:
        asset_rights = _indexed_rights(asset, int(row["source_notebook_id"]))
        filename = "benchmark/datasets/" + asset["filename"]
        if (
            asset_rights["notice_sha256"] != notice_hash
            or asset_rights["notice_text_class"] != "CC-BY-4.0"
            or asset["license"] != "CC-BY-4.0"
            or asset["license_url"] != source_license["url"]
            or not asset["url"].endswith(f"/{row['source_revision']}/{asset['source_path']}")
            or _sha(files[filename]) != asset["sha256"]
        ):
            raise ValueError(f"The recorded data grant does not bind to {asset['filename']}")
        evidence.append({"filename": asset["filename"], "sha256": asset["sha256"], **asset_rights})
    return evidence


def load(deterministic_directory=DETERMINISTIC_DIRECTORY, notebook_directory=NOTEBOOK_DIRECTORY):
    """Return verified task files and exclusion reasons from the mechanical task pool."""
    accepted = []
    excluded = [
        {
            "task_id": task,
            "status": "RELATED_MODEL_VARIANT_NOT_SELECTED",
            "retained": "task_zenodo_22668_ramp_shortening_response",
            "reason": "The same Hill-type constitutive model is already represented. These tests "
            "change the excitation protocol and report force summaries.",
        }
        for task in MODEL_VARIANTS
    ]
    for task, case in CASES.items():
        try:
            row, files = _load_deterministic(
                Path(deterministic_directory),
                task,
                "group-a",
                case["method"],
                Path(notebook_directory),
            )
            row["dataset"].update(
                input_scope=case["input_scope"],
                attribution=case["attribution"],
                verified_exact_input_rights=_verify_input_rights(row, files),
            )
            row["evidence_type"] = case["evidence_type"]
            row["evidence_scope"] = case["evidence_scope"]
            files["provenance.json"] = _canonical(row) + b"\n"
            accepted.append((row, files))
        except (OSError, KeyError, IndexError, ValueError, StopIteration) as error:
            excluded.append(
                {"task_id": task, "status": "INVALID_ARCHIVED_EVIDENCE", "reason": str(error)}
            )
    return accepted, excluded
