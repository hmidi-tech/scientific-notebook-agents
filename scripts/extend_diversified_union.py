"""Audit and extend a validated union using scientific computation signatures."""

import argparse
import ast
import json
import re
import tempfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from scripts.build_zenodo_task_handoff import ROOT, encoded, sha
from scripts.package_d3_creation_handoff import dataset_file, inventory, write_task

METHOD_FIELDS = ("method", "family", "kind", "type")
# These pairs carry out the same calculation on different inputs or use
# equivalent names for the same estimator.
EQUIVALENT_METHODS = {
    "latin_hypercube_occupancy_audit": "latin_hypercube_audit",
    "shapley_activity_intensity_decomposition": "symmetric_life_expectancy_decomposition",
    "stratified_mantel_haenszel_common_odds": "mantel_haenszel_labor_odds",
    "area_work_hysteresis": "thermal_spatial_hysteresis_polygon",
    "allan_two_sample_deviation": "nonoverlapping_allan_temperature_variance",
    "scalar_kalman_filter": "scalar_kalman_conditioning",
    "haar_detail_energy": "localized_haar_detail_energy",
    "deterministic_halton_design": "halton_radical_inverse_cubature",
}
VALIDATED = "REFERENCE_AND_EVALUATOR_VALIDATED"
NOTEBOOK_CAP = 10
RECORD_CAP = 30


def method_shape(config):
    if "group" in config and "statistics" in config:
        return {
            "analysis": "grouped_statistics",
            "group_count": len(config["group"]),
            "field_count": len(config["statistics"]),
            "operations": [["rows" if field == "*" else "field", *operations]
                           for field, operations in config["statistics"].items()],
            "methods": [name for name in ("regression", "correlation", "ecdf") if name in config],
            "treat_unknown_group_as_category": bool(config.get("missing_groups")),
        }
    methods = {key: config[key] for key in METHOD_FIELDS if key in config}
    if methods:
        if isinstance(methods.get("method"), str):
            method = methods["method"]
            methods["method"] = EQUIVALENT_METHODS.get(method, method)
        return methods
    if {"on_step", "minimum", "percentages"} <= config.keys():
        return {"family": "pulse_drop_distribution"}
    if {"charge_steps", "discharge_steps"} <= config.keys():
        return {"family": "signed_capacity_integrals"}
    if config.get("quantity") in {"acceleration", "velocity"}:
        return {"family": "rigid_body_marker_derivative", "method": config["quantity"]}
    raise ValueError("An untyped computation needs an explicit scientific method")


def record_ids(row, provenance):
    ids = {str(value) for key in ("zenodo_record_ids", "source_zenodo_record_ids")
           for value in row.get(key, [])}
    ids.update(re.findall(r"(?i)(?:zenodo\.org/records?/|10\.5281/zenodo\.)(\d+)",
                          json.dumps(provenance, ensure_ascii=False)))
    return sorted(ids, key=int)


def inspect(archive, files, row):
    task = row["task_id"]
    prefix = f"matched_tasks/{task}/"
    names = files[task]
    inputs = sorted(name for name in names if dataset_file(name))
    if not inputs or row["validation"] != VALIDATED:
        raise ValueError(f"Missing validation or inputs for {task}")
    contents = {name: archive.read(prefix + name) for name in names}
    hashes = {name: sha(content) for name, content in contents.items()}
    for name, checksum in row.get("task_files_sha256", {}).items():
        if name in hashes and checksum != hashes[name]:
            raise ValueError(f"File hash differs from the receipt: {task}/{name}")
    for name, checksum in row.get("public_files_sha256", {}).items():
        packed_name = "benchmark/" + name if name.startswith("datasets/") else name
        if hashes.get(packed_name) != checksum:
            raise ValueError(f"Validated input changed: {task}/{packed_name}")
    provenance = json.loads(contents["provenance.json"])
    notebook = str(row["source_notebook_id"])
    if not notebook.isdecimal() or str(provenance.get("source_notebook_id")) != notebook:
        raise ValueError(f"Source notebook mismatch: {task}")
    tree = ast.parse(contents["gold_program.py"])
    executable_shape = sha(ast.dump(tree, include_attributes=False).encode())
    config = json.loads(contents["computation.json"] if "computation.json" in contents else contents[inputs[0]])
    structure = method_shape(config)
    method_hash = sha(encoded(structure))
    data_hashes = sorted(hashes[name] for name in inputs)
    return {
        **row, "source_notebook_id": notebook, "notebook_sha256": provenance.get("notebook_sha256"),
        "zenodo_record_ids": record_ids(row, provenance), "normalized_scientific_method": structure,
        "diversity_signature_sha256": method_hash, "reference_ast_sha256": executable_shape,
        "benchmark_data_sha256": data_hashes,
        "task_fingerprint": provenance["task_fingerprint"],
        "task_files_sha256": hashes,
    }, "top" in config


