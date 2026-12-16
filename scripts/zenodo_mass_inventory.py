"""Reconcile the original Zenodo notebook catalog and inspect its local shard."""

from __future__ import annotations

import argparse
import os
import re
import resource
import time
import warnings
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from scripts import zenodo_candidate_pool as candidate_pool
from scripts import zenodo_factory_analysis as analysis
from scripts import zenodo_factory_final as final
from scripts import zenodo_scitas as scitas
from scripts import zenodo_task_factory as factory
from scripts.hpc import scitas_record_intake
from scripts.hpc import scitas_supply as supply
from scripts.hpc.scitas_intake import CREDENTIAL
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_factory_recipes import task_identity

ROOT = factory.ROOT
OUTPUT = ROOT / ".local/mass-candidate-1000-01"
CACHE_ROOTS = [scitas.DEFAULT_STATE, factory.DEFAULT]
PILOT_CACHE = ROOT / "data/raw/zenodo-d3-candidates"
CATALOG_ORIGIN = "804a996"
CATALOG_BASELINE = "53a423f33bd0f15fdfa0a5f55d0c83cb11d57d31598b904f927ab936d8e82762"
HANDOFF = ROOT / ".local/intake12-team-delivery/consolidated-dashboard.json"
STAGE_G = HANDOFF.parent / "team-curator/stage-g"
RIGHTS_SCOPE = ROOT / ".local/intake-11/source-scope.json"
DIGEST = re.compile(r"[a-f0-9]{64}")
SOURCE_BYTES = 8_000_000


def location(path):
    return str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)


def identity(row):
    return factory.source_key(row["repo"], row["commit"], row["path"])


def checked_blob(path, digest, size):
    if (
        not DIGEST.fullmatch(digest)
        or path.is_symlink()
        or path.stat().st_size != size
        or not 0 < size <= SOURCE_BYTES
    ):
        raise ValueError("INVALID_NOTEBOOK_CACHE")
    raw = path.read_bytes()
    if len(raw) != size or factory.batch.sha(raw) != digest:
        raise ValueError("INVALID_NOTEBOOK_CACHE")
    return raw


def inspect_receipts(catalog, caches, pilot_receipts):
    receipts = defaultdict(list)
    for cache in caches:
        for path in sorted((cache / "sources").glob("*.json")):
            if not path.stem.isdecimal() or int(path.stem) not in catalog:
                continue
            nid = int(path.stem)
            evidence = {"receipt": location(path), "cache": cache, "kind": "FACTORY"}
            receipts[nid].append(evidence)
            try:
                source = factory.read(path)
                if source["id"] != nid or identity(source) != identity(catalog[nid]):
                    raise ValueError("PINNED_SOURCE_IDENTITY_MISMATCH")
                if source["state"] != "SOURCE_ACQUIRED":
                    evidence.update(status=source["state"], reason=source.get("reason"))
                    continue
                digest = source["sha256"]
                blob = cache / "notebooks" / f"{digest}.ipynb"
                checked_blob(blob, digest, source["bytes"])
                evidence.update(status="VERIFIED_LOCAL", source=source, blob=blob, sha256=digest)
                try:
                    supply.code_notice(source, cache)
                    evidence["code_rights"] = "PINNED_NOTICE_RECOGNIZED"
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    evidence["code_rights"] = "REVIEW_NEEDED"
            except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
                evidence.update(status="CACHE_INVALID", reason=type(exc).__name__)
    for path in pilot_receipts:
        row = factory.read(path)
        nid = row["id"]
        if nid not in catalog or row["source_status"] != "PINNED_VERIFIED":
            continue
        source = catalog[nid]
        url = supply.pinned_url(source, source["path"])
        # Archived receipts preserve the repository's original capitalization.
        tail = "/" + quote(source["path"], safe="/")
        if row["source_url"].removesuffix(tail).casefold() != url.removesuffix(
            tail
        ).casefold() or not row["source_url"].endswith(tail):
            receipts[nid].append({"receipt": location(path), "status": "SOURCE_PIN_MISMATCH"})
            continue
        evidence = {"receipt": location(path), "kind": "PILOT"}
        receipts[nid].append(evidence)
        try:
            blob = path.parent / "original.ipynb"
            digest = row["source_sha256"]
            checked_blob(blob, digest, row["bytes"])
            notice = path.parent / "LICENSE.upstream"
            rights = (
                row["license_status"] == "PINNED_VERIFIED"
                and bool(row["license_spdx"])
                and factory.batch.sha(notice.read_bytes()) == row["license_sha256"]
            )
            evidence.update(
                status="VERIFIED_LOCAL",
                sha256=digest,
                source=source,
                blob=blob,
                code_rights="PINNED_NOTICE_RECOGNIZED" if rights else "REVIEW_NEEDED",
            )
        except (OSError, ValueError, TypeError, KeyError) as exc:
            evidence.update(status="CACHE_INVALID", reason=type(exc).__name__)
    return receipts


