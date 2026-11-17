#!/usr/bin/env python3
"""Run trusted SYNTHETIC solution/evaluation processes; no Docker, model or network."""

import argparse
import json
import shutil
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from support.docker_fixture import FixtureDocker  # noqa: E402

from scientific_notebook_agents.agents.process import run_streamed  # noqa: E402
from scientific_notebook_agents.d3.evaluator import (  # noqa: E402
    EvaluationConfig,
    evaluate_submission,
)
from scientific_notebook_agents.d3.isolation import export_solver_inputs  # noqa: E402
from scientific_notebook_agents.d3.submission import freeze_submission  # noqa: E402
from scientific_notebook_agents.safety import project_output  # noqa: E402


def run_demo() -> dict:
    run = project_output(ROOT / ".local/d3-lifecycle" / uuid.uuid4().hex)
    run.mkdir(parents=True)
    task = ROOT / "tests/fixtures/d3/task_synthetic_mean"
    public = run / "public"
    input_hashes = export_solver_inputs(task / "manifest.json", public)
    execution = run / "execution"
    shutil.copytree(public, execution)
    shutil.copyfile(ROOT / "experiments/synthetic_solution/solution.py", execution / "solution.py")
    # Only this previously inspected authored fixture executes on the host.
    solver = run_streamed(
        [sys.executable, "-I", str(execution / "solution.py")], cwd=execution, timeout=10
    )
    submission = run / "sealed"
    freeze_submission(execution / "solution.py", execution / "pred_results", submission)
    private = run / "private-evaluation"
    daemon = FixtureDocker(task / "private/expected.json")
    configuration = EvaluationConfig(
        "task_synthetic_mean",
        "hananemoussa/d3-gym@sha256:" + "a" * 64,
        "SYNTHETIC",
        "synthetic://authored-lifecycle",
        verdict_contract="json_v1",
    )
    evaluated = evaluate_submission(
        submission,
        private,
        configuration,
        approved=True,
        command=daemon,
        solver_inputs=public,
        solver_session_terminated=True,
    )
    return {
        "implementation_status": "IMPLEMENTED",
        "validation_status": evaluated["validation_status"],
        "evidence_type": "SYNTHETIC",
        "real_d3_experiment_status": "NOT_RUN",
        "external_model_calls": 0,
        "solver_process_pid": solver.pid,
        "evaluator_process_pid": daemon.evaluator_pid,
        "public_input_hashes_sha256": input_hashes,
        "submission": evaluated["submission"],
        "evaluation_pass": evaluated["evaluation_pass"],
        "cleanup_status": evaluated["cleanup_status"],
        "private_run_directory": str(run.relative_to(ROOT)),
        "limitations": [
            "Docker boundary simulated, not tested",
            "No OS read isolation in simulation",
            "Authored solution, not an agent experiment",
            "No real D3 task evaluated",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("reports/d3_lifecycle.synthetic.json"))
    args = parser.parse_args()
    result = run_demo()
    output = project_output(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["evaluation_pass"] is True and result["cleanup_status"] == "REMOVED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
