#!/usr/bin/env python3
"""Kuma (Slurm, L40S GPU) genuine open-weight inference worker.

This worker loads a **compatible open-weight model inside the allocated GPU
job** and serves local completions for the source-grounded "describe or adapt"
step. It is NOT a proxy that reserves a GPU merely to call Swiss AI: it refuses
to run if an external-inference credential is visible, and it loads the model
weights locally with transformers.

Model and provider identity are parameters, never hardcoded to Swiss AI:

    --provider local_transformers      (default; loads --model on the GPU)
    --model  <hub-id or local path>    (an open-weight, locally runnable model)

The worker writes an **isolated inference manifest**
(``<run>/manifests/kuma_<index>.json``) with request/token accounting and the
model/provider identity, so the central aggregator can preserve historical
inference accounting. It never modifies shared acceptance state.

Resource limits (mission "explicit resource limits"): ``--max-new-tokens``,
``--max-requests`` and ``--request-timeout`` bound the job; the Slurm script
(:mod:`scripts.hpc.submit_kuma`) sets the GPU/cpu/mem/time ceilings.

This file is import-safe without a GPU or transformers installed: the heavy
import happens only inside :func:`load_local_model`, which the dry-run path
never calls. No model was loaded and no GPU job was submitted during the
engineering session.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import socket
import time
from pathlib import Path

from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_task_factory import atomic_json, read, recipe_key

ROOT = Path(__file__).resolve().parents[2]
_FORBIDDEN_CREDENTIALS = (
    "SWISSAI_RESEARCH_API_KEY",
    "SWISSAI_BASE_URL",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
    "SSH_AUTH_SOCK",
)


def _refuse_external_credentials() -> None:
    present = [name for name in _FORBIDDEN_CREDENTIALS if os.environ.get(name)]
    if present:
        raise SystemExit(
            "Refusing to run: external-inference credentials are visible "
            f"({', '.join(present)}). Kuma must load a local open-weight model, "
            "not call an external provider; unset them in the batch environment."
        )


def load_local_model(model: str, *, dtype: str = "bfloat16"):
    """Load an open-weight model on the allocated GPU (heavy import, GPU only)."""
    import torch  # noqa: PLC0415
    from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: PLC0415

    if not torch.cuda.is_available():
        raise SystemExit("No CUDA device visible; request an L40S allocation first")
    tokenizer = AutoTokenizer.from_pretrained(
        model,
        local_files_only=True,
        trust_remote_code=False,
    )
    weights = AutoModelForCausalLM.from_pretrained(
        model,
        torch_dtype=getattr(torch, dtype),
        device_map="cuda",
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
    )
    return tokenizer, weights


def generate_once(tokenizer, weights, messages, *, max_new_tokens: int, timeout: float):
    import torch  # noqa: PLC0415

    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt, return_tensors="pt").to("cuda")
    if inputs["input_ids"].shape[1] > 4096:
        raise ValueError("Input exceeds the approved 4096-token context bound")
    started = time.monotonic()
    with torch.no_grad():
        output = weights.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
    if time.monotonic() - started > timeout:
        raise TimeoutError("generation exceeded request timeout")
    completion = tokenizer.decode(
        output[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True
    )
    prompt_len = int(inputs["input_ids"].shape[1])
    completion_len = int(output.shape[1] - inputs["input_ids"].shape[1])
    return completion, prompt_len, completion_len


def request_budget(path, config):
    if path.is_file():
        budget = read(path)
        if budget["config"] != config:
            raise ValueError("Inference budget configuration changed; keep the existing campaign")
        return budget
    budget = {"config": config, "reservations": {}}
    atomic_json(path, budget)
    return budget


def reserve(path, budget, request_id):
    reservations = budget["reservations"]
    if request_id in reservations:
        return False
    if len(reservations) >= budget["config"]["max_requests"]:
        raise ValueError("Persistent inference request budget exhausted")
    reservations[request_id] = {"status": "RESERVED", "at_epoch": time.time()}
    atomic_json(path, budget)
    return True


def run_worker(args) -> dict:
    _refuse_external_credentials()
    if args.provider != "local_transformers":
        raise SystemExit("Unsupported inference provider")
    prompts = read(args.prompts) if args.prompts else []
    if not isinstance(prompts, list) or len(prompts) > args.max_requests:
        raise ValueError("Invalid or oversized inference request manifest")
    started = time.monotonic()
    status = "DRY_RUN_NO_MODEL_LOADED"
    completions = []
    metrics = {}
    reserved = 0
    runtime_versions = None
    if not args.dry_run:
        if not prompts or not args.approval:
            raise ValueError("Real inference requires approved nonempty requests")
        if not os.environ.get("SLURM_JOB_ID"):
            raise ValueError("Kuma inference requires an allocated GPU job")
        revision = args.model_revision or ""
        model = Path(args.model).absolute()
        if (
            not re.fullmatch(r"[a-f0-9]{40}", revision)
            or model.name != revision
            or not model.is_dir()
        ):
            raise ValueError("Use a local model snapshot named by the pinned 40-hex revision")
        runtime_versions = {k: importlib.metadata.version(k) for k in ("torch", "transformers")}
        if runtime_versions != {
            "torch": args.torch_version,
            "transformers": args.transformers_version,
        }:
            raise ValueError("Kuma runtime differs from the approved version pins")
        ids = [item.get("id") for item in prompts]
        if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
            raise ValueError("Inference request IDs must be nonempty and unique")
        for item in prompts:
            messages = item["messages"]
            if not isinstance(messages, list) or not messages or len(messages) > 8:
                raise ValueError("Expected a bounded chat request")
            if any(
                m.get("role") not in {"system", "user"}
                or not isinstance(m.get("content"), str)
                or len(m["content"]) > 16000
                for m in messages
            ):
                raise ValueError("Invalid chat messages")
        os.environ.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
        config = {
            "revision": revision,
            "runtime": runtime_versions,
            "approval": args.approval,
            "snapshot_config_sha256": hashlib.sha256(
                (model / "config.json").read_bytes()
            ).hexdigest(),
            "model_snapshot": str(model),
            "requests_sha256": recipe_key(prompts),
            "dtype": args.dtype,
            "max_new_tokens": args.max_new_tokens,
            "max_requests": args.max_requests,
            "request_timeout": args.request_timeout,
        }
        store = args.run / f"inference-shard-{args.shard_index}"
        with _CampaignLock(store):
            path = store / "budget.json"
            budget = request_budget(path, config)
            pending = [item for item in prompts if item["id"] not in budget["reservations"]]
            if pending:
                import torch

                tokenizer, weights = load_local_model(str(model), dtype=args.dtype)
                properties = torch.cuda.get_device_properties(0)
                metrics = {
                    "device": properties.name,
                    "device_bytes": properties.total_memory,
                    "cuda_runtime": torch.version.cuda,
                }
                atomic_json(store / "device.json", metrics)
                for item in pending:
                    rid = item["id"]
                    if reserve(path, budget, rid):
                        try:
                            text, p_tok, c_tok = generate_once(
                                tokenizer,
                                weights,
                                item["messages"],
                                max_new_tokens=args.max_new_tokens,
                                timeout=args.request_timeout,
                            )
                        except (ValueError, TimeoutError, RuntimeError) as exc:
                            budget["reservations"][rid].update(
                                status="FAILED",
                                reason=type(exc).__name__,
                            )
                        else:
                            budget["reservations"][rid].update(
                                status="COMPLETED",
                                prompt_tokens=p_tok,
                                completion_tokens=c_tok,
                                **({"completion": text} if args.save_completions else {}),
                            )
                        atomic_json(path, budget)
                metrics["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
                atomic_json(store / "device.json", metrics)
            else:
                metrics = read(store / "device.json") if (store / "device.json").exists() else {}
            completions = [
                {"id": rid, **row}
                for rid, row in budget["reservations"].items()
                if row["status"] == "COMPLETED"
            ]
            reserved = len(budget["reservations"])
            status = "OK" if len(completions) == len(prompts) else "PARTIAL"
    manifest = {
        "worker": {
            "host": socket.gethostname(),
            "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
            "shard_index": args.shard_index,
        },
        "provider": args.provider,
        "model": args.model,
        "revision": getattr(args, "model_revision", None),
        "runtime": runtime_versions,
        "status": status,
        "requests": len(prompts),
        "reservations": reserved,
        "completed_requests": len(completions),
        "tokens": {
            "prompt": sum(row["prompt_tokens"] for row in completions),
            "completion": sum(row["completion_tokens"] for row in completions),
        },
        "max_new_tokens": args.max_new_tokens,
        "gpu": metrics,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "schema": "kuma-inference-manifest-v1",
    }
    if completions and args.save_completions:
        comp_path = args.run / "completions" / f"kuma_{args.shard_index}.json"
        atomic_json(comp_path, completions)
        manifest["completions_sha256"] = hashlib.sha256(comp_path.read_bytes()).hexdigest()
        manifest["completions"] = comp_path.relative_to(ROOT).as_posix()
    out = args.run / "manifests" / f"kuma_{args.shard_index}.json"
    if not args.dry_run or not out.exists():
        atomic_json(out, manifest)
    print(json.dumps({"manifest": str(out), "status": status, "requests": len(prompts)}))
    return manifest


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--provider", default="local_transformers", choices=("local_transformers",))
    p.add_argument(
        "--model", required=True, help="Open-weight model hub id or local path (loaded on the GPU)"
    )
    p.add_argument("--model-revision")
    p.add_argument("--torch-version")
    p.add_argument("--transformers-version")
    p.add_argument("--approval", help="Reference to the authorized model and input scope")
    p.add_argument(
        "--prompts", type=Path, help="JSON list of {id, messages}; empty for a load smoke test"
    )
    p.add_argument("--shard-index", type=int, default=0)
    p.add_argument("--dtype", default="bfloat16")
    p.add_argument(
        "--max-new-tokens", type=int, default=1024, choices=range(1, 8193), metavar="1-8192"
    )
    p.add_argument("--max-requests", type=int, default=64)
    p.add_argument("--request-timeout", type=float, default=120.0)
    p.add_argument("--save-completions", action="store_true")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate arguments and env without loading the model",
    )
    args = p.parse_args(argv)
    os.umask(0o077)
    if not 1 <= args.max_requests <= 64 or not 0 < args.request_timeout <= 300:
        p.error("Require 1..64 requests and a timeout of at most 300 seconds")
    args.run = args.run.resolve()
    runs = (ROOT / "experiments/runs").resolve()
    local = (ROOT / ".local").resolve()
    if runs not in args.run.parents and local not in args.run.parents:
        raise SystemExit("--run must be under experiments/runs/ or .local/")
    run_worker(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