def reconcile(catalog_path, caches, pilot_receipts, prior, remote_ids, admitted=None):
    """Return complete metadata dispositions and the checksum-verified local assignment."""
    raw = catalog_path.read_bytes()
    doc = factory.batch.parse_json(raw)
    catalog = {row["notebook_id"]: factory.normalized_row(row) for row in doc["notebooks"]}
    if len(catalog) != len(doc["notebooks"]) or len(catalog) != doc["notebook_count"]:
        raise ValueError("Catalog contains inconsistent source identifiers or counts")
    receipts = inspect_receipts(catalog, caches, pilot_receipts)
    admitted = admitted or {}
    selected = {}
    for nid, evidence in receipts.items():
        valid = [item for item in evidence if item["status"] == "VERIFIED_LOCAL"]
        if len({item["sha256"] for item in valid}) > 1:
            continue
        if valid:
            selected[nid] = min(
                valid,
                key=lambda item: (
                    item.get("code_rights") != "PINNED_NOTICE_RECOGNIZED",
                    item.get("cache") != admitted.get(nid, (None, []))[0],
                ),
            )
    keys, contents, duplicates = {}, {}, {}
    for nid, row in sorted(
        catalog.items(),
        key=lambda item: (
            item[0] not in remote_ids,
            item[0] not in selected,
            not bool(prior.get(item[0])),
            item[0] not in admitted,
            item[0],
        ),
    ):
        key = identity(row)
        digest = selected.get(nid, {}).get("sha256")
        duplicate = (keys.get(key) if row["supported"] else None) or contents.get(digest)
        if duplicate:
            duplicates[nid] = duplicate
        else:
            if row["supported"]:
                keys[key] = nid
            if digest:
                contents[digest] = nid
    work, rows = {}, []
    for nid, item in sorted(catalog.items()):
        source = selected.get(nid)
        evidence = receipts.get(nid, [])
        known = prior.get(nid, [])
        rights_cache, rights = admitted.get(nid, (None, []))
        flags = []
        if source:
            acquisition = "VERIFIED_LOCAL"
        elif any(row["status"] == "VERIFIED_LOCAL" for row in evidence):
            acquisition = "PINNED_BYTES_CONFLICT"
        elif any(row["status"] == "CACHE_INVALID" for row in evidence):
            acquisition = "CACHE_INVALID"
        elif evidence:
            acquisition = "PREVIOUS_ATTEMPT_BLOCKED"
        else:
            acquisition = "NOT_RUN"
        code = source.get("code_rights", "NOT_RUN") if source else "NOT_RUN"
        if nid in remote_ids:
            assignment = "REMOTE_RESERVED"
        elif nid in duplicates or code != "PINNED_NOTICE_RECOGNIZED":
            assignment = "UNASSIGNED"
        else:
            assignment = "LOCAL_STATIC"
            work[nid] = source
        if rights and source and source.get("cache") == rights_cache:
            data = "REVIEWED_CACHED_ASSETS"
        else:
            data = "REVIEW_NEEDED" if source else "NOT_RUN"
        if source and code != "PINNED_NOTICE_RECOGNIZED":
            flags.append("CODE_RIGHTS_REVIEW")
        if data == "REVIEW_NEEDED":
            flags.append("DATA_RIGHTS_REVIEW")
        if acquisition in {"CACHE_INVALID", "PINNED_BYTES_CONFLICT"}:
            flags.append(acquisition)
        if nid in duplicates:
            disposition = "DUPLICATE_SOURCE"
        elif known:
            disposition = "ALREADY_PROCESSED_REUSABLE"
        elif not item["supported"]:
            disposition = "WORKFLOW_SUPPORT_NEEDED"
        elif not source:
            disposition = {
                "NOT_RUN": "ACQUISITION_NEEDED",
                "PREVIOUS_ATTEMPT_BLOCKED": "UNAVAILABLE_SOURCE",
            }.get(acquisition, "SOURCE_CACHE_REVIEW_NEEDED")
        elif code != "PINNED_NOTICE_RECOGNIZED" or data == "REVIEW_NEEDED":
            disposition = "RIGHTS_REVIEW_NEEDED"
        else:
            disposition = "ELIGIBLE_NOT_YET_PROCESSED"
        rows.append(
            {
                **item,
                "disposition": disposition,
                "duplicate_of": duplicates.get(nid),
                "acquisition": acquisition,
                "notebook_sha256": source.get("sha256") if source else None,
                "receipts": [
                    {k: row[k] for k in ("receipt", "status", "reason", "sha256") if k in row}
                    for row in evidence
                ],
                "assignment": assignment,
                "local_static": "NOT_RUN",
                "code_rights": code,
                "data_rights": data,
                "permissions": {
                    "local_static_inspection": (
                        "PINNED_CODE_NOTICE" if code == "PINNED_NOTICE_RECOGNIZED" else "REVIEW"
                    ),
                    "local_data_processing": data,
                    "scitas_processing": "VERIFY_APPROVED_CAMPAIGN_SCOPE",
                    "local_model_inference": "VERIFY_APPROVED_MODEL_SCOPE",
                    "external_model_inference": "VERIFY_APPROVED_EXTERNAL_SCOPE",
                    "private_team_redistribution": "VERIFY_ARTIFACT_RIGHTS_AND_TEAM_SCOPE",
                    "public_release": "VERIFY_ARTIFACT_RIGHTS_AND_PUBLICATION_APPROVAL",
                },
                "reviewed_asset_sha256": sorted({row["asset"]["sha256"] for row in rights}),
                "reusable_tasks": known,
                "flags": flags,
            }
        )
    digest = factory.batch.sha(raw)
    result = {
        "evidence_type": doc.get("evidence_type", "SYNTHETIC"),
        "catalog": {
            "path": location(catalog_path),
            "sha256": digest,
            "original_git_commit": CATALOG_ORIGIN if digest == CATALOG_BASELINE else None,
        },
        "sources": rows,
    }
    summarize(result)
    return result, work


