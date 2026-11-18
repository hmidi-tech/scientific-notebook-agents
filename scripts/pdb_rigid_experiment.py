#!/usr/bin/env python3
"""Run deterministic SYNTHETIC checks for the task_95 PDB transform oracle."""

import argparse
import hashlib
import json
import math
import platform
import sys
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from scientific_notebook_agents.evaluation.pdb_rigid import (  # noqa: E402
    COORDINATE_ONLY_POLICY,
    GEOMETRY_AWARE_POLICY,
    verify_transformation,
)
from scientific_notebook_agents.safety import project_output  # noqa: E402
from scripts.pdb_rigid_fixtures import (  # noqa: E402
    POLICIES,
    control_cases,
    rotation_matrix,
    serialize_transformed,
    synthetic_pdb,
)

DEFAULT_OUTPUT = Path("reports/pilot-task95-oracle-synthetic-20261118-v3.json")
SENSITIVITY_TOLERANCES = (0.0001, 0.001, 0.01, 0.1)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _control_outcomes() -> tuple[list[dict[str, object]], dict[str, object]]:
    outcomes: list[dict[str, object]] = []
    for case in control_cases():
        for policy in POLICIES:
            result = verify_transformation(
                case["original_pdb"],
                case["matrix"],
                case["predicted_pdb"],
                policy,
            )
            expected = case["expected_by_policy"][policy.name]
            outcomes.append(
                {
                    "control_id": case["id"],
                    "category": case["category"],
                    "evidence_label": case.get("evidence_label", "SYNTHETIC_PREDECLARED_CONTROL"),
                    "policy": policy.name,
                    "expected_verdict": expected,
                    "observed_verdict": result.passed,
                    "expected_matches_observed": result.passed is expected,
                    "rationale": case["rationale"],
                    "matrix_sha256": _sha256(
                        json.dumps(case["matrix"], separators=(",", ":")).encode()
                    ),
                    "source_fixture_sha256": _sha256(case["original_pdb"].encode("utf-8")),
                    "prediction_fixture_sha256": (
                        _sha256(case["predicted_pdb"].encode("utf-8"))
                        if case["predicted_pdb"] is not None
                        else None
                    ),
                    "artifact_paths": case.get(
                        "artifact_paths", ["pred_results/SavePDBtran_pred.pdb"]
                    ),
                    "metrics": result.as_dict(),
                }
            )

    summaries = {}
    for policy in POLICIES:
        selected = [item for item in outcomes if item["policy"] == policy.name]
        false_accepts = sum(
            item["observed_verdict"] and not item["expected_verdict"] for item in selected
        )
        false_rejects = sum(
            not item["observed_verdict"] and item["expected_verdict"] for item in selected
        )
        summaries[policy.name] = {
            "control_count": len(selected),
            "expected_accepts": sum(item["expected_verdict"] for item in selected),
            "expected_rejects": sum(not item["expected_verdict"] for item in selected),
            "verdict_matches": sum(item["expected_matches_observed"] for item in selected),
            "false_accepts_within_authored_synthetic_controls": false_accepts,
            "false_rejects_within_authored_synthetic_controls": false_rejects,
        }
    return outcomes, summaries


def _tolerance_sensitivity() -> list[dict[str, object]]:
    source = synthetic_pdb()
    matrix = rotation_matrix()
    predicted = serialize_transformed(source, matrix, precision=3)
    measurements = []
    for tolerance in SENSITIVITY_TOLERANCES:
        policy = replace(
            COORDINATE_ONLY_POLICY,
            name=f"tolerance_sensitivity_{tolerance:g}A",
            rmsd_tolerance=tolerance,
        )
        result = verify_transformation(source, matrix, predicted, policy)
        measurements.append(
            {
                "rmsd_tolerance_angstrom": tolerance,
                "verdict": result.passed,
                "rmsd_angstrom": result.rmsd,
                "max_atom_error_angstrom": result.max_atom_error,
            }
        )
    return measurements


def build_receipt() -> dict[str, object]:
    outcomes, summaries = _control_outcomes()
    source = synthetic_pdb()
    matrix = rotation_matrix()
    rounded = serialize_transformed(source, matrix, precision=3)
    rounded_result = verify_transformation(source, matrix, rounded, GEOMETRY_AWARE_POLICY)
    quantization_bound = math.sqrt(3) * 0.0005
    source_paths = (
        Path("src/scientific_notebook_agents/evaluation/pdb_rigid.py"),
        Path("scripts/pdb_rigid_fixtures.py"),
        Path("scripts/pdb_rigid_experiment.py"),
        Path("tests/test_pdb_rigid.py"),
    )
    verdicts_match = all(item["expected_matches_observed"] for item in outcomes)

    return {
        "receipt_version": 3,
        "evidence_type": "SYNTHETIC_PDB_RIGID_ORACLE_EXPERIMENT",
        "supersedes_receipt": "reports/pilot-task95-oracle-synthetic-20261118-v2.json",
        "created_utc": datetime.now(UTC).isoformat(),
        "python_version": platform.python_version(),
        "command": (
            "conda run -n ml26 python scripts/pdb_rigid_experiment.py "
            f"--output {DEFAULT_OUTPUT.as_posix()}"
        ),
        "scope": {
            "dataset_label": "SYNTHETIC",
            "real_d3_execution": "NOT_RUN",
            "upstream_evaluator_execution": "NOT_RUN",
            "notebook_execution": "NOT_RUN",
            "agent_or_model_execution": "NOT_RUN",
            "real_task_readiness_change": "NONE",
        },
        "source_hashes_sha256": {
            path.as_posix(): _sha256((ROOT / path).read_bytes()) for path in source_paths
        },
        "policy_definitions": [asdict(policy) for policy in POLICIES],
        "control_matrix": {
            "predeclared_control_count": len(control_cases()),
            "policy_control_outcome_count": len(outcomes),
            "verdicts_match_predeclared_expectations": verdicts_match,
            "policy_summaries": summaries,
            "outcomes": outcomes,
        },
        "three_decimal_rounding": {
            "rounding_precision_decimal_places": 3,
            "coordinate_quantization_bound_angstrom": quantization_bound,
            "observed_rmsd_angstrom": rounded_result.rmsd,
            "observed_max_atom_error_angstrom": rounded_result.max_atom_error,
            "bound_holds_for_this_synthetic_fixture": (
                rounded_result.rmsd is not None
                and rounded_result.max_atom_error is not None
                and rounded_result.rmsd <= quantization_bound + 1e-12
                and rounded_result.max_atom_error <= quantization_bound + 1e-12
            ),
        },
        "rmsd_tolerance_sensitivity": {
            "basis": "Same correct synthetic output rounded to three decimal places.",
            "measurements": _tolerance_sensitivity(),
        },
        "interpretation_limits": [
            "This is deterministic synthetic oracle evidence, not a real task or evaluator run.",
            "The named tolerances are experimental policies, not approved task requirements.",
            "False-accept/reject counts apply only to the authored synthetic control set.",
            (
                "Identity and record-preservation cases are static hypotheses about possible "
                "native false acceptance."
            ),
            (
                "No D3 image inputs, data rights, image evaluator, or scientific assessor were "
                "validated."
            ),
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = project_output(args.output)
    if output.exists():
        raise FileExistsError("Refusing to overwrite an existing synthetic experiment receipt")
    receipt = build_receipt()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(
        f"Recorded {receipt['control_matrix']['policy_control_outcome_count']} "
        f"SYNTHETIC policy/control outcomes in {output}"
    )
    return 0 if receipt["control_matrix"]["verdicts_match_predeclared_expectations"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
