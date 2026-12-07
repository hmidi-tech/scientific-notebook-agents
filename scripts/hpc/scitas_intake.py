"""Build the checksum-reviewed scope for a private SCITAS deployment."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

from scripts import zenodo_scitas as c
from scripts.hpc.prepare_scitas_pilot import CODE
from scripts.zenodo_promote_verified import accepted
from scripts.zenodo_task_factory import atomic_json, read

CREDENTIAL = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
    rb"\b(?:sk-(?:proj-)?|hf_|ghp_|github_pat_)[a-zA-Z0-9_-]{26,}\b",
)
BASE = c.ROOT / "experiments/track_b_recovery_estimate"


def review():
    root = c.ROOT
    state = c.DEFAULT_STATE
    extra = [
        p
        for p in sorted((root / "experiments/runs").glob("*/rights*.json"))
        if isinstance(read(p), list)
    ]
    counts, eligible = c.inventory(state, c.load_rights(state, extra))
    sources, files, exclusions = [], set(), []
    for nid, (source, claims) in sorted(eligible.items()):
        nb = state / "notebooks" / f"{source['sha256']}.ipynb"
        if CREDENTIAL.search(nb.read_bytes()):
            exclusions.append({"notebook_id": nid, "reason": "SENSITIVE_CONTENT_REVIEW"})
            continue
        notice = state / "licenses" / source["code_license"]["sha256"]
        data = []
        for rec in claims:
            asset = rec["asset"]
            path = state / "inputs" / asset["sha256"]
            if CREDENTIAL.search(path.read_bytes()):
                exclusions.append(
                    {
                        "notebook_id": nid,
                        "asset_sha256": asset["sha256"],
                        "reason": "SENSITIVE_CONTENT_REVIEW",
                    }
                )
                continue
            data.append(rec)
            files.add(path)
        if not data:
            continue
        files.update((nb, notice, state / "sources" / f"{nid}.json"))
        sources.append(
            {
                "notebook_id": nid,
                "notebook_sha256": source["sha256"],
                "origin": source.get("source_url"),
                "commit": source.get("commit"),
                "code_license": source["code_license"],
                "assets": data,
                "processing": {
                    "local_curator_compilation": "REVIEWED_SOURCE_AND_DATA",
                    "remote_transfer": "APPROVAL_REQUIRED",
                    "gpu_source_only_advice": "SEPARATE_SCOPE_REQUIRED",
                    "independent_solving": "NOT_AUTHORIZED",
                    "synthetic_source": nid == 21,
                },
            }
        )
    old = root / "data/raw/zenodo-task-factory/sources"
    phase2_ids = {read(path)["id"] for path in (state / "sources").glob("*.json")}
    older = [read(path) for path in old.glob("*.json")]
    sample = read(BASE / "sample.json")["sample"]
    recovery = read(BASE / "source-receipt.json")
    return {
        "inventory": counts,
        "deployable_if_approved": len(sources),
        "rights_inputs": c.manifest(root, extra),
        "sources": sources,
        "review_exclusions": exclusions,
        "payload": c.manifest(root, files),
        "teammate_intake": {
            "sample_rows": len(sample),
            "recovery_receipts": len(recovery),
            "sample_ids_already_in_phase2": sorted({row["id"] for row in sample} & phase2_ids),
            "legacy_only_acquired_ids": sorted(
                {row["id"] for row in older if row["state"] == "SOURCE_ACQUIRED"} - phase2_ids
            ),
            "status": "RECOVERY_EVIDENCE_ONLY_NO_ADDITIONAL_TRANSFER_APPROVAL",
        },
    }


def stage(out, reviewed, expected_sha):
    out = c.private_path(out)
    if not out.is_relative_to(c.ROOT / ".local") or out.exists():
        raise ValueError("Use a new private staging directory below .local")
    approval = c.private_path(reviewed)
    if c.sha(approval.read_bytes()) != expected_sha:
        raise ValueError("Approved manifest checksum changed")
    plan = read(approval)
    c.verify_manifest(c.ROOT, plan["payload"])
    out.mkdir(mode=0o700)
    files = {
        *plan["payload"],
        *CODE,
        "scripts/hpc/scitas_intake.py",
        "scripts/hpc/scitas_pair.py",
        "scripts/hpc/scitas_advisory_queue.py",
    }
    files.update(p.relative_to(c.ROOT).as_posix() for p in (c.ROOT / "src").rglob("*.py"))
    for rel in sorted(files):
        src, dst = c.ROOT / rel, out / rel
        if src.is_symlink() or not src.is_file() or CREDENTIAL.search(src.read_bytes()):
            raise ValueError(f"Unsafe staging file {rel}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    state = out / c.DEFAULT_STATE.relative_to(c.ROOT)
    prior, explicit = [], []
    for source in plan["sources"]:
        for row in source["assets"]:
            receipt = row["receipt"]
            if receipt["type"] == "PRIOR_REVIEWED_DATA_SCOPE":
                prior.append(
                    {
                        "notebook_id": source["notebook_id"],
                        "asset": row["asset"],
                        "rights_scope": receipt["scope"],
                    }
                )
            else:
                explicit.append(row)
    atomic_json(out / "experiments/zenodo_d3_factory/phase2-rights.json", prior)
    atomic_json(state / "production-rights.json", explicit)
    ids = {source["notebook_id"] for source in plan["sources"]}
    atomic_json(
        state / "queue.json",
        [row for row in read(c.DEFAULT_STATE / "queue.json") if row["id"] in ids],
    )
    ledger = read(c.DEFAULT_LEDGER)
    fields = {"task_id", "status", "dataset_hashes", "oracle_fingerprint", "semantic_fingerprint"}
    snapshot = {
        "tasks": [
            {k: row[k] for k in sorted(fields & row.keys())}
            for row in ledger["tasks"]
            if row["status"] == "FINAL_ACCEPTED"
        ]
    }
    if len(accepted(snapshot)) != 114:
        raise ValueError("Unexpected accepted ledger baseline")
    atomic_json(out / "reports/final-acceptance.json", snapshot)
    shutil.copy2(approval, out / "source-scope.json")
    atomic_json(
        out / "transfer-manifest.json", c.manifest(out, [p for p in out.rglob("*") if p.is_file()])
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("review").add_argument("output", type=Path)
    prepare = sub.add_parser("stage")
    prepare.add_argument("output", type=Path)
    prepare.add_argument("manifest", type=Path)
    prepare.add_argument("--sha256", required=True)
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.output, args.manifest, args.sha256)
    else:
        out = c.private_path(args.output)
        if out.exists():
            raise ValueError("Use a fresh review manifest path")
        plan = review()
        atomic_json(out, plan)
        print(
            {
                **plan["inventory"],
                "deployable_if_approved": plan["deployable_if_approved"],
                "payload_bytes": sum(item["bytes"] for item in plan["payload"].values()),
                "payload_files": len(plan["payload"]),
                "sha256": c.sha(out.read_bytes()),
                "review_exclusions": len(plan["review_exclusions"]),
            }
        )


if __name__ == "__main__":
    main()
