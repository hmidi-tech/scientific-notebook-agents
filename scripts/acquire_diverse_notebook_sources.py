"""Acquire pinned public notebook inputs for the diverse task expansion."""

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "deliverables/zenodo-notebooks-complete.zip"
FILE_LIMIT = 400_000
SUPPORTED = {
    "mit",
    "bsd-2-clause",
    "bsd-3-clause",
    "apache-2.0",
    "cc-by-4.0",
    "cc0-1.0",
    "unlicense",
}
SKIP = re.compile(r"virus|virolog|pathogen|plasmid|synthesi[sz]|cas9|molecular.dock|exploit", re.I)


def candidates(catalog_path=CATALOG):
    if catalog_path.suffix == ".json":
        catalog = json.loads(catalog_path.read_bytes())
    else:
        with ZipFile(catalog_path) as archive:
            catalog = json.loads(archive.read("catalog/historical-matching-879.json"))
    repos = defaultdict(deque)
    for row in catalog["notebooks"]:
        if row["archived_repository_license"] not in SUPPORTED:
            continue
        if row.get("language") != "python" or SKIP.search(
            row["repository"] + "/" + row["notebook_path"]
        ):
            continue
        repos[row["repository"]].append(row)
    groups = deque(repos[repo] for repo in sorted(repos))
    while groups:
        group = groups.popleft()
        yield group.popleft()
        if group:
            groups.append(group)


def acquire(row, target):
    notebook = PurePosixPath(row["notebook_path"])
    repository, revision = row["repository"], row["source_commit"]
    if (
        not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
        or not re.fullmatch(r"[a-f0-9]{40}", revision)
        or notebook.is_absolute()
        or ".." in notebook.parts
    ):
        return {**row, "status": "INVALID_SOURCE_PATH"}
    pinned_path = quote(str(notebook), safe="/")
    url = f"https://raw.githubusercontent.com/{repository}/{revision}/{pinned_path}"
    path = target / f"{row['notebook_id']}.ipynb"
    result = {**row, "pinned_url": url}
    try:
        if not path.exists():
            temporary = path.with_suffix(".part")
            response = subprocess.run(
                [
                    "curl",
                    "--disable",
                    "-fsS",
                    "--proto",
                    "=https",
                    "--max-redirs",
                    "0",
                    "--connect-timeout",
                    "6",
                    "--max-time",
                    "16",
                    "--max-filesize",
                    str(FILE_LIMIT),
                    "--output",
                    str(temporary),
                    url,
                ],
                capture_output=True,
                timeout=20,
                check=False,
            )
            if response.returncode:
                temporary.unlink(missing_ok=True)
                return {
                    **result,
                    "status": "SOURCE_UNAVAILABLE",
                    "curl_exit_code": response.returncode,
                }
            temporary.rename(path)
        data = path.read_bytes()
        document = json.loads(data)
        cells = document.get("cells", [])
        if len(data) > FILE_LIMIT or not cells:
            return {**result, "status": "SOURCE_FORMAT_UNSUPPORTED"}
        return {
            **result,
            "status": "ACQUIRED_FOR_REVIEW",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "code_cells": sum(c.get("cell_type") == "code" for c in cells),
            "dataset_rights_status": "NOT_REVIEWED",
        }
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {**result, "status": "SOURCE_UNAVAILABLE"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, required=True)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or args.offset < 0 or not 1 <= args.limit <= 120:
        parser.error("Use a project directory and a bounded notebook selection")
    sources = list(candidates(args.catalog))[args.offset : args.offset + args.limit]
    output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(lambda row: acquire(row, output), sources))
    (output / "acquisition-receipt.json").write_text(json.dumps(results, indent=2) + "\n")
    print(
        "attempted",
        len(results),
        "successful bytes",
        sum(row.get("bytes", 0) for row in results),
        "statuses",
        dict(Counter(row["status"] for row in results)),
        flush=True,
    )


if __name__ == "__main__":
    main()
