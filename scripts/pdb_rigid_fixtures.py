"""Deterministic SYNTHETIC PDB fixtures and predeclared adversarial controls."""

import math

from scientific_notebook_agents.evaluation.pdb_rigid import (
    COORDINATE_ONLY_POLICY,
    GEOMETRY_AWARE_POLICY,
    RECORD_PRESERVING_POLICY,
)

POLICIES = (
    COORDINATE_ONLY_POLICY,
    GEOMETRY_AWARE_POLICY,
    RECORD_PRESERVING_POLICY,
)
IDENTITY_MATRIX = (
    (1.0, 0.0, 0.0, 0.0),
    (0.0, 1.0, 0.0, 0.0),
    (0.0, 0.0, 1.0, 0.0),
    (0.0, 0.0, 0.0, 1.0),
)
SYNTHETIC_COORDINATES = (
    (1.234, 2.345, 3.456),
    (4.567, 2.111, 3.222),
    (1.765, 5.432, 3.987),
    (2.876, 3.210, 7.654),
)
SYNTHETIC_ATOMS = (("C1", "C"), ("O1", "O"), ("N1", "N"), ("S1", "S"))
ANGLE_RADIANS = math.pi / 7


def rotation_matrix(angle: float = ANGLE_RADIANS) -> tuple[tuple[float, ...], ...]:
    cosine, sine = math.cos(angle), math.sin(angle)
    return (
        (cosine, -sine, 0.0, 10.125),
        (sine, cosine, 0.0, -2.375),
        (0.0, 0.0, 1.0, 0.625),
        (0.0, 0.0, 0.0, 1.0),
    )


def exact_grid_matrix() -> tuple[tuple[float, ...], ...]:
    return (
        (0.0, -1.0, 0.0, 2.0),
        (1.0, 0.0, 0.0, -3.0),
        (0.0, 0.0, 1.0, 1.0),
        (0.0, 0.0, 0.0, 1.0),
    )


def synthetic_pdb() -> str:
    lines = ["HEADER    SYNTHETIC RIGID TRANSFORM", "REMARK 900 SYNTHETIC CONTROL ONLY"]
    for serial, (coordinates, (atom_name, element)) in enumerate(
        zip(SYNTHETIC_COORDINATES, SYNTHETIC_ATOMS, strict=True), start=1
    ):
        lines.append(atom_line(serial, atom_name, element, coordinates))
    lines.extend(("TER", "END"))
    return "\n".join(lines) + "\n"


def atom_line(
    serial: int, atom_name: str, element: str, coordinates: tuple[float, float, float]
) -> str:
    x, y, z = coordinates
    atom_field = f" {atom_name:<3.3s}"
    return (
        f"ATOM  {serial:5d} {atom_field} LIG A{1:4d}    "
        f"{x:8.3f}{y:8.3f}{z:8.3f}{1.0:6.2f}{20.0:6.2f}"
        f"          {element:>2s}  "
    )


def serialize_transformed(
    pdb: str, matrix: tuple[tuple[float, ...], ...], precision: int = 3
) -> str:
    lines = pdb.splitlines()
    atom_index = 0
    for index, line in enumerate(lines):
        if line[:6] not in {"ATOM  ", "HETATM"}:
            continue
        x, y, z = (float(line[start : start + 8]) for start in (30, 38, 46))
        transformed = (
            matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z + matrix[0][3],
            matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z + matrix[1][3],
            matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z + matrix[2][3],
        )
        coordinate_fields = "".join(f"{value:8.{precision}f}" for value in transformed)
        if len(coordinate_fields) != 24:
            raise ValueError("Synthetic transformed coordinate does not fit the PDB fields")
        lines[index] = line[:30] + coordinate_fields + line[54:]
        atom_index += 1
    if atom_index == 0:
        raise ValueError("Synthetic source has no atom records")
    return "\n".join(lines) + ("\n" if pdb.endswith(("\n", "\r")) else "")


def shift_first_atom_x(pdb: str, shift: float) -> str:
    lines = pdb.splitlines()
    for index, line in enumerate(lines):
        if line[:6] in {"ATOM  ", "HETATM"}:
            x = float(line[30:38]) + shift
            lines[index] = line[:30] + f"{x:8.3f}" + line[38:]
            return "\n".join(lines) + "\n"
    raise ValueError("Synthetic source has no atom records")


