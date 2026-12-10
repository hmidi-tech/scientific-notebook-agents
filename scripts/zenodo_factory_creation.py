"""Resumable curator creation and allowlisted blinded input export."""

import fcntl
import ast
import hashlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
from contextlib import nullcontext
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import mkdtemp

from scripts import validate_zenodo_d3_batch_evaluator as evaluator
from scripts import zenodo_task_factory as factory

STAGES = ("filter", "reference", "judge", "evaluator")
COST = {"filter": 1, "judge": 1, "evaluator": 2}


def selected(package, args):
    candidates = factory.read(package / "candidates.json")
    return [
        task
        for task, config in sorted(candidates.items())
        if (not args.task or args.task == task)
        and (not args.id or config["notebook_id"] in args.id)
    ]


def export_solver(package, out, tasks):
    """Copy only instruction and data. The caller provides the solver OS boundary."""
    out = factory.private_root(out)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if set(p.name for p in out.iterdir()) - set(tasks):
        raise ValueError("Blinded export contains entries outside the selected tasks")
    for task in tasks:
        config, _, root = factory.verified_export(package, task)
        allowed = {
            name
            for name in config["files"]
            if name == "task_instruction.txt" or name.startswith("benchmark/datasets/")
        }
        target = out / task
        for entry in target.rglob("*"):
            if entry.is_symlink() or (
                entry.is_file() and entry.relative_to(target).as_posix() not in allowed
            ):
                raise ValueError("Blinded export contains an unapproved path")
        if target.is_symlink():
            raise ValueError("Blinded export task directory must be local")
        for name in sorted(allowed):
            factory.save_blob(target / name, (root / name).read_bytes())


