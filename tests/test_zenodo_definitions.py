"""SYNTHETIC counterexamples for SQL translated from the inspected archive."""

import json
import sqlite3

import pytest

from scientific_notebook_agents.corpus.sqlite import execute_funnel
from scientific_notebook_agents.safety import PROJECT_ROOT


@pytest.mark.parametrize(
    ("definition", "expected"),
    [
        ("all_flags", [7, 2, 1]),
        ("active", [7, 6, 5, 2, 1]),
        ("null_reason", [7, 4, 2]),
    ],
)
def test_timeout_and_missing_reason_are_not_clean_success(tmp_path, definition, expected):
    database = tmp_path / "SYNTHETIC.sqlite"
    with sqlite3.connect(database) as connection:
        connection.executescript("""
            CREATE TABLE notebooks (id INTEGER PRIMARY KEY, kernel TEXT,
                                    nbformat TEXT, total_cells INTEGER);
            CREATE TABLE executions (notebook_id INTEGER, reason TEXT,
                                     processed INTEGER, skip INTEGER, diff_count INTEGER);
        """)
        connection.executemany(
            "INSERT INTO notebooks VALUES (?, 'python', '4', ?)",
            [(i, 0 if i == 7 else 3) for i in range(1, 8)],
        )
        connection.executemany(
            "INSERT INTO executions VALUES (?, ?, ?, 0, ?)",
            [
                (1, None, 35, 1),  # finished, different
                (2, None, 43, 1),  # timeout, different
                (3, None, 51, 0),  # finished, identical
                (4, None, 59, 0),  # timeout despite identical flag and zero diff
                (5, "ValueError", 55, 0),  # exception despite identical flag
                (6, "<Skipping notebook>", 0, None),
            ],
        )
    source = PROJECT_ROOT / f"experiments/configs/zenodo_8226725_{definition}_v1.json"
    config = json.loads(source.read_text())
    config["evidence_type"] = "SYNTHETIC"
    for key in ("database_sha256", "schema_sha256", "database_provenance_url"):
        config.pop(key)
    synthetic = tmp_path / "synthetic-definition.json"
    synthetic.write_text(json.dumps(config))
    result = execute_funnel(database, synthetic)
    assert [s["distinct_notebooks"] for s in result["stages"]] == expected
    assert all(s["duplicate_rows"] == 0 for s in result["stages"])
