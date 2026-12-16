"""Run a bounded static-source campaign using the existing factory stages.

Default mode performs no external inference. Optional solving needs a policy
covering the source IDs, asset hashes, static scientific review protocol and the
solver isolation assessment. No quota or permissions are inferred from keys.
Run only one factory operator/controller against a worktree at a time.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
CREDENTIALS = (
    "SWISSAI_RESEARCH_API_KEY",
    "SWISSAI_BASE_URL",
    "OPENAI_API_KEY",
    "CODEX_API_KEY",
    "CODEX_HOME",
    "ANTHROPIC_API_KEY",
)


def load(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def authorized(config, policy):
    return (
        policy.get("allow_codex") is True
        and policy.get("static_protocol") == "static-source-subflow-v1"
        and policy.get("scientific_protocol_approved") is True
        and policy.get("solver_isolation_approved") is True
        and bool(policy.get("approval_reference"))
        and config.get("synthesis") == "STATIC_SOURCE_SUBFLOW"
        and config.get("notebook_id") in policy.get("notebook_ids", [])
        and bool(config.get("source", {}).get("data"))
        and all(
            x.get("sha256") in policy.get("dataset_sha256", []) for x in config["source"]["data"]
        )
    )


def chunks(recipes, size):
    return [recipes[i : i + size] for i in range(0, len(recipes), size)]


def reserved(run):
    return sum(
        int(load(p, {}).get("reserved", 0)) for p in run.glob("wave-*/solver/inference-budget.json")
    )


def run_cmd(module, *args, deadline, external=False):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("campaign deadline reached")
    env = os.environ.copy()
    for k in CREDENTIALS:
        if not external or k.startswith("SWISSAI"):
            env.pop(k, None)
    command = [sys.executable, "-m", module, *map(str, args)]
    print("RUN", " ".join(command), flush=True)
    p = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True)
    try:
        rc = p.wait(timeout=remaining)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        raise TimeoutError(
            "campaign interrupted or deadline reached; inspect active Docker jobs"
        ) from None
    if rc:
        raise RuntimeError(f"{module} exited {rc}")


def mirror(state, path):
    path.mkdir(parents=True, exist_ok=True)
    for name in ("sources", "inputs", "notebooks", "licenses", "license-receipts"):
        src = state / name
        dest = path / name
        if src.exists() and not dest.exists():
            dest.symlink_to(src.resolve())
    (path / "tasks").mkdir(exist_ok=True)


def subset_package(package, dest, ids):
    import shutil

    if dest.exists():
        if set(load(dest / "candidates.json", {})) != set(ids):
            raise ValueError("existing promotion subset differs; preserve and inspect")
        return
    dest.mkdir()
    for name in ("candidates.json", "readiness.json"):
        data = load(package / name, {})
        write(dest / name, {i: data[i] for i in ids})
    for name in ("evidence", "verification", "matched_tasks"):
        (dest / name).mkdir()
        for tid in ids:
            if name == "matched_tasks":
                shutil.copytree(package / name / tid, dest / name / tid)
            else:
                shutil.copy2(package / name / f"{tid}.json", dest / name / f"{tid}.json")
    shutil.copytree(package / "licenses", dest / "licenses")


def run(args):
    from scripts import zenodo_factory_final as final
    from scripts import zenodo_production as prod
    from scripts import zenodo_promote_verified as promote
    from scripts.zenodo_factory_recipes import task_identity

    run = args.run.resolve()
    state = args.state.resolve()
    config = {
        "state": str(state),
        "rights": {
            str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in args.rights
        },
        "limit": args.limit,
        "wave_size": args.wave_size,
        "ids": args.id,
    }
    old = load(run / "config.json")
    if old is not None and old != config:
        raise ValueError("campaign configuration changed; use new run directory")
    write(run / "config.json", config)
    deadline = time.monotonic() + args.hours * 3600
    queue = run / "recipes.json"
    if not queue.exists():
        run_cmd(
            "scripts.zenodo_static_subflows",
            "--state",
            state,
            "--run",
            run,
            "--rights",
            *args.rights,
            "--limit",
            args.limit,
            *(["--id", *args.id] if args.id else []),
            deadline=deadline,
        )
    recipes = load(queue, [])
    ledger = ROOT / "reports/final-acceptance.json"
    report = {
        "candidates": len(recipes),
        "waves": [],
        "target": args.target,
        "solver_reservations": 0,
        "status": "RUNNING",
        "external_synthesis_calls": 0,
    }
    policy = load(args.policy, {}) if args.policy else {}
    try:
        for i, batch in enumerate(chunks(recipes, args.wave_size), 1):
            if time.monotonic() >= deadline:
                report["status"] = "TIME_LIMIT"
                break
            if len(promote.accepted(load(ledger, {"tasks": []}))) >= args.target:
                report["status"] = "TARGET_REACHED"
                break
            wave = run / f"wave-{i:04d}"
            wave.mkdir(exist_ok=True)
            if load(wave / "complete.json"):
                report["waves"].append(load(wave / "complete.json"))
                continue
            # Stable ID is a cheap gate before Docker; semantic dedup follows
            # on the real exported package before any solver request.
            existing = {
                tid
                for p in final.discover_packages().values()
                for tid in load(p / "candidates.json", {})
            }
            local = load(wave / "recipes.json")
            if local is None:
                local = [r for r in batch if task_identity(r) not in existing]
                write(wave / "recipes.json", local)
            summary = {
                "wave": i,
                "candidates": len(local),
                "reference_validated": 0,
                "evaluator_validated": 0,
                "solved": 0,
                "new_accepted": 0,
                "status": "NO_NEW_CANDIDATES",
            }
            if local:
                ws = wave / "state"
                mirror(state, ws)
                package = wave / "package"
                eval_dir = wave / "evaluator"
                solve_dir = wave / "solver"
                if not (package / "candidates.json").exists():
                    run_cmd(
                        "scripts.zenodo_task_factory",
                        "batch",
                        "--state",
                        ws,
                        "--recipes",
                        wave / "recipes.json",
                        "--cached-only",
                        "--attempts",
                        1,
                        "--execution-workers",
                        args.workers,
                        "--execution-seconds",
                        args.execution_seconds,
                        deadline=deadline,
                    )
                    validated = [
                        p
                        for p in (ws / "tasks").glob("*/state.json")
                        if load(p, {}).get("state") == "REFERENCE_VALIDATED"
                    ]
                    if validated:
                        run_cmd(
                            "scripts.zenodo_task_factory",
                            "export",
                            "--state",
                            ws,
                            "--output",
                            package,
                            "--incremental",
                            deadline=deadline,
                        )
                manifests = load(package / "candidates.json", {})
                summary["reference_validated"] = len(manifests)
                if manifests:
                    if not (eval_dir / "evaluator-summary.json").exists():
                        run_cmd(
                            "scripts.zenodo_factory_evaluator",
                            "--package",
                            package,
                            "--output",
                            eval_dir,
                            deadline=deadline,
                        )
                    g = load(eval_dir / "evaluator-summary.json", {})
                    passed = {
                        r["task_id"]
                        for r in g.get("results", [])
                        if r.get("passed") is True and r.get("controls") == 8
                    }
                    summary["evaluator_validated"] = len(passed)
                    final.PACKAGES = final.discover_packages()
                    dedup = prod.prededup(package, wave)
                    # The current production helper calls its unique list
                    # solve_task_ids; reject unknown formats rather than guess.
                    unique = set(dedup["solve_task_ids"])
                    remaining = max(0, args.solve_budget - reserved(run))
                    prior = load(
                        solve_dir / "inference-budget.json", {"reserved": 0, "reservations": []}
                    )
                    used_ids = {r["task"] for r in prior.get("reservations", [])}
                    eligible = sorted(
                        t
                        for t in passed & unique
                        if t not in used_ids
                        and t not in existing
                        and authorized(manifests[t], policy)
                    )
                    todo = eligible[: min(remaining, max(0, 500 - prior["reserved"]))]
                    if todo:
                        run_cmd(
                            "scripts.zenodo_factory_solver",
                            "--package",
                            package,
                            "--output",
                            solve_dir,
                            "--execute",
                            "--budget",
                            prior["reserved"] + len(todo),
                            "--max-attempts",
                            1,
                            "--reasoning",
                            "medium",
                            *[x for t in todo for x in ("--only", t)],
                            deadline=deadline,
                            external=True,
                        )
                    solved = {
                        t
                        for t in passed & unique
                        if authorized(manifests[t], policy)
                        and load(solve_dir / t / "solver-state.json", {}).get("status") == "SOLVED"
                    }
                    summary["solved"] = len(solved)
                    summary["status"] = "EVALUATOR_VALIDATED_PENDING_APPROVAL_OR_SOLVING"
                    if solved and args.promote:
                        # Don't re-solve or re-publish if interrupted after a
                        # successful ledger update.
                        before = promote.accepted(load(ledger, {"tasks": []}))
                        if solved <= before:
                            summary["status"] = "PROMOTED_ALREADY"
                        else:
                            chosen = sorted(solved - before)
                            suffix = hashlib.sha256(",".join(chosen).encode()).hexdigest()[:10]
                            subset = wave / f"promotion-package-{suffix}"
                            subset_package(package, subset, chosen)
                            name = (
                                "batch-static-"
                                + hashlib.sha256(str(run).encode()).hexdigest()[:12]
                                + f"-{i:04d}-{suffix}"
                            )
                            promote.run(
                                SimpleNamespace(
                                    package=subset,
                                    solver=solve_dir,
                                    evaluator=eval_dir,
                                    batch=name,
                                    apply=True,
                                    confirm=True,
                                )
                            )
                            summary["new_accepted"] = len(promote.accepted(load(ledger)) - before)
                            summary["status"] = "PROMOTED"
            write(wave / "latest.json", summary)
            # Offline candidates can be resumed with a policy later. Already
            # spent solver reservations are not reset or reissued.
            if summary["status"] == "NO_NEW_CANDIDATES" and not local:
                write(wave / "complete.json", summary)
            report["waves"].append(summary)
            report["solver_reservations"] = reserved(run)
            write(run / "campaign-report.json", report)
        else:
            report["status"] = "SOURCE_QUEUE_PROCESSED"
    except (RuntimeError, TimeoutError, ValueError, OSError, KeyError) as exc:
        report["status"] = "BLOCKED_OR_INTERRUPTED"
        report["reason"] = f"{type(exc).__name__}: {exc}"
    finally:
        report["solver_reservations"] = reserved(run)
        write(run / "campaign-report.json", report)
        print(json.dumps(report, indent=2))
    return int(report["status"] == "BLOCKED_OR_INTERRUPTED")


def _interrupt(signum, frame):
    raise KeyboardInterrupt


def main():
    signal.signal(signal.SIGTERM, _interrupt)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state", type=Path, default=ROOT / "data/raw/zenodo-task-factory-phase2")
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--rights", type=Path, nargs="+", required=True)
    p.add_argument("--id", type=int, nargs="+")
    p.add_argument("--limit", type=int, default=1000)
    p.add_argument("--wave-size", type=int, default=20)
    p.add_argument("--target", type=int, default=1000)
    p.add_argument("--hours", type=float, default=12)
    p.add_argument("--workers", type=int, default=4, choices=range(1, 5))
    p.add_argument("--execution-seconds", type=int, default=40, choices=range(1, 61))
    p.add_argument("--solve-budget", type=int, default=0)
    p.add_argument("--policy", type=Path)
    p.add_argument("--promote", action="store_true")
    args = p.parse_args()
    if not (
        0 < args.hours <= 48
        and 1 <= args.wave_size <= 40
        and 1 <= args.limit <= 10000
        and args.target > 0
        and args.solve_budget >= 0
    ):
        p.error("invalid resource limits")
    if args.solve_budget and not args.policy:
        p.error("external solving needs a policy")
    if args.promote and not args.policy:
        p.error("promotion needs a policy")
    root = (ROOT / "experiments/runs").resolve()
    args.run = args.run.resolve()
    if root not in args.run.parents:
        p.error("choose a private run under experiments/runs")
    args.run.mkdir(parents=True, exist_ok=True)
    with (root / ".factory-operator.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raise SystemExit(run(args))


if __name__ == "__main__":
    main()
