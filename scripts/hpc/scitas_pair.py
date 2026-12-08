"""Submit two independent, cooperating Slurm allocations from the operator terminal."""

from __future__ import annotations

import argparse
import json
import math
import re
import shlex
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_scitas as c
from scripts.hpc.scitas_advisory_queue import MODEL_HOME, complete
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_task_factory import atomic_json, read, recipe_key

BASE = Path("/home/hmidi/scientific-factory")
CPU_PYTHON = BASE / ".runtime/jed/bin/python"
GPU_PYTHON = MODEL_HOME / "venv/bin/python"
APPROVED_PILOT_IDS = [19515, 22604, 22624, 22642]
# Ceiling for the previously authorized operator campaign envelope (72 h).
BOUNDED_FULL_MAX_MINUTES = 4320
BOUNDED_FULL_MAX_REQUESTS = 256
MAX_JED_CPUS = 8


def eligible_notebook_ids(deployment):
    """Full eligible-source scope for a campaign that drives both clusters.

    The bounded pilot keeps APPROVED_PILOT_IDS; a full-inventory campaign uses
    every notebook in the deployed, checksum-verified source scope so Jed (CPU)
    and Kuma (GPU advisory) both process the complete authorized inventory.
    """
    scope = read(c.ROOT / "source-scope.json")
    return [row["notebook_id"] for row in scope["sources"]]
PRESERVED_CANDIDATES = [
    "task_zenodo_19519_workflow_6ba1c81b6ae797f038c6",
    "task_zenodo_20784_workflow_6eed257620009dd2ea4e",
    "task_zenodo_4256_workflow_2b72c96e5665a00f84c7",
    "task_zenodo_5859_workflow_d35f8d5ee5049a12daf9",
]


