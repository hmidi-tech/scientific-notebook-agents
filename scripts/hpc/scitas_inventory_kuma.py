"""Prepare local synthesis on the newly rights-verified inventory."""

from __future__ import annotations

import argparse
import json
import os
import re
from types import SimpleNamespace

from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_advisory_queue as advisor
from scripts.hpc import scitas_stage_h as stage_h
from scripts.hpc.scitas_factory import run_path
from scripts.hpc.scitas_pair import PRESERVED_CANDIDATES
from scripts.zenodo_autoproduction import _CampaignLock

if __package__:
    from scripts.hpc.scitas_kuma_repair import repair_request
else:
    from scitas_kuma_repair import repair_request

MAX_REQUESTS = 24


def prepare(inventory, run):
    if os.environ.get("SLURM_CLUSTER_NAME") != "jed" or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Prepare licensed local synthesis inside a Jed allocation")
    with _CampaignLock(inventory / "worker"), _CampaignLock(run / "configure"):
        marker = run / "preparation.json"
        if (run / "config.json").exists():
            return factory.read(marker)
        plan = factory.read(inventory / "plan.json")
        if not plan.get("existing_inventory") or plan["code_sha256"] != c.code_signature():
            raise ValueError("Inventory is not the checksum-pinned active production run")
        state = inventory / "state"
        _, sources = c.inventory(state, c.load_rights(state, []))
        prevalidated = dict(plan["prior_stage_g"])
        operations = {}
        for path in inventory.glob("wave-*/stage-g/report.json"):
            for row in factory.read(path)["tasks"]:
                if stage_h.queueable(row, set()):
                    prevalidated[row["task_id"]] = row["dedup_signature"]
                    operations.setdefault(row["notebook_id"], []).append(row.get("operations", {}))
        requests = {}
        ids = []
        for nid, (source, assets) in sorted(
            sources.items(), key=lambda entry: (bool(operations.get(entry[0])), entry[0])
        ):
            if source["sha256"] in requests:
                continue
            try:
                request = repair_request(
                    state, source, assets, operations.get(nid, []), run / "context-cache"
                )
            except (ValueError, TypeError, KeyError, OSError):
                continue
            if request:
                requests[source["sha256"]] = request
                ids.append(nid)
            if len(requests) == MAX_REQUESTS:
                break
        result = {
            "status": "READY" if requests else "NO_GROUNDED_NUMERIC_CONTEXT",
            "eligible_sources": len(sources),
            "requests": len(requests),
            "maximum_requests": MAX_REQUESTS,
            "notebook_ids": ids,
            "prior_stage_g_preserved": len(prevalidated),
        }
        factory.atomic_json(marker, result)
        if not requests:
            return result
        config = c.create_campaign(
            SimpleNamespace(
                profile="scitas", hours=1, workers=4, target=1000, ids=ids, experimental=False
            ),
            "pilot",
        )
        config["mode"] = "run"
        config["deployment"].update(
            state=str(state), memory="8G", intake_directory=None, intake_wait_seconds=0
        )
        config["deployment"].pop("model_synthesis", None)
        config["prevalidated_ids"] = sorted(set(prevalidated) | set(PRESERVED_CANDIDATES))
        config["prevalidated_signatures"] = prevalidated
        config["paired_advisor"] = {
            "directory": str(run / "advice"),
            "notebook_sha256": sorted(requests),
            "local_synthesis": True,
            "max_requests": len(requests),
            "max_minutes": 60,
            "gpu_minutes": 35,
            "stage_h": "QUEUE_ONLY",
        }
        for request in requests.values():
            advisor.publish(run / "advice", request)
        factory.atomic_json(run / "config.json", config)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", default="inventory-1000-01")
    parser.add_argument("--campaign", default="inventory-kuma-01")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", args.campaign):
        parser.error("Choose a valid campaign name")
    os.umask(0o077)
    print(json.dumps(prepare(run_path(args.inventory), c.RUNS / args.campaign), indent=2))


if __name__ == "__main__":
    main()
