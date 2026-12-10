"""Package validated notebook additions and enforce the cumulative source limit."""

import argparse
import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from scripts.package_d3_creation_handoff import ROOT, dataset_file, inventory, write_task

VALIDATED = "REFERENCE_AND_EVALUATOR_VALIDATED"
CAP = 10
TARGET = 2000


def prior_tasks(baseline):
    with ZipFile(baseline / "2025-matched-tasks.zip") as solver:
        old_ids = set(inventory(solver.namelist()))
    sources = {}
    for row in json.loads((baseline / "notebook-coverage.json").read_text()):
        for task in row["accepted_team_tasks"] + row["validated_track_b_tasks"]:
            sources[task] = str(row["notebook_id"])
    fingerprints = set()
    with ZipFile(baseline / "team-curator-extension.zip") as curator:
        for name in curator.namelist():
            if name.startswith("local-batch-") and name.endswith("/verification-report.json"):
                for task in json.loads(curator.read(name))["tasks"]:
                    task_id = task["task_id"]
                    if task_id in old_ids:
                        fingerprints.add(task["fingerprint"])
                        if task.get("source_notebook_id") is not None:
                            source = str(task["source_notebook_id"])
                            if sources.setdefault(task_id, source) != source:
                                raise ValueError(f"Inconsistent baseline source for {task_id}")
    counts = Counter(sources[task] for task in old_ids if task in sources)
    return old_ids, fingerprints, counts


def write_additions(output, archive, report, seen, fingerprints, counts):
    files = inventory(archive.namelist())
    rows = report["tasks"]
    if len(rows) != len(files) or {row["task_id"] for row in rows} != files.keys():
        raise ValueError("Task archive and validation report disagree")
    for row in rows:
        task = row["task_id"]
        source = str(row["source_notebook_id"])
        fingerprint = row["fingerprint"]
        if row["validation"] != VALIDATED or task in seen or fingerprint in fingerprints:
            raise ValueError(f"Duplicate or unvalidated task: {task}")
        provenance = json.loads(archive.read(f"matched_tasks/{task}/provenance.json"))
        if str(provenance["source_notebook_id"]) != source or provenance["task_fingerprint"] != fingerprint:
            raise ValueError(f"Task provenance and report disagree: {task}")
        counts[source] += 1
        if counts[source] > CAP:
            raise ValueError(f"Notebook {source} exceeds {CAP} tasks")
        public = {name for name in files[task]
                  if name in {"task_instruction.txt", "input_preview.txt"} or dataset_file(name)}
        write_task(output, archive, task, public, files[task], archive.read)
        seen.add(task)
        fingerprints.add(fingerprint)
    return rows


def combine_creation_archives(baseline, additions, output, expected_count):
    with ZipFile(baseline) as old, ZipFile(additions) as new, ZipFile(output, "w", ZIP_DEFLATED) as bundle:
        old_tasks = inventory(old.namelist())
        new_tasks = inventory(new.namelist())
        if old_tasks.keys() & new_tasks.keys() or len(old_tasks) + len(new_tasks) != expected_count:
            raise ValueError("Full creation archive has inconsistent task counts")
        attribution = {}
        for source in (old, new):
            attribution.update(json.loads(source.read("ATTRIBUTION.json")))
            for member in source.infolist():
                if member.filename.startswith("matched_tasks/"):
                    entry = ZipInfo(member.filename, date_time=member.date_time)
                    entry.compress_type = ZIP_STORED if member.filename.endswith(".gz") else ZIP_DEFLATED
                    with source.open(member) as original, bundle.open(entry, "w") as copy:
                        shutil.copyfileobj(original, copy)
        bundle.writestr("README.md", new.read("README.md"))
        bundle.writestr("ATTRIBUTION.json", json.dumps(attribution, indent=2) + "\n")
    with ZipFile(output) as bundle:
        if inventory(bundle.namelist()) != (old_tasks | new_tasks) or bundle.testzip() is not None:
            raise ValueError("Full creation archive failed ZIP read-back")


