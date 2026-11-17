#!/usr/bin/env python3
"""Check local Docker/image availability and print commands. Never pulls or runs."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientific_notebook_agents.d3.docker import docker_availability, docker_plan  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="hananemoussa/d3-gym:task_1")
    parser.add_argument("--solution", type=Path, required=True)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Always enabled; execution is deliberately unavailable",
    )
    args = parser.parse_args()
    try:
        plan = docker_plan(args.image, args.solution)
        plan["availability"] = docker_availability(args.image, Path.cwd())
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(plan, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
