"""Trusted Decimal reference for task_95; never read a gold file or evaluator."""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from pathlib import Path


def transform_pdb(source: str, matrix_text: str) -> str:
    """Apply column-vector T @ [x,y,z,1] with 50-digit decimal arithmetic.

    Keep every original byte outside the three coordinate fields (ASCII input).
    Round coordinates to PDB's three decimal places; reject field overflow.
    This intentionally does not import the floating-point verification oracle.
    """
    with localcontext() as context:
        context.prec = 50
        context.rounding = ROUND_HALF_EVEN
        matrix = [
            list(map(Decimal, row.split())) for row in matrix_text.splitlines() if row.strip()
        ]
        if len(matrix) != 4 or any(len(row) != 4 for row in matrix):
            raise ValueError("Expected a 4-by-4 matrix")
        if not all(value.is_finite() for row in matrix for value in row):
            raise ValueError("Non-finite matrix")
        if matrix[3] != [0, 0, 0, 1]:
            raise ValueError("Invalid homogeneous row")
        result = []
        atoms = 0
        for line in source.splitlines(keepends=True):
            if line[:6] in {"ATOM  ", "HETATM"}:
                if len(line.rstrip("\r\n")) < 54:
                    raise ValueError("Short atom record")
                point = [Decimal(line[start : start + 8]) for start in (30, 38, 46)] + [Decimal(1)]
                if not all(value.is_finite() for value in point):
                    raise ValueError("Non-finite coordinate")
                # Explicit width also supports the pinned image's Python 3.9.
                transformed = [sum(row[j] * point[j] for j in range(4)) for row in matrix[:3]]
                fields = [f"{value:8.3f}" for value in transformed]
                if any(len(field) != 8 for field in fields):
                    raise ValueError("Coordinate exceeds PDB field width")
                line = line[:30] + "".join(fields) + line[54:]
                atoms += 1
            result.append(line)
        if not atoms:
            raise ValueError("No atoms")
        return "".join(result)


if __name__ == "__main__":
    inputs = Path("benchmark/datasets/sensaas/examples")
    source = (inputs / "VALSARTAN.pdb").read_bytes().decode("ascii")
    matrix = (inputs / "tran.txt").read_text(encoding="ascii")
    output = Path("pred_results/SavePDBtran_pred.pdb")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(transform_pdb(source, matrix).encode("ascii"))
