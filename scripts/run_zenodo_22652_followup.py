#!/usr/bin/env python3
"""Prepare the Zenodo 22652 curator handoff and exercise pinned Stages 3 and 4."""

import argparse
import ast
import builtins
import contextlib
import hashlib
import json
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / "src")]

from scientific_notebook_agents.d3.workflow import (  # noqa: E402
    parse_filter_response,
    parse_judge_response,
)
from scientific_notebook_agents.safety import contained  # noqa: E402
from scripts.prepare_zenodo_22652_d3 import (  # noqa: E402
    D3_PIN,
    PILOT,
    PREDICTION,
    ROOT,
    TASK,
    unique_object,
    verify_prediction,
    write_json,
)
from scripts.prepare_zenodo_22652_stage1 import (  # noqa: E402
    APPROVED_SHA256,
    CANDIDATE_FILES,
    read_reviewed_candidate,
)
from scripts.run_zenodo_22652_pinned_stage1 import (  # noqa: E402
    ENVELOPE_SHA256,
    FILTER_SHA256,
    check_preview,
    pinned_source,
    private_path,
)
from scripts.stage1_zenodo_22652_api import (  # noqa: E402
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    OPENAI_ENDPOINT,
    OPENAI_MODEL,
    decode_stage1_completion,
)

ARCHIVE = ROOT / "experiments/runs/zenodo_22652_stage2_docker_01"
CODEX_RUN = ROOT / "experiments/runs/zenodo_22652_stage1_codex_01"
CODEX_RECEIPT_SHA256 = "107e50525bff554a0ffa586b354020fda46c949dc1b21bcbbd6ad65e4f3375af"
CODEX_TRANSPORT = "codex_cli_chatgpt"
CODEX_MODEL = "gpt-6.2-sol"
GENERATED_PREVIEW = "dataset_previews/kinematics.json.preview.txt"
ARCHIVE_RECEIPT = "stage2_rehearsal.json"
ARCHIVE_SHA256 = "d025f0f9e51ff7cdc2bc5ef82e7a63e8e43376b4b8b057769d28ab3cd296dc23"
REFERENCE_SHA256 = "e2c8f62fbe2b90ba13dea07f2f285e45d64e8f3b77025610d953e0cf08ac11bb"
GOLD_RESULT = Path("benchmark/eval_programs/gold_results/kinematics.json")
JUDGE_PATH = "workflow/judge_results.py"
EVALUATOR_PATH = "workflow/generate_eval_scripts.py"
UTILS_PATH = "workflow/utils/file_utils.py"
SOURCE_HASHES = {
    JUDGE_PATH: "03608be0d908b7b703e2fd8b56fb9990d7128efc1f2e32a9d6508712769b66fc",
    EVALUATOR_PATH: "5ec7fb589243edd7b4694db5db8a66f1055a52c054744481981fb1d141762e0e",
    UTILS_PATH: "31b4490e22e7585be72a6a0e8f995f86cb9885170a73864f25f9d62e8ee1c814",
}
STAGE2_FILES = {PREDICTION.as_posix(), GOLD_RESULT.as_posix()}
DISCLOSURE_FILES = ("task_instruction.txt", "kinematics_preview.txt", *sorted(STAGE2_FILES))


def artifact(root: Path, name: str, *, limit: int, expected: str) -> bytes:
    path = contained(root, name, must_exist=False)
    if not path.is_file():
        raise ValueError(f"Expected a regular artifact at {name}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit or hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Artifact size or SHA-256 hash mismatch at {name}")
    return data


