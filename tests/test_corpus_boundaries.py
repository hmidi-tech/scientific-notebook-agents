import hashlib
import json
import sqlite3

import pytest

from scientific_notebook_agents.corpus.fixtures import create_miniature_database
from scientific_notebook_agents.corpus.sqlite import execute_funnel, inspect_schema
from scientific_notebook_agents.safety import PROJECT_ROOT


@pytest.fixture
def bound_definition(tmp_path):
    database = tmp_path / "fixture.sqlite"
    create_miniature_database(database)
    schema = inspect_schema(database)
    definition = json.loads(
        (PROJECT_ROOT / "experiments/configs/miniature_funnel.json").read_text()
    )
    definition.update(
        definition_id="authored-miniature",
        definition_version=1,
        schema_sha256=schema["schema_sha256"],
        database_sha256=hashlib.sha256(database.read_bytes()).hexdigest(),
        database_provenance_url="synthetic://fixture-not-zenodo",
    )
    path = tmp_path / "bound.json"
    path.write_text(json.dumps(definition))
    return database, path, definition


def test_bound_sql_provenance_and_duplicate_ids(bound_definition):
    database, path, definition = bound_definition
    result = execute_funnel(database, path)
    assert result["schema_sha256"] == definition["schema_sha256"]
    assert result["database_sha256"] == definition["database_sha256"]
    assert result["definition_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert result["definition_version"] == 1
    assert result["stages"][1]["duplicate_rows"] == 1
    assert result["stages"][1]["distinct_notebooks"] == 5


def test_same_data_with_changed_schema_is_rejected(bound_definition):
    database, path, definition = bound_definition
    connection = sqlite3.connect(database)
    connection.execute("CREATE INDEX another_index ON fixture_notebooks(code_license)")
    connection.close()
    definition["database_sha256"] = hashlib.sha256(database.read_bytes()).hexdigest()
    path.write_text(json.dumps(definition))
    with pytest.raises(ValueError, match="SCHEMA_MISMATCH"):
        execute_funnel(database, path)


def test_data_changed_without_schema_change_is_rejected(bound_definition):
    database, path, _ = bound_definition
    connection = sqlite3.connect(database)
    connection.execute("DELETE FROM fixture_attempts WHERE attempt_id=1")
    connection.commit()
    connection.close()
    with pytest.raises(ValueError, match="DATABASE_MISMATCH"):
        execute_funnel(database, path)


def test_real_definitions_cannot_bypass_schema_provenance_gate(bound_definition):
    database, path, definition = bound_definition
    definition.update(
        evidence_type="REAL", database_provenance_url="https://zenodo.org/records/8226725"
    )
    definition.pop("schema_sha256")
    path.write_text(json.dumps(definition))
    with pytest.raises(ValueError, match="REAL analyses require"):
        execute_funnel(database, path)


@pytest.mark.parametrize(
    "value",
    [
        [],
        {"evidence_type": "SYNTHETIC", "stages": ["not a stage"]},
        {"evidence_type": [], "stages": []},
    ],
)
def test_malformed_definitions_fail_clearly(bound_definition, value):
    database, path, _ = bound_definition
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        execute_funnel(database, path)


def test_mixed_notebook_id_types_are_rejected(bound_definition):
    database, path, definition = bound_definition
    definition["stages"] = [
        {
            "name": "mixed",
            "definition": "ambiguous fixture IDs",
            "sql": "SELECT 1 AS notebook_id UNION ALL SELECT '1' AS notebook_id",
        }
    ]
    path.write_text(json.dumps(definition))
    with pytest.raises(ValueError, match="Mixed notebook ID"):
        execute_funnel(database, path)


def test_zero_denominator_is_unknown_not_zero(bound_definition):
    database, path, definition = bound_definition
    definition["stages"] = [
        {
            "name": "empty",
            "definition": "empty authored subset",
            "sql": "SELECT notebook_key AS notebook_id FROM fixture_notebooks WHERE 0",
        }
    ]
    path.write_text(json.dumps(definition))
    stage = execute_funnel(database, path)["stages"][0]
    assert stage["fraction_previous"] is None


def test_wal_database_is_not_an_immutable_export(bound_definition):
    database, path, _ = bound_definition
    database.with_name(database.name + "-wal").write_bytes(b"SYNTHETIC live-WAL sentinel")
    with pytest.raises(ValueError, match="stable export"):
        execute_funnel(database, path)