def summarize(result):
    rows = result["sources"]
    acquired = [row for row in rows if row["acquisition"] == "VERIFIED_LOCAL"]
    result["counts"] = {
        "original_catalog_entries": len(rows),
        "catalog_screened": len(rows),
        "local_receipt_ids": sum(bool(row["receipts"]) for row in rows),
        "local_files_acquired": len(acquired),
        "unique_local_notebook_hashes": len({row["notebook_sha256"] for row in acquired}),
        "code_notices_recognized": sum(
            row["code_rights"] == "PINNED_NOTICE_RECOGNIZED" for row in rows
        ),
        "admitted_local_scientific_processing": sum(
            row["code_rights"] == "PINNED_NOTICE_RECOGNIZED"
            and row["data_rights"] == "REVIEWED_CACHED_ASSETS"
            for row in rows
        ),
        "rights_review_backlog": sum(
            bool({"CODE_RIGHTS_REVIEW", "DATA_RIGHTS_REVIEW"}.intersection(row["flags"]))
            for row in rows
        ),
        "local_static_processed": sum(row["local_static"] == "PARSED" for row in rows),
        "local_scientific_opportunities": sum(row.get("opportunities", 0) for row in rows),
        "dispositions": dict(sorted(Counter(row["disposition"] for row in rows).items())),
    }


def scan(blob, digest, scratch):
    """Extract code-cell metadata only and keep a source-and-parser-pinned receipt."""
    modules = (analysis.__file__, scitas.static.__file__, scitas.workflow.__file__, __file__)
    parser = factory.recipe_key([scitas.sha(Path(path).read_bytes()) for path in modules])
    checkpoint = scratch / "static" / f"{digest}.{parser[:12]}.json"
    row = {"notebook_sha256": digest, "parser_sha256": parser}
    try:
        raw = checked_blob(blob, digest, blob.stat().st_size)
    except (OSError, ValueError):
        return {**row, "status": "CACHE_INVALID"}
    if CREDENTIAL.search(raw):
        return {**row, "status": "SENSITIVE_CONTENT_REVIEW"}
    if checkpoint.is_file():
        previous = factory.read(checkpoint)
        if all(previous.get(key) == value for key, value in row.items()):
            return previous
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            findings = analysis.inspect_notebook(raw)
            drafts = grounded_drafts(raw, digest)
        keys = ("data_paths", "subtasks", "automatic_proposals", "unparsed_cells", "cell_count")
        row.update(
            status="PARSED",
            **{key: findings[key] for key in keys},
            drafts=drafts,
        )
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        row.update(status="STATIC_PARSE_FAILED", reason=type(exc).__name__)
    factory.atomic_json(checkpoint, row)
    return row


