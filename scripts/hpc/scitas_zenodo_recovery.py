"""Recover checksum-pinned open Zenodo assets without executing notebooks."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import stat
import time
import zipfile
from pathlib import PurePosixPath
from urllib.parse import quote

from scripts import zenodo_factory_analysis as analysis
from scripts import zenodo_task_factory as factory
from scripts.hpc.scitas_intake import CREDENTIAL
from scripts.hpc.scitas_supply import DownloadBudget
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_scitas import run_path

RECORD = 15130001
NOTEBOOKS = ("DataPreprocessing.ipynb", "DataPreliminaryAnalysis.ipynb")
DATASETS = ("experiment_actions.csv", "overview.csv", "Preprocessed.zip", "Raw.zip")
MAX_EXPANDED = 64_000_000


def pinned_file(row, record, budget):
    name = row["key"]
    size = row["size"]
    checksum = row["checksum"]
    if (
        PurePosixPath(name).name != name
        or not re.fullmatch(r"md5:[a-f0-9]{32}", checksum)
        or type(size) is not int
        or not 0 < size <= 8_000_000
    ):
        raise ValueError("Zenodo file differs from the bounded acquisition policy")
    url = f"https://zenodo.org/records/{record}/files/{quote(name, safe='')}?download=1"
    raw = budget.fetch(url, size)
    if len(raw) != size or "md5:" + hashlib.md5(raw, usedforsecurity=False).hexdigest() != checksum:
        raise ValueError("Zenodo file differs from the depositor's checksum")
    return raw, {
        "filename": name,
        "url": url,
        "bytes": size,
        "published_checksum": checksum,
        "sha256": factory.batch.sha(raw),
    }


def recover_csv_members(raw, target):
    members = []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        selected = []
        encountered = set()
        for item in archive.infolist():
            path = PurePosixPath(item.filename)
            if item.is_dir():
                continue
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in item.filename
                or stat.S_ISLNK(item.external_attr >> 16)
                or item.filename in encountered
            ):
                raise ValueError("Unsafe or duplicate archive member")
            encountered.add(item.filename)
            if path.suffix.casefold() == ".csv" and "__MACOSX" not in path.parts:
                selected.append(item)
        if not selected or len(selected) > 32 or sum(i.file_size for i in selected) > MAX_EXPANDED:
            raise ValueError("CSV members exceed the recovery envelope")
        for item in selected:
            data = archive.read(item)
            if len(data) != item.file_size or CREDENTIAL.search(data):
                raise ValueError("Archive member requires integrity or sensitive-data review")
            digest = factory.batch.sha(data)
            factory.save_blob(target / digest, data)
            members.append({"member": item.filename, "bytes": len(data), "sha256": digest})
    return members


def recover(output):
    if os.environ.get("SLURM_CLUSTER_NAME") != "jed" or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Zenodo recovery requires an allocated Jed job")
    with _CampaignLock(output / "worker"):
        target = output / "zenodo-recovery" / str(RECORD)
        report_path = target / "report.json"
        if report_path.exists():
            return factory.read(report_path)
        deadline = float(os.environ.get("SLURM_JOB_END_TIME", 0)) or time.time() + 240
        budget = DownloadBudget(output / "network", deadline - 15)
        meta_url = f"https://zenodo.org/api/records/{RECORD}"
        metadata = budget.fetch(meta_url, 1_000_000)
        record = json.loads(metadata)
        rights = record["metadata"]
        if (
            record["id"] != RECORD
            or rights.get("access_right") != "open"
            or rights.get("license", {}).get("id") != "cc-by-4.0"
        ):
            raise ValueError("Zenodo access, record identity or license differs from the scope")
        rows = {item["key"]: item for item in record["files"]}
        metadata_sha = factory.batch.sha(metadata)
        factory.save_blob(target / "metadata" / metadata_sha, metadata)
        code_evidence, data_evidence = [], []
        for name in NOTEBOOKS:
            data, descriptor = pinned_file(rows[name], RECORD, budget)
            if CREDENTIAL.search(data):
                raise ValueError("Notebook requires sensitive-content review")
            inspected = analysis.inspect_notebook(data)
            factory.save_blob(target / "notebooks" / descriptor["sha256"], data)
            code_evidence.append(
                {
                    **descriptor,
                    "record_license": "CC-BY-4.0",
                    "status": "CODE_LICENSE_SCOPE_REVIEW_REQUIRED",
                    "data_paths": inspected["data_paths"],
                }
            )
        for name in DATASETS:
            data, descriptor = pinned_file(rows[name], RECORD, budget)
            if CREDENTIAL.search(data) and not name.endswith(".zip"):
                raise ValueError("Dataset requires sensitive-content review")
            factory.save_blob(target / "datasets" / descriptor["sha256"], data)
            descriptor.update(
                license="CC-BY-4.0",
                license_metadata_sha256=metadata_sha,
                license_url=f"https://zenodo.org/records/{RECORD}#rights",
                status="VERSIONED_DATASET_RECORD_LICENSE_VERIFIED",
            )
            if name.endswith(".zip"):
                descriptor["csv_members"] = recover_csv_members(data, target / "archive-csv")
            data_evidence.append(descriptor)
        result = {
            "status": "RECOVERED_PRIVATE_ARTIFACTS",
            "slurm_job_id": os.environ["SLURM_JOB_ID"],
            "record": RECORD,
            "doi": record.get("doi"),
            "metadata_url": meta_url,
            "metadata_sha256": metadata_sha,
            "code_evidence": code_evidence,
            "data_evidence": data_evidence,
            "scientific_validation": "NOT_RUN",
            "eligible_for_extraction": False,
        }
        factory.atomic_json(report_path, result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default="supply-1000-01")
    args = parser.parse_args()
    os.umask(0o077)
    result = recover(run_path(args.campaign))
    print(
        json.dumps(
            {
                "status": result["status"],
                "record": result["record"],
                "notebooks_recovered": len(result["code_evidence"]),
                "datasets_recovered": len(result["data_evidence"]),
                "csv_members_recovered": sum(
                    len(a.get("csv_members", [])) for a in result["data_evidence"]
                ),
                "eligible_for_extraction": result["eligible_for_extraction"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
