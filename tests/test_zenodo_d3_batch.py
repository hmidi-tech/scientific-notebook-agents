"""Contract and numerical checks for the curator-only Zenodo batch."""

import copy
import json
from fractions import Fraction

import pytest

from scripts import zenodo_d3_batch as batch

SOLAR = "task_zenodo_18879"


def test_solar_matches_omar_oracle_and_archived_output():
    config, source = batch.checked_candidate(SOLAR)
    oracle = batch.expected_rows(SOLAR, source)
    historical = json.loads((batch.RECOVERY / "repairs.json").read_bytes())["cases"][0]
    assert config["output"] == "solar_daily.json"
    assert historical["id"] == 18879
    assert len(oracle) == 21
    assert sum(len(row["values"]) for row in oracle) == 42
    assert config["expected_rows"] == len(oracle)
    assert (batch.RECOVERY / "solar.py").read_bytes() in (source / "gold_program.py").read_bytes()


def test_solar_controls_reject_wrong_nonfinite_and_missing_values():
    _, source = batch.checked_candidate(SOLAR)
    oracle = batch.expected_rows(SOLAR, source)
    assert batch.verify_rows(SOLAR, oracle, oracle)["passed"]
    for value in (oracle[0]["values"][0] + 0.01, float("nan"), True):
        wrong = copy.deepcopy(oracle)
        wrong[0]["values"][0] = value
        assert batch.verify_rows(SOLAR, wrong, oracle)["passed"] is False
    assert batch.verify_rows(SOLAR, oracle[:-1], oracle)["passed"] is False
    wrong = copy.deepcopy(oracle)
    wrong[0]["key"] = ["SYNTHETIC", "2016-01-01"]
    assert batch.verify_rows(SOLAR, wrong, oracle)["passed"] is False


def test_docker_only_mounts_reviewed_inputs_and_uses_ephemeral_output(tmp_path):
    command = batch.docker_command(tmp_path, "solar_daily.json")
    assert "--network=none" in command
    assert "--pull=never" in command
    assert "--read-only" in command
    assert command.count("--mount") == 1
    assert command[command.index("--mount") + 1] == f"type=bind,src={tmp_path},dst=/task,readonly"
    assert command[command.index("--tmpfs") + 1].startswith("/task/pred_results:")
    assert batch.IMAGE in command


def test_strict_output_parser_rejects_duplicate_keys():
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        batch.parse_json(b'[{"key":[],"key":[],"values":[]}]')


def test_stage2_layout_keeps_evidence_at_both_upstream_paths(tmp_path):
    config, source = batch.checked_candidate(SOLAR)
    matched = tmp_path / "matched_tasks"
    batch.copy_candidate(config, source, matched)
    pred = b"SYNTHETIC test payload"
    task = batch.stage2_handoff(config, matched / SOLAR, tmp_path, pred)
    locations = ["pred_results", "benchmark/eval_programs/gold_results"]
    for directory in locations:
        assert (task / directory / config["output"]).read_bytes() == pred
    assert (task / "solar_preview.txt").is_file()
    assert (task / "dataset_folder_tree.txt").is_file()
    assert not (matched / SOLAR / "pred_results").exists()
    with pytest.raises(FileExistsError):
        batch.stage2_handoff(config, matched / SOLAR, tmp_path, pred)


def test_polymer_ties_and_average_precision_have_distinct_hand_checks():
    from experiments.zenodo_d3_batch.oracles import ranked_metrics

    # SYNTHETIC: a positive and a negative tie at the top score.
    labels = [1, 0, 1, 0]
    scores = [Fraction(value) for value in ("0.9", "0.9", "0.8", "0.1")]
    assert ranked_metrics(labels, scores) == (Fraction(5, 8), Fraction(7, 12))


def test_review_shortlist_has_no_recovery_or_historical_pilot_ids():
    from scripts.acquire_zenodo_d3_sources import shortlist

    assert [row["id"] for row in shortlist()] == [9251, 4083, 74, 22508]


