#!/usr/bin/env python3
"""Freeze and run the single Zenodo 22652 curator-side Codex follow-up."""

import argparse
import hashlib
import json
import os
import stat
import sys
from datetime import UTC, datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT / "src")]

from scientific_notebook_agents.agents.process import BackendError  # noqa: E402
from scripts import run_zenodo_22652_followup as followup  # noqa: E402
from scripts import validate_zenodo_22652_evaluator as evaluator  # noqa: E402
from scripts import zenodo_22652_codex_transport as transport  # noqa: E402

ROLES = ("judge", "planner", "coder")
SOURCE_LOGIN = PROJECT / ".local/zenodo22652-stage1-codex-home"
PLAN_SLOT = b"[[ZENODO_22652_REVIEWED_PLANNER_RESPONSE_SLOT]]"
PLAN_FILE = "preflight.json"
VERIFICATION_FILE = "verification.json"
APPROVAL_FILE = "approval.json"
METHODOLOGY = "per_scalar_absolute_relative_tolerance"
PLAN_NOTE = (
    '\n\nAdditional curator protocol: return only JSON with exactly keys "method", "atol", '
    '"rtol", "steps". Set method to "per_scalar_absolute_relative_tolerance", both '
    "tolerances to 1e-12, and use a list of 3 to 5 nonempty implementation steps. "
    "Require exact ordered rows, unique JSON keys, integer frame IDs and finite numeric "
    "scalars and two-element vectors. Include graceful rejection of missing or invalid "
    "predictions, and require abs(actual - reference) <= 1e-12 + 1e-12*abs(reference)."
)
CODER_NOTE = (
    "\n\nAdditional curator protocol: return plain Python source. Use only the standard "
    "library (json, math, pathlib, collections, decimal, typing or read-only os.path "
    "helpers). Use the literal relative paths pred_results/kinematics.json and "
    "benchmark/eval_programs/gold_results/kinematics.json. Read only these files. "
    "Use the gold JSON as the numerical reference. Enforce exactly three rows in the "
    "reference frame order, exact row keys, integer frame values (not booleans), a "
    "finite numerical time_s and two-element finite numerical position and velocity "
    "arrays. Reject duplicate JSON keys and nonfinite values. Reject missing, malformed, "
    "or out-of-tolerance predictions by returning (False, a nonempty reason), without "
    "crashing. Compare every numerical coordinate and time using "
    "abs(actual - reference) <= 1e-12 + 1e-12*abs(reference). Do not write files or "
    "use subprocesses, reflection, networking or external libraries."
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json(path: Path) -> dict:
    path = followup.contained(path.parent, path.name)
    if not path.is_file() or path.stat().st_size > 262_144:
        raise ValueError(f"Expected bounded JSON at {path.name}")
    return json.loads(path.read_bytes(), object_pairs_hook=followup.unique_object)


def checked_plan(response: str) -> dict:
    if not isinstance(response, str) or len(response.encode("utf-8")) > 8192:
        raise ValueError("Planner response exceeds its approved disclosure bound")
    plan = json.loads(response, object_pairs_hook=followup.unique_object)
    if (
        not isinstance(plan, dict)
        or set(plan) != {"method", "atol", "rtol", "steps"}
        or plan["method"] != METHODOLOGY
        or plan["atol"] != 1e-12
        or plan["rtol"] != 1e-12
        or not isinstance(plan["steps"], list)
        or not 3 <= len(plan["steps"]) <= 5
        or any(not isinstance(step, str) or not step.strip() for step in plan["steps"])
        or PLAN_SLOT.decode() in response
    ):
        raise ValueError("Planner response does not satisfy the approved scientific schema")
    return plan


def fill_coder_template(template: bytes, planner_response: str) -> bytes:
    if template.count(PLAN_SLOT) != 1 or PLAN_SLOT.decode() in planner_response:
        raise ValueError("Expected exactly one approved planner response slot")
    return template.replace(PLAN_SLOT, planner_response.strip().encode("utf-8"), 1)


def render_prompt(role: str, messages: list) -> bytes:
    sections = []
    for item in messages:
        kind, value = item["role"], item["content"]
        if kind not in {"user", "system"}:
            raise ValueError("Unexpected prompt role")
        if isinstance(value, list):
            if any(chunk.get("type") != "text" for chunk in value):
                raise ValueError("Only reviewed text inputs can be disclosed")
            value = "\n".join(chunk["text"] for chunk in value)
        if not isinstance(value, str):
            raise ValueError("Expected text prompt")
        sections.append(f"{kind.upper()}:\n{value}")
    note = {"judge": "", "planner": PLAN_NOTE, "coder": CODER_NOTE}[role]
    return ("\n\n".join(sections) + note).encode("utf-8")


def freeze_prompts(task: Path, root: Path) -> dict:
    prompts = root / "prompts"
    prompts.mkdir(mode=0o700)
    saved = {}

    def capture(role, messages, _limit):
        prompt = render_prompt(role, messages)
        name = f"{role}.txt" if role != "coder" else "coder-template.txt"
        with (prompts / name).open("xb") as stream:
            stream.write(prompt)
        saved[role] = {"path": f"prompts/{name}", "sha256": sha(prompt), "bytes": len(prompt)}
        if role == "judge":
            return '{"valid":true,"reason":"SYNTHETIC prompt capture","confidence":0.5}'
        if role == "planner":
            return PLAN_SLOT.decode()
        raise ValueError("SYNTHETIC preflight stops before evaluator generation")

    summary = followup.execute_pinned_stages(
        task, root / "SYNTHETIC_prompt_rehearsal", complete=capture, preserve_coder_bytes=True
    )
    if tuple(saved) != ROLES or summary["generation"]["success"]:
        raise ValueError("Pinned workflow did not produce all three reviewed prompt shapes")
    fill_coder_template((prompts / "coder-template.txt").read_bytes(), "SYNTHETIC")
    return saved


def implementation_hashes():
    paths = (
        Path(__file__),
        Path(followup.__file__),
        Path(evaluator.__file__),
        evaluator.WORKER,
        Path(transport.__file__),
    )
    return {path.relative_to(PROJECT).as_posix(): sha(path.read_bytes()) for path in paths}


def prepare(root: Path) -> dict:
    root = followup.private_path(root)
    if root.exists():
        raise ValueError("Use a fresh creation run directory")
    handoff = followup.build_handoff(
        followup.CODEX_RUN, followup.CODEX_RECEIPT_SHA256, root / "handoff"
    )
    task = root / "handoff" / handoff["task"]
    files = followup.read_handoff_files(task)
    prompts = freeze_prompts(task, root)
    defences = transport.prepare(root / "transport")
    evaluator.prepare_controls(files[followup.PREDICTION.as_posix()], root / "controls")
    provenance = _json(followup.PILOT / "protocol.json")
    plan = {
        "schema_version": 1,
        "evidence_type": "OFFLINE_PREFLIGHT",
        "prepared_utc": datetime.now(UTC).isoformat(),
        "source_notebook_id": 22652,
        "source_notebook_commit": provenance["database_row"]["source_commit"],
        "d3_gym_commit": followup.D3_PIN,
        "pinned_sources_sha256": followup.SOURCE_HASHES,
        "handoff_sha256": sha((root / "handoff/handoff.json").read_bytes()),
        "disclosure_sha256": {name: sha(files[name]) for name in followup.DISCLOSURE_FILES},
        "reference_sha256": followup.REFERENCE_SHA256,
        "prompts": prompts,
        "transport": followup.CODEX_TRANSPORT,
        "model": followup.CODEX_MODEL,
        "authentication": "ChatGPT",
        "max_new_cli_invocations": 3,
        "per_cli_timeout_seconds": 300,
        "codex_setup": defences,
        "commands": {
            role: transport.command(role, root / "transport", root / "calls" / role)
            for role in ROLES
        },
        "controls_sha256": sha((root / "controls" / evaluator.CONTROL_RECEIPT).read_bytes()),
        "evaluator_image": evaluator.IMAGE_REFERENCE,
        "implementation_sha256": implementation_hashes(),
        "real_stage3_status": "NOT_RUN",
        "real_stage4_status": "NOT_RUN",
        "evaluator_execution_status": "NOT_RUN",
    }
    followup.write_json(root / PLAN_FILE, plan)
    return plan


def checked_preflight(root: Path) -> tuple[dict, dict[str, bytes], Path]:
    plan = _json(root / PLAN_FILE)
    if plan["implementation_sha256"] != implementation_hashes():
        raise ValueError("Prepared implementation changed after prompt review")
    if sha((root / "controls" / evaluator.CONTROL_RECEIPT).read_bytes()) != plan["controls_sha256"]:
        raise ValueError("Evaluator control receipt changed")
    handoff = json.loads(
        followup.artifact(
            root, "handoff/handoff.json", limit=32_768, expected=plan["handoff_sha256"]
        ),
        object_pairs_hook=followup.unique_object,
    )
    source_run = followup.CODEX_RUN
    source_receipt = json.loads(
        followup.artifact(
            source_run, "stage1_receipt.json", limit=32_768, expected=followup.CODEX_RECEIPT_SHA256
        ),
        object_pairs_hook=followup.unique_object,
    )
    stage1_files, hashes = followup.verify_codex_stage1(
        source_run, source_receipt, followup.CODEX_RECEIPT_SHA256
    )
    if (
        handoff["stage1_transport"] != followup.CODEX_TRANSPORT
        or handoff["stage1_receipt_sha256"] != followup.CODEX_RECEIPT_SHA256
        or handoff["stage2_receipt_sha256"] != followup.ARCHIVE_SHA256
        or handoff["stage2_reference_sha256"] != followup.REFERENCE_SHA256
        or handoff["evidence_type"] != "REUSED_VERIFIED_REFERENCE"
    ):
        raise ValueError("Handoff lineage does not match the two original real receipts")
    reference = followup.read_verified_reference(hashes)
    task = followup.contained(root / "handoff", handoff["task"])
    files = followup.read_handoff_files(task)
    if files != stage1_files | dict.fromkeys(followup.STAGE2_FILES, reference):
        raise ValueError("Prepared handoff differs from the independently verified sources")
    if {name: sha(files[name]) for name in followup.DISCLOSURE_FILES} != plan["disclosure_sha256"]:
        raise ValueError("Prepared prompt disclosure bytes changed")
    if plan["commands"] != {
        role: transport.command(role, root / "transport", root / "calls" / role) for role in ROLES
    }:
        raise ValueError("Prepared Codex command changed after review")
    prompts = {
        role: followup.artifact(root, entry["path"], limit=32_768, expected=entry["sha256"])
        for role, entry in plan["prompts"].items()
    }
    return plan, prompts, task


def verify(root: Path) -> dict:
    root = followup.private_path(root)
    plan, _, _ = checked_preflight(root)
    isolated = transport.verify_offline(root / "transport")
    transport.verify_chatgpt_login(root / "transport", credential_home=SOURCE_LOGIN)
    result = {
        "evidence_type": "OFFLINE_PREFLIGHT",
        "verified_utc": datetime.now(UTC).isoformat(),
        "preflight_sha256": sha((root / PLAN_FILE).read_bytes()),
        "codex_isolation": isolated,
        "chatgpt_login": "PASS_OFFLINE",
        "model": plan["model"],
        "live_access_or_quota": None,
    }
    followup.write_json(root / VERIFICATION_FILE, result)
    return result


def check_approval(root: Path) -> dict:
    if not (root / APPROVAL_FILE).is_file():
        raise ValueError(
            "Explicit approval for all remaining calls and evaluator execution is absent"
        )
    approval = _json(root / APPROVAL_FILE)
    if (
        approval.get("preflight_sha256") != sha((root / PLAN_FILE).read_bytes())
        or approval.get("roles") != list(ROLES)
        or approval.get("disclose_reviewed_curator_gold") is not True
        or approval.get("execute_isolated_evaluator") is not True
        or not isinstance(approval.get("approval_reference"), str)
        or not approval["approval_reference"].strip()
    ):
        raise ValueError("Explicit approval does not match the frozen follow-up")
    return approval


def make_completion(root: Path, prompts: dict):
    """Verify each actual stdin against its approved fixed bytes or sole dynamic slot."""
    raw_plan = None

    def complete(role, messages, _limit):
        nonlocal raw_plan
        prompt = render_prompt(role, messages)
        if role == "coder":
            if raw_plan is None:
                raise ValueError("Coder requires a validated Planner response")
            expected = fill_coder_template(prompts[role], raw_plan)
        else:
            expected = prompts[role]
        if prompt != expected:
            raise ValueError(f"Actual {role} prompt differs from approved bytes")
        raw = transport.complete(role, prompt, root / "transport", root / "calls" / role)
        if role == "planner":
            plan = checked_plan(raw)
            followup.write_json(root / "calls/planner/accepted_plan.json", plan)
            raw_plan = raw
        return raw

    return complete


def _stage_result(result: dict, root: Path, task: Path) -> dict:
    if "judge" not in result["completions"]:
        return {"real_stage3_status": "FAILED"}
    try:
        valid, reason, confidence = followup.validate_judgment(
            (root / "calls/judge/completion.txt").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return {"real_stage3_status": "INVALID_RESPONSE"}
    expected = {"valid": valid, "reason": reason, "confidence": confidence, "task": task.name}
    if result["judge"] != expected:
        return {"real_stage3_status": "FAILED", "failure_reason": "Pinned judge receipt mismatch"}
    if not valid:
        return {"real_stage3_status": "REJECTED"}
    state = {"real_stage3_status": "ACCEPTED", "real_stage4_status": "FAILED"}
    if (
        not result["generation"]["success"]
        or result["evaluator_status"] != "STATIC_INTERFACE_CHECKED"
    ):
        return state
    generated = root / "workflow/step4_final" / task.name / "eval_script.py"
    raw = (root / "calls/coder/completion.txt").read_bytes()
    if generated.read_bytes() != raw or sha(raw) != result["evaluator_sha256"]:
        return state | {"failure_reason": "Generated evaluator differs from raw Coder response"}
    state["real_stage4_status"] = "GENERATED"
    report = evaluator.validate_evaluator(
        generated,
        evaluator_sha256=result["evaluator_sha256"],
        reference=(task / followup.GOLD_RESULT).read_bytes(),
        controls=root / "controls",
        output=root / "evaluator_validation",
    )
    return state | {
        "evaluator_execution_status": report["validation_status"],
        "evaluator_validation_sha256": sha(
            (root / "evaluator_validation/evaluator_validation.json").read_bytes()
        ),
        "actual_docker_start_attempts": report["actual_docker_start_attempts"],
    }


def run_approved(root: Path) -> dict:
    root = followup.private_path(root)
    approval = check_approval(root)
    plan, prompts, task = checked_preflight(root)
    verified = _json(root / VERIFICATION_FILE)
    if verified["preflight_sha256"] != sha((root / PLAN_FILE).read_bytes()):
        raise ValueError("Isolation verification does not match the frozen review")
    if (root / "attempt_started.json").exists():
        raise ValueError("The authorized pipeline attempt has already been consumed")
    # A missing daemon or local image stops the pipeline before any model call.
    docker_probe = root / "docker_preflight"
    docker_probe.mkdir(mode=0o700, exist_ok=True)
    environment = evaluator.inspect_evaluator_environment(docker_probe)
    if environment["image"]["reference"] != plan["evaluator_image"]:
        raise ValueError("Evaluator image differs from the approved image")
    transport.verify_chatgpt_login(root / "transport", credential_home=SOURCE_LOGIN)
    auth = followup.contained(SOURCE_LOGIN, "auth.json")
    mode = auth.stat().st_mode
    if not stat.S_ISREG(mode) or stat.S_IMODE(mode) != 0o600 or auth.stat().st_size > 65_536:
        raise ValueError("Unexpected ChatGPT credential file metadata")
    # The exclusive attempt ledger precedes all provider activity.
    followup.write_json(
        root / "attempt_started.json",
        {
            "preflight_sha256": approval["preflight_sha256"],
            "approval_reference": approval["approval_reference"],
            "started_utc": datetime.now(UTC).isoformat(),
        },
    )
    target = root / "transport/codex-home/auth.json"
    state = {
        "schema_version": 1,
        "evidence_type": "REAL_ATTEMPT",
        "transport": followup.CODEX_TRANSPORT,
        "model": followup.CODEX_MODEL,
        "authentication": "ChatGPT",
        "preflight_sha256": approval["preflight_sha256"],
        "verified_docker_image": environment["image"],
        "approval_reference": approval["approval_reference"],
        "real_stage3_status": "NOT_RUN",
        "real_stage4_status": "NOT_RUN",
        "evaluator_execution_status": "NOT_RUN",
        "actual_docker_start_attempts": 0,
    }
    credential_copied = False
    try:
        with target.open("xb") as dest:
            credential_copied = True
            with auth.open("rb") as source:
                dest.write(source.read(65_537))
        transport.verify_chatgpt_login(root / "transport")
        result = followup.execute_pinned_stages(
            task,
            root / "workflow",
            complete=make_completion(root, prompts),
            preserve_coder_bytes=True,
        )
        state["pinned_workflow"] = result
        state.update(_stage_result(result, root, task))
    except (BackendError, OSError, ValueError, KeyError, TypeError) as error:
        state["failure_reason"] = str(error)
    finally:
        if credential_copied:
            target.unlink(missing_ok=True)
        state["finished_utc"] = datetime.now(UTC).isoformat()
        state["invocation_markers"] = sorted(
            p.name for p in (root / "transport/attempts").glob("*.json")
        )
        state["cli_invocations_attempted"] = len(state["invocation_markers"])
        followup.write_json(root / "creation_receipt.json", state)
    return state


def main() -> int:
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("prepare", "verify", "run"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    action = {"prepare": prepare, "verify": verify, "run": run_approved}[args.operation]
    try:
        result = action(args.output)
    except (BackendError, OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result))
    return int(args.operation == "run" and result["evaluator_execution_status"] != "PASS")


if __name__ == "__main__":
    sys.exit(main())