def change_first_atom_serial(pdb: str) -> str:
    lines = pdb.splitlines()
    for index, line in enumerate(lines):
        if line[:6] in {"ATOM  ", "HETATM"}:
            serial = int(line[6:11]) + 100
            lines[index] = line[:6] + f"{serial:5d}" + line[11:]
            return "\n".join(lines) + "\n"
    raise ValueError("Synthetic source has no atom records")


def control_cases() -> tuple[dict[str, object], ...]:
    source = synthetic_pdb()
    intended = rotation_matrix()
    correct = serialize_transformed(source, intended)
    policies = {
        COORDINATE_ONLY_POLICY.name: True,
        GEOMETRY_AWARE_POLICY.name: True,
        RECORD_PRESERVING_POLICY.name: True,
    }

    wrong_rotation = rotation_matrix(-ANGLE_RADIANS)
    wrong_translation = tuple(
        tuple(
            value + (0.25 if row == 0 and column == 3 else 0.0)
            for column, value in enumerate(values)
        )
        for row, values in enumerate(intended)
    )
    reflection = (
        (-1.0, 0.0, 0.0, 10.125),
        (0.0, 1.0, 0.0, -2.375),
        (0.0, 0.0, 1.0, 0.625),
        (0.0, 0.0, 0.0, 1.0),
    )
    scale = (
        (1.01, 0.0, 0.0, 10.125),
        (0.0, 1.0, 0.0, -2.375),
        (0.0, 0.0, 1.0, 0.625),
        (0.0, 0.0, 0.0, 1.0),
    )
    singular = (
        (1.0, 0.0, 0.0, 10.125),
        (0.0, 1.0, 0.0, -2.375),
        (0.0, 0.0, 0.0, 0.625),
        (0.0, 0.0, 0.0, 1.0),
    )
    all_reject = {name: False for name in policies}

    return (
        {
            "id": "positive_exact_grid_transform",
            "category": "positive",
            "rationale": "An exact 90-degree proper rotation and nonzero translation.",
            "original_pdb": source,
            "matrix": exact_grid_matrix(),
            "predicted_pdb": serialize_transformed(source, exact_grid_matrix()),
            "expected_by_policy": policies,
        },
        {
            "id": "positive_rounded_rotation",
            "category": "positive",
            "rationale": "Correct nontrivial transform serialized to three decimal places.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": correct,
            "expected_by_policy": policies,
        },
        {
            "id": "positive_identity_transform",
            "category": "positive",
            "rationale": "A genuine identity transform is valid; no-op is not inherently an error.",
            "original_pdb": source,
            "matrix": IDENTITY_MATRIX,
            "predicted_pdb": source,
            "expected_by_policy": policies,
        },
        {
            "id": "wrong_rotation_preserves_distances",
            "category": "negative_geometry",
            "rationale": (
                "A wrong proper rotation preserves pairwise distances "
                "but not prescribed coordinates."
            ),
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": serialize_transformed(source, wrong_rotation),
            "expected_by_policy": all_reject,
        },
        {
            "id": "wrong_translation_preserves_distances",
            "category": "negative_geometry",
            "rationale": (
                "A wrong translation preserves pairwise distances but not prescribed coordinates."
            ),
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": serialize_transformed(source, wrong_translation),
            "expected_by_policy": all_reject,
        },
        {
            "id": "reflection_isometry",
            "category": "negative_geometry",
            "rationale": "Reflection preserves pairwise distances but has determinant -1.",
            "original_pdb": source,
            "matrix": reflection,
            "predicted_pdb": serialize_transformed(source, reflection),
            "expected_by_policy": {
                COORDINATE_ONLY_POLICY.name: True,
                GEOMETRY_AWARE_POLICY.name: False,
                RECORD_PRESERVING_POLICY.name: False,
            },
        },
        {
            "id": "nonrigid_scale",
            "category": "negative_geometry",
            "rationale": (
                "Coordinate-only matching accepts the supplied scale; rigid policies reject it."
            ),
            "original_pdb": source,
            "matrix": scale,
            "predicted_pdb": serialize_transformed(source, scale),
            "expected_by_policy": {
                COORDINATE_ONLY_POLICY.name: True,
                GEOMETRY_AWARE_POLICY.name: False,
                RECORD_PRESERVING_POLICY.name: False,
            },
        },
        {
            "id": "singular_collapsing_transform",
            "category": "negative_geometry",
            "rationale": (
                "Coordinate matching alone does not establish an invertible rigid transform."
            ),
            "original_pdb": source,
            "matrix": singular,
            "predicted_pdb": serialize_transformed(source, singular),
            "expected_by_policy": {
                COORDINATE_ONLY_POLICY.name: True,
                GEOMETRY_AWARE_POLICY.name: False,
                RECORD_PRESERVING_POLICY.name: False,
            },
        },
        {
            "id": "single_atom_displacement_0.12A",
            "category": "negative_numerical",
            "rationale": "One 0.12-Angstrom error has per-atom RMSD 0.06 A for four atoms.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": shift_first_atom_x(correct, 0.12),
            "expected_by_policy": {
                COORDINATE_ONLY_POLICY.name: True,
                GEOMETRY_AWARE_POLICY.name: False,
                RECORD_PRESERVING_POLICY.name: False,
            },
        },
        {
            "id": "atom_serial_changed_coordinates_correct",
            "category": "negative_identity",
            "rationale": "Coordinate-only policies do not inspect atom serial identity.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": change_first_atom_serial(correct),
            "expected_by_policy": {
                COORDINATE_ONLY_POLICY.name: True,
                GEOMETRY_AWARE_POLICY.name: True,
                RECORD_PRESERVING_POLICY.name: False,
            },
            "evidence_label": "POTENTIAL_NATIVE_FALSE_ACCEPTANCE_STATIC_HYPOTHESIS",
        },
        {
            "id": "remark_changed_coordinates_correct",
            "category": "negative_record",
            "rationale": (
                "Coordinate-only and geometry-only policies do not preserve non-coordinate records."
            ),
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": correct.replace(
                "REMARK 900 SYNTHETIC CONTROL ONLY", "REMARK 900 SYNTHETIC CHANGED"
            ),
            "expected_by_policy": {
                COORDINATE_ONLY_POLICY.name: True,
                GEOMETRY_AWARE_POLICY.name: True,
                RECORD_PRESERVING_POLICY.name: False,
            },
            "evidence_label": "POTENTIAL_NATIVE_FALSE_ACCEPTANCE_STATIC_HYPOTHESIS",
        },
        {
            "id": "missing_atom",
            "category": "negative_structure",
            "rationale": "The prediction omits one atomic record.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": _remove_first_atom(correct),
            "expected_by_policy": all_reject,
        },
        {
            "id": "extra_atom",
            "category": "negative_structure",
            "rationale": "The prediction adds an unexpected atomic record.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": _add_extra_atom(correct),
            "expected_by_policy": all_reject,
        },
        {
            "id": "malformed_coordinate_field",
            "category": "negative_format",
            "rationale": "A fixed-width coordinate field is non-numeric.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": _replace_first_atom_x(correct, "NOTNUM  "),
            "expected_by_policy": all_reject,
        },
        {
            "id": "nonfinite_coordinate",
            "category": "negative_numerical",
            "rationale": "NaN is not a valid coordinate.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": _replace_first_atom_x(correct, "     nan"),
            "expected_by_policy": all_reject,
        },
        {
            "id": "wrong_output_path",
            "category": "negative_output",
            "rationale": "Only a wrong-named artifact exists; the required output is absent.",
            "original_pdb": source,
            "matrix": intended,
            "predicted_pdb": None,
            "artifact_paths": ["pred_results/wrong-name.pdb"],
            "expected_by_policy": all_reject,
        },
    )


