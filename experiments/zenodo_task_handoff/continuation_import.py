"""Import hash-verified Docker evidence from existing local curator runs."""

import csv
import hashlib
import io
import json
import os
import tarfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Curator inputs live outside Git. Point these variables at your own copies.
SIBLING = Path(os.environ.get("SNA_SIBLING_CHECKOUT", ROOT.parent / "project2ML_zenodo_batch"))
SOURCE_ARCHIVE = Path(
    os.environ.get(
        "SNA_TEAM_ARCHIVE", ROOT / ".local/inputs/SNA-TEAM-COMPLETE-20261208.tar.gz"
    )
)
NOTEBOOK_DIRECTORY = SIBLING / "data/raw/zenodo-task-factory-phase2/notebooks"
SIGNAL_ARCHIVE = SIBLING / ".local/deterministic-expansion/release-02/expansion-curator.tar.gz"
REFERENCE_DIRECTORY = SIBLING / ".local/mass-candidate-1000-01/llm-science-05/lenovo-isolated"
DETERMINISTIC_DIRECTORY = SIBLING / ".local/mass-candidate-1000-01/deterministic-04"
RIGHTS_INDEX = SIBLING / ".local/rights-reconcile-01/admitted-rights-input.json"
RIGHTS_INDEX_SHA256 = "9fac1ca91d31dbc95bfaa13ad690b91fd8d1caae8c0da902e01bc2cc89a7d21a"
SIGNAL_SHA256 = "8321a42110403fea3c319343ac2c6b6a58d3ae7e0762089f975b8684728e7331"
SOURCE_SHA256 = "e99a3c5055e8849d04780e261a765b9c2a016a3d6804b3edffeee82fb0664730"
CURATOR_MEMBER = "20261208-llm-science-05-v2/science05-curator.tar.gz"
CURATOR_SHA256 = "a962a365f2bbb5be5ee1e50a728f9b16747a39e3ee843fca91194605f7aece32"
VALIDATED = "REFERENCE_AND_EVALUATOR_VALIDATED"

METHODS = {
    "task_zenodo_19519_crop_join_attrition": "paired_complete_case_join_attrition_by_group",
    "task_zenodo_20779_municipal_warming_threshold": "baseline_relative_rolling_first_passage",
    "task_zenodo_20784_algoma_pathway_divergence": "paired_pathway_baseline_gap_change_by_window",
    "task_zenodo_22662_pendulum_frame_diagnostics": "moving_basis_angular_speed_frame_invariance",
}
SIGNAL_METHODS = {
    "task_zenodo_17524_ecg_p_wave_boundaries_c1": "fiducial_relative_slope_wave_boundary_detection",
    "task_zenodo_17524_ecg_qrs_boundaries_c1": "peak_centered_extrema_interval_measurement",
    "task_zenodo_17524_ecg_rhythm_summary_c1": "event_interval_and_reciprocal_rate_statistics",
    "task_zenodo_17525_emg_fatigue_amplitude_bins_trial9": (
        "zero_phase_bandpass_rectified_amplitude_moments"
    ),
    "task_zenodo_17525_emg_window_power_spectra_trial9": (
        "contraction_segment_spectral_power_centroid"
    ),
}
DETERMINISTIC_METHODS = {
    "task_zenodo_22662_pendulum_finite_rotation": (
        "group-a",
        "relative_so3_rotation_axis_angle_from_moving_basis",
    ),
    "task_zenodo_17527_emg_contraction_episodes": (
        "group-b",
        "zero_phase_envelope_contraction_episode_segmentation",
    ),
    "task_zenodo_7821_bounded_model_emission_update": (
        "group-b",
        "irregular_arrival_hidden_markov_emission_expectation_update",
    ),
}
DETERMINISTIC_INDEXES = {
    "group-a": "5f9b8fae89f32dc17bd7b7f36680ae1fd9796a980e42661d217411181e397bcf",
    "group-b": "86a01e4aa3ea892438c7a106c06db1414a9e7c63e4354b530291196bafcbb22e",
}
DETERMINISTIC_EXCLUSIONS = {
    "task_zenodo_19519_csdl_class_spectral_signatures": (
        "The task averages precomputed Fourier features by crop class after the join. "
        "It does not estimate a spectrum or reconstruct a signal."
    ),
    "task_zenodo_20779_municipal_scenario_ordering": (
        "The principal calculation ranks scenarios and summarizes their spread."
    ),
    "task_zenodo_20784_ontario_regional_warming_gradient": (
        "The principal calculation is an ordinary cross-group association of derived means."
    ),
    "task_zenodo_7820_simulation_expected_occupancy": (
        "This task reports forward state occupancy for a fixed model, without estimating it."
    ),
    "task_zenodo_7822_four_state_initial_loglik": (
        "Reports a forward likelihood and BIC at a fixed parameter point."
    ),
    "task_zenodo_7823_user_model_loglik_profile": (
        "Profiles the same forward likelihood at specified parameter values."
    ),
    "task_zenodo_7824_user_model_initial_loglik": (
        "Reports a forward likelihood at a different fixed parameter point."
    ),
}
SIGNAL_DUPLICATES = {
    "task_zenodo_17524_ecg_qrs_boundaries_c3": "task_zenodo_17524_ecg_qrs_boundaries_c1",
    "task_zenodo_17524_ecg_rhythm_summary_c3": "task_zenodo_17524_ecg_rhythm_summary_c1",
    "task_zenodo_17524_ecg_t_wave_onsets_c3": "task_zenodo_17524_ecg_p_wave_boundaries_c1",
}

