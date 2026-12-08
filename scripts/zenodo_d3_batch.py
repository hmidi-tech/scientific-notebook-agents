#!/usr/bin/env python3
"""Prepare and independently validate the reviewed Zenodo D3-Gym candidates."""

import argparse
import copy
import csv
import hashlib
import itertools
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "experiments/zenodo_d3_batch"
RECOVERY = ROOT / "experiments/track_b_recovery_estimate"
IMAGE = "python@sha256:1aaa65a85fda306ffb8b910824d4e93bdce61e212c7e87168123ea3073b41a1a"
D3_PIN = "5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb"

sys.path[:0] = [str(ROOT), str(RECOVERY)]
from repair_checks import ATOL, RTOL, compare, solar_reference  # noqa: E402

from experiments.zenodo_d3_batch.oracles import polymer_reference  # noqa: E402

CONTAINER_RUNNER = """
import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path

subprocess.run([sys.executable, "-I", "gold_program.py"],
               stdout=sys.stderr, check=True, timeout=20)
output = Path("pred_results") / sys.argv[1]
if set(output.parent.iterdir()) != {output} or not output.is_file() or output.is_symlink():
    raise ValueError("Unexpected output inventory")
with output.open("rb") as stream:
    data = stream.read(65_537)
if len(data) > 65_536:
    raise ValueError("Reference output exceeds 64 KiB")
print(json.dumps({
    "python": platform.python_version(),
    "sha256": hashlib.sha256(data).hexdigest(),
    "output": data.decode("utf-8"),
}))
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def parse_json(data):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return result

    return json.loads(data, object_pairs_hook=unique)


def candidates():
    return parse_json((BATCH / "candidates.json").read_bytes())


def checked_payload(config, source):
    for name, record in config["files"].items():
        file = source / name
        paths = [file, *file.parents]
        if (
            any(path.is_symlink() for path in paths)
            or not file.is_file()
            or file.stat().st_size != record["bytes"]
            or sha(file.read_bytes()) != record["sha256"]
        ):
            raise ValueError(f"Candidate file differs from manifest: {name}")


def checked_candidate(task_id):
    config = candidates()[task_id]
    source = BATCH / "matched_tasks" / task_id
    checked_payload(config, source)
    notice = BATCH / config["source"]["code_license_notice"]
    if sha(notice.read_bytes()) != config["source"]["license_sha256"]:
        raise ValueError(f"Code license differs from manifest for {task_id}")
    if (config["atol"], config["rtol"]) != (ATOL, RTOL):
        raise ValueError(f"Tolerance differs from the recovery comparator for {task_id}")
    return config, source


def verify_filtered(config, filtered):
    """Check Simo's per-task verdict and pin the exact accepted input files."""
    logs = list((filtered / "logs").glob("filter_results_*.json"))
    if len(logs) != 1:
        raise ValueError("Expected one Stage 1 summary in the fresh output directory")
    results = parse_json(logs[0].read_bytes())["results"]
    task_id = config["task_id"]
    if len(results) != 1 or results[0]["task"] != task_id:
        raise ValueError("Stage 1 summary does not match the single expected task")
    row = results[0]
    verdict = row.get("filter_result") or {}
    flags = [verdict.get(name) for name in ("dummy_data", "has_mock", "valid")]
    if (
        row.get("valid") is not True
        or row.get("error") is not None
        or flags != [0, 0, 1]
        or any(type(flag) is not int for flag in flags)
        or not (verdict.get("response") or "").strip()
    ):
        raise ValueError("Stage 1 did not return a consistent acceptance")
    checked_payload(config, filtered / task_id)
    return sha(logs[0].read_bytes())


def copy_candidate(config, source, destination):
    task = destination / config["task_id"]
    task.mkdir(parents=True, mode=0o700)
    for name in config["files"]:
        dest = task / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, dest)
    checked_payload(config, task)
    return task


