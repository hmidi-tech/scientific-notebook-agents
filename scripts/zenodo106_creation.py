"""Prepare and run the accepted Zenodo queue through D3-Gym Stages 1–4.

No action in this module runs Stage 5 or a solver. Model calls require the
explicit ``run --execute`` switch and a positive cumulative call ceiling.
"""

import argparse
import csv
import io
import json
import os
import re
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import mkdtemp
from types import SimpleNamespace

from scripts import zenodo_codex_judge as codex_judge
from scripts import zenodo_factory_creation as creation
from scripts import zenodo_judge_condition as judge_condition
from scripts import zenodo_task_factory as factory

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "reports/zenodo-accepted-tasks.json"
QUEUE = ROOT / "reports/zenodo-runnable-queue.json"
RUNS = ROOT / "experiments/runs"
ELIGIBLE = "ELIGIBLE_PENDING_REVIEW"
PENDING = "PENDING_INSTITUTIONAL_PERMISSION"
TASK_ID = re.compile(r"task_zenodo_[0-9]+(?:_[a-z][a-z0-9_]{1,40})?")
STAGES = creation.STAGES


def under_runs(path):
    resolved = path.resolve()
    if RUNS.resolve() not in resolved.parents:
        raise ValueError("Output must be beneath experiments/runs")
    return resolved


def accepted_queue():
    inventory_bytes = INVENTORY.read_bytes()
    queue_bytes = QUEUE.read_bytes()
    inventory = json.loads(inventory_bytes)
    queue = json.loads(queue_bytes)
    records = inventory["tasks"]
    indexed = {}
    for record in records:
        task_id = record["task_id"]
        if task_id in indexed or not TASK_ID.fullmatch(task_id):
            raise ValueError(f"Duplicate or invalid accepted task ID: {task_id}")
        if record["acceptance_status"] != "FINAL_ACCEPTED":
            raise ValueError(f"Inventory contains a task without FINAL_ACCEPTED: {task_id}")
        if record["training_permission_status"] not in (ELIGIBLE, PENDING):
            raise ValueError(f"Unknown inventory permission value: {task_id}")
        indexed[task_id] = record
    runnable = queue["runnable_tasks"]
    seen = set()
    selected = []
    for row in runnable:
        task_id = row["task_id"]
        if task_id in seen or task_id not in indexed:
            raise ValueError(f"Duplicate or unaccepted runnable task: {task_id}")
        seen.add(task_id)
        record = indexed[task_id]
        permission = row["training_permission_status"]
        if (
            permission not in (ELIGIBLE, PENDING)
            or permission != record["training_permission_status"]
        ):
            raise ValueError(f"Inconsistent permission value: {task_id}")
        if row["runnable_from_git"] is not True or row["problems"]:
            raise ValueError(f"Runnable queue has unresolved package problems: {task_id}")
        if permission == ELIGIBLE:
            selected.append(record)
    if seen != set(indexed) or len(indexed) != 112 or len(selected) != 106:
        raise ValueError("Expected 112 accepted, 106 eligible and 6 permission-pending tasks")
    if set(indexed) - {r["task_id"] for r in selected} != {
        row["task_id"] for row in runnable if row["training_permission_status"] == PENDING
    }:
        raise ValueError("Permission-pending split differs from the accepted inventory")
    verified = []
    for record in sorted(selected, key=lambda item: item["task_id"]):
        task_id = record["task_id"]
        package = (ROOT / record["paths"]["package"]).resolve()
        if ROOT not in package.parents:
            raise ValueError(f"Package escapes project root: {task_id}")
        config, _, source = creation.verified_task(package, task_id)
        if source.resolve() != package / "matched_tasks" / task_id:
            raise ValueError(f"Package task path differs from inventory: {task_id}")
        essential = {"task_instruction.txt", "gold_program.py"}
        files = set(config["files"])
        actual = {p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()}
        if (
            not essential <= files
            or not any(name.startswith("benchmark/datasets/") for name in files)
            or actual != files
            or any(p.is_symlink() for p in source.rglob("*"))
        ):
            raise ValueError(f"Incomplete or unexpected matched task contents: {task_id}")
        if (
            record["paths"]["task_instruction"]
            != (source / "task_instruction.txt").relative_to(ROOT).as_posix()
        ):
            raise ValueError(f"Inventory task path differs from package: {task_id}")
        verified.append(
            {
                "task_id": task_id,
                "notebook_id": record["notebook_id"],
                "domain": record.get("domain"),
                "title": record.get("title"),
                "package": package.relative_to(ROOT).as_posix(),
                "candidate_sha256": factory.recipe_key(config),
                "files": config["files"],
            }
        )
    return {
        "status": "VERIFIED_ELIGIBLE_QUEUE",
        "accepted_total": len(indexed),
        "eligible_total": len(verified),
        "permission_pending_total": len(indexed) - len(verified),
        "inventory_sha256": factory.batch.sha(inventory_bytes),
        "queue_sha256": factory.batch.sha(queue_bytes),
        "tasks": verified,
    }


