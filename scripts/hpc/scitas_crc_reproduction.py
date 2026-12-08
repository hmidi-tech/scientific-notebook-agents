"""Validate three source-pinned reproducibility-audit computations on Jed."""

from __future__ import annotations

import io
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_factory_evaluator as evaluator
from scripts import zenodo_factory_final as final
from scripts import zenodo_scitas as campaign
from scripts import zenodo_task_factory as factory
from scripts.hpc import executor
from scripts.zenodo_autoproduction import _CampaignLock

NOTEBOOK_ID = 1006543497001
NOTEBOOK_SHA = "39d33ac89d2e7541323cf3304aa1b40c21990773fbb3972f0a9ae145a94ee3bc"
ASSET_SHA = "5609a771cb292ae30682f01b39e78cbe2b5196887beaf6b3c9b5527898fd0c45"
APPLICABLE = "some or all applicable (available; third party request; author request)"
ONLINE = "some or all online"
CONFIGURATIONS = (
    (
        "crc_data_applicability",
        [1, 2],
        (),
        "Q5",
        (
            "not applicable - dataless paper/review paper",
            "not specified where where they got the data/where data and code are",
            APPLICABLE,
        ),
    ),
    (
        "crc_access_channels",
        [1, 4],
        (("Q5", APPLICABLE),),
        "Q6",
        (
            ONLINE,
            "only in article (figures; tables or text)",
            "author or third party request",
        ),
    ),
    (
        "crc_online_reproducibility",
        [1, 4, 5],
        (("Q5", APPLICABLE), ("Q6", ONLINE)),
        "Q11",
        ("no", "some", "yes"),
    ),
)


def build_recipe(run, configuration, frame, asset):
    slug, cells, filters, outcome, categories = configuration
    categories = sorted(categories)
    relevant = frame.copy()
    for column, value in filters:
        relevant = relevant.loc[relevant[column].eq(value)]
    oracle = [
        {"key": [name], "values": [int(relevant[outcome].eq(name).sum())]} for name in categories
    ]
    if not any(row["values"][0] > 0 for row in oracle):
        raise ValueError("Original category counts must depend on the recovered table")
    output = f"{slug}.json"
    reference = f"""import csv
from pathlib import Path


def compute(base):
    filters = {filters!r}
    counts = dict.fromkeys({categories!r}, 0)
    with (base / {asset["filename"]!r}).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if all(row[column] == value for column, value in filters):
                label = row[{outcome!r}]
                if label in counts:
                    counts[label] += 1
    return [([label], [count]) for label, count in counts.items()]
"""
    condition = " and ".join(f"{col} equals {value!r}" for col, value in filters)
    instruction = f"Read benchmark/datasets/{asset['filename']}. "
    instruction += f"Keep only rows where {condition}. " if condition else "Use all rows. "
    instruction += (
        f"Count rows with each exact {outcome} label in {categories!r}. Include zero counts. "
        f"Write pred_results/{output} as a JSON array sorted by label. Each object has a "
        '"key" array containing the label and a "values" array containing its count.\n'
    )
    folder = run / "reviewed" / slug
    files = {
        "reference": reference.encode(),
        "instruction": instruction.encode(),
        "oracle": campaign.json.dumps(oracle, allow_nan=False).encode(),
    }
    reviewed = {}
    for name, data in files.items():
        path = folder / name
        factory.save_blob(path, data)
        reviewed[name] = {
            "path": str(path.relative_to(campaign.ROOT)),
            "sha256": campaign.sha(data),
        }
    columns = dict.fromkeys([*(column for column, _ in filters), outcome])
    return {
        **reviewed,
        "id": NOTEBOOK_ID,
        "notebook_sha256": NOTEBOOK_SHA,
        "cells": cells,
        "slug": slug,
        "output": output,
        "template": "reviewed_program",
        "function": "compute",
        "inputs": [{**asset, "projection": {"mapping": {key: key for key in columns}}}],
        "output_schema": {"key": [outcome], "values": ["count"]},
        "oracle_method": "Independent pandas equality filters and exact row counts.",
        "oracle_source": "SOURCE_DERIVED",
        "synthesis": "CURATOR_REVIEWED",
        "scientific_relation": "SOURCE_REPRODUCTION",
        "title": slug.replace("_", " "),
        "workflow": {
            "category": "Subflow",
            "family": NOTEBOOK_SHA,
            "cells": cells,
            "operations": {"filters": filters, "outcome": outcome},
        },
    }


