"""Small stdlib CLI. Every default operation is local and bounded."""

import argparse
import json
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path

from .corpus.fixtures import create_miniature_database
from .corpus.selection import NotebookCandidate, rank_candidates
from .corpus.sqlite import execute_funnel, inspect_schema
from .d3.manifest import TaskManifest
from .demo import run_demo
from .notebooks.audit import audit_notebook
from .preflight import collect_preflight
from .safety import PROJECT_ROOT, project_output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sna", description="Local scientific reproducibility tools"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("demo", "preflight"):
        command = sub.add_parser(name)
        command.add_argument("--output", type=Path)
    for name in ("inspect-db", "fixture-db", "audit-notebook", "validate-manifest"):
        command = sub.add_parser(name)
        command.add_argument("path", type=Path)
        command.add_argument("--output", type=Path)
    rank = sub.add_parser("rank-notebooks")
    rank.add_argument("path", type=Path)
    rank.add_argument("--output", type=Path)
    funnel = sub.add_parser("funnel")
    funnel.add_argument("path", type=Path)
    funnel.add_argument("--definition", required=True, type=Path)
    funnel.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            result = run_demo()
        elif args.command == "preflight":
            result = collect_preflight(PROJECT_ROOT)
        elif args.command == "inspect-db":
            result = inspect_schema(args.path)
        elif args.command == "fixture-db":
            create_miniature_database(args.path)
            result = {"evidence_type": "SYNTHETIC", "status": "CREATED"}
        elif args.command == "funnel":
            result = execute_funnel(args.path, args.definition)
        elif args.command == "rank-notebooks":
            raw = json.loads(args.path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise ValueError("Notebook candidate JSON must be a list")
            result = rank_candidates([NotebookCandidate(**row) for row in raw])
        elif args.command == "audit-notebook":
            result = audit_notebook(args.path)
        else:
            result = asdict(TaskManifest.load(args.path))
        content = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.output:
            output = project_output(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(content, encoding="utf-8")
        else:
            print(content, end="")
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    return 0