def verify_prepared(path, manifest):
    actual_ids = {p.name for p in (path / "matched_tasks").iterdir()}
    expected_ids = {item["task_id"] for item in manifest["tasks"]}
    if actual_ids != expected_ids:
        raise ValueError("Prepared task directory set differs from the 106-task queue")
    for item in manifest["tasks"]:
        folder = path / "matched_tasks" / item["task_id"]
        actual = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
        if actual != set(item["files"]) or any(p.is_symlink() for p in folder.rglob("*")):
            raise ValueError(f"Prepared task has missing or extra files: {item['task_id']}")
        factory.batch.checked_payload({"files": item["files"]}, folder)


def prepare(destination, model_key, queue):
    destination = under_runs(destination)
    if destination.exists():
        manifest = factory.read(destination / "manifest.json")
        if manifest != {**queue, "model_key": model_key}:
            raise ValueError("Existing prepared input manifest differs from the current queue")
        verify_prepared(destination, manifest)
        return manifest
    destination.parent.mkdir(parents=True, exist_ok=True)
    staged = Path(mkdtemp(dir=destination.parent, prefix=f".{destination.name}-"))
    for item in queue["tasks"]:
        source = ROOT / item["package"] / "matched_tasks" / item["task_id"]
        factory.batch.copy_candidate(
            {"task_id": item["task_id"], "files": item["files"]}, source, staged / "matched_tasks"
        )
    manifest = {**queue, "model_key": model_key}
    factory.atomic_json(staged / "manifest.json", manifest)
    verify_prepared(staged, manifest)
    staged.rename(destination)
    return manifest


def load_prepared(path, expected_key):
    path = under_runs(path)
    manifest = factory.read(path / "manifest.json")
    if manifest.get("model_key") != expected_key:
        raise ValueError("Input directory belongs to a different model")
    fresh = accepted_queue()
    if manifest != {**fresh, "model_key": expected_key}:
        raise ValueError("Prepared inputs differ from the authoritative accepted queue")
    verify_prepared(path, manifest)
    return path, manifest


def select_tasks(manifest, task_ids, offset, limit):
    tasks = manifest["tasks"]
    if task_ids:
        wanted = set(task_ids)
        if (
            len(wanted) != len(task_ids)
            or len(wanted) > 20
            or wanted - {row["task_id"] for row in tasks}
        ):
            raise ValueError("Requested tasks are duplicate or outside the 106 eligible tasks")
        return [row for row in tasks if row["task_id"] in wanted]
    if not 0 <= offset < len(tasks) or not 1 <= limit <= 20:
        raise ValueError("Select a batch offset and a limit of 1–20")
    return tasks[offset : offset + limit]