def stage2_handoff(config, source, run, prediction):
    task = copy_candidate(config, source, run / "step2_executed")
    paths = [name for name in config["files"] if name.startswith("benchmark/datasets/")]
    (task / "dataset_folder_tree.txt").write_text("\n".join(paths) + "\n", encoding="utf-8")
    for name in paths:
        data = task / name
        if data.suffix == ".csv":
            with data.open(encoding="utf-8", newline="") as stream:
                sample = list(itertools.islice(csv.reader(stream), 4))
            with (task / f"{data.stem}_preview.txt").open("x", encoding="utf-8") as preview:
                preview.write(name + "\n\n")
                csv.writer(preview).writerows(sample)

    for directory in ("pred_results", "benchmark/eval_programs/gold_results"):
        file = task / directory / config["output"]
        file.parent.mkdir(parents=True)
        file.write_bytes(prediction)
    return task


def expected_rows(task_id, source):
    if task_id == "task_zenodo_18879":
        inputs = {
            name: (source / "benchmark/datasets" / name).read_text(encoding="utf-8")
            for name in ("metadata.csv", "solar.csv")
        }
        return solar_reference(inputs)
    if task_id == "task_zenodo_4083":
        return polymer_reference(source / "benchmark/datasets/diblock_fold_scores.csv")
    if task_id == "task_zenodo_74":
        path = BATCH / "evidence/74-workbook-cache.json"
        oracle = path.read_bytes()
        if sha(oracle) != candidates()[task_id]["oracle_sha256"]:
            raise ValueError("Workbook oracle differs from the recorded cache")
        return parse_json(oracle)["chart_values"]
    raise ValueError(f"No independent oracle for {task_id}")


def verify_rows(task_id, rows, oracle, *, config=None):
    if config is None:
        config = candidates()[task_id]
    if (
        not isinstance(rows, list)
        or len(rows) != config["expected_rows"]
        or any(
            not isinstance(row, dict)
            or row.keys() != {"key", "values"}
            or not isinstance(row["key"], list)
            or not isinstance(row["values"], list)
            for row in rows
        )
    ):
        return {"passed": False, "reason": "Unexpected row count or row format"}
    try:
        return compare(rows, oracle)
    except OverflowError:
        return {"passed": False, "reason": "Result outside finite float range"}


def docker_command(task, output, *, execution_seconds=20):
    return [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--platform=linux/amd64",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--pids-limit=32",
        "--cpus=1",
        "--memory=128m",
        "--mount",
        f"type=bind,src={task},dst=/task,readonly",
        "--tmpfs",
        "/task/pred_results:rw,noexec,nosuid,nodev,size=2m,mode=1777",
        "--workdir",
        "/task",
        "--entrypoint=python",
        IMAGE,
        "-I",
        "-c",
        CONTAINER_RUNNER.replace("timeout=20", f"timeout={execution_seconds}"),
        output,
    ]


