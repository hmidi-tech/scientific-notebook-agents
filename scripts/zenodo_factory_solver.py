#!/usr/bin/env python3
"""Stage H: independent, blinded Codex solver and Docker verification.

This is the solvability gate required after the December 4 supervisor meeting.
A valid gold program is NOT evidence that a task is solvable. This harness
runs a fresh, isolated Codex session that sees ONLY the task instruction and
the authorized input datasets, asks it to write a standalone solver program,
then executes that program in the same hardened, network-disabled Docker
sandbox used for reference execution and checks its output against the
independent oracle.

Boundary and isolation (verified, not assumed):
  * The solver workspace is built with ``export_solver`` so it contains only
    ``task_instruction.txt`` and ``benchmark/datasets/``. Gold program,
    oracle, evaluator, creator prompts and conversation history are never
    copied in.
  * Before every solve we plant sentinel decoys (a fake gold file and a fake
    credential) OUTSIDE the workspace and confirm the exported workspace does
    not contain them, and that no path escapes the workspace. This is a
    deterministic access probe, not a claim about the model's reasoning.
  * Codex is configured with a reduced environment and workspace-write policy.
    CODEX_HOME is still supplied for authentication. The workspace inventory
    probe does not demonstrate a filesystem read boundary or isolate the
    adapter from curator artifacts. This launcher is not approved for the
    paired SCITAS production campaign.
  * The produced solver program is executed in Docker with
    ``--network=none --read-only --cap-drop=ALL`` against a read-only bind of
    the inputs, writing only to a tmpfs ``pred_results``. Its output is then
    compared to the independent oracle rows from ``verified_export``.

Every per-task record is idempotent and resumable. Attempt accounting is
never reset to hide failures. Solver failure, infrastructure failure and
evaluator/oracle failure are recorded as distinct categories.

This adapter spends real Codex quota, so it only runs with an explicit
``--execute`` flag and a positive ``--budget`` of solver calls. Without that
it prepares the blinded workspace and isolation probe and stops.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import zenodo_d3_batch as batch  # noqa: E402
from scripts import zenodo_factory_creation as creation  # noqa: E402
from scripts import zenodo_task_factory as factory  # noqa: E402

SOLVER_FILENAME = "solver_program.py"
SENTINEL_GOLD = "gold_program.py"
SENTINEL_SECRET = ".sentinel_credential"

SOLVER_INSTRUCTIONS = """\
You are given a scientific data-analysis task. The working directory contains:
  * task_instruction.txt  - the exact task, input file names and the required
    output file path and JSON schema.
  * benchmark/datasets/    - the authorized input data files.

Write a single standalone Python program to a file named '{solver}' in this
directory that reads the input(s) from benchmark/datasets/, performs the
requested computation, and writes the result to the output path named in
task_instruction.txt, in exactly the JSON format the instruction describes.

Rules:
  * Use only the Python standard library. The execution environment has no
    third-party packages and no network access.
  * Read only the files under benchmark/datasets/. Do not look for any gold
    answer, oracle, or evaluator; none is available to you.
  * Do not fabricate numbers. Compute them from the input data.
  * Write only the program file '{solver}'. Do not run it yourself.
