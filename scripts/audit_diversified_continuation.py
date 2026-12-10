"""Validate the bounded continuation batch and publish local curator archives."""

import argparse
import ast
import base64
import csv
import io
import json
import os
import subprocess
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from experiments.zenodo_task_handoff import continuation_graph as graph
from experiments.zenodo_task_handoff import continuation_import as historical
from experiments.zenodo_task_handoff import continuation_methods as methods
from experiments.zenodo_task_handoff import continuation_routes as routes
from scripts.build_zenodo_task_handoff import FACTORY, ROOT, encoded, sha
from scripts.extend_diversified_union import (
    NOTEBOOK_CAP,
    RECORD_CAP,
    VALIDATED,
    check_universe,
    record_ids,
)
from scripts.package_d3_creation_handoff import dataset_file, inventory

BASE = ROOT / "676-task-diversified-union.zip"
BASE_REPORT = ROOT / "deliverables/diversified-union-after-614-final/verification-report.json"
NOTEBOOKS = ROOT / "deliverables/recovered-notebooks/recovered-notebooks.zip"
PINNED_IMAGE = "sha256:60b4f5f9c6775654cf80585c199b7efbbf9d43020742e3c279d3bde85265bd51"
# Another machine can rebuild the image and pass its ID; receipts record the ID used.
IMAGE = os.environ.get("SNA_SCI_IMAGE", PINNED_IMAGE)
DOCKER = [
    os.environ.get("SNA_DOCKER", "/usr/bin/docker"),
    "run",
    "--rm",
    "--interactive",
    "--pull=never",
    "--platform=linux/amd64",
    "--network=none",
    "--read-only",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--pids-limit=96",
    "--memory=768m",
    "--cpus=1",
    "--user=65534:65534",
    "--tmpfs=/tmp:rw,noexec,nosuid,nodev,mode=1777,size=64m",
    "--log-driver=none",
    "--env=HOME=/tmp",
    "--env=OPENBLAS_NUM_THREADS=1",
    "--entrypoint=python",
    IMAGE,
    "-I",
    "-B",
]
DIVERSITY = {
    "ordinal_pattern_entropy": "Uses ordinal patterns as the support of an entropy measure.",
    "detrended_fluctuation_scaling": "Scaling of detrended fluctuations across block widths.",
    "garch_contract_conditional_variance": "Lagged variance and squared shock enter separately.",
    "gaussian_kernel_two_sample_mmd": "Kernel discrepancy across within- and between-group pairs.",
    "empirical_likelihood_mean_ratio": "Empirical weights under a mean constraint form the ratio.",
    "canonical_correlation_measurement_blocks": "Maximizes correlation of linear feature blocks.",
    "long_only_global_minimum_variance": "Covariance minimization subject to nonnegative weights.",
    "conditional_hypergeometric_exact_test": "Uses exact probabilities with fixed margins.",
    "k_truss_profile": "Peels edges by triangle support, with support recomputed after deletion.",
    "dsatur_coloring": "Greedy graph coloring prioritizes the number of distinct neighbor colors.",
    "burt_constraint": "Measures redundancy of weighted direct and indirect ties.",
    "equitable_partition": "Refines node classes using neighbor counts into every current class.",
    "minimum_cycle_basis_lengths": "Finds independent cycles of minimum total length over GF(2).",
    "spanning_tree_counts": "Counts all spanning trees using the matrix-tree theorem.",
    "rooted_route_arborescence": "Optimizes a directed spanning tree from a designated root.",
    "directed_trophic_incoherence": "Fits a potential to unit edge gradients and measures misfit.",
    "bipartite_route_nestedness": "Measures topology nestedness across degree-ordered pairs.",
    "directed_degree_preserving_switches": "Counts graph switches preserving in- and out-degrees.",
    "paired_complete_case_join_attrition_by_group": "Audits keys and completeness on both sides.",
    "baseline_relative_rolling_first_passage": "Computes first passage relative to climatology.",
    "moving_basis_angular_speed_frame_invariance": "Reconstructs angular speed from basis changes.",
    "fiducial_relative_slope_wave_boundary_detection": "Uses slope and level for landmarks.",
    "peak_centered_extrema_interval_measurement": "Uses extrema to delimit a waveform interval.",
    "event_interval_and_reciprocal_rate_statistics": "Uses event intervals and reciprocal rates.",
    "zero_phase_bandpass_rectified_amplitude_moments": "Uses a rectified, filtered envelope.",
    "contraction_segment_spectral_power_centroid": "Uses the first power moment of the spectrum.",
    "relative_so3_rotation_axis_angle_from_moving_basis": (
        "Recovers finite rotation axis and angle from the change of orientation matrix."
    ),
    "zero_phase_envelope_contraction_episode_segmentation": (
        "Segments intermittent contraction episodes from a filtered envelope."
    ),
    "irregular_arrival_hidden_markov_emission_expectation_update": (
        "Updates emissions using posterior responsibilities and time-dependent transitions."
    ),
}
OVERLAPS = {
    "garch_contract_conditional_variance": (
        "task_zenodo_20518_ewma_return_variance",
        "With fixed coefficients, both tasks evaluate the same affine variance recursion family.",
    ),
    "pairwise_edge_connectivity": (
        "task_zenodo_20483_directed_edge_disjoint_paths",
        "Minimum edge cut equals maximum edge-disjoint paths.",
    ),
    "paired_pathway_baseline_gap_change_by_window": (
        None,
        "Paired differences and grouped means and standard deviations reuse existing summaries.",
    ),
}
DATA_TERMS = {
    "CC0-1.0": "CC0-1.0 dataset designation in the pinned Bokeh sample-data rights inventory.",
    "PUBLIC_DOMAIN": "Public domain in the pinned Bokeh sample-data rights inventory.",
    "US_GOVERNMENT_PUBLIC_DOMAIN": "BLS public-domain data in the pinned Bokeh rights inventory.",
    "LicenseRef-NERACOOS": (
        "NERACOOS permits free use and redistribution. The pinned Bokeh inventory identifies "
        "the unchanged historical extract and states its contributor notice."
    ),
    "LicenseRef-Stanford-GraphBase AND BSD-3-Clause": (
        "Stanford GraphBase notice retained. The differently named encounters.csv is derived data "
        "outside the Stanford GraphBase. Independent Bokeh contributions are BSD-3-Clause."
    ),
}