def package(baseline, batches, output, total_target=None, *, include_baseline=False):
    seen, fingerprints, counts = prior_tasks(baseline)
    baseline_count = len(seen)
    baseline_unmapped = baseline_count - sum(counts.values())
    baseline_over_cap = {source: count for source, count in sorted(counts.items()) if count > CAP}
    rows = []
    with tempfile.TemporaryDirectory(prefix=".notebook-additions-", dir=output.parent) as temporary:
        candidate = Path(temporary) / "delivery"
        candidate.mkdir()
        zip_path = candidate / "new-notebook-d3gym-creation.zip"
        with ZipFile(zip_path, "w", ZIP_DEFLATED) as bundle:
            for path in batches:
                report_path = path / "validation-report.json"
                if not report_path.exists():
                    report_path = path / "verification-report.json"
                report = json.loads(report_path.read_text())
                archive_path = path / "new-notebook-d3gym-creation.zip"
                with ZipFile(archive_path if archive_path.exists() else path / "curator-tasks.zip") as source:
                    rows.extend(write_additions(bundle, source, report, seen, fingerprints, counts))
            bundle.writestr("README.md", (
                "# Notebook task additions for D3-Gym\n\n"
                "Use the matched_tasks directory with D3-Gym task creation. This archive contains "
                "reference code and is for curator use. Local reference and evaluator validation "
                "was completed. Upstream D3-Gym stages and independent solver runs are NOT_RUN.\n"
            ))
            bundle.writestr("ATTRIBUTION.json", json.dumps(
                {row["task_id"]: row["dataset"] for row in rows}, indent=2,
            ) + "\n")
        represented = {str(row["source_notebook_id"]) for row in rows}
        summary = {
            "target": TARGET, "verified_tasks": len(rows), "remaining_to_target": max(0, TARGET - len(rows)),
            "source_notebooks": len(represented), "maximum_total_for_represented_notebooks": max(
                (counts[source] for source in represented), default=0,
            ),
            "cumulative_tasks_by_notebook": {source: counts[source] for source in sorted(represented)},
            "upstream_d3_workflow": "NOT_RUN", "tasks": rows,
        }
        if total_target is not None:
            total = baseline_count + len(rows)
            summary.update(
                target=max(0, total_target - baseline_count),
                remaining_to_target=max(0, total_target - total),
                baseline_tasks=baseline_count,
                baseline_tasks_without_notebook_mapping=baseline_unmapped,
                baseline_notebooks_over_cap=baseline_over_cap,
                baseline_tasks_above_notebook_cap=sum(count - CAP for count in baseline_over_cap.values()),
                total_tasks=total,
                total_task_target=total_target,
            )
        with ZipFile(zip_path) as bundle:
            if len(inventory(bundle.namelist())) != len(rows) or bundle.testzip() is not None:
                raise ValueError("Creation archive failed ZIP read-back")
        if include_baseline:
            total = baseline_count + len(rows)
            baseline_zip = baseline / f"{baseline_count}-d3gym-creation.zip"
            combine_creation_archives(baseline_zip, zip_path, candidate / f"{total}-d3gym-creation.zip", total)
        (candidate / "validation-report.json").write_text(json.dumps(summary, indent=2) + "\n")
        candidate.rename(output)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=ROOT / "deliverables/handoff-2000-target")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--total-target", type=int)
    parser.add_argument("--include-baseline", action="store_true")
    parser.add_argument("batches", type=Path, nargs="+")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or ROOT not in output.parents:
        parser.error("Use a new output directory inside the project")
    if args.total_target is not None and args.total_target < 1:
        parser.error("The total target must be positive")
    result = package(
        args.baseline, args.batches, output, args.total_target, include_baseline=args.include_baseline,
    )
    print(f'{result["verified_tasks"]} validated additions from {result["source_notebooks"]} notebooks')


if __name__ == "__main__":
    main()
