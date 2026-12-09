"""Extend the team handoff with validated Track B tasks and source coverage."""

import argparse
import ast
import csv
import hashlib
import io
import json
import re
import tarfile
import tempfile
import warnings
import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ARCHIVE = ROOT / "deliverables/zenodo-notebooks-complete.zip"
TEAM_CURATOR = "20261208-085323/curator/mass-curator-v2.tar.gz"
TEAM_BLINDED = "20261208-085323/blinded/intake12-blinded.tar.gz"
LEDGER_SHA256 = "43265e1c0fa278879c693f35a2a7169a2f8d6c05faf29d1340c6f09b6fdfda9f"
MAX_MEMBER = 10_000_000
HANDOFF_TARGET = 500
COMPUTATIONS = frozenset({
    "agg", "count", "corr", "cross_val_score", "cumsum", "describe", "ecdfplot",
    "fit", "groupby", "histogram", "histplot", "linregress", "mean", "median",
    "merge", "nunique", "percentile", "pivot_table", "predict", "quantile", "regplot",
    "residplot", "std", "sum", "value_counts",
})


def static_computations(archive, source):
    content = archive.read(source["path"])
    if checksum(content) != source["sha256"]:
        raise ValueError(f"Notebook checksum mismatch: {source['notebook_id']}")
    headings = set()
    parsed = 0
    for cell in json.loads(content)["cells"]:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            try:
                tree = ast.parse(cell["source"])
            except SyntaxError:
                continue
        parsed += 1
        headings.update(
            item.func.attr for item in ast.walk(tree)
            if isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute)
            and item.func.attr in COMPUTATIONS
        )
    return parsed, sorted(headings)


def checksum(content):
    return hashlib.sha256(content).hexdigest()


def json_bytes(content):
    return (json.dumps(content, ensure_ascii=False, indent=2) + "\n").encode()


def tar_files(archive):
    files = {}
    for member in archive:
        path = PurePosixPath(member.name)
        if path.is_absolute() or ".." in path.parts or member.issym() or member.islnk():
            raise ValueError(f"Unsafe archive member: {member.name}")
        if member.isdir():
            continue
        if not member.isfile() or member.size > MAX_MEMBER or str(path) in files:
            raise ValueError(f"Unexpected archive member: {member.name}")
        with archive.extractfile(member) as stream:
            files[str(path)] = stream.read(MAX_MEMBER + 1)
    return files


def split_public(files, *, local=False):
    selected = defaultdict(dict)
    for name, content in files.items():
        parts = PurePosixPath(name).parts
        if not parts or parts[0] != "matched_tasks":
            if name not in {"ATTRIBUTION.json", "README.md"}:
                raise ValueError(f"Unexpected solver metadata: {name}")
            continue
        if len(parts) < 3 or not re.fullmatch(r"task_[a-zA-Z0-9_-]+", parts[1]):
            raise ValueError(f"Unexpected task path: {name}")
        task = selected[parts[1]]
        trailing = parts[2:]
        if local and trailing[:1] == ("datasets",):
            trailing = ("benchmark", *trailing)
        relative = PurePosixPath(*trailing).as_posix()
        if (
            any(part.startswith(".") or part in {"..", "gold_results", "reference"}
                for part in trailing)
            or relative in task
            or not (
                relative == "task_instruction.txt"
                or (len(trailing) == 1 and trailing[0].endswith("_preview.txt"))
                or (len(trailing) >= 3 and trailing[:2] == ("benchmark", "datasets")
                    and (PurePosixPath(relative).suffix.lower() in {
                        ".csv", ".tsv", ".mot", ".txt", ".xlsx",
                    } or relative.endswith(".csv.gz")))
            )
        ):
            raise ValueError(f"Unexpected solver file: {relative}")
        task[relative] = content
    for name, members in selected.items():
        if not members.get("task_instruction.txt") or not any(
            path.startswith("benchmark/datasets/") and data for path, data in members.items()
        ):
            raise ValueError(f"Missing task inputs: {name}")
    return dict(selected)