def validate(state, run, recipe, source, runtime):
    tid = factory.recipes.task_identity(recipe)
    attempt = run / "attempts" / tid
    mirror = attempt / "state"
    campaign.mirror(state, mirror)
    result = factory.process_task(
        source,
        recipe,
        mirror,
        SimpleNamespace(
            executor=runtime, execution_seconds=20, attempts=1, retry_failed=False, cached_only=True
        ),
    )
    if result["state"] != "REFERENCE_VALIDATED":
        return {
            "task_id": tid,
            "reference": result["state"],
            "evaluator": "NOT_RUN",
            "reason": result.get("reason"),
        }
    config = factory.read(mirror / "tasks" / tid / "manifest.json")
    if reason := factory.export_consistency(config):
        return {
            "task_id": tid,
            "notebook_id": NOTEBOOK_ID,
            "reference": "REFERENCE_VALIDATED",
            "evaluator": "NOT_RUN",
            "acceptance_status": "REFERENCE_VALIDATED",
            "independent_solver": "NOT_RUN",
            "reason": reason,
        }
    package = attempt / "package"
    factory.export(
        mirror,
        SimpleNamespace(output=package, id=None, task=tid, action="export", incremental=True),
    )
    ev_dir = attempt / "evaluator"
    ev_dir.mkdir(exist_ok=True)
    stage_g = evaluator.validate_task(package, ev_dir, tid, executor=runtime)
    config, oracle, files = factory.verified_export(package, tid)
    signature = final.candidate_signature(
        config, oracle, (files / "task_instruction.txt").read_text()
    )
    passed = stage_g["passed"] and stage_g["controls"] == 8
    return {
        "task_id": tid,
        "notebook_id": NOTEBOOK_ID,
        "reference": "REFERENCE_VALIDATED",
        "evaluator": "PASS" if passed else "FAIL",
        "stage_g": stage_g,
        "expected_values": config["expected_values"],
        "dedup_signature": {
            key: signature[key]
            for key in ("dataset_hashes", "oracle_fingerprint", "semantic_fingerprint")
        },
        "acceptance_status": "EVALUATOR_VALIDATED" if passed else "REFERENCE_VALIDATED",
        "independent_solver": "NOT_RUN",
    }


def main():
    import pandas as pd

    if not campaign.on_jed() or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Scientific validation requires a Jed Slurm allocation")
    os.umask(0o077)
    inventory = campaign.RUNS / "factory/inventory-1000-01"
    state = inventory / "state"
    run = campaign.RUNS / "crc-reproduction-01"
    with _CampaignLock(run / "coordinator"):
        if (run / "report.json").exists():
            raise ValueError("This tranche already has a report")
        sources = campaign.inventory(state, campaign.load_rights(state, []))[1]
        source, rights = sources[NOTEBOOK_ID]
        if source["sha256"] != NOTEBOOK_SHA or len(rights) != 1:
            raise ValueError("The source or rights scope differs from the reviewed notebook")
        asset = rights[0]["asset"]
        if asset["sha256"] != ASSET_SHA:
            raise ValueError("The scientific input differs from the reviewed file")
        policy = campaign.read(campaign.RUNS / "deployment-scitas.json")["apptainer"]
        runtime = executor.assessed_apptainer(run, policy)
        raw = (state / "inputs" / ASSET_SHA).read_bytes()
        frame = pd.read_csv(io.BytesIO(raw), dtype=str)
        recipes = [build_recipe(run, case, frame, asset) for case in CONFIGURATIONS]
        with ThreadPoolExecutor(max_workers=3) as pool:
            tasks = list(
                pool.map(lambda spec: validate(state, run, spec, source, runtime), recipes)
            )
        factory.atomic_json(
            run / "report.json",
            {
                "status": "VALIDATED"
                if all(task["evaluator"] == "PASS" for task in tasks)
                else "VALIDATION_INCOMPLETE",
                "slurm_job_id": os.environ["SLURM_JOB_ID"],
                "pipeline_sha256": campaign.code_signature(),
                "runtime_boundary": runtime.probe,
                "adapter_sha256": campaign.sha(Path(__file__).read_bytes()),
                "notebook_sha256": NOTEBOOK_SHA,
                "data_sha256": ASSET_SHA,
                "tasks": tasks,
            },
        )


if __name__ == "__main__":
    main()
