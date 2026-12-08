"""Recover an already screened archive under the original intake-12 byte ledger."""

from __future__ import annotations

import os
import time
from pathlib import PurePosixPath

from scripts import zenodo_scitas as campaign
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_record_intake as records
from scripts.hpc import scitas_zenodo_recovery as recovery
from scripts.hpc.scitas_supply import DownloadBudget
from scripts.zenodo_autoproduction import _CampaignLock

RECORD = 10590233


def recover():
    if not campaign.on_jed() or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Archive recovery requires a Jed Slurm allocation")
    root = campaign.RUNS / "factory/inventory-1000-01"
    target = root / "supplemental-archive" / str(RECORD)
    with _CampaignLock(root / "worker"):
        receipt = target / "report.json"
        if receipt.is_file():
            return factory.read(receipt)
        plan = factory.read(root / "plan.json")
        deposit = factory.read(root / "deposits" / f"{RECORD}.json")
        if deposit["status"] != "ADMITTED" or RECORD not in plan["zenodo_inventory"]["selected"]:
            raise ValueError("Record is outside the previously screened acquisition scope")
        deadline = float(os.environ.get("SLURM_JOB_END_TIME") or time.time() + 120)
        budget = DownloadBudget(
            root / "network",
            deadline - 15,
            byte_limit=plan["body_byte_limit"],
            settle_completed=True,
        )
        before = budget.summary()
        admitted = deposit["claims"][0]["asset"]["zenodo"]
        checksum = admitted["metadata_sha256"]
        cache = root / "state" / "licenses" / checksum
        if campaign.sha(cache.read_bytes()) != checksum:
            raise ValueError("Cached Zenodo record metadata differs from the reviewed checksum")
        metadata = factory.read(cache)
        rights = records.grant(metadata, RECORD)
        archive = next(item for item in metadata["files"] if item["key"] == "Results.zip")
        raw, description = recovery.pinned_file(archive, RECORD, budget)
        factory.save_blob(target / "archive" / description["sha256"], raw)
        members = recovery.recover_csv_members(raw, target / "csv")
        source = factory.read(root / "state/sources/1010590233000.json")
        references = {PurePosixPath(name).name for name in source["analysis"]["data_paths"]}
        labels = [row for row in members if PurePosixPath(row["member"]).name in references]
        result = {
            "status": "RECOVERED_PRIVATE_ARTIFACTS",
            "slurm_job_id": os.environ["SLURM_JOB_ID"],
            "record_id": RECORD,
            "metadata_sha256": checksum,
            "archive": description,
            "archive_member_rights": {**rights, "status": "PENDING_ATTACHMENT_SCOPE_REVIEW"},
            "members": members,
            "literal_notebook_dependency_matches": labels,
            "scientific_validation": "NOT_RUN",
            "budget_before": before,
            "budget_after": budget.summary(),
        }
        factory.atomic_json(receipt, result)
        return result


if __name__ == "__main__":
    os.umask(0o077)
    result = recover()
    print(
        result["status"], len(result["members"]), len(result["literal_notebook_dependency_matches"])
    )
