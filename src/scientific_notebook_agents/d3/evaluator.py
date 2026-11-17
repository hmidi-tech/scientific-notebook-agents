"""Evaluate frozen predictions privately; never pass a gold image to a solver."""

import hashlib
import json
import re
import shutil
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ..agents.process import BackendError, ProcessOutput, run_streamed
from ..safety import SafetyError, project_output
from .isolation import validate_solver_workspace
from .submission import verify_submission


@dataclass(frozen=True)
class EvaluationConfig:
    task_id: str
    image: str
    evidence_type: str
    provenance_url: str
    timeout_seconds: float = 120
    verdict_contract: str | None = None
    verdict_contract_review_sha256: str | None = None

    def __post_init__(self):
        if not re.fullmatch(r"task_[A-Za-z0-9_-]+", self.task_id):
            raise ValueError("Invalid task ID")
        if not re.fullmatch(r"hananemoussa/d3-gym@sha256:[a-f0-9]{64}", self.image):
            raise ValueError("Evaluator image must be pinned to the D3 repository digest")
        if self.evidence_type not in {"SYNTHETIC", "REAL"} or not 0 < self.timeout_seconds <= 300:
            raise ValueError("Explicit evidence type and bounded timeout required")
        if not self.provenance_url.startswith(("https://", "synthetic://")):
            raise ValueError("Explicit provenance URL required")
        if self.evidence_type == "REAL" and not self.provenance_url.startswith("https://"):
            raise ValueError("Real task provenance requires HTTPS")
        if self.evidence_type == "REAL" and not re.fullmatch(r"task_[0-9]+", self.task_id):
            raise ValueError("Real D3 task IDs must be task_<number>")
        if self.verdict_contract not in {None, "json_v1"}:
            raise ValueError("Unrecognized verdict contract")
        if (
            self.evidence_type == "REAL"
            and self.verdict_contract is not None
            and not re.fullmatch(r"[a-f0-9]{64}", self.verdict_contract_review_sha256 or "")
        ):
            raise ValueError("Real verdict parsing needs an image-specific reviewed contract")


def parse_verdict(output: str) -> dict:
    """Our opt-in wrapper contract, NOT a claim about the upstream entrypoint."""
    data = json.loads(output)
    if not isinstance(data, dict) or set(data) != {"passed", "reason"}:
        raise ValueError("Verdict must contain exactly passed and reason")
    if type(data["passed"]) is not bool or not isinstance(data["reason"], str):
        raise ValueError("Verdict requires a boolean and a reason string")
    return data