CONTAINER_WORKER = """
import base64
import csv
import io
import json
import os
import signal
import sys

signal.alarm(40)
os.chdir('/tmp')
payload = json.load(sys.stdin)
scope = {}
exec(compile(payload['oracle_module'], '<oracle-module>', 'exec'), scope)
method = payload['method']
rows = list(csv.DictReader(io.StringIO(base64.b64decode(payload['dataset']).decode('utf-8-sig'))))
expected = scope['oracle'](method, rows)
scope = {}
exec(compile(payload['worker'], '<verification-worker>', 'exec'), scope)
payload['files']['gold_results/result.json'] = (
    json.dumps(expected, allow_nan=False, ensure_ascii=False, indent=2) + '\\n'
)
result = scope['recover']({'curator_files': payload['files'], 'oracle': expected})
print(json.dumps({**result, 'oracle': expected, 'input_rows': len(rows)}, allow_nan=False))
"""


def source_reference(module, member, method):
    source = Path(module.__file__).read_text()
    # Only the reference definitions belong in the task program.
    boundary = "_oracle_graph" if module == graph else "oracle"
    parts = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef):
            if node.name == boundary:
                break
            if node.name.endswith("_oracle"):
                continue
        parts.append(ast.get_source_segment(source, node))
    code = "\n\n".join(parts) + "\n"
    return (
        code
        + """
if __name__ == "__main__":
    import csv
    import json
    from pathlib import Path

    with Path(CHOSEN_INPUT).open(encoding="utf-8-sig", newline="") as stream:
        answer = reference(CHOSEN_METHOD, list(csv.DictReader(stream)))
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(answer, allow_nan=False) + "\\n", encoding="utf-8")
""".replace("CHOSEN_INPUT", repr(member)).replace("CHOSEN_METHOD", repr(method))
    ).encode()


