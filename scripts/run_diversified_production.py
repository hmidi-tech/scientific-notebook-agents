"""Advance the diversified corpus through a queue of reviewed, isolated batches."""

import argparse
import fcntl
import importlib
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

if __package__ in (None, ""):  # Allow `python scripts/run_diversified_production.py`.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import audit_diversified_continuation as pipeline  # noqa: E402
from scripts.build_zenodo_task_handoff import ROOT, encoded, sha  # noqa: E402
from scripts.extend_diversified_union import NOTEBOOK_CAP, RECORD_CAP, check_universe  # noqa: E402
from scripts.method_overlap import assess  # noqa: E402
from scripts.package_d3_creation_handoff import dataset_file  # noqa: E402

OFFICIAL = ROOT / "deliverables/diversified-continuation-wave4-20261210"
OFFICIAL_SHA = "0e6ec453d8f89b8405f388f3c5c1e935d729f9cc8ef8b7dafdf88528870e3fdc"
OFFICIAL_COUNT = 737
MINIMUM = 1000
MODULE_PATTERN = re.compile(r"continuation_[a-z0-9_]+")
WAVE_PATTERN = re.compile(r"[a-z0-9_-]+")


def workspace_path(path):
    result = path.resolve()
    if ROOT not in result.parents:
        raise ValueError(f"Use a path inside the project: {path}")
    return result


def read_json(path):
    return json.loads(path.read_bytes())


