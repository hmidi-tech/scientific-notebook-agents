"""Reserve one compiler-guided retry within the original four-request pilot."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts import zenodo_scitas as campaign
from scripts import zenodo_workflow as workflow
from scripts.hpc.verify_kuma_advice import parse_reply
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_task_factory import atomic_json, read
from scripts.zenodo_workflow import sha


def prepare(run):
    run = campaign.private_path(run)
    budget = read(run / "inference-shard-0/budget.json")
    reserved = len(budget["reservations"])
    if budget["config"]["max_requests"] != 4 or reserved != 3:
        raise ValueError("The original four-request ceiling has no single repair slot")
    with _CampaignLock(run / "repair-reservation"):
        destination = run / "repair-prompt.json"
        if destination.exists():
            raise ValueError("The one remaining pilot request has already been reserved")
        control = read(campaign.ROOT / "pilot-closure-controls.json")["19519"]
        digest = control["sha256"]
        review = read(run / "advisory-verification.json")
        outcome = next(item for item in review["results"] if item.get("notebook_id") == 19519)
        if outcome["status"] != "REVIEW":
            raise ValueError("No compiler-rejected advice needs repair for this notebook")
        raw = (campaign.DEFAULT_STATE / "notebooks" / f"{digest}.ipynb").read_bytes()
        if sha(raw) != digest:
            raise ValueError("Notebook bytes differ from the approved request")
        _, cells = workflow.code_lines(raw)
        mask = [
            [cell, line]
            for cell, lines in cells.items()
            for line, text in enumerate(lines, 1)
            if text.rstrip() in workflow.DISPLAY_MAGICS
        ]
        trace = {key: control[key] for key in ("anchor", "cells")} | {"mask": mask}
        workflow.apply_advice(raw, trace)
        first = read(run / "manifests/kuma_0.json")
        completions = campaign.private_path(campaign.ROOT / first["completions"])
        if sha(completions.read_bytes()) != first["completions_sha256"]:
            raise ValueError("Original GPU result changed before repair")
        original = next(row for row in read(completions) if row["id"] == f"{digest}.1")
        previous = parse_reply(original["completion"])
        diagnostic = {
            "compiler_rejection": outcome["reason"],
            "previous_advice": {
                field: previous.get(field) for field in ("anchor", "cells", "mask")
            },
            "compiler_dependency_trace": trace,
        }
        request = workflow.advice_request(raw, 2, "repair_compiler_rejected_display_mask")
        request["messages"].append(
            {
                "role": "user",
                "content": (
                    "Repair your rejected closure using the deterministic compiler trace below. "
                    "Emit only the JSON object required by the system. Preserve every scientific "
                    "dependency. The trace lists the only display line that may be masked.\n"
                    + json.dumps(diagnostic)
                ),
            }
        )
        atomic_json(destination, [request])
    return {
        "round": 2,
        "notebook_id": 19519,
        "prior_gpu_reservations": reserved,
        "aggregate_request_ceiling": 4,
        "reserved_request": request["id"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(prepare(parser.parse_args().run))


if __name__ == "__main__":
    main()