def discover_workflows(raw):
    plans = scitas.workflow.discover(raw)
    fallback = {
        kind
        for marker, kind in {b"wide_to_long": "joined", b"groupby": "group_count"}.items()
        if marker in raw
    }
    if fallback:
        for plan in scitas.workflow.discover(raw, allow_display=True):
            if plan["ir"][0] in fallback and plan not in plans:
                plans.append(plan)
    return plans


def expression_text(expr):
    if expr[0] in {"col", "const"}:
        return repr(expr[1])
    return f"({expression_text(expr[1])} {expr[0]} {expression_text(expr[2])})"


def grounded_drafts(raw, digest):
    """Build precise instructions only for supported typed source computations."""
    drafts = {}
    for route, plans in (
        ("SOURCE_WORKFLOW_IR", discover_workflows(raw)),
        ("STATIC_SOURCE_SUBFLOW", scitas.static.discover(raw)),
    ):
        for plan in plans:
            workflow = route == "SOURCE_WORKFLOW_IR"
            dependencies = sorted(scitas.workflow.assets(plan)) if workflow else [plan["path"]]
            if not dependencies or any(
                not PurePosixPath(path).suffix
                or Path(path).is_absolute()
                or ":" in path
                or "\\" in path
                or "\n" in path
                or "\r" in path
                for path in dependencies
            ):
                continue
            inputs = {path: {"filename": PurePosixPath(path).name} for path in dependencies}
            if len({item["filename"] for item in inputs.values()}) != len(inputs):
                continue
            if workflow:
                objective = plan["ir"]
                if objective[0] not in {"table", "series", "joined", "group_count"}:
                    continue
            else:
                required, assignments = scitas.static.required_columns(plan)
                if not required:
                    continue
                objective = {
                    "groups": plan["groups"],
                    "value": plan["value"],
                    "metric": plan["metric"],
                    "assignments": [(name, expr) for name, expr, _ in assignments],
                }
            fingerprint = factory.recipe_key([digest, dependencies, objective])
            output = f"source_{fingerprint[:20]}.json"
            if workflow:
                translated = scitas.workflow.remap(objective, inputs)
                instruction, schema = scitas.workflow.instructions(translated, output)
            else:
                groups = plan["groups"]
                column = plan["value"]
                metric = plan["metric"]
                schema = {"key": groups, "values": [f"{metric}_{column}"]}
                transforms = " ".join(
                    f"Compute {name!r} as {expression_text(expr)} (quoted names denote columns)."
                    for name, expr, _ in assignments
                )
                grouping = f" Group by {groups!r}, excluding missing group keys." if groups else ""
                keys = "the group keys as strings" if groups else "an empty array"
                instruction = (
                    f"Read benchmark/datasets/{inputs[plan['path']]['filename']} as CSV. "
                    f"{transforms} "
                    f"Calculate {metric} of {column!r}.{grouping} Use pandas default CSV missing "
                    "tokens and sample standard deviation (ddof=1) if the statistic is std. "
                    f"Write pred_results/{output} as a JSON array sorted by key. Each row contains "
                    f"a key array with {keys} and a values array with the single numeric result.\n"
                )
            drafts.setdefault(
                fingerprint,
                {
                    "draft_id": f"draft_zenodo_{fingerprint[:24]}",
                    "scientific_fingerprint": fingerprint,
                    "route": route,
                    "source_cells": plan["cells"],
                    "anchor_cell": plan["anchor"],
                    "operations": objective,
                    "original_dataset_paths": dependencies,
                    "input_filenames": inputs,
                    "task_instruction": instruction,
                    "expected_output_file": output,
                    "output_schema": schema,
                    "reference": "NOT_RUN",
                    "evaluator": "NOT_RUN",
                    "independent_solver": "NOT_RUN",
                },
            )
    return list(drafts.values())


def prior_tasks(acceptance):
    results = defaultdict(list)
    for row in factory.read(acceptance)["tasks"]:
        if row.get("gates", {}).get("reference") != "PASS" and row["status"] != "FINAL_ACCEPTED":
            continue
        if type(row.get("notebook_id")) is int:
            results[row["notebook_id"]].append(
                {key: row[key] for key in ("task_id", "status", "notebook_sha256") if key in row}
            )
    for path in sorted(STAGE_G.glob("*/index.json")):
        for row in factory.read(path):
            if row.get("acceptance_status") == "EVALUATOR_VALIDATED":
                results[row["notebook_id"]].append(
                    {
                        "task_id": row["task_id"],
                        "status": "EVALUATOR_VALIDATED",
                        "archive_index": location(path),
                    }
                )
    return results


