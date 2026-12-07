"""Discover public scientific sources and acquire a bounded pinned catalog tranche."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from scripts import zenodo_factory_rights as rights
from scripts import zenodo_task_factory as factory
from scripts.zenodo_autoproduction import _CampaignLock

SEARCH = "https://zenodo.org/api/records"
QUERIES = (
    'access_right:open AND "Jupyter notebook" AND "data analysis"',
    'access_right:open AND "Jupyter notebook" AND "reproducibility"',
)
MAX_SOURCES = 8


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def search_zenodo(query, page=1, *, fetcher=None):
    url = f"{SEARCH}?{urlencode({'q': query, 'size': 25, 'sort': 'mostrecent', 'page': page})}"
    limit = 2_000_000
    if fetcher:
        return url, fetcher(url, limit)
    request = Request(url, headers={"User-Agent": "ScientificNotebookAgents/1.0"})
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Zenodo metadata response exceeds the acquisition limit")
    return url, data


def metadata_record(hit):
    metadata = hit["metadata"]
    record_id = hit["id"]
    if type(record_id) is not int or metadata.get("access_right") != "open":
        return None
    return {
        "record_id": record_id,
        "doi": metadata.get("doi"),
        "title": metadata.get("title"),
        "record_url": f"https://zenodo.org/records/{record_id}",
        "declared_record_license": (metadata.get("license") or {}).get("id"),
        "files": [
            {key: file.get(key) for key in ("key", "size", "checksum")}
            for file in hit.get("files", [])
        ],
        "code_rights": "PENDING_VERIFICATION",
        "data_rights": "PENDING_VERIFICATION",
        "status": "DISCOVERY_ONLY",
    }


def catalog_selection(catalog, existing_ids, limit):
    allowed = set(rights.CONTENT_LICENSES) | rights.CODE_LICENSES
    candidates = []
    for row in catalog:
        source = factory.normalized_row(row)
        if (
            source["id"] not in existing_ids
            and source["supported"]
            and source["language"] == "python"
            and source["archived_code_license"] in allowed
        ):
            candidates.append(source)
    candidates.sort(
        key=lambda row: (
            row["archived_code_license"] not in rights.CONTENT_LICENSES,
            -sum(factory.rank_score(row).values()),
            row["id"],
        )
    )
    selected = {}
    for row in candidates:
        key = factory.source_key(row["repo"], row["commit"], row["path"])
        selected.setdefault(key, row)
    return list(selected.values())[:limit]


def run(catalog, acquired, output, limit):
    if not 1 <= limit <= MAX_SOURCES:
        raise ValueError("Acquisition requires a limit of one to eight pinned sources")
    with _CampaignLock(output / "discovery"):
        catalog_bytes = catalog.read_bytes()
        prior_sources = factory.load_sources(acquired)
        existing = {row["id"] for row in prior_sources if row["state"] == "SOURCE_ACQUIRED"}
        policy = {
            "catalog_sha256": hashlib.sha256(catalog_bytes).hexdigest(),
            "pinned_sources": catalog_selection(
                json.loads(catalog_bytes)["notebooks"], existing, limit
            ),
            "zenodo_queries": list(QUERIES),
            "limits": {"notebooks": limit, "per_request_bytes": factory.LIMIT},
        }
        policy_path = output / "policy.json"
        if policy_path.exists():
            saved = factory.read(policy_path)
            if any(saved[key] != policy[key] for key in ("catalog_sha256", "limits")):
                raise ValueError("Acquisition policy changed across resume")
            policy = saved
        else:
            factory.atomic_json(policy_path, policy)
        records = {}
        queries = []
        for index, query in enumerate(policy["zenodo_queries"], 1):
            receipt = output / f"zenodo-query-{index}.json"
            if receipt.is_file():
                result = factory.read(receipt)
            else:
                try:
                    url, raw = search_zenodo(query)
                    hits = json.loads(raw)["hits"]["hits"]
                    result = {
                        "query": query,
                        "url": url,
                        "response_sha256": hashlib.sha256(raw).hexdigest(),
                        "status": "DISCOVERED",
                        "records": [record for hit in hits if (record := metadata_record(hit))],
                    }
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    result = {
                        "query": query,
                        "status": "FETCH_FAILED",
                        "reason": type(exc).__name__,
                    }
                factory.atomic_json(receipt, result)
            queries.append({key: value for key, value in result.items() if key != "records"})
            records.update({row["record_id"]: row for row in result.get("records", [])})
        factory.atomic_json(output / "zenodo-discovery.json", list(records.values()))
        with ThreadPoolExecutor(max_workers=2) as pool:
            acquired_rows = list(pool.map(
                lambda source: factory.acquire_one(source, output / "acquired")[0],
                policy["pinned_sources"],
            ))
        review = [
            rights.extract_source(
                source,
                {source["repository_key"]: source["archived_code_license"]},
                output / "acquired",
                fetch_data=False,
            )[1]
            for source in acquired_rows
            if source["state"] == "SOURCE_ACQUIRED"
            and source["code_license"]["status"] == "NOTICE_ACQUIRED"
        ]
        factory.atomic_json(output / "rights-review.json", review)
        result = {
            "status": "ACQUISITION_TRANCHE_RECORDED",
            "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            "pinned_sources_selected": len(policy["pinned_sources"]),
            "new_notebooks_acquired": sum(
                row["state"] == "SOURCE_ACQUIRED" for row in acquired_rows
            ),
            "new_notebooks_with_code_notice": len(review),
            "acquisition_outcomes": [
                {
                    "notebook_id": source["id"],
                    "state": source["state"],
                    "sha256": source.get("sha256"),
                    "code_notice": source.get("code_license", {}).get("status"),
                    "reason": source.get("reason"),
                }
                for source in acquired_rows
            ],
            "zenodo_records_discovered": len(records),
            "zenodo_queries": queries,
            "status_of_data_rights": "PENDING_VERIFICATION",
            "independent_solves": "NOT_RUN",
        }
        factory.atomic_json(output / "report.json", result)
        return result


def review_file_licenses(acquired, output, limit=24):
    if not 1 <= limit <= 24:
        raise ValueError("A rights tranche can inspect at most 24 data paths")
    with _CampaignLock(output / "rights"):
        work = {}
        for source in factory.load_sources(acquired):
            notice = source.get("code_license", {})
            if source["state"] != "SOURCE_ACQUIRED" or notice.get("status") != "NOTICE_ACQUIRED":
                continue
            license_text = (acquired / "licenses" / notice["sha256"]).read_bytes()
            if hashlib.sha256(license_text).hexdigest() != notice["sha256"]:
                raise ValueError("Acquired code notice does not match its receipt")
            original = source.get("resolved_path", source["path"])
            for reference in source["analysis"].get("data_paths", []):
                path = rights.resolve(original, reference)
                if path and path.lower().endswith(rights.DATA_SUFFIXES):
                    work.setdefault((source["repository_key"], source["commit"], path), source)
        policy = [list(key) for key in sorted(work)[:limit]]
        policy_path = output / "rights-scope.json"
        if policy_path.exists() and factory.read(policy_path) != policy:
            raise ValueError("Rights source scope changed across resume")
        factory.atomic_json(policy_path, policy)
        decisions = []
        for identity in policy:
            source = work[tuple(identity)]
            path = identity[-1]
            receipt = output / "checks" / f"{factory.recipe_key(identity)}.json"
            if receipt.exists():
                decision = factory.read(receipt)
            else:
                try:
                    decision = rights.check_file_license(source, path, output)
                except (OSError, ValueError) as exc:
                    decision = {"path": path, "state": "CHECK_FAILED", "reason": type(exc).__name__}
                decision.update(
                    notebook_id=source["id"], code_notice_sha256=source["code_license"]["sha256"]
                )
                factory.atomic_json(receipt, decision)
            decisions.append(decision)
        result = {
            "status": "FILE_LICENSE_REVIEW_RECORDED",
            "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            "distinct_file_paths": len(work),
            "checked": len(decisions),
            "file_level_license_evidence": sum(
                row["state"] == "FILE_LEVEL_LICENSE_EVIDENCE" for row in decisions
            ),
            "decisions": decisions,
        }
        factory.atomic_json(output / "rights-report.json", result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--acquired", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=MAX_SOURCES)
    parser.add_argument("--review-file-licenses", action="store_true")
    args = parser.parse_args()
    if not os.environ.get("SLURM_JOB_ID") or os.environ.get("SLURM_CLUSTER_NAME") != "jed":
        parser.error("Production acquisition requires a Jed Slurm allocation")
    os.umask(0o077)
    if args.review_file_licenses:
        result = review_file_licenses(args.acquired, args.output)
    elif args.catalog:
        result = run(args.catalog, args.acquired, args.output, args.limit)
    else:
        parser.error("Discovery requires a catalog")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
