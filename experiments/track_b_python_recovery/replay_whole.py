"""Replay a reviewed batch of public examples from top to bottom."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from run_checks import HERE, IMAGE_TAG, ROOT, checked_file, docker, isolated_run, load_receipts

VISUAL_EXAMPLES = {
    20303, 20313, 20317, 20319, 20321, 20322, 20324, 20325, 20329, 20333,
    20339, 20344, 20345, 20348, 20440, 20454, 20462, 20464,
}
WIDGET_EXAMPLES = {4417, 4425, 4432, 4435}
NUMERICAL_EXAMPLES = {16332}


def review_setup(source):
    statements = [
        line.strip() for line in source.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    return (
        bool(statements)
        and all(line.startswith("%pip install -q ") for line in statements)
    )


def replay(row, receipts, raw, image):
    notebook_id = row["id"]
    record = {"id": notebook_id, "cohort": row["cohort"], "evidence_type": "LOCAL_EXECUTION"}
    receipt = receipts[row["repository"], row["revision"]]
    verified = {r["path"]: r for r in receipt["files"] if r["status"] == "PINNED_VERIFIED"}
    directory = raw / row["repository"] / row["revision"]
    if row["path"] not in verified or receipt["license_path"] not in verified:
        return {**record, "status": "SOURCE_OR_LICENSE_UNVERIFIED"}
    checked_file(directory, verified[receipt["license_path"]])
    source = checked_file(directory, verified[row["path"]])
    document = json.loads(source)
    cells = []
    omitted = []
    for index, cell in enumerate(document["cells"]):
        if cell["cell_type"] != "code":
            continue
        text = "".join(cell["source"]).strip()
        if not text or all(line.lstrip().startswith("#") or not line.strip() for line in text.splitlines()):
            continue
        if notebook_id in WIDGET_EXAMPLES and review_setup(text):
            omitted.append(index)
            continue
        cells.append({"index": index, "source": text})
    if notebook_id == 20462:
        data_path = "examples/assets/energy.csv"
        csv_input = checked_file(directory, verified[data_path]).decode("utf-8")
        data_cell = next(cell for cell in cells if cell["index"] == 2)
        original = "pd.read_csv('../../../assets/energy.csv')"
        if data_cell["source"].count(original) != 1:
            raise ValueError("Expected the archived relative data path")
        data_cell["source"] = "from io import StringIO\n" + data_cell["source"].replace(
            original, f"pd.read_csv(StringIO({csv_input!r}))"
        )
    if not cells or len(cells) > 30:
        return {**record, "status": "OUTSIDE_CELL_LIMIT"}
    payload = {"mode": "repair", "inputs": {"cells": cells}, "source": (HERE / "headless.py").read_text()}
    runs = [isolated_run(image, payload) for _ in range(2)]
    passed = all(
        run["status"] == "EXECUTED" and len(run["executed_cells"]) == len(cells)
        and not run["errors"]
        for run in runs
    )
    return {
        **record,
        "status": "PASSED_HEADLESS_TWICE" if passed else "UNRESOLVED_HEADLESS",
        "notebook_sha256": hashlib.sha256(source).hexdigest(),
        "selected_code_cells": len(cells),
        "omitted_install_cells": omitted,
        "input_path_replacement": notebook_id == 20462,
        "runs": runs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ids", nargs="+", type=int)
    parser.add_argument("--image", default=IMAGE_TAG)
    args = parser.parse_args()
    if ROOT not in args.output.resolve().parents:
        parser.error("Choose an output below the project root")
    rows = json.loads((HERE / "cohort.json").read_text(encoding="utf-8"))["review_batch"]
    rows = [row for row in rows if row["id"] in VISUAL_EXAMPLES | WIDGET_EXAMPLES | NUMERICAL_EXAMPLES]
    if args.ids is not None:
        rows = [row for row in rows if row["id"] in args.ids]
    receipts = load_receipts()
    image = docker("image", "inspect", "--format", "{{.Id}}", args.image).strip()
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda row: replay(row, receipts, args.raw, image), rows))
    with args.output.open("x", encoding="utf-8") as f:
        json.dump({"image": image, "cases": results}, f, indent=2, allow_nan=False)
        f.write("\n")
    for row in results:
        print(row["id"], row["status"], [run["status"] for run in row.get("runs", [])])


if __name__ == "__main__":
    main()