def read_verified_reference(candidate_hashes: dict) -> bytes:
    """Read the pinned standalone receipt and identical 605-byte verified output."""
    archive = private_path(ARCHIVE)
    receipt = json.loads(
        artifact(archive, ARCHIVE_RECEIPT, limit=32_768, expected=ARCHIVE_SHA256),
        object_pairs_hook=unique_object,
    )
    verified = receipt["verification"]
    if (
        receipt["task"] != TASK
        or receipt["candidate_sha256sum_index"] != APPROVED_SHA256
        or receipt["candidate_file_hashes_sha256"] != candidate_hashes
        or receipt["rehearsal_status"] != "PASS"
        or receipt["container_exit_code"] != 0
        or receipt["container_absent"] is not True
        or receipt["output_sha256"] != REFERENCE_SHA256
        or receipt["output_bytes"] != 605
        or (receipt["atol"], receipt["rtol"]) != (1e-12, 1e-12)
        or verified["passed"] is not True
        or any(
            verified[check]["passed"] is not True
            or verified[check]["compared_values"] != 15
            or verified[check]["max_absolute_error"] != 0.0
            for check in ("analytical", "archived")
        )
    ):
        raise ValueError("Archived Stage 2 receipt does not verify the accepted candidate")
    reference = artifact(
        archive, PREDICTION.as_posix(), limit=receipt["output_bytes"], expected=REFERENCE_SHA256
    )
    if len(reference) != 605:
        raise ValueError("Archived output byte count differs from receipt")
    protocol = artifact(PILOT, "protocol.json", limit=32_768, expected=receipt["protocol_sha256"])
    artifact(PILOT, "verify.py", limit=65_536, expected=receipt["oracle_sha256"])
    if not verify_prediction(archive / PREDICTION, json.loads(protocol))["passed"]:
        raise ValueError("Archived bytes failed an independent oracle comparison")
    return reference


def materialize_reference(output: Path, files: dict, reference: bytes) -> Path:
    """Write a fresh curator-only task with the two required native result paths."""
    output = private_path(output)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    task = output / "step2_executed" / TASK
    payloads = {**files, **dict.fromkeys(STAGE2_FILES, reference)}
    copy_verified_files(task, payloads)
    return task


def copy_verified_files(task: Path, payloads: dict[str, bytes]) -> None:
    """Materialize only the bytes that have already passed source checks."""
    for name, data in payloads.items():
        path = task / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        artifact(task, name, limit=len(data), expected=hashlib.sha256(data).hexdigest())


def verify_direct_api_stage1(stage1_run: Path, receipt: dict) -> tuple[dict, dict]:
    expected = {
        "evidence_type": "TESTED_REAL",
        "real_stage1_status": "TESTED_REAL",
        "outcome": "ACCEPTED",
        "transport": "direct_programmatic_api",
        "endpoint": OPENAI_ENDPOINT,
        "model": OPENAI_MODEL,
        "d3_gym_commit": D3_PIN,
        "filter_source_sha256": FILTER_SHA256,
        "envelope_sha256": ENVELOPE_SHA256,
        "candidate_sha256sum_index": APPROVED_SHA256,
        "filter_valid": 1,
        "external_model_requests_attempted": 1,
    }
    if any(receipt.get(key) != value for key, value in expected.items()):
        raise ValueError("Handoff requires real Stage 1 acceptance on the reviewed candidate")
    return verify_accepted_stage1_artifacts(stage1_run, receipt)


def check_generated_preview(files: dict) -> None:
    dataset = "datasets/kinematics.json"
    lines = files[GENERATED_PREVIEW].decode("utf-8").splitlines()
    if (
        len(lines) < 3
        or lines[0] != f"[START Preview of {dataset}]"
        or lines[-1] != f"[END Preview of {dataset}]"
        or json.loads("\n".join(lines[1:-1]), object_pairs_hook=unique_object)
        != json.loads(files[dataset], object_pairs_hook=unique_object)
    ):
        raise ValueError("Generated preview differs from the complete scientific input")


