"""Acquire the original battery notebooks and their explicitly named measurements."""

import argparse
import hashlib
import json
import re
import subprocess
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/raw/track-b-battery-8276087"
DOWNLOAD = "https://zenodo.org/records/8276087/files/"
INDEX = DATA / "inputs.json"


def save_index(receipts):
    path = INDEX.with_suffix(".tmp")
    path.write_text(json.dumps(receipts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    path.replace(INDEX)


def download(record):
    name = record["key"]
    url = DOWNLOAD + quote(name) + "?download=1"
    target = DATA / name
    temporary = target.with_suffix(target.suffix + ".download")
    try:
        result = subprocess.run(
            [
                "curl",
                "-fsSL",
                "--connect-timeout",
                "8",
                "--max-time",
                "130",
                "--retry",
                "1",
                "--retry-max-time",
                "20",
                "--max-filesize",
                str(record["size"]),
                "-o",
                str(temporary),
                url,
            ],
            capture_output=True,
            timeout=145,
            check=False,
        )
        if result.returncode:
            raise OSError(f"download error {result.returncode}")
        with temporary.open("rb") as stream:
            actual = hashlib.file_digest(stream, "md5").hexdigest()
        if temporary.stat().st_size != record["size"] or "md5:" + actual != record["checksum"]:
            raise ValueError("published size or checksum mismatch")
        with temporary.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        temporary.replace(target)
        return name, {"url": url, "sha256": digest, "md5": actual, "bytes": record["size"]}, None
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        return name, None, str(error)
    finally:
        temporary.unlink(missing_ok=True)


def acquire(index, requested, records, byte_budget, *, jobs, began):
    existing_by_name = {name.casefold() for name in index}
    pending = sorted(
        (records[name] for name in requested if name not in existing_by_name and name in records),
        key=lambda row: (row["size"], row["key"]),
    )
    wave = []
    for entry in pending:
        if entry["size"] > byte_budget:
            continue
        wave.append(entry)
        byte_budget -= entry["size"]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for start in range(0, len(wave), jobs):
            if time.monotonic() - began > 440:
                break
            batch = [pool.submit(download, entry) for entry in wave[start : start + jobs]]
            for future in as_completed(batch):
                name, info, failure = future.result()
                if info is not None:
                    index[name] = info
                    save_index(index)
                print(name, info["bytes"] if info else failure, flush=True)
    return byte_budget


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", type=Path, required=True)
    parser.add_argument("--byte-limit", type=int, required=True)
    parser.add_argument("--jobs", type=int, choices=range(1, 13), default=8)
    args = parser.parse_args()
    began = time.monotonic()
    metadata = json.loads((DATA / "record-metadata.json").read_text())
    if metadata["id"] != 8276087 or metadata["metadata"]["license"]["id"] != "cc-by-4.0":
        raise ValueError("Unexpected record identity or license")
    records = {
        row["key"].casefold(): row
        for row in metadata["files"]
        if re.fullmatch(r"[A-Za-z0-9_.-]+", row["key"])
    }
    with tarfile.open(args.team, "r:gz") as archive:
        member = archive.getmember("candidate-specifications/candidates-1020.json")
        if not member.isfile() or member.size > 3_000_000:
            raise ValueError("Unexpected candidate specifications")
        candidates = json.load(archive.extractfile(member))
    names = {
        Path(row["source_path"]).name.casefold()
        for row in candidates
        if row["repository"] == "zenodo/8276087"
    }
    index = json.loads(INDEX.read_text()) if INDEX.exists() else {}
    allowed = args.byte_limit - sum(entry["bytes"] for entry in index.values())
    if allowed < 0:
        raise ValueError("Existing inputs exceed the specified download limit")
    allowed = acquire(index, names, records, allowed, jobs=args.jobs, began=began)
    inputs = set()
    for name in index:
        if name.casefold() not in names:
            continue
        notebook = json.loads((DATA / name).read_text(encoding="utf-8"))
        for cell in notebook["cells"]:
            if cell["cell_type"] == "code":
                code = "".join(cell["source"])
                inputs.update(
                    path.casefold()
                    for path in re.findall(
                        r"read_csv\(['\"]([A-Za-z0-9_.-]+\.csv)['\"]",
                        code,
                        flags=re.I,
                    )
                )
    predicted = sum(records[name]["size"] for name in inputs if name in records)
    print(f"{len(inputs)} source-named CSVs, published bytes {predicted}", flush=True)
    acquire(index, inputs, records, allowed, jobs=args.jobs, began=began)
    print(f"{len(index)} verified files, {sum(entry['bytes'] for entry in index.values())} bytes")


if __name__ == "__main__":
    main()
