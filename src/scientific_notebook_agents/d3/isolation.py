"""Allowlist export. Real solver execution still requires an OS read boundary."""

import hashlib
import os
import stat
import tempfile
import unicodedata
from pathlib import Path

from ..safety import SafetyError, contained, project_output
from .manifest import TaskManifest

FORBIDDEN = {"gold_results", "gold_program.py", "eval_script.py", "benchmark", "reference"}
MAX_EXPORT_BYTES = 10_000_000


def validate_solver_workspace(root: Path) -> tuple[str, ...]:
    """Accept only regular, unlinked public input files, with no hidden components."""
    if root.is_symlink():
        raise SafetyError("Solver root cannot be a symlink")
    root = root.resolve(strict=True)
    files = []
    seen = set()
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        contained(root, str(relative))
        name = relative.as_posix()
        folded = name.casefold()
        if (
            folded in seen
            or name != unicodedata.normalize("NFC", name)
            or not name.isprintable()
            or ":" in name
            or any(p.startswith(".") or p.casefold() in FORBIDDEN for p in relative.parts)
        ):
            raise SafetyError("Hidden, restricted or noncanonical content in solver workspace")
        seen.add(folded)
        if path.is_dir():
            if relative.parts[0] != "datasets":
                raise SafetyError("Only datasets/ may be a directory")
            continue
        if not path.is_file():
            raise SafetyError("Only regular files are allowed")
        public = (
            str(relative) == "task_instruction.txt"
            or (len(relative.parts) == 1 and path.name.endswith("_preview.txt"))
            or (len(relative.parts) >= 2 and relative.parts[0] == "datasets")
        )
        if not public:
            raise SafetyError("Non-allowlisted solver file")
        files.append(str(relative))
    if "task_instruction.txt" not in files:
        raise SafetyError("Missing task instruction")
    return tuple(files)


def export_solver_inputs(
    manifest_path: Path,
    destination: Path,
    *,
    expected_hashes: dict[str, str] | None = None,
    expected_sizes: dict[str, int] | None = None,
) -> dict[str, str]:
    """Publish an exact allowlisted snapshot to a fresh local solver input directory.

    Read and hash each file once, before creating the final directory. Registered
    real exports use the inventory and hashes from a reviewed curator registry.
    Archives, when listed as approved files, are copied as bytes and never expanded.
    """
    manifest = TaskManifest.load(manifest_path)
    if "UNKNOWN" in manifest.licenses.values():
        raise SafetyError("License review required before exporting task inputs")
    if manifest.evidence_type == "REAL" and expected_hashes is None:
        raise SafetyError("Real exports require an audited hash inventory")
    destination = project_output(destination)
    source = manifest_path.parent.resolve()
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise SafetyError("Source and solver roots must be separate")
    if destination.exists():
        raise SafetyError("Refusing to merge or overwrite a solver workspace")
    sources = {p: contained(source, p) for p in manifest.public_paths()}
    if expected_hashes is not None and set(expected_hashes) != sources.keys():
        raise SafetyError("Public inventory differs from the audited inventory")
    remaining = MAX_EXPORT_BYTES
    payloads = {}
    for relative, path in sorted(sources.items()):
        if any(p.startswith(".") or p.casefold() in FORBIDDEN for p in Path(relative).parts):
            raise SafetyError("Forbidden public filename")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            metadata = os.fstat(handle.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise SafetyError("Only regular unlinked source files are allowed")
            data = handle.read(remaining + 1)
        remaining -= len(data)
        if remaining < 0:
            raise SafetyError("Offline export capped at 10 MB; review real task size first")
        if expected_sizes is not None and len(data) != expected_sizes.get(relative, len(data)):
            raise SafetyError("Public artifact changed since review (size)")
        payloads[relative] = data
    hashes = {p: hashlib.sha256(data).hexdigest() for p, data in payloads.items()}
    if expected_hashes is not None and hashes != expected_hashes:
        raise SafetyError("Public artifact changed since review (hash)")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".solver-export-", dir=destination.parent) as work:
        staging = Path(work) / "bundle"
        for relative, data in payloads.items():
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        validate_solver_workspace(staging)
        if destination.exists():
            raise SafetyError("Refusing to merge or overwrite a solver workspace")
        staging.rename(destination)
    return hashes
