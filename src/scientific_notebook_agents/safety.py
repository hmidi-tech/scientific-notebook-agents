"""Filesystem checks for local tools; these are not a process sandbox."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class SafetyError(ValueError):
    """A requested operation crosses a declared boundary."""


def contained(root: Path, relative: str, *, must_exist: bool = True) -> Path:
    """Resolve a relative path, rejecting traversal, symlinks and hardlinked files."""
    root = root.resolve(strict=True)
    rel = Path(relative)
    if not relative or rel.is_absolute() or ".." in rel.parts or "\\" in relative:
        raise SafetyError("Expected a nonempty relative path without traversal")
    path = root / rel
    for part in [path, *path.parents]:
        if part == root:
            break
        if part.is_symlink():
            raise SafetyError("Symlinks are not allowed")
    resolved = path.resolve(strict=must_exist)
    if not resolved.is_relative_to(root) or resolved == root:
        raise SafetyError("Path must be strictly below the declared root")
    if resolved.is_file() and resolved.stat().st_nlink != 1:
        raise SafetyError("Hardlinked files are not allowed")
    return resolved


def project_output(path: Path) -> Path:
    """Confine all tool writes to this checkout without following symlinks."""
    absolute = path.absolute()
    try:
        relative = absolute.relative_to(PROJECT_ROOT)
    except ValueError as exc:
        raise SafetyError("Output must be inside the project root") from exc
    if relative.parts and relative.parts[0] in {".git", ".aws", ".agents", ".codex"}:
        raise SafetyError("Protected tool directories cannot be output targets")
    return contained(PROJECT_ROOT, str(relative), must_exist=False)
