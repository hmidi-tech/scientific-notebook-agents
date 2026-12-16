"""Prepare one new factory task for the portable four-stage curator workflow.

Only ``run --execute --external-inference-authorized`` can call models or run
the Docker reference. All other actions are offline and do not execute science.
"""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

from scripts import d3_archive_intake as archive
from scripts import d3_collaboration_smoke as smoke
from scripts import zenodo_codex_judge as codex
from scripts import zenodo_factory_creation as creation
from scripts import zenodo_task_factory as factory

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments/runs"
PACKAGE = ROOT / "experiments/zenodo_d3_factory/batch-10"
TASK_ID = "task_zenodo_19673_model_1374bf77b5"
DEFAULT_WORKFLOW = ROOT / "external/D3-Gym-creation/workflow"
DEFAULT_OUTPUT = RUNS / "d3_portable_pilot_19673_v1"
PREVIOUS_RUNS = ("zenodo106_qwen_codex_cli_chatgpt_v1", "d3_archive_2025_qwen_codex_v1")


def source_identity(archive_path):
    """Verify this task's unique ID, package bytes and separate license records."""
    config, _, source = factory.verified_export(PACKAGE, TASK_ID)
    archive_sha = archive.archive_identity(archive_path)
    with ZipFile(archive_path) as stream:
        if any(name.startswith(f"matched_tasks/{TASK_ID}/") for name in stream.namelist()):
            raise ValueError("Pilot task already exists in the curator archive")
    for run in PREVIOUS_RUNS:
        if (RUNS / run / TASK_ID / "creation-state.json").exists():
            raise ValueError("Pilot task was attempted in a previous experiment")
    rights = config["source"]
    notice = rights["code_license"]
    notice_file = PACKAGE / "licenses" / f"{notice['sha256']}.txt"
    if (
        notice.get("archived_spdx") != "mit"
        or notice.get("status") != "NOTICE_ACQUIRED"
        or not notice_file.is_file()
        or factory.batch.sha(notice_file.read_bytes()) != notice["sha256"]
        or not notice_file.read_text().startswith("MIT License\n")
    ):
        raise ValueError("Pilot code license evidence is incomplete")
    data = rights.get("data")
    if (
        not isinstance(data, list)
        or len(data) != 1
        or data[0].get("license") != "MIT"
        or data[0].get("license_url") != notice.get("url")
        or not data[0].get("attribution")
        or not data[0].get("rights_scope")
        or data[0].get("filename") != "native_vol.csv"
    ):
        raise ValueError("Pilot dataset rights evidence is incomplete")
    readiness = factory.read(PACKAGE / "readiness.json")[TASK_ID]
    if readiness.get("state") != "REFERENCE_VALIDATED" or readiness.get("d3_creation") != "NOT_RUN":
        raise ValueError("Pilot source readiness changed")
    return config, source, archive_sha


def condition(workflow):
    prompt = creation.original_judge_prompt(workflow)
    return {
        "mode": "closed",
        "model": codex.MODEL,
        "provider": codex.PROVIDER,
        "endpoint_id": codex.ENDPOINT_ID,
        "prompt_version": "d3-original",
        "prompt_sha256": factory.batch.sha(prompt.encode()),
        "cli_version": codex.VERSION,
    }


def identity(config, archive_sha, workflow):
    return {
        "version": "d3-portable-single-task-v1",
        "task_id": TASK_ID,
        "source_package": str(PACKAGE.relative_to(ROOT)),
        "candidate_sha256": factory.recipe_key(config),
        "archive_sha256": archive_sha,
        "workflow_commit": factory.batch.D3_PIN,
        "workflow_patch_sha256": hashlib.sha256(smoke.PATCH.read_bytes()).hexdigest(),
        "reference_image": factory.batch.IMAGE,
        "filter_model": "qwen3.7-plus",
        "evaluator_model": "qwen3.7-plus",
        "judge_condition": condition(workflow),
    }


def validate_paths(workflow, output):
    workflow = workflow.resolve()
    output = output.resolve()
    if RUNS.resolve() not in output.parents or output in (
        RUNS,
        *(RUNS / name for name in PREVIOUS_RUNS),
    ):
        raise ValueError("Pilot output must be a new directory under experiments/runs")
    creation.revision(workflow)
    creation.strict_judge_patch(workflow)
    return workflow, output


