#!/usr/bin/env python3
"""Inspect an available real database; report a blocker without inventing its schema."""

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from scientific_notebook_agents.corpus.sqlite import inspect_schema  # noqa: E402
from scientific_notebook_agents.safety import project_output  # noqa: E402


def inspect_available_database(path: Path) -> dict:
    result = {
        "implementation_status": "IMPLEMENTED",
        "schema_inspection_status": "NOT_RUN",
        "funnel_status": "NOT_RUN",
        "schema": None,
        "error_category": None,
    }
    try:
        if path.is_symlink():
            raise ValueError("Database symlink requires explicit provenance review")
        result["schema"] = inspect_schema(path)
        result["schema_inspection_status"] = "INSPECTED"
        result["definition_requirements"] = [
            "definition_id",
            "definition_version",
            "schema_sha256",
            "database_provenance_url",
            "stages with documented notebook_id SQL and denominators",
        ]
        result["next_action"] = "Review the observed schema before writing versioned corpus SQL"
    except FileNotFoundError:
        result.update(
            schema_inspection_status="BLOCKED",
            error_category="MISSING_DATABASE",
            next_action="Provide approved data/raw/db.sqlite; no download was attempted",
        )
    except (ValueError, OSError, sqlite3.Error) as exc:
        result.update(schema_inspection_status="BLOCKED", error_category=type(exc).__name__)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "data/raw/db.sqlite")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/corpus_readiness.json")
    args = parser.parse_args()
    result = inspect_available_database(args.database)
    result["database_path"] = str(args.database)
    if result["schema"] is not None:
        result["schema_receipt_sha256"] = hashlib.sha256(
            json.dumps(result["schema"], sort_keys=True).encode()
        ).hexdigest()
    output = project_output(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["schema"] is not None else 2


if __name__ == "__main__":
    raise SystemExit(main())
