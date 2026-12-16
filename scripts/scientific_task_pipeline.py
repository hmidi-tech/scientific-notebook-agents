#!/usr/bin/env python3
"""Unified, resumable scientific-task production entry point.

This is a thin orchestrator over the existing factory stages. It does not
re-implement them; it chains them and reports honest, measured progress.
The heavy lifting lives in the modules it calls:

  Discovery / rights / analysis / synthesis / reference  ->  zenodo_task_factory
  Stage G  deterministic evaluator + 8 controls          ->  zenodo_factory_evaluator
  Stage H  independent blinded Codex solver + Docker      ->  zenodo_factory_solver
  Stage I  dedup + honest final acceptance ledger         ->  zenodo_factory_final

Each stage is idempotent and resumable. External inference (Stage H and the
model workflow of Stage G) only runs with explicit ``--execute`` and a
positive ``--budget``; everything else is deterministic and offline.

Examples
--------
Aggregate the current corpus into the honest final ledger (offline, cheap)::

    python scripts/scientific_task_pipeline.py status

Validate deterministic evaluators (Stage G, offline Docker, no model)::

    python scripts/scientific_task_pipeline.py evaluate \\
        --package experiments/zenodo_d3_factory/batch-02 \\
        --output experiments/runs/evaluator_stageG_batch-02

Run the independent blinded solver (Stage H, spends Codex quota)::

    python scripts/scientific_task_pipeline.py solve \\
        --package experiments/zenodo_d3_factory/batch-02 \\
        --output experiments/runs/solver_stageH_batch02 \\
        --execute --budget 18 --max-attempts 2

The acceptance pipeline for a new package, end to end, is: build the package
with ``zenodo_task_factory.py`` (discovery through REFERENCE_VALIDATED), then
``evaluate`` (Stage G), then ``solve --execute`` (Stage H), then ``status``
(Stage I). ``status`` reads whatever evidence exists and reports the real
counts; it never fabricates a gate.
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(module, extra):
    return subprocess.call([sys.executable, str(ROOT / "scripts" / module), *extra])


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)

    s = sub.add_parser("status", help="Stage I: honest final-acceptance ledger")
    s.add_argument("--output", default=str(ROOT / "reports/final-acceptance.json"))

    e = sub.add_parser("evaluate", help="Stage G: deterministic evaluator + 8 controls")
    e.add_argument("--package", required=True)
    e.add_argument("--output", required=True)
    e.add_argument("--task")

    v = sub.add_parser("solve", help="Stage H: independent blinded Codex solver")
    v.add_argument("--package", required=True)
    v.add_argument("--output", required=True)
    v.add_argument("--task")
    v.add_argument("--execute", action="store_true")
    v.add_argument("--budget", type=int, default=0)
    v.add_argument("--max-attempts", type=int, default=1)
    v.add_argument("--reasoning", default="medium")

    # produce: the autonomous, resumable end-to-end orchestrator. It owns
    # inventory, pre-inference gating, synthesis, reference, export, Stage G,
    # Stage H and the final ledger. Offline-safe without --execute.
    pr = sub.add_parser("produce", help="Autonomous resumable production run (all stages)")
    pr.add_argument("--state")
    pr.add_argument("--output", required=True)
    pr.add_argument("--batch", required=True)
    pr.add_argument("--target", type=int, default=30)
    pr.add_argument("--acquire", type=int, default=0)
    pr.add_argument("--execute", action="store_true")
    pr.add_argument("--provider", choices=("cli", "swissai"), default="swissai")
    pr.add_argument("--model")
    pr.add_argument("--synthesis-budget", type=int, default=0)
    pr.add_argument("--solve-budget", type=int, default=0)
    pr.add_argument("--attempts", type=int, default=2)
    pr.add_argument("--max-attempts", type=int, default=1)
    pr.add_argument("--workers", type=int, default=2)
    pr.add_argument("--execution-seconds", type=int, default=40)
    pr.add_argument("--reasoning", default="medium")

    args, _ = parser.parse_known_args()
    if args.action == "status":
        return _run("zenodo_factory_final.py", ["--output", args.output])
    if args.action == "evaluate":
        extra = ["--package", args.package, "--output", args.output]
        if args.task:
            extra += ["--task", args.task]
        return _run("zenodo_factory_evaluator.py", extra)
    if args.action == "solve":
        extra = ["--package", args.package, "--output", args.output]
        if args.task:
            extra += ["--task", args.task]
        if args.execute:
            extra += ["--execute", "--budget", str(args.budget)]
        extra += ["--max-attempts", str(args.max_attempts), "--reasoning", args.reasoning]
        return _run("zenodo_factory_solver.py", extra)
    if args.action == "produce":
        extra = [
            "--output",
            args.output,
            "--batch",
            args.batch,
            "--target",
            str(args.target),
            "--acquire",
            str(args.acquire),
            "--provider",
            args.provider,
            "--synthesis-budget",
            str(args.synthesis_budget),
            "--solve-budget",
            str(args.solve_budget),
            "--attempts",
            str(args.attempts),
            "--max-attempts",
            str(args.max_attempts),
            "--workers",
            str(args.workers),
            "--execution-seconds",
            str(args.execution_seconds),
            "--reasoning",
            args.reasoning,
        ]
        if args.state:
            extra += ["--state", args.state]
        if args.model:
            extra += ["--model", args.model]
        if args.execute:
            extra.append("--execute")
        return _run("zenodo_production.py", extra)
    parser.error("unknown action")


if __name__ == "__main__":
    raise SystemExit(main())
