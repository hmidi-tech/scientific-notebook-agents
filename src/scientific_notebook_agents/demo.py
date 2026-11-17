"""Authored offline end-to-end smoke demonstration, never a research score."""

import hashlib
import json
import tempfile
from dataclasses import asdict
from pathlib import Path

from .agents.backends import DatasetMeanMockBackend, parse_analysis_response
from .corpus.fixtures import create_miniature_database
from .corpus.sqlite import execute_funnel, inspect_schema
from .d3.isolation import export_solver_inputs
from .evaluation.numeric import NumericPolicy, compare_numeric
from .evaluation.quality import verifier_metrics
from .notebooks.audit import audit_notebook
from .safety import PROJECT_ROOT, project_output


def verifier_fixture_matrix() -> list[dict]:
    """Labels are constructed by the authors, not human review of real science."""
    cases = [
        ("good", 5.0, True),
        ("near_good", 5.0 + 1e-10, True),
        ("wrong", 50.0, False),
        ("missing", None, False),
    ]
    return [
        {
            "case": name,
            "expected_acceptable": label,
            "accepted": value is not None and compare_numeric(value, 5.0).passed,
            "annotation_source": "AUTHORED_SYNTHETIC_EXPECTATION",
        }
        for name, value, label in cases
    ]


def run_demo() -> dict:
    fixture = PROJECT_ROOT / "tests/fixtures/d3/task_synthetic_mean"
    local = project_output(PROJECT_ROOT / ".local")
    local.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="synthetic-demo-", dir=local) as directory:
        work = Path(directory)
        public = work / "solver"
        hashes = export_solver_inputs(fixture / "manifest.json", public)
        response = DatasetMeanMockBackend().generate(
            (public / "task_instruction.txt").read_text(encoding="utf-8"), cwd=public
        )
        prediction = parse_analysis_response(response.text)
        # Independent evaluation after the mock output is produced. No real solver session.
        expected = json.loads((fixture / "private/expected.json").read_text(encoding="utf-8"))
        comparisons = {
            key: asdict(compare_numeric(prediction[key], expected[key])) for key in expected
        }
        db = work / "miniature.sqlite"
        create_miniature_database(db)
        funnel = execute_funnel(db, PROJECT_ROOT / "experiments/configs/miniature_funnel.json")
        schema = inspect_schema(db)
        notebook = audit_notebook(PROJECT_ROOT / "tests/fixtures/notebooks/dependencies.ipynb")
        matrix = verifier_fixture_matrix()
        return {
            "evidence_type": "SYNTHETIC",
            "experiment_kind": "OFFLINE_ENGINEERING_SMOKE",
            "scientific_experiment_status": "NOT_RUN",
            "external_model_calls": 0,
            "backend": response.backend,
            "model": response.model,
            "cost_usd": response.cost_usd,
            "input_tokens": response.input_tokens,
            "output_tokens": response.output_tokens,
            "public_input_hashes": hashes,
            "prediction": prediction,
            "comparisons": comparisons,
            "smoke_passed": all(c["passed"] for c in comparisons.values()),
            "fixture_funnel": funnel,
            "fixture_sqlite_tables": [o["name"] for o in schema["objects"] if o["type"] == "table"],
            "static_notebook_audit": notebook,
            "verifier_fixture_matrix": matrix,
            "synthetic_verifier_metrics": verifier_metrics(
                [case["expected_acceptable"] for case in matrix],
                [case["accepted"] for case in matrix],
            ),
            "fixture_config_sha256": hashlib.sha256(
                (PROJECT_ROOT / "experiments/configs/miniature_funnel.json").read_bytes()
            ).hexdigest(),
            "limitations": [
                "Handwritten mock, no model evaluated",
                "Authored miniature schema",
                "No real notebook executed",
                "OS read isolation not exercised",
            ],
            "numeric_policy": asdict(NumericPolicy()),
        }
