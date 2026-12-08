"""Resumable curator creation and allowlisted blinded input export."""

import fcntl
import json
import os
import re
import signal
import subprocess
import sys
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


def reserve(root, count, ceiling, task, stage):
    roster = root / "inference-budget.json"
    with (root / ".budget.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ledger = factory.read(roster) if roster.exists() else {"reserved": 0, "reservations": []}
        if ledger["reserved"] + count > ceiling:
            return False
        ledger["reserved"] += count
        ledger["ceiling"] = ceiling
        ledger["reservations"].append({"task": task, "stage": stage, "maximum_calls": count})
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
        return [
            *common,
            "--input-dir",
            str(Path(state["reference"]["directory"]) / "step2_executed"),
            "--judge-engine",
            engine,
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


def bounded_cli(command, workflow, target, timeout):
    with (target / "driver.log").open("xb") as log:
        process = subprocess.Popen(
            command,
            cwd=workflow,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
    if code:
        raise ValueError(f"Pinned workflow driver exited {code}")


def run_stage(stage, target, task, config, source, oracle, state, args):
    task_id = config["task_id"]
    if stage == "reference":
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

    command = stage_command(stage, task, target, args, state)
    bounded_cli(command, args.workflow, target, args.model_timeout)
    if stage == "filter":
        digest = factory.batch.verify_filtered(config, target / "step1_filtered")
        return {"verdict_sha256": digest}
    if stage == "judge":
        folder = target / "step3_validated"
        judge = factory.read(folder / "logs" / f"{task_id}_judge.json")
        if judge["valid"] is not True or json.loads(judge["raw_response"])["valid"] is not True:
            raise ValueError("Judge did not accept the reference")
        if not (folder / task_id).is_dir():
            raise ValueError("Accepted judge artifact is missing")
        return {"confidence": judge.get("confidence")}

    generated = target / "step4_final" / task_id / "eval_script.py"
    raw = generated.read_bytes()
    if not raw or len(raw) > 65_536:
        raise ValueError("Generated evaluator is empty or too large")
    frozen = target / "raw_generated" / "eval_script.py"
    factory.save_blob(frozen, raw)
    return {"raw_evaluator": str(frozen), "raw_evaluator_sha256": factory.batch.sha(raw)}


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


def run_creation(package, root, task, task_id, args):
    config, oracle, source = factory.verified_export(package, task_id)
    record = task / "creation-state.json"
    if record.exists():
        state = factory.read(record)
        if (
            state["backend"] != args.backend
            or state["model"] != args.model
            or state["candidate_sha256"] != factory.recipe_key(config)
        ):
            raise ValueError("Creation identity changed; choose a fresh run directory")
    else:
        state = {stage: {"state": "NOT_RUN"} for stage in STAGES}
        state.update(
            task_id=task_id,
            backend=args.backend,
            model=args.model,
            candidate_sha256=factory.recipe_key(config),
            upstream=factory.batch.D3_PIN,
        )
        factory.atomic_json(record, state)
    if not args.execute_models:
        return state

    for stage in STAGES:
        previous = state[stage]
        if previous["state"] == "PASS":
            continue
        if previous["state"] in ("STARTED", "FAILED") and not args.retry_failed:
            break
        cost = COST.get(stage, 0)
        if cost and not reserve(root, cost, args.inference_budget, task_id, stage):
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
            result = run_stage(stage, target, task, config, source, oracle, state, args)
            state[stage].update(state="PASS", **result)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            state[stage].update(state="FAILED", reason=type(exc).__name__)
        factory.atomic_json(record, state)
        if state[stage]["state"] != "PASS":
            break
    if state["evaluator"]["state"] == "PASS":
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