def _replace_first_atom_x(pdb: str, field: str) -> str:
    if len(field) != 8:
        raise ValueError("Synthetic coordinate field must occupy eight columns")
    lines = pdb.splitlines()
    for index, line in enumerate(lines):
        if line[:6] in {"ATOM  ", "HETATM"}:
            lines[index] = line[:30] + field + line[38:]
            return "\n".join(lines) + "\n"
    raise ValueError("Synthetic source has no atom records")


def _remove_first_atom(pdb: str) -> str:
    lines = pdb.splitlines()
    for index, line in enumerate(lines):
        if line[:6] in {"ATOM  ", "HETATM"}:
            del lines[index]
            return "\n".join(lines) + "\n"
    raise ValueError("Synthetic source has no atom records")


def _add_extra_atom(pdb: str) -> str:
    lines = pdb.splitlines()
    atom = next((line for line in lines if line[:6] in {"ATOM  ", "HETATM"}), None)
    if atom is None:
        raise ValueError("Synthetic source has no atom records")
    extra = atom[:6] + f"{99:5d}" + atom[11:]
    terminator = next((index for index, line in enumerate(lines) if line.startswith("TER")), None)
    if terminator is None:
        raise ValueError("Synthetic PDB has no TER record")
    lines.insert(terminator, extra)
    return "\n".join(lines) + "\n"
