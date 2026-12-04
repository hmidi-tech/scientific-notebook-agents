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
                "required": [
                    "template",
                    "filename",
                    "columns",
                    "group",
                    "cells",
                    "metric",
                    "scientific_relation",
                ],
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
                    "metric": {"type": ["string", "null"]},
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


def build_command(context_path, schema_path, message_path, model, workdir, reasoning="medium"):
    prompt = INSTRUCTIONS + "\n\nCONTEXT:\n" + context_path.read_text(encoding="utf-8")
    command = [
        "codex",
        "exec",
        "--sandbox",
        "read-only",
        "--skip-git-repo-check",
        "--cd",
        str(workdir),
        "-c",
        f'model_reasoning_effort="{reasoning}"',
        # The model's shell inherits only a core, scrubbed environment, so it
        # cannot see repository paths or secret-bearing variables.
        "-c",
        "shell_environment_policy.inherit=core",
        "-c",
        "shell_environment_policy.ignore_default_excludes=false",
        "--output-schema",
        str(schema_path),
        "--output-last-message",
        str(message_path),
    ]
    if model:
        command += ["-c", f"model={model}"]
    command.append(prompt)
    return command


def isolated_env(home):
    """Minimal environment: preserve Codex auth location, drop everything else.

    HOME points at a throwaway directory so any shell the model spawns cannot
    read the real home (``~/.ssh``, ``~/.aws``, ``~/.codex`` beyond auth) or
    repository content. CODEX_HOME still points at the real auth so the
    parent CLI can authenticate without exposing credentials to the model.
    """
    import os

    codex_home = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")
    return {
        "HOME": str(home),
        "CODEX_HOME": codex_home,
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "TERM": os.environ.get("TERM", "dumb"),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
    }


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"recipes": []}))
        return 0
    context_path = Path(sys.argv[1])
    model = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else None
    reasoning = sys.argv[3] if len(sys.argv) > 3 else "medium"
    if reasoning not in ("minimal", "low", "medium"):
        # Never silently escalate to an expensive reasoning mode.
        reasoning = "medium"
    with tempfile.TemporaryDirectory() as tmp:
        schema_path = Path(tmp) / "schema.json"
        schema_path.write_text(json.dumps(RESPONSE_SCHEMA))
        message_path = Path(tmp) / "last.json"
        # Isolated empty workspace AND an isolated HOME: the model's read-only
        # sandbox roots here, and its shell environment cannot reach the real
        # home, repository gold/oracles, or secret-bearing env variables.
        home = Path(tmp) / "home"
        home.mkdir()
        workdir = Path(tmp) / "workspace"
        workdir.mkdir()
        command = build_command(context_path, schema_path, message_path, model, workdir, reasoning)
        result = subprocess.run(
            command,
            capture_output=True,
            timeout=600,
            check=False,
            cwd=workdir,
            env=isolated_env(home),
        )
        if result.returncode != 0 or not message_path.exists():
            # Emit nothing usable; the backend treats this as no proposal.
            # Surface a short diagnostic on stderr without leaking the prompt.
            sys.stderr.write((result.stderr or b"").decode("utf-8", "replace")[-800:])
            print(json.dumps({"recipes": []}))
            return 1
        # The final agent message is the structured object.
        print(message_path.read_text(encoding="utf-8").strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