def reconcile_remote(result, path, additional=()):
    """Join audited remote receipts without treating the notebook bytes as local."""
    raw = path.read_bytes()
    evidence = factory.batch.parse_json(raw)
    additions = []
    scientific = {}
    for extra_path in additional:
        extra_raw = extra_path.read_bytes()
        extra = factory.batch.parse_json(extra_raw)
        additions.append({"path": location(extra_path), "sha256": scitas.sha(extra_raw)})
        for label, rows in extra["state_entries"].items():
            evidence["state_entries"].setdefault(label, []).extend(rows)
        evidence["rights_reviews"].extend(extra.get("rights_reviews", []))
        for item in extra.get("intake", {}).get("outcomes", []):
            scientific[item["notebook_id"]] = item
    known = defaultdict(list)
    pending = defaultdict(list)
    for label, records in evidence["state_entries"].items():
        for record in records:
            known[record["id"]].append({"collection": label, **record})
    for record in evidence["rights_reviews"]:
        pending[record["notebook_id"]].append(record)
    local_content = {
        row["notebook_sha256"]: row["id"]
        for row in reversed(result["sources"])
        if row["acquisition"] == "VERIFIED_LOCAL" and row["duplicate_of"] is None
    }
    acquired, remote_only, remote_attempts = set(), set(), set()
    for row in result["sources"]:
        nid = row["id"]
        records = []
        for record in known.get(nid, []):
            if identity(record) == identity(row):
                records.append(record)
        local = row["acquisition"] == "VERIFIED_LOCAL"
        if local:
            acquired.add(nid)
        if not records:
            continue
        remote_attempts.add(nid)
        successes = {r["sha256"] for r in records if r["state"] == "SOURCE_ACQUIRED"}
        row["remote_acquisition_receipts"] = records
        row["remote_rights_reviews"] = pending.get(nid, [])
        if nid in scientific:
            row["remote_campaign_screening"] = scientific[nid]
        if not successes:
            if row["acquisition"] == "NOT_RUN":
                row["acquisition"] = "REMOTE_ATTEMPT_BLOCKED"
                row["disposition"] = "UNAVAILABLE_SOURCE"
            continue
        if len(successes) != 1 or (local and row["notebook_sha256"] not in successes):
            row["flags"].append("REMOTE_SOURCE_CHECKSUM_CONFLICT")
            continue
        acquired.add(nid)
        if local:
            continue
        remote_only.add(nid)
        digest = next(iter(successes))
        row.update(acquisition="ACQUIRED_REMOTE_RECEIPT", notebook_sha256=digest)
        if any(r["code_notice_status"] == "NOTICE_ACQUIRED" for r in records):
            row["code_rights"] = "REMOTE_NOTICE_ACQUISITION_RECORDED"
        row["data_rights"] = "REVIEW_NEEDED"
        row["permissions"]["local_data_processing"] = "REVIEW_NEEDED"
        row["flags"].append("DATA_RIGHTS_REVIEW")
        if not row["duplicate_of"]:
            if duplicate := local_content.get(digest):
                row.update(disposition="DUPLICATE_SOURCE", duplicate_of=duplicate)
            else:
                row["disposition"] = "RIGHTS_REVIEW_NEEDED"
        local_content.setdefault(digest, nid)
    supplement = {}
    for row in evidence["supplementary_records"]:
        rid = row["record_id"]
        if rid in supplement and supplement[rid] != row:
            raise ValueError("Conflicting supplemental records for one Zenodo version")
        supplement[rid] = row
    linked = defaultdict(list)
    for row in evidence["state_entries"]["intake12_state"]:
        if row["id"] < scitas_record_intake.NAMESPACE:
            continue
        rid = (row["id"] - scitas_record_intake.NAMESPACE) // 1_000
        linked[rid].append({**row, "processing": evidence["processed"].get(str(row["id"]))})
    deposits = [
        {
            **row,
            "disposition": "ACQUISITION_RECEIPTS_AVAILABLE" if linked[rid] else "DISCOVERY_ONLY",
            "notebook_receipts": linked[rid],
            "file_rights_reviews": [
                receipt for source in linked[rid] for receipt in pending.get(source["id"], [])
            ],
        }
        for rid, row in sorted(supplement.items())
    ]
    result["remote_evidence"] = {
        "path": location(path),
        "sha256": scitas.sha(raw),
        "additional_receipts": additions,
        "original_notebook_acquisition_receipts": len(remote_attempts),
        "original_notebooks_acquired_local_or_remote": len(acquired),
        "original_notebooks_acquired_remote_only": len(remote_only),
        "unique_original_notebook_hashes": len(
            {row["notebook_sha256"] for row in result["sources"] if row["id"] in acquired}
        ),
        "per_file_rights_reviews": len(evidence["rights_reviews"]),
        "per_file_rights_reasons": dict(Counter(r["reason"] for r in evidence["rights_reviews"])),
        "new_campaign_remote_original_notebook_acquisitions": sum(
            row["source_status"] == "SOURCE_ACQUIRED" for row in scientific.values()
        ),
        "new_campaign_remote_static_opportunities": sum(
            row.get("static_opportunities", 0) for row in scientific.values()
        ),
        "supplemental_discovery_records": len(deposits),
        "supplemental_records_with_notebook_acquisition_receipts": sum(
            bool(row["notebook_receipts"]) for row in deposits
        ),
        "remote_record_notebooks_without_discovery_record": [
            {"record_id": rid, "notebook_receipts": rows}
            for rid, rows in sorted(linked.items())
            if rid not in supplement and rows
        ],
    }
    return deposits, evidence["rights_reviews"]


