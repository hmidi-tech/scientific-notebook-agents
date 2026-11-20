#!/usr/bin/env python3
"""Hash local inputs/code and record tools without copying data or credentials."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from scientific_notebook_agents.safety import project_output  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    now = datetime.now(UTC)
    files = []
    for relative in ("src", "scripts", "tests", "experiments/configs", "benchmarks", "docs"):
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
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, timeout=5
    )
    if status.returncode != 0:
        raise RuntimeError("Cannot determine working-tree provenance")
    record = {
        "evidence_type": "LOCAL_ENGINEERING_RECEIPT",
        "scientific_experiments": "NOT_RUN",
        "python": platform.python_version(),
        "timestamp_utc": now.isoformat(),
        "git_commit": git.stdout.strip() if git.returncode == 0 else None,
        "git_head_status": "COMMITTED" if git.returncode == 0 else "UNBORN_OR_UNAVAILABLE",
        "working_tree_status": "UNCOMMITTED_CHANGES" if status.stdout else "CLEAN",
        "validation_results": "Recorded separately; source hashing does not run tests",
        "source_hashes_sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(files)
        },
    }
    destination = project_output(
        args.output
        or (ROOT / "reports/local-runs" / now.strftime("%Y%m%dT%H%M%S%fZ") / "reproducibility.json")
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2) + "\n")
    print(f"Reproducibility receipt: {len(record['source_hashes_sha256'])} hashed files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
