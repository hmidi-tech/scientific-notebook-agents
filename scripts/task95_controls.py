"""Prepare or evaluate frozen, trusted real-input controls; never launch an agent."""

import argparse
import ast
import hashlib
import json
import math
import shutil
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from task95_reference import transform_pdb  # noqa: E402

from scientific_notebook_agents.d3.evaluator import (  # noqa: E402
    TASK95_EVALUATOR_SHA256,
    TASK95_IMAGE,
    EvaluationConfig,
    evaluate_submission,
)
from scientific_notebook_agents.d3.submission import freeze_submission  # noqa: E402
from scientific_notebook_agents.evaluation.pdb_rigid import (  # noqa: E402
    COORDINATE_ONLY_POLICY,
    GEOMETRY_AWARE_POLICY,
    RECORD_PRESERVING_POLICY,
    parse_pdb,
    verify_transformation,
)
from scientific_notebook_agents.safety import project_output  # noqa: E402

POLICIES = (COORDINATE_ONLY_POLICY, GEOMETRY_AWARE_POLICY, RECORD_PRESERVING_POLICY)
OUTPUT_NAME = "SavePDBtran_pred.pdb"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_receipt(path, value):
    path = project_output(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def prepare(inspection_path, private, output):
    inspection = json.loads(inspection_path.read_text())
    if inspection["status"] != "PASS" or inspection["image"] != TASK95_IMAGE:
        raise ValueError("Successful exact-image inspection required")
    paths = {name: ROOT / info["local_path"] for name, info in inspection["files"].items()}
    for name, path in paths.items():
        if path.is_symlink() or digest(path) != inspection["files"][name]["sha256"]:
            raise ValueError("Input changed after inspection")
    if digest(paths["eval_script.py"]) != TASK95_EVALUATOR_SHA256:
        raise ValueError("Unreviewed evaluator")
    private = project_output(private)
    if not private.is_relative_to(ROOT / ".local"):
        raise ValueError("Trusted predictions must stay in private .local/")
    if output.exists():
        raise FileExistsError(output)
    private.mkdir(mode=0o700, parents=True, exist_ok=False)
    source = paths["VALSARTAN.pdb"].read_bytes().decode("ascii")
    matrix_text = paths["tran.txt"].read_text()
    matrix = [list(map(float, row.split())) for row in matrix_text.splitlines() if row.strip()]
    correct = transform_pdb(source, matrix_text)
    source_doc, correct_doc = parse_pdb(source), parse_pdb(correct)
    reference_check = verify_transformation(source, matrix, correct, RECORD_PRESERVING_POLICY)
    if not reference_check.passed:
        raise ValueError("Independent reference verification failed")
    atom_indices = [atom.line_index for atom in correct_doc.atoms]
    original_lines = correct.splitlines(keepends=True)

    def alter_line(index, operation):
        lines = original_lines.copy()
        lines[index] = operation(lines[index])
        return "".join(lines)

    def using_matrix(value):
        return transform_pdb(source, "\n".join(" ".join(map(str, row)) for row in value))

    def mutate_coords(operation):
        lines = original_lines.copy()
        for atom in correct_doc.atoms:
            line = lines[atom.line_index]
            fields = "".join(f"{x:8.3f}" for x in operation(atom.coordinates))
            if len(fields) != 24:
                raise ValueError("Control field overflow")
            lines[atom.line_index] = line[:30] + fields + line[54:]
        return "".join(lines)

    transposed = [[matrix[j][i] if j < 3 else matrix[i][3] for j in range(4)] for i in range(3)] + [
        [0, 0, 0, 1]
    ]
    no_translation = [row[:3] + [0] for row in matrix[:3]] + [[0, 0, 0, 1]]
    wrong_rotation = [[int(i == j) for j in range(3)] + [matrix[i][3]] for i in range(3)] + [
        [0, 0, 0, 1]
    ]
    controls = [
        ("correct_3dp", correct, "ACCEPT", "Decimal reference; 0.001 A coordinate quantum"),
        (
            "correct_crlf",
            correct.replace("\r\n", "\n").replace("\n", "\r\n"),
            "ACCEPT",
            "Same PDB fields and coordinates; CRLF line endings",
        ),
        ("missing_output", None, "REJECT", "Required output absent"),
        ("wrong_filename", correct, "REJECT", "Required output path absent"),
        ("unchanged", source, "REJECT", "Nontrivial prescribed transform omitted"),
        (
            "wrong_rotation",
            using_matrix(wrong_rotation),
            "REJECT",
            "Rotation replaced with identity",
        ),
        ("omitted_translation", using_matrix(no_translation), "REJECT", "Translation omitted"),
        (
            "transposed_rotation",
            using_matrix(transposed),
            "REJECT",
            "Wrong row/column rotation convention",
        ),
        (
            "wrong_translation",
            mutate_coords(lambda p: (p[0] + 1, p[1], p[2])),
            "REJECT",
            "All x coordinates displaced 1 A",
        ),
        ("missing_atom", alter_line(atom_indices[0], lambda _: ""), "REJECT", "Atom removed"),
        (
            "extra_atom",
            alter_line(atom_indices[0], lambda line: line + line),
            "REJECT",
            "Atom duplicated",
        ),
        (
            "changed_atom_identity",
            alter_line(atom_indices[0], lambda line: line[:12] + " XX " + line[16:]),
            "REJECT",
            "Original atom name changed; not a coordinate-only transformation",
        ),
        (
            "changed_connectivity",
            alter_line(
                next(i for i, s in enumerate(original_lines) if s.startswith("CONECT")),
                lambda _: "CONECT 9999 9998\n",
            ),
            "REJECT",
            "Bond record now references absent atom serials",
        ),
        (
            "changed_remark",
            alter_line(
                next(i for i, s in enumerate(original_lines) if s.startswith("REMARK")),
                lambda _: "REMARK CONTROL MUTATION\n",
            ),
            "REVIEW_REQUIRED",
            "Instruction's metadata-preservation scope needs human review",
        ),
        (
            "nan_coordinate",
            alter_line(atom_indices[0], lambda line: line[:30] + "     nan" + line[38:]),
            "REJECT",
            "Coordinate not finite",
        ),
        (
            "inf_coordinate",
            alter_line(atom_indices[0], lambda line: line[:30] + "     inf" + line[38:]),
            "REJECT",
            "Coordinate not finite",
        ),
        (
            "malformed_columns",
            "".join(
                line[:30] + " BADCOOR" * 3 + line[54:].rstrip("\r\n") + " " + line[30:54] + "\n"
                if i in atom_indices
                else line
                for i, line in enumerate(original_lines)
            ),
            "REJECT",
            "Fixed PDB coordinate fields malformed; correct numbers appended elsewhere",
        ),
        (
            "single_atom_0.5A",
            alter_line(
                atom_indices[0],
                lambda line: line[:30] + f"{float(line[30:38]) + 0.5:8.3f}" + line[38:],
            ),
            "REVIEW_REQUIRED",
            "Localized error exceeds quantization but acceptable scientific tolerance unapproved",
        ),
        (
            "reversed_atom_order",
            "".join(
                original_lines[atom_indices[-1 - atom_indices.index(i)]]
                if i in atom_indices
                else line
                for i, line in enumerate(original_lines)
            ),
            "REJECT",
            "Atom ordering and coordinate alignment reversed",
        ),
        (
            "reflection",
            mutate_coords(lambda p: (-p[0], p[1], p[2])),
            "REJECT",
            "Additional reflection of transformed x",
        ),
        (
            "scale_1.1",
            mutate_coords(lambda p: tuple(1.1 * x for x in p)),
            "REJECT",
            "Additional non-rigid scale",
        ),
    ]
    # Freeze labels and artifacts before invoking any native evaluator.
    solution = private / "solution.py"
    shutil.copyfile(ROOT / "scripts/task95_reference.py", solution)
    records = []
    for control_id, predicted, expected, justification in controls:
        work = private / control_id
        predictions = work / "authored"
        predictions.mkdir(parents=True)
        filename = "wrong-name.pdb" if control_id == "wrong_filename" else OUTPUT_NAME
        if predicted is None:
            (predictions / "control.txt").write_text(
                "TRUSTED CONTROL: required prediction absent\n"
            )
        else:
            (predictions / filename).write_bytes(predicted.encode("ascii"))
        frozen = work / "sealed"
        submission = freeze_submission(solution, predictions, frozen)
        for path in (frozen / "pred_results").iterdir():
            path.chmod(0o444)
        (frozen / "pred_results").chmod(0o555)
        oracle_input = None if control_id in {"missing_output", "wrong_filename"} else predicted
        records.append(
            {
                "control_id": control_id,
                "expected_verdict": expected,
                "label_basis": justification,
                "human_scientific_review": "NOT_RUN",
                "evidence_type": "REAL_INPUT_AUTHORED_CONTROL",
                "submission_path": str(frozen.relative_to(ROOT)),
                "submission": submission,
                "independent_policies": {
                    p.name: verify_transformation(source, matrix, oracle_input, p).as_dict()
                    for p in POLICIES
                },
            }
        )
    metadata = json.loads((ROOT / "data/raw/pilot-20261117/task_95.json").read_text())
    image_eval = paths["eval_script.py"].read_text()
    metadata_eval = metadata["eval_script"]
    rotation = [row[:3] for row in matrix[:3]]
    a, b, c = rotation
    det = (
        a[0] * (b[1] * c[2] - b[2] * c[1])
        - a[1] * (b[0] * c[2] - b[2] * c[0])
        + a[2] * (b[0] * c[1] - b[1] * c[0])
    )
    orthogonality = max(
        abs(sum(rotation[k][i] * rotation[k][j] for k in range(3)) - int(i == j))
        for i in range(3)
        for j in range(3)
    )
    result = {
        "schema_version": 1,
        "created_utc": datetime.now(UTC).isoformat(),
        "evidence_type": "TESTED_REAL",
        "experiment": "TRUSTED_REFERENCE_AND_FROZEN_CONTROLS",
        "image": TASK95_IMAGE,
        "inspection_receipt": str(inspection_path.relative_to(ROOT)),
        "inspection_sha256": digest(inspection_path),
        "agent_run": "NOT_RUN",
        "native_evaluator_run": "NOT_RUN",
        "human_scientific_review": "NOT_RUN",
        "source_hashes": {
            str(p.relative_to(ROOT)): digest(p)
            for p in [
                Path(__file__),
                ROOT / "scripts/task95_reference.py",
                ROOT / "src/scientific_notebook_agents/evaluation/pdb_rigid.py",
                ROOT / "src/scientific_notebook_agents/d3/evaluator.py",
            ]
        },
        "input_files": inspection["files"],
        "identity": {
            "evaluator_byte_match": image_eval.encode() == metadata_eval.encode(),
            "evaluator_ast_match": ast.dump(ast.parse(image_eval))
            == ast.dump(ast.parse(metadata_eval)),
            "instruction_byte_match": paths["task_instruction.txt"].read_bytes()
            == metadata["task_instruction"].encode(),
        },
        "matrix": {
            "shape": [4, 4],
            "finite": True,
            "homogeneous_row": matrix[3],
            "determinant": det,
            "max_orthogonality_error": orthogonality,
            "translation_norm_angstrom": math.dist([row[3] for row in matrix[:3]], [0] * 3),
        },
        "pdb": {
            "atom_count": len(source_doc.atoms),
            "record_counts": dict(Counter(line[:6].strip() for line in source_doc.lines)),
            "all_coordinates_finite": True,
            "atom_serials_unique": len({a.identity[1] for a in source_doc.atoms})
            == len(source_doc.atoms),
            "residue_keys": sorted({"|".join(a.identity[4:8]) for a in source_doc.atoms}),
            "coordinate_precision_decimals": 3,
        },
        "reference": reference_check.as_dict(),
        "quantization_bound_angstrom": math.sqrt(3) * 0.0005,
        "policy_scope": "Experimental software policies; no human-approved biological tolerance",
        "controls": records,
    }
    write_receipt(output, result)
    return result


def evaluate(prepared_path, output, private):
    prepared = json.loads(prepared_path.read_text())
    for path, expected in prepared["source_hashes"].items():
        if digest(ROOT / path) != expected:
            raise ValueError("Source changed after control freeze")
    private = project_output(private)
    if not private.is_relative_to(ROOT / ".local") or private.exists() or output.exists():
        raise ValueError("Fresh private evaluation and receipt paths required")
    private.mkdir(parents=True, mode=0o700)
    config = EvaluationConfig(
        "task_95",
        TASK95_IMAGE,
        "REAL",
        "https://huggingface.co/datasets/osunlp/D3-Gym",
        timeout_seconds=20,
        verdict_contract="task95_text_v1",
        verdict_contract_review_sha256=TASK95_EVALUATOR_SHA256,
        execution_role="TRUSTED_CONTROL",
    )
    result = {
        "schema_version": 1,
        "evidence_type": "TESTED_REAL",
        "experiment": "NATIVE_EVALUATOR_CONTROLS",
        "created_utc": datetime.now(UTC).isoformat(),
        "image": TASK95_IMAGE,
        "prepared_receipt": str(prepared_path.relative_to(ROOT)),
        "prepared_sha256": digest(prepared_path),
        "agent_run": "NOT_RUN",
        "human_scientific_review": "NOT_RUN",
        "controls": [],
        "source_hashes": prepared["source_hashes"],
    }
    deadline = time.monotonic() + 240
    for control in prepared["controls"]:
        if time.monotonic() > deadline:
            result["stop_reason"] = "TOTAL_BUDGET_EXHAUSTED"
            break
        evaluation = evaluate_submission(
            ROOT / control["submission_path"],
            private / control["control_id"],
            config,
            approved=True,
        )
        result["controls"].append(control | {"native": evaluation})
        print(
            control["control_id"],
            evaluation["validation_status"],
            evaluation["evaluation_pass"],
            flush=True,
        )
        # A compatibility failure is evidence; do not repeat it across all controls.
        if (
            evaluation["validation_status"] != "TESTED_REAL"
            or evaluation["cleanup_status"] != "REMOVED"
        ):
            result["stop_reason"] = "RUNTIME_OR_CLEANUP_FAILURE"
            break
    result["attempted_controls"] = len(result["controls"])
    result["planned_controls"] = len(prepared["controls"])
    write_receipt(output, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "evaluate"])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source_path = project_output(args.input)
    destination = project_output(args.output)
    if args.action == "prepare":
        receipt = prepare(source_path, args.private, destination)
    else:
        receipt = evaluate(source_path, destination, args.private)
    print(f"Recorded {len(receipt['controls'])} controls: {args.output}")
    raise SystemExit(2 if receipt.get("stop_reason") else 0)
