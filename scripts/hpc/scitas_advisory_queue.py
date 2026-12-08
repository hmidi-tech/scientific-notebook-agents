"""Single-writer, budgeted Kuma advisor over the shared personal HOME."""

from __future__ import annotations

import argparse
import os
import re
import time
from pathlib import Path

from scripts import zenodo_scitas as c
from scripts.hpc import kuma_inference_worker as kuma
from scripts.hpc.scitas_intake import CREDENTIAL
from scripts.hpc.verify_kuma_advice import parse_reply
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_task_factory import atomic_json, read, recipe_key

MODEL_HOME = Path("/home/hmidi/scientific-factory/.runtime/kuma-pilot-aedcc2d")
REVISION = "aedcc2d42b622764e023cf882b6652e646b95671"
SYNTHESIS_MODEL = "Qwen/Qwen2.5-Coder-14B-Instruct"
MAX_GPU_MINUTES = 4320


def publish(folder, request):
    path = folder / "requests" / f"{request['id']}.json"
    # One CPU task owns each source. Replays preserve the first approved prompt.
    if not path.exists():
        atomic_json(path, request)
    return path


def can_accept_requests(folder):
    status = c.read_optional(folder / "gpu-status.json", {})
    return status.get("status") not in {
        "FAILED",
        "BUDGET_EXHAUSTED",
        "GPU_TIME_LIMIT",
        "REPLAY_ONLY",
    }


def outstanding(folder, policy):
    if not folder.exists() or not policy or not can_accept_requests(folder):
        return False
    return any(not (folder / p.name).is_file() for p in (folder / "requests").glob("*.json"))


def complete(folder, key, row):
    receipt = folder / "receipts" / f"{key}.json"
    reply = folder / f"{key}.json"
    if not receipt.exists():
        atomic_json(receipt, row)
    if not reply.exists():
        atomic_json(reply, row.get("reply") or {"reason": row.get("reason", row["status"])})


def synthesis_reply(text, context_sha256):
    response = parse_reply(text)
    if not isinstance(response.get("recipes"), list):
        raise ValueError("Kuma synthesis must return a recipes array")
    if len(response["recipes"]) > 3:
        raise ValueError("Kuma synthesis exceeded the per-notebook recipe bound")
    return {"context_sha256": context_sha256, "recipes": response["recipes"]}


