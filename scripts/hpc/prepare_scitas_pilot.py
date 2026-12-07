"""Stage the explicit three-source SCITAS pilot without historical proof artifacts."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from scripts import zenodo_scitas as campaign
from scripts import zenodo_workflow as workflow
from scripts.zenodo_promote_verified import accepted
from scripts.zenodo_task_factory import atomic_json, read

CODE = {
    *campaign.PIPELINE_FILES,
    "scripts/hpc/prepare_scitas_pilot.py",
    "scripts/hpc/jed_pilot_bootstrap.sh",
    "scripts/hpc/kuma_pilot_bootstrap.sh",
    "scripts/hpc/kuma_pilot_artifacts.py",
    "scripts/hpc/kuma_inference_worker.py",
    "scripts/hpc/kuma_pilot_repair.py",
    "scripts/hpc/verify_kuma_advice.py",
    "scripts/hpc/submit_kuma.sh",
    "scripts/zenodo_autoproduction.py",
    "scripts/zenodo_auto_verify.py",
    "scripts/zenodo_production.py",
    "scripts/zenodo_factory_final.py",
    "scripts/zenodo_factory_repair.py",
    "scripts/zenodo_factory_analysis.py",
    "scripts/zenodo_factory_synthesis.py",
    "scripts/zenodo_factory_adapters.py",
    "scripts/zenodo_static_campaign.py",
    "scripts/zenodo_promote_verified.py",
    "experiments/zenodo_d3_batch/oracles.py",
    "experiments/track_b_recovery_estimate/retrieve.py",
    "experiments/track_b_recovery_estimate/repair_checks.py",
    "experiments/track_b_recovery_estimate/replay.py",
    "experiments/track_b_recovery_estimate/protocol.json",
    "reports/zenodo-reproducible-notebooks.json",
}


def stage(output):
    root = campaign.ROOT
    out = campaign.private_path(output)
    if not out.is_relative_to(root / ".local"):
        raise ValueError("Use a new private staging directory below .local")
    out.mkdir(mode=0o700, exist_ok=False)
    source_cache = campaign.DEFAULT_STATE
    state = out / source_cache.relative_to(root)
    extra = [
        root / "experiments/runs/mass_production_05/rights.json",
        root / "experiments/runs/automated_mass_production_v2/rights_v2.json",
    ]
    _, eligible = campaign.inventory(source_cache, campaign.load_rights(source_cache, extra))
    paths = set(CODE)
    # Only Python library source is needed from src. No generated task payloads.
    paths.update(str(p.relative_to(root)) for p in (root / "src").rglob("*.py"))
    scoped_rights, prompts, expected = [], [], {}
    for nid in campaign.PILOT_IDS:
        source, records = eligible[nid]
        nb_path = source_cache / "notebooks" / f"{source['sha256']}.ipynb"
        plans = workflow.discover(nb_path.read_bytes(), allow_display=True)
        if len(plans) != 1:
            raise ValueError(f"Expected one reviewed compiled output for notebook {nid}")
        plan = plans[0]
        expected[str(nid)] = {
            "sha256": source["sha256"],
            "anchor": plan["anchor"],
            "cells": plan["cells"],
        }
        try:
            prompts.append(
                workflow.advice_request(nb_path.read_bytes(), 1, "select_source_closure")
            )
        except ValueError:
            # Long notebooks remain eligible for CPU validation.
            pass
        paths.update(
            str(path.relative_to(root))
            for path in (
                source_cache / "sources" / f"{nid}.json",
                source_cache / "licenses" / source["code_license"]["sha256"],
                nb_path,
            )
        )
        matched, _ = workflow.bind_assets(source_cache, source, workflow.assets(plan), records)
        for path, asset in matched.items():
            original = next(
                row
                for row in records
                if row["asset"]["sha256"] == asset["sha256"]
                and row["asset"]["filename"] == asset["filename"]
            )
            paths.add(str((source_cache / "inputs" / asset["sha256"]).relative_to(root)))
            scoped_rights.append(
                {
                    "notebook_id": nid,
                    "path": path,
                    "asset": original["asset"],
                    "rights_scope": original["receipt"]["scope"],
                }
            )

    for rel in sorted(paths):
        src, dest = root / rel, out / rel
        if src.is_symlink() or not src.is_file():
            raise ValueError(f"Missing or unsafe pilot source {rel}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    rights = out / "experiments/zenodo_d3_factory/phase2-rights.json"
    atomic_json(rights, scoped_rights)
    catalog = [row for row in read(source_cache / "queue.json") if row["id"] in campaign.PILOT_IDS]
    atomic_json(state / "queue.json", catalog)
    atomic_json(out / "pilot-prompts.json", prompts)
    atomic_json(out / "pilot-closure-controls.json", expected)
    ledger = read(campaign.DEFAULT_LEDGER)
    fields = {
        "task_id",
        "status",
        "dataset_hashes",
        "oracle_fingerprint",
        "semantic_fingerprint",
    }
    snapshot = {
        "tasks": [
            {key: row[key] for key in sorted(fields) if key in row}
            for row in ledger["tasks"]
            if row["status"] == "FINAL_ACCEPTED"
        ]
    }
    if accepted(snapshot) != accepted(ledger) or len(accepted(snapshot)) != 114:
        raise ValueError("Historic approval baseline differs from the expected 114 IDs")
    atomic_json(out / "reports/final-acceptance.json", snapshot)
    files = campaign.manifest(out, [p for p in out.rglob("*") if p.is_file()])
    total = sum(meta["bytes"] for meta in files.values())
    if total > 10_000_000:
        raise ValueError("Pilot staging payload exceeds the 10 MB scope")
    atomic_json(out / "transfer-manifest.json", files)
    campaign.verify_manifest(out, files)
    return {
        "path": str(out),
        "files": len(files),
        "bytes": total,
        "notebooks": campaign.PILOT_IDS,
        "inputs": len(scoped_rights),
        "gpu_prompts": len(prompts),
    }


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("output", type=Path)
    print(stage(args.parse_args().output))


if __name__ == "__main__":
    main()
