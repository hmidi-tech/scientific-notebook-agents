import hashlib
import json
import sqlite3

import pytest

from scientific_notebook_agents.corpus.fixtures import create_miniature_database
from scientific_notebook_agents.corpus.sqlite import (
    execute_funnel,
    inspect_database,
    inspect_schema,
    readonly_database,
)
from scientific_notebook_agents.safety import PROJECT_ROOT

DEFINITION = PROJECT_ROOT / "experiments/configs/miniature_funnel.json"


def test_readonly_introspection_and_funnel(tmp_path):
    path = tmp_path / "tiny ? fixture.sqlite"
    create_miniature_database(path)
    original = hashlib.sha256(path.read_bytes()).hexdigest()
    schema = inspect_schema(path)
    tables = [o for o in schema["objects"] if o["type"] == "table"]
    assert len(tables) == 2
    attempts = next(o for o in tables if o["name"] == "fixture_attempts")
    assert attempts["foreign_keys"] and attempts["indexes"]
    report = execute_funnel(path, DEFINITION)
    assert report["evidence_type"] == "SYNTHETIC"
    assert [s["distinct_notebooks"] for s in report["stages"]] == [6, 5, 4, 3, 2]
    assert report["stages"][2]["duplicate_rows"] == 1
    assert report["stages"][3]["denominator_previous"] == 4
    with readonly_database(path) as connection, pytest.raises(sqlite3.OperationalError):
        connection.execute("DELETE FROM fixture_notebooks")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == original


def test_no_silent_database_creation(tmp_path):
    path = tmp_path / "missing.sqlite"
    with pytest.raises(FileNotFoundError):
        inspect_schema(path)
    assert not path.exists()


def test_profile_counts_synthetic_rows_without_modifying_database(tmp_path):
    path = tmp_path / "synthetic.sqlite"
    create_miniature_database(path)
    before = path.read_bytes()
    report = inspect_database(path)
    assert report["integrity"] == {
        "status": "PASS",
        "sql": "PRAGMA integrity_check",
        "messages": ["ok"],
    }
    counts = {t["name"]: t["row_count"] for t in report["tables"]}
    assert counts["fixture_notebooks"] == 6
    assert counts["fixture_attempts"] > counts["fixture_notebooks"]
    assert all(t["status"] == "MEASURED" for t in report["tables"])
    assert report["database_sha256"] == hashlib.sha256(before).hexdigest()
    assert report["database_size_bytes"] == len(before)
    assert report["file_unchanged"]
    assert path.read_bytes() == before


def test_profile_quotes_observed_identifiers_and_retains_real_zero(tmp_path):
    path = tmp_path / "synthetic.sqlite"
    with sqlite3.connect(path) as connection:
        connection.execute('CREATE TABLE "odd"" table" (value INTEGER)')
        connection.execute("CREATE VIEW ignored_view AS SELECT 1")
    report = inspect_database(path)
    assert report["tables"] == [
        {
            "name": 'odd" table',
            "status": "MEASURED",
            "row_count": 0,
            "sql": 'SELECT COUNT(*) FROM "odd"" table"',
        }
    ]


def test_profile_rejects_live_database_and_symlink(tmp_path):
    path = tmp_path / "synthetic.sqlite"
    create_miniature_database(path)
    linked = tmp_path / "linked.sqlite"
    linked.symlink_to(path)
    with pytest.raises(ValueError, match="symlink"):
        inspect_database(linked)
    path.with_name(path.name + "-wal").touch()
    with pytest.raises(ValueError, match="stable export"):
        inspect_database(path)


def test_profile_interruption_never_becomes_a_passing_empty_count(tmp_path, monkeypatch):
    from contextlib import contextmanager

    from scientific_notebook_agents.corpus import sqlite as module

    path = tmp_path / "synthetic.sqlite"
    create_miniature_database(path)

    @contextmanager
    def interrupted_connection(path, **kwargs):
        with readonly_database(path) as connection:
            connection.set_authorizer(
                lambda action, first, *_: (
                    sqlite3.SQLITE_DENY
                    if action == sqlite3.SQLITE_PRAGMA and first == "integrity_check"
                    else sqlite3.SQLITE_OK
                )
            )
            yield connection

    monkeypatch.setattr(module, "readonly_database", interrupted_connection)
    report = inspect_database(path)
    assert report["integrity"]["status"] == "ERROR"
    assert report["integrity"]["error"]
    assert all(t["status"] == "NOT_RUN" and t["row_count"] is None for t in report["tables"])


def test_arbitrary_schema_names(tmp_path):
    path = tmp_path / "other.sqlite"
    connection = sqlite3.connect(path)
    connection.execute('CREATE TABLE "odd table" ("odd column" TEXT)')
    connection.close()
    assert inspect_schema(path)["objects"][0]["columns"][0]["name"] == "odd column"


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM fixture_notebooks RETURNING notebook_key AS notebook_id",
        "ATTACH DATABASE ':memory:' AS attack",
        "SELECT notebook_key FROM fixture_notebooks",
        "SELECT NULL AS notebook_id",
    ],
)
def test_query_contract_and_readonly_gate(tmp_path, sql):
    db = tmp_path / "tiny.sqlite"
    create_miniature_database(db)
    definition = tmp_path / "definition.json"
    definition.write_text(
        json.dumps(
            {
                "evidence_type": "SYNTHETIC",
                "stages": [{"name": "bad", "definition": "adversarial fixture", "sql": sql}],
            }
        )
    )
    with pytest.raises((sqlite3.Error, ValueError)):
        execute_funnel(db, definition)


def test_funnel_must_be_nested(tmp_path):
    db = tmp_path / "tiny.sqlite"
    create_miniature_database(db)
    definition = tmp_path / "definition.json"
    definition.write_text(
        json.dumps(
            {
                "evidence_type": "SYNTHETIC",
                "stages": [
                    {"name": "first", "definition": "n1", "sql": "SELECT 'n1' AS notebook_id"},
                    {"name": "second", "definition": "n2", "sql": "SELECT 'n2' AS notebook_id"},
                ],
            }
        )
    )
    with pytest.raises(ValueError, match="subset"):
        execute_funnel(db, definition)
