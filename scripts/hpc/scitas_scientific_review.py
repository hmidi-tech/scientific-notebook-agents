"""Triage the existing scientific specification pool and recover exact input grants."""

import argparse
import ast
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

from scripts import zenodo_factory_rights as rights
from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_catalog_continuation as catalog
from scripts.hpc import scitas_factory, scitas_supply
from scripts.hpc import scitas_mass_candidates as mass
from scripts.hpc.scitas_reviewed_replay import DELIVERY
from scripts.zenodo_autoproduction import _CampaignLock

STYLES = {
    "alpha",
    "c",
    "color",
    "edgecolor",
    "facecolor",
    "label",
    "legend",
    "linestyle",
    "linewidth",
    "lw",
    "marker",
    "markersize",
    "zorder",
}
WORKERS = 8


def root_dir():
    return c.run_path("llm-science-04") / "scientific-review"


def previous_drafts():
    return c.read(DELIVERY / "review/candidate-review-index.json")


def draft_details(checkpoint):
    path = Path(checkpoint).resolve(strict=True)
    if not path.is_relative_to(DELIVERY.parent.parent) or path.suffix != ".json":
        raise ValueError("Checkpoint outside the retained private evidence")
    rows = c.read(path)
    nested = [spec for row in rows for spec in row.get("specs", [row])]
    return {s["candidate_id"]: s for s in nested}


def cached_sources_and_rights():
    run, prior, _ = catalog.locations()
    deployment = c.read(c.RUNS / "deployment-scitas.json")
    state = Path(deployment["state"])
    caches = [state, *catalog.archives(run, prior), mass.SUPPLY / "state"]
    current = catalog.previous.known_sources(caches)
    by_id = defaultdict(dict)
    for cache in dict.fromkeys(caches):
        additional = deployment["rights"] if cache == state else []
        _, eligible = c.inventory(cache, c.load_rights(cache, additional))
        for nid, (source, records) in eligible.items():
            for rec in records:
                data = rec["asset"]
                url = urlsplit(data["url"])
                if url.hostname == "raw.githubusercontent.com":
                    parts = unquote(url.path).split("/", 4)
                    if len(parts) == 5 and parts[3] == source.get("commit"):
                        by_id[nid][parts[4]] = data["sha256"]
                if rec.get("path") and rec.get("notebook_sha256") == source["sha256"]:
                    by_id[nid][rec["path"]] = data["sha256"]
    return current, by_id


def scientific_key(spec, path):
    observed = ast.parse(spec["scientific_operation"], mode="eval").body
    if spec["scientific_relation"] == "SOURCE_GROUNDED_EXTENSION" and isinstance(
        observed, ast.Call
    ):
        observed.keywords = [kw for kw in observed.keywords if kw.arg not in STYLES]
        if len(observed.args) == 3 and isinstance(observed.args[2], ast.Constant):
            last = observed.args[2].value
            if type(last) is str and last in {"k", "b", "g", "r", "-", "--", ":"}:
                observed.args.pop()
    return factory.recipe_key(
        [
            spec["notebook_sha256"],
            ast.dump(observed),
            sorted(path),
            spec["scientific_relation"],
            spec.get("control_flow", []),
            spec.get("source_generated_inputs", []),
            spec.get("observed_dynamic_loaders", []),
        ]
    )


def review_one(item, spec, grants):
    if spec["notebook_sha256"] != item["notebook_sha256"]:
        raise ValueError("Scientific source pin changed")
    paths = spec["input_dependencies"]
    exact = [rights.resolve(spec["source_path"], path) for path in paths]
    missing = [path for path in exact if path not in grants]
    if paths and not missing and not spec.get("observed_dynamic_loaders"):
        status = "AUTHORIZED_INPUTS_MATCH_WORKFLOW_REVIEW"
    elif spec.get("source_generated_inputs"):
        status = "SOURCE_GENERATED_INPUT_REVIEW"
    elif spec.get("observed_dynamic_loaders"):
        status = "DYNAMIC_DEPENDENCY_REVIEW"
    elif item["scientific_relation"] == "SOURCE_GROUNDED_EXTENSION":
        status = "EXTENSION_INPUT_OR_RIGHTS_REVIEW"
    else:
        status = "OBSERVED_OPERATION_INPUT_OR_RIGHTS_REVIEW"
    return {
        "candidate_id": item["candidate_id"],
        "notebook_id": item["notebook_id"],
        "status": status,
        "scientific_key": scientific_key(spec, [path for path in exact if path] or paths),
        "matched_dataset_sha256": sorted({grants[path] for path in exact if path in grants}),
        "unresolved_paths": sorted({path for path in missing if path}),
        "anchor_cell": item["anchor_cell"],
        "source_line": item["source_line"],
        "scientific_relation": item["scientific_relation"],
        "flags": item["flags"],
    }


def triage(root, index):
    out = root / f"shard-{index:02d}.json"
    if out.exists():
        return c.read(out)
    _, access = cached_sources_and_rights()
    evidence, reviews = {}, []
    for item in sorted(previous_drafts(), key=lambda x: x["candidate_id"])[index::WORKERS]:
        try:
            location = item["private_checkpoint"]
            if location not in evidence:
                evidence[location] = draft_details(location)
            value = review_one(
                item, evidence[location][item["candidate_id"]], access[item["notebook_id"]]
            )
        except (OSError, ValueError, KeyError, TypeError, SyntaxError) as error:
            value = {
                "candidate_id": item["candidate_id"],
                "notebook_id": item["notebook_id"],
                "status": "CHECKPOINT_REVIEW",
                "reason": type(error).__name__,
            }
        reviews.append(value)
    result = {
        "job_id": os.environ["SLURM_JOB_ID"],
        "shard": index,
        "dispositions": dict(Counter(row["status"] for row in reviews)),
        "review": reviews,
    }
    c.atomic_json(out, result)
    return result