def creation_report(manifest, output):
    ledger_path = output / "inference-budget.json"
    ledger = (
        factory.read(ledger_path) if ledger_path.is_file() else {"reserved": 0, "reservations": []}
    )
    reservations = Counter()
    provider_reservations = Counter()
    for row in ledger["reservations"]:
        reservations[row["task"]] += row["maximum_calls"]
        provider_reservations[row.get("provider", "experiment")] += row["maximum_calls"]
    rows = []
    for item in manifest["tasks"]:
        task_id = item["task_id"]
        record = output / task_id / "creation-state.json"
        state = factory.read(record) if record.is_file() else {}
        stages = {name: state.get(name, {}).get("state", "NOT_RUN") for name in STAGES}
        failed = [(name, state[name]) for name in STAGES if stages[name] == "FAILED"]
        blocked = [(name, state[name]) for name in STAGES if stages[name].startswith("BLOCKED")]
        history = state.get("attempt_history", {})
        initial = {
            name: (history.get(name) or [state.get(name, {"state": "NOT_RUN"})])[0].get(
                "state", "NOT_RUN"
            )
            for name in STAGES
        }
        observed = sum(
            len(list((output / task_id).glob(f"{stage}-*/raw_model_responses/call-*.started")))
            for stage in creation.COST
        )
        reported_usd = 0.0
        token_input = token_output = 0
        for response in (output / task_id).glob("*/raw_model_responses/call-*.stdout"):
            try:
                wire = json.loads(response.read_text(encoding="utf-8"))
            except (UnicodeError, ValueError):
                continue
            reported_usd += wire.get("total_cost_usd") or 0.0
            usage = wire.get("usage") or {}
            token_input += usage.get("input_tokens") or 0
            token_output += usage.get("output_tokens") or 0
        reference_hash = None
        if stages["reference"] == "PASS" and state["reference"].get("directory"):
            reference_hash = creation.judge_input_fingerprint(
                state["reference"]["directory"], task_id
            )
        rows.append(
            {
                "task_id": task_id,
                "scientific_domain": item["domain"],
                "model": state.get("model") or f"NOT_RUN ({manifest['model_key']})",
                "judge_condition": state.get("judge_condition"),
                "reference_input_sha256": reference_hash,
                **stages,
                "failure_reason": (
                    failed[0][1].get("reason")
                    if failed
                    else blocked[0][1].get("reason")
                    if blocked
                    else None
                ),
                "failure_category": (
                    failed[0][1].get("failure_category")
                    if failed
                    else blocked[0][1]["state"]
                    if blocked
                    else None
                ),
                "initial_attempt": initial,
                "retry_count": sum(len(history.get(name, [])) for name in STAGES),
                "model_calls": {
                    "confirmed_minimum": sum(
                        creation.COST[name] for name in creation.COST if stages[name] == "PASS"
                    ),
                    "observed_cli_starts": observed,
                    "reserved_maximum": reservations[task_id],
                    "exact": None,
                },
                "judge_provider_cost": next(
                    (
                        factory.read(path)
                        for path in (output / task_id).glob(
                            "judge-*/raw_model_responses/call-01.json"
                        )
                        if "provider" in factory.read(path)
                    ),
                    None,
                ),
                "available_cost_metadata": {
                    "cli_reported_usd": reported_usd,
                    "cli_input_tokens": token_input,
                    "cli_output_tokens": token_output,
                },
                "attempt_history": history,
            }
        )
    counts = Counter(row["failure_category"] for row in rows if row["failure_category"])
    return {
        "scope": (
            "D3-Gym task creation Stages 1–4; evaluator generation is not correctness validation"
        ),
        "total_eligible": len(rows),
        "filter_pass": sum(row["filter"] == "PASS" for row in rows),
        "reference_pass": sum(row["reference"] == "PASS" for row in rows),
        "judge_pass": sum(row["judge"] == "PASS" for row in rows),
        "stage4_pass": sum(row["evaluator"] == "PASS" for row in rows),
        "scientific_rejections": counts["SCIENTIFIC_REJECTION"],
        "invalid_model_responses": counts["INVALID_MODEL_RESPONSE"],
        "infrastructure_failures": counts["INFRASTRUCTURE_ERROR"],
        "judge_provider_failures": counts["PROVIDER_FAILURE"],
        "failure_categories": dict(counts),
        "inference_budget_reserved_maximum": ledger["reserved"],
        "observed_cli_starts": sum(row["model_calls"]["observed_cli_starts"] for row in rows),
        "inference_budget_ceiling": ledger.get("ceiling"),
        "calls_reserved_by_provider": dict(provider_reservations),
        "cli_reported_usd": sum(row["available_cost_metadata"]["cli_reported_usd"] for row in rows),
        "tasks_with_retries": sum(row["retry_count"] > 0 for row in rows),
        "total_stage_retries": sum(row["retry_count"] for row in rows),
        "initial_attempt_pass": {
            stage: sum(row["initial_attempt"][stage] == "PASS" for row in rows) for stage in STAGES
        },
        "retry_pass": {
            stage: sum(
                row[stage] == "PASS" and row["attempt_history"].get(stage) is not None
                for row in rows
            )
            for stage in STAGES
        },
        "tasks": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check")
    prep = sub.add_parser("prepare")
    prep.add_argument("--model-key", choices=("qwen", "glm", "both"), default="both")
    run = sub.add_parser("run")
    run.add_argument("--model-key", choices=("qwen", "glm"), required=True)
    run.add_argument("--model", required=True)
    run.add_argument("--judge-mode", choices=("original", "relaxed", "closed"), default="original")
    run.add_argument("--judge-model")
    run.add_argument("--judge-provider", choices=("openai", "anthropic", "codex_cli_chatgpt"))
    run.add_argument("--judge-inference-budget", type=int)
    run.add_argument("--closed-data-authorized", action="store_true")
    run.add_argument("--closed-cache", type=Path)
    run.add_argument("--reference-baseline", type=Path)
    run.add_argument("--allow-missing-reference-baseline", action="store_true")
    run.add_argument("--workflow", type=Path, required=True)
    run.add_argument("--task", action="append")
    run.add_argument("--offset", type=int, default=0)
    run.add_argument("--limit", type=int, default=20)
    run.add_argument("--output", type=Path, required=True)
    run.add_argument("--execute", action="store_true")
    run.add_argument("--retry-failed", action="store_true")
    run.add_argument("--inference-budget", type=int, default=0)
    run.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    run.add_argument("--model-timeout", type=int, choices=range(1, 241), default=120)
    run.add_argument("--execution-seconds", type=int, choices=range(1, 61), default=40)
    report = sub.add_parser("report")
    report.add_argument("--model-key", choices=("qwen", "glm"), required=True)
    report.add_argument("--output", type=Path, required=True)
    compare = sub.add_parser("compare")
    compare.add_argument(
        "--condition",
        action="append",
        nargs=3,
        metavar=("MODEL_KEY", "JUDGE_MODE", "OUTPUT"),
        required=True,
    )
    compare.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    queue = accepted_queue()
    if args.action == "check":
        print(
            json.dumps(
                {
                    key: queue[key]
                    for key in (
                        "status",
                        "accepted_total",
                        "eligible_total",
                        "permission_pending_total",
                    )
                }
            )
        )
        return
    if args.action == "prepare":
        for key in ("qwen", "glm") if args.model_key == "both" else (args.model_key,):
            path = RUNS / f"zenodo106_inputs_{key}"
            prepare(path, key, queue)
            print(json.dumps({"model_key": key, "prepared_tasks": 106, "input": str(path)}))
        return
    if args.action == "compare":
        comparison = []
        fingerprints = {}
        for model_key, mode, directory in args.condition:
            if model_key not in ("qwen", "glm") or mode not in ("original", "relaxed", "closed"):
                raise ValueError("Invalid comparison condition")
            condition_root = under_runs(Path(directory))
            _, condition_manifest = load_prepared(RUNS / f"zenodo106_inputs_{model_key}", model_key)
            identity_file = condition_root / "run-identity.json"
            if not identity_file.is_file():
                raise ValueError("Comparison condition has no run identity")
            identity = factory.read(identity_file)
            if (
                identity.get("model_key") != model_key
                or identity.get("judge_condition", {}).get("mode") != mode
                or identity.get("inventory_sha256") != condition_manifest["inventory_sha256"]
                or identity.get("queue_sha256") != condition_manifest["queue_sha256"]
            ):
                raise ValueError("Comparison condition identity differs")
            report_data = creation_report(condition_manifest, condition_root)
            for row in report_data["tasks"]:
                if row["reference_input_sha256"]:
                    fingerprints.setdefault(row["task_id"], set()).add(
                        row["reference_input_sha256"]
                    )
            comparison.append(
                {
                    "model_key": model_key,
                    "judge_mode": mode,
                    "output": str(condition_root),
                    "tasks": report_data["tasks"],
                    **{
                        k: report_data[k]
                        for k in (
                            "total_eligible",
                            "filter_pass",
                            "reference_pass",
                            "judge_pass",
                            "stage4_pass",
                            "scientific_rejections",
                            "invalid_model_responses",
                            "infrastructure_failures",
                            "judge_provider_failures",
                            "initial_attempt_pass",
                            "retry_pass",
                            "calls_reserved_by_provider",
                            "cli_reported_usd",
                        )
                    },
                }
            )
        if len({(r["model_key"], r["judge_mode"]) for r in comparison}) != len(comparison):
            raise ValueError("Duplicate comparison condition")
        destination = under_runs(args.output)
        destination.mkdir(parents=True, exist_ok=True)
        factory.atomic_json(
            destination / "judge-comparison.json",
            {
                "scope": "Stage 4 generation only; evaluator correctness NOT_RUN",
                "eligible_task_ids": [row["task_id"] for row in queue["tasks"]],
                "reference_fingerprint_mismatches": sorted(
                    task_id for task_id, values in fingerprints.items() if len(values) > 1
                ),
                "conditions": comparison,
            },
        )
        print(
            json.dumps(
                {
                    "conditions": len(comparison),
                    "report": str(destination / "judge-comparison.json"),
                }
            )
        )
        return
    input_path, manifest = load_prepared(
        RUNS / f"zenodo106_inputs_{args.model_key}", args.model_key
    )
    output = under_runs(args.output)
    if output == input_path or input_path in output.parents:
        raise ValueError("Creation output must be separate from prepared inputs")
    if args.action == "report":
        result = creation_report(manifest, output)
        output.mkdir(parents=True, exist_ok=True)
        factory.atomic_json(output / "creation-report.json", result)
        stream = io.StringIO()
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(
            (
                "Task ID",
                "Scientific domain",
                "Model",
                "Filter",
                "Reference",
                "Judge",
                "Evaluator",
                "Failure reason",
                "Model calls",
            )
        )
        for row in result["tasks"]:
            calls = row["model_calls"]
            writer.writerow(
                (
                    row["task_id"],
                    row["scientific_domain"] or "UNKNOWN",
                    row["model"] or "NOT_RUN",
                    row["filter"],
                    row["reference"],
                    row["judge"],
                    row["evaluator"],
                    row["failure_reason"] or "",
                    f"observed={calls['observed_cli_starts']}; "
                    f"reserved_max={calls['reserved_maximum']}; exact=unknown",
                )
            )
        (output / "creation-report.tsv").write_text(stream.getvalue(), encoding="utf-8")
        print(
            json.dumps(
                {
                    "total_eligible": result["total_eligible"],
                    "stage4_pass": result["stage4_pass"],
                    "json": str(output / "creation-report.json"),
                    "tsv": str(output / "creation-report.tsv"),
                }
            )
        )
        return
    chosen = select_tasks(manifest, args.task, args.offset, args.limit)
    if args.judge_mode == "closed" and (
        not args.judge_model
        or not args.judge_provider
        or not args.closed_cache
        or not args.reference_baseline
    ):
        raise ValueError("Closed Judge needs model, provider, shared cache and reference baseline")
    if args.judge_mode == "relaxed" and args.reference_baseline is None:
        raise ValueError("Relaxed Judge needs --reference-baseline")
    if args.allow_missing_reference_baseline and args.judge_mode != "closed":
        raise ValueError("Missing reference baselines may be allowed only for closed Judge runs")
    if args.judge_mode != "closed" and (
        args.judge_provider
        or args.closed_data_authorized
        or args.closed_cache
        or args.judge_inference_budget
    ):
        raise ValueError("Closed Judge options require --judge-mode closed")
    if not args.execute:
        print(
            json.dumps(
                {
                    "status": "NOT_RUN",
                    "model_key": args.model_key,
                    "tasks": [row["task_id"] for row in chosen],
                    "maximum_model_calls": 4 * len(chosen),
                }
            )
        )
        return
    if args.judge_mode == "closed":
        if (
            not args.judge_model
            or not args.judge_provider
            or not args.closed_data_authorized
            or not args.closed_cache
            or not 1 <= (args.judge_inference_budget or 0) <= 1000
        ):
            raise ValueError(
                "Closed Judge needs model, provider, authorized data transfer, "
                "shared cache and separate Judge call budget"
            )
        if not args.judge_model.startswith("gpt-") and args.judge_provider == "openai":
            raise ValueError("OpenAI closed Judge model must start with gpt-")
        if not args.judge_model.startswith("claude-") and args.judge_provider == "anthropic":
            raise ValueError("Anthropic closed Judge model must start with claude-")
        if args.judge_provider == "codex_cli_chatgpt" and args.judge_model != "gpt-6-sol":
            raise ValueError("Codex CLI ChatGPT Judge model must be gpt-6-sol")
        if args.judge_provider == "codex_cli_chatgpt" and args.model_timeout <= 30:
            raise ValueError("Codex CLI Judge needs --model-timeout above 30 seconds")
        if args.judge_provider in judge_condition.KEYS and not os.environ.get(
            judge_condition.KEYS[args.judge_provider]
        ):
            raise ValueError(f"Closed Judge needs {judge_condition.KEYS[args.judge_provider]}")
        if args.judge_provider == "codex_cli_chatgpt":
            codex_judge.preflight(ROOT)
        args.closed_cache = under_runs(args.closed_cache)
    if args.judge_mode != "original":
        if args.reference_baseline is None:
            raise ValueError("Non-original Judge conditions need --reference-baseline")
        args.reference_baseline = under_runs(args.reference_baseline)
    if (
        not 1 <= args.inference_budget <= 1000
        or not re.fullmatch(r"[A-Za-z0-9_.:/-]+", args.model)
        or args.model_key not in args.model.casefold()
    ):
        raise ValueError("Live creation needs a model ID and a cumulative call budget of 1–1000")
    workflow = args.workflow.resolve()
    creation.revision(workflow)
    creation.strict_judge_patch(workflow)
    prompt = (
        judge_condition.RELAXED_SYSTEM
        if args.judge_mode == "relaxed"
        else creation.original_judge_prompt(workflow)
    )
    provider = args.judge_provider if args.judge_mode == "closed" else "claude_cli"
    endpoint = (
        judge_condition.ENDPOINTS[provider]
        if args.judge_mode == "closed"
        else "claude-cli-configured"
    )
    condition = {
        "mode": args.judge_mode,
        "model": args.judge_model or args.model,
        "provider": provider,
        "endpoint_id": endpoint,
        "prompt_version": (
            judge_condition.RELAXED_VERSION if args.judge_mode == "relaxed" else "d3-original"
        ),
        "prompt_sha256": factory.batch.sha(prompt.encode()),
    }
    if provider == "codex_cli_chatgpt":
        condition["cli_version"] = "0.155.1"
    output.mkdir(parents=True, exist_ok=True)
    identity = {
        "model_key": args.model_key,
        "model": args.model,
        "inventory_sha256": manifest["inventory_sha256"],
        "queue_sha256": manifest["queue_sha256"],
        "judge_condition": condition,
        "reference_baseline": str(args.reference_baseline) if args.reference_baseline else None,
    }
    identity_path = output / "run-identity.json"
    if identity_path.is_file():
        previous_identity = factory.read(identity_path)
        legacy = {
            key: value
            for key, value in identity.items()
            if key not in ("judge_condition", "reference_baseline")
        }
        if previous_identity != identity and not (
            args.judge_mode == "original"
            and args.judge_model is None
            and previous_identity == legacy
        ):
            raise ValueError("Creation run identity changed; use a separate output directory")
    else:
        factory.atomic_json(identity_path, identity)
    settings = SimpleNamespace(
        backend="claude_cli",
        model=args.model,
        workflow=workflow,
        judge_mode=args.judge_mode,
        judge_model=args.judge_model,
        judge_provider=args.judge_provider,
        judge_condition=condition,
        judge_inference_budget=args.judge_inference_budget,
        closed_cache=args.closed_cache,
        reference_baseline=args.reference_baseline,
        allow_missing_reference_baseline=args.allow_missing_reference_baseline,
        execute_models=True,
        creation_only=True,
        reviewed_evaluators=None,
        retry_failed=args.retry_failed,
        inference_budget=args.inference_budget,
        execution_seconds=args.execution_seconds,
        model_timeout=args.model_timeout,
        prepared_inputs=input_path,
    )
    with ThreadPoolExecutor(max_workers=args.workers) as workers:
        pending = [
            (
                item,
                workers.submit(
                    creation.create_task, ROOT / item["package"], output, item["task_id"], settings
                ),
            )
            for item in chosen
        ]
        for item, future in pending:
            try:
                state = future.result()
                print(
                    json.dumps(
                        {
                            "task_id": item["task_id"],
                            **{name: state[name]["state"] for name in STAGES},
                        }
                    )
                )
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                print(
                    json.dumps(
                        {
                            "task_id": item["task_id"],
                            "state": "BLOCKED",
                            "reason": type(exc).__name__,
                        }
                    )
                )


if __name__ == "__main__":
    main()
