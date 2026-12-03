import math
import tracemalloc
from dataclasses import replace

import pytest

from scientific_notebook_agents.evaluation.pdb_rigid import (
    COORDINATE_ONLY_POLICY,
    GEOMETRY_AWARE_POLICY,
    RECORD_PRESERVING_POLICY,
    FailureCode,
    _max_pairwise_distance_error,
    parse_pdb,
    verify_transformation,
)
from scripts.pdb_rigid_fixtures import (
    IDENTITY_MATRIX,
    POLICIES,
    control_cases,
    exact_grid_matrix,
    rotation_matrix,
    serialize_transformed,
    shift_first_atom_x,
    synthetic_pdb,
)


def test_pairwise_scan_has_bounded_auxiliary_memory():
    # SYNTHETIC: translation preserves distances for 400 deterministic points.
    # A retained list of all 79,800 pairwise errors exceeds this memory budget.
    source = tuple((float(i), 0.0, 0.0) for i in range(400))
    prediction = tuple((x + 1, y - 2, z + 3) for x, y, z in source)
    tracemalloc.start()
    try:
        assert _max_pairwise_distance_error(source, prediction) == 0
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 200_000


def test_fixed_column_parser_reads_atoms_and_keeps_noncoordinate_lines():
    document = parse_pdb(synthetic_pdb())
    assert len(document.atoms) == 4
    assert document.atoms[0].coordinates == (1.234, 2.345, 3.456)
    assert document.atoms[0].identity[1].strip() == "1"
    assert document.lines[0].startswith("HEADER")
    assert document.lines[1].startswith("REMARK")


@pytest.mark.parametrize(
    "pdb,code",
    [
        ("HEADER ONLY\nEND\n", FailureCode.INVALID_SOURCE_PDB),
        (None, FailureCode.INVALID_SOURCE_PDB),
        (synthetic_pdb().replace("ATOM  ", "ATOMX ", 1), FailureCode.INVALID_SOURCE_PDB),
    ],
)
def test_invalid_source_pdb_is_structured(pdb, code):
    result = verify_transformation(
        pdb, exact_grid_matrix(), synthetic_pdb(), RECORD_PRESERVING_POLICY
    )
    assert not result.passed
    assert result.failure_codes == (code,)


def test_invalid_prediction_and_nonfinite_coordinates_are_distinguished():
    source = synthetic_pdb()
    malformed = source.replace("   1.234", "NOTNUM  ", 1)
    result = verify_transformation(source, exact_grid_matrix(), malformed, COORDINATE_ONLY_POLICY)
    assert result.failure_codes == (FailureCode.INVALID_PREDICTION_PDB,)

    nonfinite = source.replace("   1.234", "     nan", 1)
    result = verify_transformation(source, exact_grid_matrix(), nonfinite, COORDINATE_ONLY_POLICY)
    assert result.failure_codes == (FailureCode.NONFINITE_COORDINATES,)


def test_pairwise_arithmetic_overflow_is_structured_and_policy_aware():
    lines = synthetic_pdb().splitlines()
    atom_lines = [index for index, line in enumerate(lines) if line.startswith("ATOM  ")]
    for index, x_field in zip(atom_lines[:2], ("  1e+308", "-1e+308 "), strict=True):
        line = lines[index]
        lines[index] = line[:30] + x_field + line[38:]
    source = "\n".join(lines) + "\n"

    coordinate_only = verify_transformation(source, IDENTITY_MATRIX, source, COORDINATE_ONLY_POLICY)
    geometry = verify_transformation(source, IDENTITY_MATRIX, source, GEOMETRY_AWARE_POLICY)
    assert coordinate_only.passed
    assert coordinate_only.max_pairwise_distance_error is None
    assert not geometry.passed
    assert geometry.failure_codes == (FailureCode.NONFINITE_COORDINATES,)


@pytest.mark.parametrize(
    "matrix",
    [
        ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
        ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, math.nan, 0), (0, 0, 0, 1)),
        ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 1, 1)),
        ((True, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)),
    ],
)
def test_invalid_matrices_are_rejected(matrix):
    result = verify_transformation(synthetic_pdb(), matrix, synthetic_pdb(), COORDINATE_ONLY_POLICY)
    assert result.failure_codes == (FailureCode.INVALID_INPUT_MATRIX,)


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"rmsd_tolerance": math.nan},
        {"rmsd_tolerance": 10**1000},
    ],
)
def test_policy_requires_named_finite_tolerances(changes):
    with pytest.raises(ValueError):
        replace(COORDINATE_ONLY_POLICY, **changes)


def test_proper_rigid_transform_and_identity_edge_case_pass():
    source = synthetic_pdb()
    for matrix, predicted in (
        (exact_grid_matrix(), serialize_transformed(source, exact_grid_matrix())),
        (IDENTITY_MATRIX, source),
    ):
        result = verify_transformation(source, matrix, predicted, RECORD_PRESERVING_POLICY)
        assert result.passed
        assert result.proper_rigid_matrix
        assert result.atom_identity_preserved
        assert result.noncoordinate_records_preserved


