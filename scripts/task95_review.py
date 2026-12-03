"""Recheck frozen Task 95 inputs, outputs and receipts without executing D3."""

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from task95_reference import transform_pdb  # noqa: E402

from scientific_notebook_agents.evaluation.pdb_rigid import (  # noqa: E402
    RECORD_PRESERVING_POLICY,
    verify_transformation,
)
from scientific_notebook_agents.safety import contained, project_output  # noqa: E402

POLICY = "task95_fixed_columns_and_connectivity_v1"
OUTPUT = "SavePDBtran_pred.pdb"
REAL = Path("reports/task95-20261118")
COORDINATE = re.compile(r" *-?[0-9]+\.[0-9]{3}", re.ASCII)

# Candidate annotations. The original frozen labels remain in their receipts.
CHECKS = {
    "correct_3dp": ("valid", "Prescribed transformed coordinates, rounded to 0.001 Å"),
    "correct_crlf": ("valid", "Coordinate and record equivalence across line endings"),
    "missing_output": ("explicit path violation", "Required output exists"),
    "wrong_filename": ("explicit path violation", "Required output basename matches"),
    "unchanged": ("numerically incorrect", "Coordinatewise agreement with prescribed Rp+t"),
    "wrong_rotation": ("numerically incorrect", "Prescribed rotation, beyond rigid invariance"),
    "omitted_translation": ("numerically incorrect", "Prescribed translation, beyond distances"),
    "transposed_rotation": ("numerically incorrect", "Column-vector rotation convention"),
    "wrong_translation": ("numerically incorrect", "Absolute positions, beyond distances"),
    "missing_atom": ("structural violation", "Atom count and correspondence"),
    "extra_atom": ("structural violation", "Atom count and unique coordinate correspondence"),
    "changed_atom_identity": ("coordinate-only scope violation", "Original atom correspondence"),
    "changed_connectivity": ("malformed connectivity", "All connectivity serials resolve"),
    "changed_remark": ("review-required", "Original metadata scope requires review"),
    "nan_coordinate": ("malformed numeric field", "Coordinates are finite"),
    "inf_coordinate": ("malformed numeric field", "Coordinates are finite"),
    "malformed_columns": ("explicit format violation", "Numeric values occupy their F8.3 fields"),
    "single_atom_0.5A": ("review-required", "Maximum per-atom tolerance requires review"),
    "reversed_atom_order": ("coordinate-only scope violation", "Ordered atom correspondence"),
    "reflection": ("numerically incorrect", "Prescribed proper rotation and handedness"),
    "scale_1.1": ("numerically incorrect", "Pairwise distances preserved within rounding"),
}
WIDTH = "Coordinate fields x/y/z occupy columns 31–38, 39–46 and 47–54 as Real(8.3)."
PDB_REQUIREMENTS = {
    "correct_3dp": WIDTH,
    "correct_crlf": "The fixed-width field layout is preserved.",
    "missing_atom": "Coordinate records must support the atom serials listed by CONECT.",
    "changed_atom_identity": "Atom name occupies columns 13–16, distinct from element.",
    "changed_connectivity": "CONECT source and neighbor serials resolve to coordinate records.",
    "nan_coordinate": WIDTH,
    "inf_coordinate": WIDTH,
    "malformed_columns": WIDTH,
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_bytes(relative: str, expected: str) -> bytes:
    data = contained(ROOT, relative).read_bytes()
    if sha256(data) != expected:
        raise ValueError(f"Hash mismatch: {relative}")
    return data


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def profile(text: str) -> dict:
    """Inspect coordinate fields and connectivity with Task 95's PDB subset."""
    serials = []
    fixed = []
    linked = []
    malformed_conect = []
    for line in text.splitlines():
        if line[:6] in {"ATOM  ", "HETATM"}:
            serials.append(int(line[6:11]))
            fixed.append(tuple(line[i : i + 8] for i in (30, 38, 46)))
        elif line.startswith("CONECT"):
            fields = [line[i : i + 5] for i in range(6, len(line.rstrip()), 5)]
            if (
                len(fields) < 2
                or len(fields) > 5
                or any(len(field) != 5 or not re.fullmatch(r" *[0-9]+", field) for field in fields)
            ):
                malformed_conect.append(line)
            else:
                linked.extend(map(int, fields))
    return {
        "atom_count": len(serials),
        "duplicate_serials": len(serials) - len(set(serials)),
        "malformed_fixed_coordinates": sum(
            not all(COORDINATE.fullmatch(field) and len(field) == 8 for field in fields)
            for fields in fixed
        ),
        "dangling_serials": sorted(set(linked) - set(serials)),
        "malformed_conect_count": len(malformed_conect),
    }


def strict_check(source: str, matrix: list[list[float]], prediction: str | None) -> dict:
    geometry_records = verify_transformation(source, matrix, prediction, RECORD_PRESERVING_POLICY)
    issues = list(geometry_records.as_dict()["failure_codes"])
    facts = None
    if prediction is not None:
        try:
            facts = profile(prediction)
        except ValueError:
            issues.append("INVALID_ATOM_SERIAL")
        else:
            if facts["malformed_fixed_coordinates"]:
                issues.append("INVALID_F8_3_COORDINATES")
            if facts["dangling_serials"] or facts["malformed_conect_count"]:
                issues.append("INVALID_CONECT")
            if facts["duplicate_serials"]:
                issues.append("DUPLICATE_ATOM_SERIAL")
    return {
        "verdict": "REJECT" if issues else "ACCEPT",
        "issues": issues,
        "profile": facts,
        "geometry_and_records": geometry_records.as_dict(),
    }


def defects(reference: str, predictions: dict[str, str]) -> dict:
    lines = reference.splitlines()
    atom = next(i for i, line in enumerate(lines) if line.startswith("HETATM"))
    conect = next(i for i, line in enumerate(lines) if line.startswith("CONECT"))
    identity = predictions["changed_atom_identity"].splitlines()
    connectivity = predictions["changed_connectivity"].splitlines()
    malformed = predictions["malformed_columns"].splitlines()
    require(
        len(lines) == len(identity) == len(connectivity) == len(malformed), "Line count differs"
    )
    require(
        [i for i, (a, b) in enumerate(zip(lines, identity, strict=True)) if a != b] == [atom]
        and lines[atom][:12] == identity[atom][:12]
        and lines[atom][16:] == identity[atom][16:],
        "Atom-name mutation does not isolate the expected field",
    )
    require(
        [i for i, (a, b) in enumerate(zip(lines, connectivity, strict=True)) if a != b] == [conect],
        "Connectivity mutation does not isolate one record",
    )
    atom_pairs = [(a, b) for a, b in zip(lines, malformed, strict=True) if a.startswith("HETATM")]
    require(
        all(a[:30] == b[:30] and a[30:54].split() == b.split()[-3:] for a, b in atom_pairs),
        "Appended triples differ from the reference",
    )
    require(all(a[30:54] != b[30:54] for a, b in atom_pairs), "Coordinate fields did not change")
    return {
        "atom_name": {
            "serial": int(lines[atom][6:11]),
            "columns": [13, 16],
            "before": lines[atom][12:16],
            "after": identity[atom][12:16],
            "unchanged_element": lines[atom][76:78].strip(),
        },
        "connectivity": {
            "before_serials": list(map(int, lines[conect].split()[1:])),
            "after_serials": list(map(int, connectivity[conect].split()[1:])),
            "dangling_serials": profile(predictions["changed_connectivity"])["dangling_serials"],
        },
        "coordinate_columns": {
            "invalid_atom_records": profile(predictions["malformed_columns"])[
                "malformed_fixed_coordinates"
            ],
            "appended_triples_match_reference": True,
        },
    }


def audit() -> dict:
    native_path = ROOT / REAL / "native-controls-v3.json"
    native_bytes = native_path.read_bytes()
    native = json.loads(native_bytes)
    frozen = json.loads(checked_bytes(native["prepared_receipt"], native["prepared_sha256"]))
    require(native["image"] == frozen["image"], "Image mismatch")
    checked_bytes(frozen["inspection_receipt"], frozen["inspection_sha256"])
    inputs = {
        name: checked_bytes(file["local_path"], file["sha256"])
        for name, file in frozen["input_files"].items()
    }
    require(
        inputs["task_instruction.txt"]
        == (ROOT / "benchmarks/pilot/instructions/task_95.txt").read_bytes(),
        "The pinned task instruction changed",
    )
    for path, digest in frozen["source_hashes"].items():
        checked_bytes(path, digest)
    source = inputs["VALSARTAN.pdb"].decode("ascii")
    matrix_text = inputs["tran.txt"].decode("ascii")
    matrix = [list(map(float, line.split())) for line in matrix_text.splitlines()]
    reference = transform_pdb(source, matrix_text)
    source_profile, reference_profile = profile(source), profile(reference)
    require(
        source_profile["atom_count"] == reference_profile["atom_count"]
        and not any(v for k, v in reference_profile.items() if k != "atom_count"),
        "The reconstructed reference must have a valid Task 95 output profile",
    )
    require(
        len(frozen["controls"]) == len(native["controls"]) == len(CHECKS)
        and {case["control_id"] for case in frozen["controls"]} == CHECKS.keys(),
        "The frozen control design does not match the review matrix",
    )
    predictions = {}
    rows = []
    native_run_ids = set()
    for prepared, result in zip(frozen["controls"], native["controls"], strict=True):
        case = prepared["control_id"]
        outcome = result["native"]
        require(
            {k: v for k, v in result.items() if k != "native"} == prepared, f"Design drift: {case}"
        )
        require(
            outcome["submission"] == prepared["submission"]
            and outcome["image"] == native["image"]
            and outcome["verdict_status"] == "PARSED"
            and outcome["verdict_contract_review_sha256"]
            == frozen["input_files"]["eval_script.py"]["sha256"]
            and type(outcome["evaluation_pass"]) is bool
            and outcome["run_id"] not in native_run_ids,
            f"Native receipt mismatch: {case}",
        )
        native_run_ids.add(outcome["run_id"])
        seals = prepared["submission"]["prediction_hashes_sha256"]
        folder = ROOT / prepared["submission_path"] / "pred_results"
        paths = {path.name for path in folder.iterdir()}
        require(paths == seals.keys(), f"Frozen prediction inventory differs: {case}")
        artifacts = {
            name: checked_bytes(str((folder / name).relative_to(ROOT)), digest)
            for name, digest in seals.items()
        }
        content = artifacts.get(OUTPUT)
        prediction = content.decode("ascii") if content is not None else None
        if prediction is not None:
            predictions[case] = prediction
        category, invariant = CHECKS[case]
        frozen_label = prepared["expected_verdict"]
        review = frozen_label == "REVIEW_REQUIRED"
        strict = strict_check(source, matrix, prediction)
        historical_strict = prepared["independent_policies"][RECORD_PRESERVING_POLICY.name]
        require(
            strict["geometry_and_records"] == historical_strict, f"Independent policy drift: {case}"
        )
        native_pass = outcome["evaluation_pass"]
        rows.append(
            {
                "control_id": case,
                "category": category,
                "modification_and_rationale": prepared["label_basis"],
                "task_requirement": (
                    "Submit the named PDB artifact"
                    if category == "explicit path violation"
                    else "Apply the given matrix to atomic positions and preserve PDB format"
                ),
                "pdb_reference": PDB_REQUIREMENTS.get(case),
                "invariant": invariant,
                "frozen_label": frozen_label,
                "label_confidence": "UNRESOLVED"
                if review
                else "HIGH under the stated Task 95 contract",
                "human_review": "REQUIRED" if review else "PENDING independent confirmation",
                "native_verdict": "ACCEPT" if native_pass else "REJECT",
                "native_run_id": outcome["run_id"],
                "native_reason": outcome["verdict_reason"],
                "strict_v1": strict,
                "observed_contract_false_acceptance": None
                if review
                else native_pass and frozen_label == "REJECT",
                "output_hashes_sha256": seals,
            }
        )
    require(reference == predictions["correct_3dp"], "Reference reconstruction differs")
    comparison_counts = Counter(
        (row["frozen_label"], row["native_verdict"], row["strict_v1"]["verdict"]) for row in rows
    )
    return {
        "evidence_type": "REAL_INPUT_VERIFICATION_OF_FROZEN_CONTROLS",
        "script_sha256": sha256(Path(__file__).read_bytes()),
        "policy": POLICY,
        "scope": "Task 95 subset, including CRLF; numerical bounds are experimental",
        "image": native["image"],
        "native_rerun": "NOT_RUN",
        "human_scientific_review": "NOT_RUN",
        "inputs_sha256": {name: sha256(data) for name, data in inputs.items()},
        "native_receipt_sha256": sha256(native_bytes),
        "frozen_receipt_sha256": native["prepared_sha256"],
        "source_profile": source_profile,
        "reference_profile": reference_profile,
        "translation_angstrom": [row[3] for row in matrix[:3]],
        "maximum_rounding_vector_error_angstrom": math.sqrt(3) * 0.0005,
        "single_atom_0_5A_ideal_rmsd_angstrom": 0.5 / math.sqrt(reference_profile["atom_count"]),
        "defects": defects(reference, predictions),
        "controls": rows,
        "comparison": [
            {"label": label, "native": native, "strict": strict, "count": count}
            for (label, native, strict), count in sorted(comparison_counts.items())
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--matrix", type=Path, required=True)
    args = parser.parse_args()
    output, matrix = map(project_output, (args.output, args.matrix))
    if output == matrix or output.exists() or matrix.exists():
        parser.error("Use distinct, fresh receipt paths")
    result = audit()
    for path in (output, matrix):
        path.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    sources = result["inputs_sha256"]
    with matrix.open("x", encoding="utf-8", newline="") as handle:
        rows = []
        for control in result["controls"]:
            row = control.copy()
            strict = row.pop("strict_v1")
            row["strict_verdict"] = strict["verdict"]
            row["strict_issues"] = ", ".join(strict["issues"])
            row["source_pdb_sha256"] = sources["VALSARTAN.pdb"]
            row["matrix_sha256"] = sources["tran.txt"]
            row["output_hashes_sha256"] = json.dumps(row["output_hashes_sha256"], sort_keys=True)
            rows.append(row)
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Rechecked {len(result['controls'])} frozen controls under {POLICY}")


if __name__ == "__main__":
    main()
