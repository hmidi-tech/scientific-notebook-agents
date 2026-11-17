#!/usr/bin/env python3
"""Metadata by default. Data download needs explicit approval/review flags."""

import argparse
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientific_notebook_agents.corpus.download import (  # noqa: E402
    download_file,
    extract_selected_database,
    fetch_metadata,
    remote_zip_manifest,
    zip_manifest,
)
from scientific_notebook_agents.safety import project_output  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    metadata = sub.add_parser("metadata")
    metadata.add_argument("--output", type=Path, required=True)
    download = sub.add_parser("download")
    download.add_argument("--metadata", type=Path, required=True)
    download.add_argument("--file", default="computational-reproducibility-pmc.zip")
    download.add_argument("--output", type=Path, required=True)
    download.add_argument("--license-reviewed", action="store_true")
    download.add_argument("--approve-large-download", action="store_true")
    manifest = sub.add_parser("manifest")
    manifest.add_argument("archive", type=Path)
    remote = sub.add_parser("remote-manifest")
    remote.add_argument("--metadata", type=Path, required=True)
    remote.add_argument("--output", type=Path, required=True)
    remote.add_argument(
        "--include-docs",
        action="store_true",
        help="Also read the two small root README/license files",
    )
    extract = sub.add_parser("extract")
    extract.add_argument("archive", type=Path)
    extract.add_argument("--member", required=True)
    extract.add_argument("--output", type=Path, required=True)
    extract.add_argument(
        "--max-bytes",
        type=int,
        default=500_000_000,
        help="Explicit selected-member expansion limit, default 500 MB",
    )
    args = parser.parse_args()
    try:
        if args.command == "metadata":
            result = fetch_metadata()
            output = project_output(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            result = {
                "status": "METADATA_ONLY",
                "record": result["id"],
                "files": [
                    {"key": f["key"], "size": f["size"], "checksum": f["checksum"]}
                    for f in result["files"]
                ],
                "license": result.get("metadata", {}).get("license"),
            }
        elif args.command == "download":
            record = json.loads(args.metadata.read_text(encoding="utf-8"))
            entries = [f for f in record["files"] if f["key"] == args.file]
            if len(entries) != 1:
                raise ValueError("Expected exactly one file matching metadata")
            result = download_file(
                entries[0],
                args.output,
                license_reviewed=args.license_reviewed,
                approve_large_download=args.approve_large_download,
            )
        elif args.command == "remote-manifest":
            record = json.loads(args.metadata.read_text(encoding="utf-8"))
            entries = [
                f for f in record["files"] if f["key"] == "computational-reproducibility-pmc.zip"
            ]
            if len(entries) != 1:
                raise ValueError("Expected exactly one archive")
            members = (
                (
                    "computational-reproducibility-pmc/README.md",
                    "computational-reproducibility-pmc/LICENSE",
                )
                if args.include_docs
                else ()
            )
            result = remote_zip_manifest(entries[0], text_members=members)
            output = project_output(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            result = {
                "status": result["status"],
                "transferred_bytes": result["transferred_bytes"],
                "range_requests": result["range_requests"],
                "member_count": len(result["members"]),
                "database_candidates": [
                    m for m in result["members"] if m["name"].endswith("/db.sqlite")
                ],
            }
        elif args.command == "manifest":
            result = zip_manifest(args.archive)
        else:
            result = extract_selected_database(
                args.archive, args.member, args.output, max_bytes=args.max_bytes
            )
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
