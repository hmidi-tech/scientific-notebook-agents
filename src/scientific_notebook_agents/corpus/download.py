"""Explicit, bounded Zenodo retrieval and selected-member ZIP extraction.

No request occurs on import. Large retrieval and archive extraction are never part
of the default reproducer. The caller must review licenses before downloading data.
"""

import hashlib
import io
import json
import re
import stat
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from ..safety import SafetyError, project_output

APPROVAL_THRESHOLD = 200_000_000
METADATA_LIMIT = 2_000_000


def _zenodo_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "zenodo.org" or parsed.username:
        raise SafetyError("Only official HTTPS Zenodo URLs are allowed")
    return url


def fetch_metadata(record_id: str = "8226725") -> dict:
    if not record_id.isdigit():
        raise ValueError("Numeric Zenodo record ID required")
    request = urllib.request.Request(
        f"https://zenodo.org/api/records/{record_id}",
        headers={"User-Agent": "scientific-notebook-agents/0.1 local-research"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        _zenodo_url(response.geturl())
        length = response.headers.get("Content-Length")
        if length is not None and int(length) > METADATA_LIMIT:
            raise SafetyError("Unexpectedly large metadata response")
        content = response.read(METADATA_LIMIT + 1)
    if len(content) > METADATA_LIMIT:
        raise SafetyError("Metadata exceeds byte budget")
    result = json.loads(content)
    if str(result.get("id")) != record_id or not isinstance(result.get("files"), list):
        raise ValueError("Unexpected Zenodo metadata structure")
    return result


def verify_checksum(path: Path, expected: str) -> str:
    """Verify the publisher checksum and also return a local SHA-256."""
    algorithm, value = expected.split(":", 1)
    if algorithm not in {"md5", "sha256"} or not re.fullmatch(r"[a-f0-9]+", value):
        raise ValueError("Expected publisher md5:hex or sha256:hex checksum")
    digest = hashlib.new(algorithm, usedforsecurity=False)
    sha256 = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
            sha256.update(chunk)
    if digest.hexdigest() != value:
        raise ValueError("Publisher checksum mismatch; cached bytes are not trusted")
    return sha256.hexdigest()


def download_file(
    entry: dict,
    destination: Path,
    *,
    license_reviewed: bool = False,
    approve_large_download: bool = False,
    seconds: float = 120,
) -> dict:
    """Stream/resume one known-size file, never exceeding size/time budgets.

    A timed-out .part is preserved for an explicitly requested retry. If the server
    ignores Range, restart from byte zero. A cached complete file is checksum-verified.
    """
    if not license_reviewed:
        raise SafetyError("Explicit license review is required before data retrieval")
    size = entry.get("size")
    if type(size) is not int or size <= 0 or size > 1_000_000_000:
        raise SafetyError("Expected known positive size <=1 GB")
    if size > APPROVAL_THRESHOLD and not approve_large_download:
        raise SafetyError("Download >200 MB requires explicit user approval")
    if not 0 < seconds <= 120:
        raise SafetyError("One retrieval attempt must stay within 120 seconds")
    checksum = entry.get("checksum", "")
    if not re.fullmatch(r"(?:md5:[a-f0-9]{32}|sha256:[a-f0-9]{64})", checksum):
        raise ValueError("A valid publisher checksum is required before retrieval")
    url = _zenodo_url(entry["links"]["self"])
    destination = project_output(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if destination.stat().st_size != size:
            raise ValueError("Existing destination size differs; refusing overwrite")
        return {
            "status": "CACHE_VERIFIED",
            "size": size,
            "sha256": verify_checksum(destination, checksum),
            "source_url": url,
        }
    partial = project_output(destination.with_name(destination.name + ".part"))
    offset = partial.stat().st_size if partial.exists() else 0
    if offset > size:
        raise ValueError("Partial cache exceeds declared size")
    deadline = time.monotonic() + seconds
    if offset < size:
        headers = {"User-Agent": "scientific-notebook-agents/0.1 local-research"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=min(10, seconds)) as response:
            _zenodo_url(response.geturl())
            if response.status == 206:
                expected_range = f"bytes {offset}-{size - 1}/{size}"
                if response.headers.get("Content-Range") != expected_range:
                    raise ValueError("Unexpected partial response range")
                mode = "ab"
            elif response.status == 200:
                offset, mode = 0, "wb"
            else:
                raise ValueError("Unexpected HTTP status")
            length = response.headers.get("Content-Length")
            if length is not None and int(length) != size - offset:
                raise ValueError("HTTP size differs from metadata")
            with partial.open(mode) as handle:
                while True:
                    if time.monotonic() > deadline:
                        raise TimeoutError("Retrieval deadline reached; partial cache preserved")
                    chunk = response.read(min(1024 * 1024, size - offset + 1))
                    if not chunk:
                        break
                    offset += len(chunk)
                    if offset > size:
                        raise SafetyError("Response exceeded declared byte budget")
                    handle.write(chunk)
        if offset != size:
            raise ValueError("Incomplete response; partial cache preserved for resume")
    sha256 = verify_checksum(partial, checksum)
    partial.rename(destination)
    return {"status": "DOWNLOADED_VERIFIED", "size": size, "sha256": sha256, "source_url": url}


def zip_manifest(archive: Path) -> list[dict]:
    """Read the central directory of an existing local archive without extracting."""
    with zipfile.ZipFile(archive) as handle:
        return [
            {"name": i.filename, "size": i.file_size, "compressed_size": i.compress_size}
            for i in handle.infolist()
        ]


def remote_zip_manifest(
    entry: dict,
    *,
    max_transfer: int = 2_000_000,
    text_members: tuple[str, ...] = (),
) -> dict:
    """Read ZIP directory via HTTP ranges only; refuse servers ignoring Range.

    Does not extract members or retrieve the whole archive. A strict cumulative
    byte budget and <=16 requests prevent fallback to a large download.
    Optionally inspect at most two small README/license texts, never a database.
    """
    url = _zenodo_url(entry["links"]["self"])
    size = entry.get("size")
    if type(size) is not int or size <= 0 or not 0 < max_transfer <= 2_000_000:
        raise ValueError("Known archive size and transfer cap <=2 MB required")
    if len(text_members) > 2 or any(
        PurePosixPath(m).is_absolute()
        or ".." in PurePosixPath(m).parts
        or "\\" in m
        or PurePosixPath(m).name not in {"README.md", "LICENSE"}
        for m in text_members
    ):
        raise SafetyError("Only two explicit README/license text members may be inspected")

    class RangeReader(io.RawIOBase):
        def __init__(self):
            self.position = 0
            self.transferred = 0
            self.requests = 0

        def seekable(self):
            return True

        def tell(self):
            return self.position

        def seek(self, offset, whence=0):
            new = offset + (0 if whence == 0 else self.position if whence == 1 else size)
            if whence not in (0, 1, 2) or not 0 <= new <= size:
                raise ValueError("Invalid archive seek")
            self.position = new
            return new

        def read(self, amount=-1):
            amount = size - self.position if amount < 0 else min(amount, size - self.position)
            if not amount:
                return b""
            if self.transferred + amount > max_transfer or self.requests >= 16:
                raise SafetyError("Remote ZIP directory exceeds transfer/request budget")
            start, end = self.position, self.position + amount - 1
            request = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(request, timeout=3) as response:
                self.requests += 1
                _zenodo_url(response.geturl())
                if response.status != 206:
                    raise SafetyError("Server ignored Range; no full-archive fallback allowed")
                if response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}":
                    raise ValueError("Unexpected HTTP range metadata")
                content = response.read(amount + 1)
            if len(content) != amount:
                raise ValueError("Unexpected HTTP range length")
            self.transferred += amount
            self.position += amount
            return content

    reader = RangeReader()
    with zipfile.ZipFile(reader) as archive:
        members = [
            {"name": i.filename, "size": i.file_size, "compressed_size": i.compress_size}
            for i in archive.infolist()
        ]
        documents = {}
        for name in text_members:
            matching = [info for info in archive.infolist() if info.filename == name]
            if len(matching) != 1 or matching[0].file_size > 100_000:
                raise SafetyError("Text member must be unique and <=100 KB")
            info = matching[0]
            if info.flag_bits & 1 or stat.S_ISLNK(info.external_attr >> 16):
                raise SafetyError("Encrypted/linked documentation is not supported")
            documents[name] = archive.read(info).decode("utf-8")
    return {
        "source_url": url,
        "status": "REMOTE_DIRECTORY_ONLY",
        "members": members,
        "transferred_bytes": reader.transferred,
        "range_requests": reader.requests,
        "documents": documents,
    }


def extract_selected_database(
    archive: Path,
    member: str,
    destination: Path,
    *,
    max_bytes: int = 500_000_000,
) -> dict:
    """Extract exactly one named db.sqlite; reject traversal, links and size bombs."""
    destination = project_output(destination)
    relative = PurePosixPath(member)
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or "\\" in member
        or relative.name != "db.sqlite"
    ):
        raise SafetyError("Select an explicit relative db.sqlite member without traversal")
    if destination.exists():
        raise FileExistsError("Refusing to overwrite extracted database")
    with zipfile.ZipFile(archive) as source:
        matches = [info for info in source.infolist() if info.filename == member]
        if len(matches) != 1:
            raise ValueError("Archive member must occur exactly once")
        info = matches[0]
        mode = info.external_attr >> 16
        if stat.S_ISLNK(mode) or info.is_dir() or info.flag_bits & 1:
            raise SafetyError("Linked/directory/encrypted members are not supported")
        if info.file_size > max_bytes or info.file_size <= 0:
            raise SafetyError("Selected database exceeds explicit extraction budget")
        destination.parent.mkdir(parents=True, exist_ok=True)
        partial = project_output(destination.with_name(destination.name + ".extract-part"))
        if partial.exists():
            raise FileExistsError("Previous extraction exists; inspect it before retrying")
        total, digest = 0, hashlib.sha256()
        with source.open(info) as reader, partial.open("xb") as writer:
            while chunk := reader.read(1024 * 1024):
                total += len(chunk)
                if total > max_bytes or total > info.file_size:
                    raise SafetyError("Extraction exceeds declared size")
                digest.update(chunk)
                writer.write(chunk)
        if total != info.file_size:
            raise ValueError("Incomplete extraction")
        with partial.open("rb") as handle:
            if handle.read(16) != b"SQLite format 3\x00":
                raise ValueError("Selected file is not a SQLite database")
        partial.rename(destination)
    return {"member": member, "size": total, "sha256": digest.hexdigest()}