def recover_assets(root):
    completed = root / "recovery.json"
    if completed.exists():
        return c.read(completed)
    previous_run, prior, ledger = catalog.locations()
    deadline = float(os.environ.get("SLURM_JOB_END_TIME") or time.time() + 720) - 25
    with _CampaignLock(previous_run / "acquisition"):
        budget = scitas_supply.DownloadBudget(
            previous_run / "network",
            deadline,
            request_limit=1200,
            byte_limit=195_000_000,
            settle_completed=True,
        )
        before = budget.summary()
        current, access = cached_sources_and_rights()
        prior_reviews = {
            (row["notebook_sha256"], row["path"])
            for directory in (previous_run, prior, ledger, mass.SUPPLY, root)
            for path in (directory / "rights").glob("*.json")
            if (row := c.read(path)).get("status") in {"ADMITTED", "PENDING_RIGHTS"}
        }
        candidate_weight = Counter(
            item["notebook_id"]
            for item in previous_drafts()
            if item["scientific_relation"] == "OBSERVED_OPERATION"
        )
        candidates = []
        for nid, (cache, source) in current.items():
            if (
                source["state"] != "SOURCE_ACQUIRED"
                or source.get("commit") is None
                or source.get("code_license", {}).get("status") != "NOTICE_ACQUIRED"
                or source["code_license"].get("inspection_scope")
            ):
                continue
            candidates.extend(
                (nid, path, cache, source)
                for path in set(scitas_supply.references(source))
                if path not in access[nid] and (source["sha256"], path) not in prior_reviews
            )
        candidates.sort(key=lambda row: (-candidate_weight[row[0]], row[0], row[1]))
        inspected = 0
        for _, path, cache, source in candidates:
            counts = budget.summary()
            if counts["requests_reserved"] >= 1200 or time.time() >= deadline:
                break
            scitas_factory.process_rights(
                source, cache, path, root, root / "state", budget, repository_grants=True
            )
            inspected += 1
        rows = [c.read(path) for path in (root / "rights").glob("*.json")]
        c.atomic_json(
            root / "state/production-rights.json",
            [r["claim"] for r in rows if r["status"] == "ADMITTED"],
        )
        report = {
            "job_id": os.environ["SLURM_JOB_ID"],
            "candidate_paths": len(candidates),
            "reviewed": inspected,
            "outcomes": dict(Counter(row["status"] for row in rows)),
            "before": before,
            "after": budget.summary(),
        }
        c.atomic_json(completed, report)
    return report


def reconcile(root):
    checkpoint = root / "reconciled-review.json"
    if checkpoint.exists():
        return c.read(checkpoint)
    _, access = cached_sources_and_rights()
    items = {item["candidate_id"]: item for item in previous_drafts()}
    reports = [c.read(path) for path in sorted(root.glob("shard-*.json"))]
    if len(reports) != WORKERS:
        raise ValueError("Initial scientific review array is incomplete")
    evidence, reviews, rerun = {}, [], 0
    for row in (row for report in reports for row in report["review"]):
        if row["status"] == "CHECKPOINT_REVIEW":
            item = items[row["candidate_id"]]
            location = item["private_checkpoint"]
            try:
                if location not in evidence:
                    evidence[location] = draft_details(location)
                row = review_one(
                    item, evidence[location][item["candidate_id"]], access[item["notebook_id"]]
                )
            except (OSError, ValueError, KeyError, TypeError, SyntaxError) as error:
                row = {**row, "reason": type(error).__name__}
            rerun += 1
        reviews.append(row)
    groups = defaultdict(list)
    for row in reviews:
        if row.get("scientific_key"):
            groups[row["scientific_key"]].append(row["candidate_id"])
    duplicates = [sorted(ids) for ids in groups.values() if len(ids) > 1]
    result = {
        "job_id": os.environ["SLURM_JOB_ID"],
        "checkpoint_repairs": rerun,
        "reviewed": len(reviews),
        "dispositions": dict(Counter(x["status"] for x in reviews)),
        "potential_duplicate_groups": duplicates,
        "review": reviews,
    }
    c.atomic_json(checkpoint, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("start", "reconcile", "_reconcile", "_review", "_recover")
    )
    args = parser.parse_args()
    if not c.on_jed():
        parser.error("Use Jed for submission and allocation execution")
    os.umask(0o077)
    root = root_dir()
    if args.action == "reconcile":
        command = (sys.executable, "-m", __spec__.name)
        print(mass.submit(root, "reconcile", [], 2, worker_command=command, minutes=12))
    elif args.action == "_reconcile":
        report = reconcile(root)
        print(
            {
                key: value
                for key, value in report.items()
                if key not in {"review", "potential_duplicate_groups"}
            }
        )
    elif args.action == "start":
        command = (sys.executable, "-m", __spec__.name)
        recover = mass.submit(root, "recover", [], 2, worker_command=command, minutes=12)
        review = mass.submit(
            root, "review", [f"--array=0-{WORKERS - 1}%1"], 2, worker_command=command, minutes=12
        )
        print({"recovery_job": recover, "review_array": review, "shards": WORKERS})
    elif args.action == "_review":
        report = triage(root, int(os.environ["SLURM_ARRAY_TASK_ID"]))
        print({key: value for key, value in report.items() if key != "review"})
    else:
        print(recover_assets(root))


if __name__ == "__main__":
    main()
