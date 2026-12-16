"""Persistent overnight production supervisor (Lenovo CPU/GPU + Kuma + Jed).

Commands (via ``./production.sh produce``)::

    start   start or resume in the background (no-op if already running)
    status  print the unified dashboard
    stop    request a safe stop (workers finish their current item)
    run     the foreground loop used by ``start``

Each cycle: re-prepare requests when rights admissions change; pull Kuma replies; ingest and
advance every open item on local CPU workers inside the pinned container; dispatch queued
requests by priority to the local GPU worker and Kuma; keep at most one Kuma GPU job and one
Jed validation job; ship locally validated packages to Jed; pull Jed verdicts; build a private
versioned delivery on Jed when the validated set grows; write ``dashboard.json``. Every remote
step tolerates SSH failure and is retried next cycle. Nothing runs past the deadline.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from scripts import zenodo_conversion_v2 as v2
from scripts import zenodo_llm_conversion as v1
from scripts import zenodo_task_factory as f

ROOT = Path(__file__).resolve().parents[1]
RUN = v2.RUN
DISPATCH_LOCAL = RUN / "dispatch/local"
DISPATCH_KUMA = RUN / "dispatch/kuma"
STOP = RUN / "STOP"
LOCK = RUN / "supervisor.lock"
DASHBOARD = RUN / "dashboard.json"
LOG = RUN / "supervisor.log"
DEADLINE = "2026-12-09T12:00:00+01:00"
ENDPOINT = ROOT / ".local/local-llm/endpoint.json"
LOCAL_START = Path.home() / ".local/sna-llm/start.sh"
HOME = Path.home()
RELEASE = "/home/hmidi/scientific-factory/releases/intake-15-catalog"
KUMA_RUN = f"{RELEASE}/experiments/runs/scitas-production/llm-conversion-02-kuma"
JED_RUN = f"{RELEASE}/experiments/runs/scitas-production/llm-conversion-02-jed"
SCI_SIF = "/home/hmidi/scientific-factory/.runtime/sci-v1/sci.sif"
DELIVERY_ROOT = "/home/hmidi/scientific-factory/team-delivery"
KUMA = [
    "ssh",
    "-o",
    "BatchMode=yes",
    "-o",
    "ConnectTimeout=20",
    "-S",
    f"{HOME}/.ssh/scitas-kuma-recovery",
    "hmidi@kuma.hpc.epfl.ch",
]
JED = [
    "ssh",
    "-o",
    "BatchMode=yes",
    "-o",
    "ConnectTimeout=20",
    "-o",
    f"ControlPath={HOME}/.ssh/scitas-%r@%h-%p",
    "hmidi@jed.hpc.epfl.ch",
]
KUMA_PY = "/home/hmidi/scientific-factory/.runtime/kuma-pilot-aedcc2d/venv/bin/python"
JED_PY = "/home/hmidi/scientific-factory/.runtime/jed/bin/python"
KUMA_JOB, JED_JOB = "sna-conv02-kuma", "sna-conv02-validate"
V1_KUMA_JOB = "5233898"


def now():
    return time.time()


def deadline():
    return datetime.fromisoformat(DEADLINE).timestamp()


def log(event, **fields):
    line = json.dumps(
        {"utc": datetime.now(UTC).isoformat(timespec="seconds"), "event": event, **fields}
    )
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(line + "\n")


def sh(argv, timeout=180):
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
        return done.returncode, done.stdout.strip(), done.stderr.strip()[-400:]
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def rsync(transport, src, dst, *extra, timeout=900):
    return sh(
        ["rsync", "-a", "--timeout=120", *extra, "-e", " ".join(transport[:-1]), src, dst], timeout
    )


def squeue(transport, name):
    code, out, _ = sh([*transport, f"squeue -u hmidi -h -n {name} -o '%i %T'"], 60)
    return None if code else [line.split() for line in out.splitlines()]


# ------------------------------------------------------------------ local GPU worker


def local_worker(state):
    if not ENDPOINT.is_file():
        return False
    endpoint = f.read(ENDPOINT)
    if not endpoint.get("verified_cuda"):
        return False
    code, _, _ = sh(
        ["curl", "-sf", "--max-time", "5", endpoint["base_url"].rstrip("/") + "/models"], 15
    )
    if code and LOCAL_START.is_file():
        sh(["bash", str(LOCAL_START)], 120)
        code, _, _ = sh(
            ["curl", "-sf", "--max-time", "5", endpoint["base_url"].rstrip("/") + "/models"], 15
        )
    if code:
        state["local_gpu"] = "ENDPOINT_DOWN"
        return False
    pid = state.get("local_worker_pid")
    if not pid or not Path(f"/proc/{pid}").exists():
        DISPATCH_LOCAL.mkdir(parents=True, exist_ok=True)
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "scripts.local_llm_worker",
                "--endpoint",
                str(ENDPOINT),
                "--dispatch",
                str(DISPATCH_LOCAL),
                "--replies",
                str(v2.REPLIES),
                "--stop-file",
                str(STOP),
                "--deadline",
                DEADLINE,
            ],
            cwd=ROOT,
            stdout=(RUN / "local-worker.log").open("a"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env={**os.environ, "PYTHONPATH": f"{ROOT}/src:{ROOT}"},
        )
        state["local_worker_pid"] = process.pid
        log("local_worker_started", pid=process.pid, model=endpoint["model"])
    state["local_gpu"] = "RUNNING"
    state["local_parallel"] = int(endpoint.get("num_parallel", 2))
    return True


# ------------------------------------------------------------------ dispatch


def dispatch(state, local_ok, kuma_ok):
    ledger = state.setdefault("dispatched", {})
    pending = [p for p in sorted(v2.REQUESTS.glob("*.json")) if not (v2.REPLIES / p.name).exists()]
    for name in list(ledger):
        if (v2.REPLIES / name).exists():
            ledger.pop(name)
    local_depth = sum(1 for _ in DISPATCH_LOCAL.glob("*.json")) if local_ok else 0
    kuma_depth = sum(1 for n, w in ledger.items() if w == "kuma")
    local_room = (3 * state.get("local_parallel", 2) - local_depth) if local_ok else 0
    kuma_room = (96 - kuma_depth) if kuma_ok else 0
    for path in pending:
        owner = ledger.get(path.name)
        if owner is None and local_room > 0 and (path.name[0] in "12" or kuma_room <= 0):
            shutil.copyfile(path, DISPATCH_LOCAL / path.name)
            ledger[path.name] = "local"
            local_room -= 1
        elif owner is None and kuma_room > 0:
            DISPATCH_KUMA.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, DISPATCH_KUMA / path.name)
            ledger[path.name] = "kuma"
            kuma_room -= 1
        elif owner is None and local_room > 0:
            shutil.copyfile(path, DISPATCH_LOCAL / path.name)
            ledger[path.name] = "local"
            local_room -= 1
        elif (
            owner == "kuma"
            and local_room > 0
            and path.name[0] in "12"
            and not (DISPATCH_LOCAL / path.name).exists()
        ):
            # Priority work waiting on Kuma may also be served locally; first reply wins.
            shutil.copyfile(path, DISPATCH_LOCAL / path.name)
            local_room -= 1
    state["queue"] = {
        "pending_total": len(pending),
        "local_depth": local_depth,
        "kuma_assigned": sum(1 for w in ledger.values() if w == "kuma"),
    }


def kuma_cycle(state):
    jobs = squeue(KUMA, KUMA_JOB)
    if jobs is None:
        state["kuma"] = "SSH_UNAVAILABLE"
        return False
    sh([*KUMA, f"umask 077; mkdir -p {KUMA_RUN}/requests {KUMA_RUN}/replies"], 60)
    # Keep the deployed worker current; a running job keeps the code it started with.
    rsync(
        KUMA,
        str(ROOT / "scripts/hpc/kuma_conversion_worker.py"),
        f"{KUMA[-1]}:{KUMA_RUN}/",
        "--checksum",
    )
    rsync(KUMA, f"{DISPATCH_KUMA}/", f"{KUMA[-1]}:{KUMA_RUN}/requests/", "--ignore-existing")
    rsync(KUMA, f"{KUMA[-1]}:{KUMA_RUN}/replies/", f"{v2.REPLIES}/", "--ignore-existing")
    backlog = sum(1 for n, w in state.get("dispatched", {}).items() if w == "kuma")
    remaining = deadline() - now()
    if not jobs and backlog >= 8 and remaining > 75 * 60:
        minutes = int(min(120, (remaining - 15 * 60) / 60))
        code, out, err = sh(
            [
                *KUMA,
                (
                    f"cd {RELEASE} && sbatch --parsable --export=NIL "
                    "--account=cs-433 --qos=academic "
                    "--partition=l40s --gres=gpu:nvidia_l40s:1 --cpus-per-task=8 --mem=44G "
                    f"--time={minutes} --job-name={KUMA_JOB} --chdir={RELEASE} "
                    f"--output={KUMA_RUN}/kuma-%j.log "
                    f"--wrap='env PYTHONPATH={RELEASE}:{RELEASE}/src "
                    f"PYTHONDONTWRITEBYTECODE=1 {KUMA_PY} {KUMA_RUN}/kuma_conversion_worker.py "
                    f"{KUMA_RUN} --minutes {minutes - 3} --idle-minutes 15 --batch 8'"
                ),
            ],
            120,
        )
        job = out.splitlines()[0] if code == 0 and out else None
        log("kuma_submit", job=job, error=None if job else err, minutes=minutes)
        if job:
            state.setdefault("jobs", {}).setdefault("kuma", []).append(job)
            jobs = [[job, "PENDING"]]
    code, out, _ = sh([*KUMA, f"cat {KUMA_RUN}/worker-status.json 2>/dev/null"], 60)
    if code == 0 and out:
        try:
            state["kuma_worker"] = json.loads(out)
        except json.JSONDecodeError:
            pass
    state["kuma"] = jobs
    return True


# ------------------------------------------------------------------ Jed


DETERMINISTIC = ROOT / ".local/mass-candidate-1000-01/deterministic-03"
LANES = {
    # lane: (job name, local package roots, remote inbox, remote out, policy argument)
    "sci": (JED_JOB, (v2.TASKS,), "inbox", "out", f"--policy {JED_RUN}/sci-policy.json"),
    "std": (JED_JOB + "-std", (v1.TASKS, DETERMINISTIC), "inbox-std", "out-std", ""),
}


def task_record(folder):
    """(task id, normalized output digest, in-scope flag) for a locally validated package."""
    gold = next(folder.glob("curator/matched_tasks/*/benchmark/eval_programs/gold_results/*.json"))
    config = f.read(next(folder.glob("curator/matched_tasks/*/task-manifest.json")))
    text = next(folder.glob("curator/matched_tasks/*/task_instruction.txt")).read_text("utf-8")
    task = text.split("\n\nWrite pred_results")[0]
    scope = (
        config["expected_values"] >= v2.MIN_VALUES
        and len(text) >= 200
        and not v2.UNEVALUATED.search(task)
    )
    return folder.name, v1.normalized(f.read(gold)), scope


def local_packages(roots):
    for root in roots:
        for report in sorted(root.glob("task_zenodo_*/result.json")):
            if f.read(report).get("evaluator") == "PASS":
                yield report.parent


def jed_lane(state, lane):
    job_name, roots, inbox, out, policy = LANES[lane]
    jobs = squeue(JED, job_name)
    if jobs is None:
        return "SSH_UNAVAILABLE"
    lane_state = state.setdefault("lanes", {}).setdefault(lane, {"shipped": []})
    shipped = lane_state["shipped"]
    fresh = []
    for folder in local_packages(roots):
        tid, _, in_scope = task_record(folder)
        if tid in shipped or not in_scope:
            continue
        code, _, _ = rsync(
            JED, f"{folder}/", f"{JED[-1]}:{JED_RUN}/{inbox}/{tid}/", "--exclude=validated/"
        )
        if code == 0:
            shipped.append(tid)
            fresh.append(tid)
    if fresh:
        lane_state["waiting_since"] = lane_state.get("waiting_since") or now()
    waiting = lane_state.get("waiting_since")
    if (
        state.get("jed_ready")
        and not jobs
        and waiting
        and (len(shipped) - lane_state.get("submitted", 0) >= 5 or now() - waiting > 900)
        and deadline() - now() > 40 * 60
    ):
        code, out_text, err = sh(
            [
                *JED,
                (
                    f"cd {RELEASE} && sbatch --parsable --export=NIL "
                    "--account=cs-433 --qos=academic "
                    "--partition=academic --cpus-per-task=8 --mem=24G --time=45 "
                    f"--job-name={job_name} --chdir={RELEASE} "
                    f"--output={JED_RUN}/validate-{lane}-%j.log "
                    f"--wrap='env PYTHONPATH={RELEASE}:{RELEASE}/src OMP_NUM_THREADS=1 {JED_PY} "
                    f"{JED_RUN}/scitas_conversion_validate.py {JED_RUN}/{inbox} {JED_RUN}/{out} "
                    f"--workers 8 {policy}'"
                ),
            ],
            120,
        )
        job = out_text.splitlines()[0] if code == 0 and out_text else None
        log("jed_submit", lane=lane, job=job, error=None if job else err)
        if job:
            state.setdefault("jobs", {}).setdefault("jed", []).append(job)
            lane_state["submitted"] = len(shipped)
            lane_state["waiting_since"] = None
            jobs = [[job, "PENDING"]]
    rsync(
        JED,
        f"{JED[-1]}:{JED_RUN}/{out}/",
        f"{RUN / ('jed-' + out)}/",
        "--include=*/",
        "--include=result.json",
        "--include=failure.json",
        "--exclude=*",
    )
    return jobs


def jed_cycle(state):
    if squeue(JED, JED_JOB) is None:
        state["jed"] = "SSH_UNAVAILABLE"
        return
    sh(
        [
            *JED,
            f"umask 077; mkdir -p {JED_RUN}/inbox {JED_RUN}/out {JED_RUN}/inbox-std "
            f"{JED_RUN}/out-std",
        ],
        60,
    )
    for script in ("scitas_conversion_validate.py", "scitas_conversion_delivery.py"):
        rsync(JED, str(ROOT / "scripts/hpc" / script), f"{JED[-1]}:{JED_RUN}/", "--checksum")
    if not state.get("jed_ready"):
        code, out, _ = sh([*JED, f"cat {SCI_SIF}.sha256 2>/dev/null"], 60)
        if code == 0 and out:
            policy = {
                "executable": "/usr/bin/apptainer",
                "image": SCI_SIF,
                "image_sha256": out.split()[0],
                "runtime_version": "apptainer version 1.4.5-3.el9",
                "runtime": v2.RUNTIME,
                "isolation_approval_reference": "Operator-approved compute-node isolation "
                "canary and generated-reference pilot; python-sci-v1 runtime authorized "
                "for the 2026-12-08 overnight campaign",
            }
            path = RUN / "jed-sci-policy.json"
            f.atomic_json(path, policy)
            code, _, _ = rsync(JED, str(path), f"{JED[-1]}:{JED_RUN}/sci-policy.json")
            state["jed_ready"] = code == 0
    jobs = {lane: jed_lane(state, lane) for lane in LANES}
    validated = sorted(
        p.parent.name
        for out in ("out", "out-std")
        for p in (RUN / f"jed-{out}").glob("*/result.json")
    )
    idle = all(isinstance(j, list) and not j for j in jobs.values())
    if (
        validated
        and validated != state.get("delivered")
        and idle
        and now() - state.get("last_delivery", 0) > 1800
    ):
        version = len(state.setdefault("deliveries", [])) + 1
        target = f"{DELIVERY_ROOT}/20261208-conversion-02-v{version:02d}"
        code, out, err = sh(
            [
                *JED,
                (
                    f"cd {RELEASE} && umask 077 && "
                    f"{JED_PY} {JED_RUN}/scitas_conversion_delivery.py "
                    f"{target} --lane {JED_RUN}/out {JED_RUN}/inbox "
                    f"--lane {JED_RUN}/out-std {JED_RUN}/inbox-std"
                ),
            ],
            600,
        )
        log("delivery", target=target, ok=code == 0, detail=(out or err)[-200:])
        if code == 0:
            state["deliveries"].append(target)
            state["delivered"] = validated
            state["last_delivery"] = now()
    state["jed"] = jobs


# ------------------------------------------------------------------ dashboard


def dashboard(state, cycle_seconds):
    local = v2.status()
    complete, low_scope, unique = [], [], set()
    for folder in local_packages((v2.TASKS, v1.TASKS, DETERMINISTIC)):
        tid, digest, in_scope = task_record(folder)
        if digest in unique:
            continue
        unique.add(digest)
        (complete if in_scope else low_scope).append(tid)
    jed_ok = sorted(
        p.parent.name
        for out in ("out", "out-std")
        for p in (RUN / f"jed-{out}").glob("*/result.json")
    )
    jed_bad = sum(
        1 for out in ("out", "out-std") for _ in (RUN / f"jed-{out}").glob("*/failure.json")
    )
    started = state.setdefault("started", now())
    hours = max((now() - started) / 3600, 1e-6)
    disk = shutil.disk_usage(ROOT)
    load = os.getloadavg()
    board = {
        "updated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "deadline": DEADLINE,
        "historical": {
            "final_accepted": 114,
            "stage_g_unique": 45,
            "candidate_specifications": 1165,
            "llm_science_05_validated": 7,
        },
        "campaign_v1_header_only": v1.status(),
        "campaign_v2": local,
        "complete_tasks_in_scope_local": len(complete),
        "complete_task_ids": complete,
        "low_scope_retained": low_scope,
        "jed_apptainer_validated": len(jed_ok),
        "jed_apptainer_validated_ids": jed_ok,
        "jed_needs_repair": jed_bad,
        "complete_per_hour": round(len(complete) / hours, 2),
        "final_accepted_new": 0,
        "independent_solver": "NOT_RUN",
        "stage_h": "QUEUE_ONLY",
        "deliveries": state.get("deliveries", []),
        "resources": {
            "local_gpu": state.get("local_gpu"),
            "kuma_jobs": state.get("kuma"),
            "kuma_worker": state.get("kuma_worker"),
            "jed_jobs": state.get("jed"),
            "jobs_submitted": state.get("jobs", {}),
            "queue": state.get("queue"),
            "cpu_load_1_5_15": [round(x, 2) for x in load],
            "disk_free_gb": round(disk.free / 1e9, 1),
            "cycle_seconds": round(cycle_seconds, 1),
        },
        "remaining_eligible_gold_requests": local["requests"]["gold"] - local["replies"]["gold"],
    }
    f.atomic_json(DASHBOARD, board)
    return board


# ------------------------------------------------------------------ loop


def run(cycle, workers):
    RUN.mkdir(parents=True, exist_ok=True)
    lock = LOCK.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("A supervisor is already running") from None
    lock.write(str(os.getpid()))
    lock.flush()
    state_path = RUN / "supervisor-state.json"
    state = f.read(state_path) if state_path.is_file() else {}
    pid = state.get("local_worker_pid")
    if pid and not Path(f"/proc/{pid}").exists():
        state.pop("local_worker_pid")
    rights_mtime = None
    log("start", pid=os.getpid())
    while not STOP.exists() and now() < deadline():
        began = now()
        try:
            mtime = v1.EXTRA_RIGHTS.stat().st_mtime if v1.EXTRA_RIGHTS.is_file() else None
            if mtime != rights_mtime:
                rights_mtime = mtime
                log("prepare", new=v2.prepare())
            access = v1.scope()
            local_ok = local_worker(state)
            kuma_ok = kuma_cycle(state)
            v2.step(access, v1.known_outputs(), workers)
            dispatch(state, local_ok, kuma_ok)
            if kuma_ok:
                rsync(
                    KUMA,
                    f"{DISPATCH_KUMA}/",
                    f"{KUMA[-1]}:{KUMA_RUN}/requests/",
                    "--ignore-existing",
                )
            jed_cycle(state)
            retire_v1(state)
        except Exception as error:  # noqa: BLE001 - never let one cycle stop production
            log("cycle_error", error=f"{type(error).__name__}: {str(error)[:300]}")
        f.atomic_json(state_path, state)
        dashboard(state, now() - began)
        time.sleep(max(5, cycle - (now() - began)))
    log("stop", reason="STOP file" if STOP.exists() else "deadline")
    f.atomic_json(state_path, state)


def retire_v1(state):
    """Stop the v1 coordinator once its Kuma job has ended (v2 supersedes it)."""
    if state.get("v1_retired"):
        return
    code, out, _ = sh([*KUMA, f"squeue -h -j {V1_KUMA_JOB} 2>/dev/null"], 60)
    if code == 0 and not out:
        pidfile = v1.RUN / "coordinator.pid"
        if pidfile.is_file():
            try:
                os.kill(int(pidfile.read_text().strip()), signal.SIGTERM)
            except (ProcessLookupError, ValueError):
                pass
        state["v1_retired"] = True
        log("v1_retired")


def main():
    parser = argparse.ArgumentParser(description="Overnight production supervisor")
    parser.add_argument("command", choices=("start", "run", "status", "stop"))
    parser.add_argument("--cycle", type=int, default=60)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    RUN.mkdir(parents=True, exist_ok=True)
    if args.command == "run":
        STOP.unlink(missing_ok=True)
        run(args.cycle, args.workers)
    elif args.command == "start":
        STOP.unlink(missing_ok=True)
        with LOCK.open("a+") as probe:
            try:
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(probe, fcntl.LOCK_UN)
            except BlockingIOError:
                print("Supervisor already running; status: ./production.sh produce status")
                return
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "scripts.zenodo_production_supervisor",
                "run",
                "--cycle",
                str(args.cycle),
                "--workers",
                str(args.workers),
            ],
            cwd=ROOT,
            stdout=(RUN / "supervisor.out").open("a"),
            stderr=subprocess.STDOUT,
            start_new_session=True,
            env={**os.environ, "PYTHONPATH": f"{ROOT}/src:{ROOT}"},
        )
        print(f"Supervisor started (pid {process.pid}); deadline {DEADLINE}")
    elif args.command == "stop":
        STOP.touch()
        print(
            "Stop requested; the supervisor and local worker exit after the current cycle. "
            "Running Slurm jobs finish on their own time limits."
        )
    else:
        print(json.dumps(f.read(DASHBOARD), indent=1) if DASHBOARD.is_file() else "No dashboard")


if __name__ == "__main__":
    main()
