"""Import offline Docker receipts for two distinct model-evaluation calculations."""

import csv
import io
import json
from pathlib import Path

from experiments.zenodo_task_handoff.continuation_import import (
    DETERMINISTIC_DIRECTORY,
    NOTEBOOK_DIRECTORY,
    SIBLING,
    VALIDATED,
    _canonical,
    _load_deterministic,
    _sha,
    _verify_photon_data,
)

CLIMATE = "task_zenodo_4256_climate_baselines"
OCCUPANCY = "task_zenodo_7820_simulation_expected_occupancy"
CLIMATE_METHOD = "emulator_signed_bias_centered_error_decomposition"
OCCUPANCY_METHOD = "irregular_arrival_prior_predictive_occupancy"
BATCH_SHA256 = "11addb52984d304cc0ddfdf65f8287556be54e7d1a9a078f190969ab9bf00b1c"

DIVERSITY = {
    CLIMATE_METHOD: "Separates signed error from the centered second moment in test scores.",
    OCCUPANCY_METHOD: (
        "Propagates the fixed prior over irregular observed arrival times to compute expected "
        "event counts. The earlier forward-backward method re-estimates emission parameters."
    ),
}


def _climate_projections(manifest, files, cache):
    projections = []
    for asset in manifest["source"]["data"]:
        name = f"benchmark/datasets/{asset['filename']}"
        source = (cache / "inputs" / asset["sha256"]).read_bytes()
        if (
            _sha(source) != asset["sha256"]
            or len(source) != asset["bytes"]
            or asset["license"] != "MIT"
            or not asset["rights_scope"]
            or not asset["attribution"]
            or not asset["license_url"].endswith(f"/{manifest['source']['commit']}/License")
        ):
            raise ValueError(f"Dataset license or original input hash does not match: {name}")
        original = csv.DictReader(io.StringIO(source.decode()))
        delivered = csv.DictReader(io.StringIO(files[name].decode()))
        mapping = asset["projection"]["mapping"]
        if delivered.fieldnames != list(mapping) or list(delivered) != [
            {key: row[value] for key, value in mapping.items()} for row in original
        ]:
            raise ValueError(f"Validated task input differs from the declared projection: {name}")
        projections.append({**asset, "projected_sha256": _sha(files[name])})
    return projections


