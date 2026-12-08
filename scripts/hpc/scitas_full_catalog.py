"""Resume the approved Omar-catalog acquisition ledger and run useful source shards."""

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

from scripts import zenodo_scitas as c
from scripts import zenodo_source_specs as specs
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_factory
from scripts.hpc import scitas_mass_candidates as mass
from scripts.hpc import scitas_supply as supply
from scripts.zenodo_autoproduction import _CampaignLock

PARENT = "mass-candidate-1000-01"
COPYLEFT = re.compile(r"^(?:a?gpl|lgpl)-[23]\.[01]$")


def locations():
    parent = c.run_path(PARENT)
    ledger = parent / "extension-01"
    return parent / "full-catalog-02", ledger


def previous_caches(run):
    releases = c.ROOT.parent
    base = releases.parent
    rel = c.RUNS.relative_to(c.ROOT) / "factory" / PARENT
    original = releases / "intake-12" / c.RUNS.relative_to(c.ROOT) / "factory/inventory-1000-01"
    return [
        run / "state",
        releases / "intake-13-mass" / rel / "state",
        original / "state",
        original / "acquired",
        base / "intake/acquired-state",
    ]


def known_sources(caches):
    selected = {}
    for cache in caches:
        for row in factory.load_sources(cache):
            nid = row["id"]
            if nid not in selected or selected[nid][1]["state"] != "SOURCE_ACQUIRED":
                selected[nid] = (cache, row)
    return selected


def classify_license(raw, expected):
    text = raw.decode("utf-8-sig", errors="replace")
    header = text[:1200]
    labels = {
        "GENERAL": "gpl",
        "LESSER GENERAL": "lgpl",
        "AFFERO GENERAL": "agpl",
        "LIBRARY GENERAL": "lgpl",
    }
    match = re.search(
        r"GNU\s+(AFFERO GENERAL|LESSER GENERAL|LIBRARY GENERAL|GENERAL)"
        r"\s+PUBLIC LICENSE\s+Version\s+([23](?:\.[01])?)",
        header,
        re.I,
    )
    if match:
        version = match[2] if "." in match[2] else f"{match[2]}.0"
        label = f"{labels[match[1].upper()]}-{version}"
        if expected in (None, "other", label):
            return label
    if (
        expected in (None, "other")
        and "permission is hereby granted, free of charge" in header.casefold()
    ):
        return "mit"
    return None


def fetch_reviewed_code(row, state, budget):
    notice = factory.fetch_license_notice(row, state, fetcher=budget.fetch)
    if notice["status"] != "NOTICE_ACQUIRED":
        return {"id": row["id"], "status": "CODE_RIGHTS_REVIEW", "notice": notice}
    raw_notice = (state / "licenses" / notice["sha256"]).read_bytes()
    license_id = classify_license(raw_notice, row["archived_code_license"])
    if not license_id:
        return {"id": row["id"], "status": "CODE_RIGHTS_REVIEW", "notice": notice}
    notebook, resolved, _ = factory.source_bytes(row, state, fetcher=budget.fetch)
    if supply.CREDENTIAL.search(notebook):
        return {"id": row["id"], "status": "SENSITIVE_CONTENT_REVIEW"}
    digest = c.sha(notebook)
    notice.update(archived_spdx=license_id, inspection_scope="PRIVATE_STATIC_SCIENTIFIC_REVIEW")
    source = {
        **row,
        "state": "SOURCE_ACQUIRED",
        "sha256": digest,
        "bytes": len(notebook),
        "analysis": specs.analysis.inspect_notebook(notebook),
        "code_license": notice,
        "resolved_path": resolved,
        "source_url": supply.pinned_url(row, resolved),
        "data_license": "UNREVIEWED",
    }
    factory.save_blob(state / "notebooks" / f"{digest}.ipynb", notebook)
    c.atomic_json(state / "sources" / f"{row['id']}.json", source)
    return {
        "id": row["id"],
        "status": "SOURCE_ACQUIRED",
        "sha256": digest,
        "code_license": license_id,
    }


