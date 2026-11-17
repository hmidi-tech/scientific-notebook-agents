"""Allowlist export. Real solver execution still requires an OS read boundary."""

import hashlib
import shutil
from pathlib import Path

from ..safety import SafetyError, contained, project_output
from .manifest import TaskManifest

FORBIDDEN = {"gold_results", "gold_program.py", "eval_script.py", "benchmark", "reference"}


def validate_solver_workspace(root: Path) -> tuple[str, ...]:
    """Accept only regular, unlinked public input files, with no hidden components."""
    if root.is_symlink():
        raise SafetyError("Solver root cannot be a symlink")
    root = root.resolve(strict=True)
    files = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        contained(root, str(relative))
        if any(p.startswith(".") or p in FORBIDDEN for p in relative.parts):
            raise SafetyError("Hidden or restricted content in solver workspace")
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


def export_solver_inputs(manifest_path: Path, destination: Path) -> dict[str, str]:
    """Copy public files to a new directory and return an external hash receipt."""
    manifest = TaskManifest.load(manifest_path)
    if "UNKNOWN" in manifest.licenses.values():
        raise SafetyError("License review required before exporting task inputs")
    destination = project_output(destination)
    source = manifest_path.parent.resolve()
    if destination.is_relative_to(source) or source.is_relative_to(destination):
        raise SafetyError("Source and solver roots must be separate")
    if destination.exists():
        raise SafetyError("Refusing to merge or overwrite a solver workspace")
    # Validate the complete allowlist before copying anything.
    sources = {p: contained(source, p) for p in manifest.public_paths()}
    for relative in sources:
        if any(p.startswith(".") or p in FORBIDDEN for p in Path(relative).parts):
            raise SafetyError("Forbidden public filename")
    if sum(p.stat().st_size for p in sources.values()) > 10_000_000:
        raise SafetyError("Offline export capped at 10 MB; review real task size first")
    destination.mkdir(parents=True)
    for relative, source_file in sources.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_file, target)
    validate_solver_workspace(destination)
    return {p: hashlib.sha256((destination / p).read_bytes()).hexdigest() for p in sorted(sources)}
