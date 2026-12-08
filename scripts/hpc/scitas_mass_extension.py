"""Use the operator-approved supplemental quota without reopening historical ledgers."""

import argparse
import json
import os
import sys
import time
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

from scripts import zenodo_mass_inventory as inventory
from scripts import zenodo_scitas as c
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_advisory_queue as advisor
from scripts.hpc import scitas_mass_candidates as mass
from scripts.hpc import scitas_record_intake as records
from scripts.hpc import scitas_supply as supply
from scripts.hpc.scitas_kuma_repair import repair_request
from scripts.hpc.scitas_zenodo_recovery import pinned_file, recover_csv_members
from scripts.zenodo_autoproduction import _CampaignLock

SHARDS = 12
MAX_REQUESTS = 360
MAX_BYTES = 120_000_000
MAX_GPU_REQUESTS = 7
GPU_NAME = "mass-candidate-1000-01-extension-kuma"
# Previously screened atmospheric physics, astronomy and climate-vocabulary deposits.
ARCHIVE_RECORDS = {15256813, 21539999, 18246268}


def root():
    return c.run_path(mass.NAME) / "extension-01"


def previous_run():
    return c.ROOT.parent / "intake-13-mass" / c.run_path(mass.NAME).relative_to(c.ROOT)


def fingerprint():
    files = (
        Path(__file__),
        Path(mass.__file__),
        Path(inventory.__file__),
        Path(repair_request.__code__.co_filename),
    )
    return factory.recipe_key([c.code_signature(), [c.sha(p.read_bytes()) for p in files]])


def prepare_gpu(run):
    marker = run / "gpu-preparation.json"
    if marker.is_file():
        return c.read(marker)
    config = c.create_campaign(
        SimpleNamespace(
            profile="scitas", hours=8 / 60, workers=2, target=1000, ids=[], experimental=False
        ),
        "pilot",
    )
    deployment = config["deployment"]
    deployment.pop("model_synthesis", None)
    deployment.update(intake_directory=None, intake_wait_seconds=0)
    state = Path(deployment["state"])
    scope = deployment["full_scope"]
    approved = set(scope["notebook_sha256"])
    if len(approved) != 26:
        raise ValueError("Missing the 26 previously approved Kuma source fingerprints")
    previous = set()
    for release in c.ROOT.parent.glob("intake-*"):
        location = release / c.RUNS.relative_to(c.ROOT)
        for path in location.glob("*/advice/inference-budget.json"):
            previous.update(
                rid.removesuffix(".synthesis")
                for rid in c.read(path)["reservations"]
                if rid.endswith(".synthesis")
            )
    _, eligible = c.inventory(state, c.load_rights(state, deployment.get("rights", [])))
    requests = []
    dispositions = {}
    gpu = c.RUNS / GPU_NAME
    for nid, (source, assets) in sorted(eligible.items()):
        digest = source["sha256"]
        if digest not in approved or digest in previous or nid == 21:
            continue
        try:
            request = repair_request(state, source, assets, [], run / "kuma-context-cache")
        except (ValueError, KeyError, TypeError, OSError) as exc:
            dispositions[nid] = type(exc).__name__
            continue
        if not request:
            dispositions[nid] = "NO_GROUNDED_NUMERIC_CONTEXT"
            continue
        requests.append((nid, digest, request))
        if len(requests) == MAX_GPU_REQUESTS:
            break
    result = {
        "approved_scope": len(approved),
        "excluded_historical": len(approved & previous),
        "prepared": len(requests),
        "dispositions": dispositions,
        "campaign": GPU_NAME,
    }
    if requests:
        config["ids"] = [nid for nid, _, _ in requests]
        config["prevalidated_ids"] = sorted(
            {
                row["task_id"]
                for folder in ("stage-g-release", "stage-g-crc")
                for row in c.read(
                    mass.ORIGINAL
                    / "experiments/runs/team-delivery-intake12"
                    / folder
                    / "index.json"
                )
            }
        )
        config["paired_advisor"] = {
            "directory": str(gpu / "advice"),
            "notebook_sha256": [digest for _, digest, _ in requests],
            "local_synthesis": True,
            "max_requests": len(requests),
            "max_minutes": 8,
            "gpu_minutes": 8,
            "stage_h": "QUEUE_ONLY",
            "scope_reference": "operator 2026-12-08 supplemental envelope",
        }
        for _, _, request in requests:
            advisor.publish(gpu / "advice", request)
        c.atomic_json(gpu / "config.json", config)
    c.atomic_json(marker, result)
    return result


