#!/usr/bin/env python3
"""Read-only review of an explicit initial-commit list; never stage or print secrets."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 1_000_000
SECRET_PATTERNS = {
    "PRIVATE_KEY_HEADER": re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    "GITHUB_TOKEN": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    "OPENAI_STYLE_KEY": re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}\b"),
    "AWS_ACCESS_KEY": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "GOOGLE_API_KEY": re.compile(r"\bAIza[A-Za-z0-9_-]{30,}\b"),
    "SLACK_TOKEN": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
}


def review(manifest: Path) -> dict:
    paths = [
        line.strip()
        for line in manifest.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    findings = []
    total = 0
    if not paths or len(paths) != len(set(paths)):
        findings.append({"category": "EMPTY_OR_DUPLICATE_PATH_LIST"})
    safe_paths = []
    for name in paths:
        relative = Path(name)
        path = ROOT / relative
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or not relative.parts
            or relative.parts[0] == ".git"
            or any(p.is_symlink() for p in [path, *path.parents])
            or not path.resolve().is_relative_to(ROOT)
        ):
            findings.append({"path": name, "category": "UNSAFE_PATH"})
        else:
            safe_paths.append(name)
    ignored = subprocess.run(
        ["git", "check-ignore", "--no-index", "--stdin"],
        cwd=ROOT,
        input="\n".join(safe_paths) + "\n",
        capture_output=True,
        text=True,
        timeout=10,
    )
    if ignored.returncode not in (0, 1):
        raise RuntimeError("Cannot inspect Git ignore rules")
    ignored_paths = set(ignored.stdout.splitlines())
    for name in safe_paths:
        path = ROOT / name
        if name in ignored_paths or "Zone.Identifier" in name:
            findings.append({"path": name, "category": "IGNORED_OR_METADATA_FILE"})
            continue
        if not path.is_file():
            findings.append({"path": name, "category": "MISSING_OR_NONREGULAR_FILE"})
            continue
        if path.stat().st_nlink != 1:
            findings.append({"path": name, "category": "UNSAFE_FILE_LINK"})
            continue
        size = path.stat().st_size
        total += size
        if size > MAX_BYTES:
            findings.append({"path": name, "category": "FILE_EXCEEDS_REVIEW_SIZE"})
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            findings.append({"path": name, "category": "BINARY_FILE_REQUIRES_REVIEW"})
            continue
        for number, line in enumerate(content.splitlines(), 1):
            for category, pattern in SECRET_PATTERNS.items():
                if pattern.search(line):
                    # Never include the matching line, token or file content in output.
                    findings.append({"path": name, "line": number, "category": category})
    return {
        "review_status": "PASS" if not findings else "REVIEW_REQUIRED",
        "candidate_count": len(paths),
        "total_candidate_bytes": total,
        "max_file_bytes": MAX_BYTES,
        "findings": findings,
        "scope": "Candidate working-tree files only; no index or remote mutation",
        "limitations": (
            "Common credential patterns only; manual content/staged-diff review required"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "docs/INITIAL_COMMIT_FILES.txt")
    args = parser.parse_args()
    try:
        result = review(args.manifest)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print("Commit review could not complete; no files were staged.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["review_status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