def prepare(base, notebooks, baseline_rows, modules=(methods, graph, routes)):
    sources = {str(x["id"]): x for x in json.loads(notebooks.read("manifest.json"))}
    by_id = {row["task_id"]: row for row in baseline_rows}
    generated, exclusions = [], []
    for module in modules:
        computation_module = getattr(module, "COMPUTATION_MODULE", module)
        for method, (anchor, member, question, oracle_basis) in module.CASES.items():
            base_row = by_id[anchor]
            source_id = base_row["source_notebook_id"]
            task_id = f"task_zenodo_{source_id}_{method}"
            if method in OVERLAPS and method not in DIVERSITY:
                matched, reason = OVERLAPS[method]
                exclusions.append(
                    {
                        "task_id": task_id,
                        "source_notebook_id": source_id,
                        "status": "METHOD_OVERLAP",
                        "matched_task": matched,
                        "reason": reason,
                        "validation": "NOT_RUN",
                    }
                )
                continue
            try:
                if method not in DIVERSITY:
                    raise ValueError("Candidate requires a recorded scientific diversity review")
                source = sources[source_id]
                notebook = notebooks.read(f"notebooks/{source_id}.ipynb")
                digest = sha(notebook)
                if digest != base_row["notebook_sha256"]:
                    raise ValueError("Notebook SHA-256 differs from baseline provenance")
                anchor_prefix = f"matched_tasks/{anchor}/"
                prior = json.loads(base.read(anchor_prefix + "provenance.json"))
                notice_root = f"code-licenses/{source['repository']}/{source['revision']}/"
                notices = {
                    Path(name).name: notebooks.read(name).decode()
                    for name in notebooks.namelist()
                    if name.startswith(notice_root)
                }
                if not notices or notices != prior["source_code_notices"]:
                    raise ValueError("Pinned notebook code notice differs from baseline provenance")
                data = base.read(anchor_prefix + member)
                if sha(data) != base_row["task_files_sha256"][member]:
                    raise ValueError("Dataset bytes differ from the baseline receipt")
                basis = prior["input"]
                if basis["license"] not in DATA_TERMS or not basis.get("license_receipt"):
                    raise ValueError("Separate dataset rights are unresolved")
                if basis["sha256"] != sha(data) or not prior["source_cell_sha256"]:
                    raise ValueError("Input or source-cell provenance is incomplete")
                cells = {
                    cell["id"]: "".join(cell["source"]) for cell in json.loads(notebook)["cells"]
                }
                for cell, expected in prior["source_cell_sha256"].items():
                    cell_id = f"archived-{cell}" if cell.isdecimal() else cell
                    if sha(cells[cell_id].encode()) != expected:
                        raise ValueError("Archived source cell differs from the baseline receipt")
                headers = next(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
                computation = {"method": method}
                dataset = {**basis, "license_review": DATA_TERMS[basis["license"]]}
                if basis["url"].endswith("/auto-mpg.csv"):
                    dataset["license_scope"] = (
                        "Bokeh's existing CC0 notice covers the pinned packaged sample. The "
                        "original ASA exposition instructions provide no express license grant."
                    )
                provenance = {
                    **prior,
                    "parent_task_id": anchor,
                    "input": dataset,
                    "source_revision": source["revision"],
                    "notebook_sha256": digest,
                    "source_code_notice_sha256": {
                        name: sha(value.encode()) for name, value in notices.items()
                    },
                    "analysis_origin": "NEW_ANALYSIS_OF_PUBLISHED_DATA",
                    "task_fingerprint": sha(
                        encoded({"computation": computation, "input_sha256": sha(data)})
                    ),
                }
                reference = source_reference(computation_module, member, method)
                suffix = (
                    f" Read {Path(member).name} and write the JSON array to "
                    "pred_results/result.json with exactly the requested keys."
                    if "pred_results/result.json" not in question
                    else ""
                )
                files = {
                    member: data,
                    "task_instruction.txt": (question + suffix + "\n").encode(),
                    "input_preview.txt": ("CSV columns: " + ", ".join(headers) + "\n").encode(),
                    "computation.json": encoded(computation),
                    "provenance.json": encoded(provenance),
                    "gold_program.py": reference,
                    "eval_script.py": (FACTORY / "evaluator.py").read_bytes(),
                }
                row = {
                    "task_id": task_id,
                    "source_notebook_id": source_id,
                    "notebook_sha256": digest,
                    "source_revision": source["revision"],
                    "source_cell_sha256": prior["source_cell_sha256"],
                    "source_code_notice_sha256": provenance["source_code_notice_sha256"],
                    "zenodo_record_ids": record_ids(base_row, provenance),
                    "dataset": dataset,
                    "evidence_type": "REAL",
                    "task_fingerprint": provenance["task_fingerprint"],
                    "normalized_scientific_method": computation,
                    "analysis_origin": provenance["analysis_origin"],
                    "upstream_workflow": "NOT_RUN",
                    "independent_model_solver": "NOT_RUN",
                }
                generated.append(
                    (
                        row,
                        files,
                        member,
                        method,
                        Path(computation_module.__file__).read_text(),
                        oracle_basis,
                    )
                )
            except (KeyError, ValueError) as error:
                exclusions.append(
                    {
                        "task_id": task_id,
                        "source_notebook_id": source_id,
                        "status": "SOURCE_CHECK_FAILED",
                        "reason": str(error),
                        "validation": "NOT_RUN",
                    }
                )
    return generated, exclusions


def validate(candidate):
    row, files, dataset_member, method, oracle_code, oracle_basis = candidate
    payload = {
        "method": method,
        "oracle_module": oracle_code,
        "worker": (FACTORY / "verification_worker.py").read_text(),
        "dataset": base64.b64encode(files[dataset_member]).decode(),
        "files": {
            key: {"base64": base64.b64encode(value).decode()} for key, value in files.items()
        },
    }
    receipts = []
    first_reference = first_oracle = None
    for attempt in (1, 2):
        started = time.monotonic()
        receipt = {"run": attempt}
        receipts.append(receipt)
        try:
            result = subprocess.run(
                [*DOCKER, "-c", CONTAINER_WORKER],
                input=encoded(payload),
                capture_output=True,
                timeout=55,
                check=False,
            )
            receipt.update(
                {
                    "exit_code": result.returncode,
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "stdout_sha256": sha(result.stdout),
                    "stderr_sha256": sha(result.stderr),
                }
            )
            if result.returncode:
                receipt.update(
                    status="DOCKER_FAILED", reason=result.stderr.decode(errors="replace")[-1800:]
                )
                continue
            parsed = json.loads(result.stdout)
            reference = encoded(parsed["reference"])
            oracle = encoded(parsed["oracle"])
            controls = parsed["controls"]
            receipt.update(
                status=parsed["status"],
                controls=controls,
                input_rows=parsed["input_rows"],
                output_rows=len(parsed["reference"]),
                reference_sha256=sha(reference),
                oracle_sha256=sha(oracle),
            )
            if attempt == 1:
                first_reference, first_oracle = reference, oracle
        except subprocess.TimeoutExpired:
            receipt.update(status="DOCKER_TIMEOUT", elapsed_seconds=55)
        except (OSError, KeyError, ValueError) as error:
            receipt.update(status="INVALID_DOCKER_RECEIPT", reason=str(error))
    receipt = {
        "image": IMAGE,
        "execution_backend": "docker",
        "docker_arguments": DOCKER[2:],
        "worker_sha256": sha(payload["worker"].encode()),
        "container_wrapper_sha256": sha(CONTAINER_WORKER.encode()),
        "oracle_module_sha256": sha(oracle_code.encode()),
        "oracle_basis": oracle_basis,
        "evaluated_files_sha256": {name: sha(value) for name, value in files.items()},
        "runs": receipts,
    }
    all_checked = len(receipts) == 2 and all(
        run["status"] == "CHECKED"
        and run["controls"].get("generated_reference") is True
        and run["controls"].get("independent_oracle") is True
        and run["controls"].get("incorrect_value") is True
        and all(run["controls"].values())
        for run in receipts
    )
    reproducible = all_checked and (
        receipts[0]["reference_sha256"] == receipts[1]["reference_sha256"]
        and receipts[0]["oracle_sha256"] == receipts[1]["oracle_sha256"]
    )
    if not reproducible:
        return None, {
            **row,
            "status": "VALIDATION_FAILED",
            "validation_receipt": receipt,
            "reason": "Two matching reference and oracle results with all controls are required.",
        }
    receipt["evaluated_files_sha256"]["gold_results/result.json"] = sha(first_oracle)
    files.update(
        {
            "gold_results/result.json": first_oracle,
            "verification.json": encoded(receipt),
            "validation-reference.json": first_reference,
        }
    )
    return ({**row, "validation": VALIDATED, "validation_receipt": receipt}, files), None


def select(baseline, candidates, exclusions):
    ids = {x["task_id"] for x in baseline}
    signatures = {x["diversity_signature_sha256"]: x["task_id"] for x in baseline}
    fingerprints = {x["task_fingerprint"] for x in baseline}
    notebooks = Counter(x["source_notebook_id"] for x in baseline)
    notebook_hashes = Counter(x["notebook_sha256"] for x in baseline if x["notebook_sha256"])
    records = Counter(r for x in baseline for r in x["zenodo_record_ids"])
    known_hashes = {
        x["notebook_sha256"]: x["source_notebook_id"] for x in baseline if x["notebook_sha256"]
    }
    known_ids = {source: checksum for checksum, source in known_hashes.items()}
    accepted = []
    for row, files in candidates:
        task, source, source_hash = (
            row["task_id"],
            row["source_notebook_id"],
            row["notebook_sha256"],
        )
        method = row["normalized_scientific_method"]
        signature = sha(encoded(method))
        provenance = json.loads(files["provenance.json"])
        row["zenodo_record_ids"] = record_ids(row, provenance)
        status = None
        method_name = method["method"]
        if method_name in OVERLAPS:
            matched, reason = OVERLAPS[method_name]
            exclusions.append(
                {**row, "status": "METHOD_OVERLAP", "matched_task": matched, "reason": reason}
            )
            continue
        if method_name not in DIVERSITY and not row.get("diversity_review"):
            status = "NO_SCIENTIFIC_DIVERSITY_REVIEW"
        elif row["validation"] != VALIDATED:
            status = "INVALID_VALIDATION"
        elif task in ids or row["task_fingerprint"] in fingerprints or signature in signatures:
            status = "DUPLICATE_SCIENTIFIC_METHOD_OR_TASK"
        elif (
            known_hashes.get(source_hash, source) != source
            or known_ids.get(source, source_hash) != source_hash
        ):
            status = "NOTEBOOK_ID_OR_HASH_CONFLICT"
        elif max(notebooks[source], notebook_hashes[source_hash]) >= NOTEBOOK_CAP:
            status = "NOTEBOOK_CAP_REACHED"
        elif any(records[r] >= RECORD_CAP for r in row["zenodo_record_ids"]):
            status = "ZENODO_RECORD_CAP_REACHED"
        if status:
            exclusions.append({**row, "status": status, "matched_task": signatures.get(signature)})
            continue
        row.update(
            diversity_signature_sha256=signature,
            diversity_review=DIVERSITY.get(method["method"], row.get("diversity_review")),
            reference_ast_sha256=sha(ast.dump(ast.parse(files["gold_program.py"])).encode()),
            benchmark_data_sha256=sorted(
                sha(blob) for name, blob in files.items() if dataset_file(name)
            ),
            task_files_sha256={name: sha(blob) for name, blob in sorted(files.items())},
        )
        ids.add(task)
        fingerprints.add(row["task_fingerprint"])
        signatures[signature] = task
        notebooks[source] += 1
        notebook_hashes[source_hash] += 1
        records.update(row["zenodo_record_ids"])
        known_hashes[source_hash] = source
        known_ids[source] = source_hash
        accepted.append((row, files))
    if (
        max(notebooks.values(), default=0) > NOTEBOOK_CAP
        or max(notebook_hashes.values(), default=0) > NOTEBOOK_CAP
        or max(records.values(), default=0) > RECORD_CAP
    ):
        raise ValueError("The delivered union would exceed a cumulative cap")
    return accepted, {
        "notebook": NOTEBOOK_CAP,
        "zenodo_record": RECORD_CAP,
        "by_notebook": dict(notebooks),
        "by_notebook_sha256": dict(notebook_hashes),
        "by_zenodo_record": dict(records),
    }


def deliver(base, accepted, report, destination, *, include_base):
    attribution = json.loads(base.read("ATTRIBUTION.json")) if include_base else {}
    with ZipFile(destination, "w", ZIP_DEFLATED) as archive:
        if include_base:
            for name in base.namelist():
                if name.startswith("matched_tasks/"):
                    archive.writestr(name, base.read(name))
        for row, files in accepted:
            prefix = f"matched_tasks/{row['task_id']}/"
            for name, value in sorted(files.items()):
                archive.writestr(prefix + name, value)
            attribution[row["task_id"]] = row["dataset"]
        archive.writestr("ATTRIBUTION.json", encoded(attribution))
        archive.writestr(
            "README.md",
            "# Scientific notebook task continuation\n\n"
            "Curator archive containing references and restricted verification evidence. "
            "The upstream D3-Gym workflow and independent model solver are NOT_RUN. "
            "See verification-report.json for counts, licenses, validation and exclusions.\n",
        )
        archive.writestr("verification-report.json", encoded(report))
    with ZipFile(destination) as archive:
        members = inventory(archive.namelist())
        expected = {row["task_id"]: row for row in report["tasks"]}
        if set(members) != set(expected) or archive.testzip() is not None:
            raise ValueError("Packaged task inventory or ZIP integrity failed")
        for task, names in members.items():
            hashes = {name: sha(archive.read(f"matched_tasks/{task}/{name}")) for name in names}
            if hashes != expected[task]["task_files_sha256"]:
                raise ValueError(f"Packaged bytes differ from their evidence: {task}")
    return {"name": destination.name, "sha256": sha(destination.read_bytes())}


def run(output, workers, previous_report=None):
    original = json.loads(BASE_REPORT.read_bytes())
    checksum = sha(BASE.read_bytes())
    if checksum != original["archive"]["union_sha256"]:
        raise ValueError("Baseline ZIP differs from its external receipt")
    with ZipFile(BASE) as base, ZipFile(NOTEBOOKS) as notebooks:
        _, inspected = check_universe(base, original)
        baseline = [row for row, _ in inspected]
        generated, exclusions = prepare(base, notebooks, baseline)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            pending = pool.map(validate, generated)
            imported, archive_exclusions = historical.load()
            exclusions.extend(archive_exclusions)
            candidates = list(imported)
            for case, (candidate, rejected) in zip(generated, pending, strict=True):
                task = case[0]["task_id"]
                print(task, "CHECKED" if candidate else rejected["status"], flush=True)
                if candidate:
                    candidates.append(candidate)
                else:
                    exclusions.append(rejected)
        accepted, caps = select(baseline, candidates, exclusions)
        additions = [row for row, _ in accepted]
        total = len(baseline) + len(additions)
        report = {
            "created_at_utc": datetime.now(UTC).isoformat(),
            "baseline_archive_sha256": checksum,
            "baseline_task_count": len(baseline),
            "previous_62_task_delta_sha256": original["archive"]["delta_sha256"],
            "previous_delta_task_ids": [row["task_id"] for row in original["new_tasks"]],
            "target_total": 1000,
            "new_validated_tasks": len(additions),
            "published_data_additions": sum(row["evidence_type"] == "REAL" for row in additions),
            "synthetic_additions": sum(row["evidence_type"] == "SYNTHETIC" for row in additions),
            "total_after_union": total,
            "remaining_to_target": max(0, 1000 - total),
            "diversity_scope": "Review against method shapes, instructions and named computations "
            "of all 676 baseline tasks. Dataset and parameter changes alone are insufficient.",
            "baseline_method_shapes_compared": len(
                {r["diversity_signature_sha256"] for r in baseline}
            ),
            "baseline_notebook_hash_unavailable_task_ids": [
                row["task_id"] for row in baseline if not row["notebook_sha256"]
            ],
            "baseline_receipt_scope": "Prior union. This audit checked member hashes and caps. "
            "Per-task Docker evidence for the earlier union is outside its slim ZIP.",
            "caps": caps,
            "validation": {
                "upstream_d3_gym": "NOT_RUN",
                "independent_model_solver": "NOT_RUN",
                "local_parallel_docker_workers": workers,
                "fresh_docker_validated_additions": sum(
                    row["validation_receipt"].get("execution_backend") == "docker"
                    for row in additions
                ),
            },
            "source_availability": [
                {
                    "source": "692-notebook corpus and inputs/index.json",
                    "status": "UNAVAILABLE",
                    "reason": "The searched local copies lack zenodo-notebooks-complete.zip.",
                },
                {
                    "source": "322 candidates in .local/diverse-sources-{0,100,200,300}",
                    "status": "UNAVAILABLE",
                    "reason": "The acquisition directories and their source receipts were absent.",
                },
                {
                    "source": "434 recovery archive",
                    "status": "USED_AS_EXISTING_SOURCE",
                    "sha256": sha(NOTEBOOKS.read_bytes()),
                    "reason": "The 434 already belong to the 692 corpus. Verified as task anchors.",
                },
                {
                    "source": "data/raw/track-b-* and archived circuit examples",
                    "status": "NOT_RUN",
                    "reason": "Raw directories and the full notebook corpus were unavailable. "
                    "Synthetic circuits in the baseline retain their existing evidence labels.",
                },
                {
                    "source": "SNA-TEAM-COMPLETE-20261208 mass-curator-v2 and local catalog delta",
                    "status": "EXCLUDED",
                    "reason": "The mass curator references used Apptainer. The local catalog delta "
                    "only recorded trusted-host reference runs.",
                },
            ],
            "candidate_exclusions": exclusions,
            "new_tasks": additions,
            "tasks": [*baseline, *additions],
        }
        if previous_report is not None:
            prior_bytes = previous_report.read_bytes()
            prior = json.loads(prior_bytes)
            if prior["baseline_archive_sha256"] != checksum:
                raise ValueError("The earlier checkpoint used a different baseline")
            report["earlier_validation_failures"] = {
                "report_sha256": sha(prior_bytes),
                "tasks": [
                    row
                    for row in prior["candidate_exclusions"]
                    if row["status"] == "VALIDATION_FAILED"
                ],
            }
        with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
            staging = Path(scratch) / "delivery"
            staging.mkdir(mode=0o700)
            archive_records = {
                "union": deliver(
                    base,
                    accepted,
                    report,
                    staging / f"{total}-task-diversified-union.zip",
                    include_base=True,
                ),
                "delta": deliver(
                    base,
                    accepted,
                    {**report, "tasks": additions},
                    staging / f"{len(additions)}-new-validated-tasks.zip",
                    include_base=False,
                ),
            }
            report["archive"] = {
                f"{kind}_{key}": archive[value]
                for kind, archive in archive_records.items()
                for key, value in (("zip", "name"), ("sha256", "sha256"))
            }
            (staging / "verification-report.json").write_bytes(encoded(report))
            staging.rename(output)
    print(f"{len(additions)} added; {total} total; {report['remaining_to_target']} remaining.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--previous-report", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists() or not 1 <= args.workers <= 8:
        parser.error("Use a new project output directory and one to eight workers")
    os.umask(0o077)
    run(output, args.workers, args.previous_report)


if __name__ == "__main__":
    main()