def evaluate_submission(
    submission: Path,
    output: Path,
    config: EvaluationConfig,
    *,
    approved: bool = False,
    command: Callable[..., ProcessOutput] | None = None,
    solver_inputs: Path | None = None,
    solver_session_terminated: bool = False,
) -> dict:
    """Docker create/start/wait/logs/inspect/remove, with cleanup on every failure.

    Predictions are mounted read-only; evaluator code/gold stay in the evaluator
    image. No solution code executes in this image. An exit code is never a score.
    The callback is a test boundary; only the default transport may record REAL.
    """
    if command is not None and config.evidence_type != "SYNTHETIC":
        raise SafetyError("Injected transports cannot produce TESTED_REAL evidence")
    if config.evidence_type == "REAL" and (solver_inputs is None or not solver_session_terminated):
        raise SafetyError(
            "Real evaluation requires public input boundary and terminated solver session"
        )
    output = project_output(output)
    public_hashes = None
    if solver_inputs is not None:
        public = solver_inputs.resolve()
        files = validate_solver_workspace(solver_inputs)
        for private in (submission.resolve(), output):
            if (
                private == public
                or private.is_relative_to(public)
                or public.is_relative_to(private)
            ):
                raise SafetyError("Private evaluation artifacts must be outside the solver inputs")
        public_hashes = {p: hashlib.sha256((public / p).read_bytes()).hexdigest() for p in files}
    if (
        output.exists()
        or output.is_relative_to(submission.resolve())
        or submission.resolve().is_relative_to(output)
    ):
        raise SafetyError("Fresh private evaluation directory required")
    receipt = verify_submission(submission)
    predictions = (submission / "pred_results").resolve()
    if any(c in str(predictions) for c in (",", "\n", "\r")):
        raise SafetyError("Unsafe Docker mount path")
    output.mkdir(parents=True)
    run_id = uuid.uuid4().hex
    name = "sna-eval-" + run_id
    result = {
        "schema_version": 1,
        "run_id": run_id,
        "task_id": config.task_id,
        "date_utc": datetime.now(UTC).isoformat(),
        "implementation_status": "IMPLEMENTED",
        "validation_status": "NOT_RUN",
        "evidence_type": config.evidence_type,
        "evaluation_pass": None,
        "verdict_status": "NOT_RUN",
        "error_category": None,
        "cleanup_status": "NOT_RUN",
        "image": config.image,
        "image_inspection": None,
        "container_state": None,
        "provenance_url": config.provenance_url,
        "submission": receipt,
        "public_input_hashes_sha256": public_hashes,
        "solver_session_terminated": solver_session_terminated,
        "model": None,
        "model_calls": 0,
        "solution_authoring_status": "NOT_RUN",
        "commands": [],
        "timeout_seconds": config.timeout_seconds,
        "verdict_contract": config.verdict_contract,
        "verdict_contract_review_sha256": config.verdict_contract_review_sha256,
    }
    start = time.monotonic()
    docker = shutil.which("docker") if command is None else "docker"
    invoke = command or run_streamed
    create_attempted = False

    def call(arguments, timeout=10):
        argv = [docker, *arguments]
        result["commands"].append({"argv": argv, "timeout_seconds": timeout})
        response = invoke(argv, cwd=output, timeout=timeout, max_bytes=1_000_000)
        if response.stderr:
            (output / f"command-{len(result['commands']):02d}.stderr.txt").write_text(
                response.stderr, encoding="utf-8"
            )
        return response.stdout

    try:
        if not approved:
            raise BackendError("APPROVAL_REQUIRED", "Explicit experiment approval is missing")
        if docker is None:
            raise BackendError("MISSING_CLI", "Docker unavailable; no container was started")
        inspected = json.loads(call(["image", "inspect", config.image]))
        if (
            not isinstance(inspected, list)
            or len(inspected) != 1
            or not isinstance(inspected[0], dict)
        ):
            raise ValueError("Malformed Docker image inspection")
        inspected = inspected[0]
        if (
            not isinstance(inspected.get("RepoDigests"), list)
            or config.image not in inspected["RepoDigests"]
        ):
            raise ValueError("Image inspection does not match requested digest")
        if config.evidence_type == "REAL" and (
            not isinstance(inspected.get("RepoTags"), list)
            or f"hananemoussa/d3-gym:{config.task_id}" not in inspected["RepoTags"]
        ):
            raise BackendError("IMAGE_TASK_MISMATCH", "Pinned image lacks the reviewed task tag")
        result["image_inspection"] = {
            k: inspected.get(k) for k in ("Id", "RepoDigests", "RepoTags", "Size")
        }
        argv = [
            "create",
            "--name",
            name,
            "--label",
            f"sna.run_id={run_id}",
            "--pull=never",
            "--network=none",
            "--cpus=1",
            "--memory=2g",
            "--memory-swap=2g",
            "--pids-limit=128",
            "--user=65534:65534",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--read-only",
            "--no-healthcheck",
            "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
            "--log-driver=local",
            "--log-opt=max-size=1m",
            "--log-opt=max-file=1",
            "--mount",
            f"type=bind,src={predictions},dst=/task/pred_results,readonly",
            config.image,
            "eval",
        ]
        create_attempted = True
        container_id = call(argv).strip()
        if not re.fullmatch(r"[a-f0-9]{64}", container_id):
            raise ValueError("Malformed container ID")
        call(["start", name])
        exit_text = call(["wait", name], timeout=config.timeout_seconds).strip()
        if not re.fullmatch(r"\d+", exit_text):
            raise ValueError("Malformed Docker wait response")
        state = json.loads(call(["inspect", "--format", "{{json .State}}", name]))
        if not isinstance(state, dict) or state.get("Running") is not False:
            raise ValueError("Evaluator container did not stop")
        if type(state.get("ExitCode")) is not int or state["ExitCode"] != int(exit_text):
            raise ValueError("Container exit codes disagree")
        result["container_state"] = state
        logs = call(["logs", name])
        (output / "evaluator.stdout.txt").write_text(logs, encoding="utf-8")
        if state.get("OOMKilled"):
            raise BackendError("OOM_KILLED", "Evaluator exceeded memory budget")
        if int(exit_text):
            raise BackendError("EVALUATOR_EXIT", f"container exit={exit_text}")
        verify_submission(submission)
        if config.verdict_contract == "json_v1":
            verdict = parse_verdict(logs)
            result.update(
                evaluation_pass=verdict["passed"],
                verdict_status="PARSED",
                verdict_reason=verdict["reason"],
            )
        else:
            result["verdict_status"] = "BLOCKED_UNVERIFIED_FORMAT"
        result["validation_status"] = (
            "TESTED_SYNTHETIC" if config.evidence_type == "SYNTHETIC" else "TESTED_REAL"
        )
    except BackendError as exc:
        result.update(
            validation_status="BLOCKED", error_category=exc.category, error_detail=str(exc)
        )
    except (ValueError, OSError) as exc:
        result.update(
            validation_status="BLOCKED",
            error_category=(
                "SUBMISSION_CHANGED" if "SUBMISSION_CHANGED" in str(exc) else "INVALID_RESPONSE"
            ),
        )
    except KeyboardInterrupt:
        result.update(validation_status="BLOCKED", error_category="INTERRUPTED")
        raise
    finally:
        if create_attempted:
            if not (output / "evaluator.stdout.txt").exists():
                try:
                    (output / "evaluator.stdout.txt").write_text(
                        call(["logs", name]), encoding="utf-8"
                    )
                except (BackendError, ValueError, OSError):
                    result["artifact_capture_status"] = "BLOCKED"
            try:
                # Never remove a container unless its ownership label matches this run.
                label = call(
                    ["inspect", "--format", '{{index .Config.Labels "sna.run_id"}}', name]
                ).strip()
                if label != run_id:
                    raise BackendError("CLEANUP_OWNERSHIP", "Container ownership not established")
                # --force terminates a running container at the daemon, even after
                # the wait client has timed out. No unbounded `docker stop` wait.
                call(["rm", "--force", name])
                result["cleanup_status"] = "REMOVED"
            except (BackendError, ValueError, OSError) as exc:
                result["cleanup_status"] = "BLOCKED"
                result["validation_status"] = "BLOCKED"
                result["cleanup_error_category"] = (
                    exc.category if isinstance(exc, BackendError) else "CLEANUP_FAILED"
                )
        result["runtime_seconds"] = time.monotonic() - start
        (output / "evaluation.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
    return result
