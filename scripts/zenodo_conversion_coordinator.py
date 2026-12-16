"""Autonomous coordinator for the LLM conversion campaign (Lenovo + Kuma + Jed).

Each cycle: pull Kuma replies, compile them in the local pinned container
(oracle staging, reference, evaluator controls, input perturbation), push new
oracle requests to the running Kuma queue, ship newly validated packages to a
private Jed inbox and keep one Jed Apptainer validation job running over them,
then pull Jed verdicts and write ``dashboard.json``. Re-prepares requests when
the rights-admission input changes. Never resubmits while a job of the same
name is queued or running.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from scripts import zenodo_llm_conversion as conv
from scripts import zenodo_task_factory as f

HOME = Path.home()
RELEASE = "/home/hmidi/scientific-factory/releases/intake-15-catalog"
KUMA_RUN = f"{RELEASE}/experiments/runs/scitas-production/llm-conversion-01-kuma"
JED_RUN = f"{RELEASE}/experiments/runs/scitas-production/llm-conversion-01-jed"
KUMA = [
    "ssh",
    "-o",
    "BatchMode=yes",
    "-S",
    f"{HOME}/.ssh/scitas-kuma-recovery",
    "hmidi@kuma.hpc.epfl.ch",
]
JED = [
    "ssh",
    "-o",
    "BatchMode=yes",
    "-o",
    f"ControlPath={HOME}/.ssh/scitas-%r@%h-%p",
    "hmidi@jed.hpc.epfl.ch",
]
JED_PY = "/home/hmidi/scientific-factory/.runtime/jed/bin/python"


def sh(argv, timeout=180):
    done = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
    return done.returncode, done.stdout.strip(), done.stderr.strip()[-400:]


def rsync(transport, src, dst, *extra):
    return sh(["rsync", "-a", *extra, "-e", " ".join(transport[:-1]), src, dst], 600)


def jobs(transport, name):
    code, out, _ = sh([*transport, f"squeue -u hmidi -h -n {name} -o '%i %T'"], 60)
    return out.splitlines() if code == 0 else ["UNKNOWN"]


def submit_jed(log):
    code, out, err = sh(
        [
            *JED,
            (
                f"umask 077; mkdir -p {JED_RUN}/out; cd {RELEASE} && "
                "sbatch --parsable --export=NIL "
                "--account=cs-433 --qos=academic --partition=academic --cpus-per-task=8 --mem=16G "
                f"--time=30 --job-name=sna-conv01-validate --chdir={RELEASE} "
                f"--output={JED_RUN}/validate-%j.log "
                f"--wrap='env PYTHONPATH={RELEASE}:{RELEASE}/src "
                f"OMP_NUM_THREADS=1 {JED_PY} {JED_RUN}/scitas_conversion_validate.py "
                f"{JED_RUN}/inbox {JED_RUN}/out --workers 8'"
            ),
        ],
        120,
    )
    log.append({"jed_submit": out or err, "code": code})
    return out if code == 0 else None


def dashboard(state):
    local = conv.status()
    jed = {"validated": 0, "needs_repair": 0}
    out = conv.RUN / "jed-out"
    if out.is_dir():
        jed["validated"] = sum(1 for _ in out.glob("*/result.json"))
        jed["needs_repair"] = sum(1 for _ in out.glob("*/failure.json"))
    board = {
        "updated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "campaign": "llm-conversion-01",
        "llm_generated_gold_drafts": local["gold_replies"],
        "llm_oracle_implementations": local["oracle_replies"],
        "complete_evaluator_validated_local_docker": local["evaluator_validated_local"],
        "reference_and_input_dependence_validated_jed_apptainer": jed["validated"],
        "jed_needs_repair": jed["needs_repair"],
        "retained_repair_queue": local["retained_failures"],
        "failure_reasons": local["failure_reasons"],
        "jobs": state["jobs"],
        "final_accepted_new": 0,
        "stage_h": "QUEUE_ONLY",
        "note": "Converted tasks are not FINAL_ACCEPTED; independent solving is NOT_RUN.",
    }
    f.atomic_json(conv.RUN / "dashboard.json", board)
    return board


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=float, default=3)
    parser.add_argument("--cycle", type=int, default=60)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    os.umask(0o077)
    conv.RUN.mkdir(parents=True, exist_ok=True)
    state = {"jobs": {"kuma": [], "jed": []}, "rights_mtime": None}
    sh([*JED, f"umask 077; mkdir -p {JED_RUN}/inbox {JED_RUN}/out"])
    rsync(JED, "scripts/hpc/scitas_conversion_validate.py", f"{JED[-1]}:{JED_RUN}/")
    last_jed = 0.0
    shipped = set()
    stop = time.monotonic() + args.hours * 3600
    while time.monotonic() < stop:
        log = []
        mtime = conv.EXTRA_RIGHTS.stat().st_mtime if conv.EXTRA_RIGHTS.is_file() else None
        if mtime != state["rights_mtime"]:
            state["rights_mtime"] = mtime
            conv.prepare()
        rsync(KUMA, f"{KUMA[-1]}:{KUMA_RUN}/replies/", f"{conv.REPLIES}/")
        conv.compile_all(args.workers)
        rsync(KUMA, f"{conv.REQUESTS}/", f"{KUMA[-1]}:{KUMA_RUN}/requests/", "--ignore-existing")
        ready = sorted(p.parent for p in conv.TASKS.glob("*/result.json"))
        fresh = [p for p in ready if p.name not in shipped]
        for path in fresh:
            code, _, _ = rsync(JED, f"{path}/", f"{JED[-1]}:{JED_RUN}/inbox/{path.name}/")
            if code == 0:
                shipped.add(path.name)
        running = jobs(JED, "sna-conv01-validate")
        if fresh and not running and (len(fresh) >= 5 or time.monotonic() - last_jed > 600):
            job = submit_jed(log)
            if job:
                state["jobs"]["jed"].append(job)
                last_jed = time.monotonic()
        rsync(
            JED,
            f"{JED[-1]}:{JED_RUN}/out/",
            f"{conv.RUN / 'jed-out'}/",
            "--include=*/",
            "--include=result.json",
            "--include=failure.json",
            "--exclude=*",
        )
        state["jobs"]["kuma_queue"] = jobs(KUMA, "sna-conv01-kuma")
        state["jobs"]["jed_queue"] = running
        board = dashboard(state)
        print(json.dumps({**board, "log": log}), flush=True)
        if not state["jobs"]["kuma_queue"] and not running and board["llm_generated_gold_drafts"]:
            outstanding = conv.status()
            if outstanding["oracle_requests"] <= outstanding["oracle_replies"]:
                if not fresh:
                    break
        time.sleep(args.cycle)


if __name__ == "__main__":
    main()