def commit_json(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(encoded(data))
        temporary.flush()
        os.fsync(temporary.fileno())
    Path(temporary.name).replace(path)


def archive_path(report_file, report, key):
    name = report["archive"][f"{key}_zip"]
    if Path(name).name != name:
        raise ValueError("Invalid archive path in a checkpoint")
    path = report_file.parent / name
    if sha(path.read_bytes()) != report["archive"][f"{key}_sha256"]:
        raise ValueError(f"Checkpoint ZIP hash differs: {path.name}")
    return path


def task_content(row):
    members = row["task_files_sha256"]
    contents = sorted(
        digest
        for name, digest in members.items()
        if dataset_file(name)
        or name in {"task_instruction.txt", "gold_program.py", "computation.json"}
    )
    return sha(encoded(contents))


def check_caps(rows):
    counts = Counter(row["source_notebook_id"] for row in rows)
    by_hash = Counter(row["notebook_sha256"] for row in rows if row.get("notebook_sha256"))
    records = Counter(record for row in rows for record in row["zenodo_record_ids"])
    if (
        max(counts.values(), default=0) > NOTEBOOK_CAP
        or max(by_hash.values(), default=0) > NOTEBOOK_CAP
        or max(records.values(), default=0) > RECORD_CAP
    ):
        raise ValueError("A cumulative task cap was exceeded")
    return {
        "notebook": NOTEBOOK_CAP,
        "zenodo_record": RECORD_CAP,
        "by_notebook": dict(counts),
        "by_notebook_sha256": dict(by_hash),
        "by_zenodo_record": dict(records),
    }


def validate_archive(archive, report):
    members, inspected = check_universe(archive, report)
    rows = [row for row, _ in inspected]
    recorded = {row["task_id"]: row for row in report["tasks"]}
    for row in rows:
        old = recorded[row["task_id"]]
        if row["task_files_sha256"] != old["task_files_sha256"]:
            raise ValueError(f"Checkpoint member hashes differ: {row['task_id']}")
        for field in ("task_fingerprint", "diversity_signature_sha256", "notebook_sha256"):
            if row.get(field) != old.get(field):
                raise ValueError(f"Checkpoint identity differs: {row['task_id']} {field}")
    fields = ("task_fingerprint", "diversity_signature_sha256")
    if any(len({r[key] for r in rows}) != len(rows) for key in fields):
        raise ValueError("The union repeats a task fingerprint or method signature")
    check_caps(rows)
    return members, rows


def verify_checkpoint(report_path, parent_path, wave):
    report = read_json(report_path)
    parent = read_json(parent_path)
    if (
        report["wave_id"] != wave["id"]
        or report["parent_archive_sha256"] != parent["archive"]["union_sha256"]
    ):
        raise ValueError("The checkpoint is not a child of the verified parent")
    parent_zip = archive_path(parent_path, parent, "union")
    union_zip = archive_path(report_path, report, "union")
    delta_zip = archive_path(report_path, report, "delta")
    with ZipFile(union_zip) as union, ZipFile(delta_zip) as delta, ZipFile(parent_zip) as prior:
        members, rows = validate_archive(union, report)
        delta_report = json.loads(delta.read("verification-report.json"))
        delta_members, delta_rows = validate_archive(delta, delta_report)
        parent_members = {row["task_id"]: row["task_files_sha256"] for row in parent["tasks"]}
        added = {row["task_id"] for row in report["new_tasks"]}
        if (
            added != delta_members.keys()
            or added & parent_members.keys()
            or members.keys() != parent_members.keys() | added
            or len(rows) != report["total_after_union"]
            or len(delta_rows) != report["new_validated_tasks"]
        ):
            raise ValueError("The verified delta and parent do not compose the reported union")
        for task, hashes in parent_members.items():
            if members[task] != hashes.keys():
                raise ValueError(f"Parent task member inventory changed: {task}")
            for name, expected in hashes.items():
                member = f"matched_tasks/{task}/{name}"
                if sha(prior.read(member)) != expected or union.read(member) != prior.read(member):
                    raise ValueError(f"Parent task member changed: {member}")
        for task, names in delta_members.items():
            for name in names:
                member = f"matched_tasks/{task}/{name}"
                if union.read(member) != delta.read(member):
                    raise ValueError(f"Delta member differs in the union: {member}")
        if check_caps(rows) != report["caps"]:
            raise ValueError("The cumulative cap receipt differs from the observed union")
    return report


def resolved_records(baseline, candidates):
    by_asset = defaultdict(set)
    for row in baseline:
        for digest in row["benchmark_data_sha256"]:
            by_asset[digest].update(row["zenodo_record_ids"])
    for row, files in candidates:
        known = set(row.get("zenodo_record_ids", []))
        inferred = set()
        for name, blob in files.items():
            if dataset_file(name):
                matches = by_asset[sha(blob)]
                if len(matches) == 1:
                    inferred.update(matches)
        row["zenodo_record_ids"] = sorted(known | inferred, key=int)
        row["zenodo_record_evidence"] = {
            "exact_input_digest_matches": sorted(inferred, key=int),
            "declared_records": sorted(known, key=int),
        }


def audited_batches(wave):
    outputs = []
    for key in ("modules", "importers"):
        loaded = []
        for name in wave.get(key, []):
            if not isinstance(name, str) or not MODULE_PATTERN.fullmatch(name):
                raise ValueError(f"Invalid reviewed curator module name: {name}")
            module = importlib.import_module("experiments.zenodo_task_handoff." + name)
            source = workspace_path(Path(module.__file__))
            pipeline.DIVERSITY.update(module.DIVERSITY)
            loaded.append((module, sha(source.read_bytes())))
        outputs.append(loaded)
    if not any(outputs):
        raise ValueError(f"Wave {wave['id']} has no reviewed sources")
    return outputs


def accepted_candidates(base, baseline, modules, importers, workers):
    anchored = [m for m, _ in modules if not getattr(m, "INPUT_SOURCE", None)]
    with ZipFile(pipeline.NOTEBOOKS) as notebooks:
        fresh, exclusions = pipeline.prepare(base, notebooks, baseline, anchored)
    for module, _ in modules:
        source = getattr(module, "INPUT_SOURCE", None)
        if source == "uci_bike":
            from experiments.zenodo_task_handoff.continuation_public_inputs import prepare_uci_bike

            prepared, rejected = prepare_uci_bike(module)
            fresh.extend(prepared)
            exclusions.extend(rejected)
        elif source == "pack":
            from scripts.task_packs import candidates

            taken = [*baseline, *(item[0] for item in fresh)]
            prepared, rejected = candidates(module.PACK, taken)
            fresh.extend(item for item in prepared if item[3] in module.CASES)
            exclusions.extend(rejected)
        elif source is not None:
            raise ValueError(f"Public data adapter is unavailable: {source}")
    seen = {r["task_id"] for r in baseline}
    method_names = {r["normalized_scientific_method"].get("method") for r in baseline}
    queued = []
    for candidate in fresh:
        row = candidate[0]
        method = row["normalized_scientific_method"]["method"]
        if row["task_id"] in seen or method in method_names:
            exclusions.append(
                {**row, "status": "DUPLICATE_SCIENTIFIC_METHOD_OR_TASK", "validation": "NOT_RUN"}
            )
            continue
        status, review = assess(method, method_names)
        if status:
            exclusions.append({**row, **review, "status": status, "validation": "NOT_RUN"})
        else:
            row["semantic_overlap_review"] = review
            method_names.add(method)
            queued.append(candidate)
    checked = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = pool.map(pipeline.validate, queued)
        for module, _ in importers:
            rows, rejected = module.load()
            checked.extend(rows)
            exclusions.extend(rejected)
        for planned, (candidate, rejection) in zip(queued, pending, strict=True):
            if candidate is None:
                exclusions.append(rejection)
            else:
                checked.append(candidate)
            status = "CHECKED" if candidate else rejection["status"]
            print(planned[0]["task_id"], status, flush=True)
    resolved_records(baseline, checked)
    seen_contents = {task_content(row) for row in baseline}
    unique = []
    for row, files in checked:
        hashes = {name: sha(value) for name, value in files.items()}
        digest = task_content({"task_files_sha256": hashes})
        if digest in seen_contents:
            exclusions.append(
                {**row, "status": "DUPLICATE_TASK_CONTENT", "task_content_sha256": digest}
            )
            continue
        row["task_content_sha256"] = digest
        seen_contents.add(digest)
        unique.append((row, files))
    accepted, caps = pipeline.select(baseline, unique, exclusions)
    return accepted, caps, exclusions


def run_wave(parent_path, wave, workers, destination):
    parent = read_json(parent_path)
    modules, importers = audited_batches(wave)
    with ZipFile(archive_path(parent_path, parent, "union")) as base:
        _, baseline = validate_archive(base, parent)
        accepted, caps, exclusions = accepted_candidates(
            base, baseline, modules, importers, workers
        )
        additions = [row for row, _ in accepted]
        total = len(baseline) + len(additions)
        report = {
            "created_at_utc": datetime.now(UTC).isoformat(),
            "wave_id": wave["id"],
            "baseline_task_count": len(baseline),
            "parent_archive_sha256": parent["archive"]["union_sha256"],
            "official_baseline_sha256": OFFICIAL_SHA,
            "baseline_method_shapes_compared": len(baseline),
            "baseline_tasks_without_identified_zenodo_record": sum(
                not row["zenodo_record_ids"] for row in baseline
            ),
            "reviewed_modules_sha256": {
                module.__name__: digest for module, digest in [*modules, *importers]
            },
            "target_total": MINIMUM,
            "total_after_union": total,
            "remaining_to_target": max(0, MINIMUM - total),
            "new_validated_tasks": len(additions),
            "published_data_additions": sum(row["evidence_type"] == "REAL" for row in additions),
            "synthetic_additions": sum(row["evidence_type"] == "SYNTHETIC" for row in additions),
            "validation": {
                "local_parallel_docker_workers": workers,
                "upstream_d3_gym": "NOT_RUN",
                "independent_model_solver": "NOT_RUN",
                "untrusted_notebook_execution": "NOT_RUN",
            },
            "caps": caps,
            "candidate_exclusions": exclusions,
            "new_tasks": additions,
            "tasks": [*baseline, *additions],
        }
        with tempfile.TemporaryDirectory(prefix=".building-", dir=destination.parent) as scratch:
            staged = Path(scratch) / "deliver"
            staged.mkdir(mode=0o700)
            union = pipeline.deliver(
                base,
                accepted,
                report,
                staged / f"{total}-task-diversified-union.zip",
                include_base=True,
            )
            delta = pipeline.deliver(
                base,
                accepted,
                {**report, "tasks": additions},
                staged / f"{len(additions)}-new-validated-tasks.zip",
                include_base=False,
            )
            report["archive"] = {
                "union_zip": union["name"],
                "union_sha256": union["sha256"],
                "delta_zip": delta["name"],
                "delta_sha256": delta["sha256"],
            }
            report_path = staged / "verification-report.json"
            report_path.write_bytes(encoded(report))
            verify_checkpoint(report_path, parent_path, wave)
            staged.rename(destination)
    return report


def read_queue(queue):
    waves = read_json(queue)["waves"]
    ids = [wave.get("id") for wave in waves]
    if any(
        not isinstance(wave_id, str) or not WAVE_PATTERN.fullmatch(wave_id) for wave_id in ids
    ) or len(ids) != len(set(ids)):
        raise ValueError("Each queued wave must have a unique path-safe ID")
    return waves


def run(queue, output, workers):
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    state_path = output / "state.json"
    official_path = OFFICIAL / "verification-report.json"
    official = read_json(official_path)
    if (
        official["archive"]["union_sha256"] != OFFICIAL_SHA
        or official["total_after_union"] != OFFICIAL_COUNT
    ):
        raise ValueError("The official 737-task baseline differs from its pinned receipt")
    with (output / ".lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = (
            read_json(state_path)
            if state_path.exists()
            else {
                "official_baseline_sha256": OFFICIAL_SHA,
                "latest_report": str(official_path.relative_to(ROOT)),
                "latest_union_sha256": OFFICIAL_SHA,
                "total_after_union": OFFICIAL_COUNT,
                "completed_waves": [],
            }
        )
        if state["official_baseline_sha256"] != OFFICIAL_SHA:
            raise ValueError("The state refers to a different official baseline")
        latest = workspace_path(ROOT / state["latest_report"])
        latest_data = read_json(latest)
        if (
            latest_data["archive"]["union_sha256"] != state["latest_union_sha256"]
            or latest_data["total_after_union"] != state["total_after_union"]
        ):
            raise ValueError("The production state differs from the latest checkpoint")
        archive_path(latest, latest_data, "union")
        state["status"] = "RUNNING"
        state.pop("failure", None)
        commit_json(state_path, state)
        try:
            return drain(queue, output, workers, state, state_path)
        except BaseException as error:
            state.update(status="FAILED", failure=f"{type(error).__name__}: {error}"[:500])
            commit_json(state_path, state)
            raise


def drain(queue, output, workers, state, state_path):
    while True:
        completed = {wave["id"] for wave in state["completed_waves"]}
        wave = next((item for item in read_queue(queue) if item["id"] not in completed), None)
        if wave is None:
            state["status"] = "WAITING_FOR_REVIEWED_CANDIDATES"
            commit_json(state_path, state)
            return state
        parent_path = workspace_path(ROOT / state["latest_report"])
        parent = read_json(parent_path)
        if parent["archive"]["union_sha256"] != state["latest_union_sha256"]:
            raise ValueError("The parent checkpoint differs from the production state")
        target = output / f"{len(completed) + 1:03d}-{wave['id']}"
        report_path = target / "verification-report.json"
        if target.exists():
            report = verify_checkpoint(report_path, parent_path, wave)
        else:
            report = run_wave(parent_path, wave, workers, target)
        checkpoint = str(report_path.relative_to(ROOT))
        state["completed_waves"].append(
            {
                "id": wave["id"],
                "checkpoint_report": checkpoint,
                "additions": report["new_validated_tasks"],
            }
        )
        if report["new_validated_tasks"]:
            state.update(
                latest_report=checkpoint,
                latest_union_sha256=report["archive"]["union_sha256"],
                total_after_union=report["total_after_union"],
            )
        commit_json(state_path, state)
        print(
            f"{wave['id']}: +{report['new_validated_tasks']}, "
            f"{state['total_after_union']} verified.",
            flush=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "deliverables/diversified-production")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.workers <= 8:
        parser.error("Use one to eight isolated Docker workers")
    os.umask(0o077)
    state = run(workspace_path(args.queue), workspace_path(args.output), args.workers)
    print(f"{state['status']}: {state['total_after_union']} validated tasks.")


if __name__ == "__main__":
    main()