def run_worker(run, minutes):
    config = read(run / "config.json")
    policy = config.get("paired_advisor")
    if (
        not policy
        or not os.environ.get("SLURM_JOB_ID")
        or os.environ.get("SLURM_CLUSTER_NAME") != "kuma"
    ):
        raise ValueError("Advisor requires the approved Kuma Slurm allocation")
    kuma._refuse_external_credentials()
    os.environ.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    folder = run / "advice"
    approved = set(policy["notebook_sha256"])
    limit = int(policy["max_requests"])
    if not 1 <= limit <= 256:
        raise ValueError("Invalid advisor request ceiling")
    started = time.monotonic()
    with _CampaignLock(folder / "gpu"):
        deadline_path = run / "gpu-deadline.json"
        allocation_deadline = time.time() + minutes * 60
        absolute_deadline = c.read_optional(deadline_path, {"deadline_epoch": allocation_deadline})[
            "deadline_epoch"
        ]
        if not deadline_path.exists():
            atomic_json(deadline_path, {"deadline_epoch": absolute_deadline})
        deadline = started + max(0, min(absolute_deadline, allocation_deadline) - time.time()) - 10
        budget_path = folder / "inference-budget.json"
        budget = kuma.request_budget(
            budget_path,
            {"max_requests": limit, "policy_sha256": recipe_key(policy), "model": REVISION},
        )
        for rid, row in budget["reservations"].items():
            # No duplicate inference after a process exits between reservation and completion.
            if row["status"] == "RESERVED":
                row.update(status="INTERRUPTED", reason="Reserved generation lost on interruption")
                atomic_json(budget_path, budget)
            complete(folder, rid, row)
        tokenizer = weights = None
        status = "WAITING_FOR_REQUESTS"
        model_load_seconds = None
        queue_wait_seconds = generation_seconds = 0.0
        try:
            while time.monotonic() < deadline:
                if (run / "stop.json").exists() or (run / "coordinator-finished.json").exists():
                    status = "DRAINED"
                    break
                if len(budget["reservations"]) >= limit:
                    status = "BUDGET_EXHAUSTED"
                    break
                pending = [
                    p
                    for p in sorted(
                        (folder / "requests").glob("*.json"),
                        key=lambda file: (
                            not file.stem.endswith(".synthesis"),
                            file.stem.rpartition(".")[2],
                            file.stem,
                        ),
                    )
                    if p.stem not in budget["reservations"]
                ]
                if not pending:
                    if policy.get("drain_when_empty"):
                        status = "DRAINED"
                        break
                    waiting = time.monotonic()
                    time.sleep(2)
                    queue_wait_seconds += time.monotonic() - waiting
                    continue
                if deadline - time.monotonic() < 60:
                    status = "GPU_TIME_LIMIT"
                    break
                request = read(pending[0])
                rid = request["id"]
                digest, _, round_text = rid.partition(".")
                local_synthesis = (
                    round_text == "synthesis"
                    and policy.get("local_synthesis")
                    and re.fullmatch(r"[a-f0-9]{64}", request.get("context_sha256", ""))
                )
                scientific_batch = (
                    re.fullmatch(r"science-[a-f0-9]{12}", round_text)
                    and policy.get("prepared_request_sha256", {}).get(rid) == recipe_key(request)
                    and 1 <= request.get("max_new_tokens", 0) <= 1024
                )
                if (
                    rid != pending[0].stem
                    or digest not in approved
                    or (
                        round_text not in {"1", "2", "3"}
                        and not (local_synthesis or scientific_batch)
                    )
                ):
                    raise ValueError("Advisor request outside the approved notebook or round scope")
                if weights is None:
                    model = MODEL_HOME / REVISION
                    if not (model / "sha256.json").is_file():
                        raise ValueError("Verified cached model snapshot is unavailable")
                    loading = time.monotonic()
                    try:
                        tokenizer, weights = kuma.load_local_model(str(model))
                    finally:
                        model_load_seconds = round(time.monotonic() - loading, 3)
                if (run / "stop.json").exists() or (run / "coordinator-finished.json").exists():
                    status = "DRAINED"
                    break
                kuma.reserve(budget_path, budget, rid)
                row = budget["reservations"][rid]
                row.update(job_id=os.environ["SLURM_JOB_ID"], request_sha256=recipe_key(request))
                atomic_json(budget_path, budget)
                try:
                    generating = time.monotonic()
                    try:
                        text, p_tok, c_tok = kuma.generate_once(
                            tokenizer,
                            weights,
                            request["messages"],
                            max_new_tokens=(
                                request["max_new_tokens"]
                                if scientific_batch
                                else 768
                                if local_synthesis
                                else 256
                            ),
                            timeout=60,
                        )
                    finally:
                        duration = time.monotonic() - generating
                        generation_seconds += duration
                        row["generation_seconds"] = round(duration, 3)
                    row.update(prompt_tokens=p_tok, completion_tokens=c_tok)
                    if scientific_batch and not CREDENTIAL.search(text.encode()):
                        raw_path = folder / "raw-responses" / f"{rid}.json"
                        atomic_json(raw_path, {"text": text, "request_sha256": recipe_key(request)})
                        row["raw_response_sha256"] = c.sha(raw_path.read_bytes())
                    reply = (
                        synthesis_reply(text, request["context_sha256"])
                        if local_synthesis
                        else parse_reply(text)
                    )
                    row.update(status="COMPLETED", reply=reply)
                except (ValueError, TimeoutError, RuntimeError) as exc:
                    row.update(status="REVIEW", reason=type(exc).__name__)
                atomic_json(budget_path, budget)
                complete(folder, rid, row)
                status = "RUNNING"
                atomic_json(
                    folder / "gpu-status.json",
                    {
                        "status": status,
                        "reserved": len(budget["reservations"]),
                        "job_id": os.environ["SLURM_JOB_ID"],
                    },
                )
            else:
                status = "GPU_TIME_LIMIT"
        except (OSError, RuntimeError, ValueError, KeyError):
            status = "FAILED"
            raise
        finally:
            rows = list(budget["reservations"].values())
            atomic_json(
                folder / "gpu-status.json",
                {
                    "status": status,
                    "reserved": len(rows),
                    "model_revision": REVISION,
                    "job_id": os.environ["SLURM_JOB_ID"],
                    "completed": sum(row["status"] == "COMPLETED" for row in rows),
                    "prompt_tokens": sum(row.get("prompt_tokens", 0) for row in rows),
                    "completion_tokens": sum(row.get("completion_tokens", 0) for row in rows),
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "model_load_seconds": model_load_seconds,
                    "generation_seconds": round(generation_seconds, 3),
                    "queue_wait_seconds": round(queue_wait_seconds, 3),
                },
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", type=Path)
    cli.add_argument("--minutes", type=int, required=True)
    args = cli.parse_args()
    if not 1 <= args.minutes <= MAX_GPU_MINUTES:
        cli.error("GPU window must be bounded")
    run_worker(c.private_path(args.run), args.minutes)


if __name__ == "__main__":
    main()