def verify_codex_stage1(stage1_run: Path, receipt: dict, checksum: str) -> tuple[dict, dict]:
    """Verify the pinned pilot receipt in its original CLI transport schema."""
    expected = {
        "evidence_type": "REAL_ATTEMPT",
        "outcome": "ACCEPTED",
        "transport": CODEX_TRANSPORT,
        "authentication": "ChatGPT",
        "model": CODEX_MODEL,
        "d3_gym_commit": D3_PIN,
        "patch_sha256": "f16eb92507a9733b8015fbed6f6cd268dfda93e68772389dc371a719ce2cb7d2",
        "patched_prompt_sha256": "9eec4243b7dae3228c5af506c492183979c22d087dc6212809adb54835783b70",
        "candidate_sha256sum_index": APPROVED_SHA256,
        "cli_launches_attempted": 1,
        "driver_exit_code": 0,
        "cli_exit_code": 0,
        "max_cli_invocations": 1,
        "cli_timeout_seconds": 300,
    }
    if checksum != CODEX_RECEIPT_SHA256 or any(
        type(receipt.get(key)) is not type(value) or receipt.get(key) != value
        for key, value in expected.items()
    ):
        raise ValueError("Handoff requires the authentic accepted Codex Stage 1 receipt")
    capture = {
        name: artifact(stage1_run, f"capture/{name}", limit=262_144, expected=sha)
        for name, sha in receipt["artifact_sha256"].items()
    }
    raw = capture["final.txt"]
    verdict = parse_filter_response(raw.decode("utf-8"))
    if (
        hashlib.sha256(raw).hexdigest() != receipt["response_sha256"]
        or verdict["valid"] != 1
        or verdict != receipt["verdict"]
    ):
        raise ValueError("Raw Codex Stage 1 response disagrees with the accepted verdict")
    events = [json.loads(line) for line in capture["events.jsonl"].splitlines()]
    last_messages = [
        event["item"]["text"]
        for event in events
        if event["type"] == "item.completed" and event["item"]["type"] == "agent_message"
    ]
    invocation = json.loads(capture["cli_invocation.json"])
    completion = json.loads(capture["completion.json"])
    if (
        invocation["argv"] != receipt["codex_argv"]
        or invocation["prompt_sha256"] != receipt["patched_prompt_sha256"]
        or any(
            completion.get(k) != receipt.get(k)
            for k in (
                "outcome",
                "verdict",
                "cli_exit_code",
                "response_sha256",
                "preview_sha256",
                "cli_usage",
            )
        )
        or not last_messages
        or last_messages[-1].strip() != raw.decode("utf-8").strip()
        or sum(event["type"] == "turn.completed" for event in events) != 1
        or sum(event["type"] == "turn.started" for event in events) != 1
        or events[-1]["usage"] != receipt["cli_usage"]
    ):
        raise ValueError("Codex Stage 1 invocation or event evidence disagrees with the receipt")
    summary = json.loads(
        artifact(stage1_run, receipt["summary"], limit=32_768, expected=receipt["summary_sha256"]),
        object_pairs_hook=unique_object,
    )
    (result,) = summary["results"]
    if (summary["total_tasks"], summary["valid"], summary["invalid"]) != (1, 1, 0) or (
        result["task"],
        result["valid"],
        result["filter_result"],
        result["error"],
    ) != (TASK, True, verdict, None):
        raise ValueError("Pinned Stage 1 summary does not match the accepted Codex result")
    hashes = receipt["candidate_sha256"]
    index = "".join(f"{hashes[name]}  {name}\n" for name in CANDIDATE_FILES).encode()
    if set(hashes) != set(CANDIDATE_FILES) or hashlib.sha256(index).hexdigest() != APPROVED_SHA256:
        raise ValueError("Candidate SHA-256 index is not the reviewed input")
    files = {}
    for folder in ("matched_tasks", "step1_filtered"):
        task = contained(stage1_run, f"{folder}/{TASK}")
        files = {
            name: artifact(task, name, limit=16_384, expected=sha)
            for name, sha in (hashes | {GENERATED_PREVIEW: receipt["preview_sha256"]}).items()
        }
        actual = {
            p.relative_to(task).as_posix()
            for p in task.rglob("*")
            if p.is_symlink() or not p.is_dir()
        }
        if actual != set(files):
            raise ValueError("Unexpected files in the recorded Stage 1 task")
        check_preview(files)
        check_generated_preview(files)
    for name, sha in receipt["workflow_sha256"].items():
        artifact(stage1_run, f"pinned/workflow/{name}", limit=262_144, expected=sha)
    return files, hashes