def admissions(caches):
    scope = scitas.read_optional(RIGHTS_SCOPE, {})
    extra = [ROOT / path for path in scope.get("rights_inputs", [])]
    rights = {}
    for cache in reversed(caches):
        _, admitted = scitas.inventory(cache, scitas.load_rights(cache, extra))
        rights.update({nid: (cache, records) for nid, (_, records) in admitted.items()})
    accepted = {
        item["task_id"]: item
        for item in factory.read(scitas.DEFAULT_LEDGER)["tasks"]
        if item["status"] == "FINAL_ACCEPTED"
    }
    packages = final.discover_packages()
    for recipe in factory.read(factory.RECIPES):
        try:
            tid = task_identity(recipe)
            anchor = accepted[tid]
            cache, existing = rights[recipe["id"]]
            config, _, folder = factory.verified_export(packages[anchor["batch"]], tid)
            pin = recipe["notebook_sha256"]
            if (
                pin != anchor["notebook_sha256"]
                or pin != config["source"]["notebook_sha256"]
                or config["recipe_sha256"] != factory.recipe_key(recipe)
            ):
                continue
            manifest = packages[anchor["batch"]] / "candidates.json"
            receipt = {
                "type": "HISTORICAL_ACCEPTED_ORIGINAL_INPUT_SCOPE",
                "task_id": tid,
                "file": location(manifest),
                "sha256": scitas.sha(manifest.read_bytes()),
            }
            for item in config["source"]["data"]:
                if item not in recipe["inputs"] or "projection" in item or item.get("rights_scope"):
                    continue
                path = folder / "benchmark/datasets" / item["filename"]
                checked_blob(path, item["sha256"], item["bytes"])
                cache_blob = cache / "inputs" / item["sha256"]
                checked_blob(cache_blob, item["sha256"], item["bytes"])
                existing.append({"notebook_id": recipe["id"], "asset": item, "receipt": receipt})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return rights


def compile_source(cache, source, rights, out, known_ids):
    """Compile existing restricted workflows from admitted inputs without a notebook run."""
    retention = candidate_pool.Retention(out, source, rights)
    result = {"notebook_id": source["id"], "recipes": {}, "reused_ids": [], "failed_plans": []}
    raw = checked_blob(
        cache / "notebooks" / f"{source['sha256']}.ipynb", source["sha256"], source["bytes"]
    )
    for item in [
        raw,
        *((cache / "inputs" / row["asset"]["sha256"]).read_bytes() for row in rights),
    ]:
        if CREDENTIAL.search(item):
            return {**result, "status": "SENSITIVE_CONTENT_REVIEW"}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        plans = [(scitas.static_recipe, plan) for plan in scitas.static.discover(raw)] + [
            (scitas.workflow.build, plan) for plan in discover_workflows(raw)
        ]
    templates = scitas.source_template_proposals(source, rights, raw)
    for builder, plan in plans[:32] + [(None, recipe) for recipe in templates]:
        try:
            recipe = builder(cache, out, source, plan, rights) if builder else dict(plan)
            datasets = {
                item["filename"]: factory.asset_bytes(cache, item, cached_only=True)
                for item in recipe["inputs"]
            }
            _, _, oracle, _ = factory.recipes.synthesize(ROOT, recipe, datasets)
            tid = task_identity(recipe)
        except (ValueError, TypeError, KeyError, OSError, ArithmeticError, IndexError) as exc:
            reason = (
                str(exc).split(":")[0][:120] if isinstance(exc, ValueError) else type(exc).__name__
            )
            result["failed_plans"].append({"reason": reason, "cells": plan.get("cells")})
            retention.record_opportunity(
                "LOCAL_DETERMINISTIC", plan, ["COMPILER_REJECTED", "NEEDS_REPAIR"], reason
            )
            continue
        if tid in known_ids:
            result["reused_ids"].append(tid)
            continue
        if tid in result["recipes"]:
            continue
        recipe["candidate_pool_id"] = retention.record_recipe("LOCAL_DETERMINISTIC", recipe)
        result["recipes"][tid] = {
            "recipe": recipe,
            "expected_rows": len(oracle),
            "reference": "NOT_RUN",
            "evaluator": "NOT_RUN",
            "independent_solver": "NOT_RUN",
        }
    result["status"] = "COMPILED" if result["recipes"] else "NO_NEW_COMPLETE_RECIPE"
    return result


