"""Schedule short, credential-free intake windows on the existing Jed factory."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_factory as production
from scripts.hpc import scitas_stage_h as stage_h
from scripts.hpc.scitas_pair import BASE, PRESERVED_CANDIDATES
from scripts.zenodo_autoproduction import _CampaignLock

HOURS = (1, 4, 8, 12, 18, 24, 36, 48)
WINDOW_MINUTES = 8


def timestamp(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(epoch))


def schedule(output, script):
    if not c.on_jed():
        raise ValueError("Schedule intake windows from the Jed frontend")
    policy = factory.read(output / "plan.json")
    if policy["code_sha256"] != c.code_signature():
        raise ValueError("Intake windows must use the factory's frozen deployment")
    receipt = output / "intake-schedule.json"
    with _CampaignLock(output / "intake-scheduler"):
        started = time.time()
        plan = c.read_optional(
            receipt,
            {
                "start_epoch": started,
                "expires_epoch": started + 72 * 3600,
                "offset_hours": list(HOURS),
                "controller_sha256": c.sha(script.read_bytes()),
                "jobs": {},
            },
        )
        if plan["offset_hours"] != list(HOURS) or plan["controller_sha256"] != c.sha(
            script.read_bytes()
        ):
            raise ValueError("Scheduled intake configuration changed")
        for index, offset in enumerate(HOURS):
            key = str(index)
            prior = plan["jobs"].get(key, {})
            if prior.get("job_id"):
                continue
            name = "sna-intake-" + c.sha(f"{output}/{key}".encode())[:12]
            active = c.reconcile(name)
            if active:
                plan["jobs"][key] = {"job_id": active, "status": "ADOPTED_ACTIVE"}
                factory.atomic_json(receipt, plan)
                continue
            if since := prior.get("pending"):
                hits = c.slurm(
                    "sacct", "-X", "-nP", "--name", name, "-S", since, "-o", "JobIDRaw"
                ).splitlines()
                if len(hits) != 1 or not hits[0].isdigit():
                    raise ValueError("Earlier intake submission remains unresolved in accounting")
                plan["jobs"][key] = {"job_id": hits[0], "status": "ADOPTED_FROM_SACCT"}
                factory.atomic_json(receipt, plan)
                continue
            begin = plan["start_epoch"] + offset * 3600
            if min(time.time() + WINDOW_MINUTES * 60, begin) >= plan["expires_epoch"]:
                raise ValueError("The intake schedule has expired")
            wrap = shlex.join(
                [
                    "env",
                    f"PYTHONPATH={c.ROOT}:{c.ROOT / 'src'}",
                    sys.executable,
                    str(script),
                    "_poll",
                    "--campaign",
                    output.name,
                    "--index",
                    key,
                ]
            )
            plan["jobs"][key] = {"pending": timestamp(time.time())}
            factory.atomic_json(receipt, plan)
            try:
                reply = c.slurm(
                    "sbatch",
                    "--parsable",
                    "--export=NIL",
                    "--requeue",
                    f"--account={c.SCITAS_ACCOUNT}",
                    "--partition=academic",
                    f"--begin={timestamp(begin)}",
                    f"--deadline={timestamp(plan['expires_epoch'])}",
                    f"--time={WINDOW_MINUTES}",
                    f"--cpus-per-task={policy['workers']}",
                    "--mem=4G",
                    f"--job-name={name}",
                    f"--chdir={c.ROOT}",
                    f"--output={output}/intake-{index:02d}-%j.log",
                    f"--wrap={wrap}",
                )
            except subprocess.CalledProcessError:
                plan["jobs"][key] = {"status": "SUBMISSION_REJECTED"}
                factory.atomic_json(receipt, plan)
                raise
            job = reply.split(";", 1)[0]
            if not job.isdigit():
                raise ValueError("Unrecognized Slurm submission response")
            plan["jobs"][key] = {"job_id": job, "begin": timestamp(begin), "status": "SUBMITTED"}
            factory.atomic_json(receipt, plan)
        return plan


def poll(output, index):
    if os.environ.get("SLURM_CLUSTER_NAME") != "jed" or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Intake polling requires a Jed batch allocation")
    plan = factory.read(output / "intake-schedule.json")
    policy = factory.read(output / "plan.json")
    if (
        plan["controller_sha256"] != c.sha(Path(__file__).resolve().read_bytes())
        or policy["code_sha256"] != c.code_signature()
    ):
        raise ValueError("Scheduled controller or scientific deployment changed")
    wave = output / f"wave-intake-{index:02d}"
    receipt = wave / "intake-status.json"
    with _CampaignLock(output / "worker"):
        if receipt.exists():
            return factory.read(receipt)
        if time.time() >= plan["expires_epoch"] or (output / "stop.json").exists():
            return {"status": "INACTIVE"}
        state = output / "state"
        production.collect_intake(output, state)
        job_end = float(os.environ.get("SLURM_JOB_END_TIME", 0))
        deadline = min(job_end or time.time() + WINDOW_MINUTES * 60, plan["expires_epoch"]) - 25
        result = production.validate_new(output, wave, state, policy, deadline)
        report = {"slurm_job_id": os.environ["SLURM_JOB_ID"], "window": index, **result}
        factory.atomic_json(receipt, report)
        factory.atomic_json(output / "dashboard.json", production.dashboard(output))
        return report


def status(output):
    report = production.dashboard(output)
    schedule = c.read_optional(output / "intake-schedule.json", {"jobs": {}})
    ids = [job["job_id"] for job in schedule["jobs"].values() if job.get("job_id")]
    report["intake_windows"] = {
        "scheduled": len(ids),
        "recorded": len(list(output.glob("wave-intake-*/intake-status.json"))),
        "expires": timestamp(schedule["expires_epoch"]) if ids else None,
    }
    if ids:
        report["intake_windows"]["slurm"] = c.slurm(
            "sacct", "-X", "-nP", "-j", ",".join(ids), "-o", "JobID,State,Start,ExitCode"
        ).splitlines()
    repair = (
        BASE / "releases/intake-09/experiments/runs/scitas-production/kuma-scientific-repair-01"
    )
    if (repair / "report.json").exists():
        observed = factory.read(repair / "report.json")
        previous = factory.read(output / "plan.json")["prior_stage_g"]
        seen = {factory.recipe_key(row) for row in previous.values()}
        for path in output.glob("wave-*/stage-g/report.json"):
            seen.update(
                factory.recipe_key(r["dedup_signature"])
                for r in factory.read(path)["tasks"]
                if stage_h.queueable(r, set())
            )
        candidates = set()
        historical = set(PRESERVED_CANDIDATES)
        for task in observed["tasks"]:
            if stage_h.queueable(task, set()) and task["task_id"] not in historical:
                candidates.add(factory.recipe_key(task["dedup_signature"]))
        report["unique_stage_g_candidates"] = len(seen | candidates)
        report["kuma_repair"] = {
            "status": observed["status"],
            "jed_job_id": observed["slurm_job_id"],
            "kuma_job_id": observed["resources"]["kuma_gpu"].get("job_id"),
            "new_unique_stage_g": len(candidates - seen),
        }
    recovered = output / "zenodo-recovery/15130001/report.json"
    if recovered.is_file():
        receipt = factory.read(recovered)
        report["zenodo_recovery"] = {
            "record": receipt["record"],
            "notebooks": len(receipt["code_evidence"]),
            "datasets": len(receipt["data_evidence"]),
            "csv_members": sum(len(row.get("csv_members", [])) for row in receipt["data_evidence"]),
            "eligible_for_extraction": receipt["eligible_for_extraction"],
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("schedule", "_poll", "status"))
    parser.add_argument("--campaign", default="supply-1000-01")
    parser.add_argument("--index", type=int, choices=range(len(HOURS)))
    args = parser.parse_args()
    os.umask(0o077)
    output = production.run_path(args.campaign)
    if args.action == "schedule":
        result = schedule(output, Path(__file__).resolve())
    elif args.action == "status":
        result = status(output)
    else:
        if args.index is None:
            parser.error("A scheduler window index is required")
        result = poll(output, args.index)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
