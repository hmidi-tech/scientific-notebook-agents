"""Strict parsers and command planning around inspected upstream contracts."""

import json
import math
import re
import sys
from pathlib import Path


def parse_filter_response(raw: str) -> dict:
    match = re.fullmatch(
        r"#### dummy_data:[ \t]+([01])[ \t]*\n"
        r"#### has_mock:[ \t]+([01])[ \t]*\n"
        r"#### valid:[ \t]+([01])[ \t]*\n"
        r"#### response:[ \t]+([^\r\n]+)",
        "\n".join(raw.strip().splitlines()),
    )
    if match is None or not match[4].strip():
        raise ValueError("Expected exactly four filter lines with binary flags and a reason")
    dummy_data, has_mock, valid = map(int, match.groups()[:3])
    if valid != int(dummy_data == has_mock == 0):
        raise ValueError("Contradictory filter verdict")
    return {
        "dummy_data": dummy_data,
        "has_mock": has_mock,
        "valid": valid,
        "response": match[4].strip(),
    }


def parse_judge_response(raw: str) -> dict:
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {"valid", "reason", "confidence"}:
        raise ValueError("Invalid judge keys")
    if type(data["valid"]) is not bool or not isinstance(data["reason"], str):
        raise ValueError("Judge valid must be boolean and reason text")
    value = data["confidence"]
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("confidence must be finite in [0, 1]")
    return data


def workflow_plan(upstream: Path, matched_tasks: Path, output: Path) -> dict:
    """Only plan; never import or execute upstream (imports may create log files)."""
    task_dirs = sorted(
        p for p in matched_tasks.iterdir() if p.is_dir() and p.name.startswith("task_")
    )
    if not task_dirs:
        raise ValueError("Expected preassembled matched task_* directories, not raw repositories")
    for task in task_dirs:
        if not all((task / name).is_file() for name in ("task_instruction.txt", "gold_program.py")):
            raise ValueError("Matched tasks need task_instruction.txt and gold_program.py")
    script = upstream / "workflow" / "run_d3_creation_workflow.py"
    if not script.is_file():
        raise FileNotFoundError("Pinned upstream workflow driver unavailable")
    return {
        "status": "NOT_RUN",
        "mode": "COMMAND_PLAN_ONLY",
        "prepared_tasks": len(task_dirs),
        "cwd": str(script.parent.resolve()),
        "argv": [
            sys.executable,
            script.name,
            "--input-dir",
            str(matched_tasks.resolve()),
            "--output-dir",
            str(output.absolute()),
            "--filter-workers",
            "1",
            "--exec-workers",
            "1",
            "--judge-workers",
            "1",
            "--eval-workers",
            "1",
        ],
        "stages": [
            {"name": name, "status": "NOT_RUN", "input_count": None, "output_count": None}
            for name in ("filter_preview", "execute_gold", "judge_gold", "generate_eval")
        ],
        "blockers": [
            "Explicit runtime/agent approval",
            "CLI/engine access",
            "Isolated runner",
            "Licenses and matched-task provenance",
            "Review upstream path conventions",
        ],
    }
