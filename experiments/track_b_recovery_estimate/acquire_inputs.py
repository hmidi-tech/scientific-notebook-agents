"""Fetch and verify only the public, pinned inputs used in the two repairs."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote

from retrieve import RAW, fetch

HERE = Path(__file__).resolve().parent
MEDIA = "https://media.githubusercontent.com/media"
LFS_VERSION = "version https://git-lfs.github.com/spec/v1"


def acquire_file(row, filename, metadata, release, folder):
    path = quote(metadata["upstream_path"], safe="/")
    repository = row["repository"]
    pinned = f"{repository}/{row['source_commit']}/{path}"
    limit = metadata["bytes"]
    expected = metadata["sha256"]
    if release:
        pointer = f"{LFS_VERSION}\noid sha256:{expected}\nsize {limit}\n".encode()
        current = fetch(f"{RAW}/{pinned}", 400)
        published = fetch(f"{RAW}/{repository}/{release}/{path}", 400)
        if current != pointer or published != pointer:
            raise ValueError(f"Git LFS object for {filename} differs from the Zenodo-linked release")
        data = fetch(f"{MEDIA}/{pinned}", limit)
    else:
        data = fetch(f"{RAW}/{pinned}", limit)
    if len(data) != limit or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Source bytes differ from the recorded {filename} input")
    with (folder / filename).open("xb") as stream:
        stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Existing notebook acquisition directory")
    args = parser.parse_args()
    raw = args.raw.resolve(strict=True)
    if HERE.parents[1] / "data" / "raw" not in raw.parents:
        parser.error("Destination must be under data/raw")
    sample = {str(row["id"]): row for row in json.loads((HERE / "sample.json").read_text())["sample"]}
    assets = json.loads((HERE / "assets.json").read_text())
    for notebook_id, asset in assets.items():
        for filename, metadata in asset["files"].items():
            acquire_file(
                sample[notebook_id], filename, metadata, asset.get("dataset_release_ref"),
                raw / notebook_id,
            )


if __name__ == "__main__":
    main()
