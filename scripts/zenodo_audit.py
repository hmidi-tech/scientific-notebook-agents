#!/usr/bin/env python3
"""Read-only aggregate audit of the inspected Zenodo 8226725 v2 artifact.

No archived code is imported or executed. Queries describe stored records;
execution flags are historical observations, not new notebook runs.
"""

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from scientific_notebook_agents.corpus.sqlite import (  # noqa: E402
    execute_funnel,
    readonly_database,
)
from scientific_notebook_agents.safety import project_output  # noqa: E402

QUERIES = {
    "notebook_keys": """SELECT COUNT(*) AS rows, COUNT(DISTINCT id) AS distinct_ids,
        SUM(id IS NULL) AS null_ids, SUM(repository_id IS NULL) AS null_repository_ids,
        SUM(total_cells = 0) AS zero_cell_records,
        SUM(kernel = 'no-kernel' AND nbformat = '0') AS invalid_format_records
        FROM notebooks""",
    "execution_keys": """SELECT COUNT(*) AS rows, COUNT(DISTINCT id) AS distinct_ids,
        COUNT(DISTINCT notebook_id) AS distinct_notebooks,
        SUM(notebook_id IS NULL) AS null_notebook_ids,
        SUM(reason IS NULL) AS null_reasons, SUM(skip IS NULL) AS null_skip,
        SUM(processed IS NULL) AS null_processed FROM executions""",
    "execution_modes_and_skip": """SELECT mode, skip, COUNT(*) AS rows,
        COUNT(DISTINCT notebook_id) AS distinct_notebooks FROM executions
        GROUP BY mode, skip ORDER BY mode, skip""",
    "attempt_multiplicity": """SELECT attempts, COUNT(*) AS notebook_count FROM
        (SELECT notebook_id, COUNT(*) AS attempts FROM executions
         GROUP BY notebook_id) GROUP BY attempts ORDER BY attempts""",
    "join_integrity": """SELECT
        (SELECT COUNT(*) FROM executions e LEFT JOIN notebooks n ON n.id=e.notebook_id
         WHERE n.id IS NULL) AS orphan_executions,
        (SELECT COUNT(*) FROM notebooks n LEFT JOIN repositories r ON r.id=n.repository_id
         WHERE r.id IS NULL) AS orphan_notebooks,
        (SELECT COUNT(*) FROM executions e JOIN notebooks n ON n.id=e.notebook_id
         WHERE e.repository_id IS NOT n.repository_id) AS execution_repository_mismatches,
        (SELECT COUNT(*) FROM repository_data d LEFT JOIN repositories r
         ON r.id=d.repository_id WHERE r.id IS NULL) AS orphan_repository_metadata""",
    "repository_metadata_multiplicity": """SELECT metadata_rows, COUNT(*) AS repositories
        FROM (SELECT r.id, COUNT(d.id) AS metadata_rows FROM repositories r
        LEFT JOIN repository_data d ON d.repository_id=r.id GROUP BY r.id)
        GROUP BY metadata_rows ORDER BY metadata_rows""",
    "historical_flags_by_skip": """SELECT skip, COUNT(*) AS execution_rows,
        COUNT(DISTINCT CASE WHEN (processed & 44)=32 THEN notebook_id END)
            AS finished_notebooks,
        COUNT(DISTINCT CASE WHEN (processed & 44)=32 AND (processed & 16)=16
            THEN notebook_id END) AS same_output_notebooks
        FROM executions GROUP BY skip ORDER BY skip""",
    "null_reason_flag_patterns": """SELECT processed, COUNT(*) AS raw_rows,
        COUNT(DISTINCT notebook_id) AS distinct_notebooks,
        SUM(diff_count=0) AS zero_diff_count_rows,
        SUM(diff_count IS NULL) AS null_diff_count_rows
        FROM executions WHERE reason IS NULL GROUP BY processed ORDER BY processed""",
    "identity_predicates": """SELECT
        SUM((processed & 16)=16) AS same_flag_rows,
        SUM((processed & 16)=16 AND (processed & 44)!=32) AS same_flag_not_finished_rows,
        SUM(reason IS NULL AND diff_count=0) AS no_reason_zero_diff_rows,
        SUM(reason IS NULL AND (processed & 44)!=32) AS no_reason_not_finished_rows
        FROM executions""",
    "dependency_read_errors": """SELECT mode,
        SUM(reason='<Read notebook error>') AS read_error_rows,
        SUM(reason IS NULL) AS null_reason_rows, COUNT(*) AS raw_rows
        FROM executions WHERE skip=0 AND processed>0
        AND (reason IS NULL OR reason!='<Skipping notebook>')
        GROUP BY mode ORDER BY mode""",
    "dependency_modes": """SELECT mode, COUNT(*) AS raw_rows,
        COUNT(DISTINCT notebook_id) AS distinct_notebooks FROM executions
        WHERE skip=0 AND (reason IS NULL OR reason!='<Skipping notebook>')
        AND processed>0 GROUP BY mode ORDER BY mode""",
    "licenses_of_all_finished_identical": """SELECT d.license_key,
        COUNT(*) AS joined_rows, COUNT(DISTINCT n.id) AS distinct_notebooks
        FROM notebooks n JOIN executions e ON e.notebook_id=n.id
        LEFT JOIN repository_data d ON d.repository_id=n.repository_id
        WHERE (e.processed & 44)=32 AND (e.processed & 16)=16
        GROUP BY d.license_key ORDER BY d.license_key""",
    "licenses_of_active_finished_identical": """SELECT d.license_key,
        COUNT(*) AS joined_rows, COUNT(DISTINCT n.id) AS distinct_notebooks
        FROM notebooks n JOIN executions e ON e.notebook_id=n.id
        LEFT JOIN repository_data d ON d.repository_id=n.repository_id
        WHERE e.skip=0 AND (e.reason IS NULL OR e.reason!='<Skipping notebook>')
        AND (e.processed & 44)=32 AND (e.processed & 16)=16
        GROUP BY d.license_key ORDER BY d.license_key""",
    "licenses_of_null_reason_zero_diff": """SELECT d.license_key,
        COUNT(*) AS joined_rows, COUNT(DISTINCT n.id) AS distinct_notebooks
        FROM notebooks n JOIN executions e ON e.notebook_id=n.id
        LEFT JOIN repository_data d ON d.repository_id=n.repository_id
        WHERE e.reason IS NULL AND e.diff_count=0
        GROUP BY d.license_key ORDER BY d.license_key""",
}

