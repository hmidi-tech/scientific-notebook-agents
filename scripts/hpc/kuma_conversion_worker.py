"""Continuous, batched open-weight inference worker for the conversion queue.

The model is loaded once per allocation. The worker repeatedly drains
``<run>/requests/*.json`` (fed from the coordinator while it runs), generates
greedy completions in padded batches and writes one reply per request to
``<run>/replies``. A completed request is never regenerated. It stops at the
time limit or after ``--idle-minutes`` with an empty queue. External inference
credentials make it refuse to start.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from scripts.hpc import kuma_inference_worker as kuma

MODEL = Path(
    "/home/hmidi/scientific-factory/.runtime/kuma-pilot-aedcc2d/"
    "aedcc2d42b622764e023cf882b6652e646b95671"
)


def atomic(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value), encoding="utf-8")
    os.replace(tmp, path)


def pending(run):
    done = {p.name for p in (run / "replies").glob("*.json")}
    return sorted(p for p in (run / "requests").glob("*.json") if p.name not in done)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--minutes", type=float, default=55)
    parser.add_argument("--idle-minutes", type=float, default=8)
    parser.add_argument("--batch", type=int, default=12)
    args = parser.parse_args()
    kuma._refuse_external_credentials()
    import torch  # noqa: PLC0415

    deadline = time.monotonic() + args.minutes * 60
    (args.run / "replies").mkdir(exist_ok=True)
    started = time.monotonic()
    tokenizer, weights = kuma.load_local_model(str(MODEL))
    tokenizer.padding_side = "left"
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    stats = {
        "job_id": os.environ.get("SLURM_JOB_ID"),
        "model_revision": MODEL.name,
        "model_load_seconds": round(time.monotonic() - started, 1),
        "batches": 0,
        "replies": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "errors": 0,
    }
    idle_since = time.monotonic()
    while time.monotonic() < deadline - 120:
        queue = pending(args.run)
        if not queue:
            if time.monotonic() - idle_since > args.idle_minutes * 60:
                break
            time.sleep(15)
            continue
        idle_since = time.monotonic()
        chunk = queue[: args.batch]
        requests = [json.loads(p.read_text(encoding="utf-8")) for p in chunk]
        prompts = [
            tokenizer.apply_chat_template(r["messages"], tokenize=False, add_generation_prompt=True)
            for r in requests
        ]
        inputs = tokenizer(prompts, return_tensors="pt", padding=True).to("cuda")
        if inputs["input_ids"].shape[1] > 6000:
            # Serve the longest request alone (or reject only it) instead of failing the batch.
            lengths = [len(tokenizer(p)["input_ids"]) for p in prompts]
            longest = max(range(len(chunk)), key=lengths.__getitem__)
            if lengths[longest] > 7000:
                atomic(
                    args.run / "replies" / chunk[longest].name,
                    {"request": requests[longest], "text": "", "error": "CONTEXT_TOO_LONG"},
                )
                continue
            chunk, requests, prompts = [chunk[longest]], [requests[longest]], [prompts[longest]]
            inputs = tokenizer(prompts, return_tensors="pt", padding=True).to("cuda")
        budget = max(r.get("max_new_tokens", 1200) for r in requests)
        t0 = time.monotonic()
        try:
            with torch.no_grad():
                out = weights.generate(
                    **inputs,
                    max_new_tokens=budget,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                )
        except torch.cuda.OutOfMemoryError:
            torch.cuda.empty_cache()
            args.batch = max(1, args.batch // 2)
            stats["errors"] += 1
            continue
        width = inputs["input_ids"].shape[1]
        for i, (path, request) in enumerate(zip(chunk, requests, strict=True)):
            ids = out[i][width:]
            text = tokenizer.decode(ids, skip_special_tokens=True)
            produced = int((ids != tokenizer.pad_token_id).sum())
            atomic(
                args.run / "replies" / path.name,
                {
                    "request": request,
                    "text": text,
                    "job_id": stats["job_id"],
                    "model_revision": MODEL.name,
                    "completion_tokens": produced,
                    "batch_seconds": round(time.monotonic() - t0, 2),
                },
            )
            stats["completion_tokens"] += produced
        stats["prompt_tokens"] += int(inputs["attention_mask"].sum())
        stats["batches"] += 1
        stats["replies"] += len(chunk)
        stats["elapsed_seconds"] = round(time.monotonic() - started, 1)
        atomic(args.run / "worker-status.json", stats)
        print(json.dumps(stats), flush=True)
    stats["status"] = "DRAINED_OR_TIME_LIMIT"
    atomic(args.run / "worker-status.json", stats)


if __name__ == "__main__":
    main()
