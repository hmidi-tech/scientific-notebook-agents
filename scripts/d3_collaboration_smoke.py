"""Verify the pinned D3-Gym creation patch offline against a pristine checkout.

This command never calls a model, starts Docker, or executes a gold program.
The source checkout may contain local changes; only its committed pin is cloned.
"""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from scripts import d3_archive_intake as intake
from scripts import zenodo_factory_creation as creation
from scripts import zenodo_task_factory as factory

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/d3_gym/creation_qwen_codex_workflow.patch"
WORKFLOW_FILES = (
    "engine/base_engine.py",
    "engine/claude_cli_engine.py",
    "engine/codex_cli_engine.py",
    "filter_tasks.py",
    "judge_results.py",
    "run_d3_creation_workflow.py",
    "utils/cost_tracking.py",
    "utils/file_utils.py",
    "zenodo_judge_verdict.py",
)


def _run(argv, **kwargs):
    return subprocess.run(argv, check=True, capture_output=True, text=True, timeout=30, **kwargs)


def verify(upstream, archive=None, installed_workflow=None):
    """Return a SYNTHETIC compatibility receipt; perform no scientific work."""
    upstream = Path(upstream).resolve()
    pin = _run(["git", "-C", str(upstream), "rev-parse", "HEAD"]).stdout.strip()
    if pin != factory.batch.D3_PIN:
        raise ValueError("Upstream checkout is not at the pinned D3-Gym revision")
    with tempfile.TemporaryDirectory(prefix="d3-collaboration-smoke-") as temporary:
        clean = Path(temporary) / "D3-Gym"
        _run(["git", "clone", "--quiet", "--local", "--no-hardlinks", str(upstream), str(clean)])
        _run(["git", "-C", str(clean), "checkout", "--quiet", "--detach", pin])
        _run(["git", "-C", str(clean), "apply", "--check", str(PATCH)])
        _run(["git", "-C", str(clean), "apply", str(PATCH)])
        workflow = clean / "workflow"
        creation.revision(workflow)
        creation.strict_judge_patch(workflow)
        command = [sys.executable, str(workflow / "run_d3_creation_workflow.py"), "--help"]
        help_text = _run(command, cwd=workflow).stdout
        for flag in (
            "--filter-backend",
            "--filter-model",
            "--judge-engine",
            "--eval-engine",
            "--start-from",
            "--stop-at",
        ):
            if flag not in help_text:
                raise ValueError(f"Pinned workflow lacks {flag}")
        engine_check = (
            "from engine.base_engine import LLMEngine\n"
            "from engine.claude_cli_engine import ClaudeCliEngine\n"
            "from engine.codex_cli_engine import CodexCliEngine\n"
            "assert isinstance(LLMEngine('claude_cli:qwen3.7-plus').engine, ClaudeCliEngine)\n"
            "assert isinstance(LLMEngine('codex_cli').engine, CodexCliEngine)\n"
            "from zenodo_judge_verdict import extract_final_verdict\n"
            'assert extract_final_verdict(\'{"valid":true,"reason":"SYNTHETIC",'
            '"confidence":1.0}\')["verdict"]["valid"] is True\n'
        )
        _run([sys.executable, "-c", engine_check], cwd=workflow)
        if installed_workflow is not None:
            installed = Path(installed_workflow).resolve()
            for name in WORKFLOW_FILES:
                if (
                    not (installed / name).is_file()
                    or (installed / name).read_bytes() != (workflow / name).read_bytes()
                ):
                    raise ValueError(f"Installed workflow differs from portable patch: {name}")
    result = {
        "status": "PASS_SYNTHETIC_OFFLINE",
        "upstream_commit": pin,
        "patch_sha256": hashlib.sha256(PATCH.read_bytes()).hexdigest(),
        "archive": "NOT_CHECKED",
    }
    if archive is not None:
        inspected = intake.inventory(Path(archive).resolve())
        result["archive"] = {
            "sha256": inspected["archive_sha256"],
            "tasks": inspected["total"],
            "eligible": len(inspected["eligible"]),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--upstream",
        type=Path,
        required=True,
        help="Local D3-Gym Git checkout at the pinned commit",
    )
    parser.add_argument(
        "--archive", type=Path, help="Optionally verify the curator ZIP and intake inventory"
    )
    parser.add_argument(
        "--installed-workflow",
        type=Path,
        help="Optionally compare the installed workflow with the portable patch",
    )
    args = parser.parse_args()
    print(json.dumps(verify(args.upstream, args.archive, args.installed_workflow), sort_keys=True))


if __name__ == "__main__":
    main()