RIGHTS_EXCLUSIONS = {
    "task_zenodo_22604_knee_spline_source_convention": (
        "The source notebook identifies OpenSim model data. Redistributable terms for the "
        "exact exported knee-moment-arm table could not be verified locally."
    ),
    "task_zenodo_22624_gait_contact_loading": (
        "The notebook credits a third-party ISB data source. The archive lacks an exact-file "
        "redistribution grant for the credited input."
    ),
    "task_zenodo_22642_elbow_cost_comparison": (
        "The notebook identifies a third-party OpenSim arm26 model. The local prior review "
        "asserts CC BY but lacks a primary notice covering the two exported model tables."
    ),
}


def _sha(payload):
    return hashlib.sha256(payload).hexdigest()


def _canonical(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _read(archive, name):
    member = archive.getmember(name)
    if not member.isfile():
        raise ValueError(f"Expected a regular archive member: {name}")
    return archive.extractfile(member).read()


def _load_task(read, task, method, notebook_directory, archive_receipt, reference_directory):
    prefix = f"matched_tasks/{task}/"
    names = (
        "task-manifest.json",
        "LICENSE.upstream",
        "reference-receipt.json",
        "evaluator-controls.json",
        "input-dependence-receipt.json",
        "eval_script.py",
    )
    files = {name: read(name) for name in names}
    manifest = json.loads(files["task-manifest.json"])
    reference = json.loads(files["reference-receipt.json"])
    controls = json.loads(files["evaluator-controls.json"])
    data_dependence = json.loads(files["input-dependence-receipt.json"])
    for name, receipt in manifest["files"].items():
        payload = read(name)
        if len(payload) != receipt["bytes"] or _sha(payload) != receipt["sha256"]:
            raise ValueError(f"Archived task file differs from its manifest: {name}")
        files[name] = payload

    gold_name = "benchmark/eval_programs/gold_results/" + manifest["output"]
    archived_gold = read(gold_name)
    files[gold_name] = archived_gold
    original_paths = {}
    if reference_directory is not None:
        # Science05's curator gold is the independent positive control, not the raw reference.
        local = reference_directory / task
        reference_dir = local / "reference"
        raw_reference = reference_dir / "step2_executed" / task / gold_name
        raw_oracle = local / "controls/positive_independent/pred_results" / manifest["output"]
        if json.loads(
            (reference_dir / "reference-receipt.json").read_bytes()
        ) != reference or json.loads(raw_oracle.read_bytes()) != json.loads(archived_gold):
            raise ValueError(
                "Local reference or independent control differs from archived evidence"
            )
        files[gold_name] = raw_reference.read_bytes()
        original_paths = {
            "original_reference_output": str(raw_reference.relative_to(reference_directory)),
            "independent_oracle_input": str(raw_oracle.relative_to(reference_directory)),
            "independent_oracle_input_sha256": _sha(raw_oracle.read_bytes()),
        }
    normalized_gold_hash = _sha(_canonical(json.loads(files[gold_name])))
    original_gold_hash = _sha(files[gold_name])
    image = reference["image"]
    runs = reference["runs"]
    checks = {row["name"]: row for row in controls["controls"]}
    if (
        any(
            receipt["task_id"] != task
            for receipt in (manifest, reference, controls, data_dependence)
        )
        or _sha(_canonical(manifest)) != reference["manifest_sha256"]
        or reference["status"] != "REFERENCE_VALIDATED"
        or reference["evidence_type"] != "TESTED_REAL"
        or reference["docker_argv"][:2] != ["docker", "run"]
        or "--network=none" not in reference["docker_argv"]
        or "@sha256:" not in image
        or image not in reference["docker_argv"]
        or len(runs) != 2
        or any(
            run["exit_code"] != 0
            or not run["check"]["passed"]
            or run["check"]["compared_values"] != manifest["expected_values"]
            or run["output_sha256"] != original_gold_hash
            or run["normalized_rows_sha256"] != normalized_gold_hash
            for run in runs
        )
        or reference["negative_control"]["passed"]
        or controls["reference_sha256"] != original_gold_hash
        or controls["evaluator_sha256"] != _sha(files["eval_script.py"])
        or controls["image"] != image
        or not controls["passed"]
        or not checks["positive_independent"]["observed"]
        or checks["SYNTHETIC_altered_value"]["observed"]
        or any(
            row["exit_code"] != 0 or row["observed"] is not row["expected"]
            for row in controls["controls"]
        )
    ):
        raise ValueError("Reference, independent oracle, or evaluator evidence fails verification")

    source = manifest["source"]
    notebook_payload = (notebook_directory / (source["notebook_sha256"] + ".ipynb")).read_bytes()
    if _sha(notebook_payload) != source["notebook_sha256"]:
        raise ValueError("Source notebook bytes differ from its manifest")
    notebook_cells = json.loads(notebook_payload)["cells"]
    cell_hashes = {
        str(index): _sha("".join(notebook_cells[index]["source"]).encode())
        for index in source["cells"]
    }
    if _sha(files["LICENSE.upstream"]) != source["code_license"]["sha256"]:
        raise ValueError("Upstream source-code notice differs from its manifest")
    data_hashes = []
    record_ids = set()
    preview = ["Metadata from the archived solver inputs."]
    upstream_code_license = source["code_license"].copy()
    for dataset in source["data"]:
        name = dataset["filename"]
        payload = files[f"benchmark/datasets/{name}"]
        checksum = _sha(payload)
        if checksum != dataset["sha256"] or not all(
            dataset[key] for key in ("license", "license_url", "attribution")
        ):
            raise ValueError(
                f"Archived input differs from its separately attributed source: {name}"
            )
        data_hashes.append(checksum)
        if name.endswith(".wav"):
            _verify_recording_rights(
                dataset,
                files["LICENSE.upstream"],
                source,
                upstream_code_license,
                manifest["notebook_id"],
            )
            with wave.open(io.BytesIO(payload), "rb") as recording:
                preview.append(
                    f"{name}: {recording.getnchannels()} channel(s), "
                    f"{8 * recording.getsampwidth()}-bit PCM, "
                    f"{recording.getframerate()} Hz."
                )
        elif name.endswith(".csv"):
            header = next(csv.reader(io.StringIO(payload.decode("utf-8-sig"))))
            preview.append(f"{name}: {', '.join(header)}")
        else:
            preview.append(
                f"{name}: {len(payload)} bytes. See the task instruction for field order."
            )
        if task == "task_zenodo_7821_bounded_model_emission_update":
            _verify_photon_data(
                dataset,
                files["LICENSE.upstream"],
                upstream_code_license,
                manifest["notebook_id"],
                payload,
            )
            record_ids.add("5566886")

    dataset = {"files": source["data"], "rights_receipts": source["data_rights_receipts"]}
    normalized_method = {"method": method}
    receipt = {
        **archive_receipt,
        "curator_task_directory": prefix,
        "archived_curator_files_sha256": {name: _sha(read(name)) for name in sorted(files)},
        "reference": reference,
        "evaluator_controls": controls,
        "input_dependence": data_dependence,
        "normalized_gold_sha256": normalized_gold_hash,
        "original_reference_output_sha256": original_gold_hash,
        "reference_evidence_status": "VERIFIED_EXISTING_RECEIPTS",
        **original_paths,
    }
    if reference_directory is not None:
        files["independent-oracle-result.json"] = archived_gold
    if task in SIGNAL_METHODS:
        files["oracle-executions.json"] = read("oracle-executions.json")
        oracle = json.loads(files["oracle-executions.json"])
        oracle_run, perturbation = oracle["recording"], oracle["dependency_control"]
        if (
            oracle_run["evidence_type"] != "TESTED_REAL"
            or perturbation["evidence_type"] != "SYNTHETIC"
            or oracle_run["program_sha256"] != perturbation["program_sha256"]
            or oracle_run["sha256"] == perturbation["sha256"]
        ):
            raise ValueError(
                "Independent recording oracle or input perturbation evidence is invalid"
            )
        receipt["oracle_executions"] = oracle
        receipt["archived_curator_files_sha256"]["oracle-executions.json"] = _sha(
            files["oracle-executions.json"]
        )
    row = {
        "task_id": task,
        "source_notebook_id": str(manifest["notebook_id"]),
        "notebook_sha256": source["notebook_sha256"],
        "source_notebook_url": source["notebook"],
        "source_revision": source["commit"],
        "source_cells": source["cells"],
        "source_cells_sha256": cell_hashes,
        "source_code_license": upstream_code_license,
        "dataset": dataset,
        "evidence_type": "REAL",
        "zenodo_record_ids": sorted(record_ids),
        "normalized_scientific_method": normalized_method,
        "task_fingerprint": _sha(
            _canonical({"method": method, "input_sha256": sorted(data_hashes)})
        ),
        "validation": VALIDATED,
        "validation_receipt": receipt,
        "upstream_workflow": "NOT_RUN",
        "independent_model_solver": "NOT_RUN",
        "analysis_origin": manifest["scientific_relation"],
    }
    files["provenance.json"] = _canonical(row) + b"\n"
    files["computation.json"] = _canonical(normalized_method) + b"\n"
    files["input_preview.txt"] = ("\n".join(preview) + "\n").encode()
    return row, files


def _indexed_rights(dataset, notebook_id):
    payload = RIGHTS_INDEX.read_bytes()
    if _sha(payload) != RIGHTS_INDEX_SHA256:
        raise ValueError("The rights reconciliation index differs from the audited bytes")
    return next(
        row["rights_evidence"]
        for row in json.loads(payload)
        if row["notebook_id"] == notebook_id
        and row["asset"]["sha256"] == dataset["sha256"]
        and row["asset"]["license"] == dataset["license"]
    )


def _verify_photon_data(dataset, notice, upstream_code_license, notebook_id, payload):
    evidence = _indexed_rights(dataset, notebook_id)
    metadata_path = SIBLING / evidence["metadata_file"]
    metadata = metadata_path.read_bytes()
    parsed = json.loads(metadata)
    if (
        dataset["license"] != "CC-BY-4.0"
        or evidence["record_id"] != 5566886
        or evidence["metadata_sha256"] != _sha(metadata)
        or parsed["metadata"]["license"]["id"] != "cc-by-4.0"
        or not any(
            entry["key"] == dataset["filename"]
            and entry["checksum"]
            == ("md5:" + hashlib.md5(payload, usedforsecurity=False).hexdigest())
            for entry in parsed["files"]
        )
        or not notice.startswith(b"MIT License")
    ):
        raise ValueError("The archived Zenodo license and file record do not cover this input")
    upstream_code_license["spdx"] = "MIT"


def _verify_recording_rights(dataset, notice, source, upstream_code_license, notebook_id):
    grant = (
        b"Any data (recordings) shared as part of this project are licensed under the "
        b"Creative Commons CC0 1.0 Universal license"
    )
    code_grant = b"Any code shared as part of this project is licensed under The MIT License (MIT)."
    rights = source["data_rights_receipts"]
    if notebook_id == 17527:
        rights = [_indexed_rights(dataset, notebook_id)]
    if (
        dataset["license"] != "CC0-1.0"
        or dataset["license_url"] != upstream_code_license["url"]
        or "/" + source["commit"] + "/" + dataset["source_path"] not in dataset["url"]
        or grant not in notice
        or code_grant not in notice
        or not any(
            row["type"]
            in {"CONTENT_LICENSE_COVERS_DATA", "REPOSITORY_EXPLICIT_DATA_LICENSE_SECTION"}
            and row["notice_sha256"] == _sha(notice)
            and row["notebook_sha256"] == source["notebook_sha256"]
            for row in rights
        )
    ):
        raise ValueError("The archived license grant does not cover the pinned waveform data")
    upstream_code_license["spdx"] = "MIT"


def _collect(
    payload,
    checksum,
    methods,
    notebook_directory,
    archive_receipt,
    accepted,
    excluded,
    reference_directory=None,
):
    if _sha(payload) != checksum:
        raise ValueError("The curator archive SHA-256 differs from its published receipt")
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as curator:
        for task, method in methods.items():
            try:
                accepted.append(
                    _load_task(
                        lambda name, task=task: _read(curator, f"matched_tasks/{task}/{name}"),
                        task,
                        method,
                        notebook_directory,
                        archive_receipt,
                        reference_directory,
                    )
                )
            except (OSError, KeyError, IndexError, ValueError, StopIteration, wave.Error) as error:
                excluded.append(
                    {"task_id": task, "status": "INVALID_ARCHIVED_EVIDENCE", "reason": str(error)}
                )


def _load_deterministic(directory, task, group, method, notebook_directory):
    directory = directory / group
    index_payload = (directory / "index.json").read_bytes()
    if _sha(index_payload) != DETERMINISTIC_INDEXES[group]:
        raise ValueError("The historical validation index differs from the audited bytes")
    index = next(row for row in json.loads(index_payload)["tasks"] if row["task_id"] == task)
    output = "benchmark/eval_programs/gold_results/" + index["output"]
    local = directory / "validated" / task
    curator = local / "curator/matched_tasks" / task
    candidate = directory / task / "curator/matched_tasks" / task
    if _sha((candidate / output).read_bytes()) != index["gold_results_sha256"]:
        raise ValueError("The curator gold output differs from the historical validation index")

    def read(name):
        return ((candidate if name == output else curator) / name).read_bytes()

    return _load_task(
        read,
        task,
        method,
        notebook_directory,
        {
            "source_run_group": group,
            "source_run_index_sha256": DETERMINISTIC_INDEXES[group],
            "source_run_index_row": index,
        },
        directory / "validated",
    )


def load(
    source_archive=SOURCE_ARCHIVE,
    notebook_directory=NOTEBOOK_DIRECTORY,
    signal_archive=SIGNAL_ARCHIVE,
    reference_directory=REFERENCE_DIRECTORY,
    deterministic_directory=DETERMINISTIC_DIRECTORY,
):
    """Return the verified task files and explicit exclusions without extracting the archive."""
    accepted, excluded = (
        [],
        [
            {"task_id": task, "status": "DATA_RIGHTS_UNCONFIRMED", "reason": reason}
            for task, reason in RIGHTS_EXCLUSIONS.items()
        ],
    )
    excluded.extend(
        {
            "task_id": task,
            "status": "DUPLICATE_SCIENTIFIC_STRUCTURE",
            "retained": representative,
            "reason": "The recording, fiducial region or cutoff does not define a new method.",
        }
        for task, representative in SIGNAL_DUPLICATES.items()
    )
    excluded.extend(
        {"task_id": task, "status": "SCIENTIFIC_METHOD_NOT_SELECTED", "reason": reason}
        for task, reason in DETERMINISTIC_EXCLUSIONS.items()
    )
    source_archive = Path(source_archive)
    notebook_directory = Path(notebook_directory)
    try:
        payload = source_archive.read_bytes()
        if _sha(payload) != SOURCE_SHA256:
            raise ValueError("The source archive SHA-256 differs from the audited bytes")
        with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as source:
            curator_payload = _read(source, CURATOR_MEMBER)
        archive_receipt = {
            "source_archive_sha256": SOURCE_SHA256,
            "curator_member": CURATOR_MEMBER,
            "curator_archive_sha256": CURATOR_SHA256,
        }
        _collect(
            curator_payload,
            CURATOR_SHA256,
            METHODS,
            notebook_directory,
            archive_receipt,
            accepted,
            excluded,
            Path(reference_directory),
        )
    except (OSError, tarfile.TarError, KeyError, ValueError) as error:
        excluded.extend(
            {"task_id": task, "status": "SOURCE_ARCHIVE_UNAVAILABLE", "reason": str(error)}
            for task in METHODS
        )
    try:
        _collect(
            Path(signal_archive).read_bytes(),
            SIGNAL_SHA256,
            SIGNAL_METHODS,
            notebook_directory,
            {"source_archive_sha256": SIGNAL_SHA256, "curator_archive_sha256": SIGNAL_SHA256},
            accepted,
            excluded,
        )
    except (OSError, tarfile.TarError, KeyError, ValueError) as error:
        excluded.extend(
            {"task_id": task, "status": "SOURCE_ARCHIVE_UNAVAILABLE", "reason": str(error)}
            for task in SIGNAL_METHODS
        )
    for task, (group, method) in DETERMINISTIC_METHODS.items():
        try:
            accepted.append(
                _load_deterministic(
                    Path(deterministic_directory), task, group, method, notebook_directory
                )
            )
        except (OSError, KeyError, IndexError, ValueError, StopIteration, wave.Error) as error:
            excluded.append(
                {"task_id": task, "status": "INVALID_ARCHIVED_EVIDENCE", "reason": str(error)}
            )
    return accepted, excluded
