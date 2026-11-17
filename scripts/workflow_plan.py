#!/usr/bin/env python3
"""Print the verified upstream driver command; no workflow step is executed."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientific_notebook_agents.d3.workflow import workflow_plan  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, default=Path("external/D3-Gym"))
    parser.add_argument("--matched-tasks", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(".local/workflow"))
    args = parser.parse_args()
    try:
        print(json.dumps(workflow_plan(args.upstream, args.matched_tasks, args.output), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
