"""Validate pinned GPU advice against the static compiler before queueing it."""

from __future__ import annotations

import argparse
import re
from hashlib import sha256
from pathlib import Path

from scripts import zenodo_scitas as campaign
from scripts import zenodo_workflow as workflow
from scripts.zenodo_task_factory import atomic_json, read


def parse_reply(text):
    from scripts.zenodo_d3_batch import parse_json

    text = text.strip()
    fence = re.fullmatch(r"```(?:json)?\s*([\s\S]+?)\s*```", text)
    if fence:
        text = fence[1]
    reply = parse_json(text)
    if not isinstance(reply, dict):
        raise ValueError("Advisory completion is not a JSON object")
    return reply


def verify_run(run, shard=0, prompts=None):
    run = campaign.private_path(run)
    manifest = read(run / f"manifests/kuma_{shard}.json")
    if manifest.get("schema") != "kuma-inference-manifest-v1" or not manifest.get("worker", {}).get(
        "slurm_job_id"
    ):
        raise ValueError("An allocated GPU pilot receipt is required")
    completion_file = campaign.private_path(campaign.ROOT / manifest["completions"])
    if (
        not completion_file.is_relative_to(run)
        or sha256(completion_file.read_bytes()).hexdigest() != (manifest["completions_sha256"])
    ):
        raise ValueError("Completion file does not match the GPU receipt")
    requests = {row["id"] for row in read(prompts or campaign.ROOT / "pilot-prompts.json")}
    by_sha = {
        row["sha256"]: (nid, row)
        for nid, row in read(campaign.ROOT / "pilot-closure-controls.json").items()
    }
    outcomes = []
    for completion in read(completion_file):
        request = completion["id"]
        digest, _, round_number = request.partition(".")
        outcome = {"id": request, "status": "REVIEW"}
        try:
            if request not in requests or digest not in by_sha or round_number != str(shard + 1):
                raise ValueError("Request is outside the approved pilot")
            nid, control = by_sha[digest]
            outcome["notebook_id"] = int(nid)
            raw = (campaign.DEFAULT_STATE / "notebooks" / f"{digest}.ipynb").read_bytes()
            if sha256(raw).hexdigest() != digest:
                raise ValueError("Approved notebook checksum changed")
            reply = parse_reply(completion["completion"])
            plan = workflow.apply_advice(raw, reply)
            if list(plan["anchor"]) != control["anchor"] or plan["cells"] != control["cells"]:
                raise ValueError("Advice differs from the pinned scientific closure control")
        except (ValueError, OSError, TypeError, KeyError) as error:
            outcome["reason"] = str(error)[:180]
        else:
            path = run / "verified-advice" / f"{request}.json"
            if path.exists() and read(path) != reply:
                raise ValueError("Verified advice changed after staging")
            if not path.exists():
                atomic_json(path, reply)
            outcome["status"] = "VERIFIED_FOR_ADVISORY_INBOX"
        outcomes.append(outcome)
    result = {
        "slurm_job_id": manifest["worker"]["slurm_job_id"],
        "model_revision": manifest["revision"],
        "status": "REVIEWED_BY_COMPILER",
        "verified": sum(row["status"] == "VERIFIED_FOR_ADVISORY_INBOX" for row in outcomes),
        "completed": manifest["completed_requests"],
        "results": outcomes,
    }
    name = "advisory-verification.json" if shard == 0 else f"advisory-verification-{shard}.json"
    atomic_json(run / name, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--shard", type=int, choices=(0, 1), default=0)
    parser.add_argument("--prompts", type=Path)
    args = parser.parse_args()
    print(verify_run(args.run, args.shard, args.prompts))


if __name__ == "__main__":
    main()
