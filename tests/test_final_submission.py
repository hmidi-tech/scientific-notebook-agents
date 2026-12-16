"""Tests for the creation-export audit, the evaluator sample and the real task example.

The creation-export fixtures are SYNTHETIC miniature archives; no private data
and no Docker are needed. The real task example uses tracked, rights-reviewed
files (Zenodo notebook 4083) in subprocess mode.
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import paper_creation_audit as audit  # noqa: E402
import paper_creation_evaluators as evaluators  # noqa: E402

PROGRAM = "import json\nprint(json.dumps({'x': %d}))\n"
EVALUATOR = "def eval():\n    return (True, 'ok')\n"


def _synthetic_zip(path: Path) -> Path:
    tasks = {
        "task_noaa_air_tile_00_000_a": (PROGRAM % 1, EVALUATOR, {"family": "a"}),
        "task_noaa_air_tile_00_001_a": (PROGRAM % 2, EVALUATOR, {"family": "a"}),
        "task_zenodo_8276087_cell1_b": (PROGRAM % 3, "<tool_call>not python", {"family": "b"}),
        "task_zenodo_42_c": ("x = 1\n", EVALUATOR, None),
    }
    with zipfile.ZipFile(path, "w") as archive:
        for task_id, (program, evaluator, computation) in tasks.items():
            base = f"export/{task_id}/"
            archive.writestr(base + "gold_program.py", program)
            archive.writestr(base + "eval_script.py", evaluator)
            archive.writestr(base + "task_instruction.txt", f"SYNTHETIC task {task_id}")
            archive.writestr(base + "benchmark/datasets/input.csv", f"v\n{task_id}\n")
            if computation is not None:
                archive.writestr(base + "computation.json", json.dumps(computation))
    return path


def test_source_groups_and_records():
    assert audit.source_group("task_noaa_ocean_tile_24_170_ocean_seasons") == "noaa_ocean"
    assert audit.source_group("task_zenodo_8276087_cell178_voltage") == "zenodo_8276087"
    assert audit.source_group("task_zenodo_11264_v2_mlst") == "zenodo_other"
    assert audit.source_record("task_zenodo_11264_v2_mlst") == "zenodo:11264"
    assert audit.source_record("task_noaa_air_tile_00_000_x") == "noaa_air"


def test_unparseable_evaluator_is_counted_not_fatal():
    assert audit.skeleton_or_unparseable("Let me check the files first.") == "UNPARSEABLE"
    assert audit.skeleton_or_unparseable(EVALUATOR) != "UNPARSEABLE"


def test_load_creation_units(tmp_path):
    rows = audit.load_creation(_synthetic_zip(tmp_path / "export.zip"))
    assert len(rows) == 4
    counts = audit.unit_counts(rows)
    # Three programs differ only in a literal: distinct bytes, one skeleton.
    assert counts["program_bytes"] == 4
    assert counts["program_skeleton"] == 2
    assert counts["analysis"] == 3  # "a", "b" and one unlabelled task
    assert sum(r["evaluator_skeleton"] == "UNPARSEABLE" for r in rows) == 1


def test_audit_reports_overlap_and_expected_counts(tmp_path):
    rows = audit.load_creation(_synthetic_zip(tmp_path / "export.zip"))
    union = [dict(rows[0]), {**rows[3], "program_skeleton": "other"}]
    result = audit.audit(rows, union)
    assert result["creation"]["unparseable_evaluators"] == 1
    assert result["overlap_distinct_units"]["instruction_hash"] == 2
    assert result["overlap_distinct_units"]["program_skeleton"] == 1
    assert result["creation"]["noaa_labelled_analyses"] == 1


def test_evaluator_sample_is_stratified_and_deterministic():
    ids = [f"task_noaa_air_tile_00_{i:03d}_a" for i in range(30)]
    ids += [f"task_zenodo_99_{i}_b" for i in range(5)]
    first = evaluators.sample(ids, 3, 20261216)
    assert first == evaluators.sample(list(reversed(ids)), 3, 20261216)
    assert sum(t.startswith("task_noaa_air") for t in first) == 3
    assert sum(t.startswith("task_zenodo_99") for t in first) == 3


def test_real_task_example_passes_and_keeps_reference_private(tmp_path):
    from examples import real_task

    assert real_task.main(["--output", str(tmp_path)]) == 0
    receipt = json.loads(next(tmp_path.glob("*/receipt.json")).read_text())
    assert receipt["passed"] is True
    assert receipt["solver_view"] == [
        "benchmark/datasets/diblock_fold_scores.csv",
        "task_instruction.txt",
    ]
    assert receipt["controls"]["display_precision"]["valid"] is False
    assert all(c["agrees"] for c in receipt["notebook_comparison"].values())


def test_real_task_rejects_a_wrong_prediction(tmp_path):
    from examples import real_task

    pred = tmp_path / "pred"
    pred.mkdir()
    (pred / real_task.OUTPUT_NAME).write_text('[{"key": ["fold_0"], "values": [0.5, 0.5]}]')
    assert real_task.main(["--output", str(tmp_path / "out"), "--prediction", str(pred)]) == 0
    receipt = json.loads(next((tmp_path / "out").glob("*/receipt.json")).read_text())
    assert receipt["prediction_verdict"] is False


def _state(task_id: str, categories: list[str], tokens: int = 1000) -> dict:
    return {
        "task_id": task_id,
        "status": "SOLVED"
        if categories and categories[-1] == "SOLVED"
        else ("SOLVE_FAILED" if categories else "PREPARED"),
        "attempts": [
            {
                "category": c,
                "solve_call": {
                    "model": None,
                    "reasoning": "medium",
                    "exit_code": 0,
                    "tokens_used": tokens,
                    "elapsed_seconds": 10.0,
                },
                "verification": {"oracle_check": {"reason": "" if c == "SOLVED" else "wrong"}},
            }
            for c in categories
        ],
        "isolation_probe": {"isolation_verified": True},
    }


def test_solver_summary_counts_synthetic_records(tmp_path):
    import paper_solver_summary as solver

    records = {
        "solver_stageH_b1/task_zenodo_1_a": _state("task_zenodo_1_a", ["SOLVED"]),
        "solver_stageH_b1/task_zenodo_1_b": _state("task_zenodo_1_b", ["WRONG_ANSWER", "SOLVED"]),
        "solver_stageH_b1/task_zenodo_2_a": _state(
            "task_zenodo_2_a", ["WRONG_ANSWER", "WRONG_ANSWER"]
        ),
        # duplicate PREPARED record of an attempted task: ignored
        "solver_stageH_b0/task_zenodo_1_a": _state("task_zenodo_1_a", []),
        # never attempted: NOT_RUN
        "solver_stageH_b2/task_zenodo_3_a": _state("task_zenodo_3_a", []),
        # pytest fixture (50 tokens): dropped
        "solver_stageH_b3/task_zenodo_9_a": _state("task_zenodo_9_a", ["SOLVED"], tokens=50),
    }
    for rel, state in records.items():
        (tmp_path / rel).mkdir(parents=True)
        (tmp_path / rel / "solver-state.json").write_text(json.dumps(state))
    states, dropped = solver.load_states(tmp_path)
    assert dropped == {"fixture_records": 1, "prepared_duplicates_ignored": 1}
    summary = solver.summarize(states, {"task_zenodo_1_a": "FINAL_ACCEPTED"})
    assert summary["attempted_tasks"] == 3
    assert summary["not_run_tasks"] == 1
    assert summary["solved_first_attempt"] == 1
    assert summary["solved_any_attempt"] == 2
    assert summary["notebooks"] == 2
    assert summary["macro_rate"] == 0.25  # notebook 1: 1/2, notebook 2: 0/1
    assert [f["task_id"] for f in summary["failures"]] == ["task_zenodo_2_a"]
