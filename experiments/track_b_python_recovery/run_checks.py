"""Run and score reviewed Python recovery slices using the isolated Track B runner."""

import argparse
import hashlib
import json
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from cases import DEFINITIONS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "track_b_recovery_estimate"))
from replay import docker, isolated_run  # noqa: E402

IMAGE_TAG = "sna-track-b-python-recovery:20261203"
PERMISSIVE = {"mit", "bsd-2-clause", "bsd-3-clause", "apache-2.0", "cc0-1.0", "cc-by-4.0"}


def load_receipts():
    receipts = json.loads((HERE / "acquisition.json").read_text(encoding="utf-8"))
    visual = HERE / "visual-acquisition.json"
    if visual.exists():
        receipts.extend(json.loads(visual.read_text(encoding="utf-8")))
    for name in ("input-receipt.json", "cyclands-inputs.json", "holoviews-input-receipt.json"):
        inputs = HERE / name
        if not inputs.exists():
            continue
        assets = json.loads(inputs.read_text(encoding="utf-8"))
        for receipt in receipts:
            receipt["files"].extend(
                {**entry, "status": "PINNED_VERIFIED"} for entry in assets.get(receipt["repository"], [])
            )
    return {(r["repository"], r["revision"]): r for r in receipts}


def checked_file(directory, receipt):
    file = directory / receipt["path"]
    contents = file.read_bytes()
    if len(contents) != receipt["bytes"] or hashlib.sha256(contents).hexdigest() != receipt["sha256"]:
        raise ValueError(f"Recorded source bytes changed for {receipt['path']}")
    return contents


def compare(values, expected, atol, rtol):
    if len(values) != len(expected) or not expected:
        return {"passed": False, "reason": "Unexpected output length"}
    if any(type(value) not in (float, int) or not math.isfinite(value) for value in values):
        return {"passed": False, "reason": "Nonfinite or nonnumeric output"}
    errors = [abs(actual - reference) for actual, reference in zip(values, expected)]
    return {
        "passed": all(error <= atol + rtol * abs(v) for error, v in zip(errors, expected)),
        "compared_values": len(values),
        "max_absolute_error": max(errors),
    }


def status_without_definition(row):
    if row["id"] == 986:
        return "SEPARATE_PLOTTING_PACKAGE_AND_DATA_REQUIRED"
    if row["id"] in {23426, 23430, 23433}:
        return "PINNED_SYMLINK_ALIAS"
    if row["id"] == 25439:
        return "INTERACTIVE_LOCAL_PACKAGE_UNAVAILABLE"
    if row["id"] == 8145:
        return "EXERCISE_REQUIRES_MULTIPLE_DEPENDENCIES"
    return "NOT_SELECTED"


def run_one(row, receipts, raw, image):
    notebook_id = row["id"]
    record = {"id": notebook_id, "cohort": row["cohort"]}
    receipt = receipts[row["repository"], row["revision"]]
    pinned = {f["path"]: f for f in receipt["files"] if f["status"] == "PINNED_VERIFIED"}
    if row["path"] not in pinned or receipt.get("license_path") not in pinned:
        return {**record, "status": "SOURCE_OR_LICENSE_UNVERIFIED"}
    directory = raw / row["repository"] / row["revision"]
    checked_file(directory, pinned[receipt["license_path"]])
    notebook = checked_file(directory, pinned[row["path"]])
    if notebook_id not in DEFINITIONS:
        return {**record, "status": status_without_definition(row)}
    if row["license_key"] not in PERMISSIVE:
        return {**record, "status": "LICENSE_REVIEW_REQUIRED"}
    family, prepare, evidence_type = DEFINITIONS[notebook_id]
    assets = {
        path: checked_file(directory, file).decode("utf-8")
        for path, file in pinned.items()
        if path.endswith((".py", ".csv", ".geojson", "_license.txt"))
    }
    document = json.loads(notebook)
    try:
        case = prepare(document, assets)
    except (KeyError, ValueError, SyntaxError, StopIteration) as error:
        return {**record, "status": "PREPARATION_UNRESOLVED", "error": type(error).__name__}
    payload = {"mode": "repair", "source": case["source"], "inputs": case["inputs"]}
    runs = []
    references = []
    for _ in range(2):
        run = isolated_run(image, payload)
        values = run.pop("values", None)
        supplied = run.pop("reference_inputs", None)
        if run["status"] == "EXECUTED" and values is not None:
            expected = case["expected"](supplied) if callable(case["expected"]) else case["expected"]
            references.append(expected)
            run["check"] = compare(values, expected, case["atol"], case["rtol"])
            run["output_sha256"] = hashlib.sha256(
                json.dumps([values, supplied], allow_nan=False, separators=(",", ":")).encode()
            ).hexdigest()
        runs.append(run)
    control = {"evidence_type": "SYNTHETIC", "status": "NOT_RUN"}
    if references:
        wrong = references[0].copy()
        wrong[0] += max(1.0, abs(wrong[0]) * 0.01)
        control = {
            "evidence_type": "SYNTHETIC",
            **compare(wrong, references[0], case["atol"], case["rtol"]),
        }
    passed = (
        all(run.get("check", {}).get("passed", False) for run in runs)
        and runs[0]["output_sha256"] == runs[1]["output_sha256"]
        and not control["passed"]
    )
    result = {
        **record,
        "status": "VALIDATED_CALCULATION" if passed else "VALIDATION_FAILED",
        "evidence_type": evidence_type,
        "calculation_family": family,
        "code_license_key": row["license_key"],
        "data_terms": case.get("data_terms", "Generated numerical input"),
        "notebook_sha256": pinned[row["path"]]["sha256"],
        "recovery_source_sha256": hashlib.sha256(case["source"].encode()).hexdigest(),
        "runs": runs,
        "negative_control": control,
        "absolute_tolerance": case["atol"],
        "relative_tolerance": case["rtol"],
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--image", default=IMAGE_TAG)
    parser.add_argument("--ids", nargs="+", type=int)
    args = parser.parse_args()
    if ROOT not in args.output.resolve().parents:
        parser.error("Choose an output below the project root")
    image = docker("image", "inspect", "--format", "{{.Id}}", args.image).strip()
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("The local Docker image did not resolve to a digest")
    receipts = load_receipts()
    rows = json.loads((HERE / "cohort.json").read_text(encoding="utf-8"))["review_batch"]
    if args.ids:
        rows = [row for row in rows if row["id"] in args.ids]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(
            lambda row: run_one(row, receipts, args.raw, image), rows
        ))
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"image": image, "cases": results}, stream, indent=2, allow_nan=False)
        stream.write("\n")
    for row in results:
        print(row["id"], row["status"])


if __name__ == "__main__":
    main()