def team_records(team_archive):
    with tarfile.open(team_archive, "r:gz") as team:
        files = tar_files(team)
    with tarfile.open(fileobj=io.BytesIO(files[TEAM_CURATOR]), mode="r:gz") as source:
        curator = tar_files(source)
    ledger_bytes = curator["acceptance-ledger.json"]
    if checksum(ledger_bytes) != LEDGER_SHA256:
        raise ValueError("Team ledger differs from the reported version")
    ledger = json.loads(ledger_bytes)
    with tarfile.open(fileobj=io.BytesIO(files[TEAM_BLINDED]), mode="r:gz") as source:
        blinded = split_public(tar_files(source))
    accepted = {row["task_id"]: row for row in ledger["tasks"] if row["status"] == "FINAL_ACCEPTED"}
    eligible = {
        task_id for task_id, row in accepted.items()
        if row["training_permission_status"] == "ELIGIBLE_PENDING_REVIEW"
    }
    if eligible != blinded.keys():
        raise ValueError("The team solver archive does not match the eligible accepted IDs")
    specs = [
        row
        for name, data in files.items()
        if name.startswith("candidate-specifications/") and name.endswith(".json")
        for row in json.loads(data)
    ]
    for row in specs:
        if row["status"] != "SPECIFICATION_FOR_REVIEW" or row["reference"] != "NOT_RUN":
            raise ValueError("Unexpected status in the unvalidated team specifications")
    return accepted, blinded, specs, checksum(ledger_bytes)


def local_records(local):
    report = json.loads((local / "verification-report.json").read_text())
    rows = {row["task_id"]: row for row in report["tasks"]}
    if report.get("analysis_origin"):
        for row in rows.values():
            row.setdefault("analysis_origin", report["analysis_origin"])
    with zipfile.ZipFile(local / "sio-solver-inputs.zip") as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("Corrupt local solver ZIP")
        for row in rows.values():
            if row["validation"] != "REFERENCE_AND_EVALUATOR_VALIDATED":
                raise ValueError("Unexpected validation status")
            for name, digest in row["public_files_sha256"].items():
                if checksum(archive.read(f"matched_tasks/{row['task_id']}/{name}")) != digest:
                    raise ValueError("Local solver data differs from its receipt")
        members = {name: archive.read(name) for name in archive.namelist()}
    tasks = split_public(members, local=True)
    if tasks.keys() != rows.keys() or len(rows) != report["verified_tasks"]:
        raise ValueError("Local solver archive does not reconcile with its report")
    return rows, tasks


def coverage(accepted, local, specs):
    team_by_source = defaultdict(list)
    local_by_source = defaultdict(list)
    specs_by_source = defaultdict(set)
    for row in accepted.values():
        team_by_source[row["notebook_id"]].append(row["task_id"])
    for row in local.values():
        local_by_source[row["source_notebook_id"]].append(row["task_id"])
    for row in specs:
        specs_by_source[row["notebook_id"]].add(row["scientific_fingerprint"])
    with zipfile.ZipFile(SOURCE_ARCHIVE) as archive:
        recovered = json.loads(archive.read("manifest.json"))["notebooks"]
        historic = json.loads(archive.read("catalog/historical-matching-879.json"))["notebooks"]
        static = {row["notebook_id"]: static_computations(archive, row) for row in recovered}
    rows = []
    for source in recovered + historic:
        notebook = source["notebook_id"]
        entry = {
            "notebook_id": notebook,
            "source_kind": "LOCAL_RECOVERY" if "source_repository" in source else "HISTORICAL_MATCH",
            "repository": source.get("source_repository", source.get("repository")),
            "revision": source.get("source_revision", source.get("source_commit")),
            "original_path": source.get("source_path", source.get("notebook_path")),
            "recovered_file": source.get("path"),
            "accepted_team_tasks": sorted(team_by_source[notebook]),
            "validated_track_b_tasks": sorted(local_by_source[notebook]),
            "unvalidated_team_specifications": len(specs_by_source[notebook]),
            "bundled_input_count": len(source.get("bundled_inputs_by_sha256", {})),
            "recorded_input_count": len(source.get("input_sha256", {})),
        }
        entry["parsed_code_cells"], entry["static_operation_hints"] = static.get(notebook, (0, []))
        entry["next_step"] = (
            "TASK_ALREADY_MAPPED"
            if entry["accepted_team_tasks"] or entry["validated_track_b_tasks"]
            else "REVIEW_COMPUTATION_WITH_BUNDLED_INPUTS"
            if entry["bundled_input_count"]
            else "REVIEW_RECORDED_INPUTS_AND_RIGHTS"
            if entry["recorded_input_count"]
            else "REVIEW_COMPUTATION_AND_PIN_INPUTS"
            if entry["source_kind"] == "LOCAL_RECOVERY"
            else "REVIEW_SOURCE_RIGHTS_AND_ACQUIRE"
        )
        rows.append(entry)
    if len(rows) != len({row["notebook_id"] for row in rows}):
        raise ValueError("Notebook IDs in the coverage index are not unique")
    return rows