def check_universe(archive, report):
    files = inventory(archive.namelist())
    rows = report["tasks"]
    if len(rows) != len(files) or {row["task_id"] for row in rows} != files.keys():
        raise ValueError("Task inventory differs from the validation report")
    if archive.testzip() is not None:
        raise ValueError("Invalid ZIP member")
    return files, [inspect(archive, files, row) for row in rows]


def write_zip(path, selections, attribution, report):
    with ZipFile(path, "w", ZIP_DEFLATED) as destination:
        for row, archive, files in selections:
            task = row["task_id"]
            members = files[task]
            public = {p for p in members if p in {"task_instruction.txt", "input_preview.txt"} or dataset_file(p)}
            packaged = public | {"gold_program.py"}
            if "computation.json" in members:
                packaged.add("computation.json")
            packaged.update(
                name for name in members
                if name == "provenance.json" or (
                    "/" not in name and name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
                )
            )
            row.setdefault("source_task_files_sha256", row.get("task_files_sha256", {}))
            row["task_files_sha256"] = {
                name: sha(archive.read(f"matched_tasks/{task}/{name}"))
                for name in sorted(packaged)
            }
            write_task(destination, archive, task, public, members, archive.read)
        destination.writestr("ATTRIBUTION.json", encoded(attribution))
        destination.writestr("README.md", "# Scientifically distinct D3-Gym creation tasks\n\n"
                             "Curator archive. Use matched_tasks with the D3-Gym creation workflow. "
                             "See verification-report.json for the local verification and diversity audit.\n")
        destination.writestr("verification-report.json", encoded(report))
    with ZipFile(path) as verified:
        if len(inventory(verified.namelist())) != len(selections) or verified.testzip() is not None:
            raise ValueError("Output archive failed verification")


