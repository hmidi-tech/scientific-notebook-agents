"""Aggregate the recorded Stage H (blinded factory solver) results.

The factory solver (``scripts/zenodo_factory_solver.py``) writes one
``solver-state.json`` per task and campaign under
``experiments/runs/solver_stageH_<batch>/<task>/``. Those run directories live
in the curator workspace, not in this repository. This script reads them
read-only and writes aggregates only (task IDs, statuses, counts, budgets; no
paths, prompts or outputs) to ``paper/data/solver_summary.json``.

Counting rules, fixed before aggregation:

* Records whose first attempt used exactly 50 tokens are pytest fixtures and are
  dropped (a heuristic: real attempts used at least 8,084 tokens); the count is
  written to the output.
* A task counts once. A ``PREPARED`` record (workspace built, solver never
  called) is ignored when the same task has an attempted record elsewhere;
  otherwise the task is ``NOT_RUN``.
* Primary denominator: attempted tasks. Primary score: solved at the first
  attempt (the oracle check in a separate process accepts the solver output).
* Families are source notebooks (Zenodo record IDs). The micro rate pools tasks;
  the macro rate averages notebooks. Intervals: Wilson 95% (assumes independent
  tasks) and a bootstrap that resamples notebooks (10,000 draws, seed 42).

These tasks reached Stage H only after reference, oracle and evaluator checks,
and acceptance required a solve, so the rates describe solvability of the
selected cohort with one proprietary agent, not difficulty or a benchmark.

Usage::

    python scripts/paper_solver_summary.py --runs <curator>/experiments/runs \
        --ledger reports/final-acceptance.json
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from paper_sandbox_audit import wilson  # noqa: E402

OUT = ROOT / "paper" / "data" / "solver_summary.json"
FIXTURE_TOKENS = 50
BOOT_DRAWS = 10_000
BOOT_SEED = 42


def notebook_of(task_id: str) -> str:
    """Return the Zenodo record of a factory task ID (``task_zenodo_<id>_...``)."""
    parts = task_id.split("_")
    return parts[2] if len(parts) > 2 and parts[1] == "zenodo" else "unknown"


def is_fixture(state: dict) -> bool:
    attempts = state.get("attempts") or []
    return bool(attempts) and attempts[0].get("solve_call", {}).get("tokens_used") == FIXTURE_TOKENS


def load_states(runs: Path) -> tuple[dict[str, dict], dict[str, int]]:
    """One record per task: the attempted record if any, else a PREPARED one.

    Returns the records and counts of what was dropped. Two attempted records
    for the same task are an error, since the choice between them would be
    arbitrary.
    """
    chosen: dict[str, dict] = {}
    dropped = {"fixture_records": 0, "prepared_duplicates_ignored": 0}
    for path in sorted(runs.glob("solver_stageH_*/*/solver-state.json")):
        state = json.loads(path.read_text(encoding="utf-8"))
        if is_fixture(state):
            dropped["fixture_records"] += 1
            continue
        task = state["task_id"]
        if task not in chosen:
            chosen[task] = state
            continue
        if chosen[task].get("attempts") and state.get("attempts"):
            raise ValueError(f"Two attempted solver records for {task}")
        dropped["prepared_duplicates_ignored"] += 1
        if state.get("attempts"):
            chosen[task] = state
    return chosen, dropped


def bootstrap_by_group(groups: dict[str, list[int]], seed: int = BOOT_SEED) -> dict:
    """Percentile intervals for micro and macro rates, resampling whole groups."""
    rng = random.Random(seed)
    keys = sorted(groups)
    micro, macro = [], []
    for _ in range(BOOT_DRAWS):
        draw = [groups[rng.choice(keys)] for _ in keys]
        pooled = [x for g in draw for x in g]
        micro.append(sum(pooled) / len(pooled))
        macro.append(statistics.fmean(sum(g) / len(g) for g in draw))

    def ci(values: list[float]) -> list[float]:
        values = sorted(values)
        return [values[int(0.025 * BOOT_DRAWS)], values[int(0.975 * BOOT_DRAWS) - 1]]

    return {"draws": BOOT_DRAWS, "seed": seed, "micro95": ci(micro), "macro95": ci(macro)}


def summarize(states: dict[str, dict], ledger: dict[str, str]) -> dict:
    attempted = {t: s for t, s in states.items() if s.get("attempts")}
    not_run = sorted(t for t in states if t not in attempted)
    first = {t: int(s["attempts"][0]["category"] == "SOLVED") for t, s in attempted.items()}
    by_nb: dict[str, list[int]] = defaultdict(list)
    for task, ok in sorted(first.items()):
        by_nb[notebook_of(task)].append(ok)
    solved = sum(first.values())
    n = len(first)
    calls = [a["solve_call"] for s in attempted.values() for a in s["attempts"]]
    tokens = [c["tokens_used"] for c in calls if c.get("tokens_used") is not None]
    secs = [c["elapsed_seconds"] for c in calls if c.get("elapsed_seconds") is not None]
    failures = [
        {
            "task_id": t,
            "attempt_categories": [a["category"] for a in s["attempts"]],
            "oracle_reasons": sorted(
                {
                    a.get("verification", {}).get("oracle_check", {}).get("reason", "")
                    for a in s["attempts"]
                }
            ),
            "ledger_status": ledger.get(t, "NOT_IN_LEDGER"),
        }
        for t, s in sorted(attempted.items())
        if s["status"] != "SOLVED"
    ]
    return {
        "status": "MEASURED_FROM_RECORDS",
        "solver": {
            "agent": "Codex CLI, fresh session per task",
            "model_field": sorted({str(c.get("model")) for c in calls}),
            "model_note": "null means the account default model at run time",
            "reasoning": sorted({str(c.get("reasoning")) for c in calls}),
            "inputs": "instruction and permitted data only; oracle check in a separate process",
        },
        "tasks_with_records": len(states),
        "attempted_tasks": n,
        "not_run_tasks": len(not_run),
        "solved_first_attempt": solved,
        "solved_any_attempt": sum(s["status"] == "SOLVED" for s in attempted.values()),
        "micro_rate": solved / n if n else None,
        "micro_wilson95": wilson(solved, n) if n else None,
        "notebooks": len(by_nb),
        "macro_rate": statistics.fmean(sum(g) / len(g) for g in by_nb.values()) if by_nb else None,
        "grouped_bootstrap": bootstrap_by_group(by_nb) if by_nb else None,
        "attempt_categories": dict(
            Counter(a["category"] for s in attempted.values() for a in s["attempts"])
        ),
        "attempts_total": len(calls),
        "solver_exit_codes": dict(Counter(str(c.get("exit_code")) for c in calls)),
        "isolation_verified": sum(
            bool(s.get("isolation_probe", {}).get("isolation_verified")) for s in states.values()
        ),
        "tokens_per_attempt": {
            "median": statistics.median(tokens),
            "min": min(tokens),
            "max": max(tokens),
        }
        if tokens
        else None,
        "seconds_per_attempt": {"median": statistics.median(secs), "max": max(secs)}
        if secs
        else None,
        "ledger_status_of_attempted": dict(
            Counter(ledger.get(t, "NOT_IN_LEDGER") for t in attempted)
        ),
        "failures": failures,
        "ledger_tasks_not_attempted": dict(
            Counter(st for t, st in ledger.items() if t not in attempted)
        ),
        "per_notebook": {
            nb: {"tasks": len(g), "solved_first": sum(g)} for nb, g in sorted(by_nb.items())
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--runs", type=Path, required=True, help="curator experiments/runs directory"
    )
    parser.add_argument("--ledger", type=Path, default=ROOT / "reports" / "final-acceptance.json")
    parser.add_argument(
        "--output", type=Path, default=OUT, help="default: the tracked paper/data file"
    )
    args = parser.parse_args(argv)
    rows = json.loads(args.ledger.read_text(encoding="utf-8"))["tasks"]
    ledger = {r["task_id"]: r["status"] for r in rows}
    states, dropped = load_states(args.runs)
    summary = summarize(states, ledger)
    summary["dropped_records"] = dropped
    args.output.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"attempted {summary['attempted_tasks']}, solved first {summary['solved_first_attempt']}, "
        f"notebooks {summary['notebooks']}, not run {summary['not_run_tasks']} -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
