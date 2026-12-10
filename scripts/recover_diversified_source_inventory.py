"""Rebuild the source acquisition metadata from the verified notebook database."""

import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

from scripts.acquire_diverse_notebook_sources import candidates
from scripts.build_zenodo_task_handoff import ROOT, encoded, sha

DATABASE_SHA = "069e379dd8754638f3943aef0734ab5ca9914f86797fbe9adddc99cfac37185e"
COVERAGE = ROOT / "deliverables/completed-handoff/notebook-coverage.json"
RECOVERY = ROOT / "deliverables/recovered-notebooks/recovered-notebooks.zip"
BASELINE_REPORT = ROOT / "deliverables/diversified-continuation-20261210/verification-report.json"
QUERY = """
SELECT n.id, r.domain, r.repository, r."commit", n.name, n.language,
       d.license_key, n.sha1_source
FROM notebooks AS n JOIN executions AS e ON e.notebook_id = n.id
JOIN repositories AS r ON r.id = n.repository_id
LEFT JOIN repository_data AS d ON d.repository_id = r.id
WHERE e.skip = 0 AND (e.processed & 44) = 32 AND (e.processed & 16) = 16
ORDER BY n.id
"""


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def audit_cache(cache, queue, recovered):
    baseline = json.loads(BASELINE_REPORT.read_bytes())["tasks"]
    known = {digest: {notebook} for notebook, digest in recovered.items()}
    for row in baseline:
        if row["notebook_sha256"]:
            known.setdefault(row["notebook_sha256"], set()).add(int(row["source_notebook_id"]))
    candidates_in_queue = {row["notebook_id"]: row for row in queue}
    rows, excluded = [], []
    for receipt in sorted((cache / "sources").glob("*.json")):
        record = json.loads(receipt.read_bytes())
        notebook = record.get("id")
        if notebook not in candidates_in_queue or record.get("state") != "SOURCE_ACQUIRED":
            continue
        candidate = candidates_in_queue[notebook]
        expected = candidate["repository"], candidate["source_commit"], candidate["notebook_path"]
        observed = record["repo"], record["commit"], record["path"]
        digest = record["sha256"]
        path = cache / "notebooks" / f"{digest}.ipynb"
        if observed != expected or not path.is_file() or file_sha256(path) != digest:
            excluded.append({"notebook_id": notebook, "status": "CACHE_PROVENANCE_MISMATCH"})
            continue
        rows.append(
            {
                "notebook_id": notebook,
                "notebook_sha256": digest,
                "cache_path": str(path.relative_to(cache)),
                "cached_source_receipt_sha256": file_sha256(receipt),
                "baseline_or_recovery_hash_ids": sorted(known.get(digest, [])),
                "dataset_rights": "NOT_REVIEWED",
                "docker_validation": "NOT_RUN",
            }
        )
    by_digest = Counter(row["notebook_sha256"] for row in rows)
    return {
        "cache_path": str(cache),
        "verified_candidate_source_bytes": len(rows),
        "distinct_candidate_source_hashes": len(by_digest),
        "hashes_shared_with_known_notebooks": len(known.keys() & by_digest.keys()),
        "candidates_without_verified_cached_source": len(queue) - len(rows),
        "rows": rows,
        "exclusions": excluded,
    }