def _climate_candidate(sibling, notebook_directory):
    batch = sibling / "experiments/zenodo_d3_factory/batch-02"
    validation = sibling / "experiments/runs/evaluator_stageG_batch-02" / f"{CLIMATE}-vuhrhwvb"
    cache = sibling / "data/raw/zenodo-task-factory-phase2"
    batch_bytes = (batch / "candidates.json").read_bytes()
    if _sha(batch_bytes) != BATCH_SHA256:
        raise ValueError("The historical climate candidate index differs from the audited bytes")
    manifest = json.loads(batch_bytes)[CLIMATE]
    source = manifest["source"]
    candidate = batch / "matched_tasks" / CLIMATE
    reference_bytes = (validation / "reference/reference-receipt.json").read_bytes()
    controls_bytes = (validation / "controls/evaluator-controls.json").read_bytes()
    reference = json.loads(reference_bytes)
    controls = json.loads(controls_bytes)
    gold_name = "benchmark/eval_programs/gold_results/" + manifest["output"]
    gold = (validation / "reference/step2_executed" / CLIMATE / gold_name).read_bytes()
    oracle = validation / "controls/positive_independent/pred_results" / manifest["output"]
    oracle_bytes = oracle.read_bytes()
    evaluator = (validation / "eval_script.py").read_bytes()
    statuses = {control["name"]: control for control in controls["controls"]}
    gold_hash = _sha(gold)
    normalized_gold = _sha(_canonical(json.loads(gold)))
    if (
        any(receipt["task_id"] != CLIMATE for receipt in (manifest, reference, controls))
        or reference["manifest_sha256"] != _sha(_canonical(manifest))
        or reference["status"] != "REFERENCE_VALIDATED"
        or reference["docker_argv"][:2] != ["docker", "run"]
        or "--network=none" not in reference["docker_argv"]
        or "@sha256:" not in reference["image"]
        or reference["image"] not in reference["docker_argv"]
        or len(reference["runs"]) != 2
        or not all(
            run["exit_code"] == 0
            and run["check"]["passed"]
            and run["check"]["compared_values"] == manifest["expected_values"]
            and run["output_sha256"] == gold_hash
            and run["normalized_rows_sha256"] == normalized_gold
            for run in reference["runs"]
        )
        or reference["negative_control"]["passed"]
        or controls["reference_sha256"] != gold_hash
        or controls["evaluator_sha256"] != _sha(evaluator)
        or controls["image"] != reference["image"]
        or not controls["passed"]
        or not statuses["positive_independent"]["observed"]
        or statuses["SYNTHETIC_altered_value"]["observed"]
        or not all(
            c["exit_code"] == 0 and c["expected"] is c["observed"] for c in controls["controls"]
        )
        or json.loads(oracle_bytes)
        != json.loads((cache / "tasks" / CLIMATE / "oracle.json").read_bytes())
    ):
        raise ValueError("Climate reference, independent oracle or evaluator evidence is invalid")

    files = {name: (candidate / name).read_bytes() for name in manifest["files"]}
    if not all(
        _sha(files[name]) == receipt["sha256"] and len(files[name]) == receipt["bytes"]
        for name, receipt in manifest["files"].items()
    ):
        raise ValueError("Climate task inputs or reference source differ from the bound manifest")
    datasets = _climate_projections(manifest, files, cache)
    notebook = (notebook_directory / (source["notebook_sha256"] + ".ipynb")).read_bytes()
    code_license = source["code_license"]
    notice = (cache / "licenses" / code_license["sha256"]).read_bytes()
    if _sha(notebook) != source["notebook_sha256"] or _sha(notice) != code_license["sha256"]:
        raise ValueError("The source notebook or its separate code license changed")
    cells = json.loads(notebook)["cells"]
    computation = {"method": CLIMATE_METHOD}
    row = {
        "task_id": CLIMATE,
        "source_notebook_id": str(manifest["notebook_id"]),
        "notebook_sha256": source["notebook_sha256"],
        "source_notebook_url": source["notebook"],
        "source_revision": source["commit"],
        "source_cells": source["cells"],
        "source_cells_sha256": {
            str(index): _sha("".join(cells[index]["source"]).encode()) for index in source["cells"]
        },
        "source_code_license": code_license,
        "dataset": {"files": datasets, "input_scope": "PUBLISHED_SIMULATION_SCORE_SUMMARIES"},
        "evidence_type": "SYNTHETIC",
        "evidence_scope": "Analysis of published emulator scores evaluated on simulated climate.",
        "zenodo_record_ids": [],
        "normalized_scientific_method": computation,
        "task_fingerprint": _sha(
            _canonical(
                {
                    "method": CLIMATE_METHOD,
                    "input_sha256": sorted(row["projected_sha256"] for row in datasets),
                }
            )
        ),
        "validation": VALIDATED,
        "validation_receipt": {
            "source_run_index_sha256": BATCH_SHA256,
            "reference": reference,
            "evaluator_controls": controls,
            "independent_oracle_source": manifest["oracle_method"],
            "independent_oracle_input_sha256": _sha(oracle_bytes),
            "normalized_gold_sha256": normalized_gold,
            "original_reference_output_sha256": gold_hash,
            "reference_evidence_status": "VERIFIED_EXISTING_RECEIPTS",
        },
        "analysis_origin": manifest["scientific_relation"],
        "upstream_workflow": "NOT_RUN",
        "independent_model_solver": "NOT_RUN",
    }
    files.update(
        {
            gold_name: gold,
            "independent-oracle-result.json": oracle_bytes,
            "LICENSE.upstream": notice,
            "task-manifest.json": _canonical(manifest) + b"\n",
            "eval_script.py": evaluator,
            "reference-receipt.json": reference_bytes,
            "evaluator-controls.json": controls_bytes,
            "input_preview.txt": b"Four emulator CSVs each contain test_mse and test_bias.\n",
            "computation.json": _canonical(computation) + b"\n",
            "provenance.json": _canonical(row) + b"\n",
        }
    )
    return row, files


def _model_candidate(deterministic_directory, notebook_directory):
    row, files = _load_deterministic(
        deterministic_directory, OCCUPANCY, "group-b", OCCUPANCY_METHOD, notebook_directory
    )
    for asset in row["dataset"]["files"]:
        payload = files["benchmark/datasets/" + asset["filename"]]
        _verify_photon_data(
            asset,
            files["LICENSE.upstream"],
            row["source_code_license"],
            int(row["source_notebook_id"]),
            payload,
        )
    row["zenodo_record_ids"] = ["5566886"]
    row["dataset"]["input_scope"] = "OBSERVED_PHOTON_TIMESTAMPS_FOR_MODEL_PROPAGATION"
    row["evidence_type"] = "SYNTHETIC"
    row["evidence_scope"] = "Predicted occupancy from a fixed model on real timestamps."
    files["provenance.json"] = _canonical(row) + b"\n"
    return row, files


def load(
    sibling=SIBLING,
    notebook_directory=NOTEBOOK_DIRECTORY,
    deterministic_directory=DETERMINISTIC_DIRECTORY,
):
    """Return validated candidates and explicit exclusions without executing task source."""
    accepted, excluded = [], []
    for task, loader, source in (
        (CLIMATE, _climate_candidate, sibling),
        (OCCUPANCY, _model_candidate, deterministic_directory),
    ):
        try:
            accepted.append(loader(Path(source), Path(notebook_directory)))
        except (OSError, KeyError, IndexError, StopIteration, ValueError) as error:
            excluded.append(
                {"task_id": task, "status": "INVALID_ARCHIVED_EVIDENCE", "reason": str(error)}
            )
    return accepted, excluded
