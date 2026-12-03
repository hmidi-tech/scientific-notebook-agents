"""Verify selected publisher-provided CYCLANDS city archives and data notices."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REPOSITORY = "U-Shift/cyclands"
REVISION = "9d020cffd8237b68ce6021e0f61e8dacd12d07bb"
ENDPOINT = "https://zenodo.org/records/5603036/files"
ARCHIVES = {
    "barcelona": "347fb3be8d25c3ca70bc45da534390f0",
    "helsinki": "b6572f5616ceb5a9c6ca2703a8bb6fa3",
    "nantes": "3bf2fdcef6c3a613a9faedfdffefe43f",
}
MAX_ARCHIVE = 1_000_000
MAX_MEMBER = 12_000_000


def acquire_city(city, folder):
    url = f"{ENDPOINT}/{city}.zip"
    request = Request(url, headers={"User-Agent": "scientific-notebook-recovery"})
    with urlopen(request, timeout=12) as response:
        if urlsplit(response.url).hostname != "zenodo.org":
            raise ValueError("Unexpected public data host")
        data = response.read(MAX_ARCHIVE + 1)
    if len(data) > MAX_ARCHIVE or hashlib.md5(data).hexdigest() != ARCHIVES[city]:
        raise ValueError(f"Publisher archive failed verification for {city}")
    members = []
    with ZipFile(BytesIO(data)) as archive:
        for entry in archive.infolist():
            name = PurePosixPath(entry.filename).name
            if not name.startswith("cycling_safety_") or not name.endswith(
                (".csv", ".geojson", "_license.txt")
            ):
                continue
            if entry.file_size > MAX_MEMBER:
                raise ValueError("Archive member exceeds the input limit")
            content = archive.read(entry)
            path = Path("zipped_data") / city / name
            file = folder / path
            file.parent.mkdir(parents=True, exist_ok=True)
            if file.exists():
                if file.read_bytes() != content:
                    raise ValueError("Existing data differ from publisher bytes")
            else:
                with file.open("xb") as stream:
                    stream.write(content)
            members.append({
                "path": path.as_posix(), "archive_member": entry.filename, "url": url,
                "archive_md5": ARCHIVES[city], "sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
            })
    return members


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if (
        (ROOT / "data/raw").resolve() not in args.raw.resolve().parents
        or ROOT not in args.receipt.resolve().parents
    ):
        parser.error("Keep source files under data/raw and receipts under the project root")
    folder = args.raw / REPOSITORY / REVISION
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda name: acquire_city(name, folder), ARCHIVES))
    with args.receipt.open("x", encoding="utf-8") as stream:
        json.dump({REPOSITORY: sum(results, [])}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