def extend(base_path, report_path, batches, output):
    original = json.loads(report_path.read_text())
    if sha(base_path.read_bytes()) != original["archive"]["union_sha256"]:
        raise ValueError("Baseline ZIP checksum differs from the published receipt")
    with ExitStack() as stack:
        base = stack.enter_context(ZipFile(base_path))
        base_files, old_rows = check_universe(base, original)
        new_rows, validation_failures = [], []
        for batch in batches:
            report = json.loads((batch / "verification-report.json").read_text())
            archive = stack.enter_context(ZipFile(batch / "curator-tasks.zip"))
            files, inspected = check_universe(archive, report)
            new_rows.extend((row, archive, files) for row, _ in inspected)
            validation_failures.extend(report["unresolved"])
        known_ids = set(base_files)
        known_fingerprints = {row["task_fingerprint"] for row, _ in old_rows}
        representatives = {}
        exclusions = []
        for row, ranked in sorted(old_rows, key=lambda item: item[1]):
            signature = row["diversity_signature_sha256"]
            if signature in representatives:
                previous = representatives[signature]
                exclusions.append({"task_id": row["task_id"], "retained": previous["task_id"],
                                   "status": "DUPLICATE_SCIENTIFIC_STRUCTURE",
                                   "same_data": row["benchmark_data_sha256"] == previous["benchmark_data_sha256"]})
            else:
                representatives[signature] = row
        old = list(representatives.values())
        notebook_counts = Counter(r["source_notebook_id"] for r in old)
        record_counts = Counter(record for r in old for record in r["zenodo_record_ids"])
        identities = {r["notebook_sha256"]: r["source_notebook_id"] for r in old if r["notebook_sha256"]}
        if (max(notebook_counts.values(), default=0) > NOTEBOOK_CAP
                or max(record_counts.values(), default=0) > RECORD_CAP):
            raise ValueError("The retained baseline exceeds a cumulative cap")
        accepted, rejected, delta = [], [], []
        for row, archive, files in new_rows:
            task, notebook = row["task_id"], row["source_notebook_id"]
            fingerprint, signature = row["task_fingerprint"], row["diversity_signature_sha256"]
            if task in known_ids or fingerprint in known_fingerprints or signature in representatives:
                exclusion = {"task_id": task, "status": "DUPLICATE"}
                if signature in representatives:
                    exclusion["retained"] = representatives[signature]["task_id"]
                rejected.append(exclusion)
            elif (row["notebook_sha256"] in identities and identities[row["notebook_sha256"]] != notebook):
                rejected.append({"task_id": task, "status": "NOTEBOOK_ALIAS_REQUIRES_REVIEW"})
            elif notebook_counts[notebook] >= NOTEBOOK_CAP:
                rejected.append({"task_id": task, "status": "NOTEBOOK_CAP_REACHED"})
            elif any(record_counts[record] >= RECORD_CAP for record in row["zenodo_record_ids"]):
                rejected.append({"task_id": task, "status": "ZENODO_RECORD_CAP_REACHED"})
            else:
                accepted.append(row)
                delta.append((row, archive, files))
                representatives[signature] = row
                known_ids.add(task)
                known_fingerprints.add(fingerprint)
                identities[row["notebook_sha256"]] = notebook
                notebook_counts[notebook] += 1
                record_counts.update(row["zenodo_record_ids"])
        target = original.get("counts", original)["target_total"]
        result = {
            "baseline_task_count": len(old_rows), "retained_baseline_tasks": len(old),
            "new_validated_tasks": len(accepted), "total_after_union": len(representatives),
            "target_total": target, "remaining_to_target": max(0, target - len(representatives)),
            "normalization": "Ignore field names, dataset labels, thresholds and ranking cutoffs, "
                             "including the presence of a cutoff. Preserve ordered statistics, "
                             "group arity, explicit method families, and whether unknown groups "
                             "are modeled as categories.",
            "task_file_hash_scope": {
                "task_files_sha256": "Files included in the delivered task archive.",
                "source_task_files_sha256": "Files in the validated curator source archive.",
            },
            "baseline_exclusions": exclusions, "candidate_exclusions": rejected + validation_failures,
            "caps": {"notebook": NOTEBOOK_CAP, "zenodo_record": RECORD_CAP,
                     "by_notebook": dict(notebook_counts), "by_zenodo_record": dict(record_counts)},
            "validation": {"upstream_d3_gym": "NOT_RUN", "independent_model_solver": "NOT_RUN"},
            "new_tasks": accepted, "tasks": old + accepted,
        }
        attribution = json.loads(base.read("ATTRIBUTION.json"))
        base_selections = [(r, base, base_files) for r in old]
        delta_attribution = {r["task_id"]: r["dataset"] for r in accepted}
        with tempfile.TemporaryDirectory(dir=output.parent) as temp:
            staging = Path(temp) / "delivery"
            staging.mkdir()
            final_zip = staging / f"{len(representatives)}-task-diversified-union.zip"
            delta_zip = staging / f"{len(accepted)}-new-validated-tasks.zip"
            write_zip(final_zip, base_selections + delta,
                      {r["task_id"]: attribution.get(r["task_id"])
                       for r in old if r["task_id"] in attribution} | delta_attribution, result)
            write_zip(delta_zip, delta, delta_attribution,
                      {"new_validated_tasks": len(accepted), "tasks": accepted, "candidate_exclusions": rejected})
            result["archive"] = {"union_zip": final_zip.name, "union_sha256": sha(final_zip.read_bytes()),
                                 "delta_zip": delta_zip.name, "delta_sha256": sha(delta_zip.read_bytes())}
            (staging / "verification-report.json").write_bytes(encoded(result))
            staging.rename(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--baseline-report", type=Path, required=True)
    parser.add_argument("--batch", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory in the project")
    report = extend(args.baseline, args.baseline_report, args.batch, output)
    print(f'{report["retained_baseline_tasks"]} retained, {report["new_validated_tasks"]} new, '
          f'{report["total_after_union"]} total.')


if __name__ == "__main__":
    main()
