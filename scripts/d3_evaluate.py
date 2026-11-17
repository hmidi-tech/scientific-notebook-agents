#!/usr/bin/env python3
"""Evaluate sealed predictions only after approval. Never launches a solver or pulls."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from scientific_notebook_agents.d3.evaluator import (  # noqa: E402
    EvaluationConfig,
    evaluate_submission,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission", required=True, type=Path)
    parser.add_argument("--solver-inputs", required=True, type=Path)
    parser.add_argument("--solver-session-terminated", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--task-id", required=True)
    parser.add_argument(
        "--image", required=True, help="Pinned repository@sha256:digest, already local"
    )
    parser.add_argument("--provenance-url", required=True)
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--approve-evaluation", action="store_true")
    args = parser.parse_args()
    try:
        config = EvaluationConfig(
            args.task_id, args.image, "REAL", args.provenance_url, timeout_seconds=args.timeout
        )
        result = evaluate_submission(
            args.submission,
            args.output,
            config,
            approved=args.approve_evaluation,
            solver_inputs=args.solver_inputs,
            solver_session_terminated=args.solver_session_terminated,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    # A completed container with an unreviewed verdict format is deliberately unscored.
    if result["evaluation_pass"] is None:
        return 2
    return 0 if result["evaluation_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
