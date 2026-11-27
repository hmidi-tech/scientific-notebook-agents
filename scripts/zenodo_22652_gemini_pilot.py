#!/usr/bin/env python3
"""Offline preparation, validation, and provenance ledger for the Zenodo 22652 Gemini pilot."""

import argparse
import hashlib
import json
import os
import shlex
import stat
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / "src")]

from scientific_notebook_agents.agents.process import BackendError  # noqa: E402
from scientific_notebook_agents.safety import contained  # noqa: E402
from scripts import run_zenodo_22652_creation as creation  # noqa: E402
from scripts import run_zenodo_22652_followup as followup  # noqa: E402
from scripts import validate_zenodo_22652_evaluator as evaluator  # noqa: E402

AGY_BINARY = Path("/home/amine/.local/bin/agy")
AGY_VERSION = "1.5.18"
AGY_SHA256 = "7c96ad8c944c1a8d195ca34d2041a3d74d5166c96662b52183b748a3c455d52f"
MODEL = "gemini-4-hydrogen-high"
TREATMENT_LABEL = "agy_cli_google_ai_pro / DIRECT_GEMINI_CURATOR_PILOT"
TRANSPORT = "agy_cli_google_ai_pro"
AUTHENTICATION = "Google AI Pro (direct user Antigravity CLI)"
TIMEOUT_SECONDS = 300
MAX_EVENTS_BYTES = 2_097_152
MAX_COMPLETION_BYTES = 65_536
ROLES = ("judge", "planner", "coder")
EXPECTED_WORKFLOW_NOTE = (
    "Separate curator-only pilot using direct user-executed Antigravity CLI inference; "
    "not an automated execution of the original Bedrock D3-Gym backend or codex_cli_chatgpt."
)
FORBIDDEN_EVENT_TYPES = frozenset(
    {
        "tool_call",
        "tool_result",
        "tool_use",
        "function_call",
        "command_execution",
        "file_edit",
    }
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def _write_private_json(path: Path, payload: dict) -> None:
    _write_private(path, (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"))


def _read_json(path: Path, *, limit: int = 262_144) -> dict:
    checked = contained(path.parent, path.name)
    if not checked.is_file() or checked.stat().st_size > limit:
        raise ValueError(f"Expected bounded JSON file at {path.name}")
    return json.loads(checked.read_bytes(), object_pairs_hook=followup.unique_object)


def _private_dir(path: Path) -> None:
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError(f"Expected private mode 0700 directory at {path.name}")
    if info.st_uid != os.getuid():
        raise ValueError(f"Private directory must be owned by current user: {path.name}")


def hardened_settings() -> dict:
    """Return the strictest verified Antigravity CLI settings for tool-free text roles."""
    return {
        "allowNonWorkspaceAccess": False,
        "enableTerminalSandbox": True,
        "permissions": {
            "allow": [],
            "ask": [],
            "deny": [
                "command(*)",
                "edit_file(*)",
                "execute_url(*)",
                "invoke_subagent(*)",
                "mcp(*)",
                "read_file(*)",
                "read_url(*)",
                "run_command(*)",
                "run_workflow(*)",
                "search_web(*)",
                "unsandboxed(*)",
                "write_file(*)",
            ],
        },
        "toolPermission": "request-review",
        "trustedWorkspaces": [],
    }


def command_spec(role: str, root: Path) -> dict:
    """Build deterministic argv and shell command for direct user execution."""
    if role not in ROLES:
        raise ValueError(f"Unknown pilot role: {role}")
    prompt_file = root / "prompts" / ("coder.txt" if role == "coder" else f"{role}.txt")
    cwd = root / "transport" / role
    call_dir = root / "calls" / role
    settings_path = root / "transport/settings.json"
    argv = [
        "/usr/bin/timeout",
        "--signal=KILL",
        str(TIMEOUT_SECONDS),
        str(AGY_BINARY),
        "--model",
        MODEL,
        "--sandbox",
        "--disable-slash-commands",
        "--new-project",
        "--mode",
        "plan",
        "--output-format",
        "stream-json",
        "--print-timeout",
        f"{TIMEOUT_SECONDS}s",
        "--settings",
        str(settings_path),
        "-p",
    ]
    quoted_argv = " ".join(shlex.quote(part) for part in argv)
    prompt_q = shlex.quote(str(prompt_file))
    cwd_q = shlex.quote(str(cwd))
    events_q = shlex.quote(str(call_dir / "events.jsonl"))
    stderr_q = shlex.quote(str(call_dir / "stderr.log"))
    shell = (
        f'cd {cwd_q} && {quoted_argv} "$(cat {prompt_q})" < /dev/null > {events_q} 2> {stderr_q}'
    )
    return {
        "role": role,
        "cwd": str(cwd),
        "prompt_file": str(prompt_file),
        "settings_file": str(settings_path),
        "events_file": str(call_dir / "events.jsonl"),
        "stderr_file": str(call_dir / "stderr.log"),
        "argv_prefix": argv,
        "user_command": shell,
    }


def _check_agy_binary() -> str:
    resolved = AGY_BINARY.resolve(strict=True)
    with resolved.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != AGY_SHA256:
        raise ValueError("Local agy binary SHA-256 does not match the pinned binary")
    return digest


def _run_agy_diag(args: list[str], *, cwd: Path, timeout: int = 15) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(AGY_BINARY), *args],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        cwd=cwd,
        timeout=timeout,
        check=False,
    )


def verify_agy_isolation(root: Path) -> dict:
    """Verify binary identity, model availability, zero MCP/plugins, and strict settings."""
    digest = _check_agy_binary()
    transport = root / "transport"
    _private_dir(transport)
    for role in ROLES:
        role_dir = transport / role
        _private_dir(role_dir)
        if any(role_dir.iterdir()):
            raise ValueError(f"Role working directory must be empty: {role}")
    settings_path = contained(transport, "settings.json")
    info = settings_path.lstat()
    if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600:
        raise ValueError("settings.json must be a regular mode 0600 file")
    if json.loads(settings_path.read_bytes()) != hardened_settings():
        raise ValueError("settings.json differs from the reviewed hardened configuration")

    probe_cwd = transport / "judge"
    ver = _run_agy_diag(["--version"], cwd=probe_cwd)
    if ver.returncode != 0 or ver.stdout.strip() != AGY_VERSION:
        raise ValueError(f"Unexpected agy version output: {ver.stdout!r} {ver.stderr!r}")

    models = _run_agy_diag(["models"], cwd=probe_cwd, timeout=25)
    if models.returncode != 0 or MODEL not in models.stdout:
        raise ValueError(f"Target model {MODEL} unavailable in agy models")

    mcp = _run_agy_diag(
        [
            "--sandbox",
            "--disable-slash-commands",
            "--new-project",
            "--mode",
            "plan",
            "--settings",
            str(settings_path),
            "mcp",
            "list",
        ],
        cwd=probe_cwd,
    )
    if mcp.returncode != 0 or "No MCP servers configured" not in mcp.stdout:
        raise ValueError(f"Unexpected MCP state or settings failure: {mcp.stdout!r} {mcp.stderr!r}")

    plugins = _run_agy_diag(["plugin", "list"], cwd=probe_cwd)
    if plugins.returncode != 0 or "No plugins installed" not in plugins.stdout:
        raise ValueError(f"Unexpected plugin state: {plugins.stdout!r} {plugins.stderr!r}")

    # Verify effective settings schema rejection on an invalid key (no model call).
    bad_settings = root / "transport" / "_SYNTHETIC_bad_settings.json"
    bad_settings.write_text('{"SYNTHETIC_unknown_setting": true}\n', encoding="utf-8")
    try:
        rejected = _run_agy_diag(["--settings", str(bad_settings), "mcp", "list"], cwd=probe_cwd)
        if rejected.returncode == 0 or "unknown setting" not in rejected.stderr:
            raise ValueError("agy --settings did not enforce strict setting schema validation")
    finally:
        bad_settings.unlink(missing_ok=True)

    return {
        "status": "OFFLINE_VERIFIED",
        "agy_executable": str(AGY_BINARY),
        "agy_sha256": digest,
        "agy_version": AGY_VERSION,
        "model_available": MODEL,
        "mcp_servers": "NONE",
        "plugins": "NONE",
        "settings_schema_enforced": True,
        "hardened_settings_sha256": sha(settings_path.read_bytes()),
        "empty_role_cwds_verified": list(ROLES),
        "live_model_calls": 0,
    }


def _extract_usage(source: dict) -> dict | None:
    raw_usage = source.get("usage") or source.get("usageMetadata")
    if not isinstance(raw_usage, dict):
        return None
    fields = (
        "input_tokens",
        "output_tokens",
        "thinking_tokens",
        "cache_read_tokens",
        "total_tokens",
    )
    parsed = {}
    for key in fields:
        value = raw_usage.get(key)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError(f"Invalid integer token usage field: {key}")
        parsed[key] = value
    return parsed


def parse_agy_output(raw: bytes) -> dict:
    """Strictly parse agy --output-format stream-json or json and reject tool calls."""
    if not raw or len(raw) > MAX_EVENTS_BYTES:
        raise ValueError("agy output is empty or exceeds size limit")
    lines = [line.strip() for line in raw.decode("utf-8").splitlines() if line.strip()]
    if not lines:
        raise ValueError("agy output contains no JSON payloads")
    events = [json.loads(line, object_pairs_hook=followup.unique_object) for line in lines]
    if any(not isinstance(event, dict) for event in events):
        raise ValueError("Expected JSON object events from agy")

    # Single-object --output-format json envelope.
    if len(events) == 1 and "status" in events[0] and "type" not in events[0]:
        envelope = events[0]
        if envelope.get("status") != "SUCCESS":
            raise ValueError(f"agy reported non-success status: {envelope.get('status')}")
        num_turns = envelope.get("num_turns")
        if num_turns is not None and (type(num_turns) is not int or num_turns > 1):
            raise ValueError("Unexpected multi-turn tool loop in agy JSON output")
        text = envelope.get("response") or envelope.get("result")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("agy JSON envelope contained no response text")
        if len(text.encode("utf-8")) > MAX_COMPLETION_BYTES:
            raise ValueError("agy completion exceeded size limit")
        return {
            "format": "json",
            "response_text": text,
            "usage": _extract_usage(envelope),
            "duration_seconds": envelope.get("duration_seconds"),
            "num_turns": num_turns,
            "conversation_id": envelope.get("conversation_id"),
            "event_count": 1,
        }

    # NDJSON --output-format stream-json events.
    text_chunks = []
    terminal = None
    for event in events:
        etype = event.get("event", event.get("type"))
        if etype == "step_update":
            step = event.get("step_update")
            if not isinstance(step, dict):
                raise ValueError("agy step_update payload must be an object")
            if step.get("step_type") == "tool" or "tool_name" in step or "tool_info" in step:
                raise BackendError(
                    "UNEXPECTED_TOOL",
                    "agy emitted a step_update tool event",
                )
        if etype in FORBIDDEN_EVENT_TYPES or any(
            key in event for key in ("toolName", "tool_name", "tool_info")
        ):
            raise BackendError("UNEXPECTED_TOOL", f"agy emitted tool event: {etype}")
        if etype == "error" or event.get("isError") is True:
            raise BackendError("CLI_ERROR", f"agy emitted error event: {event}")
        if etype in {"assistant", "message", "content_delta"}:
            chunk = event.get("text") or event.get("delta") or event.get("content")
            if isinstance(chunk, str):
                text_chunks.append(chunk)
        if etype == "result":
            if terminal is not None:
                raise ValueError("Multiple agy terminal result events")
            nested = event.get("result")
            if isinstance(nested, dict):
                terminal = nested
            elif nested is None or isinstance(nested, str):
                terminal = event
            else:
                raise ValueError("Invalid agy terminal result payload")

    if terminal is None:
        raise ValueError("agy stream-json output lacked a terminal result event")
    if terminal.get("status") not in (None, "SUCCESS") or terminal.get("isError") is True:
        raise ValueError(f"agy terminal result failed: {terminal.get('status')}")
    exit_code = terminal.get("exitCode")
    if exit_code is not None and exit_code != 0:
        raise ValueError(f"agy terminal exitCode was nonzero: {exit_code}")
    turns = terminal.get("turns") or terminal.get("num_turns")
    if turns is not None and (type(turns) is not int or turns > 1):
        raise ValueError("Unexpected multi-turn execution in agy stream-json")
    text = terminal.get("response") or terminal.get("result") or "".join(text_chunks)
    if not isinstance(text, str) or not text.strip():
        raise ValueError("agy stream-json terminal event contained no response text")
    if len(text.encode("utf-8")) > MAX_COMPLETION_BYTES:
        raise ValueError("agy completion exceeded size limit")
    duration_ms = terminal.get("durationMs")
    duration_s = (
        round(duration_ms / 1000.0, 6)
        if isinstance(duration_ms, (int, float))
        else terminal.get("duration_seconds")
    )
    return {
        "format": "stream-json",
        "response_text": text,
        "usage": _extract_usage(terminal),
        "duration_seconds": duration_s,
        "num_turns": turns,
        "conversation_id": terminal.get("sessionId") or terminal.get("conversation_id"),
        "event_count": len(events),
    }


def implementation_hashes() -> dict[str, str]:
    paths = (
        Path(__file__),
        Path(creation.__file__),
        Path(followup.__file__),
        Path(evaluator.__file__),
        evaluator.WORKER,
    )
    return {path.relative_to(PROJECT).as_posix(): sha(path.read_bytes()) for path in paths}


def prepare(output: Path) -> dict:
    """Create the isolated offline Gemini pilot workspace and frozen artifacts."""
    root = followup.private_path(output)
    if root.exists():
        raise ValueError("Use a fresh Gemini pilot output directory")
    handoff = followup.build_handoff(
        followup.CODEX_RUN, followup.CODEX_RECEIPT_SHA256, root / "handoff"
    )
    task = root / "handoff" / handoff["task"]
    files = followup.read_handoff_files(task)
    prompts = creation.freeze_prompts(task, root)
    evaluator.prepare_controls(files[followup.PREDICTION.as_posix()], root / "controls")

    transport = root / "transport"
    transport.mkdir(mode=0o700)
    calls = root / "calls"
    calls.mkdir(mode=0o700)
    commands_dir = root / "commands"
    commands_dir.mkdir(mode=0o700)
    for role in ROLES:
        (transport / role).mkdir(mode=0o700)
        (calls / role).mkdir(mode=0o700)

    settings_bytes = (json.dumps(hardened_settings(), indent=2, sort_keys=True) + "\n").encode()
    _write_private(transport / "settings.json", settings_bytes)

    commands = {}
    for role in ROLES:
        spec = command_spec(role, root)
        commands[role] = spec
        script = (
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            f"# Direct user execution for {TREATMENT_LABEL} ({role})\n"
            f"{spec['user_command']}\n"
        )
        _write_private(commands_dir / f"{role}.sh", script.encode("utf-8"))

    provenance = _read_json(followup.PILOT / "protocol.json")
    plan = {
        "schema_version": 1,
        "evidence_type": "OFFLINE_PREFLIGHT",
        "treatment_label": TREATMENT_LABEL,
        "workflow_note": EXPECTED_WORKFLOW_NOTE,
        "prepared_utc": datetime.now(UTC).isoformat(),
        "source_notebook_id": 22652,
        "source_notebook_commit": provenance["database_row"]["source_commit"],
        "d3_gym_commit": followup.D3_PIN,
        "pinned_sources_sha256": followup.SOURCE_HASHES,
        "handoff_sha256": sha((root / "handoff/handoff.json").read_bytes()),
        "disclosure_sha256": {name: sha(files[name]) for name in followup.DISCLOSURE_FILES},
        "reference_sha256": followup.REFERENCE_SHA256,
        "prompts": prompts,
        "transport": TRANSPORT,
        "model": MODEL,
        "authentication": AUTHENTICATION,
        "cli_binary": str(AGY_BINARY),
        "cli_version": AGY_VERSION,
        "cli_sha256": AGY_SHA256,
        "settings_sha256": sha(settings_bytes),
        "commands": commands,
        "controls_sha256": sha((root / "controls" / evaluator.CONTROL_RECEIPT).read_bytes()),
        "evaluator_image": evaluator.IMAGE_REFERENCE,
        "implementation_sha256": implementation_hashes(),
        "real_stage3_status": "NOT_RUN",
        "real_stage4_status": "NOT_RUN",
        "evaluator_execution_status": "NOT_RUN",
    }
    followup.write_json(root / "preflight.json", plan)
    return plan


def checked_preflight(root: Path) -> tuple[dict, dict[str, bytes], Path]:
    """Re-verify every source receipt, disclosure, prompt, setting, and control hash."""
    plan = _read_json(root / "preflight.json")
    if plan.get("treatment_label") != TREATMENT_LABEL or plan.get("transport") != TRANSPORT:
        raise ValueError("Unexpected treatment label or transport in Gemini pilot preflight")
    if plan["implementation_sha256"] != implementation_hashes():
        raise ValueError("Gemini pilot implementation changed after preflight")
    if sha((root / "controls" / evaluator.CONTROL_RECEIPT).read_bytes()) != plan["controls_sha256"]:
        raise ValueError("Evaluator control receipt changed")
    handoff = json.loads(
        followup.artifact(
            root, "handoff/handoff.json", limit=32_768, expected=plan["handoff_sha256"]
        ),
        object_pairs_hook=followup.unique_object,
    )
    source_receipt = json.loads(
        followup.artifact(
            followup.CODEX_RUN,
            "stage1_receipt.json",
            limit=32_768,
            expected=followup.CODEX_RECEIPT_SHA256,
        ),
        object_pairs_hook=followup.unique_object,
    )
    stage1_files, hashes = followup.verify_codex_stage1(
        followup.CODEX_RUN, source_receipt, followup.CODEX_RECEIPT_SHA256
    )
    if (
        handoff["stage1_receipt_sha256"] != followup.CODEX_RECEIPT_SHA256
        or handoff["stage2_receipt_sha256"] != followup.ARCHIVE_SHA256
        or handoff["stage2_reference_sha256"] != followup.REFERENCE_SHA256
        or handoff["evidence_type"] != "REUSED_VERIFIED_REFERENCE"
    ):
        raise ValueError("Handoff lineage does not match verified Stage 1 and Stage 2")
    reference = followup.read_verified_reference(hashes)
    task = contained(root / "handoff", handoff["task"])
    files = followup.read_handoff_files(task)
    if files != stage1_files | dict.fromkeys(followup.STAGE2_FILES, reference):
        raise ValueError("Prepared handoff differs from verified Stage 1 and Stage 2 bytes")
    if {name: sha(files[name]) for name in followup.DISCLOSURE_FILES} != plan["disclosure_sha256"]:
        raise ValueError("Prepared prompt disclosure bytes changed")
    if sha((root / "transport/settings.json").read_bytes()) != plan["settings_sha256"]:
        raise ValueError("Hardened settings.json changed")
    if plan["commands"] != {role: command_spec(role, root) for role in ROLES}:
        raise ValueError("Prepared user execution commands changed")
    prompts = {
        role: followup.artifact(root, entry["path"], limit=32_768, expected=entry["sha256"])
        for role, entry in plan["prompts"].items()
    }
    return plan, prompts, task


def verify(output: Path) -> dict:
    """Run offline preflight, agy CLI isolation checks, and Docker readiness without model calls."""
    root = followup.private_path(output)
    plan, _, _ = checked_preflight(root)
    cli_check = verify_agy_isolation(root)
    docker_probe = root / "docker_preflight"
    docker_probe.mkdir(mode=0o700, exist_ok=True)
    docker_env = evaluator.inspect_evaluator_environment(docker_probe)
    if docker_env["image"]["reference"] != plan["evaluator_image"]:
        raise ValueError("Inspected Docker image differs from preflight pin")
    result = {
        "evidence_type": "OFFLINE_PREFLIGHT",
        "treatment_label": TREATMENT_LABEL,
        "verified_utc": datetime.now(UTC).isoformat(),
        "preflight_sha256": sha((root / "preflight.json").read_bytes()),
        "agy_isolation": cli_check,
        "docker_environment": {
            "image_id": docker_env["image"]["id"],
            "image_reference": docker_env["image"]["reference"],
            "platform": docker_env["image"]["platform"],
            "seccomp": docker_env["seccomp"],
        },
        "model": plan["model"],
        "live_model_calls": 0,
    }
    followup.write_json(root / "verification.json", result)
    return result


def _load_role_events(root: Path, role: str) -> tuple[bytes, dict]:
    call_dir = contained(root, f"calls/{role}")
    events_path = contained(call_dir, "events.jsonl")
    raw = events_path.read_bytes()
    parsed = parse_agy_output(raw)
    return raw, parsed


def record_judge(output: Path) -> dict:
    """Validate and record the user-executed Stage 3 Judge output without rewriting."""
    root = followup.private_path(output)
    plan, prompts, _ = checked_preflight(root)
    call_dir = contained(root, "calls/judge")
    if (call_dir / "receipt.json").exists():
        raise FileExistsError("Judge receipt already recorded")
    raw_events, parsed = _load_role_events(root, "judge")
    completion_text = parsed["response_text"]
    _write_private(call_dir / "completion.txt", completion_text.encode("utf-8"))

    valid = False
    reason = ""
    confidence = 0.0
    status = "INVALID_RESPONSE"
    error = None
    try:
        valid, reason, confidence = followup.validate_judgment(completion_text)
        status = "ACCEPTED" if valid else "REJECTED"
    except (ValueError, KeyError, TypeError) as exc:
        error = str(exc)

    receipt = {
        "schema_version": 1,
        "evidence_type": "DIRECT_GEMINI_CURATOR_PILOT",
        "treatment_label": TREATMENT_LABEL,
        "transport": TRANSPORT,
        "model": MODEL,
        "authentication": AUTHENTICATION,
        "role": "judge",
        "recorded_utc": datetime.now(UTC).isoformat(),
        "preflight_sha256": sha((root / "preflight.json").read_bytes()),
        "prompt_sha256": sha(prompts["judge"]),
        "events_sha256": sha(raw_events),
        "completion_sha256": sha(completion_text.encode("utf-8")),
        "usage": parsed["usage"],
        "duration_seconds": parsed["duration_seconds"],
        "num_turns": parsed["num_turns"],
        "conversation_id": parsed["conversation_id"],
        "stage3_status": status,
        "verdict": {"valid": valid, "reason": reason, "confidence": confidence},
        "error": error,
    }
    _write_private_json(call_dir / "receipt.json", receipt)
    return receipt


def record_planner(output: Path) -> dict:
    """Validate Stage 4 Planner JSON after Judge acceptance and freeze prompts/coder.txt."""
    root = followup.private_path(output)
    _, prompts, _ = checked_preflight(root)
    judge_receipt = _read_json(root / "calls/judge/receipt.json")
    if judge_receipt.get("stage3_status") != "ACCEPTED":
        raise ValueError("Planner requires an ACCEPTED Stage 3 Judge receipt")
    call_dir = contained(root, "calls/planner")
    if (call_dir / "receipt.json").exists():
        raise FileExistsError("Planner receipt already recorded")
    raw_events, parsed = _load_role_events(root, "planner")
    completion_text = parsed["response_text"]
    _write_private(call_dir / "completion.txt", completion_text.encode("utf-8"))

    accepted_plan = None
    status = "INVALID_RESPONSE"
    error = None
    try:
        accepted_plan = creation.checked_plan(completion_text)
        status = "ACCEPTED"
        _write_private_json(call_dir / "accepted_plan.json", accepted_plan)
        coder_prompt = creation.fill_coder_template(prompts["coder"], completion_text)
        _write_private(root / "prompts/coder.txt", coder_prompt)
    except (ValueError, json.JSONDecodeError, KeyError, TypeError) as exc:
        error = str(exc)

    receipt = {
        "schema_version": 1,
        "evidence_type": "DIRECT_GEMINI_CURATOR_PILOT",
        "treatment_label": TREATMENT_LABEL,
        "transport": TRANSPORT,
        "model": MODEL,
        "authentication": AUTHENTICATION,
        "role": "planner",
        "recorded_utc": datetime.now(UTC).isoformat(),
        "judge_receipt_sha256": sha((root / "calls/judge/receipt.json").read_bytes()),
        "prompt_sha256": sha(prompts["planner"]),
        "events_sha256": sha(raw_events),
        "completion_sha256": sha(completion_text.encode("utf-8")),
        "coder_prompt_sha256": (
            sha((root / "prompts/coder.txt").read_bytes()) if status == "ACCEPTED" else None
        ),
        "usage": parsed["usage"],
        "duration_seconds": parsed["duration_seconds"],
        "num_turns": parsed["num_turns"],
        "conversation_id": parsed["conversation_id"],
        "planner_status": status,
        "accepted_plan": accepted_plan,
        "error": error,
    }
    _write_private_json(call_dir / "receipt.json", receipt)
    return receipt


def record_coder(output: Path) -> dict:
    """Validate raw Coder Python output statically without modifying or running it on host."""
    root = followup.private_path(output)
    checked_preflight(root)
    planner_receipt = _read_json(root / "calls/planner/receipt.json")
    if planner_receipt.get("planner_status") != "ACCEPTED":
        raise ValueError("Coder requires an ACCEPTED Stage 4 Planner receipt")
    coder_prompt = contained(root, "prompts/coder.txt")
    if sha(coder_prompt.read_bytes()) != planner_receipt["coder_prompt_sha256"]:
        raise ValueError("prompts/coder.txt differs from the Planner-bound hash")

    call_dir = contained(root, "calls/coder")
    if (call_dir / "receipt.json").exists():
        raise FileExistsError("Coder receipt already recorded")
    raw_events, parsed = _load_role_events(root, "coder")
    raw_code = parsed["response_text"].encode("utf-8")
    _write_private(call_dir / "completion.txt", raw_code)

    eval_dir = root / "workflow/step4_final" / followup.TASK
    eval_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    eval_path = eval_dir / "eval_script.py"
    _write_private(eval_path, raw_code)

    status = "STATIC_REJECTED"
    error = None
    try:
        evaluator.check_static_evaluator(parsed["response_text"])
        status = "STATIC_INTERFACE_CHECKED"
    except ValueError as exc:
        error = str(exc)

    receipt = {
        "schema_version": 1,
        "evidence_type": "DIRECT_GEMINI_CURATOR_PILOT",
        "treatment_label": TREATMENT_LABEL,
        "transport": TRANSPORT,
        "model": MODEL,
        "authentication": AUTHENTICATION,
        "role": "coder",
        "recorded_utc": datetime.now(UTC).isoformat(),
        "planner_receipt_sha256": sha((root / "calls/planner/receipt.json").read_bytes()),
        "prompt_sha256": sha(coder_prompt.read_bytes()),
        "events_sha256": sha(raw_events),
        "evaluator_sha256": sha(raw_code),
        "evaluator_path": eval_path.relative_to(root).as_posix(),
        "usage": parsed["usage"],
        "duration_seconds": parsed["duration_seconds"],
        "num_turns": parsed["num_turns"],
        "conversation_id": parsed["conversation_id"],
        "coder_status": status,
        "error": error,
    }
    _write_private_json(call_dir / "receipt.json", receipt)
    return receipt


def validate_pilot_evaluator(output: Path) -> dict:
    """Execute the 12 isolated Docker controls on the statically checked evaluator."""
    root = followup.private_path(output)
    plan, _, task = checked_preflight(root)
    coder_receipt = _read_json(root / "calls/coder/receipt.json")
    if coder_receipt.get("coder_status") != "STATIC_INTERFACE_CHECKED":
        raise ValueError("Evaluator validation requires a statically checked Coder output")
    if (root / "pilot_receipt.json").exists():
        raise FileExistsError("Pilot receipt already exists")

    eval_path = contained(root, coder_receipt["evaluator_path"])
    report = evaluator.validate_evaluator(
        eval_path,
        evaluator_sha256=coder_receipt["evaluator_sha256"],
        reference=(task / followup.GOLD_RESULT).read_bytes(),
        controls=root / "controls",
        output=root / "evaluator_validation",
    )
    judge_receipt = _read_json(root / "calls/judge/receipt.json")
    planner_receipt = _read_json(root / "calls/planner/receipt.json")

    pilot = {
        "schema_version": 1,
        "evidence_type": "DIRECT_GEMINI_CURATOR_PILOT",
        "treatment_label": TREATMENT_LABEL,
        "workflow_note": EXPECTED_WORKFLOW_NOTE,
        "transport": TRANSPORT,
        "model": MODEL,
        "authentication": AUTHENTICATION,
        "recorded_utc": datetime.now(UTC).isoformat(),
        "preflight_sha256": sha((root / "preflight.json").read_bytes()),
        "handoff_sha256": plan["handoff_sha256"],
        "judge_receipt_sha256": sha((root / "calls/judge/receipt.json").read_bytes()),
        "planner_receipt_sha256": sha((root / "calls/planner/receipt.json").read_bytes()),
        "coder_receipt_sha256": sha((root / "calls/coder/receipt.json").read_bytes()),
        "evaluator_sha256": coder_receipt["evaluator_sha256"],
        "evaluator_validation_sha256": sha(
            (root / "evaluator_validation/evaluator_validation.json").read_bytes()
        ),
        "real_stage3_status": judge_receipt["stage3_status"],
        "real_stage4_status": (
            "GENERATED" if coder_receipt["coder_status"] == "STATIC_INTERFACE_CHECKED" else "FAILED"
        ),
        "evaluator_execution_status": report["validation_status"],
        "actual_docker_start_attempts": report["actual_docker_start_attempts"],
        "mandatory_positive_passed": report["mandatory_positive_passed"],
        "mandatory_negative_passed": report["mandatory_negative_passed"],
        "judge_verdict": judge_receipt["verdict"],
        "planner_method": planner_receipt["accepted_plan"]["method"],
    }
    _write_private_json(root / "pilot_receipt.json", pilot)
    return pilot


def main() -> int:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation",
        choices=(
            "prepare",
            "verify",
            "record-judge",
            "record-planner",
            "record-coder",
            "validate",
        ),
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    handlers = {
        "prepare": prepare,
        "verify": verify,
        "record-judge": record_judge,
        "record-planner": record_planner,
        "record-coder": record_coder,
        "validate": validate_pilot_evaluator,
    }
    try:
        result = handlers[args.operation](args.output)
    except (BackendError, OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
