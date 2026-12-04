#!/usr/bin/env python3
"""List the reviewed Zenodo shortlist or acquire one bounded pinned source."""

import argparse
import csv
import hashlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "experiments/zenodo_d3_batch"
RECOVERY = ROOT / "experiments/track_b_recovery_estimate"
RAW = ROOT / "data/raw/zenodo-d3-candidates"

sys.path.insert(0, str(RECOVERY))
from acquire_inputs import acquire_file  # noqa: E402
from retrieve import blob_hash, fetch, retrieve  # noqa: E402


def load(path):
    return json.loads(path.read_bytes())


def shortlist():
    selection = load(BATCH / "shortlist.json")
    catalog = load(ROOT / selection["catalog"])
    rows = {row["notebook_id"]: row for row in catalog["notebooks"]}
    selected = []
    for review in selection["notebooks"]:
        row = rows[review["id"]]
        if row["language"] != "python" or not row["matches_exploratory_license_filter"]:
            raise ValueError(f"Shortlist no longer matches catalog metadata: {review['id']}")
        selected.append(
            {
                **review,
                "repository": row["repository"],
                "source_commit": row["source_commit"],
                "path": row["notebook_path"],
                "domain": "github.com",
                "article_doi": row["article_doi"],
                "archived_repository_license": row["archived_repository_license"],
            }
        )
    return selected


def derive_polymer_dataset(folder):
    """Project ten ordered fold pairs onto their labels and scores."""
    phases = ("lamellar", "cylinder", "sphere", "gyroid", "disordered")
    key = "master_chemprop_input"
    projected = io.StringIO(newline="")
    writer = csv.writer(projected, lineterminator="\n")
    writer.writerow(["fold", *(f"label_{p}" for p in phases), *(f"score_{p}" for p in phases)])
    for fold in range(10):
        with (
            (folder / f"input_test_{fold}.csv").open(encoding="utf-8", newline="") as labels,
            (folder / f"predictions_{fold}.csv").open(encoding="utf-8", newline="") as scores,
        ):
            for truth, prediction in zip(
                csv.DictReader(labels), csv.DictReader(scores), strict=True
            ):
                if truth[key] != prediction[key]:
                    raise ValueError(f"Archived label and score order differs in fold {fold}")
                writer.writerow(
                    [fold, *(truth[p] for p in phases), *(prediction[p] for p in phases)]
                )
    return projected.getvalue().encode("utf-8")


def derive_cost_dataset(workbook):
    """Extract input cells and separately read the cached chart values."""
    n = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with ZipFile(workbook) as archive:
        for member in ("xl/sharedStrings.xml", "xl/worksheets/sheet1.xml"):
            if archive.getinfo(member).file_size > 250_000:
                raise ValueError("Workbook member exceeds the extraction limit")
        strings = [
            "".join(item.itertext())
            for item in ElementTree.fromstring(archive.read("xl/sharedStrings.xml")).findall(
                "x:si", n
            )
        ]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    cells = {}
    for cell in sheet.findall(".//x:c", n):
        value = cell.findtext("x:v", namespaces=n)
        if value is not None:
            cells[cell.attrib["r"]] = strings[int(value)] if cell.get("t") == "s" else value
    if [cells[f"A{row}"] for row in (2, 3, 5, 6, 7)] != [
        "Number of sections",
        "Spots per section",
        "Costs per slide",
        "Costs per section",
        "Costs per spot",
    ]:
        raise ValueError("Pinned workbook layout differs from the reviewed cost table")
    projected = io.StringIO(newline="")
    writer = csv.writer(projected, lineterminator="\n")
    writer.writerow(["method", "sections_per_slide", "spots_per_section", "cost_per_slide_eur"])
    expected = []
    for col, method in zip("DCB", ("Visium", "DBiT-seq", "xDBiT"), strict=True):
        if cells[f"{col}1"] != method:
            raise ValueError("Pinned workbook method order differs from the reviewed cost table")
        writer.writerow([method, *(cells[f"{col}{row}"] for row in (2, 3, 5))])
        expected.append(
            {"key": [method], "values": [float(cells[f"{col}{row}"]) for row in (5, 6, 7)]}
        )
    return projected.getvalue().encode("utf-8"), expected