def compile_shard(output, result, work, rights, workers):
    done = []
    prior = {task["task_id"] for row in result["sources"] for task in row["reusable_tasks"]}
    for path in sorted(scitas.RUNS.glob("local-*/report.json")):
        report = factory.read(path)
        for row in report.get("tasks", []):
            if row.get("evaluator") == "PASS":
                prior.add(row["task_id"])
    eligible = {
        row["id"]
        for row in result["sources"]
        if row["id"] != 21
        and row["id"] in work
        and row["local_static"] == "PARSED"
        and row["data_rights"] == "REVIEWED_CACHED_ASSETS"
    }
    config = factory.recipe_key([scitas.code_signature(), scitas.sha(Path(__file__).read_bytes())])
    with ProcessPoolExecutor(max_workers=workers) as pool:
        pending = {}
        for nid in sorted(eligible):
            receipt = work[nid]
            cache, records = rights[nid]
            digest = factory.recipe_key([config, receipt["sha256"], records, sorted(prior)])
            out = output / "local-compile" / f"{nid}-{digest[:16]}"
            checkpoint = out / "compile-receipt.json"
            if checkpoint.is_file():
                done.append((out, factory.read(checkpoint)))
                continue
            future = pool.submit(compile_source, cache, receipt["source"], records, out, prior)
            pending[nid] = (future, out, checkpoint)
        for nid, (future, out, checkpoint) in pending.items():
            try:
                report = future.result()
            except (OSError, ValueError, ImportError, TypeError, KeyError) as exc:
                report = {
                    "notebook_id": nid,
                    "status": "COMPILER_ERROR",
                    "reason": type(exc).__name__,
                }
            factory.atomic_json(checkpoint, report)
            done.append((out, report))
    recipes, records = {}, []
    pool_dir = output / "candidate-pool"
    for out, report in sorted(done, key=lambda item: item[-1]["notebook_id"]):
        for tid, recipe in report.get("recipes", {}).items():
            recipes.setdefault(tid, recipe)
        candidate_pool.ingest_worker(pool_dir, out)
        records.append(
            {
                **{key: value for key, value in report.items() if key != "recipes"},
                "compiled_ids": sorted(report.get("recipes", {})),
                "artifact": location(out / "compile-receipt.json"),
            }
        )
    factory.atomic_json(
        output / "local-compiled-recipes.json", [item["recipe"] for item in recipes.values()]
    )
    summary = {
        "sources_considered": len(eligible),
        "recipes_generated": len(recipes),
        "reused_tasks": len({tid for row in records for tid in row.get("reused_ids", [])}),
        "compilation_evidence": records,
    }
    factory.atomic_json(output / "local-compile-summary.json", summary)
    return summary


