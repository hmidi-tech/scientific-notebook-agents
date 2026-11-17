#!/usr/bin/env python3
"""Hash local inputs/code and record tools without copying data or credentials."""

import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    files = []
    for relative in ("src", "scripts", "tests", "experiments/configs"):
        files.extend(
            p
            for p in (ROOT / relative).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and not p.is_symlink()
        )
    files.extend(ROOT / name for name in ("pyproject.toml", "Makefile", "CODEX_MASTER_PROMPT.md"))
    git = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=5,
    )
    if git.returncode not in (0, 128):
        raise RuntimeError("Unexpected Git diagnostic failure")
    record = {
        "evidence_type": "LOCAL_ENGINEERING_RECEIPT",
        "scientific_experiments": "NOT_RUN",
        "python": platform.python_version(),
        "git_commit": git.stdout.strip() if git.returncode == 0 else None,
        "git_head_status": "COMMITTED" if git.returncode == 0 else "UNBORN_OR_UNAVAILABLE",
        "source_hashes_sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files)
        },
    }
    destination = ROOT / "reports/reproducibility.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Reproducibility receipt: {len(record['source_hashes_sha256'])} hashed files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
