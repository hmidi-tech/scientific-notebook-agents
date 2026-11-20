import json

from scientific_notebook_agents.cli import main
from scientific_notebook_agents.demo import run_demo


def test_demo_deterministic_and_synthetic():
    report = run_demo()
    assert report == run_demo()
    assert report["evidence_type"] == "SYNTHETIC"
    assert report["smoke_passed"]
    assert report["prediction"] == {"mean": 5.0, "n": 4}
    assert report["external_model_calls"] == 0 and report["input_tokens"] is None
    assert report["scientific_experiment_status"] == "NOT_RUN"
    assert all(
        case["accepted"] == case["expected_acceptable"]
        for case in report["verifier_fixture_matrix"]
    )


def test_cli_output_and_error(tmp_path, capsys):
    output = tmp_path / "demo.json"
    assert main(["demo", "--output", str(output)]) == 0
    assert json.loads(output.read_text())["smoke_passed"]
    assert main(["inspect-db", str(tmp_path / "missing.sqlite")]) == 2
    assert "FileNotFoundError" in capsys.readouterr().err


def test_cli_fixture_and_funnel(tmp_path, capsys):
    path = tmp_path / "tiny.sqlite"
    assert main(["fixture-db", str(path)]) == 0
    assert main(["inspect-db", str(path)]) == 0
    assert "fixture_attempts" in capsys.readouterr().out


def test_cli_rank_notebooks_requires_explicit_list(tmp_path, capsys):
    candidates = tmp_path / "candidates.json"
    candidates.write_text(
        json.dumps(
            [
                {
                    "notebook_id": "18",
                    "repository": "draeger-lab/pymCADRE",
                    "source_revision": "a" * 40,
                    "notebook_license": "gpl-3.0",
                    "data_license": None,
                    "source_available": True,
                    "data_available": False,
                    "environment_reconstructable": False,
                    "scientific_output_clear": False,
                    "computational_feasible": False,
                    "historical_status": "CLEAN",
                }
            ]
        )
    )
    assert main(["rank-notebooks", str(candidates)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result[0]["notebook_id"] == "18"
    assert result[0]["status"] == "REVIEW_REQUIRED"
