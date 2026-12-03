#!/usr/bin/env python3
"""Validate curator metadata offline; never download, solve or score a task."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from scientific_notebook_agents.d3.registry import load_registry, readiness  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=ROOT / "benchmarks/pilot/tasks.json")
    args = parser.parse_args()
    try:
        registry = load_registry(args.registry)
        print(json.dumps({"registry_validation": "PASS", **readiness(registry)}, indent=2))
    except (OSError, ValueError, KeyError, TypeError):
        print("Registry validation failed; no task was executed.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
