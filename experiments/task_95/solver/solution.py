"""Apply the supplied homogeneous transform to a PDB file's atom coordinates."""

from __future__ import annotations

from pathlib import Path


TASK_DIR = Path(__file__).resolve().parent
PDB_PATH = TASK_DIR / "benchmark/datasets/sensaas/examples/VALSARTAN.pdb"
MATRIX_PATH = TASK_DIR / "benchmark/datasets/sensaas/examples/tran.txt"
OUTPUT_PATH = TASK_DIR / "pred_results/SavePDBtran_pred.pdb"


def load_transform(path: Path) -> list[list[float]]:
    """Load and validate a 4-by-4 affine homogeneous transformation matrix."""
    rows = [[float(value) for value in line.split()] for line in path.read_text().splitlines() if line.strip()]
    if len(rows) != 4 or any(len(row) != 4 for row in rows):
        raise ValueError(f"Expected a 4-by-4 matrix in {path}")
    if any(abs(a - b) > 1e-9 for a, b in zip(rows[3], (0.0, 0.0, 0.0, 1.0))):
        raise ValueError("The final matrix row must be [0, 0, 0, 1]")
    return rows


def transform_pdb(source: Path, matrix_path: Path, destination: Path) -> int:
    """Transform atom XYZ fields while preserving all other PDB line content."""
    matrix = load_transform(matrix_path)
    transformed_count = 0
    output_lines: list[str] = []

    # newline="" preserves each input line ending, including a missing final newline.
    with source.open("r", newline="") as pdb_file:
        for line in pdb_file:
            record = line[:6]
            if record not in {"ATOM  ", "HETATM"}:
                output_lines.append(line)
                continue

            if len(line.rstrip("\r\n")) < 54:
                raise ValueError(f"Atom record is too short to contain XYZ columns: {line!r}")
            x, y, z = (float(line[start:end]) for start, end in ((30, 38), (38, 46), (46, 54)))
            coordinates = (
                matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z + matrix[0][3],
                matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z + matrix[1][3],
                matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z + matrix[2][3],
            )
            newline = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
            output_lines.append(line[:30] + "".join(f"{value:8.3f}" for value in coordinates) + line[54 : len(line) - len(newline)] + newline)
            transformed_count += 1

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="") as output_file:
        output_file.writelines(output_lines)
    return transformed_count


def main() -> None:
    count = transform_pdb(PDB_PATH, MATRIX_PATH, OUTPUT_PATH)
    print(f"Transformed {count} atom records; wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
