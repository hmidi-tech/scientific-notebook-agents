"""Extend a hash-pinned diversified baseline with a reviewed batch."""

import argparse
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

from experiments.zenodo_task_handoff import continuation_wave2 as wave
from scripts import audit_diversified_continuation as previous
from scripts.build_zenodo_task_handoff import ROOT, encoded, sha
from scripts.extend_diversified_union import check_universe

BASE = ROOT / "deliverables/diversified-continuation-20261210"
BASE_SHA = "8b564b4763593112cf6109b055f5b4bdbdf815e2221326024a8cdc357ec039d6"
WAVE3_BASE = ROOT / "deliverables/diversified-continuation-wave2-20261210"
WAVE3_SHA = "9f23fc5148ae721f65cddf5a64f2893b7ec747fb485a0d2e9ba70506498d8aca"
WAVE4_BASE = ROOT / "deliverables/diversified-continuation-wave3-20261210"
WAVE4_SHA = "98c24a3fa8023fb52b04ca206e9cb6cdb787eb879447c9b7234a52d80a6b6bf4"


def run(output, workers, batch=2):
    baseline_dir, expected_sha, expected_count = BASE, BASE_SHA, 704
    modules = (wave,)
    archived = None
    if batch == 3:
        from experiments.zenodo_task_handoff import continuation_wave3, continuation_wave3_graph
        from experiments.zenodo_task_handoff import continuation_wave3_import as archived

        baseline_dir, expected_sha, expected_count = WAVE3_BASE, WAVE3_SHA, 710
        modules = (continuation_wave3, continuation_wave3_graph)
    elif batch == 4:
        from experiments.zenodo_task_handoff import continuation_wave4, continuation_wave4_graph
        from experiments.zenodo_task_handoff import continuation_wave4_mechanics as archived

        baseline_dir, expected_sha, expected_count = WAVE4_BASE, WAVE4_SHA, 725
        modules = (continuation_wave4, continuation_wave4_graph)
    original = json.loads((baseline_dir / "verification-report.json").read_bytes())
    base_path = baseline_dir / original["archive"]["union_zip"]
    checksum = sha(base_path.read_bytes())
    if checksum != expected_sha or checksum != original["archive"]["union_sha256"]:
        raise ValueError("The official baseline bytes differ from its receipt")
    for module in modules:
        previous.DIVERSITY.update(module.DIVERSITY)
    if archived is not None:
        previous.DIVERSITY.update(archived.DIVERSITY)
    with ZipFile(base_path) as base, ZipFile(previous.NOTEBOOKS) as notebooks:
        _, verified = check_universe(base, original)
        baseline = [row for row, _ in verified]
        if len(baseline) != expected_count:
            raise ValueError(f"Expected the official {expected_count}-task baseline")
        prepared, exclusions = previous.prepare(base, notebooks, baseline, modules=modules)
        checked = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fresh = pool.map(previous.validate, prepared)
            if archived is not None:
                cached, rejected_archived = archived.load()
                checked.extend(cached)
                exclusions.extend(rejected_archived)
            for candidate, (accepted, rejected) in zip(prepared, fresh, strict=True):
                print(
                    candidate[0]["task_id"],
                    "CHECKED" if accepted else rejected["status"],
                    flush=True,
                )
                if accepted:
                    checked.append(accepted)
                else:
                    exclusions.append(rejected)
        additions, caps = previous.select(baseline, checked, exclusions)
        rows = [row for row, _ in additions]
        total = len(baseline) + len(rows)
        report = {
            "created_at_utc": datetime.now(UTC).isoformat(),
            "baseline_task_count": len(baseline),
            "baseline_archive_sha256": checksum,
            "baseline_method_shapes_compared": len(
                {r["diversity_signature_sha256"] for r in baseline}
            ),
            "target_total": 1000,
            "new_validated_tasks": len(rows),
            "published_data_additions": sum(row["evidence_type"] == "REAL" for row in rows),
            "synthetic_additions": sum(row["evidence_type"] == "SYNTHETIC" for row in rows),
            "total_after_union": total,
            "remaining_to_target": max(0, 1000 - total),
            "validation": {
                "local_parallel_docker_workers": workers,
                "upstream_d3_gym": "NOT_RUN",
                "independent_model_solver": "NOT_RUN",
                "untrusted_notebook_execution": "NOT_RUN",
            },
            "caps": caps,
            "source_availability": [
                {
                    "source": "deliverables/zenodo-notebooks-complete-with-sampledata.zip",
                    "status": "UNAVAILABLE",
                },
                {"source": ".local/diverse-sources-{0,100,200,300}", "status": "UNAVAILABLE"},
                {
                    "source": "Sibling conversion-curator.tar.gz",
                    "status": "EXCLUDED",
                    "reference_receipts": 46,
                    "execution_backend": "apptainer",
                    "docker_validation": "NOT_RUN",
                },
            ],
            "candidate_exclusions": exclusions,
            "new_tasks": rows,
            "tasks": [*baseline, *rows],
        }
        with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
            staged = Path(scratch) / "delivery"
            staged.mkdir()
            union = previous.deliver(
                base,
                additions,
                report,
                staged / f"{total}-task-diversified-union.zip",
                include_base=True,
            )
            delta = previous.deliver(
                base,
                additions,
                {**report, "tasks": rows},
                staged / f"{len(rows)}-new-validated-tasks.zip",
                include_base=False,
            )
            report["archive"] = {
                "union_zip": union["name"],
                "union_sha256": union["sha256"],
                "delta_zip": delta["name"],
                "delta_sha256": delta["sha256"],
            }
            (staged / "verification-report.json").write_bytes(encoded(report))
            staged.rename(output)
    print(f"{len(rows)} added; {total} total; {report['remaining_to_target']} remaining.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--batch", type=int, choices=(2, 3, 4), default=2)
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if ROOT not in output.parents or output.exists() or not 1 <= args.workers <= 8:
        parser.error("Use a new project output directory and one to eight workers")
    os.umask(0o077)
    run(output, args.workers, args.batch)


if __name__ == "__main__":
    main()
