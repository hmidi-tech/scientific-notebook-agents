"""Retrieve bounded public notebook sources and pinned license metadata."""

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

METADATA_ONLY = {14965, 26344, 26814}
API = "https://api.github.com/repos"
RAW = "https://raw.githubusercontent.com"
LIMIT = 4_000_000


def fetch(url, limit=LIMIT):
    request = Request(url, headers={"User-Agent": "SNA-recovery-study"})
    with urlopen(request, timeout=12) as body:
        endpoint = urlparse(body.url)
        if endpoint.scheme != "https" or endpoint.hostname not in {
            "api.github.com", "raw.githubusercontent.com", "media.githubusercontent.com",
        }:
            raise ValueError("Unexpected source host")
        if int(body.headers.get("Content-Length", 0)) > limit:
            raise ValueError("Response exceeds byte budget")
        content = body.read(limit + 1)
        if len(content) > limit:
            raise ValueError("Response exceeds byte budget")
        return content


def api_response(url):
    return json.loads(fetch(url, 1_000_000))


def blob_hash(content):
    return hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()


def retrieve(row, destination):
    notebook_id = row["id"]
    record = {"id": notebook_id}
    if notebook_id in METADATA_ONLY:
        return {**record, "source_status": "NOT_RUN", "reason": "Outside reviewed scope"}
    repo, head = row["repository"], row["source_commit"]
    path = PurePosixPath(row["path"] or "")
    if not (
        row["domain"] == "github.com"
        and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo or "")
        and re.fullmatch(r"[a-f0-9]{40}", head or "")
        and path.suffix == ".ipynb"
        and not path.is_absolute()
        and ".." not in path.parts
    ):
        return {**record, "source_status": "NOT_RUN", "reason": "Unsupported pinned path"}
    location = quote(path.as_posix(), safe="/")
    record["source_url"] = f"{RAW}/{repo}/{head}/{location}"
    folder = destination / str(notebook_id)
    folder.mkdir()
    try:
        metadata = api_response(f"{API}/{repo}/contents/{location}?ref={head}")
        if metadata["type"] != "file" or metadata["size"] > LIMIT:
            raise ValueError("Source is not a bounded regular file")
        raw = fetch(record["source_url"])
        if blob_hash(raw) != metadata["sha"] or len(raw) != metadata["size"]:
            raise ValueError("Notebook bytes differ from the pinned Git blob")
        notebook = json.loads(raw)
        if notebook["nbformat"] != 4 or not isinstance(notebook["cells"], list):
            raise ValueError("Unsupported notebook format")
        (folder / "original.ipynb").write_bytes(raw)
        record.update(
            source_status="PINNED_VERIFIED",
            source_sha256=hashlib.sha256(raw).hexdigest(),
            git_blob_sha1=metadata["sha"],
            bytes=len(raw),
        )
    except (OSError, KeyError, ValueError) as error:
        return {
            **record,
            "source_status": "UNAVAILABLE",
            "reason": f"{type(error).__name__}: {error}",
        }
    try:
        license_info = api_response(f"{API}/{repo}/license?ref={head}")
        license_path = quote(license_info["path"], safe="/")
        text = fetch(f"{RAW}/{repo}/{head}/{license_path}", 100_000)
        if blob_hash(text) != license_info["sha"]:
            raise ValueError("License bytes differ from the pinned Git blob")
        (folder / "LICENSE.upstream").write_bytes(text)
        record.update(
            license_status="PINNED_VERIFIED",
            license_path=license_info["path"],
            license_sha256=hashlib.sha256(text).hexdigest(),
            license_spdx=(license_info.get("license") or {}).get("spdx_id"),
        )
    except (HTTPError, URLError, OSError, KeyError, ValueError) as error:
        record.update(license_status="UNVERIFIED", license_reason=f"{type(error).__name__}: {error}")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2] / "data" / "raw"
    destination = args.destination.resolve()
    if root not in destination.parents or destination.exists():
        parser.error("Destination must be a new directory under data/raw")
    destination.mkdir(parents=True)
    rows = json.loads(args.sample.read_text())["sample"]
    with ThreadPoolExecutor(max_workers=4) as executor:
        records = list(executor.map(lambda row: retrieve(row, destination), rows))
    (destination / "receipt.json").write_text(json.dumps(records, indent=2) + "\n")
    for record in records:
        print(record["id"], record["source_status"], record.get("license_status", "NOT_RUN"))


if __name__ == "__main__":
    main()