def recover_record(record_id, run, budget):
    state = run / "state"
    raw = budget.fetch(f"https://zenodo.org/api/records/{record_id}", 1_000_000)
    metadata = json.loads(raw)
    grant = records.grant(metadata, record_id)
    digest = c.sha(raw)
    factory.save_blob(state / "licenses" / digest, raw)
    files = sorted(metadata["files"], key=lambda entry: entry["key"])
    direct = {
        entry["key"]: entry
        for entry in files
        if entry["key"].endswith((".csv", ".tsv", ".json")) and entry["size"] <= 8_000_000
    }
    sources, claims, archive_members, examined = [], [], [], []
    for ordinal, entry in enumerate(files):
        if not entry["key"].endswith(".ipynb") or entry["size"] > 8_000_000:
            continue
        notebook, note = pinned_file(entry, record_id, budget)
        source = records.source_record(record_id, ordinal, note, notebook, grant, digest, state)
        sources.append(source["id"])
        paths = {records.local_ref(ref, source["path"]) for ref in source["analysis"]["data_paths"]}
        for path in sorted(paths - {None}):
            name = PurePosixPath(path).name
            if name not in direct:
                continue
            data, info = pinned_file(direct[name], record_id, budget)
            claims.append(records.data_claim(source, path, info, data, grant, digest, state))
        for entry in files:
            name = entry["key"]
            if not name.endswith(".zip") or name in examined or entry["size"] > 2_200_000:
                continue
            # A checksum-pinned archive may support review. Admit members only on exact paths.
            data, info = pinned_file(entry, record_id, budget)
            examined.append(name)
            try:
                directory = run / "archive-members" / info["sha256"]
                members = recover_csv_members(data, directory)
            except ValueError:
                continue
            archive_members.extend(members)
            for member in members:
                path = records.local_ref(member["member"], source["path"])
                if path in paths:
                    blob = (directory / member["sha256"]).read_bytes()
                    claims.append(
                        records.data_claim(
                            source, path, info, blob, grant, digest, state, member=member
                        )
                    )
    return {
        "record_id": record_id,
        "notebook_ids": sources,
        "claims": claims,
        "archive_members_recovered": len(archive_members),
        "status": "ADMITTED" if claims else "DATA_DEPENDENCY_REVIEW",
    }


def acquire(run):
    with _CampaignLock(run / "acquire"):
        if (run / "intake.json").is_file():
            return c.read(run / "intake.json")
        gpu = prepare_gpu(run)
        deadline = float(os.environ.get("SLURM_JOB_END_TIME") or time.time() + 480) - 30
        budget = supply.DownloadBudget(
            run / "network",
            deadline,
            byte_limit=MAX_BYTES,
            request_limit=MAX_REQUESTS,
            settle_completed=True,
        )
        output = []
        for record_id in sorted(ARCHIVE_RECORDS):
            path = run / "deposits" / f"{record_id}.json"
            if path.is_file():
                entry = c.read(path)
            else:
                try:
                    entry = recover_record(record_id, run, budget)
                except (OSError, ValueError, KeyError, StopIteration, TypeError) as exc:
                    entry = {
                        "record_id": record_id,
                        "status": "REVIEW_REQUIRED",
                        "reason": str(exc)[:180],
                    }
                c.atomic_json(path, entry)
            output.append(entry)
        claims = [claim for entry in output for claim in entry.get("claims", [])]
        c.atomic_json(run / "state/production-rights.json", claims)
        data = {
            "slurm_job_id": os.environ["SLURM_JOB_ID"],
            "deposits": output,
            "authorized_asset_receipts": len(claims),
            "budget": budget.summary(),
            "gpu": gpu,
        }
        c.atomic_json(run / "intake.json", data)
        return data


