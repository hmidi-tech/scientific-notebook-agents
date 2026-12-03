"""Fetch pinned public files for the reviewed Python notebook cohort."""

import argparse
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "track_b_recovery_estimate"))
from retrieve import API, RAW, blob_hash, fetch  # noqa: E402

MAX_FILE = 5_000_000
MAX_TREE = 3_000_000
LICENSE_NAMES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING")
SUPPORTING_FILES = {
    "lukassnoek/NI-edu": ("weight_height_data.npz", "data_contrast_example.npz"),
    "pastas/pastas": (
        "pastas/rfunc.py", "pastas/stats/signatures.py",
        "doc/examples/data_notebook_20/head_threshold.csv",
        "doc/examples/data_wagna/head_wagna.csv",
    ),
    "U-Shift/cyclands": ("README.md",),
    "pyviz/holoviews": ("examples/assets/energy.csv",),
}


def save_file(repository, revision, entry, folder):
    path = PurePosixPath(entry["path"])
    if path.is_absolute() or ".." in path.parts or entry["size"] > MAX_FILE:
        raise ValueError("File path or size is outside the acquisition limits")
    url = f"{RAW}/{repository}/{revision}/{quote(path.as_posix(), safe='/')}"
    content = fetch(url, MAX_FILE)
    if len(content) != entry["size"] or blob_hash(content) != entry["sha"]:
        raise ValueError("Source bytes differ from the pinned Git object")
    destination = folder / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if destination.read_bytes() != content:
            raise ValueError("An existing local file differs from the verified bytes")
    else:
        with destination.open("xb") as output:
            output.write(content)
    return {
        "path": path.as_posix(), "url": url, "git_blob_sha1": entry["sha"],
        "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content),
    }


def acquire_repository(batch, root):
    row = batch[0]
    repository, revision = row["repository"], row["revision"]
    record = {"repository": repository, "revision": revision, "files": []}
    if not (
        row["domain"] == "github.com"
        and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
        and re.fullmatch(r"[a-f0-9]{40}", revision)
    ):
        return {**record, "status": "INVALID_SOURCE_METADATA"}
    try:
        endpoint = f"{API}/{repository}/git/trees/{revision}?recursive=1"
        tree = json.loads(fetch(endpoint, MAX_TREE))
        if tree["truncated"]:
            raise ValueError("The GitHub tree is truncated")
        blobs = {entry["path"]: entry for entry in tree["tree"] if entry["type"] == "blob"}
    except (OSError, ValueError, KeyError) as error:
        return {**record, "status": "TREE_UNAVAILABLE", "error": type(error).__name__}
    folder = root / repository / revision
    license_path = next((name for name in LICENSE_NAMES if name in blobs), None)
    record["license_path"] = license_path
    selected = {r["path"] for r in batch}
    if license_path:
        selected.add(license_path)
    for target in SUPPORTING_FILES.get(repository, ()):
        matches = sorted(name for name in blobs if name == target or name.endswith("/" + target))
        selected.update(matches[:5])
    for path in sorted(selected):
        try:
            entry = save_file(repository, revision, blobs[path], folder)
            record["files"].append({**entry, "status": "PINNED_VERIFIED"})
        except (OSError, ValueError, KeyError) as error:
            record["files"].append({
                "path": path, "status": "UNAVAILABLE", "error": type(error).__name__,
                "http_status": getattr(error, "code", None),
            })
    return {**record, "status": "REVIEWED_TREE"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--ids", nargs="+", type=int)
    args = parser.parse_args()
    raw = (ROOT / "data" / "raw").resolve()
    if raw not in args.destination.resolve().parents or ROOT not in args.receipt.resolve().parents:
        parser.error("Keep raw files under data/raw and receipts under the project root")
    groups = {}
    for row in json.loads(args.cohort.read_text(encoding="utf-8"))["review_batch"]:
        if args.ids is None or row["id"] in args.ids:
            groups.setdefault((row["repository"], row["revision"]), []).append(row)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda batch: acquire_repository(batch, args.destination), groups.values()))
    with args.receipt.open("x", encoding="utf-8") as stream:
        json.dump(results, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
