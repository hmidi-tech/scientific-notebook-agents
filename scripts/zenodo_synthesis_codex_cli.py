#!/usr/bin/env python3
"""Authorized Codex CLI adapter for unattended factory synthesis.

The factory ModelBackend invokes this with one argument: the path to a
context JSON file (``context_payload`` output). This adapter turns that
context into a bounded, read-only ``codex exec`` call that must return a
structured ``{"recipes": [...]}`` object matching the factory schema, and
prints that object on stdout for the backend to parse.

It makes exactly one Codex call per invocation. The ModelBackend enforces
the inference budget and caches the result, so a resumed run never re-bills.
Run under ``codex exec --sandbox read-only`` so the model cannot write or
reach the network from inside the call.

This adapter is NOT a mock. Running it spends real Codex quota, so the
factory only calls it when launched with an explicit ``--execute-models``
authorization and a positive budget. Without that it is never invoked.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# JSON Schema for the model's final message. Keeps proposals inside the
# factory's supported deterministic templates; the independent oracle and
# Docker reference still gate acceptance downstream.
RESPONSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["recipes"],
    "properties": {
        "recipes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["template", "filename", "columns", "cells"],
                "properties": {
                    "template": {
                        "type": "string",
                        "enum": [
                            "describe",
                            "summary",
                            "correlation",
                            "regression",
                            "paired_error",
                            "binary_metrics",
                            "integration",
                        ],
                    },
                    "metric": {"type": "string"},
                    "filename": {"type": "string"},
                    "columns": {"type": "array", "items": {"type": "string"}},
                    "group": {"type": "array", "items": {"type": "string"}},
                    "cells": {"type": "array", "items": {"type": "integer"}},
                    "scientific_relation": {
                        "type": "string",
                        "enum": [
                            "DERIVED_SUBTASK",
                            "SOURCE_ALGORITHM",
                            "ADAPTED_SOURCE_ALGORITHM",
                        ],
                    },
                },
            },
        }
    },
}

INSTRUCTIONS = """\
You are adapting one scientific Jupyter notebook into reproducible benchmark
tasks. You are given a JSON context: notebook headings, imports, dependency
slices (cell indices and operations), the authorized datasets with their
column schemas, and provenance. Propose zero or more task recipes.

Rules:
- Use ONLY the listed authorized datasets; reference a dataset by its exact
  'filename'. Never invent a dataset or column.
- Choose a supported template and name the numeric columns to summarize and
  any grouping columns, using exact column names from the dataset schema.
- 'cells' must be the source notebook cell indices the computation comes
  from, taken from the dependency slices.
- Do not fabricate results; you only specify what to compute. The grader
  recomputes the answer with an independent oracle.
- Prefer scientifically meaningful summaries over trivial ones.
Return only the structured object described by the output schema.
"""


def build_command(context_path, schema_path, message_path, model, workdir):
    prompt = INSTRUCTIONS + "\n\nCONTEXT:\n" + context_path.read_text(encoding="utf-8")
    command = [
        "codex",
        "exec",
        "--sandbox",
        "read-only",
        "--skip-git-repo-check",
        "--cd",
        str(workdir),
        "--output-schema",
        str(schema_path),
        "--output-last-message",
        str(message_path),
    ]
    if model:
        command += ["-c", f"model={model}"]
    command.append(prompt)
    return command


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"recipes": []}))
        return 0
    context_path = Path(sys.argv[1])
    model = sys.argv[2] if len(sys.argv) > 2 else None
    with tempfile.TemporaryDirectory() as tmp:
        schema_path = Path(tmp) / "schema.json"
        schema_path.write_text(json.dumps(RESPONSE_SCHEMA))
        message_path = Path(tmp) / "last.json"
        # Isolated empty workspace: the model's read-only sandbox roots here,
        # not in the repository, so it cannot read gold programs or oracles.
        workdir = Path(tmp) / "workspace"
        workdir.mkdir()
        command = build_command(context_path, schema_path, message_path, model, workdir)
        result = subprocess.run(command, capture_output=True, timeout=300, check=False, cwd=workdir)
        if result.returncode != 0 or not message_path.exists():
            # Emit nothing usable; the backend treats this as no proposal.
            print(json.dumps({"recipes": []}))
            return 1
        # The final agent message is the structured object.
        print(message_path.read_text(encoding="utf-8").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