def verify_catalog_inputs(notebook_id, folder):
    config = load(BATCH / "candidates.json")[f"task_zenodo_{notebook_id}"]

    def download(item):
        name, record = item
        data = fetch(record["url"], record["bytes"])
        if (
            len(data) != record["bytes"]
            or blob_hash(data) != record["git_blob_sha1"]
            or hashlib.sha256(data).hexdigest() != record["sha256"]
        ):
            raise ValueError(f"Pinned input differs from the manifest: {name}")
        with (folder / name).open("xb") as stream:
            stream.write(data)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(download, config["source"]["original_input_files"].items()))
    if notebook_id == 74:
        projected, _ = derive_cost_dataset(folder / "costs_xdbit.xlsx")
    else:
        projected = derive_polymer_dataset(folder)
    path = next(name for name in config["files"] if name.startswith("benchmark/datasets/"))
    if hashlib.sha256(projected).hexdigest() != config["files"][path]["sha256"]:
        raise ValueError("Derived input differs from the distributed dataset")
    with (folder / Path(path).name).open("xb") as stream:
        stream.write(projected)


def acquire(notebook_id, attempt, include_inputs=False):
    if not attempt.isascii() or not attempt.isalnum():
        raise ValueError("Use an alphanumeric attempt identifier")
    destination = (RAW / attempt).resolve()
    if RAW not in destination.parents:
        raise ValueError("Acquisition destination must remain in the raw source directory")
    if notebook_id == 18879:
        row = next(
            row for row in load(RECOVERY / "sample.json")["sample"] if row["id"] == notebook_id
        )
    else:
        row = next(row for row in shortlist() if row["id"] == notebook_id)
    destination.mkdir(parents=True, exist_ok=True)
    receipt = retrieve(row, destination)
    folder = destination / str(notebook_id)
    if notebook_id == 18879 and receipt["source_status"] == "PINNED_VERIFIED":
        frozen = next(
            row for row in load(RECOVERY / "source-receipt.json") if row["id"] == notebook_id
        )
        for key in ("source_sha256", "git_blob_sha1", "license_sha256", "license_spdx"):
            if receipt.get(key) != frozen[key]:
                raise ValueError(f"Acquired 18879 source differs from the recovery receipt: {key}")
        asset = load(RECOVERY / "assets.json")[str(notebook_id)]
        receipt["datasets"] = {}
        try:
            for name, metadata in asset["files"].items():
                acquire_file(row, name, metadata, asset["dataset_release_ref"], folder)
                receipt["datasets"][name] = metadata
        except (OSError, ValueError) as exc:
            receipt["input_status"] = "BLOCKED"
            receipt["input_reason"] = f"{type(exc).__name__}: {exc}"
        else:
            receipt["input_status"] = "VERIFIED"
    elif include_inputs and receipt["source_status"] == "PINNED_VERIFIED":
        try:
            verify_catalog_inputs(notebook_id, folder)
        except (OSError, ValueError) as exc:
            receipt["input_status"] = "BLOCKED"
            receipt["input_reason"] = f"{type(exc).__name__}: {exc}"
        else:
            receipt["input_status"] = "VERIFIED"
    with (folder / "source-receipt.local.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--notebook", type=int, choices=[18879, *(row["id"] for row in shortlist())]
    )
    parser.add_argument("--attempt", default="acquisition01")
    parser.add_argument(
        "--inputs", action="store_true", help="Verify and reconstruct reviewed data"
    )
    args = parser.parse_args()
    if args.notebook is None:
        print(json.dumps(shortlist(), indent=2))
        return 0
    if args.inputs and args.notebook not in (74, 4083, 18879):
        parser.error("--inputs requires a reviewed candidate notebook")
    receipt = acquire(args.notebook, args.attempt, args.inputs)
    print(json.dumps(receipt, indent=2))
    return int(
        receipt["source_status"] != "PINNED_VERIFIED"
        or receipt["license_status"] != "PINNED_VERIFIED"
        or ((args.inputs or args.notebook == 18879) and receipt.get("input_status") != "VERIFIED")
    )


if __name__ == "__main__":
    raise SystemExit(main())
