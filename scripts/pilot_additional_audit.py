"""Summarize task_88/task_290 image inputs as data; execute no upstream code."""

import argparse
import ast
import hashlib
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(root) or output.exists():
        raise ValueError("Fresh project-local output required")
    records = []
    for task_id in (88, 290):
        inspection = json.loads(
            (root / f"reports/task95-20261118/image{task_id}-inspection-v1.json").read_text()
        )
        paths = {name: root / item["local_path"] for name, item in inspection["files"].items()}
        for name, path in paths.items():
            if hashlib.sha256(path.read_bytes()).hexdigest() != inspection["files"][name]["sha256"]:
                raise ValueError("Image input hash changed")
        metadata = json.loads((root / f"data/raw/pilot-20261117/task_{task_id}.json").read_text())
        source = paths["eval_script.py"].read_text()
        record = {
            "task_id": f"task_{task_id}",
            "evidence_type": "STATIC_SOURCE_INSPECTION",
            "image": inspection["image"],
            "local_image_bytes": inspection["image_inspection"]["Size"],
            "files": inspection["files"],
            "evaluator_byte_match": source == metadata["eval_script"],
            "evaluator_ast_match": ast.dump(ast.parse(source))
            == ast.dump(ast.parse(metadata["eval_script"])),
            "instruction_byte_match": paths["task_instruction.txt"].read_text()
            == metadata["task_instruction"],
            "native_execution": "NOT_RUN",
            "human_review": "NOT_RUN",
            "data_rights": "UNKNOWN",
            "image_container_started": False,
        }
        if task_id == 88:
            entries, header, sequence = [], None, []
            for line in paths["Mycoplasma_hyopneumoniae_small.faa"].read_text().splitlines():
                if line.startswith(">"):
                    if header is not None:
                        entries.append((header, "".join(sequence)))
                    header, sequence = line[1:], []
                else:
                    sequence.append(line.strip())
            if header is not None:
                entries.append((header, "".join(sequence)))
            record["input_validation"] = {
                "records": len(entries),
                "unique_full_headers": len({h for h, _ in entries}),
                "empty_sequences": sum(not s for _, s in entries),
                "sequence_length_min": min(len(s) for _, s in entries),
                "sequence_length_max": max(len(s) for _, s in entries),
                "ensembl_gene_tag_records": sum(
                    bool(re.search(r"gene[:=]", h)) for h, _ in entries
                ),
                "isoform_marker_records": sum("isoform" in h.lower() for h, _ in entries),
                "nonstandard_amino_acid_characters": sorted(
                    set("".join(s for _, s in entries))
                    - set("ACDEFGHIKLMNPQRSTVWXYZBJOUacdefghiklmnpqrstvwxyzbjou*-")
                ),
            }
            record["limitation"] = (
                "One identified input; gene grouping, inventory completeness and biological "
                "adequacy need review. No native control executed."
            )
        else:
            summaries = {}
            for name, width in (("de_borders.txt", 2), ("temp_obs.txt", 4)):
                rows = [
                    list(map(float, line.split()))
                    for line in paths[name].read_text().splitlines()
                    if line.strip() and not line.startswith("#")
                ]
                summaries[name] = {
                    "shape": [len(rows), width],
                    "all_rows_expected_width": all(len(row) == width for row in rows),
                    "finite": all(math.isfinite(v) for row in rows for v in row),
                    "column_minima": [min(row[j] for row in rows) for j in range(width)],
                    "column_maxima": [max(row[j] for row in rows) for j in range(width)],
                }
            record["input_validation"] = summaries
            record["limitation"] = (
                "Observation header labels id, lat, lon, temp; border order inferred lon/lat "
                "from ranges. Date, temperature units, datum, rights and native grid behavior "
                "remain unvalidated."
            )
        records.append(record)
    result = {
        "created_utc": datetime.now(UTC).isoformat(),
        "evidence_type": "STATIC_SOURCE_INSPECTION",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "authorization": "User approved both immutable downloads for stopped inspection only",
        "tasks": records,
    }
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    for record in records:
        print(record["task_id"], json.dumps(record["input_validation"]))


if __name__ == "__main__":
    main()
