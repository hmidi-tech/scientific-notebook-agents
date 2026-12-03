"""Read the targeted Zenodo cohorts without opening any notebook for execution."""

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROTOCOL = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))

COHORT = """
WITH source AS (
    SELECT n.id, n.name AS path, n.language_version, n.code_cells,
           n.code_cells_with_output, n.max_execution_count, n.sha1_source,
           r.repository, r."commit" AS revision, r.domain, d.license_key,
           a.doi AS article_doi,
           CASE
               WHEN n.language_version IS NULL OR n.language_version = 'unknown'
                    OR length(n.language_version) <= 3
                 THEN 'version_filter'
               WHEN n.max_execution_count = -1 THEN 'missing_cell_numbers'
           END AS cohort
    FROM notebooks n
    LEFT JOIN executions e ON e.notebook_id = n.id
    JOIN repositories r ON r.id = n.repository_id
    LEFT JOIN repository_data d ON d.repository_id = r.id
    LEFT JOIN article a ON a.id = r.article_id
    WHERE e.id IS NULL AND n.language = 'python'
)
"""
CANDIDATES = (
    4417, 4425, 4432, 4435, 8124, 8125, 8130, 8145, 16305, 16332, 22842, 22860,
    23426, 23430, 23433, 23444, 23445, 23446, 25439, 6154, 6163,
    986, 20303, 20313, 20317, 20319, 20321, 20322, 20324, 20325, 20329, 20333,
    20339, 20344, 20345, 20348, 20440, 20454, 20462, 20464,
)


def read_cohorts(database):
    database = database.resolve(strict=True)
    with database.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != PROTOCOL["database_sha256"]:
        raise ValueError("Unexpected corpus checksum")
    if any(database.with_name(database.name + ext).exists() for ext in ("-journal", "-wal")):
        raise ValueError("Expected a stable dataset export")
    with sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        totals = connection.execute(COHORT + """
            SELECT cohort, COUNT(*) AS notebooks, COUNT(DISTINCT id) AS distinct_ids,
                   SUM(code_cells > 0) AS with_code,
                   SUM(code_cells_with_output > 0) AS with_saved_outputs,
                   SUM(max_execution_count > 0 AND code_cells_with_output > 0)
                       AS with_cell_numbers_and_outputs
            FROM source WHERE cohort IS NOT NULL GROUP BY cohort
        """).fetchall()
        placeholders = ",".join("?" for _ in CANDIDATES)
        candidates = connection.execute(COHORT + f"""
            SELECT * FROM source
            WHERE cohort IS NOT NULL AND id IN ({placeholders}) ORDER BY id
        """, CANDIDATES).fetchall()
    if any(row["notebooks"] != row["distinct_ids"] for row in totals):
        raise ValueError("Cohort join contains repeated notebook IDs")
    if {row["id"] for row in candidates} != set(CANDIDATES):
        raise ValueError("Some selected IDs are missing from the target cohorts")
    return {
        "evidence_type": "ARCHIVED_EXECUTION_METADATA",
        "database_sha256": digest,
        "cohorts": [dict(row) for row in totals],
        "review_batch": [dict(row) for row in candidates],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents:
        parser.error("Choose an output below the project root")
    result = read_cohorts(args.database)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