SAMPLE_PREDICATES = {
    "dependency_install": "e.mode=3 AND e.processed=0",
    "missing_data": "e.reason IN ('FileNotFoundError', 'IOError')",
    "timeout": "(e.processed & 8)=8",
}


def sample_query(predicate: str) -> str:
    """Choose the smallest eligible notebook ID in each predeclared failure class."""
    return f"""SELECT n.id AS notebook_id, n.name AS notebook_path,
        n.sha1_source AS upstream_source_sha1, n.language, n.language_version,
        n.code_cells, n.total_cells, n.max_execution_count,
        r.domain, r.repository, r."commit" AS repository_commit,
        a.doi, a.published_date, d.license_key AS repository_license_key,
        e.id AS historical_execution_id, e.mode, e.reason, e.processed,
        e.duration AS historical_duration_seconds, e.diff_count,
        (SELECT COUNT(*) FROM cell_modules m WHERE m.notebook_id=n.id)
            AS recorded_import_occurrences,
        (SELECT COUNT(*) FROM requirement_files q WHERE q.repository_id=r.id)
            AS recorded_dependency_files
        FROM notebooks n JOIN executions e ON e.notebook_id=n.id
        JOIN repositories r ON r.id=n.repository_id
        LEFT JOIN article a ON a.id=r.article_id
        LEFT JOIN repository_data d ON d.repository_id=r.id
        WHERE e.skip=0 AND (e.reason IS NULL OR e.reason!='<Skipping notebook>')
        AND n.total_cells>0 AND {predicate} ORDER BY n.id LIMIT 1"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "data/raw/db.sqlite")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = project_output(args.output)
    if output.exists():
        raise FileExistsError("Refusing to replace an audit receipt")
    before = args.database.stat()
    definitions = [
        ROOT / "experiments/configs/zenodo_8226725_all_flags_v1.json",
        ROOT / "experiments/configs/zenodo_8226725_active_v1.json",
        ROOT / "experiments/configs/zenodo_8226725_null_reason_v1.json",
    ]
    result = {
        "evidence_type": "REAL_CORPUS_METADATA_ANALYSIS",
        "created_utc": datetime.now(UTC).isoformat(),
        "notebook_execution_status": "NOT_RUN",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "funnels": [execute_funnel(args.database, p) for p in definitions],
        "audit_queries": {},
    }
    with readonly_database(args.database, seconds=60) as connection:
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
        connection.set_authorizer(
            lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY
        )
        for name, sql in QUERIES.items():
            rows = connection.execute(sql).fetchmany(1001)
            if len(rows) > 1000:
                raise ValueError("Aggregate query exceeded 1000-row budget")
            result["audit_queries"][name] = {"sql": sql, "rows": [dict(r) for r in rows]}
        result["sample_design"] = {
            "selection": "Smallest notebook ID per historical failure class; no license filter",
            "representativeness": "Convenience sample for inspection, not a population estimate",
            "execution_status": "NOT_RUN",
            "original_notebook_sha256": None,
            "dataset_rights": "UNKNOWN",
            "external_input_inventory": "NOT_INSPECTED",
            "historical_environment_reconstruction": "NOT_RUN",
            "candidates": {},
        }
        for label, predicate in SAMPLE_PREDICATES.items():
            sql = sample_query(predicate)
            rows = [dict(r) for r in connection.execute(sql)]
            result["sample_design"]["candidates"][label] = {
                "status": "METADATA_SELECTED" if rows else "NO_ELIGIBLE_RECORD",
                "sql": sql,
                "rows": rows,
            }
    after = args.database.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (
        after.st_size,
        after.st_mtime_ns,
        after.st_ino,
    ) or any(Path(str(args.database) + s).exists() for s in ("-wal", "-journal")):
        raise ValueError("DATABASE_CHANGED during aggregate audit")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Recorded {len(QUERIES)} aggregate queries and {len(definitions)} funnels in {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