def rebuild(database, output, cache=None):
    db_sha = file_sha256(database)
    if db_sha != DATABASE_SHA:
        raise ValueError("The archived database SHA-256 does not match the provenance receipt")
    coverage = json.loads(COVERAGE.read_bytes())
    local = {row["notebook_id"]: row for row in coverage if row["source_kind"] == "LOCAL_RECOVERY"}
    historical = {r["notebook_id"]: r for r in coverage if r["source_kind"] == "HISTORICAL_MATCH"}
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        rows = db.execute(QUERY).fetchall()
        sql_args = ",".join("?" for _ in local)
        cell_counts = dict(
            db.execute(
                f"""SELECT notebook_id, COUNT(*) FROM cells
                WHERE notebook_id IN ({sql_args}) GROUP BY notebook_id""",
                sorted(local),
            )
        )
    if len(rows) != len(historical) or {row[0] for row in rows} != historical.keys():
        raise ValueError("The historical selection does not match the tracked handoff IDs")

    source_catalog = []
    for notebook, domain, repository, commit, source_path, language, license_key, digest in rows:
        original = historical[notebook]
        if (repository, commit, source_path) != (
            original["repository"],
            original["revision"],
            original["original_path"],
        ):
            raise ValueError(f"Pinned historical source diverged for {notebook}")
        source_catalog.append(
            {
                "notebook_id": notebook,
                "repository": repository,
                "source_commit": commit,
                "notebook_path": source_path,
                "language": language,
                "archived_repository_license": license_key,
                "domain": domain,
                "archived_cell_source_sha1": digest,
                "source_bytes_sha256": None,
                "retrieval": "NOT_RUN",
                "code_rights": "NOT_REVIEWED",
                "dataset_rights": "NOT_REVIEWED",
            }
        )
    with ZipFile(RECOVERY) as recovery:
        if recovery.testzip() is not None:
            raise ValueError("The 434-notebook recovery archive failed its CRC check")
        members = json.loads(recovery.read("manifest.json"))
        recovered = {r["id"]: sha(recovery.read(f"notebooks/{r['local_copy']}")) for r in members}
    if not recovered.keys() <= local.keys():
        raise ValueError("Recovery ZIP is not a subset of the 692 notebook IDs")

    report = {
        "database_sha256": db_sha,
        "query": QUERY.strip(),
        "tracked_coverage_sha256": file_sha256(COVERAGE),
        "available_recovery_zip_sha256": file_sha256(RECOVERY),
        "historical_catalog_count": len(source_catalog),
        "local_recovery_ids": len(local),
        "exact_available_recovery_zip_members": len(recovered),
        "local_ids_without_that_zip_member": len(local.keys() - recovered.keys()),
        "archived_db_cell_rows": sum(cell_counts.values()),
        "recovery_rows": [
            {
                "notebook_id": key,
                "repository": row["repository"],
                "revision": row["revision"],
                "original_path": row["original_path"],
                "archived_db_cell_rows": cell_counts.get(key, 0),
                "available_recovery_zip_member_sha256": recovered.get(key),
                "pinned_original_url": (
                    f"https://raw.githubusercontent.com/{row['repository']}/{row['revision']}/"
                    + quote(row["original_path"], safe="/")
                ),
                "source_status": "RECOVERY_ZIP_MEMBER_VERIFIED"
                if key in recovered
                else "ARCHIVED_CELL_METADATA_FOUND",
            }
            for key, row in sorted(local.items())
        ],
        "limitations": [
            "Archive cell rows omit original notebook outputs and may predate recovery edits.",
            "A reconstructed metadata catalog cannot prove byte identity with the missing ZIP.",
            "Original candidate acquisition successes and exact file hashes require the receipts "
            "from the missing acquisition folders.",
            "Code notices and exact dataset rights must be checked separately.",
        ],
        "notebook_execution": "NOT_RUN",
        "candidate_acquisition": "NOT_RUN",
    }
    output.mkdir(mode=0o700)
    catalog = output / "historical-matching-879.json"
    catalog.write_bytes(encoded({"notebooks": source_catalog, "database_sha256": db_sha}))
    queue = list(candidates(catalog))
    report["scheduled_candidate_count"] = len(queue)
    report["scheduled_offsets"] = {
        str(offset): [r["notebook_id"] for r in queue[offset : offset + 100]]
        for offset in (0, 100, 200, 300)
    }
    report["repository_license_metadata_counts"] = dict(
        Counter(row["archived_repository_license"] or "UNKNOWN" for row in source_catalog)
    )
    if cache is not None:
        report["candidate_source_cache"] = audit_cache(cache, queue, recovered)
    (output / "source-recovery-report.json").write_bytes(encoded(report))
    print(
        f"{len(source_catalog)} historical entries, {len(queue)} candidate metadata rows, "
        f"{len(recovered)}/{len(local)} recovery notebook members available."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project.")
    rebuild(args.database.resolve(), output, args.cache.resolve() if args.cache else None)


if __name__ == "__main__":
    main()