def execute_reference(
    task_id,
    config,
    source,
    run,
    filtered,
    *,
    oracle_rows=None,
    manifest_hash=None,
    execution_seconds=20,
    executor=None,
):
    run_hash = manifest_hash or sha((BATCH / "candidates.json").read_bytes())
    baseline = {
        "task_id": task_id,
        "stage": 2,
        "mode": "STANDALONE_REFERENCE" if filtered is None else "AFTER_FILTERED_COPY",
        "upstream_commit": D3_PIN,
        "manifest_sha256": run_hash,
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "image": IMAGE,
        "absolute_tolerance": ATOL,
        "relative_tolerance": RTOL,
        "evidence_type": "TESTED_REAL",
        "status": "NOT_RUN",
        "runs": [],
    }
    try:
        if filtered is not None:
            baseline["stage1_summary_sha256"] = verify_filtered(config, filtered)
        stage = copy_candidate(config, source, run / "reference_input")
        (stage / "pred_results").mkdir()
        if executor is None:
            command = docker_command(stage, config["output"], execution_seconds=execution_seconds)
            baseline["docker_argv"] = [
                arg.replace(str(stage), "<run>/reference_input/" + task_id)
                if arg != command[-2]
                else "<CONTAINER_RUNNER>"
                for arg in command
            ]
        else:
            baseline.update(
                image=executor.image, execution_backend=executor.backend,
                isolation_probe=executor.probe,
            )
        oracle = expected_rows(task_id, stage) if oracle_rows is None else oracle_rows
        wrong = copy.deepcopy(oracle)
        first = wrong[0]["values"][0]
        wrong[0]["values"][0] += max(0.01, 10 * (ATOL + RTOL * abs(first)))
        baseline["negative_control"] = {
            "evidence_type": "SYNTHETIC",
            **verify_rows(task_id, wrong, oracle, config=config),
        }
        previous = None
        for _ in range(2):
            started = time.monotonic()
            attempt = {"exit_code": None}
            baseline["runs"].append(attempt)
            if executor is not None and executor.backend == "trusted_host":
                (stage / "pred_results" / config["output"]).unlink(missing_ok=True)
            if executor is None:
                completed = subprocess.run(
                    command, capture_output=True, timeout=execution_seconds + 20, check=False
                )
            else:
                runner = CONTAINER_RUNNER.replace("timeout=20", f"timeout={execution_seconds}")
                completed = executor.run(
                    stage, runner, [config["output"]], timeout=execution_seconds + 20,
                    writable=True,
                )
            attempt.update(
                elapsed_seconds=round(time.monotonic() - started, 6),
                exit_code=completed.returncode,
            )
            if completed.returncode:
                reason = completed.stderr.decode(errors="replace")[-500:]
                raise ValueError(f"Docker exited {completed.returncode}: {reason}")
            report = parse_json(completed.stdout)
            prediction = report["output"].encode("utf-8")
            rows = parse_json(prediction)
            check = verify_rows(task_id, rows, oracle, config=config)
            row_hash = sha(
                json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            )
            attempt.update(
                python=report["python"],
                output_sha256=sha(prediction),
                normalized_rows_sha256=row_hash,
                check=check,
            )
            if report["sha256"] != attempt["output_sha256"]:
                raise ValueError("Reference output hash differs from the received bytes")
            if not check["passed"] or check["compared_values"] != config["expected_values"]:
                raise ValueError("Output failed the independent oracle")
            if previous is not None and prediction != previous:
                raise ValueError("Reference reruns produced different output bytes")
            previous = prediction

        if baseline["negative_control"]["passed"]:
            raise ValueError("A deliberately altered value passed the oracle")
        stage2_handoff(config, stage, run, prediction)
        baseline["status"] = "REFERENCE_VALIDATED"
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        status = "FAILED" if baseline["runs"] else "BLOCKED"
        baseline.update(status=status, reason=f"{type(exc).__name__}: {exc}")
    write_json(run / "reference-receipt.json", baseline)
    return baseline


def new_run(path):
    resolved = path.resolve()
    if not any(
        parent in resolved.parents for parent in (ROOT / ".local", ROOT / "experiments/runs")
    ):
        raise ValueError("Choose a new run directory under .local/ or experiments/runs/")
    resolved.mkdir(parents=True, mode=0o700, exist_ok=False)
    if not stat.S_ISDIR(resolved.lstat().st_mode):
        raise ValueError("Run directory is unavailable")
    return resolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "reference"))
    parser.add_argument("--task", choices=candidates(), required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--filtered", type=Path, help="Stage 1 output root for an accepted task")
    args = parser.parse_args()
    config, source = checked_candidate(args.task)
    run = new_run(args.run)
    if args.action == "prepare":
        if args.filtered is not None:
            parser.error("--filtered is only used for reference execution")
        print(copy_candidate(config, source, run / "matched_tasks"))
        return 0
    receipt = execute_reference(args.task, config, source, run, args.filtered)
    print(receipt["status"], run / "reference-receipt.json", receipt.get("reason", ""))
    return int(receipt["status"] != "REFERENCE_VALIDATED")


if __name__ == "__main__":
    raise SystemExit(main())
