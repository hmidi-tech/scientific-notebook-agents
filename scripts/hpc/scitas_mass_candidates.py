"""Resume bounded intake and parallel candidate validation on Jed."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_candidate_pool as candidates
from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as factory
from scripts.hpc import executor, scitas_discovery, scitas_factory, scitas_supply
from scripts.zenodo_autoproduction import _CampaignLock

NAME = "mass-candidate-1000-01"
ORIGINAL = c.ROOT.parent / "intake-12"
OLD_RUNS = ORIGINAL / c.RUNS.relative_to(c.ROOT)
SUPPLY = OLD_RUNS / "factory/inventory-1000-01"
SHARDS = 2
WORKERS = 2
WALL_MINUTES = 8


def make_plan(run, local_ids):
    path = run / "plan.json"
    if path.is_file():
        return c.read(path)
    catalog = c.read(factory.CATALOG)["notebooks"]
    shared = c.ROOT.parent.parent / "intake"
    receipts = [
        item
        for cache in (shared / "acquired-state", SUPPLY / "acquired", SUPPLY / "state")
        for item in factory.load_sources(cache)
    ]
    local_ids = set(local_ids)
    examined = {item["id"] for item in receipts} | local_ids | scitas_factory.EXCLUDED_CATALOG_IDS
    keys = {(item.get("repository_key"), item.get("commit"), item.get("path")) for item in receipts}
    known = {
        (item["repository_key"], item["commit"], item["path"])
        for item in map(factory.normalized_row, catalog)
        if item["id"] in local_ids
    }
    queue = [
        item
        for item in scitas_discovery.catalog_selection(catalog, examined, len(catalog))
        if (item["repository_key"], item["commit"], item["path"]) not in keys | known
    ]
    policy = c.read(SUPPLY / "plan.json")
    plan = {
        "campaign": NAME,
        "catalog_sha256": c.sha(factory.CATALOG.read_bytes()),
        "catalog_entries": len(catalog),
        "local_source_ids": sorted(local_ids),
        "acquisition_priority": queue,
        "prior_budget_directory": str(SUPPLY / "network"),
        "byte_limit": policy["body_byte_limit"],
        "stage_h": "QUEUE_ONLY",
        "execution_code_sha256": c.code_signature(),
        "coordinator_sha256": c.sha(Path(__file__).read_bytes()),
    }
    c.atomic_json(path, plan)
    return plan


def acquire(run, plan):
    marker = run / "intake.json"
    if marker.is_file():
        return c.read(marker)
    state = run / "state"
    deadline = float(os.environ.get("SLURM_JOB_END_TIME") or (time.time() + WALL_MINUTES * 60)) - 20
    rights_dir = run / "rights"
    with _CampaignLock(SUPPLY / "worker"):
        budget = scitas_supply.DownloadBudget(
            Path(plan["prior_budget_directory"]),
            deadline,
            byte_limit=plan["byte_limit"],
            settle_completed=True,
        )
        before = budget.summary()
        outcomes = []
        for row in plan["acquisition_priority"]:
            count = budget.summary()
            if count["requests_reserved"] >= count["request_limit"] or time.time() >= deadline:
                break
            source, _ = factory.acquire_one(row, state, fetcher=budget.fetch)
            paths = []
            if source["state"] == "SOURCE_ACQUIRED":
                paths = sorted(set(scitas_supply.references(source)))[:1]
                for path in paths:
                    scitas_factory.process_rights(
                        source, state, path, run, state, budget, repository_grants=True
                    )
            outcomes.append(
                {
                    "notebook_id": row["id"],
                    "source_status": source["state"],
                    "code_notice": source.get("code_license", {}).get("status"),
                    "literal_data_paths_reviewed": paths,
                    "static_opportunities": len(source.get("analysis", {}).get("subtasks", [])),
                    "reason": source.get("reason"),
                }
            )
            c.atomic_json(run / "acquisition-checkpoint.json", outcomes)
        reviews = [c.read(path) for path in sorted(rights_dir.glob("*.json"))]
        claims = [row["claim"] for row in reviews if row["status"] == "ADMITTED"]
        c.atomic_json(state / "production-rights.json", claims)
        result = {
            "slurm_job_id": os.environ["SLURM_JOB_ID"],
            "outcomes": outcomes,
            "unattempted_priority_count": len(plan["acquisition_priority"]) - len(outcomes),
            "before": before,
            "after": budget.summary(),
            "rights_reviews": len(reviews),
            "rights_admissions": len(claims),
        }
        c.atomic_json(marker, result)
        return result


def validate(run, plan, index, *, shards=SHARDS):
    work = run / f"shard-{index}"
    with _CampaignLock(work / "coordinator"):
        marker = work / "report.json"
        if marker.exists() and c.read(marker)["status"] == "SUPPLY_EXHAUSTED":
            return c.read(marker)
        state = run / "state"
        supply, eligible = c.inventory(state, c.load_rights(state, []))
        selected = [
            nid for position, nid in enumerate(sorted(eligible)) if position % shards == index
        ]
        config = c.create_campaign(
            SimpleNamespace(
                profile="scitas",
                hours=WALL_MINUTES / 60,
                workers=WORKERS,
                target=1000,
                ids=selected,
                experimental=False,
            ),
            "pilot",
        )
        config["deployment"].update(state=str(state), intake_directory=None, intake_wait_seconds=0)
        config["deployment"].pop("model_synthesis", None)
        config.update(enable_source_templates=True, enable_record_workflows=True)
        prior = ORIGINAL / "experiments/runs/team-delivery-intake12"
        paths = [prior / folder / "index.json" for folder in ("stage-g-release", "stage-g-crc")]
        config["prevalidated_ids"] = sorted(
            {item["task_id"] for path in paths for item in c.read(path)}
        )
        keys = {nid: c.source_key(*eligible[nid], config) for nid in selected}
        c.atomic_json(work / "config.json", config)
        db_path = work / "checkpoint.json"
        db = c.read_optional(db_path, {"imports": {}, "attempts": {}})
        start = time.monotonic()
        if selected:
            runtime = executor.assessed_apptainer(work, config["deployment"]["apptainer"])
            c.atomic_json(work / "isolation-probe.json", runtime.probe)
            pending = {}
            with ProcessPoolExecutor(max_workers=WORKERS) as pool:
                for nid, key in keys.items():
                    if key in db["imports"]:
                        continue
                    source, rights = eligible[nid]
                    path = work / "workers" / key / "attempt-1"
                    if (path / "result.json").is_file():
                        c.import_result(db, key, path / "result.json")
                        candidates.ingest_worker(run / "candidate-pool", path)
                        continue
                    future = pool.submit(
                        c.worker,
                        state,
                        path,
                        key,
                        source,
                        rights,
                        runtime,
                        config,
                        set(config["accepted_ids"] + config["prevalidated_ids"]),
                        ([], False),
                    )
                    pending[nid] = (future, path)
                for nid, (future, path) in pending.items():
                    key = keys[nid]
                    try:
                        future.result()
                        c.import_result(db, key, path / "result.json")
                        candidates.ingest_worker(run / "candidate-pool", path)
                    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as error:
                        c.report_failure(work, key, eligible[nid][0], type(error).__name__)
                        c.import_result(db, key, work / "workers" / key / "result.json")
                    c.atomic_json(db_path, db)
        c.atomic_json(db_path, db)
        return c.summarize(work, db, config, supply, "SUPPLY_EXHAUSTED", start, 0)


def submit(
    run, role, extras, cpus, *, worker_command=("./production.sh", "mass"), minutes=WALL_MINUTES
):
    name = f"sna-mass-{role}-{c.sha(str(run).encode())[:8]}"
    path = run / f"submission-{role}.json"
    with _CampaignLock(run / f"submit-{role}"):
        receipt = c.read_optional(path, {})
        if "job_id" in receipt:
            return receipt["job_id"]
        if since := receipt.get("pending"):
            jobs = {
                row.strip().split("_", 1)[0]
                for row in c.slurm(
                    "sacct", "-X", "-nP", "--name", name, "-S", since, "-o", "JobIDRaw"
                ).splitlines()
                if row.strip()
            }
            if len(jobs) != 1 or not all(job.isdigit() for job in jobs):
                raise ValueError("Reconcile the existing Slurm submission before retrying")
            job = jobs.pop()
        else:
            c.atomic_json(path, {"pending": time.strftime("%Y-%m-%dT%H:%M:%S")})
            command = shlex.join(
                [
                    "env",
                    f"PRODUCTION_PYTHON={sys.executable}",
                    f"PYTHONPATH={c.ROOT / 'src'}",
                    "OMP_NUM_THREADS=1",
                    "OPENBLAS_NUM_THREADS=1",
                    "MKL_NUM_THREADS=1",
                    *worker_command,
                    f"_{role}",
                ]
            )
            try:
                response = c.slurm(
                    "sbatch",
                    "--parsable",
                    "--export=NIL",
                    "--account=cs-433",
                    "--partition=academic",
                    f"--time={minutes}",
                    f"--cpus-per-task={cpus}",
                    "--mem=4G",
                    f"--job-name={name}",
                    f"--chdir={c.ROOT}",
                    f"--output={run}/{role}-%j.log",
                    *extras,
                    f"--wrap={command}",
                )
                job = response.split(";", 1)[0]
            except subprocess.CalledProcessError:
                c.atomic_json(path, {"status": "SUBMISSION_REJECTED"})
                raise
            if not job.isdigit():
                raise ValueError("Unexpected Slurm reply. Preserve submission receipt.")
        c.atomic_json(path, {"job_id": job, "status": "SUBMITTED"})
        return job


def status(run):
    reports = [c.read(p) for p in sorted(run.glob("shard-*/report.json"))]
    jobs = {
        role: c.read_optional(run / f"submission-{role}.json", {}).get("job_id")
        for role in ("intake", "validate")
    }
    return {
        "campaign": NAME,
        "job_ids": jobs,
        "intake": c.read_optional(run / "intake.json", {"status": "NOT_RUN"}),
        "validation": [{"status": row["status"], "stages": row["stages"]} for row in reports],
        "candidate_pool": candidates.summary(run / "candidate-pool"),
        "final_accepted": len(c.accepted(c.read(c.DEFAULT_LEDGER))),
        "stage_h": "QUEUE_ONLY",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "status", "_intake", "_validate"))
    parser.add_argument("--local-ids", type=Path)
    args = parser.parse_args()
    run = c.run_path(NAME)
    if args.action == "status":
        result = status(run)
    elif args.action == "start":
        if not c.on_jed() or args.local_ids is None:
            parser.error("Start on Jed with the disjoint local source ID manifest")
        os.umask(0o077)
        with _CampaignLock(run / "plan"):
            plan = make_plan(run, c.read(args.local_ids))
        intake = submit(run, "intake", [], 1)
        validation = submit(
            run,
            "validate",
            [f"--array=0-{SHARDS - 1}%{SHARDS}", f"--dependency=afterok:{intake}"],
            WORKERS,
        )
        result = {
            "intake": intake,
            "validation_array": validation,
            "acquisition_priority": len(plan["acquisition_priority"]),
        }
    else:
        if not c.on_jed() or not os.environ.get("SLURM_JOB_ID"):
            parser.error("Workers require a Jed Slurm allocation")
        os.umask(0o077)
        plan = c.read(run / "plan.json")
        if plan["execution_code_sha256"] != c.code_signature() or plan[
            "coordinator_sha256"
        ] != c.sha(Path(__file__).read_bytes()):
            raise ValueError("Campaign code differs from the frozen plan")
        result = (
            acquire(run, plan)
            if args.action == "_intake"
            else validate(run, plan, int(os.environ["SLURM_ARRAY_TASK_ID"]))
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
