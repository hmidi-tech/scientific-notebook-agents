"""Inventory source access and the remaining task allowance per notebook."""

import argparse
import ast
import json
import re
import warnings
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from scripts.extend_handoff import ROOT, checksum, static_computations

INPUT_FUNCTIONS = {
    "read_csv", "read_excel", "read_table", "read_parquet", "read_fwf", "load_dataset",
    "open_dataset", "loadtxt", "genfromtxt", "fetch_openml", "read_file",
}


def literal_inputs(archive, source):
    calls = set()
    for cell in json.loads(archive.read(source["path"]))["cells"]:
        if cell.get("cell_type") != "code":
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            try:
                parsed = ast.parse(cell["source"])
            except SyntaxError:
                continue
        for node in ast.walk(parsed):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            function = node.func.attr if isinstance(node.func, ast.Attribute) else (
                node.func.id if isinstance(node.func, ast.Name) else None
            )
            argument = node.args[0]
            if function in INPUT_FUNCTIONS and isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                basename = argument.value.rsplit("/", 1)[-1]
                if re.fullmatch(r"[a-zA-Z0-9_. -]{1,100}", basename):
                    calls.add((function, basename))
    return sorted(calls)


def summarize(source_package, handoff, addition_reports):
    prior = json.loads((handoff / "notebook-coverage.json").read_text())
    with ZipFile(handoff / "2025-matched-tasks.zip") as previous:
        old_ids = {name.split("/")[1] for name in previous.namelist()
                   if name.startswith("matched_tasks/") and name.endswith("/task_instruction.txt")}
    existing = Counter({
        row["notebook_id"]: len(old_ids.intersection(row["accepted_team_tasks"] + row["validated_track_b_tasks"]))
        for row in prior
    })
    additions = Counter()
    task_ids = set()
    for path in addition_reports:
        for task in json.loads(path.read_text())["tasks"]:
            name = task["task_id"]
            if name in old_ids or name in task_ids or task["validation"] != "REFERENCE_AND_EVALUATOR_VALIDATED":
                raise ValueError(f"Unexpected or duplicate addition: {name}")
            task_ids.add(name)
            additions[task["source_notebook_id"]] += 1
    decisions = []
    with ZipFile(source_package) as archive:
        recovered = json.loads(archive.read("manifest.json"))["notebooks"]
        historical = json.loads(archive.read("catalog/historical-matching-879.json"))["notebooks"]
        input_receipts = json.loads(archive.read("inputs/index.json"))
        verified_inputs = {
            entry["sha256"] for name, entry in input_receipts.items()
            if entry.get("terms_url") and checksum(archive.read(name)) == entry["sha256"]
        }
        for source in recovered + historical:
            notebook = source["notebook_id"]
            registered = source.get("bundled_inputs_by_sha256", {})
            count = existing[notebook] + additions[notebook]
            if additions[notebook] and count > 10:
                raise ValueError(f"Notebook addition exceeds its limit: {notebook}")
            local = "source_repository" in source
            if not local:
                status = "ACQUIRE_PINNED_NOTEBOOK"
            elif any(digest in verified_inputs for digest in registered):
                status = "BUNDLED_INPUT_WITH_TERMS"
            elif source.get("input_sha256"):
                status = "LOCATE_RECORDED_INPUT_AND_REVIEW_TERMS"
            else:
                status = "SCAN_FOR_INLINE_OR_EXTERNAL_INPUT"
            _, operations = static_computations(archive, source) if local else (0, [])
            inputs = literal_inputs(archive, source) if local else []
            decisions.append({
                "notebook_id": notebook,
                "repository": source.get("source_repository", source.get("repository")),
                "notebook_path": source.get("source_path", source.get("notebook_path")),
                "source_intake_status": status, "operations": operations,
                "literal_input_calls": inputs, "previous_tasks": existing[notebook],
                "validated_additions": additions[notebook], "remaining_slots": max(0, 10-count),
            })
    priority = {"BUNDLED_INPUT_WITH_TERMS": 0, "LOCATE_RECORDED_INPUT_AND_REVIEW_TERMS": 1,
                "SCAN_FOR_INLINE_OR_EXTERNAL_INPUT": 2, "ACQUIRE_PINNED_NOTEBOOK": 3}
    decisions.sort(key=lambda row: (priority[row["source_intake_status"]],
                                    not row["remaining_slots"], -len(row["operations"]), row["notebook_id"]))
    return {
        "target_new_tasks": 2000, "maximum_per_notebook": 10,
        "minimum_sources_even_at_full_capacity": 200, "validated_new_tasks": len(task_ids),
        "remaining_to_target": 2000 - len(task_ids), "notebooks_indexed": len(decisions),
        "intake_counts": dict(Counter(row["source_intake_status"] for row in decisions)),
        "bounded_capacity_of_currently_bundled_notebooks": sum(
            row["remaining_slots"] for row in decisions
            if row["source_intake_status"] == "BUNDLED_INPUT_WITH_TERMS"
        ),
        "notebooks": decisions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--additions", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new file inside the project")
    result = summarize(
        ROOT / "deliverables/zenodo-notebooks-complete.zip",
        ROOT / "deliverables/handoff-2000-target", args.additions,
    )
    with output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({key: val for key, val in result.items() if key != "notebooks"}, indent=2))


if __name__ == "__main__":
    main()
