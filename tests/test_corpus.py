import hashlib
import json
import sqlite3

import pytest

from scientific_notebook_agents.corpus.fixtures import create_miniature_database
from scientific_notebook_agents.corpus.sqlite import (
    execute_funnel,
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
