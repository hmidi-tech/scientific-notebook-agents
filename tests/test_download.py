import hashlib
import io
import json
import stat
import zipfile

import pytest

from scientific_notebook_agents.corpus.download import (
    download_file,
    extract_selected_database,
    fetch_metadata,
    remote_zip_manifest,
    verify_checksum,
    zip_manifest,
)
from scientific_notebook_agents.corpus.fixtures import create_miniature_database
from scientific_notebook_agents.safety import SafetyError


class FakeResponse(io.BytesIO):
    def __init__(self, content, *, status=200, headers=None):
        super().__init__(content)
        self.status = status
        self.headers = headers or {"Content-Length": str(len(content))}

    def geturl(self):
        return "https://zenodo.org/api/files/synthetic/file"


def entry_for(content):
    return {
        "size": len(content),
        "checksum": "md5:" + hashlib.md5(content).hexdigest(),
        "links": {"self": "https://zenodo.org/api/files/synthetic/file"},
    }


def test_permission_gates_before_network(tmp_path):
    entry = entry_for(b"fixture")
    with pytest.raises(SafetyError, match="license"):
        download_file(entry, tmp_path / "archive.zip")
    entry["size"] = 415_600_000
    with pytest.raises(SafetyError, match=">200 MB"):
        download_file(entry, tmp_path / "archive.zip", license_reviewed=True)


@pytest.mark.parametrize("resume", [False, True])
def test_streaming_resume_checksum_and_cache(tmp_path, monkeypatch, resume):
    content = b"SYNTHETIC offline download fixture"
    destination = tmp_path / "archive.zip"
    if resume:
        destination.with_name("archive.zip.part").write_bytes(content[:4])

    def opener(request, timeout):
        if resume:
            assert request.get_header("Range") == "bytes=4-"
            return FakeResponse(
                content[4:],
                status=206,
                headers={
                    "Content-Range": f"bytes 4-{len(content) - 1}/{len(content)}",
                    "Content-Length": str(len(content) - 4),
                },
            )
        return FakeResponse(content)

    monkeypatch.setattr("urllib.request.urlopen", opener)
    entry = entry_for(content)
    report = download_file(entry, destination, license_reviewed=True)
    assert report["sha256"] == hashlib.sha256(content).hexdigest()
    assert destination.read_bytes() == content
    assert download_file(entry, destination, license_reviewed=True)["status"] == "CACHE_VERIFIED"


def test_server_ignores_range_restart(tmp_path, monkeypatch):
    content = b"SYNTHETIC content"
    destination = tmp_path / "archive.zip"
    destination.with_name("archive.zip.part").write_bytes(content[:3])
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: FakeResponse(content))
    download_file(entry_for(content), destination, license_reviewed=True)
    assert destination.read_bytes() == content


def test_wrong_checksum_and_truncated_response(tmp_path, monkeypatch):
    content = b"fixture"
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: FakeResponse(b"wrong!!"))
    with pytest.raises(ValueError, match="checksum"):
        download_file(entry_for(content), tmp_path / "bad.zip", license_reviewed=True)
    assert not (tmp_path / "bad.zip").exists()
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: FakeResponse(b"short"))
    with pytest.raises(ValueError, match="size"):
        download_file(entry_for(content), tmp_path / "short.zip", license_reviewed=True)


def test_metadata_only(tmp_path, monkeypatch):
    data = json.dumps({"id": 8226725, "files": []}).encode()
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: FakeResponse(data))
    assert fetch_metadata()["id"] == 8226725
    with pytest.raises(ValueError):
        fetch_metadata("../escape")


def test_safe_selected_extraction(tmp_path):
    database = tmp_path / "fixture.sqlite"
    create_miniature_database(database)
    archive = tmp_path / "archive.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("corpus/analyses/db.sqlite", database.read_bytes())
        handle.writestr("unneeded.txt", "must not be extracted")
    manifest = zip_manifest(archive)
    assert len(manifest) == 2
    destination = tmp_path / "extracted/db.sqlite"
    result = extract_selected_database(archive, "corpus/analyses/db.sqlite", destination)
    assert result["sha256"] == hashlib.sha256(database.read_bytes()).hexdigest()
    assert not (destination.parent / "unneeded.txt").exists()
    with pytest.raises(FileExistsError):
        extract_selected_database(archive, "corpus/analyses/db.sqlite", destination)


@pytest.mark.parametrize("member", ["../db.sqlite", "/db.sqlite", "a\\db.sqlite", "other.txt"])
def test_zip_traversal(tmp_path, member):
    with pytest.raises(SafetyError):
        extract_selected_database(tmp_path / "unused.zip", member, tmp_path / "db.sqlite")


def test_zip_size_limit_and_symlink(tmp_path):
    archive = tmp_path / "archive.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("db.sqlite", b"x" * 20)
    with pytest.raises(SafetyError, match="budget"):
        extract_selected_database(archive, "db.sqlite", tmp_path / "db.sqlite", max_bytes=10)
    with zipfile.ZipFile(archive, "w") as handle:
        info = zipfile.ZipInfo("db.sqlite")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        handle.writestr(info, "target")
    with pytest.raises(SafetyError, match="Linked"):
        extract_selected_database(archive, "db.sqlite", tmp_path / "db.sqlite")


def test_checksum_failure(tmp_path):
    path = tmp_path / "fixture.txt"
    path.write_bytes(b"authored")
    with pytest.raises(ValueError, match="mismatch"):
        verify_checksum(path, "md5:" + "0" * 32)


def test_remote_directory_ranges_only(monkeypatch):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("fixture/db.sqlite", b"synthetic member, not extracted")
        archive.writestr("fixture/LICENSE", b"SYNTHETIC license text")
    content = buffer.getvalue()

    def opener(request, timeout):
        requested = request.get_header("Range").removeprefix("bytes=")
        start, end = map(int, requested.split("-"))
        return FakeResponse(
            content[start : end + 1],
            status=206,
            headers={"Content-Range": f"bytes {start}-{end}/{len(content)}"},
        )

    monkeypatch.setattr("urllib.request.urlopen", opener)
    result = remote_zip_manifest(entry_for(content), text_members=("fixture/LICENSE",))
    assert result["members"][0]["name"] == "fixture/db.sqlite"
    assert result["transferred_bytes"] < 2_000_000
    assert result["documents"]["fixture/LICENSE"] == "SYNTHETIC license text"
    with pytest.raises(SafetyError):
        remote_zip_manifest(entry_for(content), text_members=("fixture/db.sqlite",))
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: FakeResponse(content))
    with pytest.raises(SafetyError, match="ignored Range"):
        remote_zip_manifest(entry_for(content))
