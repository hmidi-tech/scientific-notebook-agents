#!/usr/bin/env python3
"""Run task_389's reference program in a bounded Docker container.

Requires an already built local image. This script never installs packages,
pulls images, or invokes the upstream Conda based Stage 2 runner.
"""

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import statistics
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "experiments/runs/track_a2_task_389"
SOURCE = RUN / "step1_filtered/task_389"
WORK = RUN / "step2_isolated_work/task_389"
DEST = RUN / "step2_executed/task_389"
LOGS = RUN / "step2_isolated_work/logs"
IMAGE = "d3gym-stage2-task389:pandas-2.2.3"
DATA = Path("benchmark/datasets/python_data_analysis_ohmsha/sample_data/iris_without_species.csv")
OUTPUT = Path("pred_results/sample_program_3_1_pred.csv")
EXPECTED = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
LABELS = ["min", "median", "max", "mean", "var", "std"]
REVIEWED_HASHES = {
    "gold_program.py": "55fd3def0f727e9a29fbbe9499f816151c42c3ee0bc4f4f792bb6310cbeceb4d",
    "task_instruction.txt": "b82b41ef96dd8ff9e82cd92e332cf9cc3d34aee172ff90a258407d97fe7981d3",
    str(DATA): "4139c757d09d9d57535ba5755363ee34b7ee17a44331211f3df638860e3d8773",
    "dataset_previews/iris_without_species.csv.preview.txt":
        "f7497c9765219bde3706f28ac914d441d001151c16ea28489e2fc2fe64c29047",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_source() -> None:
    required = [SOURCE / "gold_program.py", SOURCE / "task_instruction.txt",
                SOURCE / DATA, SOURCE / "dataset_previews/iris_without_species.csv.preview.txt"]
    for path in required:
        if not path.is_file():
            raise RuntimeError(f"Missing Stage 1 file: {path}")
        relative = str(path.relative_to(SOURCE))
        if digest(path) != REVIEWED_HASHES[relative]:
            raise RuntimeError(f"Stage 1 file changed since review: {path}")
    if any(path.is_symlink() for path in SOURCE.rglob("*")):
        raise RuntimeError("Stage 1 task contains a symlink")
    if {str(path.relative_to(SOURCE)) for path in SOURCE.rglob("*") if path.is_file()} != set(REVIEWED_HASHES):
        raise RuntimeError("Stage 1 task file inventory changed since review")
    if DEST.exists() or WORK.exists():
        raise RuntimeError("Stage 2 destination or work directory already exists; preserve it for review")


def validate_output(path: Path) -> None:
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    if len(rows) != 7 or rows[0] != [""] + EXPECTED:
        raise RuntimeError("Gold CSV header or row count is unexpected")
    if [row[0] for row in rows[1:]] != LABELS:
        raise RuntimeError("Gold CSV statistic labels are unexpected")
    for row in rows[1:]:
        if len(row) != 5 or not all(math.isfinite(float(value)) for value in row[1:]):
            raise RuntimeError("Gold CSV has missing or nonfinite values")
    with (WORK / DATA).open(newline="", encoding="utf-8") as stream:
        source_rows = list(csv.reader(stream))
    if len(source_rows) != 151 or source_rows[0] != [""] + EXPECTED:
        raise RuntimeError("Input dataset shape changed")
    columns = [[float(row[index]) for row in source_rows[1:]] for index in range(1, 5)]
    calculations = {
        "min": min, "median": statistics.median, "max": max,
        "mean": statistics.mean, "var": statistics.variance,
        "std": statistics.stdev,
    }
    for row in rows[1:]:
        for index, column in enumerate(columns, start=1):
            expected = calculations[row[0]](column)
            if not math.isclose(float(row[index]), expected, rel_tol=1e-10, abs_tol=1e-12):
                raise RuntimeError(f"Gold CSV differs from independent calculation: {row[0]} {EXPECTED[index-1]}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Run the reference program in Docker")
    args = parser.parse_args()
    require_source()

    container = f"d3gym-stage2-389-{uuid.uuid4().hex[:12]}"
    pred_dir = WORK / "pred_results"
    command = [
        "docker", "run", "--rm", "--pull=never", "--name", container,
        "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--pids-limit", "64",
        "--memory", "1g", "--memory-swap", "1g", "--cpus", "1",
        "--ulimit", "fsize=1048576:1048576", "--ulimit", "nofile=256:256",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--tmpfs", "/tmp:rw,nosuid,size=64m",
        "--env", "HOME=/tmp", "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--mount", f"type=bind,src={WORK},dst=/task,readonly",
        "--mount", f"type=bind,src={pred_dir},dst=/task/pred_results",
        "--workdir", "/task", "--entrypoint", "python", IMAGE, "gold_program.py",
    ]
    if not args.execute:
        print("PREPARED / NOT_RUN. Build the image, then pass --execute to run Stage 2.")
        print("Docker command:", json.dumps(command))
        return

    LOGS.mkdir(parents=True, exist_ok=False)
    shutil.copytree(SOURCE, WORK)
    pred_dir.mkdir()
    receipt = {
        "task": "task_389", "status": "NOT_RUN", "image": IMAGE,
        "source_sha256": {str(path.relative_to(SOURCE)): digest(path) for path in SOURCE.rglob("*") if path.is_file()},
        "docker_command": command, "started_utc": datetime.now(timezone.utc).isoformat(),
    }
    started = time.monotonic()
    try:
        image = subprocess.run(["docker", "image", "inspect", IMAGE, "--format", "{{.Id}}"],
                               capture_output=True, text=True, check=True, timeout=15)
        receipt["image_id"] = image.stdout.strip()
        process = subprocess.run(command, capture_output=True, text=True, timeout=300)
        (LOGS / "stdout.txt").write_text(process.stdout, encoding="utf-8")
        (LOGS / "stderr.txt").write_text(process.stderr, encoding="utf-8")
        receipt["exit_code"] = process.returncode
        if process.returncode != 0:
            raise RuntimeError(f"Docker execution exited {process.returncode}")

        output = WORK / OUTPUT
        validate_output(output)
        receipt["gold_output_sha256"] = digest(output)

        # Stage 3 reads pred_results. Stage 4 reads the reference copy below.
        # Both copies are byte-for-byte identical to the program's output.
        for relative in [Path("gold_results") / output.name,
                         Path("benchmark/eval_programs/gold_results") / output.name]:
            target = WORK / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(output, target)
            if digest(target) != receipt["gold_output_sha256"]:
                raise RuntimeError(f"Reference output copy differs: {target}")

        shutil.copytree(WORK, DEST)
        receipt["status"] = "SUCCESS"
    except subprocess.TimeoutExpired as error:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True, timeout=30)
        receipt["status"] = "FAILED"
        receipt["error"] = f"Timeout: {error}"
        raise
    except Exception as error:
        receipt["status"] = "FAILED"
        receipt["error"] = str(error)
        raise
    finally:
        receipt["elapsed_seconds"] = round(time.monotonic() - started, 3)
        (LOGS / "execution_summary.json").write_text(
            json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