def run(output, workers, remote_ids, static, remote_evidence=None, additional=()):
    started = time.monotonic()
    accepted = scitas.DEFAULT_LEDGER
    rights = admissions(CACHE_ROOTS)
    result, work = reconcile(
        factory.CATALOG,
        CACHE_ROOTS,
        sorted(PILOT_CACHE.glob("*/*/source-receipt.local.json")),
        prior_tasks(accepted),
        remote_ids,
        rights,
    )
    result["acceptance_ledger"] = {
        "path": location(accepted),
        "sha256": scitas.sha(accepted.read_bytes()),
    }
    result["local_assignment"] = {
        "notebook_ids": sorted(work),
        "remote_excluded_ids": sorted(remote_ids),
        "workers": workers,
        "notebook_execution": "NOT_RUN",
        "external_inference": "NOT_RUN",
    }
    if HANDOFF.is_file():
        handoff = factory.read(HANDOFF)
        result["remote_aggregate_checkpoint"] = {
            "path": location(HANDOFF),
            "sha256": scitas.sha(HANDOFF.read_bytes()),
            "intake12": handoff["intake12_inventory"],
            "archive_recovery": handoff["archive_recovery"],
        }
    if remote_evidence and remote_evidence.is_file():
        deposits, pending = reconcile_remote(result, remote_evidence, additional)
        factory.atomic_json(output / "supplementary-inventory.json", deposits)
        factory.atomic_json(output / "remote-file-rights-review.json", pending)
    summarize(result)
    factory.atomic_json(output / "inventory.json", result)
    if not static:
        return result["counts"]

    opportunities, drafts = [], []
    reviewed_cache = {
        cache: scitas.read_optional(cache / "phase2-assets.json", {}) for cache in CACHE_ROOTS
    }
    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {
            nid: pool.submit(scan, src["blob"], src["sha256"], output) for nid, src in work.items()
        }
        for row in result["sources"]:
            nid = row["id"]
            if nid not in futures:
                continue
            scanned = futures[nid].result()
            row["local_static"] = scanned["status"]
            row["opportunities"] = len(scanned.get("subtasks", []))
            if scanned["status"] != "PARSED":
                row["flags"].append(scanned["status"])
                continue
            if scanned["data_paths"] and row["data_rights"] != "REVIEWED_CACHED_ASSETS":
                row["flags"].append("DATASET_RECOVERY_OR_RIGHTS_REVIEW")
            if scanned["unparsed_cells"]:
                row["flags"].append("UNSUPPORTED_OR_NON_PYTHON_CELLS")
            if not row["opportunities"]:
                row["flags"].append("WORKFLOW_SUPPORT_NEEDED")
            for task in scanned["subtasks"]:
                digest = factory.recipe_key([scanned["notebook_sha256"], task])[:20]
                opportunities.append(
                    {
                        "opportunity_id": f"opp_zenodo_{nid}_{digest}",
                        "notebook_id": nid,
                        "notebook_sha256": scanned["notebook_sha256"],
                        "evidence_type": "STATIC_AST_SIGNAL",
                        "data_rights": row["data_rights"],
                        **task,
                    }
                )
            if (
                row["data_rights"] == "REVIEW_NEEDED"
                and nid != 21
                and not row["reusable_tasks"]
                and row["supported"]
            ):
                for draft in scanned["drafts"]:
                    src = work[nid]
                    if any(
                        not factory.repository_path(src["source"]["path"], path)
                        for path in draft["original_dataset_paths"]
                    ):
                        continue
                    cached = reviewed_cache.get(src.get("cache"), {})
                    missing = [
                        path
                        for path in draft["original_dataset_paths"]
                        if f"{nid}:{path}" not in cached
                    ]
                    drafts.append(
                        {
                            **draft,
                            "notebook_id": nid,
                            "notebook_sha256": scanned["notebook_sha256"],
                            "repository": row["repo"],
                            "commit": row["commit"],
                            "source_path": row["path"],
                            "lifecycle": "CANDIDATE_GENERATED",
                            "executable": False,
                            "flags": ["LICENSE_PENDING", *(["DATA_MISSING"] if missing else [])],
                            "paths_without_a_local_cache_record": missing,
                        }
                    )
    now = resource.getrusage(resource.RUSAGE_CHILDREN)
    result["local_assignment"]["worker_cpu_seconds"] = round(
        now.ru_utime + now.ru_stime - cpu.ru_utime - cpu.ru_stime, 6
    )
    result["local_assignment"]["coordinator_seconds"] = round(time.monotonic() - started, 6)
    summarize(result)
    factory.atomic_json(output / "local-opportunities.json", opportunities)
    factory.atomic_json(output / "local-grounded-drafts.json", drafts)
    result["counts"]["grounded_non_executable_drafts"] = len(drafts)
    factory.atomic_json(output / "inventory.json", result)
    compiled = compile_shard(output, result, work, rights, workers)
    result["local_deterministic_compilation"] = {
        key: value for key, value in compiled.items() if key != "compilation_evidence"
    }
    factory.atomic_json(output / "inventory.json", result)
    return result["counts"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--remote-id", type=int, action="append", default=[])
    parser.add_argument("--remote-evidence", type=Path)
    parser.add_argument("--remote-evidence-additional", type=Path, action="append", default=[])
    parser.add_argument("--metadata-only", action="store_true")
    args = parser.parse_args()
    output = factory.private_root(args.output)
    evidence = args.remote_evidence or output / "scitas-inventory-evidence.json"
    additional = args.remote_evidence_additional
    latest = output / "scitas-mass-receipts.json"
    if not additional and latest.is_file():
        additional = [latest]
    os.umask(0o077)
    with _CampaignLock(output / "inventory"):
        print(
            run(
                output,
                args.workers,
                set(args.remote_id),
                not args.metadata_only,
                evidence,
                additional,
            )
        )


if __name__ == "__main__":
    main()
