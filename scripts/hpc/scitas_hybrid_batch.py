"""Validate an LLM-assisted subflow and consume an explicitly free Swiss AI tranche."""

import argparse
import json
import os
import shutil
import sys
import time

from scripts import zenodo_factory_evaluator as ev
from scripts import zenodo_scitas as c
from scripts import zenodo_swissai_backend as swiss
from scripts import zenodo_task_factory as f
from scripts.hpc import executor
from scripts.hpc.scitas_intake import CREDENTIAL
from scripts.hpc.scitas_mass_candidates import submit
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_promote_verified import verify_reference

NAME = "llm-science-04"
TASK_ID = "task_zenodo_6270_filtered_iris_trust_subflow"


def validate_iris(root):
    input_ = root / "hybrid-inputs/iris-trust-task"
    task = input_ / "curator/matched_tasks" / TASK_ID
    output = root / "hybrid-validation"
    report = output / "result.json"
    if report.exists():
        return f.read(report)
    output.mkdir(parents=True, exist_ok=True)
    config = f.read(task / "task-manifest.json")
    if config["task_id"] != TASK_ID or f.export_consistency(config) is not None:
        raise ValueError("Iris task output contract changed")
    f.recipes.valid_input(config["source"]["data"][0])
    f.batch.checked_payload(config, task)
    oracle_name = "benchmark/eval_programs/gold_results/iris_trust_scores.json"
    oracle = f.read(task / oracle_name)
    local_controls = f.read(task / "evaluator-controls.json")
    script = task / "eval_script.py"
    if f.batch.sha(script.read_bytes()) != local_controls["evaluator_sha256"]:
        raise ValueError("Locally tested evaluator byte pin changed")
    runtime = executor.assessed_apptainer(
        output, c.read(c.RUNS / "deployment-scitas.json")["apptainer"]
    )
    main = ev.build_reference(TASK_ID, config, task, oracle, output, executor=runtime)
    ref = f.read(main / "reference-receipt.json")
    verify_reference(ref, TASK_ID, f.recipe_key(config), config["expected_values"])
    controls = output / "controls"
    controls.mkdir()
    check = ev.controls.validate(
        config, task, script, main, controls, oracle_rows=oracle, executor=runtime
    )
    if not check["passed"] or len(check["controls"]) != 8:
        raise ValueError("Iris evaluator failed the isolated controls")
    perturbation = input_ / "input-control"
    meta = f.read(perturbation / "manifest.json")
    data = (perturbation / "iris.csv").read_bytes()
    rel = "benchmark/datasets/iris.csv"
    if (
        meta["input_sha256"] != f.batch.sha(data)
        or meta["source_original_sha256"] != config["files"][rel]["sha256"]
    ):
        raise ValueError("Input-dependence case differs from the independent oracle receipt")
    dependency = output / "input-dependence"
    fixture = dependency / "task"
    fixture.mkdir(parents=True)
    for name in config["files"]:
        f.save_blob(fixture / name, data if name == rel else (task / name).read_bytes())
    conf2 = {
        **config,
        "files": {
            **config["files"],
            rel: {
                "bytes": len(data),
                "sha256": meta["input_sha256"],
            },
        },
    }
    changed = f.read(perturbation / "oracle.json")
    second = ev.build_reference(TASK_ID, conf2, fixture, changed, dependency, executor=runtime)
    receipt = f.read(second / "reference-receipt.json")
    verify_reference(receipt, TASK_ID, f.recipe_key(conf2), conf2["expected_values"])
    if receipt["runs"][0]["output_sha256"] == ref["runs"][0]["output_sha256"]:
        raise ValueError("Reference ignored the authorized Iris input perturbation")
    curator = output / "curator/matched_tasks" / TASK_ID
    shutil.copytree(task, curator)
    f.atomic_json(curator / "reference-receipt.json", ref)
    f.atomic_json(curator / "evaluator-controls.json", check)
    f.atomic_json(curator / "input-dependence-receipt.json", receipt)
    shutil.copytree(input_ / "blinded", output / "blinded")
    result = {
        "task_id": TASK_ID,
        "slurm_job_id": os.environ["SLURM_JOB_ID"],
        "reference": "REFERENCE_VALIDATED",
        "evaluator": "PASS",
        "controls": 8,
        "input_dependence": "PASS",
        "stage_h": "QUEUE_ONLY",
        "candidate_sha256": f.recipe_key(config),
        "evaluator_sha256": check["evaluator_sha256"],
        "synthesis": config["synthesis"],
    }
    f.atomic_json(report, result)
    return result