def prepare(config, archive_sha, source, workflow, output):
    expected = identity(config, archive_sha, workflow)
    marker = output / "run-identity.json"
    if output.exists() and any(output.iterdir()) and not marker.is_file():
        raise ValueError("Existing pilot output has no matching identity")
    output.mkdir(parents=True, exist_ok=True)
    if marker.exists():
        if factory.read(marker) != expected:
            raise ValueError("Pilot identity changed")
    else:
        factory.atomic_json(marker, expected)
    target = output / "inputs/matched_tasks" / TASK_ID
    if target.exists():
        factory.batch.checked_payload(config, target)
    else:
        factory.batch.copy_candidate(config, source, target.parent)
    return output / "inputs"


def offline_preflight(workflow):
    """Check local interfaces, CLI versions, image and model configuration."""
    smoke_receipt = smoke.verify(workflow.parent, installed_workflow=workflow)
    result = {
        "workflow_commit": creation.revision(workflow),
        "workflow_patch_sha256": smoke_receipt["patch_sha256"],
        "strict_judge_patch": "PASS",
        "stage_models": {
            "filter": "qwen3.7-plus",
            "reference": "Docker",
            "judge": codex.MODEL,
            "evaluator": "qwen3.7-plus",
        },
    }
    creation.strict_judge_patch(workflow)
    routing = SimpleNamespace(
        backend="claude_cli",
        model="qwen3.7-plus",
        workflow=workflow,
        judge_mode="closed",
        judge_provider=codex.PROVIDER,
        judge_model=codex.MODEL,
        model_timeout=240,
    )
    state = {
        "task_id": TASK_ID,
        "reference": {"directory": "/SYNTHETIC-reference"},
        "judge": {"directory": "/SYNTHETIC-judge", "input_sha256": "SYNTHETIC"},
    }
    commands = {
        stage: creation.stage_command(
            stage, Path("/SYNTHETIC-task"), Path("/SYNTHETIC-attempt"), routing, state
        )
        for stage in ("filter", "judge", "evaluator")
    }
    if (
        commands["filter"][-2:] != ["--filter-model", "qwen3.7-plus"]
        or "codex_cli_chatgpt" not in commands["judge"]
        or "gpt-6-sol" not in commands["judge"]
        or "claude_cli:qwen3.7-plus" not in commands["evaluator"]
    ):
        raise ValueError("Stage model routing differs from the pilot contract")
    result["claude_cli"] = subprocess.run(
        ["claude", "--version"], capture_output=True, text=True, timeout=10, check=True
    ).stdout.strip()
    result["codex_cli"] = subprocess.run(
        [str(codex.cli_path()), "--version"], capture_output=True, text=True, timeout=10, check=True
    ).stdout.strip()
    codex.preflight(ROOT)
    result["codex_isolation"] = "PASS"
    result["docker_image"] = archive.reference_image()
    result["qwen_auth_token_present"] = bool(os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    result["qwen_endpoint_present"] = bool(os.environ.get("ANTHROPIC_BASE_URL"))
    return result


def verify(output, config):
    """Check receipts and generated files without running any stage."""
    record = output / TASK_ID / "creation-state.json"
    if not record.is_file():
        return {
            "task_id": TASK_ID,
            "stages": {stage: "NOT_RUN" for stage in creation.STAGES},
            "evaluator_files": "NOT_RUN",
        }
    state = factory.read(record)
    statuses = {stage: state.get(stage, {}).get("state", "NOT_RUN") for stage in creation.STAGES}
    if state.get("task_id") != TASK_ID or state.get("candidate_sha256") != factory.recipe_key(
        config
    ):
        raise ValueError("Pilot state identity differs")
    if any(status != "PASS" for status in statuses.values()):
        return {"task_id": TASK_ID, "stages": statuses, "evaluator_files": "NOT_RUN"}
    archive.verify_reference(config, state["reference"]["directory"])
    judge = Path(state["judge"]["directory"]) / "step3_validated"
    verdict_path = judge / "logs" / f"{TASK_ID}_judge.json"
    verdict = factory.read(verdict_path)
    provenance = factory.read(judge / "validation-provenance.json")
    if (
        set(verdict) != {"task", "valid", "reason", "confidence"}
        or verdict["task"] != TASK_ID
        or verdict["valid"] is not True
        or factory.batch.sha(verdict_path.read_bytes()) != state["judge"].get("verdict_sha256")
        or provenance.get("verdict") != "PASS"
        or provenance.get("judge_provider") != codex.PROVIDER
        or provenance.get("judge_model") != codex.MODEL
    ):
        raise ValueError("Pilot Judge receipt is not a sanitized Codex PASS")
    stage = state["evaluator"]
    final = Path(stage["directory"]) / "step4_final" / TASK_ID / "eval_script.py"
    raw = Path(stage["raw_evaluator"])
    expected = stage["raw_evaluator_sha256"]
    if (
        not raw.is_file()
        or not final.is_file()
        or raw.is_symlink()
        or final.is_symlink()
        or not 0 < raw.stat().st_size <= 65_536
        or any(hashlib.sha256(path.read_bytes()).hexdigest() != expected for path in (raw, final))
        or stage.get("judge_verdict_sha256") != state["judge"].get("verdict_sha256")
    ):
        raise ValueError("Pilot evaluator artifact differs from Stage 4 receipt")
    return {
        "task_id": TASK_ID,
        "stages": statuses,
        "evaluator_sha256": expected,
        "evaluator_files": "VERIFIED",
        "independent_evaluator_validation": "NOT_RUN",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "prepare", "run", "verify"))
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW)
    parser.add_argument("--archive", type=Path, default=archive.ARCHIVE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--model-timeout", type=int, default=240)
    parser.add_argument("--execution-seconds", type=int, default=40)
    parser.add_argument("--inference-budget", type=int, default=4)
    parser.add_argument("--judge-budget", type=int, default=1)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--external-inference-authorized", action="store_true")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    config, source, archive_sha = source_identity(args.archive.resolve())
    workflow, output = validate_paths(args.workflow, args.output)
    if args.action == "check":
        print(
            json.dumps(
                {
                    "task_id": TASK_ID,
                    "source_status": "REFERENCE_VALIDATED",
                    "archive_overlap": False,
                    "previous_run_overlap": False,
                    "offline_preflight": offline_preflight(workflow),
                }
            )
        )
        return
    if args.action == "verify":
        print(json.dumps(verify(output, config)))
        return
    if args.action == "run" and not args.execute:
        print(
            json.dumps(
                {
                    "task_id": TASK_ID,
                    "status": "NOT_RUN",
                    "maximum_model_calls": 4,
                    "output": str(output),
                }
            )
        )
        return
    if args.action == "run":
        if not args.external_inference_authorized:
            raise ValueError("Live run requires explicit external inference authorization")
        if (
            not 4 <= args.inference_budget <= 20
            or not 1 <= args.judge_budget <= 5
            or not 31 <= args.model_timeout <= 240
            or not 1 <= args.execution_seconds <= 60
        ):
            raise ValueError("Pilot budgets or timeouts are outside approved bounds")
        preflight = offline_preflight(workflow)
        if not preflight["qwen_auth_token_present"] or not preflight["qwen_endpoint_present"]:
            raise ValueError("Qwen CLI authentication configuration is absent")
    inputs = prepare(config, archive_sha, source, workflow, output)
    if args.action == "prepare":
        print(
            json.dumps(
                {
                    "task_id": TASK_ID,
                    "status": "PREPARED",
                    "output": str(output),
                    "source_bytes": sum(item["bytes"] for item in config["files"].values()),
                }
            )
        )
        return
    settings = SimpleNamespace(
        backend="claude_cli",
        model="qwen3.7-plus",
        workflow=workflow,
        judge_mode="closed",
        judge_model=codex.MODEL,
        judge_provider=codex.PROVIDER,
        judge_condition=condition(workflow),
        judge_inference_budget=args.judge_budget,
        closed_cache=output / "codex_cache",
        reference_baseline=None,
        execute_models=True,
        creation_only=True,
        reviewed_evaluators=None,
        retry_failed=args.retry_failed,
        inference_budget=args.inference_budget,
        execution_seconds=args.execution_seconds,
        model_timeout=args.model_timeout,
        prepared_inputs=inputs,
        archive_intake=True,
        intake_configs={TASK_ID: config},
    )
    state = creation.create_task(ROOT, output, TASK_ID, settings)
    print(
        json.dumps(
            {"task_id": TASK_ID, **{stage: state[stage]["state"] for stage in creation.STAGES}}
        )
    )


if __name__ == "__main__":
    main()