def write_solver_zip(path, team, track_b, rows):
    if team.keys() & track_b.keys():
        raise ValueError("Task ID collision across contributions")
    tasks = {**team, **track_b}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as result:
        for task_id, files in sorted(tasks.items()):
            for name, data in sorted(files.items()):
                method = zipfile.ZIP_STORED if name.endswith(".csv.gz") else zipfile.ZIP_DEFLATED
                result.writestr(f"matched_tasks/{task_id}/{name}", data, compress_type=method)
        result.writestr("ATTRIBUTION.json", json_bytes({k: r["dataset"] for k, r in rows.items()}))
        result.writestr("README.md", (
            "# Simo task inputs\n\n"
            f"Team ledger accepted, eligible pending review: {len(team)}.\n"
            f"Track B reference and evaluator validated, independent solve pending: {len(track_b)}.\n"
            "Each matched_tasks directory contains the instruction and input files. "
            "The instructions identify gzip-compressed CSV inputs where applicable. "
            "Keep source notebooks and curator archives outside the solver workspace.\n"
        ))
    with zipfile.ZipFile(path) as packaged:
        actual = split_public({name: packaged.read(name) for name in packaged.namelist()})
        if packaged.testzip() is not None or actual != tasks:
            raise ValueError("Merged solver archive failed read-back verification")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", type=Path, required=True)
    parser.add_argument("--local", type=Path, required=True, action="append")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--numbered-zip", action="store_true")
    parser.add_argument("--target", type=int, default=HANDOFF_TARGET)
    args = parser.parse_args()
    destination = args.output.resolve()
    if ROOT not in destination.parents or destination.exists() or args.target < 1:
        parser.error("Use a new output directory within the project and a positive target")
    accepted, team, specs, ledger_sha = team_records(args.team)
    rows = {}
    track_b = {}
    fingerprints = set()
    for batch in args.local:
        batch_rows, batch_tasks = local_records(batch)
        batch_fingerprints = {row["fingerprint"] for row in batch_rows.values()}
        if (rows.keys() & batch_rows.keys() or fingerprints & batch_fingerprints
                or len(batch_fingerprints) != len(batch_rows)):
            raise ValueError(f"Duplicate tasks across the local batches: {batch}")
        rows.update(batch_rows)
        track_b.update(batch_tasks)
        fingerprints.update(batch_fingerprints)
    source_rows = coverage(accepted, rows, specs)
    status = Counter(row["next_step"] for row in source_rows if row["source_kind"] == "LOCAL_RECOVERY")
    total = len(team) + len(track_b)
    zip_name = f"{total}-matched-tasks.zip" if args.numbered_zip else "simo-matched-tasks.zip"
    derived = [row for row in rows.values()
               if row.get("analysis_origin") == "NEW_ANALYSIS_OF_PUBLISHED_MEASUREMENTS"]
    noaa = [row for row in rows.values()
            if row.get("analysis_origin") == "NEW_ANALYSIS_OF_PUBLISHED_TEMPERATURE_GRIDS"]
    precipitation = [row for row in rows.values()
                     if row.get("analysis_origin") == "NEW_ANALYSIS_OF_PUBLISHED_PRECIPITATION_GRIDS"]
    noaa_rows = noaa + precipitation
    battery_count = sum(task_id.startswith("task_zenodo_8276087_") for task_id in track_b)
    report = {
        "team_ledger_sha256": ledger_sha,
        "team_final_accepted": len(accepted),
        "team_accepted_inputs_in_solver_zip": len(team),
        "track_b_reference_and_evaluator_validated": len(track_b),
        "local_batch_task_counts": {
            "battery_formation": battery_count,
            "noaa_temperature": len(noaa),
            "noaa_precipitation": len(precipitation),
            "track_b_recovered": len(track_b) - len(noaa_rows) - battery_count,
        },
        "battery_task_families": dict(Counter(
            task_id.split("_", 4)[4]
            for task_id in track_b if task_id.startswith("task_zenodo_8276087_")
        )),
        "new_analyses_of_published_measurements": len(derived),
        "source_logs_for_new_analyses": len({row["dataset"]["sha256"] for row in derived}),
        "noaa_diagnostic_families": dict(Counter(row["dataset"]["analysis_family"] for row in noaa_rows)),
        "noaa_tasks_by_field": dict(Counter(row["dataset"]["field"] for row in noaa_rows)),
        "distinct_locally_validated_source_notebooks": len({
            row["source_notebook_id"] for row in rows.values() if row["source_notebook_id"] is not None
        }),
        "track_b_independent_model_solver": "NOT_RUN",
        "solver_task_directories": total,
        "solver_zip": zip_name,
        "input_recovery_notebooks": sum(row["source_kind"] == "LOCAL_RECOVERY" for row in source_rows),
        "historical_notebook_references": sum(row["source_kind"] == "HISTORICAL_MATCH" for row in source_rows),
        "local_recovery_coverage": dict(status),
        "local_recoveries_with_static_operation_hints": sum(
            bool(row["static_operation_hints"])
            for row in source_rows
        ),
        "team_review_only_specifications": len({r["scientific_fingerprint"] for r in specs}),
        "solver_directory_target": args.target,
        "gap_to_solver_directory_target": max(0, args.target - total),
    }
    with tempfile.TemporaryDirectory(prefix=".simo-handoff-", dir=destination.parent) as temp:
        work = Path(temp) / "package"
        work.mkdir()
        write_solver_zip(work / zip_name, team, track_b, rows)
        (work / "handoff-summary.json").write_bytes(json_bytes(report))
        (work / "notebook-coverage.json").write_bytes(json_bytes(source_rows))
        with (work / "notebook-coverage.tsv").open("w", newline="", encoding="utf-8") as stream:
            table = csv.DictWriter(stream, source_rows[0].keys(), delimiter="\t")
            table.writeheader()
            for row in source_rows:
                table.writerow({k: ",".join(map(str, v)) if isinstance(v, list) else v
                                for k, v in row.items()})
        with zipfile.ZipFile(work / "team-curator-extension.zip", "w") as curator:
            curator.write(args.team, "original-team-package.tar.gz")
            for number, batch in enumerate(args.local, 1):
                curator.write(batch / "curator-tasks.zip", f"local-batch-{number}/curator-tasks.zip")
                curator.write(batch / "verification-report.json",
                              f"local-batch-{number}/verification-report.json")
            curator.write(SOURCE_ARCHIVE, "zenodo-notebook-sources.zip")
            for name in ("handoff-summary.json", "notebook-coverage.json", "notebook-coverage.tsv"):
                curator.write(work / name, name)
        with zipfile.ZipFile(work / "team-curator-extension.zip") as curator:
            if curator.testzip() is not None:
                raise ValueError("Curator archive failed read-back verification")
            if checksum(curator.read("original-team-package.tar.gz")) != checksum(args.team.read_bytes()):
                raise ValueError("Original team archive changed")
        if destination.exists():
            raise FileExistsError(destination)
        work.rename(destination)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