def test_coordinate_only_accepts_reflection_but_rigid_policy_rejects_it():
    source = synthetic_pdb()
    reflection = (
        (-1.0, 0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    )
    predicted = serialize_transformed(source, reflection)
    coordinate = verify_transformation(source, reflection, predicted, COORDINATE_ONLY_POLICY)
    geometry = verify_transformation(source, reflection, predicted, GEOMETRY_AWARE_POLICY)
    assert coordinate.passed
    assert coordinate.max_pairwise_distance_error == pytest.approx(0.0, abs=1e-12)
    assert not geometry.passed
    assert FailureCode.GEOMETRY_INVARIANT_FAILURE in geometry.failure_codes


def test_record_policy_detects_identity_and_noncoordinate_mutation():
    case_by_id = {case["id"]: case for case in control_cases()}
    for control_id in (
        "atom_serial_changed_coordinates_correct",
        "remark_changed_coordinates_correct",
    ):
        case = case_by_id[control_id]
        results = {
            policy.name: verify_transformation(
                case["original_pdb"], case["matrix"], case["predicted_pdb"], policy
            )
            for policy in POLICIES
        }
        assert results[COORDINATE_ONLY_POLICY.name].passed
        assert results[GEOMETRY_AWARE_POLICY.name].passed
        assert not results[RECORD_PRESERVING_POLICY.name].passed
    identity_result = results[RECORD_PRESERVING_POLICY.name]
    assert FailureCode.RECORD_PRESERVATION_FAILURE in identity_result.failure_codes


def test_wrong_translation_preserves_distances_but_fails_transform():
    case = next(
        case for case in control_cases() if case["id"] == "wrong_translation_preserves_distances"
    )
    result = verify_transformation(
        case["original_pdb"], case["matrix"], case["predicted_pdb"], GEOMETRY_AWARE_POLICY
    )
    assert not result.passed
    assert result.max_pairwise_distance_error is not None
    assert result.max_pairwise_distance_error <= GEOMETRY_AWARE_POLICY.pairwise_tolerance
    assert FailureCode.TRANSFORMATION_MISMATCH in result.failure_codes


def test_three_decimal_quantization_bound_and_tolerance_sensitivity():
    source = synthetic_pdb()
    matrix = rotation_matrix()
    predicted = serialize_transformed(source, matrix, precision=3)
    result = verify_transformation(source, matrix, predicted, GEOMETRY_AWARE_POLICY)
    bound = math.sqrt(3) * 0.0005
    assert result.rmsd <= bound + 1e-12
    assert result.max_atom_error <= bound + 1e-12
    assert result.passed

    outcomes = []
    for tolerance in (0.0001, 0.001, 0.01, 0.1):
        policy = replace(
            COORDINATE_ONLY_POLICY, name=f"sensitivity_{tolerance}", rmsd_tolerance=tolerance
        )
        outcomes.append(verify_transformation(source, matrix, predicted, policy).passed)
    assert outcomes == [False, True, True, True]


def test_large_single_atom_error_is_hidden_by_upstream_sized_rmsd_only():
    source = synthetic_pdb()
    matrix = exact_grid_matrix()
    correct = serialize_transformed(source, matrix)
    displaced = shift_first_atom_x(correct, 0.12)
    coordinate = verify_transformation(source, matrix, displaced, COORDINATE_ONLY_POLICY)
    geometry = verify_transformation(source, matrix, displaced, GEOMETRY_AWARE_POLICY)
    assert coordinate.passed
    assert coordinate.rmsd == pytest.approx(0.06)
    assert coordinate.max_atom_error == pytest.approx(0.12)
    assert not geometry.passed
    assert FailureCode.NUMERICAL_TOLERANCE_FAILURE in geometry.failure_codes


def test_control_matrix_matches_predeclared_expectations():
    for case in control_cases():
        for policy in POLICIES:
            result = verify_transformation(
                case["original_pdb"], case["matrix"], case["predicted_pdb"], policy
            )
            assert result.passed is case["expected_by_policy"][policy.name], (
                case["id"],
                policy.name,
                result.as_dict(),
            )


def test_missing_expected_output_is_not_success():
    result = verify_transformation(
        synthetic_pdb(), exact_grid_matrix(), None, RECORD_PRESERVING_POLICY
    )
    assert result.failure_codes == (FailureCode.MISSING_OUTPUT,)
    assert not result.passed


def test_duplicate_atom_serial_is_rejected_by_record_policy():
    source = synthetic_pdb()
    lines = source.splitlines()
    atom_indices = [i for i, line in enumerate(lines) if line.startswith("ATOM  ")]
    line = lines[atom_indices[1]]
    lines[atom_indices[1]] = (
        line[:6]
        + line[6:11].replace(line[6:11].strip(), lines[atom_indices[0]][6:11].strip())
        + line[11:]
    )
    predicted = "\n".join(lines) + "\n"
    result = verify_transformation(source, IDENTITY_MATRIX, predicted, RECORD_PRESERVING_POLICY)
    assert not result.passed


def test_changed_element_field_is_record_preservation_failure():
    source = synthetic_pdb()
    changed = source.replace("C  ", "N  ", 1)
    result = verify_transformation(source, IDENTITY_MATRIX, changed, RECORD_PRESERVING_POLICY)
    assert not result.passed
    assert FailureCode.RECORD_PRESERVATION_FAILURE in result.failure_codes