def reserve(root, count, ceiling, task, stage, provider="experiment", provider_ceiling=None):
    roster = root / "inference-budget.json"
    with (root / ".budget.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ledger = factory.read(roster) if roster.exists() else {"reserved": 0, "reservations": []}
        if ledger["reserved"] + count > ceiling:
            return False
        provider_used = sum(row["maximum_calls"] for row in ledger["reservations"]
                            if row.get("provider", "experiment") == provider)
        if provider_ceiling is not None and provider_used + count > provider_ceiling:
            return False
        ledger["reserved"] += count
        ledger["ceiling"] = ceiling
        ledger["reservations"].append({"task": task, "stage": stage,
                                       "provider": provider, "maximum_calls": count})
        factory.atomic_json(roster, ledger)
        return True


def revision(workflow):
    result = (
        subprocess.check_output(
            ["git", "-C", str(workflow), "rev-parse", "HEAD"],
            timeout=5,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
        )
        .decode()
        .strip()
    )
    if result != factory.batch.D3_PIN or not (workflow / "run_d3_creation_workflow.py").is_file():
        raise ValueError("Expected the pinned D3-Gym workflow with its approved CLI patch")
    return result


def strict_judge_patch(workflow):
    """Require the inspected Judge parser in the existing patched checkout."""
    local = Path(__file__).with_name("zenodo_judge_verdict.py")
    installed = workflow / "zenodo_judge_verdict.py"
    judge = workflow / "judge_results.py"
    if (
        not installed.is_file()
        or not judge.is_file()
        or factory.batch.sha(installed.read_bytes()) != factory.batch.sha(local.read_bytes())
        or "from zenodo_judge_verdict import extract_final_verdict" not in judge.read_text()
    ):
        raise ValueError("Pinned workflow lacks the reviewed strict Judge parser patch")


def verified_task(package, task_id):
    """Load a frozen factory package or one of the three legacy pilot tasks."""
    if package.resolve() == factory.batch.BATCH.resolve():
        config, source = factory.batch.checked_candidate(task_id)
        return config, None, source
    return factory.verified_export(package, task_id)


def original_judge_prompt(workflow):
    tree = ast.parse((workflow / "judge_results.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "JUDGE_SYSTEM"
                                                  for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("Pinned Judge prompt is missing")


def judge_input_fingerprint(reference_dir, task_id):
    task = Path(reference_dir) / "step2_executed" / task_id
    paths = [*sorted(task.glob("*.txt")),
             *sorted((task / "dataset_previews").glob("*.preview.txt")),
             *sorted((task / "pred_results").rglob("*"))]
    digest = hashlib.sha256()
    for path in paths:
        if not path.is_file() or path.is_symlink():
            continue
        digest.update(path.relative_to(task).as_posix().encode())
        digest.update(factory.batch.sha(path.read_bytes()).encode())
    if not (task / "task_instruction.txt").is_file() or not (task / "pred_results").is_dir():
        raise ValueError("Judge reference input is incomplete")
    return digest.hexdigest()


def reference_baseline_status(baseline_root, task_id, candidate_sha256,
                              reference_dir, allow_missing=False):
    """Match available baseline outputs and explicitly identify absent baselines."""
    baseline_file = baseline_root / task_id / "creation-state.json"
    if not baseline_file.is_file():
        return "NOT_AVAILABLE" if allow_missing else "MISSING"
    baseline = factory.read(baseline_file)
    if (baseline.get("task_id") != task_id or
            baseline.get("candidate_sha256") != candidate_sha256 or
            baseline.get("reference", {}).get("state") != "PASS" or
            judge_input_fingerprint(baseline["reference"]["directory"], task_id) !=
            judge_input_fingerprint(reference_dir, task_id)):
        return "MISMATCH"
    return "MATCHED"


def tree_fingerprint(root):
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Cached Judge artifact contains a symlink")
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode())
            digest.update(factory.batch.sha(path.read_bytes()).encode())
    return digest.hexdigest()


def closed_cache_path(args, task_id, input_sha256):
    cache = getattr(args, "closed_cache", None)
    if cache is None or getattr(args, "judge_mode", "original") != "closed":
        return None
    key = factory.batch.sha(json.dumps({"task_id": task_id,
                                        "input_sha256": input_sha256,
                                        "condition": args.judge_condition},
                                       sort_keys=True).encode())
    folder = cache / task_id
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder / f"{key}.json"


def cached_judge(cache_path, target, task_id, input_sha256, condition):
    if cache_path is None or not cache_path.is_file():
        return None
    receipt = factory.read(cache_path)
    if (receipt.get("version") != "closed-validation-v1" or
            receipt.get("task_id") != task_id or receipt.get("input_sha256") != input_sha256
            or receipt.get("condition") != condition or receipt.get("valid") is not True):
        raise ValueError("Closed Judge cache identity or validity differs")
    source = Path(receipt["source"])
    if factory.ROOT / "experiments/runs" not in source.resolve().parents:
        raise ValueError("Closed Judge cache source escapes run root")
    if tree_fingerprint(source) != receipt["tree_sha256"]:
        raise ValueError("Closed Judge cache artifact changed")
    verdict = factory.read(source / "logs" / f"{task_id}_judge.json")
    provenance = factory.read(source / "validation-provenance.json")
    if (verdict.get("valid") is not True or verdict.get("task") != task_id or
            set(verdict) != {"task", "valid", "reason", "confidence"} or
            provenance.get("version") != "closed-validation-v1" or
            provenance.get("task_id") != task_id or
            provenance.get("reference_sha256") != input_sha256 or
            provenance.get("judge_model") != condition["model"] or
            provenance.get("judge_provider") != condition.get("provider") or
            provenance.get("prompt_sha256") != condition.get("prompt_sha256") or
            provenance.get("verdict") != "PASS"):
        raise ValueError("Closed Judge cache does not contain a positive verdict")
    shutil.copytree(source, target / "step3_validated")
    return {"confidence": verdict["confidence"], "input_sha256": input_sha256,
            "verdict_sha256": factory.batch.sha((target / "step3_validated/logs" /
                                                f"{task_id}_judge.json").read_bytes()),
            "cache_reused": str(cache_path)}


def publish_closed_judge(cache_path, target, task_id, input_sha256, condition):
    if cache_path is None:
        return
    source = target / "step3_validated"
    verdict = factory.read(source / "logs" / f"{task_id}_judge.json")
    provenance = factory.read(source / "validation-provenance.json")
    if (verdict.get("valid") is not True or provenance.get("verdict") != "PASS" or
            provenance.get("reference_sha256") != input_sha256):
        return
    factory.atomic_json(cache_path, {"version": "closed-validation-v1",
                                     "task_id": task_id, "input_sha256": input_sha256,
                                     "condition": condition, "valid": True,
                                     "source": str(source),
                                     "tree_sha256": tree_fingerprint(source)})


def stage_command(stage, task, target, args, state):
    number = {"filter": "1", "judge": "3", "evaluator": "4"}[stage]
    common = [
        sys.executable,
        "run_d3_creation_workflow.py",
        "--start-from",
        number,
        "--stop-at",
        number,
        "--output-dir",
        str(target),
    ]
    engine = f"claude_cli:{args.model}" if args.backend == "claude_cli" else "codex_cli"
    if stage == "filter":
        flags = ["--filter-model", args.model] if args.backend == "claude_cli" else []
        return [
            *common,
            "--input-dir",
            str(task / "matched_tasks"),
            "--filter-workers",
            "1",
            "--filter-backend",
            args.backend,
            *flags,
        ]
    if stage == "judge":
        mode = getattr(args, "judge_mode", "original")
        if mode != "original":
            return [sys.executable, str(factory.ROOT / "scripts/zenodo_judge_condition.py"),
                    "--workflow", str(args.workflow), "--input-dir",
                    str(Path(state["reference"]["directory"]) / "step2_executed"),
                    "--output-dir", str(target / "step3_validated"),
                    "--mode", mode, "--model", getattr(args, "judge_model", None) or args.model,
                    *(["--provider", args.judge_provider, "--trace-dir",
                       str(target / "raw_model_responses"), "--task-id", state["task_id"],
                       "--reference-sha256", state["judge"]["input_sha256"]]
                      if mode == "closed" else []),
                    *(["--codex-timeout", str(args.model_timeout - 30)]
                      if mode == "closed" and args.judge_provider == "codex_cli_chatgpt"
                      else [])]
        judge_engine = (f"claude_cli:{getattr(args, 'judge_model', None) or args.model}"
                        if args.backend == "claude_cli" else engine)
        return [
            *common,
            "--input-dir",
            str(Path(state["reference"]["directory"]) / "step2_executed"),
            "--judge-engine",
            judge_engine,
            "--judge-workers",
            "1",
        ]
    return [
        *common,
        "--input-dir",
        str(Path(state["judge"]["directory"]) / "step3_validated"),
        "--eval-engine",
        engine,
        "--eval-workers",
        "1",
    ]


def bounded_cli(command, workflow, target, timeout, stage=None, closed_provider=None):
    environment = os.environ.copy()
    if closed_provider is not None:
        allowed_key = {"openai": "OPENAI_API_KEY",
                       "anthropic": "ANTHROPIC_API_KEY"}.get(closed_provider)
        environment = {key: value for key, value in environment.items()
                       if not key.upper().startswith(("ALIBABA", "DASHSCOPE", "CLAUDE"))
                       and (not key.upper().startswith(("OPENAI", "ANTHROPIC"))
                            or (allowed_key is not None and key == allowed_key))}
    if stage is not None:
        real_cli = shutil.which("claude")
        if real_cli is None:
            raise OSError("Claude CLI executable is unavailable")
        shim = factory.ROOT / "scripts/zenodo_claude_trace.py"
        bin_dir = target / "cli-bin"
        bin_dir.mkdir()
        (bin_dir / "claude").symlink_to(shim)
        environment.update(
            PATH=f"{bin_dir}:{environment.get('PATH', '')}",
            ZENODO_REAL_CLAUDE=real_cli,
            ZENODO_CLAUDE_TRACE=str(target / "raw_model_responses"),
            ZENODO_CLAUDE_CALL_LIMIT=str(COST[stage]),
        )
    with (target / "driver.log").open("xb") as log:
        process = subprocess.Popen(
            command,
            cwd=workflow,
            env=environment,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            code = process.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise
    if code:
        raise ValueError(f"Pinned workflow driver exited {code}")


def isolated_evaluator_workflow(workflow, target):
    """Keep upstream timestamp-named Stage 4 logs local to one attempt."""
    workdir = target / "workflow"
    workdir.mkdir()
    for name in ("run_d3_creation_workflow.py", "generate_eval_scripts.py",
                 "engine", "utils"):
        source = workflow / name
        if not source.exists():
            raise ValueError(f"Pinned evaluator workflow lacks {name}")
        (workdir / name).symlink_to(source, target_is_directory=source.is_dir())
    return workdir


def run_stage(stage, target, task, config, source, oracle, state, args):
    task_id = config["task_id"]
    if stage == "reference":
        if getattr(args, "archive_intake", False):
            from scripts import d3_archive_intake

            return d3_archive_intake.execute_reference(
                config, source, target, args.execution_seconds
            )
        filtered = Path(state["filter"]["directory"]) / "step1_filtered"
        result = factory.batch.execute_reference(
            task_id,
            config,
            source,
            target,
            filtered,
            oracle_rows=oracle,
            manifest_hash=factory.recipe_key(config),
            execution_seconds=args.execution_seconds,
        )
        if result["status"] != "REFERENCE_VALIDATED":
            raise ValueError(result.get("reason", result["status"]))
        return {}

    if stage == "judge":
        state[stage]["input_sha256"] = judge_input_fingerprint(
            state["reference"]["directory"], task_id)
        state[stage]["condition"] = getattr(args, "judge_condition", None)
    command = stage_command(stage, task, target, args, state)
    if stage == "evaluator":
        if getattr(args, "archive_intake", False):
            workdir = isolated_evaluator_workflow(args.workflow, target)
            bounded_cli(command, workdir, target, args.model_timeout,
                        stage if args.backend == "claude_cli" else None)
        else:
            # Older runs use the original shared workflow log directory.
            guard = factory.ROOT / "experiments/runs/.d3-stage4.lock"
            guard.parent.mkdir(parents=True, exist_ok=True)
            with guard.open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                bounded_cli(command, args.workflow, target, args.model_timeout,
                            stage if args.backend == "claude_cli" else None)
    elif (stage == "judge" and getattr(args, "archive_intake", False)
          and getattr(args, "judge_provider", None) == "codex_cli_chatgpt"):
        guard = factory.ROOT / "experiments/runs/.d3-archive-codex-judge.lock"
        with guard.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            bounded_cli(command, args.workflow, target, args.model_timeout,
                        closed_provider=args.judge_provider)
    else:
        bounded_cli(command, args.workflow, target, args.model_timeout,
                    stage if args.backend == "claude_cli" and
                    (stage != "judge" or getattr(args, "judge_mode", "original") != "closed")
                    else None,
                    args.judge_provider if stage == "judge" and
                    getattr(args, "judge_mode", "original") == "closed" else None)
    if stage == "filter":
        digest = factory.batch.verify_filtered(config, target / "step1_filtered")
        return {"verdict_sha256": digest}
    if stage == "judge":
        folder = target / "step3_validated"
        judge = factory.read(folder / "logs" / f"{task_id}_judge.json")
        closed = getattr(args, "judge_mode", "original") == "closed"
        if closed:
            provenance = factory.read(folder / "validation-provenance.json")
            if (provenance.get("version") != "closed-validation-v1" or
                    provenance.get("task_id") != task_id or
                    provenance.get("judge_model") != args.judge_model or
                    provenance.get("judge_provider") != args.judge_provider or
                    (args.judge_provider == "codex_cli_chatgpt" and
                     provenance.get("cli_version") != "0.155.1") or
                    provenance.get("prompt_sha256") != args.judge_condition["prompt_sha256"] or
                    provenance.get("reference_sha256") != state[stage]["input_sha256"] or
                    provenance.get("manual_review_status") != "NOT_REVIEWED" or
                    not isinstance(provenance.get("timestamp"), str) or
                    provenance.get("verdict") not in
                    ("PASS", "REJECT", "INVALID_RESPONSE", "PROVIDER_FAILURE") or
                    judge.get("valid") is not (provenance.get("verdict") == "PASS") or
                    set(judge) != {"task", "valid", "reason", "confidence"}):
                raise ValueError("Invalid closed validation provenance")
            if provenance["verdict"] == "PROVIDER_FAILURE":
                raise ValueError("Judge provider failure")
        if (
            judge.get("task") != task_id
            or type(judge.get("valid")) is not bool
            or not isinstance(judge.get("reason"), str)
            or not judge["reason"].strip()
            or type(judge.get("confidence")) not in (int, float)
            or not math.isfinite(judge["confidence"])
            or not 0 <= judge["confidence"] <= 1
            or (not closed and (not isinstance(judge.get("raw_response"), str)
                                or not judge["raw_response"].strip()))
        ):
            raise ValueError("Invalid structured Judge receipt")
        if judge["valid"] is not True:
            raise ValueError("Judge did not accept the reference")
        if not (folder / task_id).is_dir():
            raise ValueError("Accepted judge artifact is missing")
        return {"confidence": judge["confidence"],
                "verdict_sha256": factory.batch.sha((folder / "logs" /
                                                    f"{task_id}_judge.json").read_bytes())}

    generated = target / "step4_final" / task_id / "eval_script.py"
    raw = generated.read_bytes()
    if not raw or len(raw) > 65_536:
        raise ValueError("Generated evaluator is empty or too large")
    frozen = target / "raw_generated" / "eval_script.py"
    factory.save_blob(frozen, raw)
    result = {"raw_evaluator": str(frozen), "raw_evaluator_sha256": factory.batch.sha(raw)}
    if getattr(args, "judge_condition", None) is not None:
        result["judge_verdict_sha256"] = state["judge"]["verdict_sha256"]
    return result


def completed_interrupted_evaluator(target, task_id):
    """Freeze a completed Stage 4 attempt whose state write was interrupted."""
    log = target / "driver.log"
    generated = target / "step4_final" / task_id / "eval_script.py"
    trace = target / "raw_model_responses"
    if not log.is_file() or not generated.is_file() or generated.is_symlink():
        return None
    output = log.read_text(errors="replace")
    if ("[OK] Step 4: Generate Eval Scripts" not in output or
            f"Final output: {target / 'step4_final'}" not in output or
            "Pipeline complete in " not in output):
        return None
    if ({p.name for p in trace.glob("call-*.started")} !=
            {"call-01.started", "call-02.started"} or
            {p.name for p in trace.glob("call-*.json")} !=
            {"call-01.json", "call-02.json"}):
        return None
    for number in (1, 2):
        receipt = factory.read(trace / f"call-{number:02d}.json")
        response = trace / f"call-{number:02d}.stdout"
        if receipt.get("exit_code") != 0 or not response.is_file():
            return None
    raw = generated.read_bytes()
    if not raw or len(raw) > 65_536:
        return None
    frozen = target / "raw_generated" / "eval_script.py"
    factory.save_blob(frozen, raw)
    return {"raw_evaluator": str(frozen),
            "raw_evaluator_sha256": factory.batch.sha(raw),
            "reconciled_after_interruption": True}


def controls_for(task, config, source, oracle, state, args):
    info = state["evaluator"]
    raw = Path(info["raw_evaluator"])
    if factory.batch.sha(raw.read_bytes()) != info["raw_evaluator_sha256"]:
        raise ValueError("Raw generated evaluator changed after generation")
    choices = {"raw": raw}
    if args.reviewed_evaluators:
        reviewed = args.reviewed_evaluators / config["task_id"] / "eval_script.py"
        if reviewed.is_file():
            saved = task / "reviewed" / f"{factory.batch.sha(reviewed.read_bytes())}.py"
            factory.save_blob(saved, reviewed.read_bytes())
            choices["reviewed"] = saved
    for label, path in choices.items():
        digest = factory.batch.sha(path.read_bytes())
        folder = task / f"controls_{label}_{digest[:12]}"
        receipt = folder / "evaluator-controls.json"
        if receipt.is_file():
            result = factory.read(receipt)
        else:
            actual = Path(mkdtemp(dir=task, prefix=".controls-"))
            result = evaluator.validate(
                config,
                source,
                path,
                Path(state["reference"]["directory"]),
                actual,
                oracle_rows=oracle,
            )
            if folder.exists():
                raise ValueError("Existing incomplete controls directory")
            actual.rename(folder)
        state[f"{label}_controls"] = {
            "state": "PASS" if result["passed"] else "FAIL",
            "receipt": str(receipt),
        }


def create_task(package, root, task_id, args):
    task = root / task_id
    task.mkdir(mode=0o700, exist_ok=True)
    with (task / ".creation.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return run_creation(package, root, task, task_id, args)


def failure_category(stage, error, target=None):
    if str(error).startswith("Closed Judge cache"):
        return "INFRASTRUCTURE_ERROR"
    if stage == "judge" and str(error).startswith("Judge provider failure"):
        return "PROVIDER_FAILURE"
    if stage == "judge" and target is not None:
        provenance = target / "step3_validated/validation-provenance.json"
        if provenance.is_file():
            verdict = factory.read(provenance).get("verdict")
            if verdict == "REJECT":
                return "SCIENTIFIC_REJECTION"
            if verdict == "INVALID_RESPONSE":
                return "INVALID_MODEL_RESPONSE"
            if verdict == "PROVIDER_FAILURE":
                return "PROVIDER_FAILURE"
    log = target / "driver.log" if target is not None else None
    if log is not None and log.is_file():
        with log.open("rb") as stream:
            if b"INVALID_MODEL_RESPONSE" in stream.read(262_144):
                return "INVALID_MODEL_RESPONSE"
    if stage == "filter" and target is not None:
        reports = list((target / "step1_filtered" / "logs").glob("filter_results_*.json"))
        if len(reports) == 1:
            rows = factory.read(reports[0]).get("results", [])
            if len(rows) == 1:
                row = rows[0]
                if str(row.get("error", "")).startswith("Filtered out:"):
                    return "SCIENTIFIC_REJECTION"
                verdict = row.get("filter_result")
                if not isinstance(verdict, dict) or verdict.get("valid") is None:
                    return "INVALID_MODEL_RESPONSE"
    if stage == "judge" and str(error) == "Judge did not accept the reference":
        if target is not None:
            reports = list((target / "step3_validated/logs").glob("*_judge.json"))
            if len(reports) == 1:
                verdict = factory.read(reports[0])
                if str(verdict.get("reason", "")).startswith("Exception:"):
                    return "PROVIDER_FAILURE"
        return "SCIENTIFIC_REJECTION"
    if stage == "judge" and str(error) == "Invalid structured Judge receipt":
        return "INVALID_MODEL_RESPONSE"
    if stage == "reference":
        return "REFERENCE_EXECUTION_FAILURE"
    if str(error).startswith("Pinned workflow driver exited"):
        return "INFRASTRUCTURE_ERROR"
    if isinstance(error, (OSError, subprocess.SubprocessError)):
        return "INFRASTRUCTURE_ERROR"
    return "CREATION_STAGE_FAILURE"


def run_creation(package, root, task, task_id, args):
    if getattr(args, "archive_intake", False):
        config = args.intake_configs[task_id]
        oracle = None
        source = args.prepared_inputs / "matched_tasks" / task_id
        factory.batch.checked_payload(config, source)
    else:
        config, oracle, source = verified_task(package, task_id)
    if getattr(args, "prepared_inputs", None) is not None:
        source = args.prepared_inputs / "matched_tasks" / task_id
        factory.batch.checked_payload(config, source)
    record = task / "creation-state.json"
    if record.exists():
        state = factory.read(record)
        if (
            state["backend"] != args.backend
            or state["model"] != args.model
            or state["candidate_sha256"] != factory.recipe_key(config)
        ):
            raise ValueError("Creation identity changed; choose a fresh run directory")
        condition = getattr(args, "judge_condition", None)
        legacy_original = (state.get("judge_condition") is None and
                           getattr(args, "judge_mode", "original") == "original" and
                           getattr(args, "judge_model", None) is None)
        if condition is not None and state.get("judge_condition") != condition and not legacy_original:
            raise ValueError("Judge condition changed; choose a fresh run directory")
    else:
        state = {stage: {"state": "NOT_RUN"} for stage in STAGES}
        state.update(
            task_id=task_id,
            backend=args.backend,
            model=args.model,
            candidate_sha256=factory.recipe_key(config),
            upstream=factory.batch.D3_PIN,
            **({"judge_condition": args.judge_condition}
               if getattr(args, "judge_condition", None) is not None else {}),
        )
        factory.atomic_json(record, state)
    if not args.execute_models:
        return state

    for stage in STAGES:
        if stage == "judge" and getattr(args, "reference_baseline", None) is not None:
            baseline_status = reference_baseline_status(
                args.reference_baseline, task_id, factory.recipe_key(config),
                state["reference"]["directory"],
                getattr(args, "allow_missing_reference_baseline", False))
            if baseline_status == "NOT_AVAILABLE":
                state["reference_comparison"] = {
                    "status": "NOT_AVAILABLE",
                    "reference_sha256": judge_input_fingerprint(
                        state["reference"]["directory"], task_id)}
                factory.atomic_json(record, state)
            elif baseline_status != "MATCHED":
                state[stage] = {"state": "BLOCKED_REFERENCE_MISMATCH",
                                "reason": f"Reference baseline {baseline_status.lower()}"}
                factory.atomic_json(record, state)
                break
        previous = state[stage]
        if previous["state"] == "PASS":
            if getattr(args, "archive_intake", False):
                if stage == "filter":
                    accepted = factory.batch.verify_filtered(
                        config, Path(previous["directory"]) / "step1_filtered")
                    if accepted != previous.get("verdict_sha256"):
                        raise ValueError("Passed Filter verdict receipt changed")
                elif stage == "reference":
                    from scripts import d3_archive_intake

                    d3_archive_intake.verify_reference(config, previous["directory"])
                elif stage == "evaluator":
                    raw = Path(previous["raw_evaluator"])
                    generated = (Path(previous["directory"]) / "step4_final" /
                                 task_id / "eval_script.py")
                    expected = previous.get("raw_evaluator_sha256")
                    if (not raw.is_file() or not generated.is_file() or
                            factory.batch.sha(raw.read_bytes()) != expected or
                            factory.batch.sha(generated.read_bytes()) != expected):
                        raise ValueError("Passed evaluator artifact changed")
            if stage == "judge" and state.get("judge_condition") is not None:
                expected = judge_input_fingerprint(state["reference"]["directory"], task_id)
                if previous.get("input_sha256") != expected:
                    raise ValueError("Passed Judge input fingerprint changed")
                verdict_file = (Path(previous["directory"]) / "step3_validated/logs" /
                                f"{task_id}_judge.json")
                if previous.get("verdict_sha256") != factory.batch.sha(verdict_file.read_bytes()):
                    raise ValueError("Passed Judge verdict receipt changed")
            if stage == "evaluator" and state.get("judge_condition") is not None:
                if previous.get("judge_verdict_sha256") != state["judge"].get("verdict_sha256"):
                    raise ValueError("Evaluator Judge input changed")
            continue
        if (stage == "evaluator" and previous["state"] == "STARTED" and
                getattr(args, "archive_intake", False)):
            recovered = completed_interrupted_evaluator(
                Path(previous["directory"]), task_id)
            if recovered is not None:
                state.setdefault("attempt_history", {}).setdefault(stage, []).append(
                    previous.copy())
                previous.update(state="PASS", **recovered,
                                judge_verdict_sha256=state["judge"]["verdict_sha256"])
                factory.atomic_json(record, state)
                continue
        if previous["state"] in ("STARTED", "FAILED") and not args.retry_failed:
            break
        if previous["state"] in ("STARTED", "FAILED"):
            state.setdefault("attempt_history", {}).setdefault(stage, []).append(previous.copy())
        input_sha = (judge_input_fingerprint(state["reference"]["directory"], task_id)
                     if stage == "judge" and getattr(args, "judge_condition", None) is not None
                     else None)
        cache_path = (closed_cache_path(args, task_id, input_sha)
                      if input_sha is not None else None)
        guard = cache_path.with_suffix(".lock") if cache_path is not None else None
        context = guard.open("a") if guard is not None else nullcontext()
        with context as cache_lock:
            if cache_lock is not None:
                fcntl.flock(cache_lock, fcntl.LOCK_EX)
            target = None
            cached = cache_path is not None and cache_path.is_file()
            cost = 0 if cached else COST.get(stage, 0)
            provider = (args.judge_provider if stage == "judge" and
                        getattr(args, "judge_mode", "original") == "closed" else "experiment")
            provider_ceiling = (getattr(args, "judge_inference_budget", None)
                                if provider != "experiment" else None)
            if cost and not reserve(root, cost, args.inference_budget, task_id, stage,
                                    provider, provider_ceiling):
                state[stage] = {"state": "BLOCKED_BUDGET"}
                factory.atomic_json(record, state)
                break
            if stage == "filter":
                matched = task / "matched_tasks"
                old = matched / task_id
                if not old.exists():
                    factory.batch.copy_candidate(config, source, matched)
                else:
                    factory.batch.checked_payload(config, old)
            target = Path(mkdtemp(dir=task, prefix=f"{stage}-"))
            state[stage] = {"state": "STARTED", "directory": str(target)}
            factory.atomic_json(record, state)
            try:
                result = (cached_judge(cache_path, target, task_id, input_sha,
                                       args.judge_condition) if cached else None)
                if result is None:
                    result = run_stage(stage, target, task, config, source, oracle, state, args)
                    if stage == "judge":
                        publish_closed_judge(cache_path, target, task_id, input_sha,
                                             getattr(args, "judge_condition", None))
                state[stage].update(state="PASS", **result)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                state[stage].update(state="FAILED", reason=f"{type(exc).__name__}: {exc}"[:500],
                                    failure_category=failure_category(stage, exc, target))
            factory.atomic_json(record, state)
        if state[stage]["state"] != "PASS":
            break
    if state["evaluator"]["state"] == "PASS" and not getattr(args, "creation_only", False):
        try:
            controls_for(task, config, source, oracle, state, args)
        except (OSError, ValueError, SyntaxError, subprocess.SubprocessError) as exc:
            state["controls"] = {"state": "FAILED", "reason": type(exc).__name__}
        factory.atomic_json(record, state)
    return state


def run_cli(args):
    if not args.package or not args.output:
        raise ValueError("Creation and solver export require --package and --output")
    package = args.package.resolve()
    tasks = selected(package, args)
    if not tasks:
        raise ValueError("No validated task selected")
    if args.action == "solver-export":
        export_solver(package, args.output, tasks)
        print(json.dumps({"solver_inputs_exported": len(tasks), "solver_execution": "NOT_RUN"}))
        return 0
    root = factory.private_root(args.output)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if args.execute_models:
        if not args.workflow or not 1 <= args.inference_budget <= 200:
            raise ValueError(
                "Live creation requires an approved workflow and explicit CLI call budget"
            )
        if args.backend == "claude_cli" and not args.model:
            raise ValueError("Claude backend requires an explicitly authorized model")
        if args.model and not re.fullmatch(r"[A-Za-z0-9_.:/-]+", args.model):
            raise ValueError("Invalid model selector")
        args.workflow = args.workflow.resolve()
        revision(args.workflow)
        strict_judge_patch(args.workflow)
    with ThreadPoolExecutor(max_workers=args.execution_workers) as workers:
        pending = [(task, workers.submit(create_task, package, root, task, args)) for task in tasks]
        for task, future in pending:
            try:
                result = future.result()
                print(
                    json.dumps({"task": task, **{name: result[name]["state"] for name in STAGES}})
                )
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                print(json.dumps({"task": task, "state": "BLOCKED", "reason": str(exc)}))
    return 0
