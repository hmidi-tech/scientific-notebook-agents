"""Recover catalog notebooks and exact licensed assets using the existing ledger."""

import argparse
import os
import sys
import time
from collections import Counter

from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as f
from scripts.hpc import scitas_catalog_continuation as catalog
from scripts.hpc import scitas_factory, scitas_supply
from scripts.hpc.scitas_mass_candidates import submit
from scripts.hpc.scitas_science_stream import DELIVERY, locations, rank_sources
from scripts.zenodo_autoproduction import _CampaignLock

PERMISSIVE = {"mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "cc-by-4.0", "cc0-1.0"}


def classify(notice, expected):
    text = " ".join(notice.decode("utf-8-sig", errors="replace").lower().split())
    recognized = catalog.previous.classify_license(notice, expected)
    if recognized:
        return recognized
    candidate = None
    if text.startswith("apache license version 2.0") and "terms and conditions" in text:
        candidate = "apache-2.0"
    elif "redistribution and use in source and binary forms" in text and "as is" in text:
        candidate = "bsd-3-clause" if "neither the name" in text else "bsd-2-clause"
    elif text.startswith("attribution 4.0 international") and "license conditions" in text:
        candidate = "cc-by-4.0"
    elif text.startswith("creative commons legal code cc0 1.0 universal") and "waiver" in text:
        candidate = "cc0-1.0"
    elif "permission is hereby granted, free of charge" in text and "as is" in text:
        candidate = "mit"
    return candidate if expected in {None, "other", candidate} else None


def recover_one(row, notice, state, history, budget):
    if notice:
        raw = (history / "state/licenses" / notice["sha256"]).read_bytes()
        if f.batch.sha(raw) != notice["sha256"]:
            raise ValueError("Archived code notice checksum changed")
    else:
        notice = f.fetch_license_notice(row, state, fetcher=budget.fetch)
        if notice["status"] != "NOTICE_ACQUIRED":
            return {"id": row["id"], "status": "CODE_RIGHTS_REVIEW"}
        raw = (state / "licenses" / notice["sha256"]).read_bytes()
    label = classify(raw, row["archived_code_license"])
    if not label:
        return {"id": row["id"], "status": "CODE_RIGHTS_REVIEW"}
    supplied, resolved, _ = f.source_bytes(row, state, fetcher=budget.fetch)
    if scitas_supply.CREDENTIAL.search(supplied):
        return {"id": row["id"], "status": "SENSITIVE_CONTENT_REVIEW"}
    digest = f.batch.sha(supplied)
    notice = {**notice, "archived_spdx": label}
    if label not in PERMISSIVE:
        notice["inspection_scope"] = "PRIVATE_STATIC_SCIENTIFIC_REVIEW"
    source = {
        **row,
        "state": "SOURCE_ACQUIRED",
        "sha256": digest,
        "bytes": len(supplied),
        "analysis": catalog.specs.analysis.inspect_notebook(supplied),
        "code_license": notice,
        "resolved_path": resolved,
        "source_url": scitas_supply.pinned_url(row, resolved),
        "data_license": "UNREVIEWED",
    }
    f.save_blob(state / "licenses" / notice["sha256"], raw)
    f.save_blob(state / "notebooks" / f"{digest}.ipynb", supplied)
    c.atomic_json(state / "sources" / f"{row['id']}.json", source)
    return {"id": row["id"], "status": "SOURCE_ACQUIRED", "sha256": digest, "license": label}


def run_recovery(root, checkpoint):
    target = root / "acquisition"
    marker = target / "summary.json"
    if marker.is_file():
        return c.read(marker)
    prior, older, _ = catalog.locations()
    state = target / "state"
    deadline = float(os.environ.get("SLURM_JOB_END_TIME") or time.time() + 1200) - 30
    with _CampaignLock(prior / "acquisition"):
        budget = scitas_supply.DownloadBudget(
            prior / "network",
            deadline,
            request_limit=1200,
            byte_limit=195_000_000,
            settle_completed=True,
        )
        before = budget.summary()
        initial = c.read(prior / "source-acquisition.json")
        inv = c.read(DELIVERY / "20261208-full-catalog-03/inventory.json")
        progress = target / "source-outcomes.json"
        subject = c.read_optional(progress, {})
        candidates = []
        for item in inv["sources"]:
            if item["notebook_sha256"] or not item["supported"] or item["language"] != "python":
                continue
            attempt = initial.get(str(item["id"]), {})
            notice = attempt.get(
                "notice", item.get("full_catalog_acquisition_outcome", {}).get("notice", {})
            )
            if notice.get("status") == "NOTICE_ACQUIRED":
                cache = prior if attempt else older
                if (cache / "state/licenses" / notice["sha256"]).is_file():
                    candidates.append((item, notice, cache))
            elif not notice and item["archived_code_license"] in PERMISSIVE:
                candidates.append((item, None, prior))
        candidates.sort(
            key=lambda entry: (entry[1] is None, entry[0]["repository_key"], entry[0]["id"])
        )
        for row, notice, cache in candidates:
            if budget.summary()["requests_reserved"] >= 1050 or time.time() >= deadline - 90:
                break
            key = str(row["id"])
            if key in subject:
                continue
            try:
                candidate = recover_one(row, notice, state, cache, budget)
            except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
                candidate = {
                    "id": row["id"],
                    "status": "RETRIEVAL_REVIEW",
                    "reason": type(exc).__name__,
                }
            subject[key] = candidate
            c.atomic_json(progress, subject)

        history = [
            older,
            prior,
            catalog.mass.SUPPLY,
            c.run_path("llm-science-04") / "scientific-review",
            target,
        ]
        checked = {
            (item["notebook_sha256"], item["path"])
            for path in history
            for notice in (path / "rights").glob("*.json")
            if (item := c.read(notice)).get("status") in {"ADMITTED", "PENDING_RIGHTS"}
        }
        weights = rank_sources(checkpoint)
        caches = [state, *catalog.archives(prior, older)]
        discovered = catalog.previous.known_sources(caches)
        ranked = sorted(
            discovered.values(), key=lambda row: (-weights.get(row[1]["id"], 0), row[1]["id"])
        )
        claims = [
            row["claim"]
            for path in (target / "rights").glob("*.json")
            if (row := c.read(path))["status"] == "ADMITTED"
        ]
        for cache, source in ranked:
            if budget.summary()["requests_reserved"] >= 1200 or time.time() >= deadline:
                break
            if source["state"] != "SOURCE_ACQUIRED" or not source.get("commit"):
                continue
            notice = source.get("code_license", {})
            if notice.get("status") != "NOTICE_ACQUIRED" or notice.get("inspection_scope"):
                continue
            for path in sorted(set(scitas_supply.references(source))):
                pair = source["sha256"], path
                if pair in checked:
                    continue
                if budget.summary()["requests_reserved"] >= 1200 or time.time() >= deadline:
                    break
                checked.add(pair)
                outcome = scitas_factory.process_rights(
                    source, cache, path, target, state, budget, repository_grants=True
                )
                if outcome["status"] == "ADMITTED":
                    claims.append(outcome["claim"])
                    c.atomic_json(state / "production-rights.json", claims)
        rows = [c.read(p) for p in (target / "rights").glob("*.json")]
        report = {
            "job_id": os.environ["SLURM_JOB_ID"],
            "source_queue": len(candidates),
            "sources": dict(Counter(row["status"] for row in subject.values())),
            "dataset_rights": dict(Counter(row["status"] for row in rows)),
            "before": before,
            "after": budget.summary(),
        }
        c.atomic_json(marker, report)
        return report


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "_acquire"))
    args = parser.parse_args()
    root, checkpoint = locations()
    if not c.on_jed():
        parser.error("Use Jed")
    if args.action == "start":
        print(
            {
                "acquisition_job": submit(
                    root,
                    "acquire",
                    [],
                    1,
                    worker_command=(sys.executable, "-m", __spec__.name),
                    minutes=20,
                )
            }
        )
    elif os.environ.get("SLURM_JOB_ID"):
        print(run_recovery(root, checkpoint))
    else:
        parser.error("A Jed Slurm allocation is required")


if __name__ == "__main__":
    main()