def build_handoff(stage1_run: Path, stage1_sha256: str, output: Path) -> dict:
    """Require recorded real acceptance before reusing the frozen Stage 2 result."""
    stage1_run = private_path(stage1_run)
    output = private_path(output)
    if output.is_relative_to(stage1_run) or output.is_relative_to(ARCHIVE):
        raise ValueError("Use a fresh handoff directory outside the source runs")
    receipt = json.loads(
        artifact(stage1_run, "stage1_receipt.json", limit=32_768, expected=stage1_sha256),
        object_pairs_hook=unique_object,
    )
    if receipt.get("transport") == CODEX_TRANSPORT:
        files, hashes = verify_codex_stage1(stage1_run, receipt, stage1_sha256)
    else:
        files, hashes = verify_direct_api_stage1(stage1_run, receipt)
    reference = read_verified_reference(hashes)
    task = materialize_reference(output, files, reference)
    handoff = {
        "evidence_type": "REUSED_VERIFIED_REFERENCE",
        "task": task.relative_to(output).as_posix(),
        "d3_gym_commit": D3_PIN,
        "schema_version": 2,
        "stage1_run": stage1_run.relative_to(ROOT).as_posix(),
        "stage1_transport": receipt["transport"],
        "stage1_receipt_sha256": stage1_sha256,
        "stage2_receipt_sha256": ARCHIVE_SHA256,
        "stage2_run": ARCHIVE.relative_to(ROOT).as_posix(),
        "stage2_reference_bytes": len(reference),
        "stage2_reference_sha256": REFERENCE_SHA256,
        "candidate_sha256sum_index": APPROVED_SHA256,
        "candidate_file_hashes_sha256": hashes,
        "generated_preview_sha256": receipt.get("preview_sha256"),
        "destination_hashes_sha256": dict.fromkeys(sorted(STAGE2_FILES), REFERENCE_SHA256),
        "stage3_status": "NOT_RUN",
        "stage4_status": "NOT_RUN",
    }
    write_json(output / "handoff.json", handoff)
    return handoff


def verify_accepted_stage1_artifacts(stage1_run: Path, receipt: dict) -> tuple[dict, dict]:
    """Check the completion, filter result and files independently of evidence labels."""
    raw = artifact(
        stage1_run,
        "raw_completion.json",
        limit=MAX_RESPONSE_BYTES,
        expected=receipt["raw_response_sha256"],
    )
    body = artifact(
        stage1_run,
        "wire_request.json",
        limit=MAX_REQUEST_BYTES,
        expected=receipt["wire_body_sha256"],
    )
    if receipt["authorization"]["wire_body_sha256"] != hashlib.sha256(body).hexdigest():
        raise ValueError("Stage 1 wire body differs from its authorization")
    completion = decode_stage1_completion(raw, expected_model=OPENAI_MODEL)
    if completion["verdict"]["valid"] != 1 or completion["verdict"] != receipt["verdict"]:
        raise ValueError("Raw Stage 1 response does not match the accepted verdict")
    summary = json.loads(
        artifact(
            stage1_run,
            receipt["pinned_filter_summary"],
            limit=32_768,
            expected=receipt["pinned_filter_summary_sha256"],
        ),
        object_pairs_hook=unique_object,
    )
    if (
        summary["total_tasks"] != 1
        or summary["valid"] != 1
        or len(summary["results"]) != 1
        or summary["results"][0]["task"] != TASK
        or summary["results"][0]["valid"] is not True
        or summary["results"][0]["filter_result"] != completion["verdict"]
    ):
        raise ValueError("Pinned filter summary disagrees with the accepted Stage 1 response")
    files, hashes = read_reviewed_candidate(stage1_run / "step1_filtered" / TASK)
    if (
        receipt["accepted_file_hashes_sha256"] != hashes
        or receipt["candidate_file_hashes_sha256"] != hashes
    ):
        raise ValueError("Stage 1 file hashes disagree")
    check_preview(files)
    return files, hashes


def load_pinned(path: str, **replacements) -> dict:
    source = pinned_source(path)
    if hashlib.sha256(source).hexdigest() != SOURCE_HASHES[path]:
        raise ValueError(f"Pinned source hash mismatch at {path}")

    def local_import(name, *args, **kwargs):
        if name in replacements:
            return replacements[name]
        if name == "engine" or name.startswith("engine."):
            raise ImportError("The upstream provider router is disabled in this harness")
        return builtins.__import__(name, *args, **kwargs)

    module = {
        "__name__": "pinned_d3_creation",
        "__builtins__": {**vars(builtins), "__import__": local_import},
    }
    exec(compile(source, path, "exec"), module)
    return module