def plan(root):
    current = known_sources(previous_caches(root))
    catalog = [factory.normalized_row(row) for row in c.read(factory.CATALOG)["notebooks"]]
    candidates = [
        row
        for row in catalog
        if row["supported"]
        and row["language"] == "python"
        and (row["id"] not in current or current[row["id"]][1]["state"] != "SOURCE_ACQUIRED")
        and (
            row["archived_code_license"] in (None, "other")
            or COPYLEFT.fullmatch(row["archived_code_license"])
        )
    ]
    candidates.sort(
        key=lambda row: (
            not bool(COPYLEFT.fullmatch(row["archived_code_license"] or "")),
            -sum(factory.rank_score(row).values()),
            row["id"],
        )
    )
    distinct = {}
    stored = {
        factory.source_key(s["repo"], s["commit"], s["path"])
        for _, s in current.values()
        if s.get("repo") and s.get("commit") and s["state"] == "SOURCE_ACQUIRED"
    }
    for row in candidates:
        key = factory.source_key(row["repo"], row["commit"], row["path"])
        if key not in stored:
            distinct.setdefault(key, row)
    local_ids = c.read(c.ROOT / ".local/full-catalog-local-ids.json")
    hashes = {
        s["sha256"]
        for _, s in current.values()
        if s["id"] not in local_ids
        and s["state"] == "SOURCE_ACQUIRED"
        and s.get("code_license", {}).get("status") == "NOTICE_ACQUIRED"
    }
    return {
        "catalog_count": len(catalog),
        "catalog_sha256": c.sha(factory.CATALOG.read_bytes()),
        "worker_code_sha256": c.sha(Path(__file__).read_bytes()),
        "new_source_rows": list(distinct.values()),
        "local_source_ids": local_ids,
        "shards": min(12, max(1, len(hashes) // 8)),
        "stage_h": "QUEUE_ONLY",
    }


def acquire(root, ledger, config):
    state = root / "state"
    with _CampaignLock(ledger / "acquire"), _CampaignLock(root / "acquire"):
        marker = root / "intake.json"
        if marker.is_file():
            return c.read(marker)
        deadline = float(os.environ.get("SLURM_JOB_END_TIME") or time.time() + 480) - 25
        budget = supply.DownloadBudget(
            ledger / "network",
            deadline,
            byte_limit=120_000_000,
            request_limit=360,
            settle_completed=True,
        )
        before = budget.summary()
        current = known_sources(previous_caches(root))
        historical = (
            c.ROOT.parent
            / "intake-12"
            / c.RUNS.relative_to(c.ROOT)
            / "factory/inventory-1000-01/rights"
        )
        prior = {
            (row["notebook_sha256"], row["path"])
            for p in historical.glob("*.json")
            if (row := c.read(p)).get("status") in {"PENDING_RIGHTS", "ADMITTED"}
        }
        requests = 360 - before["requests_reserved"]
        reserve = before["requests_reserved"] + max(1, requests // 3)
        for cache, source in current.values():
            if budget.summary()["requests_reserved"] >= reserve or time.time() >= deadline:
                break
            if source["state"] != "SOURCE_ACQUIRED" or not source.get("commit"):
                continue
            for path in set(supply.references(source)):
                key = (source["sha256"], path)
                if key in prior:
                    continue
                prior.add(key)
                claim = scitas_factory.process_rights(
                    source, cache, path, root, state, budget, repository_grants=True
                )
                if claim.get("status") == "ADMITTED":
                    blob = (cache / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
                    factory.save_blob(state / "notebooks" / f"{source['sha256']}.ipynb", blob)
                    code = source["code_license"]["sha256"]
                    factory.save_blob(
                        state / "licenses" / code, (cache / "licenses" / code).read_bytes()
                    )
                    c.atomic_json(state / "sources" / f"{source['id']}.json", source)
                if budget.summary()["requests_reserved"] >= reserve or time.time() >= deadline:
                    break
        outcome = []
        for row in config["new_source_rows"]:
            if budget.summary()["requests_reserved"] >= 360 or time.time() >= deadline:
                break
            try:
                result = fetch_reviewed_code(row, state, budget)
            except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
                result = {"id": row["id"], "status": "RETRIEVAL_REVIEW", "reason": str(exc)[:180]}
            outcome.append(result)
            c.atomic_json(root / "acquisition-checkpoint.json", outcome)
        rights = [c.read(p) for p in sorted((root / "rights").glob("*.json"))]
        admissions = [r["claim"] for r in rights if r["status"] == "ADMITTED"]
        c.atomic_json(state / "production-rights.json", admissions)
        result = {
            "acquisition_outcomes": outcome,
            "budget_before": before,
            "budget_after": budget.summary(),
            "rights_outcomes": dict(Counter(r["status"] for r in rights)),
            "deferred_code_records": len(config["new_source_rows"]) - len(outcome),
        }
        c.atomic_json(marker, result)
        return result


def extract(root, config, index):
    work = root / f"shard-{index}"
    seen = {}
    skip = set(config["local_source_ids"])
    for cache, source in known_sources(previous_caches(root)).values():
        if (
            source["id"] in skip
            or source["state"] != "SOURCE_ACQUIRED"
            or source.get("code_license", {}).get("status") != "NOTICE_ACQUIRED"
        ):
            continue
        seen.setdefault(source["sha256"], (cache, source))
    marker = work / "scientific-specifications.json"
    if not marker.is_file():
        results = []
        for position, (digest, (cache, source)) in enumerate(sorted(seen.items())):
            if position % config["shards"] != index:
                continue
            try:
                raw = (cache / "notebooks" / f"{digest}.ipynb").read_bytes()
                if c.sha(raw) != digest:
                    raise ValueError("Notebook checksum changed")
                values, status = specs.specifications(raw, source, restricted_code=True)
            except (OSError, ValueError, KeyError, TypeError, RecursionError, SyntaxError) as exc:
                values, status = [], type(exc).__name__
            results.append(
                {
                    "notebook_id": source["id"],
                    "notebook_sha256": digest,
                    "status": status,
                    "specs": values,
                }
            )
        c.atomic_json(marker, results)
    return mass.validate(root, {}, index, shards=config["shards"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "status", "_intake", "_validate"))
    args = parser.parse_args()
    root, ledger = locations()
    os.umask(0o077)
    path = root / "plan.json"
    if args.action == "status":
        result = mass.status(root)
    elif args.action == "start":
        if not c.on_jed():
            parser.error("Submit from Jed")
        with _CampaignLock(root / "plan"):
            if not path.is_file():
                c.atomic_json(path, plan(root))
            config = c.read(path)
        command = (sys.executable, "-m", "scripts.hpc.scitas_full_catalog")
        intake = mass.submit(root, "intake", [], 1, worker_command=command)
        array = mass.submit(
            root,
            "validate",
            [f"--array=0-{config['shards'] - 1}%2", f"--dependency=afterok:{intake}"],
            2,
            worker_command=command,
        )
        result = {
            "intake_job": intake,
            "validation_array": array,
            "shards": config["shards"],
            "prioritized_code_and_notice_checks": len(config["new_source_rows"]),
        }
    else:
        if not c.on_jed() or not os.environ.get("SLURM_JOB_ID"):
            parser.error("The worker requires a Jed allocation")
        config = c.read(path)
        if c.sha(Path(__file__).read_bytes()) != config["worker_code_sha256"]:
            raise ValueError("Worker code changed after submission")
        result = (
            acquire(root, ledger, config)
            if args.action == "_intake"
            else extract(root, config, int(os.environ["SLURM_ARRAY_TASK_ID"]))
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
