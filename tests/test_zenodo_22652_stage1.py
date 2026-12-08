"""SYNTHETIC checks for the isolated Stage 1 request preparation."""

import hashlib
import json
import os
import shutil
import subprocess

import pytest

from scientific_notebook_agents.safety import SafetyError
from scripts import prepare_zenodo_22652_stage1 as stage1


@pytest.fixture
def candidate(tmp_path):
    root = tmp_path / "task_zenodo_22652"
    expected = {}
    for name in stage1.CANDIDATE_FILES:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        data = f"SYNTHETIC candidate input {name}\n".encode()
        path.write_bytes(data)
        expected[name] = hashlib.sha256(data).hexdigest()
    hashes = "".join(f"{digest}  {name}\n" for name, digest in expected.items())
    return root, hashlib.sha256(hashes.encode()).hexdigest()


@pytest.mark.parametrize("change", ["extra file", "changed bytes", "symlink", "fifo"])
def test_extra_or_unapproved_candidate_content_is_rejected(candidate, tmp_path, change):
    root, digest = candidate
    if change == "extra file":
        (root / "SYNTHETIC-extra.txt").touch()
    elif change == "changed bytes":
        (root / stage1.CANDIDATE_FILES[0]).write_text("SYNTHETIC changed data")
    elif change == "symlink":
        path = root / stage1.CANDIDATE_FILES[0]
        external = tmp_path / "SYNTHETIC-outside.txt"
        path.rename(external)
        path.symlink_to(external)
    else:
        path = root / stage1.CANDIDATE_FILES[0]
        path.rename(tmp_path / "SYNTHETIC-original.txt")
        os.mkfifo(path)
    output = tmp_path / "request"
    with pytest.raises(SafetyError):
        stage1.prepare_request(root, output, expected_sha256=digest)
    assert not output.exists()


def test_unavailable_isolation_fails_closed(candidate, tmp_path, monkeypatch):
    root, digest = candidate
    monkeypatch.setattr(stage1.shutil, "which", lambda *_args, **_kwargs: None)
    output = tmp_path / "request"
    with pytest.raises(SafetyError, match="unshare"):
        stage1.prepare_request(root, output, expected_sha256=digest)
    assert not output.exists()


def test_request_worker_has_only_approved_files_and_clean_environment(
    candidate, tmp_path, monkeypatch
):
    unshare = shutil.which("unshare")
    if (
        unshare is None
        or subprocess.run(
            [unshare, "--user", "--map-root-user", "--mount", "--net", "--pid", "--fork", "true"],
            env={"PATH": "/usr/bin:/bin"},
            capture_output=True,
            timeout=5,
        ).returncode
    ):
        pytest.skip("Linux unprivileged namespaces unavailable")
    monkeypatch.setenv("OPENAI_API_KEY", "SYNTHETIC-CREDENTIAL-SENTINEL")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "SYNTHETIC-regular-codex"))
    root, digest = candidate
    output = tmp_path / "request"
    receipt = stage1.prepare_request(root, output, expected_sha256=digest)
    artifact = (output / "request.json").read_text()
    assert receipt["request_sha256"] == hashlib.sha256(artifact.encode()).hexdigest()
    request = json.loads(artifact)
    assert request["tools"] == []
    files = json.loads(request["messages"][1]["content"])["files"]
    assert files == {name: (root / name).read_text() for name in stage1.CANDIDATE_FILES}
    assert str(tmp_path) not in artifact
    assert "SYNTHETIC-CREDENTIAL-SENTINEL" not in artifact
    assert receipt["isolated_worker"] == {
        "network_namespace_isolated": True,
        "host_paths_visible": False,
        "environment_clean": True,
        "chroot_capability_dropped": True,
    }
    assert receipt["external_model_calls"] == 0
    assert receipt["real_stage1_status"] == "NOT_RUN"