def validate_judgment(raw: str) -> tuple[bool, str, float]:
    # Reject duplicate keys before handing off to the repository's strict parser.
    json.loads(raw, object_pairs_hook=unique_object)
    verdict = parse_judge_response(raw)
    if not verdict["reason"].strip():
        raise ValueError("Judge reason must be nonempty")
    return verdict["valid"], verdict["reason"], verdict["confidence"]


def check_evaluator_interface(source: str) -> None:
    """Parse code and check the native callable and literals without running it."""
    tree = ast.parse(source)
    functions = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "eval"
    ]
    if len(functions) != 1:
        raise ValueError("Expected one top-level eval() function")
    args = functions[0].args
    if any((args.posonlyargs, args.args, args.kwonlyargs, args.vararg, args.kwarg)):
        raise ValueError("Expected a zero-argument eval() function")
    literals = {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    for directory in (PREDICTION.parent, GOLD_RESULT.parent):
        if not any(
            literal.removeprefix("./").rstrip("/")
            in (str(directory), str(directory) + "/kinematics.json")
            for literal in literals
        ):
            raise ValueError(f"Missing relative evaluator directory {directory}")
    compile(tree, "eval_script.py", "exec")


def read_handoff_files(task: Path) -> dict[str, bytes]:
    """Verify both references and the complete expected private task inventory."""
    task = private_path(task)
    reference = {
        name: artifact(task, name, limit=605, expected=REFERENCE_SHA256) for name in STAGE2_FILES
    }
    inputs = {}
    for path in task.rglob("*"):
        if path.is_dir() and not path.is_symlink():
            continue
        name = path.relative_to(task).as_posix()
        if name not in STAGE2_FILES:
            checked = contained(task, name)
            if not checked.is_file():
                raise ValueError("Expected only regular handoff files")
            with checked.open("rb") as stream:
                data = stream.read(16_385)
            if len(data) > 16_384:
                raise ValueError("Oversized handoff input")
            inputs[name] = data
    if set(inputs) not in (set(CANDIDATE_FILES), {*CANDIDATE_FILES, GENERATED_PREVIEW}):
        raise ValueError("Unexpected curator handoff inventory")
    index = "".join(
        f"{hashlib.sha256(inputs[name]).hexdigest()}  {name}\n" for name in CANDIDATE_FILES
    )
    if hashlib.sha256(index.encode()).hexdigest() != APPROVED_SHA256:
        raise ValueError("Candidate hash mismatch in handoff")
    check_preview(inputs)
    if GENERATED_PREVIEW in inputs:
        check_generated_preview(inputs)
    return {**inputs, **reference}


def run_pinned_followup(
    task: Path,
    output: Path,
    *,
    complete: Callable[[str, list, int], str],
) -> dict:
    """Exercise pinned per-task entry points with explicit offline completions."""
    result = execute_pinned_stages(task, output, complete=complete)
    receipt = {
        "evidence_type": "TESTED_SYNTHETIC",
        "real_stage3_status": "NOT_RUN",
        "real_stage4_status": "NOT_RUN",
        "evaluator_execution_status": "NOT_RUN",
        **result,
    }
    receipt["mock_completions"] = receipt.pop("completions")
    write_json(output / "SYNTHETIC_followup.json", receipt)
    return receipt


def execute_pinned_stages(
    task: Path,
    output: Path,
    *,
    complete: Callable[[str, list, int], str],
    preserve_coder_bytes: bool = False,
) -> dict:
    """Invoke the exact pinned per-task stages through a caller-controlled transport."""
    task = private_path(task)
    output = private_path(output)
    if output.is_relative_to(task):
        raise ValueError("Use a fresh run directory outside the handoff task")
    payloads = read_handoff_files(task)
    disclosure = {name: payloads[name] for name in DISCLOSURE_FILES}
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    snapshot = output / "inputs" / TASK
    copy_verified_files(snapshot, disclosure)

    calls = []
    completions = {}

    class Engine:
        def __init__(self, *_args):
            pass

        def respond(self, messages, *, temperature, top_p, max_tokens=None):
            call = ("judge", "planner", "coder")[len(calls)]
            calls.append(call)
            limit = max_tokens if max_tokens is not None else 1024
            response = complete(call, messages, limit)
            if not isinstance(response, str) or not response.strip():
                raise ValueError(f"Empty {call} completion")
            if len(response.encode()) > MAX_RESPONSE_BYTES:
                raise ValueError(f"Oversized {call} completion")
            completions[call] = {
                "messages_sha256": hashlib.sha256(
                    json.dumps(messages, sort_keys=True).encode()
                ).hexdigest(),
                "response_sha256": hashlib.sha256(response.encode()).hexdigest(),
                "max_tokens": limit,
            }
            return response, None, None, None

    count_only = SimpleNamespace(track=lambda *_args: None)
    engine = SimpleNamespace(LLMEngine=Engine)
    utils = SimpleNamespace(**load_pinned(UTILS_PATH), CostTracker=None)
    if preserve_coder_bytes:
        # The pinned coder requests plain Python. Save the raw response verbatim
        # and let static validation reject Markdown or any other invalid Python.
        utils.extract_code = lambda source: source
    judge = load_pinned(JUDGE_PATH, **{"engine.base_engine": engine, "utils": utils})
    judge["parse_judge_response"] = validate_judgment
    judge["_cost_tracker"] = count_only

    judgment = judge["evaluate_task"](snapshot, Engine())
    receipt = {
        "pinned_entry_points": [
            "judge_results.py:evaluate_task",
            "generate_eval_scripts.py:process_task",
        ],
        "d3_gym_commit": D3_PIN,
        "pinned_source_hashes_sha256": SOURCE_HASHES,
        "input_hashes_sha256": {
            name: hashlib.sha256(data).hexdigest() for name, data in disclosure.items()
        },
        "calls_attempted": calls,
        "completions": completions,
        "judge": judgment,
        "evaluator_status": "NOT_RUN",
    }
    if judgment["valid"]:
        validated = output / "step3_validated" / TASK
        copy_verified_files(validated, payloads)
        logger = logging.getLogger()
        previous_handlers, previous_level = logger.handlers[:], logger.level
        try:
            with contextlib.chdir(output):
                generator = load_pinned(
                    EVALUATOR_PATH, **{"engine.base_engine": engine, "utils": utils}
                )
            generator["_plans_file"] = output / generator["_plans_file"]
            generator["_cost_tracker"] = count_only
            final = output / "step4_final"
            final.mkdir()
            # The pinned generation path reads its own copied inputs. Give it
            # the same narrow snapshot as the judge.
            result = generator["process_task"](snapshot, final, CODEX_TRANSPORT)
        finally:
            for handler in logger.handlers[:]:
                if handler not in previous_handlers:
                    logger.removeHandler(handler)
                    handler.close()
            logger.setLevel(previous_level)
        receipt["generation"] = result
        if result["success"] and not result.get("skipped"):
            evaluator = final / TASK / "eval_script.py"
            copy_verified_files(
                final / TASK,
                {name: data for name, data in payloads.items() if name not in disclosure},
            )
            receipt["evaluator_sha256"] = hashlib.sha256(evaluator.read_bytes()).hexdigest()
            try:
                check_evaluator_interface(evaluator.read_text())
            except (SyntaxError, ValueError) as error:
                receipt.update(
                    evaluator_status="STATIC_INTERFACE_FAILED", failure_reason=str(error)
                )
            else:
                receipt["evaluator_status"] = "STATIC_INTERFACE_CHECKED"
        else:
            receipt["evaluator_status"] = "GENERATION_FAILED"

    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage1-run", required=True, type=Path)
    parser.add_argument("--stage1-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        handoff = build_handoff(args.stage1_run, args.stage1_sha256, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(handoff))
    return 0


if __name__ == "__main__":
    sys.exit(main())
