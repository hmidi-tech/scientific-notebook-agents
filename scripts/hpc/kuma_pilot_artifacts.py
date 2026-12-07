"""Fetch and verify only the pinned public Qwen files for the approved pilot."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

REPO = "Qwen/Qwen2.5-Coder-14B-Instruct"
REVISION = "aedcc2d42b622764e023cf882b6652e646b95671"
PUBLIC_ROOT = "https://huggingface.co"
WEIGHT_LIMIT = 32 * 1024**3
SMALL_FILES = {
    "LICENSE",
    "config.json",
    "generation_config.json",
    "merges.txt",
    "model.safetensors.index.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.json",
}


def pinned_files():
    url = f"{PUBLIC_ROOT}/api/models/{REPO}/tree/{REVISION}"
    with urlopen(url, timeout=20) as response:
        rows = json.loads(response.read(200_000))
    files = [
        row
        for row in rows
        if row["type"] == "file"
        and (
            row["path"] in SMALL_FILES
            or re.fullmatch(r"model-\d{5}-of-\d{5}\.safetensors", row["path"])
        )
    ]
    names = {row["path"] for row in files}
    if not SMALL_FILES <= names or sum(path.endswith(".safetensors") for path in names) != 6:
        raise ValueError("Unexpected files in the pinned model snapshot")
    if sum(row["size"] for row in files) > WEIGHT_LIMIT:
        raise ValueError("Pinned snapshot exceeds approved size")
    return files


def digest_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(folder, row):
    path = folder / row["path"]
    lfs_sha = row.get("lfs", {}).get("oid")
    if path.exists() and path.stat().st_size == row["size"]:
        digest = digest_file(path)
        if not lfs_sha or digest == lfs_sha:
            return {"file": path.name, "bytes": row["size"], "sha256": digest}
    with (
        urlopen(f"{PUBLIC_ROOT}/{REPO}/resolve/{REVISION}/{path.name}", timeout=25) as source,
        path.with_suffix(path.suffix + ".part").open("wb") as output,
    ):
        size = 0
        digest = hashlib.sha256()
        git_digest = hashlib.sha1(f"blob {row['size']}\0".encode())
        for chunk in iter(lambda: source.read(4 * 1024**2), b""):
            size += len(chunk)
            if size > row["size"]:
                raise ValueError(f"Model asset exceeds the approved size of {path.name}")
            digest.update(chunk)
            git_digest.update(chunk)
            output.write(chunk)
        digest = digest.hexdigest()
    if size != row["size"] or (
        digest != lfs_sha if lfs_sha else git_digest.hexdigest() != row["oid"]
    ):
        raise ValueError(f"Pinned model checksum mismatch for {path.name}")
    path.with_suffix(path.suffix + ".part").replace(path)
    print(f"Verified model file {path.name} ({size} bytes)", flush=True)
    return {"file": path.name, "bytes": size, "sha256": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    folder = parser.parse_args().snapshot
    if (
        folder.name != REVISION
        or not folder.is_absolute()
        or not folder.is_relative_to("/home/hmidi/scientific-factory/.runtime")
    ):
        raise ValueError("Use the revision-named directory in the approved shared pilot area")
    files = pinned_files()
    print(
        f"Model {REPO}@{REVISION}, {sum(row['size'] for row in files)} declared bytes", flush=True
    )
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        receipts = list(pool.map(lambda row: fetch(folder, row), files))
    manifest = folder / "sha256.json"
    temp = manifest.with_suffix(".tmp")
    temp.write_text(json.dumps(receipts, indent=2) + "\n")
    temp.replace(manifest)


if __name__ == "__main__":
    main()
