"""Submit and reconcile bounded offline scientific-factory work on Jed."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import os
import pwd
import re
import resource
import shlex
import shutil
import socket
import subprocess
import sys
import time
import warnings
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from scripts import zenodo_static_subflows as static
from scripts import zenodo_workflow as workflow
from scripts.hpc import executor
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_candidate_pool import Retention, ingest_worker
from scripts.zenodo_promote_verified import accepted
from scripts.zenodo_static_campaign import mirror
from scripts.zenodo_task_factory import atomic_json, read, recipe_key
from scripts.zenodo_workflow import ROOT, sha

DEFAULT_STATE = ROOT / "data/raw/zenodo-task-factory-phase2"
DEFAULT_LEDGER = ROOT / "reports/final-acceptance.json"
RUNS = ROOT / "experiments/runs/scitas-production"
PILOT_IDS = [4256, 19519, 20784]
SCITAS_USERNAME = "hmidi"
SCITAS_HOSTS = {"jed": "jed.hpc.epfl.ch", "kuma": "kuma.hpc.epfl.ch"}
SCITAS_ACCOUNT = "cs-433"
EXCLUDED_SEEDS = {11264, 18923}


def run_path(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name):
        raise ValueError("Use a lowercase campaign name")
    return RUNS / "factory" / name


PIPELINE_FILES = (
    "production.sh",
    "scripts/zenodo_scitas.py",
    "scripts/zenodo_workflow.py",
    "scripts/zenodo_tabular_join.py",
    "scripts/zenodo_numeric_seed.py",
    "scripts/zenodo_static_subflows.py",
    "scripts/hpc/executor.py",
    "scripts/hpc/scitas_advisory_queue.py",
    "scripts/hpc/scitas_discovery.py",
    "scripts/hpc/scitas_factory.py",
    "scripts/hpc/scitas_record_intake.py",
    "scripts/hpc/scitas_pair.py",
    "scripts/hpc/scitas_stage_h.py",
    "scripts/hpc/scitas_supply.py",
    "scripts/hpc/scitas_zenodo_recovery.py",
    "scripts/zenodo_d3_batch.py",
    "scripts/zenodo_task_factory.py",
    "scripts/zenodo_factory_recipes.py",
    "scripts/zenodo_factory_compute.py",
    "scripts/zenodo_factory_creation.py",
    "scripts/zenodo_factory_rights.py",
    "scripts/zenodo_factory_analysis.py",
    "scripts/zenodo_factory_synthesis.py",
    "scripts/zenodo_candidate_pool.py",
    "scripts/zenodo_factory_evaluator.py",
    "scripts/zenodo_swissai_backend.py",
    "scripts/validate_zenodo_d3_batch_evaluator.py",
    "scripts/zenodo_import_recovered.py",
)
EVIDENCE_FILES = {
    "result.json",
    "reference-receipt.json",
    "evaluator-controls.json",
    "static-report.json",
    "evaluator-summary.json",
    "experimental-draft.json",
    "report.json",
    "deployment.json",
}
MAX_SWISSAI_REQUESTS = 24
MAX_SWISSAI_OUTPUT_TOKENS = 2048
MAX_SWISSAI_CONTEXT_BYTES = 16_384
MAX_CAMPAIGN_HOURS = 72
MAX_JED_WORKERS = 8
MODEL_POLICY_FIELDS = (
    "notebook_ids",
    "max_requests",
    "max_tokens",
    "timeout_seconds",
    "source_scope_sha256",
    "external_inference_approval_reference",
    "api_budget_approval_reference",
)


def read_optional(path, default):
    return read(path) if path.exists() else default


def manifest(root, files):
    verified = {}
    for file in sorted(set(files)):
        if file.is_symlink() or not file.is_file() or root not in file.resolve().parents:
            raise ValueError("Unsafe evidence path")
        raw = file.read_bytes()
        verified[file.relative_to(root).as_posix()] = {"sha256": sha(raw), "bytes": len(raw)}
    return verified


def verify_manifest(root, entries):
    for name, expected in entries.items():
        path = Path(name)
        resolved = root / path
        if path.is_absolute() or ".." in path.parts or resolved.resolve() != resolved:
            raise ValueError("Unsafe evidence path")
        if manifest(root, [resolved])[name] != expected:
            raise ValueError(f"Evidence checksum mismatch for {name}")


def code_signature():
    return recipe_key(manifest(ROOT, [ROOT / f for f in PIPELINE_FILES]))


def versions():
    return {
        "python": ".".join(map(str, sys.version_info[:3])),
        **{name: importlib.metadata.version(name) for name in ("numpy", "pandas")},
    }


def approved_model_synthesis(policy, eligible):
    """Validate an explicit, source-scoped Swiss AI inference approval."""
    raw = policy.get("model_synthesis")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("model_synthesis policy must be an object")

    from scripts import zenodo_swissai_backend as swissai

    if set(raw).difference(MODEL_POLICY_FIELDS):
        raise ValueError("model_synthesis policy contains unsupported fields")
    ids = raw.get("notebook_ids")
    max_requests = raw.get("max_requests")
    max_tokens = raw.get("max_tokens")
    timeout = raw.get("timeout_seconds", 120)
    if (
        not isinstance(ids, list)
        or not ids
        or any(type(nid) is not int or nid not in eligible for nid in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("Model synthesis IDs must be unique, currently eligible notebooks")
    if (
        type(max_requests) is not int
        or not 1 <= max_requests <= MAX_SWISSAI_REQUESTS
        or type(max_tokens) is not int
        or not 64 <= max_tokens <= MAX_SWISSAI_OUTPUT_TOKENS
        or type(timeout) is not int
        or not 1 <= timeout <= 120
    ):
        raise ValueError("Swiss AI request, token, or timeout ceiling is invalid")
    external_approval = raw.get("external_inference_approval_reference")
    budget_approval = raw.get("api_budget_approval_reference")
    if not all(
        isinstance(value, str)
        and value.strip()
        and len(value) <= 200
        and not any(marker in value for marker in "<>")
        and value.strip().casefold() not in {"pending", "tbd", "todo"}
        for value in (external_approval, budget_approval)
    ):
        raise ValueError("External-inference and API-budget approvals are required")

    scope = [
        {"notebook_id": nid, "notebook_sha256": eligible[nid][0]["sha256"]}
        for nid in sorted(ids)
    ]
    scope_sha = recipe_key(scope)
    if raw.get("source_scope_sha256") != scope_sha:
        raise ValueError("Model synthesis approval must bind the exact source ID/hash scope")
    return {
        "provider": "swissai",
        "model": swissai.VERIFIED_MODEL,
        "base_url": swissai.DEFAULT_BASE_URL,
        "notebook_ids": sorted(ids),
        "notebook_sha256": {str(row["notebook_id"]): row["notebook_sha256"] for row in scope},
        "source_scope_sha256": scope_sha,
        "max_requests": max_requests,
        "max_tokens": max_tokens,
        "max_total_output_tokens": max_requests * max_tokens,
        "max_context_bytes": MAX_SWISSAI_CONTEXT_BYTES,
        "timeout_seconds": timeout,
        "external_inference_approval_reference": external_approval.strip(),
        "api_budget_approval_reference": budget_approval.strip(),
        "api_key_env": "SWISSAI_RESEARCH_API_KEY",
        "stage_h": "QUEUE_ONLY",
    }


def initialize_model_synthesis(run, config):
    """Create the immutable cumulative request ceiling for one campaign."""
    deployment = config["deployment"]
    model_config = deployment.get("model_synthesis")
    if not model_config:
        return None
    cache = run / "model-synthesis-cache"
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    expected = {
        key: model_config[key]
        for key in (
            "provider",
            "model",
            "base_url",
            "notebook_ids",
            "notebook_sha256",
            "source_scope_sha256",
            "max_requests",
            "max_tokens",
            "max_total_output_tokens",
            "max_context_bytes",
            "timeout_seconds",
            "external_inference_approval_reference",
            "api_budget_approval_reference",
            "api_key_env",
        )
    }
    policy_path = cache / "approved-policy.json"
    if policy_path.exists():
        if read(policy_path) != expected:
            raise ValueError("Model synthesis approval changed; preserve this campaign")
    else:
        atomic_json(policy_path, expected)
    marker = cache / "model-budget-ceiling"
    if marker.exists():
        if marker.read_text().strip() != str(model_config["max_requests"]):
            raise ValueError("Model synthesis budget changed; preserve this campaign")
    else:
        marker.write_text(str(model_config["max_requests"]))
    return cache


def slurm_export_option(model_config):
    """Pass only the approved API environment variable to a trusted Jed job."""
    if not model_config:
        return "--export=NIL"
    if not os.environ.get(model_config["api_key_env"]):
        raise ValueError("Approved Swiss AI synthesis requires its environment credential")
    return "--export=PATH=/usr/bin:/bin,SWISSAI_RESEARCH_API_KEY"


def campaign_model_config(config):
    """Return model policy only when this campaign can call the external model."""
    model_config = config["deployment"].get("model_synthesis")
    if not model_config:
        return None
    campaign_ids = config.get("ids", [])
    if campaign_ids and not set(campaign_ids).intersection(model_config["notebook_ids"]):
        return None
    return model_config


def synthesis_assets(source, rights):
    from scripts import zenodo_factory_synthesis as synthesis

    records = {}
    for row in rights:
        if row.get("notebook_id") != source["id"]:
            continue
        asset = row.get("asset")
        if not isinstance(asset, dict):
            continue
        path = row.get("path") or asset.get("source_path") or asset.get("filename")
        if not isinstance(path, str):
            continue
        record = {**row, "path": path, "notebook_id": source["id"]}
        records[(path, asset.get("sha256"))] = record
    return synthesis.approved_assets(list(records.values()), source["id"])


def model_synthesis_proposals(state, out, source, rights, config, notebook_bytes):
    """Use the existing factory ModelBackend for approved Swiss AI proposals."""
    model_config = campaign_model_config(config)
    if not model_config or source["id"] not in model_config["notebook_ids"]:
        return [], {"status": "NOT_CONFIGURED", "model_calls": 0}
    if source["sha256"] != model_config["notebook_sha256"].get(str(source["id"])):
        raise ValueError("Model synthesis source hash differs from its approval")
    if not os.environ.get("SWISSAI_RESEARCH_API_KEY"):
        raise ValueError("SWISSAI_RESEARCH_API_KEY is required by the approved synthesis policy")

    from scripts import zenodo_factory_analysis as analysis_module
    from scripts import zenodo_factory_synthesis as synthesis
    from scripts import zenodo_swissai_backend as swissai

    try:
        assets = synthesis_assets(source, rights)
    except (ValueError, KeyError, TypeError) as exc:
        return [], {
            "status": "APPROVED_ASSET_VALIDATION_FAILED",
            "reason": type(exc).__name__,
            "model_calls": 0,
        }
    if not assets:
        return [], {"status": "NO_APPROVED_DATASETS", "model_calls": 0}

    cache = out.parents[2] / "model-synthesis-cache"
    if not cache.is_dir():
        raise ValueError("Campaign model synthesis budget was not initialized")
    transport = swissai.make_transport(
        swissai.SwissAIConfig(
            model=model_config["model"],
            base_url=model_config["base_url"],
            max_tokens=model_config["max_tokens"],
            timeout=model_config["timeout_seconds"],
            max_context_bytes=model_config["max_context_bytes"],
            enable_thinking=False,
            temperature=0.0,
        )
    )
    retention = Retention(out, source, rights)
    backend = synthesis.ModelBackend(
        cache,
        transport=transport,
        budget_dir=cache,
        model=model_config["model"],
        timeout=model_config["timeout_seconds"],
        inputs_dir=state / "inputs",
        restrict_projection=True,
        observe=retention.model_observer("SWISSAI"),
    )
    try:
        analysis = analysis_module.inspect_notebook(notebook_bytes)
    except (ValueError, TypeError, KeyError) as exc:
        return [], {
            "status": "NOTEBOOK_ANALYSIS_FAILED",
            "reason": type(exc).__name__,
            "model_calls": 0,
        }
    proposed = list(backend.proposals(source, analysis, assets))
    outcome = getattr(transport, "last_outcome", None)
    usage = getattr(outcome, "usage", {}) if outcome else {}
    prompt_tokens = usage.get("prompt_tokens", usage.get("input_tokens"))
    completion_tokens = usage.get("completion_tokens", usage.get("output_tokens"))
    stats = {
        **backend.stats,
        "status": backend.stats.get("last_outcome")
        or (
            "CACHE_HIT"
            if backend.stats["cache_hits"]
            else "PROVIDER_COMPLETED"
            if backend.stats["model_calls"]
            else "NO_INFERENCE_RESULT"
        ),
        "provider": model_config["provider"],
        "model": model_config["model"],
        "input_context_bytes_limit": model_config["max_context_bytes"],
        "prompt_tokens": prompt_tokens if type(prompt_tokens) is int else None,
        "completion_tokens": completion_tokens if type(completion_tokens) is int else None,
        "token_usage_reported": type(prompt_tokens) is int or type(completion_tokens) is int,
    }
    mark_model_workflow(proposed, source, model_config["provider"])
    return proposed, stats


def mark_model_workflow(proposals, source, provider):
    for recipe in proposals:
        operations = {
            "template": recipe["template"],
            "metric": recipe["metric"],
            "group": recipe["group"],
            "columns": recipe["columns"],
        }
        recipe["workflow"] = {
            "category": "ModelSynthesis" if provider else "SourceTemplate",
            "family": recipe_key([source.get("repository_key"), source["sha256"]]),
            "fingerprint": recipe_key(
                [source["sha256"], recipe["inputs"][0]["sha256"], operations, recipe["cells"]]
            ),
            "cells": recipe["cells"],
            "operations": operations,
            **({"model_provider": provider} if provider else {}),
        }


def source_template_proposals(source, rights, raw):
    from scripts import zenodo_factory_analysis as analysis
    from scripts import zenodo_factory_synthesis as synthesis

    try:
        proposals = list(synthesis.TemplateBackend().proposals(
            source, analysis.inspect_notebook(raw), synthesis_assets(source, rights)
        ))
    except (ValueError, TypeError, KeyError):
        return []
    mark_model_workflow(proposals, source, None)
    return proposals


def kuma_synthesis_scope(source, config):
    policy = config.get("paired_advisor", {})
    if (
        policy.get("local_synthesis")
        and source["id"] != 21
        and source["sha256"] in policy["notebook_sha256"]
    ):
        return Path(policy["directory"])
    return None


def kuma_synthesis_reply(source, config):
    if folder := kuma_synthesis_scope(source, config):
        path = folder / f"{source['sha256']}.synthesis.json"
        if path.is_file():
            if path.is_symlink() or path.stat().st_size > 20_000:
                raise ValueError("Unsafe Kuma synthesis reply file")
            return sha(path.read_bytes()), read(path)
    return None, None


def kuma_synthesis_proposals(state, source, rights, config, notebook_bytes, reply, retention=None):
    from scripts import zenodo_factory_analysis as analysis_module
    from scripts import zenodo_factory_recipes as recipes
    from scripts import zenodo_factory_synthesis as synthesis
    from scripts import zenodo_swissai_backend as swissai
    from scripts.hpc import scitas_advisory_queue as advisor

    folder = kuma_synthesis_scope(source, config)
    if folder is None:
        return [], {"status": "NOT_CONFIGURED", "model_calls": 0}
    if reply is not None and "recipes" not in reply:
        return [], {"status": "KUMA_SYNTHESIS_FAILED", "model_calls": 0}
    try:
        assets = synthesis_assets(source, rights)
        analysis = analysis_module.inspect_notebook(notebook_bytes)
        backend = synthesis.ModelBackend(
            folder / "synthesis",
            inputs_dir=state / "inputs",
            model=advisor.SYNTHESIS_MODEL,
            restrict_projection=True,
            observe=retention.model_observer("KUMA_LOCAL") if retention else None,
        )
        payload, schemas = backend.prepare_context(source, analysis, assets)
    except (ValueError, TypeError, KeyError):
        return [], {"status": "KUMA_SYNTHESIS_CONTEXT_INVALID", "model_calls": 0}
    if not payload["authorized_datasets"] or not payload["dependency_slices"]:
        return [], {"status": "KUMA_SYNTHESIS_NO_SOURCE_CONTEXT", "model_calls": 0}
    digest = synthesis.context_digest(payload)
    if reply is not None:
        if reply["context_sha256"] != digest:
            raise ValueError("Kuma synthesis reply differs from the approved context")
        proposals = list(backend.validate_response(
            source, analysis, assets, schemas, reply, digest=digest
        ))
        mark_model_workflow(proposals, source, "kuma_local")
        return proposals, {**backend.stats, "status": "KUMA_SYNTHESIS_REPLY_IMPORTED"}
    if not advisor.can_accept_requests(folder):
        return [], {"status": "KUMA_SYNTHESIS_UNAVAILABLE", "model_calls": 0}
    messages = swissai.build_messages(payload)
    arities = ", ".join(f"{name}={count}" for name, count in recipes.COLUMN_ARITY.items())
    messages[0]["content"] += (
        " Propose at most three distinct computations grounded in the supplied dependency "
        "slices. Summary metrics are count, mean, sum, min, max, median and std. "
        f" Exact value column counts: {arities}. List grouping keys only in group. "
        "Propose only computations without filters or joins. "
        "Return an empty array when the notebook does not support any recipe."
    )
    if len(json.dumps(messages, ensure_ascii=False).encode()) > 8_192:
        return [], {"status": "KUMA_SYNTHESIS_CONTEXT_TOO_LARGE", "model_calls": 0}
    advisor.publish(
        folder,
        {
            "id": f"{source['sha256']}.synthesis",
            "context_sha256": digest,
            "messages": messages,
        },
    )
    return [], {"status": "KUMA_SYNTHESIS_QUEUED", "model_calls": 0}


def load_rights(state, extra, *, checkout_root=ROOT):
    records = []
    for path in [state / "production-rights.json", *map(Path, extra)]:
        for row in read_optional(path, []):
            if row.get("data_rights") in static.RIGHTS:
                records.append(
                    {
                        **row,
                        "receipt": {
                            "type": row["data_rights"],
                            "file": str(
                                path.relative_to(checkout_root)
                                if path.is_relative_to(checkout_root)
                                else path
                            ),
                            "sha256": sha(path.read_bytes()),
                        },
                    }
                )
    # Reuse the separate rights scope already reviewed for prior deliveries.
    # These receipts authorize the original asset only, never a historical projection.
    from scripts.zenodo_production import verified_rights_index

    for (nid, _), approved in verified_rights_index(state).items():
        asset = approved["asset"]
        scope = approved.get("rights_scope") or asset.get("rights_scope")
        if scope and not re.search(r"\b(only|solely|restricted|keeps)\b", scope, re.I):
            records.append(
                {
                    "notebook_id": nid,
                    "asset": asset,
                    "receipt": {"type": "PRIOR_REVIEWED_DATA_SCOPE", "scope": scope},
                }
            )
    return records


def inventory(state, records):
    from scripts.zenodo_factory_recipes import valid_input
    from scripts.zenodo_production import RIGHTS_BLOCKED_FILENAMES

    counts = Counter()
    catalog = read_optional(state / "queue.json", [])
    counts["discovered"] = len({row["id"] for row in catalog})
    approved = {}
    checked_blobs = {}
    for record in records:
        try:
            asset = record["asset"]
            valid_input(asset)
            if asset["filename"] in RIGHTS_BLOCKED_FILENAMES:
                continue
            path = state / "inputs" / asset["sha256"]
            if path not in checked_blobs:
                raw = path.read_bytes()
                checked_blobs[path] = (len(raw), sha(raw))
            if checked_blobs[path] != (asset["bytes"], asset["sha256"]):
                continue
            approved.setdefault(record["notebook_id"], []).append(record)
        except (ValueError, KeyError, TypeError, OSError):
            counts["unavailable_rights_records"] += 1
    eligible = {}
    unique_notebooks = set()
    for path in sorted((state / "sources").glob("*.json")):
        counts["source_records"] += 1
        try:
            source = read(path)
            nid = source["id"]
            if source["state"] != "SOURCE_ACQUIRED":
                continue
            raw = (state / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
            if len(raw) > 8_000_000 or sha(raw) != source["sha256"]:
                counts["invalid_source_cache"] += 1
                continue
            counts["acquired"] += 1
            unique_notebooks.add(source["sha256"])
            notice = source.get("code_license", {})
            if notice.get("status") != "NOTICE_ACQUIRED":
                continue
            if sha((state / "licenses" / notice["sha256"]).read_bytes()) != notice["sha256"]:
                counts["invalid_code_license"] += 1
                continue
            counts["code_notice_verified"] += 1
            if nid in approved:
                counts["verified_code_and_some_data"] += 1
                if nid not in EXCLUDED_SEEDS:
                    eligible[nid] = (source, approved[nid])
        except (ValueError, KeyError, TypeError, OSError):
            counts["invalid_source_or_notice"] += 1
    counts["unique_acquired_notebooks"] = len(unique_notebooks)
    counts["cached_approved_input_blobs"] = len(
        {row["asset"]["sha256"] for group in approved.values() for row in group}
    )
    counts["eligible_for_extraction"] = len(eligible)
    return dict(counts), eligible


def source_key(source, rights, config):
    return recipe_key([source, sorted(recipe_key(r) for r in rights), config["execution_identity"]])


def import_result(db, key, path, pool_dir=None):
    result = read(path)
    if result.get("source_key") != key:
        raise ValueError("Worker source key mismatch")
    checksum = sha(path.read_bytes())
    previous = db["imports"].get(key)
    if previous is not None and previous["sha256"] != checksum:
        raise ValueError("Previously imported worker result changed")
    if result.get("files"):
        verify_manifest(path.parent, result["files"])
    if pool_dir is not None:
        ingest_worker(pool_dir, path.parent)
    db["imports"][key] = {"sha256": checksum, "result": result}


def advice_for(source, config):
    """Consume only consecutive replies for an authorized source hash."""
    advice = config.get("paired_advisor") or config["deployment"].get("advice")
    digest = source["sha256"]
    if not advice or digest not in advice["notebook_sha256"]:
        return [], False
    replies = []
    inbox = Path(advice["directory"])
    for round_number in range(1, workflow.MAX_REPAIR_ROUNDS + 1):
        path = inbox / f"{digest}.{round_number}.json"
        if not path.is_file():
            break
        if path.is_symlink() or path.stat().st_size > 20_000:
            raise ValueError("Unsafe advisory reply file")
        # Fingerprint the exact bytes independently of JSON whitespace or parse errors.
        raw = path.read_bytes()
        try:
            reply = json.loads(raw)
        except ValueError:
            reply = None
        replies.append({"sha256": sha(raw), "reply": reply})
    return replies, True


def static_recipe(state, out, source, plan, rights):
    item, raw = static.source_asset(state, source, plan, rights)
    required, assignments = static.required_columns(plan)
    baseline = static.oracle_rows(raw, plan, required, assignments)
    lines = raw.splitlines(keepends=True)
    if len(lines) < 3 or b'"' in raw:
        raise ValueError("STATIC_DEPENDENCY_CONTROL_UNSUPPORTED")
    try:
        counterfactual = static.oracle_rows(b"".join(lines[:-1]), plan, required, assignments)
    except ValueError as exc:
        raise ValueError("STATIC_DEPENDENCY_CONTROL_INVALID") from exc
    if static.same_rows(baseline, counterfactual):
        raise ValueError("STATIC_DEPENDENCY_CONTROL_INCONCLUSIVE")
    result = static.build(state, out, source, plan, rights)
    recipe_ir = {k: plan[k] for k in ("groups", "value", "metric")}
    recipe_ir["assignments"] = [(a, b) for a, b, _ in assignments]
    result["workflow"] = {
        "category": "Subflow",
        "family": recipe_key([source["repository_key"], item["sha256"]]),
        "fingerprint": recipe_key([item["sha256"], recipe_ir]),
        "cells": plan["cells"],
        "operations": recipe_ir,
        "dependency_controls": {item["filename"]: "SYNTHETIC_ROW_REMOVAL_CHANGED_RESULT"},
    }
    return result


def compilation_flags(exc):
    message = str(exc).lower()
    flags = ["COMPILER_REJECTED", "NEEDS_REPAIR"]
    if isinstance(exc, FileNotFoundError):
        flags.append("DATA_MISSING")
    elif "checksum" in message:
        flags.append("DATA_CHECKSUM_MISMATCH")
    elif "rights" in message or "reviewed original asset" in message:
        flags.append("DEPENDENCY_UNRESOLVED")
    elif "column" in message or "schema" in message:
        flags.append("DATA_SCHEMA_MISMATCH")
    elif "unsupported" in message:
        flags.append("UNSUPPORTED_WORKFLOW")
    return flags


def worker(state, out, key, source, rights, runtime, config, existing_ids, advice, kuma_reply=None):
    from scripts import zenodo_factory_evaluator as evaluations
    from scripts import zenodo_factory_final as final
    from scripts import zenodo_task_factory as factory
    from scripts.zenodo_factory_recipes import task_identity

    started = time.monotonic()
    cpu = resource.getrusage(resource.RUSAGE_SELF)
    out.mkdir(parents=True, exist_ok=True)
    rows, failures, experimental = [], [], []
    nb = (state / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
    if sha(nb) != source["sha256"]:
        raise ValueError("Source changed after inventory")
    retention = Retention(out, source, rights)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        static_plans = static.discover(nb)
        workflow_plans = workflow.discover(nb)
        display_eligible = {b"wide_to_long": "joined", b"groupby": "group_count"}
        fallback = {kind for marker, kind in display_eligible.items() if marker in nb}
        if fallback:
            workflow_plans.extend(
                p
                for p in workflow.discover(nb, allow_display=True)
                if p["ir"][0] in fallback and p not in workflow_plans
            )
    model_recipes, model_stats = model_synthesis_proposals(
        state, out, source, rights, config, nb
    )
    kuma_stats = {"status": "NOT_CONFIGURED", "model_calls": 0}
    if not model_recipes or kuma_reply is not None:
        kuma_recipes, kuma_stats = kuma_synthesis_proposals(
            state, source, rights, config, nb, kuma_reply, retention
        )
        model_recipes.extend(kuma_recipes)
    if not model_recipes and config.get("enable_source_templates"):
        model_recipes = source_template_proposals(source, rights, nb)
    archive_candidates = []
    if config.get("enable_record_workflows"):
        from scripts.hpc.scitas_record_intake import archive_recipes

        archive_candidates = archive_recipes(source, nb, rights)
        model_recipes.extend(archive_candidates)
    recipes_by_key = {
        id(recipe): retention.record_recipe(recipe.get("synthesis", "SOURCE_TEMPLATE"), recipe)
        for recipe in model_recipes
    }
    replies, advisory_allowed = advice
    repair_rounds = 0
    from_advice = False
    if not static_plans and not workflow_plans and not model_recipes:
        diagnostic = "UNSUPPORTED_WORKFLOW"
        for record in replies:
            repair_rounds += 1
            try:
                workflow_plans = [workflow.apply_advice(nb, record["reply"])]
                from_advice = True
                break
            except ValueError as error:
                diagnostic = str(error)
                failures.append(
                    {
                        "category": "ADVISORY_CLOSURE_REJECTED",
                        "detail": diagnostic,
                        "round": repair_rounds,
                        "disposition": "REVIEW",
                    }
                )
        if not workflow_plans:
            disposition = "REVIEW"
            if advisory_allowed and repair_rounds < workflow.MAX_REPAIR_ROUNDS:
                try:
                    request = workflow.advice_request(nb, repair_rounds + 1, diagnostic)
                except ValueError as error:
                    diagnostic = str(error)
                else:
                    if policy := config.get("paired_advisor"):
                        from scripts.hpc.scitas_advisory_queue import can_accept_requests, publish

                        folder = Path(policy["directory"])
                        if can_accept_requests(folder):
                            publish(folder, request)
                            disposition = "ADVISORY_QUEUED"
                    else:
                        atomic_json(out / "advisory-requests.json", [request])
                        disposition = "ADVISORY_QUEUED"
            failures.append(
                {
                    "category": "UNSUPPORTED_WORKFLOW",
                    "detail": diagnostic,
                    "disposition": disposition,
                }
            )
    state_mirror = out / "state"
    mirror(state, state_mirror)
    seen = set()
    regular_plans = [(static_recipe, p) for p in static_plans] + [
        (workflow.build, p) for p in workflow_plans
    ]
    plans = regular_plans[:32] + [(None, recipe) for recipe in model_recipes]
    model_enabled = bool(model_recipes)
    remaining = max(
        int(config.get("max_candidates_per_source", 4)), len(archive_candidates)
    )
    static_slots = max(1, remaining // 2) if model_enabled else remaining
    static_candidates = 0
    for compile_plan, plan in plans:
        if not remaining:
            break
        if compile_plan is not None and model_enabled and static_candidates >= static_slots:
            continue
        route = {
            static_recipe: "STATIC_SOURCE_SUBFLOW",
            workflow.build: "SOURCE_WORKFLOW_IR",
        }.get(compile_plan, plan.get("synthesis", "SOURCE_TEMPLATE"))
        try:
            recipe = (
                compile_plan(state, out, source, plan, rights)
                if compile_plan is not None
                else dict(plan)
            )
            tid = task_identity(recipe)
            candidate_id = (
                retention.record_recipe(route, recipe) if compile_plan is not None
                else recipes_by_key[id(plan)]
            )
            if tid in seen or tid in existing_ids:
                retention.record_outcome(
                    candidate_id, route, "CANDIDATE_GENERATED", ["DUPLICATE_SUSPECTED"],
                    task_id=tid, phase="DEDUPLICATION",
                    reason="Existing or repeated factory task ID",
                )
                continue
            seen.add(tid)
            recipe["workflow"]["via_kuma_advice"] = from_advice and compile_plan is workflow.build
            if source["id"] == 21:
                recipe["workflow"]["source_evidence_type"] = "SYNTHETIC"
            remaining -= 1
            if compile_plan is not None:
                static_candidates += 1
        except (ValueError, KeyError, TypeError, OSError, ArithmeticError, IndexError) as exc:
            if compile_plan is not None:
                retention.record_opportunity(
                    route, plan, compilation_flags(exc), str(exc)[:300]
                )
            failures.append(
                {
                    "category": str(exc).split(":")[0][:120],
                    "detail": str(exc)[:300],
                    "anchor": plan.get("anchor"),
                    "disposition": "REVIEW",
                }
            )
            continue
        recipe["environment"] = config["environment"]
        row = {
            "task_id": tid,
            "candidate_pool_id": candidate_id,
            "notebook_id": source["id"],
            **recipe["workflow"],
            "reference": "NOT_RUN",
            "evaluator": "NOT_RUN",
            "solver": "NOT_RUN",
            "acceptance": "PENDING",
            "repair_rounds": repair_rounds,
        }
        rows.append(row)
        phase = "REFERENCE"
        try:
            result = factory.process_task(
                source,
                recipe,
                state_mirror,
                SimpleNamespace(
                    executor=runtime,
                    execution_seconds=20,
                    attempts=1,
                    retry_failed=False,
                    cached_only=True,
                ),
            )
            row["reference"] = result["state"]
            if row["reference"] != "REFERENCE_VALIDATED":
                raise ValueError(result.get("reason", row["reference"]))
            phase = "EXPORT"
            retention.record_outcome(
                candidate_id, route, "REFERENCE_VALIDATED", [],
                task_id=tid, phase="REFERENCE", reference=row["reference"],
            )
            package = out / "package"
            factory.export(
                state_mirror,
                SimpleNamespace(
                    output=package,
                    id=None,
                    task=tid,
                    action="export",
                    incremental=True,
                ),
            )
            ev_dir = out / "evaluator"
            ev_dir.mkdir(exist_ok=True)
            phase = "EVALUATOR"
            stage_g = evaluations.validate_task(package, ev_dir, tid, executor=runtime)
            row["evaluator"] = "PASS" if stage_g["passed"] and stage_g["controls"] == 8 else "FAIL"
            row["stage_g"] = stage_g
            if row["evaluator"] != "PASS":
                raise ValueError("EVALUATOR_CONTROLS_FAILED")
            phase = "EXPORT_VERIFICATION"
            cfg, oracle, location = factory.verified_export(package, tid)
            sig = final.candidate_signature(
                cfg, oracle, (location / "task_instruction.txt").read_text()
            )
            row["dedup_signature"] = {
                field: sig[field]
                for field in ("dataset_hashes", "oracle_fingerprint", "semantic_fingerprint")
            }
            retention.record_outcome(
                candidate_id, route, "STAGE_G_VALIDATED", ["SOLVER_PENDING"],
                task_id=tid, phase="EVALUATOR", controls=stage_g["controls"],
                artifact=str(location.relative_to(out)),
                dedup_signature=row["dedup_signature"],
            )
            if config.get("experimental") and compile_plan is workflow.build:
                phase = "EXPERIMENTAL"
                experimental.extend(
                    workflow.experimental_series(
                        state,
                        out,
                        source,
                        plan,
                        rights,
                        recipe,
                        oracle,
                    )
                )
        except (OSError, KeyError, ValueError, RuntimeError, ArithmeticError,
                subprocess.SubprocessError) as exc:
            flag = {
                "REFERENCE": "REFERENCE_FAILED",
                "EXPORT": "EXPORT_FAILED",
                "EVALUATOR": "EVALUATOR_FAILED",
                "EXPORT_VERIFICATION": "EXPORT_FAILED",
                "EXPERIMENTAL": "EXPERIMENTAL_FOLLOWUP_FAILED",
            }[phase]
            if phase == "EXPORT_VERIFICATION":
                row["evaluator"] = "FAIL"
            retention.record_outcome(
                candidate_id, route,
                "STAGE_G_VALIDATED" if phase == "EXPERIMENTAL"
                else "REFERENCE_VALIDATED" if row["reference"] == "REFERENCE_VALIDATED"
                else "CANDIDATE_GENERATED",
                [flag, "NEEDS_REPAIR"], task_id=tid, phase=phase, reason=str(exc)[:300],
            )
            failures.append(
                {
                    "category": "REFERENCE_OR_EVALUATOR_FAILURE",
                    "detail": str(exc)[:300],
                    "task_id": tid,
                    "disposition": "REVIEW",
                }
            )
    usage = resource.getrusage(resource.RUSAGE_SELF)
    evidence = [p for p in out.rglob("*.json") if p.name in EVIDENCE_FILES and not p.is_symlink()]
    evidence.extend(retention.directory.glob("*.json"))
    atomic_json(
        out / "result.json",
        {
            "source_key": key,
            "notebook_id": source["id"],
            "repair_rounds": repair_rounds,
            "experimental": experimental,
            "candidates": rows,
            "failures": failures,
            "model_synthesis": model_stats,
            "kuma_synthesis": kuma_stats,
            "files": manifest(out, evidence),
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "cpu_seconds": round(usage.ru_utime + usage.ru_stime - cpu.ru_utime - cpu.ru_stime, 3),
            "worker_peak_rss_kib": usage.ru_maxrss,
            "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        },
    )


def slurm(command, *args):
    result = subprocess.run(
        [command, *args],
        check=True,
        text=True,
        capture_output=True,
        timeout=20,
    )
    return result.stdout.strip()


def reconcile(name):
    jobs = slurm("squeue", "--noheader", "--name", name, "--format=%A").splitlines()
    if len(jobs) > 1 or any(not re.fullmatch(r"[0-9]+", job) for job in jobs):
        raise ValueError("Unable to establish unique active Slurm job ownership")
    return jobs[0] if jobs else None


def submit(run, config):
    checkpoint = run / "submission.json"
    with _CampaignLock(RUNS / "submission"):
        previous = read_optional(checkpoint, {"launches": []})
        name = "sna-" + sha(str(run).encode())[:16]
        if job := reconcile(name):
            if not previous["launches"] or previous["launches"][-1].get("job_id") != job:
                previous["launches"].append({"job_id": job, "status": "ADOPTED_FROM_SLURM"})
                previous.pop("pending", None)
                atomic_json(checkpoint, previous)
            return job
        if previous.get("pending"):
            rows = slurm(
                "sacct",
                "--noheader",
                "--allocations",
                "--parsable2",
                "--name",
                name,
                "--starttime",
                previous["pending"],
                "--format=JobIDRaw,State",
            ).splitlines()
            known = {entry.get("job_id") for entry in previous["launches"]}
            matches = [row.split("|", 1)[0] for row in rows if row.split("|", 1)[0] not in known]
            if len(matches) != 1 or not matches[0].isdigit():
                raise ValueError("Previous submission outcome unresolved in Slurm accounting")
            previous["launches"].append({"job_id": matches[0], "status": "ADOPTED_FROM_SACCT"})
            previous.pop("pending")
            atomic_json(checkpoint, previous)
            return matches[0]
        deployment = config["deployment"]
        export = slurm_export_option(campaign_model_config(config))
        db = read_optional(run / "checkpoint.json", {})
        remaining = db.get("deadline_epoch", time.time() + config["hours"] * 3600) - time.time()
        if remaining <= 0:
            raise ValueError("Campaign time budget exhausted")
        (run / "stop.json").unlink(missing_ok=True)
        (run / "coordinator-finished.json").unlink(missing_ok=True)
        call = shlex.join(
            [
                "env",
                f"PRODUCTION_PYTHON={sys.executable}",
                "./production.sh",
                "_coordinate",
                "--campaign",
                run.name,
            ]
        )
        previous["pending"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        atomic_json(checkpoint, previous)
        try:
            reply = slurm(
                "sbatch",
                "--parsable",
                export,
                f"--account={SCITAS_ACCOUNT}",
                f"--partition={deployment['partition']}",
                f"--job-name={name}",
                f"--time={math.ceil(remaining / 60)}",
                f"--cpus-per-task={config['workers']}",
                f"--mem={deployment['memory']}",
                f"--chdir={ROOT}",
                f"--output={run}/slurm-%j.log",
                f"--wrap={call}",
            )
        except subprocess.CalledProcessError:
            previous.pop("pending")
            atomic_json(checkpoint, previous)
            raise
        job = reply.split(";", 1)[0]
        if not job.isdigit():
            raise ValueError("Unexpected Slurm response. Reconcile before resubmitting.")
        previous["launches"].append({"job_id": job, "status": "SUBMITTED"})
        previous.pop("pending")
        atomic_json(checkpoint, previous)
        return job


def summarize(run, db, config, supply, status, started, elapsed):
    baseline = config["accepted_ids"]
    ledger_data = read(DEFAULT_LEDGER)
    ledger = accepted(ledger_data)
    if not set(baseline) <= ledger:
        raise ValueError("Historical accepted IDs missing from authoritative ledger")
    tasks = {}
    fields = ("dataset_hashes", "oracle_fingerprint", "semantic_fingerprint")
    signatures = {
        recipe_key({f: record[f] for f in fields}): record["task_id"]
        for record in ledger_data["tasks"]
        if all(f in record for f in fields)
    }
    for tid, signature in config.get("prevalidated_signatures", {}).items():
        signatures.setdefault(recipe_key(signature), tid)
    repairs = {}
    experimental = {}
    for entry in db["imports"].values():
        result = entry["result"]
        nid = result["notebook_id"]
        repairs[nid] = max(repairs.get(nid, 0), result.get("repair_rounds", 0))
        for draft in result.get("experimental", []):
            experimental[draft["task_id"]] = draft
        for item in result["candidates"]:
            tid = item["task_id"]
            if tid in tasks:
                continue
            task = dict(item)
            if isinstance(task.get("dedup_signature"), dict):
                key = recipe_key(task["dedup_signature"])
                if key in signatures:
                    task["duplicate_of"] = signatures[key]
                else:
                    signatures[key] = tid
            tasks[tid] = task
    model = read_optional(run / "advice/gpu-status.json", {"status": "NOT_RUN"})
    model_config = campaign_model_config(config)
    synthesis_budget = read_optional(run / "model-synthesis-cache/model-budget.json", {})
    synthesis_calls = len(synthesis_budget.get("calls", []))
    synthesis_results = [
        entry["result"].get("model_synthesis", {})
        for entry in db["imports"].values()
        if entry["result"].get("model_synthesis")
    ]
    synthesis_prompt_tokens = [
        row["prompt_tokens"] for row in synthesis_results if type(row.get("prompt_tokens")) is int
    ]
    synthesis_completion_tokens = [
        row["completion_tokens"]
        for row in synthesis_results
        if type(row.get("completion_tokens")) is int
    ]
    report = {
        "status": status,
        "profile": config["profile"],
        "mode": config["mode"],
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "accepted_total": len(ledger),
        "historical_accepted_ids_preserved": len(baseline),
        "stages": {
            **supply,
            "sources_processed": len({e["result"]["notebook_id"] for e in db["imports"].values()}),
            "generated": len(tasks),
            "reference_validated": sum(
                t["reference"] == "REFERENCE_VALIDATED" for t in tasks.values()
            ),
            "evaluator_validated": sum(t["evaluator"] == "PASS" for t in tasks.values()),
            "deduplicated": sum("duplicate_of" in t for t in tasks.values()),
            "stage_h_queued": sum(
                t["evaluator"] == "PASS"
                and "duplicate_of" not in t
                and t["task_id"] not in ledger
                and t.get("source_evidence_type") != "SYNTHETIC"
                for t in tasks.values()
            ),
            "independently_solved": "NOT_RUN",
            "newly_accepted": len(set(tasks) & ledger - set(baseline)),
            "repair_rounds": sum(repairs.values()),
            "gpu_assisted_stage_g": sum(
                t.get("via_kuma_advice") is True
                and t["evaluator"] == "PASS"
                and "duplicate_of" not in t
                for t in tasks.values()
            ),
            "kuma_synthesis_stage_g": sum(
                t.get("model_provider") == "kuma_local"
                and t["evaluator"] == "PASS"
                and "duplicate_of" not in t
                for t in tasks.values()
            ),
        },
        "acceptance_target": config["target"],
        "external_inference_requests": synthesis_calls,
        "external_inference_budget": (
            {
                "provider": model_config["provider"],
                "model": model_config["model"],
                "max_requests": model_config["max_requests"],
                "max_tokens_per_request": model_config["max_tokens"],
                "max_total_output_tokens": model_config["max_total_output_tokens"],
                "max_context_bytes_per_request": model_config["max_context_bytes"],
                "source_scope_sha256": model_config["source_scope_sha256"],
                "status": "NOT_RUN" if synthesis_calls == 0 else "INFERENCE_ATTEMPTED",
                "token_usage": {
                    "prompt": sum(synthesis_prompt_tokens)
                    if synthesis_prompt_tokens
                    else "NOT_REPORTED",
                    "completion": sum(synthesis_completion_tokens)
                    if synthesis_completion_tokens
                    else "NOT_REPORTED",
                },
            }
            if model_config
            else {"status": "NOT_CONFIGURED"}
        ),
        "experimental_categories": {
            category: sum(d["category"] == category for d in experimental.values())
            if config.get("experimental")
            else "NOT_RUN"
            for category in ("Completion", "Correction")
        },
        "failures": dict(
            Counter(
                f["category"]
                for entry in db["imports"].values()
                for f in entry["result"]["failures"]
            )
        ),
        "resources": {
            "configured_cpu_workers": config["workers"],
            "worker_cpu_seconds": round(
                sum(entry["result"].get("cpu_seconds", 0) for entry in db["imports"].values()), 3
            ),
            "allocator_accounting": "NOT_RUN" if config["profile"] == "local" else "SEE_SACCT",
            "coordinator_elapsed_seconds": round(elapsed + time.monotonic() - started, 3),
            "kuma_gpu": model,
        },
        "tasks": [tasks[t] for t in sorted(tasks)],
        "experimental_drafts": [experimental[k] for k in sorted(experimental)],
    }
    atomic_json(run / "report.json", report)
    return report


def coordinate(run, config):
    from scripts import zenodo_factory_final as final
    from scripts.zenodo_import_recovered import import_recovered

    with _CampaignLock(RUNS / "controller"), _CampaignLock(run / "coordinator"):
        if config["execution_identity"]["code"] != code_signature():
            raise ValueError(
                "Deployment code changed. Preserve this campaign and use a new campaign."
            )
        if config["environment"]["oracle"] != versions():
            raise ValueError("Oracle runtime changed since campaign configuration")
        if model_config := campaign_model_config(config):
            if not os.environ.get(model_config["api_key_env"]):
                raise ValueError("Approved Swiss AI synthesis credential is unavailable")
            initialize_model_synthesis(run, config)
        db_path = run / "checkpoint.json"
        db = read_optional(db_path, {"imports": {}, "attempts": {}, "elapsed_seconds": 0.0})
        started = time.monotonic()
        initial_elapsed = db["elapsed_seconds"]
        deadline = db.setdefault("deadline_epoch", time.time() + config["hours"] * 3600)
        atomic_json(db_path, db)
        state = Path(config["deployment"]["state"])
        if (run / "stop.json").exists():
            return summarize(run, db, config, {}, "STOPPED", started, initial_elapsed)
        if config["profile"] == "scitas":
            try:
                runtime = executor.assessed_apptainer(run, config["deployment"]["apptainer"])
            except (ValueError, OSError, subprocess.SubprocessError) as exc:
                atomic_json(
                    run / "isolation-probe.json",
                    {
                        "status": "BLOCKED",
                        "reason": str(exc),
                        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
                    },
                )
                summarize(run, db, config, {}, "BLOCKED_ISOLATION", started, initial_elapsed)
                raise
            atomic_json(run / "isolation-probe.json", runtime.probe)
        else:
            runtime = executor.trusted_python()
        existing = {
            tid for p in final.discover_packages().values() for tid in read(p / "candidates.json")
        }
        existing.update(config["accepted_ids"])
        existing.update(config.get("prevalidated_ids", []))
        status = "SUPPLY_EXHAUSTED"
        idle_since = time.monotonic()
        supply = {}
        with ProcessPoolExecutor(max_workers=config["workers"]) as pool:
            while time.time() < deadline:
                if folder := config["deployment"].get("intake_directory"):
                    directory = Path(folder)
                    intake = db.setdefault("intake", {})
                    for path in sorted(directory.glob("*.approved.json")):
                        if path.is_symlink() or path.stat().st_size > 1_000_000:
                            continue
                        digest = sha(path.read_bytes())
                        if digest not in intake:
                            try:
                                intake[digest] = import_recovered(
                                    path,
                                    state,
                                    dry_run=False,
                                    intake_root=directory,
                                )
                            except (ValueError, OSError) as exc:
                                intake[digest] = {"error": type(exc).__name__, "file": path.name}
                    atomic_json(run / "intake.json", intake)
                    atomic_json(db_path, db)
                rights = load_rights(state, config["deployment"].get("rights", []))
                supply, sources = inventory(state, rights)
                queue = []
                for nid, (source, receipts) in sources.items():
                    if config["ids"] and nid not in config["ids"]:
                        continue
                    advice = advice_for(source, config)
                    if advice[0]:
                        digests = [r["sha256"] for r in advice[0]]
                        pins = db.setdefault("advisory_pins", {})
                        pinned = pins.get(source["sha256"], [])
                        if digests[: len(pinned)] != pinned:
                            raise ValueError("An imported advisory response was modified")
                        pins[source["sha256"]] = digests
                    identity = [source_key(source, receipts, config), advice]
                    kuma_digest, kuma_reply = kuma_synthesis_reply(source, config)
                    if kuma_digest:
                        pins = db.setdefault("kuma_synthesis_pins", {})
                        if pins.setdefault(source["sha256"], kuma_digest) != kuma_digest:
                            raise ValueError("An imported Kuma synthesis response was modified")
                    if kuma_synthesis_scope(source, config) is not None:
                        identity.append(kuma_digest)
                    key = recipe_key(identity)
                    if key not in db["imports"]:
                        queue.append((key, source, receipts, advice, kuma_reply))
                atomic_json(
                    run / "queue.json",
                    [
                        {"source_key": key, "notebook_id": source["id"]}
                        for key, source, *_ in queue
                    ],
                )
                if (run / "stop.json").exists():
                    status = "STOPPED"
                    break
                if len(accepted(read(DEFAULT_LEDGER))) >= config["target"]:
                    status = "TARGET_REACHED"
                    break
                pending = []
                for key, source, receipts, advice, kuma_reply in queue:
                    prior = db["attempts"].get(key, {})
                    attempts = prior.get("attempts", 0)
                    path = run / "workers" / key / f"attempt-{attempts}" / "result.json"
                    if path.is_file():
                        import_result(db, key, path, run / "candidate-pool")
                    elif time.time() < prior.get("retry_after", 0):
                        continue
                    elif attempts >= 3:
                        report_failure(run, key, source, prior.get("reason", "Interruption"))
                        import_result(db, key, run / "workers" / key / "result.json")
                    else:
                        pending.append((key, source, receipts, advice, kuma_reply))
                if not pending:
                    atomic_json(db_path, db)
                    max_idle = config["deployment"].get("intake_wait_seconds", 0)
                    from scripts.hpc.scitas_advisory_queue import outstanding

                    pending_advice = outstanding(run / "advice", config.get("paired_advisor"))
                    if (
                        not pending_advice
                        and time.monotonic() - idle_since >= max_idle
                        and not any(key not in db["imports"] for key, *_ in queue)
                    ):
                        break
                    time.sleep(1)
                    continue
                idle_since = time.monotonic()
                jobs = []
                for key, source, receipts, advice, kuma_reply in pending[: config["workers"]]:
                    attempts = db["attempts"].get(key, {}).get("attempts", 0) + 1
                    db["attempts"][key] = {
                        "attempts": attempts,
                        "retry_after": time.time() + 2**attempts,
                    }
                    jobs.append((key, source, receipts, attempts, advice, kuma_reply))
                existing.update(
                    row["task_id"]
                    for entry in db["imports"].values()
                    for row in entry["result"]["candidates"]
                    if row["evaluator"] == "PASS"
                )
                atomic_json(db_path, db)
                futures = {
                    key: pool.submit(
                        worker,
                        state,
                        run / "workers" / key / f"attempt-{attempts}",
                        key,
                        source,
                        receipts,
                        runtime,
                        config,
                        existing,
                        advice,
                        kuma_reply,
                    )
                    for key, source, receipts, attempts, advice, kuma_reply in jobs
                }
                for key, source, _, attempts, _, _ in jobs:
                    folder = run / "workers" / key
                    path = folder / f"attempt-{attempts}/result.json"
                    try:
                        futures[key].result()
                        import_result(db, key, path, run / "candidate-pool")
                    except (
                        ValueError, OSError, RuntimeError, TypeError, KeyError, ImportError
                    ) as exc:
                        if not path.is_file():
                            ingest_worker(run / "candidate-pool", path.parent)
                        db["attempts"][key]["reason"] = type(exc).__name__
                        if attempts == 3:
                            report_failure(run, key, source, type(exc).__name__)
                            import_result(db, key, folder / "result.json")
                db["elapsed_seconds"] = round(initial_elapsed + time.monotonic() - started, 3)
                atomic_json(db_path, db)
                summarize(run, db, config, supply, "RUNNING", started, initial_elapsed)
            else:
                status = "TIME_LIMIT"
        db["elapsed_seconds"] = round(initial_elapsed + time.monotonic() - started, 3)
        atomic_json(db_path, db)
        report = summarize(run, db, config, supply, status, started, initial_elapsed)
        atomic_json(
            run / "review-queue.json",
            [
                {"notebook_id": entry["result"]["notebook_id"], **failure}
                for entry in db["imports"].values()
                for failure in entry["result"]["failures"]
            ],
        )
        return report


def report_failure(run, key, source, reason):
    path = run / "workers" / key / "result.json"
    if not path.exists():
        atomic_json(
            path,
            {
                "source_key": key,
                "notebook_id": source["id"],
                "candidates": [],
                "failures": [
                    {"category": "WORKER_FAILED", "detail": reason, "disposition": "REVIEW"}
                ],
            },
        )


def private_path(path):
    path = Path(path).resolve()
    if ROOT not in path.parents:
        raise ValueError("Choose a path inside the production checkout")
    return path


def scitas_targets():
    return {cluster: f"{SCITAS_USERNAME}@{host}" for cluster, host in SCITAS_HOSTS.items()}


def on_jed():
    return (
        socket.gethostname().split(".", 1)[0].lower().startswith("jed")
        or os.environ.get("SLURM_CLUSTER_NAME") == "jed"
    ) and pwd.getpwuid(os.geteuid()).pw_name == SCITAS_USERNAME


def doctor():
    import importlib.util

    access = {}
    for host in SCITAS_HOSTS.values():
        try:
            socket.getaddrinfo(host, 22, type=socket.SOCK_STREAM)
            access[host] = "DNS_RESOLVED"
        except socket.gaierror:
            access[host] = "DNS_UNAVAILABLE"
    return {
        "python": sys.version.split()[0],
        "commands": {
            cmd: bool(shutil.which(cmd))
            for cmd in ("sbatch", "sacct", "apptainer", "docker", "nvidia-smi")
        },
        "modules": {
            module: importlib.util.find_spec(module) is not None
            for module in (
                "pandas",
                "numpy",
                "openpyxl",
                "torch",
                "transformers",
                "vllm",
            )
        },
        "scitas_hosts": access,
        "scitas_ssh_targets": scitas_targets(),
        "scitas_account": SCITAS_ACCOUNT,
        "on_jed_frontend": on_jed(),
        "solver_access": "NOT_RUN",
    }


def deployment(args):
    state = private_path(args.state)
    rights = [str(private_path(p)) for p in args.rights]
    if not (state / "sources").is_dir() or any(not Path(p).is_file() for p in rights):
        raise ValueError("Deploy the approved factory source cache and rights files first")
    supply, eligible = inventory(state, load_rights(state, rights))
    if not supply["eligible_for_extraction"]:
        raise ValueError("No eligible cached sources found")
    config = {
        "profile": args.profile,
        "state": str(state),
        "rights": rights,
        "inventory": supply,
        "code_sha256": code_signature(),
        "runtime": versions(),
        "partition": "academic",
        "memory": "4G",
        "intake_wait_seconds": args.intake_wait_seconds,
        "intake_directory": str(private_path(args.intake_directory))
        if args.intake_directory
        else None,
        "storage": {
            "checkout": str(ROOT),
            "free_bytes": shutil.disk_usage(state).free,
            "kuma_visibility": "NOT_RUN",
        },
    }
    if args.profile == "scitas":
        if not on_jed() or not all(shutil.which(cmd) for cmd in ("sbatch", "squeue", "sacct")):
            raise ValueError(f"Use setup as {scitas_targets()['jed']} with Slurm available")
        if not args.policy:
            raise ValueError("Use --policy with an approved local SIF and runtime configuration")
        policy = read(private_path(args.policy))
        if not policy.get("deployment_approval_reference"):
            raise ValueError("Missing compute/storage and data deployment approval reference")
        if model_synthesis := approved_model_synthesis(policy, eligible):
            config["model_synthesis"] = model_synthesis
        apptainer = policy["apptainer"]
        if not apptainer.get("isolation_approval_reference"):
            raise ValueError("Missing Apptainer isolation approval reference")
        image = Path(apptainer["image"])
        if not image.is_absolute() or not image.is_file():
            raise ValueError("Staged SCITAS Apptainer SIF is unavailable")
        config["scitas"] = {
            "username": SCITAS_USERNAME,
            "targets": scitas_targets(),
            "account": SCITAS_ACCOUNT,
        }
        config["apptainer"] = apptainer
        config["deployment_approval_reference"] = policy["deployment_approval_reference"]
        config["isolation_assessment"] = "QUEUED_ON_COMPUTE_NODE"
        if advice := policy.get("advice"):
            if not advice.get("approval_reference") or not all(
                re.fullmatch(r"[a-f0-9]{64}", value) for value in advice["notebook_sha256"]
            ):
                raise ValueError("Advisory requests need approved source notebook hashes")
            config["advice"] = {**advice, "directory": str(private_path(advice["directory"]))}
    atomic_json(RUNS / f"deployment-{args.profile}.json", config)
    return config


def create_campaign(args, mode):
    file = RUNS / f"deployment-{args.profile}.json"
    if not file.is_file():
        raise ValueError(f"Run production.sh setup --profile {args.profile} first")
    deploy = read(file)
    if deploy["code_sha256"] != code_signature():
        raise ValueError("Deployment code changed. Run setup for the new revision.")
    if mode == "run":
        pilot = read_optional(RUNS / "scitas-pilot/report.json", {})
        successful = {t["notebook_id"] for t in pilot.get("tasks", []) if t["evaluator"] == "PASS"}
        pilot_config = read_optional(RUNS / "scitas-pilot/config.json", {})
        if (
            pilot.get("status") != "SUPPLY_EXHAUSTED"
            or pilot.get("profile") != "scitas"
            or not pilot.get("slurm_job_id")
            or len(successful) < 2
            or pilot_config.get("deployment") != deploy
        ):
            raise ValueError("Run requires Stage G passes on two sources in the current Jed pilot")
        job = pilot["slurm_job_id"]
        accounting = slurm(
            "sacct",
            "--jobs",
            job,
            "--allocations",
            "--noheader",
            "--parsable2",
            "--format=JobIDRaw,State",
        ).splitlines()
        if f"{job}|COMPLETED" not in accounting:
            raise ValueError("The Jed pilot Slurm allocation is not confirmed complete")
    ids = args.ids or (PILOT_IDS if mode == "pilot" else [])
    return {
        "profile": args.profile,
        "mode": mode,
        "deployment": deploy,
        "hours": args.hours,
        "target": args.target,
        "workers": args.workers,
        "ids": ids,
        "accepted_ids": sorted(accepted(read(DEFAULT_LEDGER))),
        "experimental": getattr(args, "experimental", False),
        "execution_identity": {
            "code": code_signature(),
            "mode": args.profile,
            "experimental": getattr(args, "experimental", False),
            "versions": versions(),
            "apptainer": deploy.get("apptainer"),
        },
        "environment": {
            "reference": "pinned SIF" if args.profile == "scitas" else sys.version,
            "oracle": versions(),
            "apptainer": deploy.get("apptainer"),
        },
    }


def collect(run, destination):
    destination = private_path(destination)
    if destination.is_relative_to(run) or run.is_relative_to(destination):
        raise ValueError("Collection destination must be outside the campaign directory")
    db = read(run / "checkpoint.json")
    approved = [
        p
        for p in (
            run / "report.json",
            run / "review-queue.json",
            run / "isolation-probe.json",
            run / "submission.json",
            run / "queue.json",
            run / "intake.json",
            run / "advice/gpu-status.json",
            run / "gpu-submission.json",
        )
        if p.is_file()
    ]
    synthesis_cache = run / "model-synthesis-cache"
    approved.extend(
        p
        for p in (
            synthesis_cache / "approved-policy.json",
            synthesis_cache / "model-budget-ceiling",
            synthesis_cache / "model-budget.json",
        )
        if p.is_file()
    )
    if synthesis_cache.is_dir():
        approved.extend(
            p
            for p in synthesis_cache.glob("*.json")
            if p.name not in {"approved-policy.json", "model-budget.json"}
        )
    for key, entry in db["imports"].items():
        options = sorted((run / "workers" / key).glob("attempt-*/result.json"))
        fallback = run / "workers" / key / "result.json"
        if fallback.is_file():
            options.append(fallback)
        matches = [p for p in options if sha(p.read_bytes()) == entry["sha256"]]
        if len(matches) != 1:
            raise ValueError(f"Unable to find unique imported worker result {key}")
        result = matches[0]
        files = entry["result"].get("files", {})
        verify_manifest(result.parent, files)
        approved.extend([result, *(result.parent / path for path in files)])
    snapshot = manifest(run, approved)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in snapshot:
        out = destination / name
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(run / name, out)
    verify_manifest(destination, snapshot)
    atomic_json(destination / "sha256.json", snapshot)
    return {"status": "COLLECTED", "files": len(snapshot), "destination": str(destination)}


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    verify = commands.add_parser("verify-collection")
    verify.add_argument("directory", type=Path)
    setup = commands.add_parser("setup")
    setup.add_argument("--profile", choices=("local", "scitas"), default="scitas")
    setup.add_argument("--state", type=Path, default=DEFAULT_STATE)
    setup.add_argument("--rights", type=Path, nargs="*", default=[])
    setup.add_argument("--policy", type=Path)
    setup.add_argument("--intake-directory", type=Path)
    setup.add_argument("--intake-wait-seconds", type=int, choices=range(61), default=0)
    for name in ("pilot", "run", "status", "report", "stop", "resume", "collect", "_coordinate"):
        p = commands.add_parser(name)
        p.add_argument("--campaign")
        if name in ("pilot", "run"):
            p.add_argument(
                "--profile",
                choices=("scitas", "local") if name == "pilot" else ("scitas",),
                default="scitas",
            )
            p.add_argument("--hours", type=float, default=0.1 if name == "pilot" else 24)
            p.add_argument("--target", type=int, default=1000)
            p.add_argument("--workers", type=int, choices=range(1, MAX_JED_WORKERS + 1), default=2)
            p.add_argument("--ids", nargs="+", type=int)
            if name == "pilot":
                p.add_argument("--experimental", action="store_true")
        if name == "collect":
            p.add_argument("--destination", type=Path, required=True)
    return cli


def command(args):
    if args.command == "doctor":
        return doctor()
    if args.command == "setup":
        return deployment(args)
    if args.command == "verify-collection":
        folder = private_path(args.directory)
        entries = read(folder / "sha256.json")
        verify_manifest(folder, entries)
        return {"status": "VERIFIED", "files": len(entries)}
    name = args.campaign
    if name is None and args.command == "pilot":
        name = f"{args.profile}-pilot"
    name = name or "campaign"
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name):
        raise ValueError("Campaign name must contain only lowercase letters, digits and hyphens")
    run = private_path(RUNS / name)
    config_path = run / "config.json"
    if args.command in ("pilot", "run"):
        if not 0 < args.hours <= MAX_CAMPAIGN_HOURS or not 1 <= args.target <= 10_000:
            raise ValueError("Hours must be in (0, 72] and target in [1, 10000]")
        if args.command == "pilot" and (args.hours > 1 / 6 or len(set(args.ids or PILOT_IDS)) > 8):
            raise ValueError("Pilot limit is ten minutes and eight sources")
        if args.profile == "scitas" and not on_jed():
            raise ValueError("Submit SCITAS work from the Jed frontend")
        config = create_campaign(args, args.command)
        with _CampaignLock(run / "configure"):
            if config_path.exists() and read(config_path) != config:
                raise ValueError("Campaign already exists with different configuration")
            if not config_path.exists():
                atomic_json(config_path, config)
        if config["profile"] == "local":
            return coordinate(run, config)
        return {"status": "SUBMITTED", "job_id": submit(run, config), "campaign": name}
    config = read(config_path)
    if args.command == "_coordinate":
        if config["profile"] != "scitas" or not os.environ.get("SLURM_JOB_ID"):
            raise ValueError("The SCITAS coordinator requires Slurm job ownership")
        try:
            return coordinate(run, config)
        finally:
            if config.get("paired_advisor"):
                atomic_json(
                    run / "coordinator-finished.json",
                    {
                        "job_id": os.environ.get("SLURM_JOB_ID"),
                        "time": time.time(),
                    },
                )
    if args.command == "stop":
        atomic_json(run / "stop.json", {"requested_at": time.time()})
        return {"status": "STOP_REQUESTED", "campaign": name}
    if args.command == "resume":
        if config["profile"] == "scitas":
            if not on_jed():
                raise ValueError("Resume SCITAS work from the Jed frontend")
            job = submit(run, config)
            return {"status": "SUBMITTED_OR_ACTIVE", "job_id": job, "campaign": name}
        (run / "stop.json").unlink(missing_ok=True)
        return coordinate(run, config)
    if args.command == "collect":
        with _CampaignLock(run / "coordinator"):
            return collect(run, args.destination)
    report = read_optional(run / "report.json", {"status": "NOT_RUN"})
    report["submission"] = read_optional(run / "submission.json", {})
    if config["profile"] == "scitas" and on_jed() and report["submission"].get("launches"):
        job = report["submission"]["launches"][-1]["job_id"]
        report["slurm_accounting"] = slurm(
            "sacct",
            "--jobs",
            job,
            "--parsable2",
            "--format=JobID,State,Elapsed,AllocCPUS,TotalCPU,MaxRSS,ExitCode",
        ).splitlines()
    if args.command == "status":
        report.pop("tasks", None)
    return report


def main():
    os.umask(0o077)
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    args = parser().parse_args()
    try:
        print(json.dumps(command(args), indent=2))
    except (ValueError, OSError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
