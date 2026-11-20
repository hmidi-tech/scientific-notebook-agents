"""Audit Task 88 header grouping without emitting sequences or running upstream code."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scientific_notebook_agents.safety import contained, project_output  # noqa: E402

INSPECTION = ROOT / "reports/task95-20261118/additional-tasks-v1.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = project_output(parser.parse_args().output)
    manifest = INSPECTION.read_bytes()
    task = next(row for row in json.loads(manifest)["tasks"] if row["task_id"] == "task_88")
    observed = task["files"]["Mycoplasma_hyopneumoniae_small.faa"]
    data = contained(ROOT, observed["local_path"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != observed["sha256"]:
        raise ValueError("FASTA differs from stopped-image receipt")
    text = data.decode("ascii")
    if not text.startswith(">"):
        raise ValueError("Expected a FASTA header before sequences")
    headers = []
    accessions = []
    by_description = defaultdict(list)
    for record in re.split(r"(?m)^>", text)[1:]:
        header, _, remainder = record.partition("\n")
        accession, description = header.split(maxsplit=1)
        sequence = "".join(remainder.split())
        if not sequence:
            raise ValueError("Empty sequence in audited FASTA")
        headers.append(header)
        accessions.append(accession)
        by_description[description].append(hashlib.sha256(sequence.encode("ascii")).hexdigest())
    groups = tuple(by_description.values())
    result = {
        "evidence_type": "STATIC_SOURCE_INSPECTION",
        "created_utc": datetime.now(UTC).isoformat(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "inspection_receipt_sha256": hashlib.sha256(manifest).hexdigest(),
        "fasta_sha256": observed["sha256"],
        "native_evaluator_sha256": task["files"]["eval_script.py"]["sha256"],
        "image": task["image"],
        "records": len(headers),
        "unique_header_tokens": len(set(accessions)),
        "ncbi_gi_style_headers": sum(bool(re.match(r"gi\|[0-9]+\|", a)) for a in accessions),
        "ensembl_gene_tags": sum(bool(re.search(r"\bgene[:=]", h, re.I)) for h in headers),
        "explicit_isoform_or_transcript_variant": sum(
            bool(re.search(r"\b(?:isoform|transcript variant)\b", h, re.I)) for h in headers
        ),
        "distinct_descriptions_without_accession": len(groups),
        "description_group_size_histogram": dict(sorted(Counter(map(len, groups)).items())),
        "repeated_descriptions_with_distinct_sequences": sum(len(set(g)) > 1 for g in groups),
        "largest_group": {
            "records": max(map(len, groups)),
            "distinct_sequences": len(set(max(groups, key=len))),
        },
        "gene_identity_verification": "BLOCKED: no transcript-to-gene mapping for this input",
        "complete_input_inventory": "UNVERIFIED: one identified image file",
        "decision": "Exclude from longest-isoform scoring pending input and grouping review",
        "native_evaluation": "NOT_RUN",
        "human_scientific_review": "NOT_RUN",
    }
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Audited {len(headers)} headers; {len(groups)} distinct descriptions")


if __name__ == "__main__":
    main()