@pytest.mark.parametrize("backend", ["codex_cli", "claude_cli"])
def test_catalog_candidate_through_pinned_driver_with_synthetic_cli(tmp_path, backend):
    import io
    import os
    import subprocess
    import sys
    import tarfile
    from pathlib import Path

    configured = os.environ.get("SNA_ZENODO_PINNED_UPSTREAM")
    if not configured:
        pytest.skip("Set SNA_ZENODO_PINNED_UPSTREAM to the local pinned D3-Gym Git checkout")
    upstream = Path(configured).resolve(strict=True)
    no_fetch = {**os.environ, "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"}
    snapshot = subprocess.check_output(
        ["git", "-C", str(upstream), "archive", batch.D3_PIN, "workflow"], env=no_fetch, timeout=10
    )
    workflow = tmp_path / "workflow"
    with tarfile.open(fileobj=io.BytesIO(snapshot)) as archive:
        archive.extractall(tmp_path, filter="data")
    if backend == "codex_cli":
        workflow_patch = (batch.ROOT / "patches/d3_gym/codex_cli_workflow.patch").read_bytes()
    else:
        workflow_patch = subprocess.check_output(
            [
                "git",
                "show",
                "origin/feature/d3-gym-open-models:patches/d3_gym/open_model_workflow.patch",
            ],
            cwd=batch.ROOT,
            env=no_fetch,
            timeout=10,
        )
    subprocess.run(
        ["git", "apply", "-"],
        input=workflow_patch,
        cwd=tmp_path,
        env={**no_fetch, "GIT_CEILING_DIRECTORIES": str(tmp_path.parent)},
        check=True,
        timeout=10,
    )
    binary_dir = tmp_path / "bin"
    binary_dir.mkdir()
    cli = binary_dir / {"codex_cli": "codex", "claude_cli": "claude"}[backend]
    cli.write_text(
        f"#!{sys.executable}\n"
        + """import json, os, sys
from pathlib import Path
prompt = sys.stdin.read()
args = sys.argv[1:]
if "#### dummy_data:" in prompt:
    role = "filter"
    assert Path("gold_program.py").is_file()
    assert Path("benchmark/datasets/diblock_fold_scores.csv").is_file()
    response = (
        "#### dummy_data: 0\\n#### has_mock: 0\\n#### valid: 1\\n"
        "#### response: SYNTHETIC mock acceptance"
    )
elif "Return your evaluation as JSON only" in prompt:
    role = "judge"
    response = json.dumps({"valid": True, "reason": "SYNTHETIC mock judge", "confidence": 1})
elif "scientific data analysis and evaluation methodology" in prompt:
    role = "planner"
    response = "SYNTHETIC mock plan"
else:
    role = "coder"
    response = "def eval():\\n    return True, 'SYNTHETIC mock code'\\n"
if role != "filter":
    expected = Path(os.environ["SYNTHETIC_EXPECTED"]).read_text().strip()
    assert expected in prompt
with Path(os.environ["SYNTHETIC_CALLS"]).open("a") as stream:
    stream.write(role + "\\n")
if "--output-last-message" in args:
    Path(args[args.index("--output-last-message") + 1]).write_text(response)
elif "json" in args:
    print(json.dumps({"result": response}))
else:
    print(response)
""",
        encoding="utf-8",
    )
    cli.chmod(0o700)

    task_id = "task_zenodo_4083"
    config, source = batch.checked_candidate(task_id)
    matched = tmp_path / "matched_tasks"
    batch.copy_candidate(config, source, matched)
    calls = tmp_path / "SYNTHETIC_calls.txt"
    expected = tmp_path / "SYNTHETIC_handoff.json"
    rows = batch.expected_rows(task_id, source)
    expected.write_text(json.dumps(rows), encoding="utf-8")
    output = tmp_path / "creation"
    driver = workflow / "run_d3_creation_workflow.py"
    env = {
        "PATH": os.pathsep.join((str(binary_dir), os.defpath)),
        "HOME": str(tmp_path),
        "SYNTHETIC_CALLS": str(calls),
        "SYNTHETIC_EXPECTED": str(expected),
    }

    def driver_stage(stage, source_dir, *options, stop=None):
        completed = subprocess.run(
            [
                sys.executable,
                str(driver),
                "--start-from",
                str(stage),
                "--stop-at",
                str(stop or stage),
                "--input-dir",
                str(source_dir),
                "--output-dir",
                str(output),
                *options,
            ],
            cwd=workflow,
            env=env,
            text=True,
            capture_output=True,
            timeout=30,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr

    filter_flags = ("--filter-model", "SYNTHETIC") if backend == "claude_cli" else ()
    driver_stage(1, matched, "--filter-backend", backend, "--filter-workers", "1", *filter_flags)
    filtered = output / "step1_filtered" / task_id
    assert filtered.is_dir()
    assert len(batch.verify_filtered(config, filtered.parent)) == 64
    handoff = batch.stage2_handoff(config, filtered, tmp_path, expected.read_bytes())
    engine = "claude_cli:SYNTHETIC" if backend == "claude_cli" else "codex_cli"
    driver_stage(
        3,
        handoff.parent,
        "--judge-engine",
        engine,
        "--eval-engine",
        engine,
        "--judge-workers",
        "1",
        "--eval-workers",
        "1",
        stop=4,
    )
    assert calls.read_text().splitlines() == ["filter", "judge", "planner", "coder"]
    script = output / "step4_final" / task_id / "eval_script.py"
    assert "SYNTHETIC mock code" in script.read_text()


def test_filtered_copy_rejects_contradictory_verdict_and_changed_input(tmp_path):
    config, source = batch.checked_candidate(SOLAR)
    task = batch.copy_candidate(config, source, tmp_path)
    (tmp_path / "logs").mkdir()
    summary = tmp_path / "logs/filter_results_SYNTHETIC.json"
    verdict = {"dummy_data": 1, "has_mock": 0, "valid": 1, "response": "SYNTHETIC"}
    row = {"task": SOLAR, "valid": True, "error": None, "filter_result": verdict}
    summary.write_text(json.dumps({"results": [row]}))
    with pytest.raises(ValueError, match="consistent acceptance"):
        batch.verify_filtered(config, tmp_path)
    verdict["dummy_data"] = 0
    summary.write_text(json.dumps({"results": [row]}))
    (task / "task_instruction.txt").write_text("SYNTHETIC modified instruction")
    with pytest.raises(ValueError, match="differs from manifest"):
        batch.verify_filtered(config, tmp_path)


def test_synthetic_evaluator_controls_probe_both_sides_of_the_agreed_tolerance():
    from scripts.validate_zenodo_d3_batch_evaluator import controls

    task_id = "task_zenodo_4083"
    config, source = batch.checked_candidate(task_id)
    oracle = batch.expected_rows(task_id, source)
    for name, pred, expected in controls(config, oracle, oracle):
        if name in (
            "positive_independent",
            "SYNTHETIC_within_tolerance",
            "SYNTHETIC_outside_tolerance",
            "SYNTHETIC_altered_value",
            "SYNTHETIC_wrong_order",
        ):
            assert batch.verify_rows(task_id, batch.parse_json(pred), oracle)["passed"] is expected


def test_delivered_manifests_bind_all_candidates_to_two_reference_measurements():
    manifest = batch.BATCH / "candidates.json"
    readiness = batch.parse_json((batch.BATCH / "readiness.json").read_bytes())
    assert readiness["candidate_count"] == len(batch.candidates()) == 3
    assert readiness["catalog_candidate_count"] == 2
    for task_id, state in readiness["candidates"].items():
        config, _ = batch.checked_candidate(task_id)
        receipt = batch.parse_json((batch.BATCH / state["isolated_reference_receipt"]).read_bytes())
        assert receipt["task_id"] == task_id
        assert receipt["manifest_sha256"] == batch.sha(manifest.read_bytes())
        assert receipt["status"] == "REFERENCE_VALIDATED"
        assert len(receipt["runs"]) == 2
        assert len({run["output_sha256"] for run in receipt["runs"]}) == 1
        assert all(
            run["check"]["passed"] and run["check"]["compared_values"] == config["expected_values"]
            for run in receipt["runs"]
        )
        assert receipt["negative_control"]["passed"] is False
