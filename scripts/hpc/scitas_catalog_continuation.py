"""Continue the pinned Omar catalog using the existing Jed factory workers."""

import argparse
import os
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError

from scripts import zenodo_scitas as c
from scripts import zenodo_source_specs as specs
from scripts.hpc import scitas_factory
from scripts.hpc import scitas_full_catalog as previous
from scripts.hpc import scitas_mass_candidates as mass
from scripts.hpc.scitas_supply import DownloadBudget
from scripts.zenodo_autoproduction import _CampaignLock

NAME = "full-catalog-03"
REQUESTS = 1_200
BYTES = 195_000_000
ACQUISITION_MINUTES = 15
WORKER_MINUTES = 12


def locations():
    relative = c.RUNS.relative_to(c.ROOT) / "factory" / mass.NAME
    parent = c.ROOT.parent / "intake-14-extension" / relative
    return c.run_path(mass.NAME) / NAME, parent / "full-catalog-02", parent / "extension-01"


def archives(root, prior):
    return [root / "state", prior / "state", *previous.previous_caches(prior)[1:]]


def manifest(root, prior):
    cached = previous.known_sources(archives(root, prior))
    baseline = c.read(prior / "plan.json")
    outcomes = {row["id"]: row for row in c.read(prior / "intake.json")["acquisition_outcomes"]}
    remaining = [
        source
        for source in baseline["new_source_rows"]
        if source["id"] not in outcomes
        and cached.get(source["id"], (None, {}))[1].get("state") != "SOURCE_ACQUIRED"
    ]
    local_ids = set(baseline["local_source_ids"])
    inspected = {
        row["notebook_sha256"]
        for file in prior.glob("shard-*/scientific-specifications.json")
        for row in c.read(file)
        if row["status"] == "PARSED"
    }
    return {
        "acquisition_queue": remaining,
        "previous_terminal_ids": sorted(outcomes),
        "previous_static_sha256": sorted(inspected),
        "lenovo_source_ids": sorted(local_ids),
        "shards": min(16, max(1, len(inspected) // 14)),
        "execution_pin": c.sha(Path(__file__).read_bytes()),
        "new_request_limit": REQUESTS,
        "new_response_bytes_limit": BYTES,
        "stage_h": "QUEUE_ONLY",
    }


def fetch_with_history(current, directory):
    record = c.read_optional(directory / "download-budget.json", {}).get("requests", {})
    known = {
        row["url"]: row
        for row in record.values()
        if row["status"] == "CACHED" or row.get("http_status") in {404, 410}
    }

    def fetch(url, limit):
        if item := known.get(url):
            if item["status"] != "CACHED":
                raise HTTPError(
                    url, item["http_status"], "Previously verified disposition", {}, None
                )
            if item["bytes"] <= limit:
                raw = (directory / "blobs" / item["sha256"]).read_bytes()
                if len(raw) != item["bytes"] or c.sha(raw) != item["sha256"]:
                    raise ValueError("Prior acquisition checksum changed")
                return raw
        return current.fetch(url, limit)

    return fetch


def acquisition(root, prior, ledger, config, wave):
    location = root / f"intake-{wave}.json"
    if location.exists():
        return c.read(location)
    deadline = float(os.environ.get("SLURM_JOB_END_TIME") or time.time() + 900) - 25
    with _CampaignLock(root / "acquisition"):
        budget = DownloadBudget(
            root / "network",
            deadline,
            request_limit=REQUESTS,
            byte_limit=BYTES,
            settle_completed=True,
        )
        before = budget.summary()
        fetch = fetch_with_history(budget, ledger / "network")
        progress = root / "source-acquisition.json"
        outcomes = c.read_optional(progress, {})
        if wave == 1:
            limit = REQUESTS * 3 // 4
            for source in config["acquisition_queue"]:
                key = str(source["id"])
                if key in outcomes:
                    continue
                if budget.summary()["requests_reserved"] >= limit or time.time() >= deadline:
                    break
                try:
                    item = previous.fetch_reviewed_code(
                        source, root / "state", argparse.Namespace(fetch=fetch)
                    )
                except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
                    item = {
                        "id": source["id"],
                        "status": "RETRIEVAL_REVIEW",
                        "reason": type(error).__name__,
                    }
                outcomes[key] = item
                c.atomic_json(progress, outcomes)
        else:

            class ReviewedFetch:
                def fetch(self, url, limit):
                    return fetch(url, limit)

            checked = {
                (row["notebook_sha256"], row["path"])
                for directory in [prior, mass.SUPPLY, root]
                for file in (directory / "rights").glob("*.json")
                if (row := c.read(file)).get("status") in {"ADMITTED", "PENDING_RIGHTS"}
            }
            cached = previous.known_sources(archives(root, prior))
            sources = [
                (cache, source)
                for cache, source in cached.values()
                if source["state"] == "SOURCE_ACQUIRED"
                and source.get("code_license", {}).get("status") == "NOTICE_ACQUIRED"
                and source.get("commit")
                and not source["code_license"].get("inspection_scope")
            ]
            ranked = sorted(
                sources, key=lambda pair: -len(pair[1].get("analysis", {}).get("subtasks", []))
            )
            from scripts.hpc.scitas_supply import references

            for cache, source in ranked:
                if budget.summary()["requests_reserved"] >= REQUESTS or time.time() >= deadline:
                    break
                for path in sorted(set(references(source)))[:3]:
                    key = (source["sha256"], path)
                    if key in checked:
                        continue
                    checked.add(key)
                    if budget.summary()["requests_reserved"] >= REQUESTS or time.time() >= deadline:
                        break
                    scitas_factory.process_rights(
                        source,
                        cache,
                        path,
                        root,
                        root / "state",
                        ReviewedFetch(),
                        repository_grants=True,
                    )
        receipts = [c.read(file) for file in (root / "rights").glob("*.json")]
        c.atomic_json(
            root / "state" / "production-rights.json",
            [row["claim"] for row in receipts if row["status"] == "ADMITTED"],
        )
        report = {
            "wave": wave,
            "job_id": os.environ["SLURM_JOB_ID"],
            "acquisition_outcomes": dict(Counter(item["status"] for item in outcomes.values())),
            "acquisition_remaining": len(config["acquisition_queue"]) - len(outcomes),
            "rights_outcomes": dict(Counter(row["status"] for row in receipts)),
            "budget_before": before,
            "budget_after": budget.summary(),
        }
        c.atomic_json(location, report)
        return report


def extraction(root, prior, config, index):
    work = root / f"shard-{index}"
    file = work / "scientific-specifications.json"
    if not file.exists():
        local = set(config["lenovo_source_ids"])
        inspected = set(config["previous_static_sha256"])
        sources = {}
        for cache, source in previous.known_sources(archives(root, prior)).values():
            if (
                source["id"] not in local
                and source["state"] == "SOURCE_ACQUIRED"
                and source.get("code_license", {}).get("status") == "NOTICE_ACQUIRED"
            ):
                sources.setdefault(source["sha256"], (cache, source))
        results = []
        for position, (digest, (cache, source)) in enumerate(sorted(sources.items())):
            if position % config["shards"] != index:
                continue
            try:
                raw = (cache / "notebooks" / f"{digest}.ipynb").read_bytes()
                if c.sha(raw) != digest:
                    raise ValueError("Notebook checksum changed")
                values, status = specs.specifications(
                    raw, source, restricted_code=True, extended_only=digest in inspected
                )
                if digest not in inspected:
                    extra, _ = specs.specifications(
                        raw, source, restricted_code=True, extended_only=True
                    )
                    values.extend(extra)
            except (OSError, ValueError, KeyError, TypeError, RecursionError, SyntaxError) as error:
                values, status = [], type(error).__name__
            results.append(
                {
                    "notebook_id": source["id"],
                    "notebook_sha256": digest,
                    "status": status,
                    "previously_inspected": digest in inspected,
                    "specs": values,
                }
            )
        c.atomic_json(file, results)
    return mass.validate(root, {}, index, shards=config["shards"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("start", "status", "_intake-1", "_intake-2", "_validate")
    )
    args = parser.parse_args()
    root, prior, ledger = locations()
    os.umask(0o077)
    file = root / "plan.json"
    if args.action == "status":
        result = {
            **mass.status(root),
            "intake_waves": [
                c.read(p) for p in sorted(root.glob("intake-*.json")) if p.name[-6] in "12"
            ],
        }
    elif args.action == "start":
        if not c.on_jed():
            parser.error("Submit from Jed")
        with _CampaignLock(root / "plan"):
            if not file.exists():
                c.atomic_json(file, manifest(root, prior))
        config = c.read(file)
        command = (sys.executable, "-m", "scripts.hpc.scitas_catalog_continuation")
        first = mass.submit(
            root, "intake-1", [], 1, worker_command=command, minutes=ACQUISITION_MINUTES
        )
        second = mass.submit(
            root,
            "intake-2",
            [f"--dependency=afterany:{first}"],
            1,
            worker_command=command,
            minutes=ACQUISITION_MINUTES,
        )
        array = mass.submit(
            root,
            "validate",
            [f"--array=0-{config['shards'] - 1}%2", f"--dependency=afterany:{second}"],
            2,
            worker_command=command,
            minutes=WORKER_MINUTES,
        )
        result = {
            "intake_jobs": [first, second],
            "validation_array": array,
            "shards": config["shards"],
            "source_queue": len(config["acquisition_queue"]),
        }
    else:
        if not c.on_jed() or not os.environ.get("SLURM_JOB_ID"):
            parser.error("Workers require a Jed allocation")
        config = c.read(file)
        if c.sha(Path(__file__).read_bytes()) != config["execution_pin"]:
            raise ValueError("Worker checksum changed after submission")
        result = (
            extraction(root, prior, config, int(os.environ["SLURM_ARRAY_TASK_ID"]))
            if args.action == "_validate"
            else acquisition(root, prior, ledger, config, int(args.action[-1]))
        )
    print(result)


if __name__ == "__main__":
    main()
