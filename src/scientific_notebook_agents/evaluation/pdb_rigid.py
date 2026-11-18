"""Independent checks for fixed-column PDB rigid-transform predictions."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from numbers import Real


class FailureCode(StrEnum):
    INVALID_INPUT_MATRIX = "INVALID_INPUT_MATRIX"
    INVALID_SOURCE_PDB = "INVALID_SOURCE_PDB"
    INVALID_PREDICTION_PDB = "INVALID_PREDICTION_PDB"
    MISSING_OUTPUT = "MISSING_OUTPUT"
    NONFINITE_COORDINATES = "NONFINITE_COORDINATES"
    ATOM_COUNT_MISMATCH = "ATOM_COUNT_MISMATCH"
    ATOM_IDENTITY_MISMATCH = "ATOM_IDENTITY_MISMATCH"
    RECORD_PRESERVATION_FAILURE = "RECORD_PRESERVATION_FAILURE"
    GEOMETRY_INVARIANT_FAILURE = "GEOMETRY_INVARIANT_FAILURE"
    TRANSFORMATION_MISMATCH = "TRANSFORMATION_MISMATCH"
    NUMERICAL_TOLERANCE_FAILURE = "NUMERICAL_TOLERANCE_FAILURE"


class PDBFormatError(ValueError):
    def __init__(self, message: str, code: FailureCode = FailureCode.INVALID_SOURCE_PDB):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class VerificationPolicy:
    name: str
    rmsd_tolerance: float
    max_atom_error: float | None
    matrix_tolerance: float
    pairwise_tolerance: float | None
    require_proper_rotation: bool
    require_atom_identity: bool
    require_record_preservation: bool

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("A named verification policy is required")
        tolerances = [self.rmsd_tolerance, self.matrix_tolerance]
        tolerances.extend(
            value for value in (self.max_atom_error, self.pairwise_tolerance) if value is not None
        )
        for value in tolerances:
            if isinstance(value, bool) or not isinstance(value, Real):
                raise ValueError("Policy tolerances must be finite nonnegative numbers")
            try:
                finite_value = float(value)
            except (OverflowError, ValueError) as exc:
                raise ValueError("Policy tolerances must be finite nonnegative numbers") from exc
            if not math.isfinite(finite_value) or finite_value < 0:
                raise ValueError("Policy tolerances must be finite nonnegative numbers")
        if any(
            type(value) is not bool
            for value in (
                self.require_proper_rotation,
                self.require_atom_identity,
                self.require_record_preservation,
            )
        ):
            raise ValueError("Policy requirements must be booleans")


COORDINATE_ONLY_POLICY = VerificationPolicy(
    name="coordinate_only_rmsd_0.1A",
    rmsd_tolerance=0.1,
    max_atom_error=None,
    matrix_tolerance=1e-8,
    pairwise_tolerance=None,
    require_proper_rotation=False,
    require_atom_identity=False,
    require_record_preservation=False,
)

GEOMETRY_AWARE_POLICY = VerificationPolicy(
    name="geometry_aware_rmsd_0.001A",
    rmsd_tolerance=0.001,
    max_atom_error=0.001,
    matrix_tolerance=1e-8,
    pairwise_tolerance=0.002,
    require_proper_rotation=True,
    require_atom_identity=False,
    require_record_preservation=False,
)

RECORD_PRESERVING_POLICY = VerificationPolicy(
    name="record_preserving_rmsd_0.001A",
    rmsd_tolerance=0.001,
    max_atom_error=0.001,
    matrix_tolerance=1e-8,
    pairwise_tolerance=0.002,
    require_proper_rotation=True,
    require_atom_identity=True,
    require_record_preservation=True,
)


@dataclass(frozen=True)
class PDBAtom:
    line_index: int
    identity: tuple[str, ...]
    coordinates: tuple[float, float, float]


@dataclass(frozen=True)
class PDBDocument:
    lines: tuple[str, ...]
    atoms: tuple[PDBAtom, ...]


@dataclass(frozen=True)
class VerificationResult:
    policy: str
    passed: bool
    failure_codes: tuple[FailureCode, ...] = ()
    messages: tuple[str, ...] = ()
    original_atom_count: int | None = None
    predicted_atom_count: int | None = None
    rmsd: float | None = None
    max_atom_error: float | None = None
    max_pairwise_distance_error: float | None = None
    atom_identity_preserved: bool | None = None
    noncoordinate_records_preserved: bool | None = None
    proper_rigid_matrix: bool | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "policy": self.policy,
            "passed": self.passed,
            "failure_codes": [code.value for code in self.failure_codes],
            "messages": list(self.messages),
            "original_atom_count": self.original_atom_count,
            "predicted_atom_count": self.predicted_atom_count,
            "rmsd_angstrom": self.rmsd,
            "max_atom_error_angstrom": self.max_atom_error,
            "max_pairwise_distance_error_angstrom": self.max_pairwise_distance_error,
            "atom_identity_preserved": self.atom_identity_preserved,
            "noncoordinate_records_preserved": self.noncoordinate_records_preserved,
            "proper_rigid_matrix": self.proper_rigid_matrix,
        }


def parse_pdb(text: str) -> PDBDocument:
    """Parse ATOM/HETATM coordinates from their fixed PDB columns."""
    if not isinstance(text, str):
        raise PDBFormatError("PDB input must be text")

    lines = tuple(text.splitlines())
    atoms: list[PDBAtom] = []
    for line_index, line in enumerate(lines):
        record = line[:6]
        record_name = record.strip()
        if record_name not in {"ATOM", "HETATM"}:
            if record_name.startswith(("ATOM", "HETATM")):
                raise PDBFormatError(f"Malformed atom record at line {line_index + 1}")
            continue
        if record not in {"ATOM  ", "HETATM"}:
            raise PDBFormatError(f"Malformed atom record at line {line_index + 1}")
        if len(line) < 54:
            raise PDBFormatError(
                f"Atom record is shorter than coordinate columns at line {line_index + 1}"
            )

        fields = (line[30:38], line[38:46], line[46:54])
        if any(not field.strip() for field in fields):
            raise PDBFormatError(f"Missing coordinate field at line {line_index + 1}")
        try:
            coordinates = tuple(float(field) for field in fields)
        except ValueError as exc:
            raise PDBFormatError(f"Non-numeric coordinate at line {line_index + 1}") from exc
        if not all(math.isfinite(value) for value in coordinates):
            raise PDBFormatError(
                f"Non-finite coordinate at line {line_index + 1}",
                FailureCode.NONFINITE_COORDINATES,
            )

        identity = (
            line[:6],
            line[6:11],
            line[12:16],
            line[16:17],
            line[17:20],
            line[21:22],
            line[22:26],
            line[26:27],
            line[76:78],
            line[78:80],
        )
        atoms.append(PDBAtom(line_index, identity, coordinates))

    if not atoms:
        raise PDBFormatError("PDB contains no ATOM/HETATM records")
    return PDBDocument(lines, tuple(atoms))


def verify_transformation(
    original_pdb: str,
    matrix: Sequence[Sequence[Real]],
    predicted_pdb: str | None,
    policy: VerificationPolicy,
) -> VerificationResult:
    """Check transformed coordinates and the explicitly selected scientific invariants."""
    if not isinstance(policy, VerificationPolicy):
        raise TypeError("An explicit VerificationPolicy is required")

    transform, is_proper, matrix_error = _validate_matrix(matrix, policy.matrix_tolerance)
    if transform is None:
        return VerificationResult(
            policy.name,
            False,
            (FailureCode.INVALID_INPUT_MATRIX,),
            (matrix_error,),
            proper_rigid_matrix=False,
        )

    try:
        source = parse_pdb(original_pdb)
    except PDBFormatError as exc:
        code = (
            exc.code
            if exc.code is FailureCode.NONFINITE_COORDINATES
            else FailureCode.INVALID_SOURCE_PDB
        )
        return VerificationResult(policy.name, False, (code,), (str(exc),))

    if predicted_pdb is None:
        return VerificationResult(
            policy.name,
            False,
            (FailureCode.MISSING_OUTPUT,),
            ("Prediction PDB is missing.",),
            original_atom_count=len(source.atoms),
            proper_rigid_matrix=is_proper,
        )

    try:
        predicted = parse_pdb(predicted_pdb)
    except PDBFormatError as exc:
        code = (
            exc.code
            if exc.code is FailureCode.NONFINITE_COORDINATES
            else FailureCode.INVALID_PREDICTION_PDB
        )
        return VerificationResult(
            policy.name,
            False,
            (code,),
            (str(exc),),
            original_atom_count=len(source.atoms),
            proper_rigid_matrix=is_proper,
        )

    failures: list[FailureCode] = []
    messages: list[str] = []
    source_count, predicted_count = len(source.atoms), len(predicted.atoms)
    identity_preserved = source_count == predicted_count and all(
        a.identity == b.identity for a, b in zip(source.atoms, predicted.atoms, strict=True)
    )
    records_preserved = _records_preserved(source, predicted)

    if source_count != predicted_count:
        failures.append(FailureCode.ATOM_COUNT_MISMATCH)
        messages.append(f"Original has {source_count} atoms; prediction has {predicted_count}.")
    if policy.require_atom_identity and not identity_preserved:
        failures.append(FailureCode.ATOM_IDENTITY_MISMATCH)
        messages.append("Atom identities or order changed.")
    if policy.require_record_preservation and not records_preserved:
        failures.append(FailureCode.RECORD_PRESERVATION_FAILURE)
        messages.append("PDB records or non-coordinate fields changed.")
    if policy.require_proper_rotation and not is_proper:
        failures.append(FailureCode.GEOMETRY_INVARIANT_FAILURE)
        messages.append("The rotational component is not a proper orthogonal rotation.")

    if source_count != predicted_count:
        return VerificationResult(
            policy.name,
            False,
            tuple(failures),
            tuple(messages),
            source_count,
            predicted_count,
            atom_identity_preserved=identity_preserved,
            noncoordinate_records_preserved=records_preserved,
            proper_rigid_matrix=is_proper,
        )

    try:
        expected = tuple(_apply_transform(atom.coordinates, transform) for atom in source.atoms)
        errors = tuple(
            math.dist(want, got.coordinates)
            for want, got in zip(expected, predicted.atoms, strict=True)
        )
    except (OverflowError, ValueError) as exc:
        return VerificationResult(
            policy.name,
            False,
            (FailureCode.NONFINITE_COORDINATES,),
            (f"Coordinate arithmetic failed: {exc}",),
            source_count,
            predicted_count,
            atom_identity_preserved=identity_preserved,
            noncoordinate_records_preserved=records_preserved,
            proper_rigid_matrix=is_proper,
        )
    if not all(math.isfinite(error) for error in errors):
        return VerificationResult(
            policy.name,
            False,
            (FailureCode.NONFINITE_COORDINATES,),
            ("Coordinate comparison produced a non-finite error.",),
            source_count,
            predicted_count,
            atom_identity_preserved=identity_preserved,
            noncoordinate_records_preserved=records_preserved,
            proper_rigid_matrix=is_proper,
        )

    rmsd = _rmsd(errors)
    max_atom_error = max(errors)
    try:
        pairwise_error = _max_pairwise_distance_error(
            tuple(atom.coordinates for atom in source.atoms),
            tuple(atom.coordinates for atom in predicted.atoms),
        )
    except (OverflowError, ValueError) as exc:
        if policy.pairwise_tolerance is not None:
            return VerificationResult(
                policy.name,
                False,
                (FailureCode.NONFINITE_COORDINATES,),
                (f"Pairwise-distance arithmetic failed: {exc}",),
                source_count,
                predicted_count,
                rmsd,
                max_atom_error,
                atom_identity_preserved=identity_preserved,
                noncoordinate_records_preserved=records_preserved,
                proper_rigid_matrix=is_proper,
            )
        pairwise_error = None

    if rmsd > policy.rmsd_tolerance:
        failures.append(FailureCode.TRANSFORMATION_MISMATCH)
        messages.append(f"Per-atom vector RMSD {rmsd:.9g} A exceeds {policy.rmsd_tolerance:.9g} A.")
    if policy.max_atom_error is not None and max_atom_error > policy.max_atom_error:
        failures.append(FailureCode.NUMERICAL_TOLERANCE_FAILURE)
        messages.append(
            f"Maximum per-atom error {max_atom_error:.9g} A exceeds {policy.max_atom_error:.9g} A."
        )
    if (
        policy.pairwise_tolerance is not None
        and pairwise_error is not None
        and pairwise_error > policy.pairwise_tolerance
    ):
        failures.append(FailureCode.GEOMETRY_INVARIANT_FAILURE)
        messages.append(
            f"Maximum pairwise-distance change {pairwise_error:.9g} A exceeds "
            f"{policy.pairwise_tolerance:.9g} A."
        )

    return VerificationResult(
        policy.name,
        not failures,
        tuple(failures),
        tuple(messages),
        source_count,
        predicted_count,
        rmsd,
        max_atom_error,
        pairwise_error,
        identity_preserved,
        records_preserved,
        is_proper,
    )


def _validate_matrix(
    matrix: Sequence[Sequence[Real]], tolerance: float
) -> tuple[tuple[tuple[float, ...], ...] | None, bool, str]:
    if (
        not isinstance(matrix, Sequence)
        or isinstance(matrix, (str, bytes))
        or len(matrix) != 4
        or any(
            not isinstance(row, Sequence) or isinstance(row, (str, bytes)) or len(row) != 4
            for row in matrix
        )
    ):
        return None, False, "Transformation matrix must be exactly 4 by 4."

    rows: list[tuple[float, ...]] = []
    for row in matrix:
        values: list[float] = []
        for value in row:
            if isinstance(value, bool) or not isinstance(value, Real):
                return None, False, "Transformation matrix entries must be real numbers."
            try:
                converted = float(value)
            except (OverflowError, ValueError) as exc:
                return None, False, f"Transformation matrix entry cannot be represented: {exc}"
            if not math.isfinite(converted):
                return None, False, "Transformation matrix entries must be finite."
            values.append(converted)
        rows.append(tuple(values))
    transform = tuple(rows)

    expected_bottom = (0.0, 0.0, 0.0, 1.0)
    if any(abs(a - b) > tolerance for a, b in zip(transform[3], expected_bottom, strict=True)):
        return None, False, "Homogeneous bottom row must be [0, 0, 0, 1]."

    rotation = tuple(row[:3] for row in transform[:3])
    try:
        orthogonality_error = max(
            abs(
                math.fsum(rotation[row][left] * rotation[row][right] for row in range(3))
                - (1.0 if left == right else 0.0)
            )
            for left in range(3)
            for right in range(3)
        )
        determinant = _determinant_3x3(rotation)
    except (OverflowError, ValueError):
        return transform, False, ""
    is_proper = (
        math.isfinite(orthogonality_error)
        and math.isfinite(determinant)
        and orthogonality_error <= tolerance
        and abs(determinant - 1.0) <= tolerance
    )
    return transform, is_proper, ""


def _determinant_3x3(matrix: tuple[tuple[float, ...], ...]) -> float:
    a, b, c = matrix
    return (
        a[0] * (b[1] * c[2] - b[2] * c[1])
        - a[1] * (b[0] * c[2] - b[2] * c[0])
        + a[2] * (b[0] * c[1] - b[1] * c[0])
    )


def _apply_transform(
    coordinates: tuple[float, float, float], matrix: tuple[tuple[float, ...], ...]
) -> tuple[float, float, float]:
    homogeneous = (*coordinates, 1.0)
    result = tuple(
        math.fsum(row[index] * homogeneous[index] for index in range(4)) for row in matrix[:3]
    )
    if not all(math.isfinite(value) for value in result):
        raise OverflowError("Transformed coordinate is non-finite")
    return result


def _rmsd(errors: tuple[float, ...]) -> float:
    scale = max(errors)
    if scale == 0:
        return 0.0
    return scale * math.sqrt(math.fsum((error / scale) ** 2 for error in errors) / len(errors))


def _max_pairwise_distance_error(
    original: tuple[tuple[float, float, float], ...],
    predicted: tuple[tuple[float, float, float], ...],
) -> float | None:
    if len(original) < 2:
        return None
    maximum = 0.0
    for i in range(len(original)):
        for j in range(i + 1, len(original)):
            original_distance = math.dist(original[i], original[j])
            predicted_distance = math.dist(predicted[i], predicted[j])
            difference = abs(original_distance - predicted_distance)
            if not all(
                math.isfinite(value)
                for value in (original_distance, predicted_distance, difference)
            ):
                raise OverflowError("Pairwise distance is non-finite")
            maximum = max(maximum, difference)
    return maximum


def _records_preserved(source: PDBDocument, predicted: PDBDocument) -> bool:
    if len(source.lines) != len(predicted.lines):
        return False
    source_atoms = {atom.line_index for atom in source.atoms}
    predicted_atoms = {atom.line_index for atom in predicted.atoms}
    if source_atoms != predicted_atoms:
        return False
    for line_index, (source_line, predicted_line) in enumerate(
        zip(source.lines, predicted.lines, strict=True)
    ):
        if line_index in source_atoms:
            if source_line[:30] != predicted_line[:30] or source_line[54:] != predicted_line[54:]:
                return False
        elif source_line != predicted_line:
            return False
    return True
