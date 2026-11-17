import json
import subprocess
import sys

from scientific_notebook_agents.corpus.fixtures import create_miniature_database
from scientific_notebook_agents.safety import PROJECT_ROOT


def test_complete_lifecycle_command(tmp_path):
    output = tmp_path / "lifecycle.json"
    result = subprocess.run(
        [sys.executable, "scripts/d3_lifecycle_demo.py", "--output", str(output)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    evidence = json.loads(output.read_text())
    assert evidence["validation_status"] == "TESTED_SYNTHETIC"
    assert evidence["real_d3_experiment_status"] == "NOT_RUN"
    assert evidence["solver_process_pid"] != evidence["evaluator_process_pid"]
    assert evidence["evaluation_pass"] is True
    assert evidence["external_model_calls"] == 0


def test_corpus_missing_then_available_command(tmp_path):
    database = tmp_path / "approved-fixture.sqlite"
    output = tmp_path / "readiness.json"
    command = [
        sys.executable,
        "scripts/corpus_readiness.py",
        "--database",
        str(database),
        "--output",
        str(output),
    ]
    missing = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=10)
    assert missing.returncode == 2
    assert json.loads(output.read_text())["error_category"] == "MISSING_DATABASE"
    assert not database.exists()
    create_miniature_database(database)
    available = subprocess.run(
        command, cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=10
    )
    assert available.returncode == 0, available.stderr
    inspected = json.loads(output.read_text())
    assert len(inspected["schema"]["schema_sha256"]) == 64
    assert inspected["funnel_status"] == "NOT_RUN"
