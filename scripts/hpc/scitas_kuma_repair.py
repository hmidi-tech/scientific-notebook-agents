"""Prepare local-model scientific recipe repairs from verified Stage G history."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
from fractions import Fraction
from itertools import islice
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_factory_analysis as analysis
from scripts import zenodo_factory_recipes as recipes
from scripts import zenodo_factory_synthesis as synthesis
from scripts import zenodo_scitas as c
from scripts import zenodo_swissai_backend as messages
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_advisory_queue as advisor
from scripts.hpc import scitas_stage_h as stage_h
from scripts.hpc.scitas_pair import PRESERVED_CANDIDATES
from scripts.zenodo_autoproduction import _CampaignLock

MAX_REPAIRS = 12
MINUTES = 30


def numeric_columns(raw, eligible):
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    names = sorted(set(rows.fieldnames or []) & set(eligible))
    clean = {name: 0 for name in names}
    invalid = set()
    for row in islice(rows, 128):
        for name in names:
            if value := (row.get(name) or "").strip():
                try:
                    Fraction(value)
                except (ValueError, ZeroDivisionError):
                    invalid.add(name)
                else:
                    clean[name] += 1
    return [name for name in names if clean[name] >= 2 and name not in invalid]


def table_constraints(state, dataset, asset):
    blob = (state / "inputs" / asset["sha256"]).read_bytes()
    if len(blob) != asset["bytes"] or c.sha(blob) != asset["sha256"]:
        raise ValueError("Repair input differs from its approved checksum")
    projection = asset.get("projection")
    if projection:
        blob = recipes.apply_projection(blob, projection)
    elif delimiter := asset.get("delimiter"):
        blob = recipes.project_csv(
            blob,
            {
                "delimiter": delimiter,
                "skip_rows": asset.get("skip_rows", 0),
                "mapping": {name: name for name in dataset["columns"]},
            },
        )
    column_names = dataset["columns"]
    if projection:
        column_names = [
            name
            for name in column_names
            if name in projection.get("result_columns", projection["mapping"])
        ]
    return {
        "filename": dataset["filename"],
        "available_columns": column_names,
        "sampled_numeric_columns": numeric_columns(blob, column_names),
    }


def history(root):
    pending = {}
    passed = {}
    operations = {}
    paths = (
        root.parent / "intake-08/experiments/runs/scitas-production/synthesis-replay-02",
        root / "experiments/runs/scitas-production/synthesis-swissai-01",
    )
    for path in paths:
        for row in factory.read(path / "report.json")["tasks"]:
            if stage_h.queueable(row, set()):
                passed[row["task_id"]] = row["dedup_signature"]
                operations.setdefault(row["notebook_id"], []).append(row["operations"])
    checkpoint = factory.read(paths[-1] / "checkpoint.json")
    for entry in checkpoint["imports"].values():
        result = entry["result"]
        stats = result.get("model_synthesis", {})
        if stats.get("model_calls") and stats.get("rejected"):
            nid = result["notebook_id"]
            pending[nid] = max(pending.get(nid, 0), stats["rejected"])
    return pending, passed, operations


def repair_request(state, source, rights, accepted_operations, cache):
    assets = c.synthesis_assets(source, rights)
    raw = (state / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
    if c.sha(raw) != source["sha256"]:
        raise ValueError("Repair notebook checksum changed")
    observed = analysis.inspect_notebook(raw)
    backend = synthesis.ModelBackend(
        cache,
        inputs_dir=state / "inputs",
        model=advisor.SYNTHESIS_MODEL,
        restrict_projection=True,
    )
    payload, _ = backend.prepare_context(source, observed, assets)
    if not payload["dependency_slices"]:
        return None
    assets_by_name = {row["asset"]["filename"]: row["asset"] for row in assets.values()}
    typed = []
    for dataset in payload["authorized_datasets"]:
        try:
            constraints = table_constraints(state, dataset, assets_by_name[dataset["filename"]])
        except (ValueError, KeyError, TypeError, OSError, StopIteration):
            continue
        if constraints["sampled_numeric_columns"]:
            typed.append(constraints)
    if not typed:
        return None
    prompt = messages.build_messages(payload)
    prompt[0]["content"] += (
        " Repair earlier invalid scientific proposals. Use only the tables and fields below. "
        "Value columns must be listed as numeric and group columns must have a scientific "
        "role in the referenced notebook. Use at most two distinct dependency slices. "
        "Include the analysis cell and input load cell in each recipe. "
        "If no scientifically supported proposal remains, return an empty recipes array. "
        "Return a single JSON object. Avoid these already evaluated operations: "
        + json.dumps(accepted_operations, separators=(",", ":"))
        + ". Table constraints: "
        + json.dumps(typed, separators=(",", ":"))
    )
    if len(json.dumps(prompt, ensure_ascii=False).encode()) > 8_192:
        return None
    return {
        "id": f"{source['sha256']}.synthesis",
        "context_sha256": synthesis.context_digest(payload),
        "messages": prompt,
    }


def prepare(run):
    if os.environ.get("SLURM_CLUSTER_NAME") != "jed" or not os.environ.get("SLURM_JOB_ID"):
        raise ValueError("Repair preparation requires an allocated Jed job")
    with _CampaignLock(run / "configure"):
        if (run / "config.json").exists():
            return factory.read(run / "repair-preparation.json")
        deploy = factory.read(c.RUNS / "deployment-scitas.json")
        if deploy["code_sha256"] != c.code_signature():
            raise ValueError("Repair deployment code has changed")
        state = Path(deploy["state"])
        _, eligible = c.inventory(state, c.load_rights(state, deploy.get("rights", [])))
        approved = dict(
            zip(
                deploy["full_scope"]["notebook_ids"],
                deploy["full_scope"]["notebook_sha256"],
                strict=True,
            )
        )
        targets, passed, operations = history(c.ROOT)
        requests, selected = [], {}
        for nid in sorted(targets, key=lambda n: (-targets[n], n)):
            if nid == 21 or nid not in eligible:
                continue
            source, rights = eligible[nid]
            if source["sha256"] != approved.get(nid):
                continue
            try:
                request = repair_request(
                    state, source, rights, operations.get(nid, []), run / "repair-context-cache"
                )
            except (ValueError, TypeError, KeyError, OSError):
                continue
            if request:
                requests.append(request)
                selected[nid] = source["sha256"]
            if len(selected) == MAX_REPAIRS:
                break
        result = {
            "status": "READY" if requests else "NO_GROUNDED_REPAIRS",
            "notebook_ids": sorted(selected),
            "requests": len(requests),
            "maximum_requests": MAX_REPAIRS,
            "prior_stage_g_preserved": len(passed),
        }
        factory.atomic_json(run / "repair-preparation.json", result)
        if not requests:
            return result
        config = c.create_campaign(
            SimpleNamespace(
                profile="scitas",
                hours=MINUTES / 60,
                workers=2,
                target=1000,
                ids=sorted(selected),
                experimental=False,
            ),
            "pilot",
        )
        config["mode"] = "run"
        config["deployment"].pop("model_synthesis", None)
        config["deployment"].update(intake_directory=None, intake_wait_seconds=0)
        config["prevalidated_ids"] = sorted(
            set(passed)
            | set(PRESERVED_CANDIDATES)
            | {"task_zenodo_22642_workflow_efcbc75e6ead3526fb46"}
        )
        config["paired_advisor"] = {
            "directory": str(run / "advice"),
            "notebook_sha256": sorted(selected.values()),
            "manifest_sha256": deploy["full_scope"]["manifest_sha256"],
            "local_synthesis": True,
            "max_requests": len(selected),
            "max_minutes": MINUTES,
            "gpu_minutes": 20,
            "stage_h": "QUEUE_ONLY",
        }
        for request in requests:
            advisor.publish(run / "advice", request)
        factory.atomic_json(run / "config.json", config)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default="kuma-scientific-repair-01")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", args.campaign):
        parser.error("Invalid campaign name")
    os.umask(0o077)
    print(json.dumps(prepare(c.RUNS / args.campaign), indent=2))


if __name__ == "__main__":
    main()