def swiss_policy(inbox):
    requests = f.read(inbox / "requests.json")
    manifest = f.read(inbox / "manifest.json")
    quota = f.read(inbox / "free-quota.json")
    parent = c.ROOT.parent / "intake-09" / c.RUNS.relative_to(c.ROOT)
    historic = c.read(parent / "deployment-scitas.json")["model_synthesis"]
    scope = c.read(c.RUNS / "deployment-scitas.json")["full_scope"]
    allowed = dict(zip(scope["notebook_ids"], scope["notebook_sha256"], strict=True))
    output_limit = sum(item["max_output_tokens"] for item in requests)
    if (
        manifest["requests_sha256"] != f.batch.sha((inbox / "requests.json").read_bytes())
        or len(requests) != manifest["count"]
        or not 1 <= len(requests) <= 24
        or output_limit != manifest["maximum_output_tokens"]
        or not 1 <= output_limit <= 48000
        or historic["model"] != manifest["backend"]
        or manifest["backend"] != swiss.VERIFIED_MODEL
        or quota["account_status"] != "Active"
        or quota["access_type"] != "PLATFORM_MANAGED_ACADEMIC"
        or quota["operator_request_cap"] < len(requests)
        or quota["operator_output_token_cap"] < output_limit
    ):
        raise ValueError("Swiss AI tranche exceeds the approved scoped and free limits")
    ids = set()
    for item in requests:
        wire = json.dumps(item["messages"]).encode()
        if (
            item["notebook_id"] not in historic["notebook_ids"]
            or allowed[item["notebook_id"]] != item["notebook_sha256"]
            or item["sha256"] != f.recipe_key(item["messages"])
            or item["id"] in ids
            or not 1 <= item["max_output_tokens"] <= 2048
            or len(wire) > 16384
            or CREDENTIAL.search(wire)
        ):
            raise ValueError("Swiss AI context is outside the approved source or request scope")
        ids.add(item["id"])
    return requests


def swiss_worker(root):
    inbox = root / "swiss-inputs"
    requests = swiss_policy(inbox)
    if not os.environ.get(swiss.API_KEY_ENV):
        raise ValueError("Swiss AI credential is absent from the trusted Slurm environment")
    private = root / "swiss-evidence"
    with _CampaignLock(private / "worker"):
        ledger_path = private / "reservations.json"
        ledger = c.read_optional(ledger_path, {})
        last_start = 0.0
        for request in requests:
            key = request["id"]
            if key in ledger:
                continue
            time.sleep(max(0.0, 12.0 - (time.monotonic() - last_start)))
            ledger[key] = {"status": "RESERVED", "request_sha256": request["sha256"]}
            f.atomic_json(ledger_path, ledger)
            started = time.monotonic()
            last_start = started
            client = swiss.SwissAIChatClient(
                swiss.SwissAIConfig(
                    model=swiss.VERIFIED_MODEL,
                    max_tokens=request["max_output_tokens"],
                    enable_thinking=False,
                    timeout=45,
                )
            )
            result = client.complete(request["messages"])
            receipt = {
                **ledger[key],
                "status": result.kind,
                "http_status": result.http_status,
                "usage": result.usage,
                "finish_reason": result.finish_reason,
                "elapsed_seconds": round(time.monotonic() - started, 3),
            }
            if result.content and not CREDENTIAL.search(result.content.encode()):
                receipt["content"] = result.content
            f.atomic_json(private / "receipts" / f"{key}.json", receipt)
            ledger[key] = {field: value for field, value in receipt.items() if field != "content"}
            f.atomic_json(ledger_path, ledger)
            if result.http_status in {401, 402, 403, 404, 429}:
                break
    return {
        "attempts": len(ledger),
        "successful": sum(row["status"] == "OK" for row in ledger.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "_hybrid"))
    parser.add_argument("--swiss", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if not c.on_jed():
        parser.error("Use Jed for this compute batch")
    root = c.RUNS / NAME
    if args.action == "start":
        command = (sys.executable, "-m", "scripts.hpc.scitas_hybrid_batch")
        extra = []
        if args.swiss:
            swiss_policy(root / "swiss-inputs")
            if not os.environ.get(swiss.API_KEY_ENV):
                parser.error("The trusted session has no Swiss AI key")
            command += ("--swiss",)
            extra = [f"--export=PATH=/usr/bin:/bin,{swiss.API_KEY_ENV}"]
        print(submit(root, "hybrid", extra, 2, worker_command=command, minutes=12))
        return
    if not os.environ.get("SLURM_JOB_ID"):
        parser.error("A Jed Slurm allocation is required")
    results = {}
    try:
        results["iris"] = validate_iris(root)
    except (OSError, ValueError, KeyError, ArithmeticError) as exc:
        results["iris"] = {"status": "NEEDS_REPAIR", "reason": str(exc)[:240]}
    if args.swiss:
        try:
            results["swiss_ai"] = swiss_worker(root)
        except (OSError, ValueError, KeyError) as exc:
            results["swiss_ai"] = {"status": "NOT_RUN", "reason": str(exc)[:180]}
    f.atomic_json(root / "hybrid-batch-report.json", results)
    print(results)


if __name__ == "__main__":
    main()