def name(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", value):
        raise ValueError("Use a lowercase release or campaign name")
    return value


def ssh(cluster, release, *args):
    root = BASE / "releases" / name(release)
    command = f"cd {shlex.quote(str(root))} && " + shlex.join(
        [
            "env",
            f"PRODUCTION_PYTHON={CPU_PYTHON}",
            "./production.sh",
            *args,
        ]
    )
    process = subprocess.run(
        [
            "ssh",
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "ControlMaster=no",
            "-o",
            "ControlPath=~/.ssh/scitas-%r@%h-%p",
            "-o",
            "StrictHostKeyChecking=yes",
            c.scitas_targets()[cluster],
            command,
        ],
        timeout=60,
        check=False,
    )
    if process.returncode:
        raise ValueError(f"{cluster} operator command exited {process.returncode}")


def setup_paired(manifest_sha, policy=None, intake_directory=None, intake_wait_seconds=None):
    if not c.on_jed():
        raise ValueError("Configure the deployment on the Jed frontend")
    scope = c.ROOT / "source-scope.json"
    if not re.fullmatch(r"[0-9a-f]{64}", manifest_sha) or c.sha(scope.read_bytes()) != manifest_sha:
        raise ValueError("The exact approved transfer scope does not match")
    entries = read(c.ROOT / "transfer-manifest.json")
    c.verify_manifest(c.ROOT, entries)
    sources = {row["notebook_id"]: row for row in read(scope)["sources"]}
    # Preserve any intake-watching configuration recorded by a prior standalone
    # `setup` so the paired campaign also ingests newly approved sources.
    prior = c.read_optional(c.RUNS / "deployment-scitas.json", {})
    if policy is None:
        pr = read(BASE / ".runtime/pilot-policy.json")
        pr["deployment_approval_reference"] = prior.get(
            "deployment_approval_reference", f"Operator-approved scoped transfer {manifest_sha}"
        )
        for key in ("apptainer", "advice"):
            if key in prior:
                pr[key] = prior[key]
        if model := prior.get("model_synthesis"):
            pr["model_synthesis"] = {key: model[key] for key in c.MODEL_POLICY_FIELDS}
        policy = c.ROOT / ".runtime/mass-policy.json"
        atomic_json(policy, pr)
    intake_directory = intake_directory or prior.get("intake_directory")
    if intake_wait_seconds is None:
        intake_wait_seconds = prior.get("intake_wait_seconds", 0)
    deployment = c.deployment(
        SimpleNamespace(
            profile="scitas",
            state=c.DEFAULT_STATE,
            rights=prior.get("rights", []),
            policy=policy,
            intake_wait_seconds=intake_wait_seconds,
            intake_directory=intake_directory,
        )
    )
    deployment["paired_scope"] = {
        "manifest_sha256": manifest_sha,
        "notebook_sha256": [sources[nid]["notebook_sha256"] for nid in APPROVED_PILOT_IDS],
        "notebook_ids": APPROVED_PILOT_IDS,
        "max_requests": 6,
        "max_minutes": 8,
        "long_campaign_approved": False,
        "stage_h": "AWAITING_SEPARATE_ISOLATION_AND_APPROVAL",
    }
    deployment["full_scope"] = {
        "manifest_sha256": manifest_sha,
        "notebook_ids": sorted(sources),
        "notebook_sha256": [sources[nid]["notebook_sha256"] for nid in sorted(sources)],
        "max_requests": BOUNDED_FULL_MAX_REQUESTS,
        "max_minutes": BOUNDED_FULL_MAX_MINUTES,
        "stage_h": "QUEUE_ONLY",
    }
    atomic_json(c.RUNS / "deployment-scitas.json", deployment)
    return {"status": "READY_FOR_BOUNDED_PAIRED_PILOT", "inventory": deployment["inventory"]}


def production_scope(deploy, approval_sha):
    path = c.ROOT / ".runtime/production-approval.json"
    if not approval_sha or not path.is_file() or c.sha(path.read_bytes()) != approval_sha:
        raise ValueError("Long production requires the exact separately approved policy")
    approval = read(path)
    scope = deploy["paired_scope"]
    if approval["source_scope_sha256"] != scope["manifest_sha256"] or not approval.get(
        "approval_reference"
    ):
        raise ValueError("Production policy is outside the approved data scope")
    if approval.get("stage_h") != "QUEUE_ONLY":
        raise ValueError("This release cannot launch an independent solver")
    runs = c.RUNS
    if (release := approval.get("validated_pilot_release")) and release != c.ROOT.name:
        origin = BASE / "releases" / name(release)
        pipeline = [path for path in c.PIPELINE_FILES if path != "scripts/hpc/scitas_pair.py"]
        if c.manifest(origin, [origin / path for path in pipeline]) != c.manifest(
            c.ROOT, [c.ROOT / path for path in pipeline]
        ):
            raise ValueError("Prior paired evidence uses different scientific pipeline files")
        if c.sha((origin / "source-scope.json").read_bytes()) != approval["source_scope_sha256"]:
            raise ValueError("Prior paired evidence uses a different approved source scope")
        runs = origin / c.RUNS.relative_to(c.ROOT)
        config = read(runs / name(approval["validated_pilot"]) / "config.json")
        if (
            config["profile"] != "scitas"
            or config["environment"]["oracle"] != deploy["runtime"]
            or config["deployment"]["apptainer"] != deploy["apptainer"]
        ):
            raise ValueError("Prior paired evidence uses a different scientific runtime")
    pilot = runs / name(approval["validated_pilot"]) / "report.json"
    if c.sha(pilot.read_bytes()) != approval["pilot_report_sha256"]:
        raise ValueError("Paired pilot evidence differs from the approved receipt")
    report = read(pilot)
    if (
        report.get("status") != "SUPPLY_EXHAUSTED"
        or max(
            report["stages"].get("gpu_assisted_stage_g", 0),
            report["stages"].get("kuma_synthesis_stage_g", 0),
        ) < 1
        or not report.get("slurm_job_id")
        or not report["resources"]["kuma_gpu"].get("job_id")
    ):
        raise ValueError("Production requires a real paired advisory-to-Stage-G pass")
    allowed = {
        row["notebook_id"]: row["notebook_sha256"]
        for row in read(c.ROOT / "source-scope.json")["sources"]
    }
    ids = approval["advisor_notebook_ids"]
    if not ids or any(type(nid) is not int or nid not in allowed for nid in ids):
        raise ValueError("Production advisor scope contains an unapproved source")
    if not (
        type(approval.get("cpu_minutes")) is int
        and 1 <= approval["cpu_minutes"] <= BOUNDED_FULL_MAX_MINUTES
        and type(approval.get("gpu_minutes")) is int
        and 1 <= approval["gpu_minutes"] <= BOUNDED_FULL_MAX_MINUTES
        and type(approval.get("max_requests")) is int
        and 1 <= approval["max_requests"] <= BOUNDED_FULL_MAX_REQUESTS
        and type(approval.get("jed_cpus")) is int
        and 1 <= approval["jed_cpus"] <= MAX_JED_CPUS
        and approval.get("jed_memory") in {"4G", "8G", "16G"}
    ):
        raise ValueError("Invalid approved production resource limits")
    return {
        **scope,
        "notebook_ids": ids,
        "notebook_sha256": [allowed[nid] for nid in ids],
        "max_minutes": approval["cpu_minutes"],
        "gpu_minutes": approval["gpu_minutes"],
        "max_requests": approval["max_requests"],
        "jed_cpus": approval["jed_cpus"],
        "jed_memory": approval["jed_memory"],
        "approval_sha256": approval_sha,
        "long_campaign_approved": True,
    }, [t["task_id"] for t in report["tasks"] if t["evaluator"] == "PASS"]


def reuse_advice(run, policy, source):
    release, _, campaign = source.partition("/")
    origin = BASE / "releases" / name(release) / c.RUNS.relative_to(c.ROOT) / name(campaign)
    previous = read(origin / "config.json")["paired_advisor"]
    for field in ("manifest_sha256", "notebook_sha256", "local_synthesis"):
        if policy.get(field) != previous.get(field):
            raise ValueError("Prior Kuma results use a different source scope or synthesis policy")
    origin_folder = origin / "advice"
    folder = run / "advice"
    with _CampaignLock(origin / "coordinator"), _CampaignLock(origin_folder / "gpu"):
        status = read(origin_folder / "gpu-status.json")
        if status["status"] not in {"DRAINED", "FAILED", "BUDGET_EXHAUSTED", "GPU_TIME_LIMIT"}:
            raise ValueError("Prior Kuma allocation has no terminal worker receipt")
        budget = read(origin_folder / "inference-budget.json")
        for rid, reservation in budget["reservations"].items():
            if not re.fullmatch(r"[a-f0-9]{64}\.(?:1|2|3|synthesis)", rid):
                raise ValueError("Invalid prior Kuma request ID")
            if reservation.get("status") != "COMPLETED":
                continue
            request = read(origin_folder / "requests" / f"{rid}.json")
            if recipe_key(request) != reservation.get("request_sha256"):
                raise ValueError("Prior Kuma request differs from reservation receipt")
            complete(folder, rid, reservation)
        atomic_json(
            folder / "gpu-status.json", {**status, "status": "REPLAY_ONLY", "origin": source}
        )


def cpu_start(
    run, minutes, target, long, approval_sha=None, full=False, kuma_synthesis=False,
    replay_advice=None,
):
    if not c.on_jed():
        raise ValueError("Submit the CPU allocation from Jed")
    deploy = read(c.RUNS / "deployment-scitas.json")
    scope = deploy["paired_scope"]
    preserved = list(PRESERVED_CANDIDATES)
    if long:
        scope, validated = production_scope(deploy, approval_sha)
        preserved.extend(validated)
    elif full:
        scope = deploy["full_scope"]
    if full or long:
        # Verified by the earlier intake-03 paired run.
        preserved.append("task_zenodo_22642_workflow_efcbc75e6ead3526fb46")
    if not 1 <= minutes <= scope["max_minutes"] or not 1 <= target <= 10_000:
        raise ValueError("Campaign exceeds the approved limit")
    if deploy["code_sha256"] != c.code_signature():
        raise ValueError("Deployment code changed after the checksum gate")
    config = c.create_campaign(
        SimpleNamespace(
            profile="scitas",
            hours=minutes / 60,
            workers=scope.get("jed_cpus", 2),
            target=target,
            ids=scope["notebook_ids"],
            experimental=False,
        ),
        "pilot",
    )
    if long:
        config["deployment"]["memory"] = scope["jed_memory"]
    else:
        config["deployment"].pop("model_synthesis", None)
    if long or full:
        config.update(mode="run", ids=[])
    config["paired_advisor"] = {
        **scope,
        "directory": str(run / "advice"),
        "local_synthesis": kuma_synthesis,
    }
    if replay_advice:
        if not full or not kuma_synthesis:
            raise ValueError("Kuma replay requires the bounded full synthesis campaign")
        config["paired_advisor"]["replay_advice"] = replay_advice
    config["prevalidated_ids"] = sorted(set(preserved))
    with _CampaignLock(run / "configure"):
        path = run / "config.json"
        if path.exists() and read(path) != config:
            raise ValueError("The campaign configuration is immutable")
        if not path.exists():
            if replay_advice:
                reuse_advice(run, config["paired_advisor"], replay_advice)
            atomic_json(path, config)
        previous = c.read_optional(run / "submission.json", {"launches": []})
        if previous["launches"] and not previous.get("pending"):
            return {
                "jed_job_id": previous["launches"][-1]["job_id"],
                "campaign": run.name,
                "status": "ALREADY_SUBMITTED",
            }
    return {"jed_job_id": c.submit(run, config), "campaign": run.name}


def gpu_start(run, minutes, resume=False):
    config = read(run / "config.json")
    policy = config["paired_advisor"]
    if policy.get("replay_advice"):
        return {"status": "REPLAY_ONLY"}
    from socket import gethostname

    if not gethostname().startswith("kuma") or not 1 <= minutes <= policy.get(
        "gpu_minutes", policy["max_minutes"]
    ):
        raise ValueError("Submit the approved advisor from the Kuma frontend")
    prior = run / "gpu-submission.json"
    job_name = "sna-kuma-" + c.sha(str(run).encode())[:12]
    with _CampaignLock(run / "gpu-submission-lock"):
        state = c.read_optional(prior, {"launches": []})
        active = c.reconcile(job_name)
        if active:
            if not state["launches"] or state["launches"][-1] != active:
                state["launches"].append(active)
            state.pop("pending", None)
            atomic_json(prior, state)
            return {"kuma_job_id": active, "status": "ACTIVE"}
        if state.get("pending"):
            rows = c.slurm(
                "sacct",
                "-X",
                "-nP",
                "--name",
                job_name,
                "-S",
                state["pending"],
                "-o",
                "JobIDRaw",
            ).splitlines()
            found = [job for job in rows if job.isdigit() and job not in state["launches"]]
            if len(found) != 1:
                raise ValueError("Prior Kuma submission is unresolved in accounting")
            state["launches"].append(found[0])
            state.pop("pending")
            atomic_json(prior, state)
            return {"kuma_job_id": found[0], "status": "ADOPTED"}
        if state["launches"] and not resume:
            return {"kuma_job_id": state["launches"][-1], "status": "ALREADY_SUBMITTED"}
        budget = c.read_optional(run / "advice/inference-budget.json", {"reservations": {}})
        if len(budget["reservations"]) >= policy["max_requests"]:
            return {"status": "BUDGET_EXHAUSTED"}
        job_budget = c.read_optional(run / "checkpoint.json", {}).get("deadline_epoch")
        gpu_budget = c.read_optional(run / "gpu-deadline.json", {}).get("deadline_epoch")
        if gpu_budget is not None:
            job_budget = min(job_budget, gpu_budget) if job_budget is not None else gpu_budget
        if job_budget is not None:
            minutes = min(minutes, math.ceil((job_budget - time.time()) / 60))
        if minutes < 1:
            return {"status": "CAMPAIGN_DEADLINE"}
        wrapped = shlex.join(
            [
                "env",
                f"PYTHONPATH={c.ROOT / 'src'}",
                "PYTHONDONTWRITEBYTECODE=1",
                str(GPU_PYTHON),
                "-m",
                "scripts.hpc.scitas_advisory_queue",
                str(run),
                "--minutes",
                str(minutes),
            ]
        )
        state["pending"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        atomic_json(prior, state)
        try:
            job = c.slurm(
                "sbatch",
                "--parsable",
                "--export=NIL",
                "--account=cs-433",
                "--qos=academic",
                "--partition=l40s",
                "--gres=gpu:nvidia_l40s:1",
                "--cpus-per-task=4",
                "--mem=22G",
                f"--time={minutes}",
                f"--job-name={job_name}",
                f"--chdir={c.ROOT}",
                f"--output={run}/kuma-%j.log",
                f"--wrap={wrapped}",
            ).split(";", 1)[0]
        except subprocess.CalledProcessError:
            state.pop("pending")
            atomic_json(prior, state)
            raise
        if not job.isdigit():
            raise ValueError("Unrecognized Kuma submission response")
        state["launches"].append(job)
        state.pop("pending")
        atomic_json(prior, state)
        return {"kuma_job_id": job, "status": "SUBMITTED"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action",
        choices=(
            "setup",
            "start",
            "resume",
            "status",
            "stop",
            "collect",
            "_setup",
            "_jed",
            "_kuma",
            "_resume_kuma",
            "_gpu_status",
        ),
    )
    p.add_argument("--release", default="intake-01")
    p.add_argument("--campaign", default="paired-pilot-01")
    p.add_argument("--minutes", type=int, default=8)
    p.add_argument("--target", type=int, default=1000)
    p.add_argument("--gpu-minutes", type=int)
    p.add_argument("--approval-sha")
    p.add_argument("--manifest-sha")
    p.add_argument("--reuse-advice-from", metavar="RELEASE/CAMPAIGN")
    p.add_argument("--policy", type=Path)
    p.add_argument("--intake-directory", type=Path)
    p.add_argument("--intake-wait-seconds", type=int, choices=range(61))
    p.add_argument("--production", action="store_true")
    p.add_argument(
        "--full",
        action="store_true",
        help="Bounded full-inventory campaign over every eligible source (both clusters)",
    )
    p.add_argument(
        "--kuma-synthesis",
        action="store_true",
        help="Use the approved Kuma model for structured recipe proposals after Swiss AI",
    )
    p.add_argument("--destination", default=".runtime/paired-campaign-collection")
    args = p.parse_args()
    run = c.RUNS / name(args.campaign)
    if args.action.startswith("_"):
        if args.action == "_setup":
            result = setup_paired(
                args.manifest_sha, args.policy, args.intake_directory, args.intake_wait_seconds
            )
        elif args.action == "_jed":
            result = cpu_start(
                run, args.minutes, args.target, args.production, args.approval_sha,
                args.full, args.kuma_synthesis, args.reuse_advice_from,
            )
        elif args.action == "_gpu_status":
            state = c.read_optional(run / "gpu-submission.json", {"launches": []})
            result = {
                "submission": state,
                "worker": c.read_optional(run / "advice/gpu-status.json", {"status": "NOT_RUN"}),
            }
            if state["launches"]:
                result["accounting"] = c.slurm(
                    "sacct",
                    "-X",
                    "-nP",
                    "-j",
                    state["launches"][-1],
                    "-o",
                    "JobID,State,Elapsed,ExitCode,AllocTRES",
                )
        else:
            result = gpu_start(run, args.minutes, resume=args.action == "_resume_kuma")
        print(json.dumps(result, indent=2))
        return
    common = ("--campaign", args.campaign)
    limits = ("--minutes", str(args.minutes), "--target", str(args.target))
    default_gpu = args.minutes if args.full or args.production else min(args.minutes, 8)
    gpu_limits = ("--minutes", str(args.gpu_minutes or default_gpu))
    if args.action == "setup":
        policy = ("--policy", str(args.policy)) if args.policy else ()
        intake = ("--intake-directory", str(args.intake_directory)) if args.intake_directory else ()
        if args.intake_wait_seconds is not None:
            intake += ("--intake-wait-seconds", str(args.intake_wait_seconds))
        ssh(
            "jed", args.release, "pair", "_setup", "--manifest-sha", args.manifest_sha,
            *policy, *intake,
        )
    elif args.action == "start":
        if args.production and not args.approval_sha:
            p.error("--production requires --approval-sha for a separately approved policy")
        if args.production and args.full:
            p.error("Use either --production (separately approved) or --full (bounded), not both")
        if args.production:
            flags = ("--production", "--approval-sha", args.approval_sha)
        elif args.full:
            flags = ("--full",)
        else:
            flags = ()
        if args.kuma_synthesis:
            flags += ("--kuma-synthesis",)
        if args.reuse_advice_from:
            flags += ("--reuse-advice-from", args.reuse_advice_from)
        ssh("jed", args.release, "pair", "_jed", *common, *limits, *flags)
        ssh("kuma", args.release, "pair", "_kuma", *common, *gpu_limits)
    elif args.action == "resume":
        ssh("jed", args.release, "resume", *common)
        ssh("kuma", args.release, "pair", "_resume_kuma", *common, *gpu_limits)
    else:
        extra = ("--destination", args.destination) if args.action == "collect" else ()
        ssh("jed", args.release, args.action, *common, *extra)
        if args.action == "status":
            ssh("kuma", args.release, "pair", "_gpu_status", *common)


if __name__ == "__main__":
    main()
