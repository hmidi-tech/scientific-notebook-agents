"""Run one bounded Jed allocation over the existing scientific factory and input queue."""

import argparse
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_candidate_pool as retention
from scripts import zenodo_scitas as c
from scripts.hpc import executor
from scripts.hpc import scitas_catalog_continuation as catalog
from scripts.hpc import scitas_mass_candidates as mass
from scripts.hpc.scitas_pair import PRESERVED_CANDIDATES
from scripts.zenodo_autoproduction import _CampaignLock

NAME = "llm-science-05-stream"
CPUS = 8
DELIVERY = Path("/home/hmidi/scientific-factory/team-delivery")


def locations():
    old = c.RUNS / "factory/llm-science-04/scientific-review/reconciled-review.json"
    return c.run_path(NAME), old


def input_caches(config):
    original, prior, _ = catalog.locations()
    deployment = config["deployment"]
    scoped = Path(deployment["state"])
    return dict.fromkeys([scoped, *catalog.archives(original, prior), mass.SUPPLY / "state"])


def rank_sources(checkpoint):
    score = {}
    for item in c.read(checkpoint)["review"]:
        if item["status"] == "AUTHORIZED_INPUTS_MATCH_WORKFLOW_REVIEW":
            nid = item["notebook_id"]
            score[nid] = score.get(nid, 0) + (
                3 if item["scientific_relation"] == "OBSERVED_OPERATION" else 1
            )
    return score


def archived_task_ids():
    previous = DELIVERY / "20261208-llm-science-04/curator/stage-g-index.json"
    result = set(PRESERVED_CANDIDATES)
    result.update(item["task_id"] for item in c.read(previous))
    baseline = c.ROOT.parent / "intake-12/experiments/runs/team-delivery-intake12"
    for name in ("stage-g-release", "stage-g-crc"):
        result.update(item["task_id"] for item in c.read(baseline / name / "index.json"))
    return result


def inspect_supply(root, config):
    merged = {}
    deployment = config["deployment"]
    for cache in input_caches(config):
        _, ready = c.inventory(
            cache,
            c.load_rights(
                cache, deployment.get("rights", []) if cache == Path(deployment["state"]) else []
            ),
        )
        for nid, (source, receipts) in ready.items():
            if nid in config["source_priority"]:
                merged.setdefault(nid, (cache, source, receipts))
    recovered = root / "acquisition/state"
    _, new = c.inventory(recovered, c.load_rights(recovered, []))
    for nid, (source, receipts) in new.items():
        merged[nid] = (recovered, source, receipts)
    return merged


def run_item(cache, path, key, source, receipts, runtime, config, existing):
    return c.worker(cache, path, key, source, receipts, runtime, config, existing, ([], False))


def stream(root, checkpoint):
    run = root / "conversion"
    run.mkdir(parents=True, exist_ok=True)
    with _CampaignLock(run / "coordinator"):
        config = c.create_campaign(
            SimpleNamespace(
                profile="scitas", hours=1, workers=CPUS, target=1000, ids=[], experimental=False
            ),
            "pilot",
        )
        config["source_priority"] = rank_sources(checkpoint)
        config["deployment"].pop("model_synthesis", None)
        config.update(
            enable_source_templates=True, enable_record_workflows=True, max_candidates_per_source=12
        )
        c.atomic_json(run / "config.json", config)
        runtime = executor.assessed_apptainer(run, config["deployment"]["apptainer"])
        c.atomic_json(run / "isolation-probe.json", runtime.probe)
        existing = {
            row["task_id"] for row in c.read(c.DEFAULT_LEDGER)["tasks"]
        } | archived_task_ids()
        db_path = run / "checkpoint.json"
        db = c.read_optional(db_path, {"imports": {}, "attempts": {}})
        pending = {}
        deadline = float(os.environ.get("SLURM_JOB_END_TIME") or time.time() + 3600) - 90
        c.atomic_json(
            run / "worker-boundary.json",
            {"stage_h": "QUEUE_ONLY", "job_id": os.environ["SLURM_JOB_ID"]},
        )
        with ProcessPoolExecutor(max_workers=CPUS) as pool:
            while time.time() < deadline:
                supply = inspect_supply(root, config)
                active = {item[0] for item in pending.values()}
                ranked = sorted(
                    supply.items(),
                    key=lambda item: (-config["source_priority"].get(item[0], 1), item[0]),
                )
                queue = []
                for _, (cache, source, receipts) in ranked:
                    key = c.source_key(source, receipts, config)
                    if key in db["imports"] or key in active or key in db["attempts"]:
                        continue
                    queue.append((key, cache, source, receipts))
                for key, cache, source, receipts in queue[: max(0, CPUS - len(pending))]:
                    path = run / "workers" / key / "attempt-1"
                    db["attempts"][key] = {"notebook_id": source["id"], "path": str(path)}
                    if (path / "result.json").exists():
                        c.import_result(db, key, path / "result.json", run / "candidate-pool")
                        continue
                    future = pool.submit(
                        run_item,
                        cache,
                        path,
                        key,
                        source,
                        receipts,
                        runtime,
                        config,
                        existing.copy(),
                    )
                    pending[future] = (key, path, source)
                c.atomic_json(db_path, db)
                acquisition_done = (root / "acquisition/summary.json").exists()
                if not pending and not queue and acquisition_done:
                    break
                if not pending:
                    time.sleep(2)
                    continue
                done, _ = wait(pending, timeout=2, return_when=FIRST_COMPLETED)
                for future in done:
                    key, path, source = pending.pop(future)
                    try:
                        future.result()
                        c.import_result(db, key, path / "result.json", run / "candidate-pool")
                        existing.update(
                            row["task_id"]
                            for row in db["imports"][key]["result"]["candidates"]
                            if row["evaluator"] == "PASS"
                        )
                    except (
                        OSError,
                        ValueError,
                        TypeError,
                        ArithmeticError,
                        KeyError,
                        RuntimeError,
                    ) as exc:
                        retention.ingest_worker(run / "candidate-pool", path)
                        c.report_failure(run, key, source, type(exc).__name__)
                        c.import_result(db, key, run / "workers" / key / "result.json")
                    c.atomic_json(db_path, db)
        return c.summarize(run, db, config, {}, "QUEUE_DRAINED", time.monotonic(), 0)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "_convert"))
    args = parser.parse_args()
    root, checkpoint = locations()
    if not c.on_jed():
        parser.error("Use Jed for execution")
    if args.action == "start":
        reservation = mass.submit(
            root,
            "convert",
            ["--mem=16G"],
            CPUS,
            worker_command=(sys.executable, "-m", __spec__.name),
            minutes=60,
        )
        print({"conversion_job": reservation})
    elif os.environ.get("SLURM_JOB_ID"):
        report = stream(root, checkpoint)
        print(
            {
                key: value
                for key, value in report.items()
                if key not in {"tasks", "experimental_drafts"}
            }
        )
    else:
        parser.error("A Jed Slurm allocation is required")


if __name__ == "__main__":
    main()
