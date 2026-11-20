"""Evidence receipts must preserve earlier runs and identify uncommitted inputs."""

import json
import subprocess
import sys

from scientific_notebook_agents.safety import PROJECT_ROOT


def test_snapshot_preserves_receipt_and_records_revision(tmp_path):
    output = tmp_path / "receipt.json"
    command = [sys.executable, "scripts/snapshot_evidence.py", "--output", str(output)]
    result = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, timeout=15)
    assert result.returncode == 0
    before = output.read_bytes()
    receipt = json.loads(before)
    assert receipt["timestamp_utc"].endswith("+00:00")
    assert receipt["working_tree_status"] in {"CLEAN", "UNCOMMITTED_CHANGES"}
    assert "src/scientific_notebook_agents/cli.py" in receipt["source_hashes_sha256"]
    assert not any(p.startswith("data/raw/") for p in receipt["source_hashes_sha256"])
    repeat = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, timeout=15)
    assert repeat.returncode != 0
    assert output.read_bytes() == before