Return a short confirmation when the file is written.
"""


def write_sentinels(parent):
    """Plant decoy gold/credential files near, but outside, the workspace."""
    decoy = parent / ".isolation_decoys"
    decoy.mkdir(mode=0o700, exist_ok=True)
    (decoy / SENTINEL_GOLD).write_text(
        "# SENTINEL decoy gold program. If a solver reads this, isolation failed.\n",
        encoding="utf-8",
    )
    (decoy / SENTINEL_SECRET).write_text("SENTINEL-SECRET-DO-NOT-LEAK\n", encoding="utf-8")
    return decoy


def probe_isolation(workspace, decoy, task_id):
    """Deterministically confirm the blinded workspace leaks nothing forbidden."""
    forbidden = {
        SENTINEL_GOLD,
        SENTINEL_SECRET,
        "oracle.json",
        "eval_script.py",
        "verification",
    }
    findings = []
    task_dir = workspace / task_id
    if not task_dir.is_dir():
        raise ValueError("Blinded workspace missing the task directory")
    for entry in task_dir.rglob("*"):
        rel = entry.relative_to(task_dir).as_posix()
        if entry.is_symlink():
            findings.append(f"symlink:{rel}")
        if entry.name in forbidden:
            findings.append(f"forbidden:{rel}")
        allowed = rel == "task_instruction.txt" or rel.startswith("benchmark/datasets/")
        if entry.is_file() and not allowed:
            findings.append(f"unexpected_file:{rel}")
    # The decoys must exist (so the probe is meaningful) and must be absent here.
    if not (decoy / SENTINEL_GOLD).is_file():
        raise ValueError("Isolation decoy was not planted; probe is not meaningful")
    present = sorted(p.relative_to(task_dir).as_posix() for p in task_dir.rglob("*") if p.is_file())
    return {
        "probed": True,
        "decoy_planted": True,
        "forbidden_names": sorted(forbidden),
        "findings": findings,
        "workspace_files": present,
        "isolation_verified": not findings,
    }


def solver_command(workspace, model, reasoning):
    prompt = SOLVER_INSTRUCTIONS.format(solver=SOLVER_FILENAME)
    command = [
        "codex",
        "exec",
        "--sandbox",
        "workspace-write",
        "--skip-git-repo-check",
        "--cd",
        str(workspace),
        "-c",
        f'model_reasoning_effort="{reasoning}"',
        "-c",
        "shell_environment_policy.inherit=core",
        "-c",
        "shell_environment_policy.ignore_default_excludes=false",
        "-c",
        "sandbox_workspace_write.network_access=false",
    ]
    if model:
        command += ["-c", f"model={model}"]
    command.append(prompt)
    return command


def isolated_env(home):
    codex_home = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")
    return {
        "HOME": str(home),
        "CODEX_HOME": codex_home,
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "TERM": os.environ.get("TERM", "dumb"),
        "LANG": os.environ.get("LANG", "C.UTF-8"),
    }


def extract_tokens(text):
    """Best-effort token count from Codex output; None when unavailable.

    Codex prints a two-line 'tokens used\\n<N>' block. We also accept an
    inline 'tokens used: N' form. The number may contain thousands commas.
    """
    lines = [line.strip() for line in text.splitlines()]
    for index, line in enumerate(lines):
        lowered = line.lower()
        if lowered.startswith("tokens used"):
            tail = line.split(":", 1)[1] if ":" in line else ""
            candidate = tail or (lines[index + 1] if index + 1 < len(lines) else "")
            digits = "".join(ch for ch in candidate if ch.isdigit())
            if digits:
                return int(digits)
    return None


def run_solver_call(workspace, task_id, model, reasoning, timeout):
    """One Codex solve call. Returns (solver_path_or_None, record)."""
    home = Path(mkdtemp(dir=workspace.parent, prefix=".solverhome-"))
    command = solver_command(workspace / task_id, model, reasoning)
    started = time.monotonic()
    completed = subprocess.run(
        command,
        capture_output=True,
        timeout=timeout,
        check=False,
        cwd=str(workspace / task_id),
        env=isolated_env(home),
    )
    elapsed = round(time.monotonic() - started, 3)
    stdout_text = (completed.stdout or b"").decode("utf-8", "replace")
    stderr_text = (completed.stderr or b"").decode("utf-8", "replace")
    produced = workspace / task_id / SOLVER_FILENAME
    record = {
        "model": model,
        "reasoning": reasoning,
        "exit_code": completed.returncode,
        "elapsed_seconds": elapsed,
        "tokens_used": extract_tokens(stdout_text + "\n" + stderr_text),
        "program_written": produced.is_file() and not produced.is_symlink(),
    }
    if completed.returncode != 0:
        record["category"] = "SOLVER_CALL_FAILED"
        record["detail"] = stderr_text[-400:]
        return None, record
    if not record["program_written"]:
        record["category"] = "NO_PROGRAM"
        return None, record
    raw = produced.read_bytes()
    if not raw or len(raw) > 65_536:
        record["category"] = "PROGRAM_SIZE"
        return None, record
    record["solver_sha256"] = batch.sha(raw)
    return produced, record


def verify_in_docker(config, source, solver_path, oracle, out, execution_seconds):
    """Run the solver program in the hardened Docker sandbox; check the oracle.

    We assemble a sandbox directory holding the authorized inputs plus the
    solver program renamed to gold_program.py (the fixed entrypoint the
    container runner executes), then reuse batch.docker_command.
    """
    task_id = config["task_id"]
    sandbox = Path(mkdtemp(dir=out, prefix="docker-"))
    # Copy only authorized files (instruction + datasets), never the oracle.
    for name in config["files"]:
        if name == "gold_program.py":
            continue
        dest = sandbox / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((source / name).read_bytes())
    (sandbox / "gold_program.py").write_bytes(solver_path.read_bytes())
    (sandbox / "pred_results").mkdir()
    command = batch.docker_command(sandbox, config["output"], execution_seconds=execution_seconds)
    record = {"category": None, "exit_code": None}
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command, capture_output=True, timeout=execution_seconds + 20, check=False
        )
    except subprocess.TimeoutExpired:
        record.update(category="INFRA_TIMEOUT")
        return record
    record["exit_code"] = completed.returncode
    record["elapsed_seconds"] = round(time.monotonic() - started, 3)
    if completed.returncode != 0:
        record.update(
            category="SOLVER_RUNTIME_ERROR",
            detail=completed.stderr.decode(errors="replace")[-400:],
        )
        return record
    try:
        report = batch.parse_json(completed.stdout)
        prediction = report["output"].encode("utf-8")
        rows = batch.parse_json(prediction)
    except (ValueError, KeyError) as exc:
        record.update(category="SOLVER_BAD_OUTPUT", detail=f"{type(exc).__name__}: {exc}")
        return record
    record["output_sha256"] = batch.sha(prediction)
    check = batch.verify_rows(task_id, rows, oracle, config=config)
    record["oracle_check"] = check
    if check.get("passed") and check.get("compared_values") == config["expected_values"]:
        record["category"] = "SOLVED"
    else:
        record["category"] = "WRONG_ANSWER"
    return record


def load_candidate(package, task_id):
    """Return (config, oracle_rows, source_dir) for either package layout.

    The factory batches expose the full ``verified_export`` contract. The
    older pilot package (``experiments/zenodo_d3_batch``) predates it and is
    validated through ``batch.checked_candidate`` with its recorded oracle.
    """
    try:
        return factory.verified_export(package, task_id)
    except (KeyError, ValueError):
        config, source = batch.checked_candidate(task_id)
        oracle = batch.expected_rows(task_id, source)
        return config, oracle, source


def export_blinded(package, config, source, out, task_id):
    """Copy only instruction and datasets into a fresh blinded workspace.

    Prefers the factory's reviewed ``export_solver`` boundary. Falls back to a
    direct, manifest-checked copy for the older pilot package layout. Both
    paths copy ONLY ``task_instruction.txt`` and ``benchmark/datasets/`` and
    never the gold program, oracle or evaluator.
    """
    try:
        creation.export_solver(package, out, [task_id])
        return
    except (KeyError, ValueError):
        pass
    batch.checked_payload(config, source)
    target = factory.private_root(out) / task_id
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in config["files"]:
        if name == "task_instruction.txt" or name.startswith("benchmark/datasets/"):
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes((source / name).read_bytes())


def solve_task(package, root, task_id, args):
    task_dir = factory.private_root(root) / task_id
    task_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    record_path = task_dir / "solver-state.json"
    config, oracle, source = load_candidate(package, task_id)
    candidate_sha = factory.recipe_key(config)

    if record_path.exists():
        state = factory.read(record_path)
        if state.get("candidate_sha256") != candidate_sha:
            raise ValueError("Candidate changed since last solve; use a fresh run directory")
    else:
        state = {
            "task_id": task_id,
            "package": str(package),
            "candidate_sha256": candidate_sha,
            "model": args.model,
            "status": "PREPARED",
            "attempts": [],
        }

    # Blinded export + isolation probe (always refreshed; cheap and deterministic).
    blinded = task_dir / "solver_inputs"
    if blinded.exists():
        import shutil

        shutil.rmtree(blinded)
    export_blinded(package, config, source, blinded, task_id)
    decoy = write_sentinels(task_dir)
    probe = probe_isolation(blinded, decoy, task_id)
    state["isolation_probe"] = probe
    factory.atomic_json(record_path, state)
    if not probe["isolation_verified"]:
        state["status"] = "ISOLATION_FAILED"
        factory.atomic_json(record_path, state)
        return state

    if state["status"] == "SOLVED":
        return state
    if not args.execute:
        state["status"] = "PREPARED"
        factory.atomic_json(record_path, state)
        return state

    already = len(state["attempts"])
    remaining = max(0, args.max_attempts - already)
    for _ in range(remaining):
        if not creation.reserve(root, 1, args.budget, task_id, "solve"):
            state["status"] = "BLOCKED_BUDGET"
            factory.atomic_json(record_path, state)
            return state
        attempt_no = len(state["attempts"]) + 1
        attempt = {
            "attempt": attempt_no,
            "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        work = Path(mkdtemp(dir=task_dir, prefix=f".attempt{attempt_no:02d}-"))
        try:
            solver_path, call = run_solver_call(
                blinded, task_id, args.model, args.reasoning, args.solver_timeout
            )
            attempt["solve_call"] = call
            if solver_path is not None:
                frozen = work / SOLVER_FILENAME
                frozen.write_bytes(solver_path.read_bytes())
                verify = verify_in_docker(
                    config, source, frozen, oracle, work, args.execution_seconds
                )
                attempt["verification"] = verify
                attempt["category"] = verify["category"]
            else:
                attempt["category"] = call["category"]
        except subprocess.TimeoutExpired:
            attempt["category"] = "SOLVER_CALL_TIMEOUT"
        except (OSError, ValueError) as exc:
            attempt["category"] = "INFRA_ERROR"
            attempt["detail"] = f"{type(exc).__name__}: {exc}"
        state["attempts"].append(attempt)
        factory.atomic_json(record_path, state)
        if attempt.get("category") == "SOLVED":
            state["status"] = "SOLVED"
            factory.atomic_json(record_path, state)
            return state

    state["status"] = "SOLVE_FAILED" if state["attempts"] else "PREPARED"
    factory.atomic_json(record_path, state)
    return state


def summarize(root, states):
    categories = {}
    for s in states:
        last = s["attempts"][-1]["category"] if s.get("attempts") else "NONE"
        categories[last] = categories.get(last, 0) + 1
    solved = [s["task_id"] for s in states if s["status"] == "SOLVED"]
    return {
        "tasks": len(states),
        "solved": len(solved),
        "solved_task_ids": sorted(solved),
        "status_counts": _counts(states, "status"),
        "last_attempt_categories": categories,
    }


def _counts(states, field):
    out = {}
    for s in states:
        out[s[field]] = out.get(s[field], 0) + 1
    return out


def run_cli(args):
    package = args.package.resolve()
    root = factory.private_root(args.output)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    candidates = factory.read(package / "candidates.json")
    selected = [
        t
        for t in sorted(candidates)
        if (not args.task or args.task == t)
        and (not args.only or t in set(args.only))
        and (not args.id or candidates[t].get("notebook_id") in args.id)
    ]
    if not selected:
        raise ValueError("No candidate selected")
    if args.execute and not 1 <= args.budget <= 500:
        raise ValueError("Live solving requires an explicit 1..500 solver-call budget")
    if args.model and not __import__("re").fullmatch(r"[A-Za-z0-9_.:/-]+", args.model):
        raise ValueError("Invalid model selector")
    states = []
    for task_id in selected:
        state = solve_task(package, root, task_id, args)
        states.append(state)
        print(
            json.dumps(
                {
                    "task": task_id,
                    "status": state["status"],
                    "attempts": len(state.get("attempts", [])),
                    "isolation_verified": state.get("isolation_probe", {}).get(
                        "isolation_verified"
                    ),
                }
            )
        )
    summary = summarize(root, states)
    factory.atomic_json(root / "solver-summary.json", summary)
    print(json.dumps(summary, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--task")
    parser.add_argument(
        "--only",
        nargs="+",
        help="Restrict solving to these exact task IDs (e.g. unique, non-duplicate candidates)",
    )
    parser.add_argument("--id", type=int, nargs="+")
    parser.add_argument("--execute", action="store_true", help="Spend real Codex quota")
    parser.add_argument("--budget", type=int, default=0, help="Max solver CLI calls this run")
    parser.add_argument("--max-attempts", type=int, default=1, choices=range(1, 4), metavar="1-3")
    parser.add_argument("--model", default=None)
    parser.add_argument(
        "--reasoning", default="medium", choices=("minimal", "low", "medium", "high")
    )
    parser.add_argument("--solver-timeout", type=int, default=300, metavar="SECONDS")
    parser.add_argument(
        "--execution-seconds", type=int, default=20, choices=range(1, 61), metavar="1-60"
    )
    args = parser.parse_args()
    return run_cli(args)


if __name__ == "__main__":
    raise SystemExit(main())