def validate(run, index):
    parent = previous_run()
    prior = mass.SUPPLY
    local_ids = set(c.read(run / "plan.json")["local_source_ids"])
    seen = {}
    for state in (parent / "state", prior / "acquired", prior / "state", run / "state"):
        for source in factory.load_sources(state):
            notice = source.get("code_license", {})
            if source["state"] != "SOURCE_ACQUIRED" or notice.get("status") != "NOTICE_ACQUIRED":
                continue
            if source["id"] in local_ids:
                continue
            seen.setdefault(source["sha256"], (state, source))
    marker = run / f"shard-{index}" / "static-candidates.json"
    if not marker.is_file():
        results = []
        for position, (digest, (state, source)) in enumerate(sorted(seen.items())):
            if position % SHARDS != index:
                continue
            try:
                raw = (state / "notebooks" / f"{digest}.ipynb").read_bytes()
                if c.sha(raw) != digest:
                    raise ValueError("Notebook checksum changed")
                results.append(
                    {
                        "notebook_id": source["id"],
                        "source_sha256": digest,
                        "code_rights": source["code_license"],
                        "source_url": source.get("source_url"),
                        "drafts": inventory.grounded_drafts(raw, digest),
                        "data_authorization": "CHECK_SEPARATE_ASSET_RECEIPTS",
                    }
                )
            except (OSError, ValueError, TypeError, KeyError, SyntaxError) as exc:
                results.append(
                    {
                        "notebook_id": source["id"],
                        "source_sha256": digest,
                        "reason": type(exc).__name__,
                        "drafts": [],
                    }
                )
        c.atomic_json(marker, results)
    return mass.validate(run, {}, index, shards=SHARDS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "status", "_intake", "_validate"))
    args = parser.parse_args()
    run = root()
    os.umask(0o077)
    if args.action == "status":
        output = mass.status(run)
        output["gpu_preparation"] = c.read_optional(run / "gpu-preparation.json", {})
    elif args.action == "start":
        if not c.on_jed():
            parser.error("Submit the production extension from Jed")
        with _CampaignLock(run / "plan"):
            plan = run / "plan.json"
            if not plan.is_file():
                earlier = c.read(previous_run() / "plan.json")
                c.atomic_json(
                    plan,
                    {
                        "fingerprint": fingerprint(),
                        "max_requests": MAX_REQUESTS,
                        "max_response_bytes": MAX_BYTES,
                        "storage_cap_bytes": 512_000_000,
                        "local_source_ids": earlier["local_source_ids"],
                        "stage_h": "QUEUE_ONLY",
                    },
                )
        command = (sys.executable, "-m", "scripts.hpc.scitas_mass_extension")
        job = mass.submit(run, "intake", [], 1, worker_command=command)
        array = mass.submit(
            run,
            "validate",
            [f"--array=0-{SHARDS - 1}%2", f"--dependency=afterok:{job}"],
            2,
            worker_command=command,
        )
        output = {"acquisition_job": job, "validation_array": array}
    else:
        if not c.on_jed() or not os.environ.get("SLURM_JOB_ID"):
            parser.error("Workers require the Jed allocation")
        if c.read(run / "plan.json")["fingerprint"] != fingerprint():
            raise ValueError("Extension source changed since submission")
        output = (
            acquire(run)
            if args.action == "_intake"
            else validate(run, int(os.environ["SLURM_ARRAY_TASK_ID"]))
        )
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
