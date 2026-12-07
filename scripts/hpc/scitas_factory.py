"""Run a bounded, resumable SCITAS intake and scientific validation campaign."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError

from scripts import zenodo_scitas as stage_g
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_discovery as discovery
from scripts.hpc import scitas_record_intake as record_intake
from scripts.hpc import scitas_stage_h as stage_h
from scripts.hpc import scitas_supply as supply
from scripts.hpc.scitas_pair import BASE, PRESERVED_CANDIDATES
from scripts.zenodo_autoproduction import _CampaignLock

run_path = stage_g.run_path

WAVES = 6
NOTEBOOKS_PER_WAVE = 5
RIGHTS_PATHS_PER_WAVE = 20
WALL_MINUTES = 9
WORKERS = 2
PRIOR_STAGE_G = (("intake-08", "synthesis-replay-02"), ("intake-09", "synthesis-swissai-01"))
EXCLUDED_CATALOG_IDS = {21, 6959, 19676}
INVENTORY_WAVES = 8
INVENTORY_NOTEBOOKS_PER_WAVE = 7
INVENTORY_RIGHTS_PER_WAVE = 32
INVENTORY_BUDGET = 165_000_000


def existing_inventory():
    prior = BASE / "releases/intake-10" / stage_g.RUNS.relative_to(stage_g.ROOT)
    return prior / "factory/supply-1000-01"


def prior_stage_g(inventory=False):
    tasks, reports = {}, []
    campaigns = list(PRIOR_STAGE_G)
    if inventory:
        campaigns.append(("intake-09", "kuma-scientific-repair-01"))
    for release, campaign in campaigns:
        path = BASE / "releases" / release / stage_g.RUNS.relative_to(stage_g.ROOT)
        path = path / campaign / "report.json"
        raw = path.read_bytes()
        report = json.loads(raw)
        if report.get("status") != "SUPPLY_EXHAUSTED" or not report.get("slurm_job_id"):
            raise ValueError("Historical Stage G report is not a completed scientific run")
        for task in report["tasks"]:
            if (
                stage_h.queueable(task, set())
                and task["task_id"] not in PRESERVED_CANDIDATES
                and task.get("stage_g", {}).get("controls") == 8
            ):
                tasks.setdefault(task["task_id"], task["dedup_signature"])
        reports.append({"path": str(path), "sha256": stage_g.sha(raw)})
    return tasks, reports


def gather_sources(roots):
    for root in roots:
        for source in factory.load_sources(root):
            if source["state"] == "SOURCE_ACQUIRED":
                yield source, root


def existing_deposits():
    root = existing_inventory()
    records = {
        row["record_id"]: row
        for path in root.glob("wave-*/zenodo.json")
        for row in factory.read(path)
    }
    ready = []
    for record_id, record in records.items():
        files = record["files"]
        direct_tables = any(
            item["key"].lower().endswith((".csv", ".tsv")) and item["size"] <= 2_000_000
            for item in files
        )
        notebooks = any(
            item["key"].lower().endswith(".ipynb") and item["size"] <= 2_000_000 for item in files
        )
        if (
            direct_tables
            and notebooks
            and record["declared_record_license"] in record_intake.LICENSES
        ):
            ready.append(record_id)
    return {
        "screened": len(records),
        "selected": [record_intake.SENSOR_RECORD]
        + [record_id for record_id in sorted(ready) if record_id != record_intake.SENSOR_RECORD],
    }


def create_plan(output, inventory=False):
    deployment = factory.read(stage_g.RUNS / "deployment-scitas.json")
    if deployment["code_sha256"] != stage_g.code_signature():
        raise ValueError("Deployment checksum changed")
    baseline = stage_g.accepted(factory.read(stage_g.DEFAULT_LEDGER))
    evidence, reports = prior_stage_g(inventory)
    intake = BASE / "intake"
    caches = [intake / "acquired-state", intake / "discovery-01" / "acquired"]
    if inventory:
        caches.append(existing_inventory() / "acquired")
    existing = list(gather_sources(caches))
    excluded = set(deployment["full_scope"]["notebook_ids"]) | EXCLUDED_CATALOG_IDS
    previously_checked = set()
    for key in ("file-rights-01", "file-rights-02"):
        recorded = stage_g.read_optional(intake / key / "rights-scope.json", [])
        previously_checked.update(tuple(row) for row in recorded)
    rights_queue = {}
    for source, root in sorted(
        existing,
        key=lambda pair: (
            not pair[0].get("analysis", {}).get("subtasks"),
            pair[0]["id"],
        ),
    ):
        if source["id"] in excluded:
            continue
        for path in supply.references(source):
            key = (source["repository_key"], source["commit"], path)
            # The new resolver adds exact REUSE annotations to earlier sidecar checks.
            if (
                key in previously_checked
                and not inventory
                and not source["analysis"].get("subtasks")
            ):
                continue
            rights_queue.setdefault(key, [str(root), source["id"], source["sha256"], path])
    raw_catalog = factory.CATALOG.read_bytes()
    known_sources = {source["id"] for source, _ in existing}
    catalog = json.loads(raw_catalog)["notebooks"]
    waves = INVENTORY_WAVES if inventory else WAVES
    sources_per_wave = INVENTORY_NOTEBOOKS_PER_WAVE if inventory else NOTEBOOKS_PER_WAVE
    rights_per_wave = INVENTORY_RIGHTS_PER_WAVE if inventory else RIGHTS_PATHS_PER_WAVE
    previous_paths = {
        factory.source_key(source["repo"], source["commit"], source["path"])
        for source, _ in existing
        if source.get("repo") and source.get("commit")
    }
    notebooks = [
        row
        for row in discovery.catalog_selection(
            catalog,
            known_sources | excluded,
            len(catalog),
        )
        if factory.source_key(row["repo"], row["commit"], row["path"]) not in previous_paths
    ][: waves * sources_per_wave]
    result = {
        "catalog_sha256": stage_g.sha(raw_catalog),
        "code_sha256": deployment["code_sha256"],
        "accepted_ids": sorted(baseline),
        "prior_stage_g": evidence,
        "prior_reports": reports,
        "wave_count": waves,
        "wall_minutes": 18 if inventory else WALL_MINUTES,
        "workers": 4 if inventory else WORKERS,
        "notebooks": notebooks,
        "existing_inventory": inventory,
        "catalog_screened": len(catalog),
        "sources_per_wave": sources_per_wave,
        "rights_per_wave": rights_per_wave,
        "acquired_source_records_available": len(existing),
        "zenodo_inventory": existing_deposits() if inventory else {},
        "body_byte_limit": INVENTORY_BUDGET if inventory else supply.MAX_BODY_BYTES,
        "rights_queue": list(rights_queue.values()),
        "stage_h": "QUEUE_ONLY",
        "external_inference": "NOT_AUTHORIZED_FOR_THIS_CAMPAIGN",
        "target": 1000,
    }
    factory.atomic_json(output / "plan.json", result)
    return result


def submit(output, plan):
    """Reconcile the Slurm array before submitting and retain ambiguous ownership."""
    name = "sna-factory-" + stage_g.sha(str(output).encode())[:12]
    receipt = output / "submission.json"
    with _CampaignLock(output / "submit"):
        st = stage_g.read_optional(receipt, {})
        active = set(stage_g.slurm("squeue", "-h", "--name", name, "-o", "%F").split())
        if any(not job.isdigit() for job in active) or len(active) > 1:
            raise ValueError("Could not establish unique Slurm array ownership")
        if active:
            job = active.pop()
            if st.get("job_id", job) != job:
                raise ValueError("Active job differs from the recorded array")
            factory.atomic_json(receipt, {"job_id": job, "status": "ADOPTED_ACTIVE"})
            return job
        if job := st.get("job_id"):
            return job
        if since := st.get("pending"):
            rows = stage_g.slurm(
                "sacct", "-X", "-nP", "--name", name, "-S", since, "-o", "JobIDRaw"
            ).splitlines()
            jobs = {row.strip().split("_", 1)[0] for row in rows if row.strip()}
            if len(jobs) != 1 or not all(job.isdigit() for job in jobs):
                raise ValueError("Prior factory submission remains unresolved in Slurm accounting")
            job = jobs.pop()
            factory.atomic_json(receipt, {"job_id": job, "status": "ADOPTED_FROM_SACCT"})
            return job
        wrapped = shlex.join(
            [
                "env",
                f"PRODUCTION_PYTHON={sys.executable}",
                "./production.sh",
                "factory",
                "_wave",
                "--campaign",
                output.name,
            ]
        )
        factory.atomic_json(receipt, {"pending": time.strftime("%Y-%m-%dT%H:%M:%S")})
        try:
            reply = stage_g.slurm(
                "sbatch",
                "--parsable",
                "--export=NIL",
                "--requeue",
                f"--account={stage_g.SCITAS_ACCOUNT}",
                "--partition=academic",
                f"--array=0-{plan['wave_count'] - 1}%1",
                f"--time={plan['wall_minutes']}",
                f"--cpus-per-task={plan['workers']}",
                "--mem=8G" if plan.get("existing_inventory") else "--mem=4G",
                f"--job-name={name}",
                f"--chdir={stage_g.ROOT}",
                f"--output={output}/slurm-%A_%a.log",
                f"--wrap={wrapped}",
            )
        except subprocess.CalledProcessError:
            factory.atomic_json(receipt, {"status": "SUBMISSION_REJECTED"})
            raise
        job = reply.split(";", 1)[0]
        if not job.isdigit():
            raise ValueError("Unrecognized Slurm array ID; preserve the submission checkpoint")
        factory.atomic_json(receipt, {"job_id": job, "status": "SUBMITTED"})
        return job


def record_metadata(wave, index, download, prior):
    found = set(prior)
    output = []
    for query in discovery.QUERIES:
        try:
            url, raw = discovery.search_zenodo(query, page=index + 2, fetcher=download.fetch)
            for hit in json.loads(raw)["hits"]["hits"]:
                row = discovery.metadata_record(hit)
                if row and row["record_id"] not in found:
                    found.add(row["record_id"])
                    output.append({**row, "query_url": url, "response_sha256": stage_g.sha(raw)})
        except (ValueError, KeyError, TypeError, OSError) as exc:
            factory.atomic_json(
                wave / f"zenodo-error-{factory.recipe_key(query)[:10]}.json",
                {"query": query, "status": "FETCH_FAILED", "reason": type(exc).__name__},
            )
    factory.atomic_json(wave / "zenodo.json", output)


def process_rights(source, cache, path, run, state, download, *, repository_grants=False):
    identity = [source["id"], source["sha256"], source["repository_key"], source["commit"], path]
    receipt = run / "rights" / f"{factory.recipe_key(identity)}.json"
    if receipt.exists():
        return factory.read(receipt)
    row = {"notebook_id": source["id"], "notebook_sha256": source["sha256"], "path": path}
    try:
        claim = supply.admit(
            source, cache, path, state, download, repository_grants=repository_grants
        )
        row.update(status="ADMITTED", claim=claim)
    except HTTPError as exc:
        row.update(status="PENDING_RIGHTS", reason=f"HTTP_{exc.code}")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, StopIteration) as exc:
        row.update(status="PENDING_RIGHTS", reason=str(exc)[:160])
    factory.atomic_json(receipt, row)
    return row


def collect_intake(output, state):
    inbox = output / "approved-intake"
    inbox.mkdir(exist_ok=True)
    for path in sorted(inbox.glob("*.approved.json")):
        if path.is_symlink() or path.stat().st_size > 1_000_000:
            continue
        pin = stage_g.sha(path.read_bytes())
        receipt = output / "omar" / f"{pin}.json"
        if receipt.exists():
            continue
        try:
            report, claims = supply.approved_bundle(path, state)
            record = {"status": "IMPORTED", "report": report, "claims": claims}
        except (ValueError, OSError, KeyError, TypeError) as exc:
            record = {
                "status": "REVIEW_REQUIRED",
                "manifest": path.name,
                "reason": type(exc).__name__,
            }
        factory.atomic_json(receipt, record)


def validate_new(output, wave, state, plan, deadline):
    claims = [
        row["claim"]
        for p in (output / "rights").glob("*.json")
        if (row := factory.read(p))["status"] == "ADMITTED"
    ]
    for receipt in (output / "omar").glob("*.json"):
        claims.extend(factory.read(receipt).get("claims", []))
    for receipt in (output / "deposits").glob("*.json"):
        claims.extend(factory.read(receipt).get("claims", []))
    claims_path = state / "production-rights.json"
    factory.atomic_json(claims_path, claims)
    _, eligible = stage_g.inventory(state, stage_g.load_rights(state, []))
    earlier = [
        factory.read(path)
        for path in output.glob("wave-*/stage-g/report.json")
        if path.parent != wave / "stage-g"
    ]
    seen = dict(plan["prior_stage_g"])
    for report in earlier:
        seen.update(
            {
                row["task_id"]: row["dedup_signature"]
                for row in report["tasks"]
                if stage_h.queueable(row, set())
            }
        )
    prior_keys = {
        key
        for path in output.glob("wave-*/validated-inputs.json")
        if path.parent != wave
        for key in factory.read(path)
    }
    stage_run = wave / "stage-g"
    keys = {
        stage_g.recipe_key(
            [source["sha256"], sorted(stage_g.recipe_key(r["asset"]) for r in rights)]
        ): nid
        for nid, (source, rights) in eligible.items()
    }
    selected = sorted({nid for key, nid in keys.items() if key not in prior_keys})
    if not selected or deadline - time.time() < 80:
        return {"status": "NOT_RUN", "eligible": len(eligible), "deferred": len(selected)}
    config_path = stage_run / "config.json"
    if config_path.exists():
        config = factory.read(config_path)
    else:
        config = stage_g.create_campaign(
            SimpleNamespace(
                profile="scitas",
                hours=(deadline - time.time() - 15) / 3600,
                workers=plan["workers"],
                target=plan["target"],
                ids=selected,
                experimental=False,
            ),
            "pilot",
        )
        config["mode"] = "run"
        config["deployment"].update(state=str(state), intake_directory=None, intake_wait_seconds=0)
        config["deployment"].pop("model_synthesis", None)
        config.update(
            prevalidated_ids=sorted(set(seen) | set(PRESERVED_CANDIDATES)),
            prevalidated_signatures=seen,
            enable_source_templates=True,
            enable_record_workflows=plan.get("existing_inventory", False),
        )
        factory.atomic_json(config_path, config)
    result = stage_g.coordinate(stage_run, config)
    if result["status"] in {"SUPPLY_EXHAUSTED", "TARGET_REACHED"}:
        factory.atomic_json(
            wave / "validated-inputs.json",
            [key for key, nid in keys.items() if nid in config["ids"]],
        )
    if result["stages"]["stage_h_queued"]:
        stage_h.prepare(stage_run, wave / "stage-h")
    return {"status": result["status"], "stages": result["stages"], "eligible": len(eligible)}


def run_wave(output, index):
    if os.environ.get("SLURM_CLUSTER_NAME") != "jed" or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Run factory waves inside the allocated Jed array")
    with _CampaignLock(output / "worker"):
        plan = factory.read(output / "plan.json")
        if not 0 <= index < plan["wave_count"] or plan["code_sha256"] != stage_g.code_signature():
            raise ValueError("Array index or deployment differs from the frozen plan")
        wave = output / f"wave-{index:02d}"
        marker = wave / "finish.json"
        if marker.exists():
            return factory.read(marker)
        if (output / "stop.json").exists():
            return {"status": "STOPPED"}
        state = output / "state"
        acquired = output / "acquired"
        allocation_ends = float(os.environ.get("SLURM_JOB_END_TIME", 0))
        deadline = (allocation_ends or time.time() + plan["wall_minutes"] * 60) - 25
        expand = plan.get("existing_inventory", False)
        download = supply.DownloadBudget(
            output / "network",
            deadline - 105,
            byte_limit=plan.get("body_byte_limit", supply.MAX_BODY_BYTES),
            settle_completed=expand,
        )
        metadata = BASE / "intake/discovery-01/zenodo-discovery.json"
        previous = {row["record_id"] for row in stage_g.read_optional(metadata, [])}
        for path in output.glob("wave-*/zenodo.json"):
            if path.parent != wave:
                previous.update(row["record_id"] for row in factory.read(path))
        if not expand and not (wave / "zenodo.json").exists():
            record_metadata(wave, index, download, previous)
        selected_deposits = plan.get("zenodo_inventory", {}).get("selected", [])
        for record_id in selected_deposits[index :: plan["wave_count"]]:
            pin = output / "deposits" / f"{record_id}.json"
            if pin.is_file():
                continue
            recovered = (
                existing_inventory() / "zenodo-recovery" / str(record_id)
                if record_id == record_intake.SENSOR_RECORD
                else None
            )
            try:
                result = record_intake.acquire(record_id, state, download, recovered)
            except (ValueError, OSError, KeyError, TypeError, StopIteration) as exc:
                result = {"status": "PENDING_REVIEW", "reason": str(exc)[:160], "claims": []}
            factory.atomic_json(pin, {"record_id": record_id, **result})
        outcomes = []
        limit = plan.get("sources_per_wave", NOTEBOOKS_PER_WAVE)
        start = index * limit
        for row in plan["notebooks"][start : start + limit]:
            source, _ = factory.acquire_one(row, acquired, fetcher=download.fetch)
            outcomes.append({"notebook_id": source["id"], "status": source["state"]})
            if source["state"] == "SOURCE_ACQUIRED":
                for path in sorted(set(supply.references(source)))[:4]:
                    process_rights(
                        source, acquired, path, output, state, download, repository_grants=expand
                    )
        limit = plan.get("rights_per_wave", RIGHTS_PATHS_PER_WAVE)
        start = index * limit
        for root, nid, digest, path in plan["rights_queue"][start : start + limit]:
            root = Path(root)
            source = factory.read(root / "sources" / f"{nid}.json")
            if source["sha256"] != digest:
                raise ValueError("Previously acquired notebook differs from the planned scope")
            process_rights(source, root, path, output, state, download, repository_grants=expand)
        collect_intake(output, state)
        validation = validate_new(output, wave, state, plan, deadline)
        result = {
            "status": "WAVE_RECORDED",
            "slurm_job_id": os.environ["SLURM_JOB_ID"],
            "wave": index,
            "acquisition": outcomes,
            "validation": validation,
        }
        factory.atomic_json(marker, result)
        factory.atomic_json(output / "dashboard.json", dashboard(output))
        return result


def dashboard(output):
    plan = factory.read(output / "plan.json")
    reports = [factory.read(path) for path in sorted(output.glob("wave-*/finish.json"))]
    accepted = stage_g.accepted(factory.read(stage_g.DEFAULT_LEDGER))
    if not set(plan["accepted_ids"]) <= accepted:
        raise ValueError("Historical acceptance IDs missing")
    evidence = dict(plan["prior_stage_g"])
    for path in output.glob("wave-*/stage-g/report.json"):
        evidence.update(
            {
                task["task_id"]: task["dedup_signature"]
                for task in factory.read(path)["tasks"]
                if stage_h.queueable(task, set())
            }
        )
    return {
        "campaign": output.name,
        "submission": stage_g.read_optional(output / "submission.json", {}),
        "final_accepted": len(accepted),
        "new_final_accepted": len(accepted - set(plan["accepted_ids"])),
        "target": plan["target"],
        "stage_h": "QUEUE_ONLY",
        "unique_stage_g_candidates": len({factory.recipe_key(row) for row in evidence.values()}),
        "independent_solves": "NOT_RUN",
        "waves_recorded": len(reports),
        "waves_planned": plan["wave_count"],
        "catalog_metadata_screened": plan.get("catalog_screened"),
        "cached_source_records_available": plan.get("acquired_source_records_available"),
        "zenodo_records_screened": plan.get("zenodo_inventory", {}).get("screened"),
        "zenodo_intake": supply.outcome_summary(
            [factory.read(path) for path in (output / "deposits").glob("*.json")]
        ),
        "sources_admitted_for_extraction": len(
            {
                row["notebook_id"]
                for row in stage_g.read_optional(output / "state/production-rights.json", [])
            }
        ),
        "catalog_acquisition": supply.outcome_summary(
            [row for item in reports for row in item["acquisition"]]
        ),
        "rights_outcomes": supply.outcome_summary(
            [factory.read(p) for p in (output / "rights").glob("*.json")]
        ),
        "new_zenodo_record_ids": len(
            {
                row["record_id"]
                for path in output.glob("wave-*/zenodo.json")
                for row in factory.read(path)
            }
        ),
        "download_budget": supply.DownloadBudget(
            output / "network",
            0,
            byte_limit=plan.get("body_byte_limit", supply.MAX_BODY_BYTES),
            settle_completed=plan.get("existing_inventory", False),
        ).summary(),
        "external_inference": "NOT_RUN",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "status", "_wave"))
    parser.add_argument("--campaign", default="supply-1000-01")
    parser.add_argument("--existing-inventory", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    output = run_path(args.campaign)
    if args.action == "status":
        result = dashboard(output)
        if (job := result["submission"].get("job_id")) and stage_g.on_jed():
            result["slurm"] = stage_g.slurm(
                "sacct", "-X", "-nP", "-j", job, "-o", "JobID,State,Elapsed,ExitCode"
            ).splitlines()
    elif args.action == "_wave":
        result = run_wave(output, int(os.environ["SLURM_ARRAY_TASK_ID"]))
    else:
        if not stage_g.on_jed():
            raise ValueError("Submit the bounded factory allocation from Jed")
        with _CampaignLock(output / "configure"):
            path = output / "plan.json"
            plan = (
                factory.read(path)
                if path.exists()
                else create_plan(output, inventory=args.existing_inventory)
            )
            if plan.get("existing_inventory", False) != args.existing_inventory:
                raise ValueError("Acquisition mode differs from the frozen campaign")
        result = {"slurm_job_id": submit(output, plan), "campaign": output.name}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
