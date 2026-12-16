"""Compare the 1,958-task D3-Gym creation export with the frozen 1,064-task union.

The creation export (``d3_creation_1958_combined.zip``) holds the tasks that
passed all four D3-Gym creation stages in the team's two creation runs
(filter, reference execution, judge, evaluator generation). It is private
curator material: it contains reference programs and generated evaluators.
This script reads it through ``zipfile`` without extracting or executing
anything, parses programs with ``ast`` only, and writes aggregate counts to
``paper/data/creation_audit.json`` (no instructions, programs or outputs).

Both collections are measured with the same functions as the union audit
(``scientific_notebook_agents.corpus_diversity``): normalized instruction
hash, reference-program bytes, program skeleton (canonical AST without
literals) and the declared analysis label from ``computation.json``. Expected
counts at equal budgets use the exact rarefaction formula, so no random seed
is involved.

Usage::

    python scripts/paper_creation_audit.py \\
        --creation-zip <d3_creation_1958_combined.zip> \\
        --handoff <dir with evidence-ledger.PRIVATE.csv> \\
        --union <dir with matched_tasks/>

Runs no task code and makes no network or model calls.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from scientific_notebook_agents.corpus_diversity import (  # noqa: E402
    concentration,
    expected_richness,
    method_signature,
    normalized_program_hash,
    normalized_text_hash,
)

CREATION_SHA256 = "2737967b4d244a24be82ab67114d9fdf7973fba416eb4c230f5ffa5b5e367dfb"
OUT = ROOT / "paper" / "data" / "creation_audit.json"
BUDGETS = (100, 400, 1000)
UNITS = ("instruction_hash", "program_bytes", "program_skeleton", "analysis", "dataset")


def source_group(task_id: str) -> str:
    """Source of a creation task, read from its identifier."""
    match = re.match(r"task_noaa_([a-z]+)_", task_id)
    if match:
        return f"noaa_{match.group(1)}"
    if task_id.startswith("task_zenodo_8276087_"):
        return "zenodo_8276087"
    if task_id.startswith("task_zenodo_"):
        return "zenodo_other"
    return "other"


def source_record(task_id: str) -> str:
    """Notebook or data record behind a task (NOAA tasks share one product per field)."""
    match = re.match(r"task_zenodo_(\d+)_", task_id)
    if match:
        return f"zenodo:{match.group(1)}"
    return source_group(task_id)


def skeleton_or_unparseable(source: str) -> str:
    """Program skeleton, or ``UNPARSEABLE`` when the file is not valid Python."""
    try:
        return normalized_program_hash(source, abstract_constants=True)
    except SyntaxError:
        return "UNPARSEABLE"


def load_creation(zip_path: Path) -> list[dict]:
    """One row of hashed units per task directory in the creation export."""
    with zipfile.ZipFile(zip_path) as archive:
        members = [m for m in archive.namelist() if not m.endswith("/")]
        by_task: dict[str, dict[str, str]] = {}
        for member in members:
            parts = member.split("/", 2)
            if len(parts) == 3 and parts[1].startswith("task_"):
                by_task.setdefault(parts[1], {})[parts[2]] = member
        rows = []
        for task_id, files in sorted(by_task.items()):
            program = archive.read(files["gold_program.py"]).decode("utf-8")
            evaluator = archive.read(files["eval_script.py"]).decode("utf-8")
            instruction = archive.read(files["task_instruction.txt"]).decode("utf-8")
            computation = None
            if "computation.json" in files:
                computation = json.loads(archive.read(files["computation.json"]))
            dataset = hashlib.sha256()
            for name in sorted(f for f in files if f.startswith("benchmark/datasets/")):
                dataset.update(name.encode() + b"\0" + archive.read(files[name]))
            rows.append(
                {
                    "task_id": task_id,
                    "group": source_group(task_id),
                    "record": source_record(task_id),
                    "instruction_hash": normalized_text_hash(instruction),
                    "program_bytes": hashlib.sha256(program.encode()).hexdigest(),
                    "program_skeleton": normalized_program_hash(program, abstract_constants=True),
                    "evaluator_bytes": hashlib.sha256(evaluator.encode()).hexdigest(),
                    "evaluator_skeleton": skeleton_or_unparseable(evaluator),
                    "analysis": method_signature(computation, "creation", task_id),
                    "dataset": dataset.hexdigest(),
                }
            )
    return rows


def unit_counts(rows: list[dict], units=UNITS) -> dict:
    return {"tasks": len(rows), **{u: len({r[u] for r in rows}) for u in units}}


def expected_at_budgets(rows: list[dict], unit: str) -> dict:
    sizes = list(Counter(r[unit] for r in rows).values())
    return {str(k): round(expected_richness(sizes, k), 2) for k in BUDGETS if k <= len(rows)}


def abundance(rows: list[dict]) -> list[int]:
    """Tasks per program skeleton, largest first (counts only, no labels)."""
    return sorted(Counter(r["program_skeleton"] for r in rows).values(), reverse=True)


def audit(creation: list[dict], union: list[dict]) -> dict:
    groups = sorted({r["group"] for r in creation})
    overlap = {
        unit: len({r[unit] for r in creation} & {t[unit] for t in union})
        for unit in ("instruction_hash", "program_bytes", "program_skeleton")
    }
    shared_skeleton_tasks = {
        "creation": sum(
            r["program_skeleton"] in {t["program_skeleton"] for t in union} for r in creation
        ),
        "union": sum(
            t["program_skeleton"] in {r["program_skeleton"] for r in creation} for t in union
        ),
    }
    return {
        "status": "MEASURED_IN_THIS_RUN",
        "source": {
            "creation_zip_sha256": CREATION_SHA256,
            "script": "scripts/paper_creation_audit.py",
            "note": (
                "Static analysis only. Stage-4 PASS means the four creation stages "
                "completed; generated evaluators were not independently validated."
            ),
        },
        "creation": {
            "ALL": {
                **unit_counts(creation, (*UNITS, "evaluator_bytes", "evaluator_skeleton")),
                "records": len({r["record"] for r in creation}),
            },
            **{
                g: {
                    **unit_counts([r for r in creation if r["group"] == g]),
                    "records": len({r["record"] for r in creation if r["group"] == g}),
                }
                for g in groups
            },
            "unparseable_evaluators": sum(
                r["evaluator_skeleton"] == "UNPARSEABLE" for r in creation
            ),
            "unparseable_evaluators_by_group": dict(
                Counter(r["group"] for r in creation if r["evaluator_skeleton"] == "UNPARSEABLE")
            ),
            "unlabelled_tasks": sum(r["analysis"].startswith("unlabelled:") for r in creation),
            "labelled_analyses": len(
                {r["analysis"] for r in creation if not r["analysis"].startswith("unlabelled:")}
            ),
            "noaa_labelled_analyses": len(
                {r["analysis"] for r in creation if r["group"].startswith("noaa_")}
            ),
            "battery_labelled_analyses": len(
                {r["analysis"] for r in creation if r["group"] == "zenodo_8276087"}
            ),
            "skeleton_concentration": concentration([r["program_skeleton"] for r in creation]),
            "expected_skeletons": expected_at_budgets(creation, "program_skeleton"),
            "skeleton_abundance": abundance(creation),
        },
        "union": {
            "ALL": unit_counts(union, ("instruction_hash", "program_bytes", "program_skeleton")),
            "skeleton_concentration": concentration([t["program_skeleton"] for t in union]),
            "expected_skeletons": expected_at_budgets(union, "program_skeleton"),
            "skeleton_abundance": abundance(union),
        },
        "overlap_distinct_units": overlap,
        "tasks_with_a_skeleton_in_the_other_collection": shared_skeleton_tasks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--creation-zip", type=Path, required=True)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--union", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()

    digest = hashlib.sha256()
    with args.creation_zip.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 23), b""):
            digest.update(block)
    if digest.hexdigest() != CREATION_SHA256:
        raise SystemExit(f"creation export SHA-256 mismatch: {digest.hexdigest()}")

    from paper_union_audit import load_tasks

    result = audit(load_creation(args.creation_zip), load_tasks(args.handoff, args.union))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("creation", "union")}, indent=1)[:4000])


if __name__ == "__main__":
    main()
