"""Regressions for deterministic provenance extraction and the Codex adapter.

These verify the rights extractor never infers data rights from a code
license and that the authorized Codex synthesis adapter produces a valid
structured request without invoking any provider.
"""

import json

from scripts import zenodo_factory_rights as rights
from scripts import zenodo_synthesis_codex_cli as codex_adapter


def _source(repo, notebook_path, data_paths, commit="c" * 40):
    return {
        "id": 777,
        "sha256": "e" * 64,
        "state": "SOURCE_ACQUIRED",
        "repository_key": repo,
        "commit": commit,
        "path": notebook_path,
        "analysis": {"cell_count": 5, "data_paths": data_paths},
    }


def test_content_license_pending_fetch_without_download(tmp_path):
    source = _source("demotu/bmc", "notebooks/nb.ipynb", ["../data/table.csv"])
    licenses = {"demotu/bmc": "cc-by-4.0"}
    records, decision = rights.extract_source(source, licenses, tmp_path, fetch_data=False)
    assert len(records) == 1
    assert records[0]["data_rights"] == "CONTENT_LICENSE_PENDING_FETCH"
    assert decision["auto_records"] == 1


def test_code_license_data_is_pending_review_not_auto(tmp_path):
    source = _source("owner/repo", "nb.ipynb", ["data/values.csv"])
    licenses = {"owner/repo": "mit"}
    records, decision = rights.extract_source(source, licenses, tmp_path, fetch_data=False)
    assert records == []
    states = [n["state"] for n in decision["notes"]]
    assert "PENDING_DATA_REVIEW" in states
    note = next(n for n in decision["notes"] if n["state"] == "PENDING_DATA_REVIEW")
    assert note["code_license"] == "mit"


def test_no_license_yields_no_records(tmp_path):
    source = _source("owner/repo", "nb.ipynb", ["data/values.csv"])
    records, decision = rights.extract_source(source, {}, tmp_path, fetch_data=False)
    assert records == []
    assert any(n["state"] == "NO_LICENSE" for n in decision["notes"])


def test_relative_pointer_escape_is_skipped(tmp_path):
    source = _source("demotu/bmc", "nb.ipynb", ["../../etc/passwd", "https://example.com/x.csv"])
    records, decision = rights.extract_source(
        source, {"demotu/bmc": "cc-by-4.0"}, tmp_path, fetch_data=False
    )
    assert records == []
    states = {n["state"] for n in decision["notes"]}
    assert states <= {"SKIPPED_NONLOCAL", "SKIPPED_SUFFIX"}


def test_resolve_rejects_absolute_and_escaping_paths():
    assert rights.resolve("a/nb.ipynb", "/etc/passwd") is None
    assert rights.resolve("a/nb.ipynb", "../../secret.csv") is None
    assert rights.resolve("a/nb.ipynb", "https://x/y.csv") is None
    assert rights.resolve("a/nb.ipynb", "data/t.csv") == "a/data/t.csv"


def test_codex_adapter_schema_is_valid_and_bounded(tmp_path):
    schema = codex_adapter.RESPONSE_SCHEMA
    assert schema["type"] == "object"
    templates = schema["properties"]["recipes"]["items"]["properties"]["template"]["enum"]
    assert "describe" in templates and "regression" in templates
    json.dumps(schema)
    context = tmp_path / "ctx.json"
    context.write_text(json.dumps({"authorized_datasets": []}))
    command = codex_adapter.build_command(
        context, tmp_path / "s.json", tmp_path / "m.json", "gpt-5-codex", tmp_path / "ws"
    )
    # Bounded, read-only, schema-constrained, isolated workdir; no provider runs here.
    assert command[:4] == ["codex", "exec", "--sandbox", "read-only"]
    assert "--output-schema" in command and "--output-last-message" in command
    assert "--cd" in command


def test_codex_schema_lists_all_properties_in_required():
    """OpenAI strict output schemas require every property key in 'required'."""
    item = codex_adapter.RESPONSE_SCHEMA["properties"]["recipes"]["items"]
    assert set(item["required"]) == set(item["properties"])


def test_codex_adapter_isolated_env_preserves_only_codex_auth(tmp_path):
    env = codex_adapter.isolated_env(tmp_path / "home")
    assert env["HOME"] == str(tmp_path / "home")
    assert "CODEX_HOME" in env
    # No secret-bearing or repository variables leak through.
    assert set(env) <= {"HOME", "CODEX_HOME", "PATH", "TERM", "LANG"}
