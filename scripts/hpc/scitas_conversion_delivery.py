"""Assemble a private, versioned team delivery from Jed-validated conversion packages.

Writes ``<delivery>/conversion-curator.tar.gz`` (reference and evaluator material: curators
only), ``conversion-blinded.tar.gz`` (instructions and datasets only, D3-Gym
``matched_tasks/task_*`` layout), ``conversion-review.tar.gz`` (validation receipts),
``manifest.json`` and ``SHA256SUMS``. Only tasks with a Jed ``result.json`` are included,
deduplicated by output digest. Nothing is published.
"""

import argparse
import hashlib
import json
import os
import tarfile
from pathlib import Path


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("delivery", type=Path)
    parser.add_argument(
        "--lane",
        nargs=2,
        action="append",
        type=Path,
        required=True,
        metavar=("OUT", "INBOX"),
        help="Jed validation output and its inbox",
    )
    args = parser.parse_args()
    os.umask(0o077)
    tasks, seen = [], set()
    for out, inbox in args.lane:
        for report in sorted(out.glob("task_zenodo_*/result.json")):
            tid = report.parent.name
            gold = next(
                (inbox / tid).glob(
                    "curator/matched_tasks/*/benchmark/eval_programs/gold_results/*.json"
                )
            )
            rows = json.loads(gold.read_text())
            digest = hashlib.sha256(
                json.dumps(
                    [[r["key"], [round(v, 6) for v in r["values"]]] for r in rows], sort_keys=True
                ).encode()
            ).hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            tasks.append((tid, json.loads(report.read_text()), out, inbox))
    if not tasks:
        raise SystemExit("No Jed-validated tasks to deliver")
    args.delivery.mkdir(parents=True, exist_ok=False)
    archives = {"curator": "curator/matched_tasks", "blinded": "blinded/matched_tasks"}
    for role, sub in archives.items():
        with tarfile.open(args.delivery / f"conversion-{role}.tar.gz", "w:gz") as tar:
            for tid, _, out, _ in tasks:
                tar.add(out / tid / sub / tid, arcname=f"matched_tasks/{tid}")
    with tarfile.open(args.delivery / "conversion-review.tar.gz", "w:gz") as tar:
        for tid, _, out, inbox in tasks:
            for name in (
                "result.json",
                "controls/evaluator-controls.json",
                "dependence/reference/reference-receipt.json",
            ):
                path = out / tid / name
                if path.is_file():
                    tar.add(path, arcname=f"review/{tid}/{name}")
            tar.add(inbox / tid / "result.json", arcname=f"review/{tid}/local-result.json")
    manifest = {
        "campaign": "llm-conversion-02",
        "tasks": len(tasks),
        "task_ids": [t for t, *_ in tasks],
        "status": "JED_APPTAINER_VALIDATED",
        "final_accepted_new": 0,
        "independent_solver": "NOT_RUN",
        "stage_h": "QUEUE_ONLY",
        "slurm_jobs": sorted({r["slurm_job_id"] for _, r, *_ in tasks if r.get("slurm_job_id")}),
        "note": "Curator archive contains gold programs and evaluators; keep it out of solver "
        "environments. Blinded archive contains instructions and datasets only.",
    }
    (args.delivery / "manifest.json").write_text(json.dumps(manifest, indent=1))
    sums = [f"{sha(p)}  {p.name}" for p in sorted(args.delivery.iterdir()) if p.is_file()]
    (args.delivery / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    print(json.dumps({"delivery": str(args.delivery), "tasks": len(tasks)}))


if __name__ == "__main__":
    main()
