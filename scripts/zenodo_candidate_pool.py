"""Retain private scientific proposals and stage outcomes without promoting tasks."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from scripts.zenodo_task_factory import private_root, read, recipe_key
from scripts.zenodo_workflow import sha

LIFECYCLE = (
    "SCIENTIFIC_OPPORTUNITY_IDENTIFIED",
    "CANDIDATE_GENERATED",
    "REFERENCE_VALIDATED",
    "EVALUATOR_VALIDATED",
    "STAGE_G_VALIDATED",
)
SHA256 = re.compile(r"[0-9a-f]{64}")


def _write_event(directory, event):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    digest = recipe_key(event)
    path = directory / f"{digest}.json"
    with NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8") as stream:
        json.dump(event, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        try:
            path.hardlink_to(stream.name)
        except FileExistsError as exc:
            if path.is_symlink() or read(path) != read(Path(stream.name)):
                raise ValueError("An existing candidate event was modified") from exc
            return False
    return True


def _recipe_objective(recipe):
    template = recipe.get("template")
    operations = {
        key: recipe[key]
        for key in ("columns", "group", "filters", "joins", "table")
        if key in recipe
    }
    operations["template"] = template
    if template == "summary":
        operations["metric"] = recipe.get("metric")
    if template == "reviewed_program":
        operations["workflow"] = recipe.get("workflow", {}).get("operations")
        if operations["workflow"] is None:
            operations["reference_sha256"] = recipe.get("reference", {}).get("sha256")
    return {
        "operations": operations,
        "inputs": [
            {k: item[k] for k in ("sha256", "projection") if k in item}
            for item in recipe.get("inputs", [])
        ],
        "output_schema": recipe.get("output_schema"),
    }


class Retention:
    """Write immutable private events to the directory owned by one worker."""

    def __init__(self, attempt_dir, source, rights):
        self.directory = attempt_dir / "candidate-events"
        self.source = {
            field: source[field]
            for field in ("id", "sha256", "repository_key", "commit", "path", "code_license")
            if field in source
        }
        self.rights = [
            {
                "asset": {
                    key: row["asset"][key] for key in ("filename", "sha256") if key in row["asset"]
                },
                "receipt": row.get("receipt"),
            }
            for row in rights
            if isinstance(row.get("asset"), dict)
        ]

    def _event(self, candidate_id, route, lifecycle, flags, **fields):
        synthetic = self.source["id"] == 21 or route.startswith("SYNTHETIC")
        event = {
            "schema_version": 1,
            "candidate_id": candidate_id,
            "source": self.source,
            "route": route,
            "evidence_type": "SYNTHETIC" if synthetic else "PROJECT",
            "lifecycle": lifecycle,
            "flags": sorted(set(flags)),
            **fields,
        }
        _write_event(self.directory, event)
        return candidate_id

    def record_recipe(self, route, recipe):
        objective = _recipe_objective(recipe)
        candidate_id = recipe.get("candidate_pool_id")
        if not candidate_id:
            candidate_id = recipe_key([self.source["sha256"], objective])
        return self._event(
            candidate_id,
            route,
            "CANDIDATE_GENERATED",
            [],
            complete=True,
            phase="COMPILED",
            objective=objective,
            recipe=recipe,
            input_rights=self.rights,
        )

    def record_opportunity(self, route, plan, flags, reason):
        return self._event(
            recipe_key([self.source["sha256"], route, plan]),
            route,
            "SCIENTIFIC_OPPORTUNITY_IDENTIFIED",
            flags,
            complete=False,
            phase="COMPILER",
            original=plan,
            reason=reason,
            input_rights=self.rights,
        )

    def record_outcome(self, candidate_id, route, lifecycle, flags, *, task_id, phase, **receipt):
        return self._event(
            candidate_id,
            route,
            lifecycle,
            flags,
            task_id=task_id,
            phase=phase,
            receipt=receipt,
        )

    def model_observer(self, route, *, receipt=None):
        def observe(record, recipe, flags, context, reason, repair):
            if recipe is None:
                objective = {
                    key: record[key]
                    for key in (
                        "template",
                        "filename",
                        "dataset",
                        "file",
                        "columns",
                        "column",
                        "group",
                        "group_by",
                        "metric",
                        "value_columns",
                        "filters",
                        "filter",
                    )
                    if isinstance(record, dict) and key in record
                }
                candidate_id = recipe_key([self.source["sha256"], route, objective or record])
            else:
                objective = _recipe_objective(recipe)
                candidate_id = recipe_key([self.source["sha256"], objective])
            return self._event(
                candidate_id,
                route,
                "CANDIDATE_GENERATED",
                flags,
                complete=recipe is not None,
                phase="MODEL_PROPOSAL",
                original=record,
                objective=objective,
                recipe=recipe,
                input_rights=self.rights,
                context={**context, **(receipt or {})},
                reason=reason,
                repair=repair,
            )

        return observe


def entries(pool_dir):
    """Read private, content-addressed events in deterministic order."""
    for path in sorted((pool_dir / "candidate-events").glob("*.json")):
        if path.is_symlink() or path.stat().st_size > 1_000_000:
            raise ValueError("Unsafe candidate event path")
        event = read(path)
        if (
            event.get("schema_version") != 1
            or not SHA256.fullmatch(event.get("candidate_id", ""))
            or event.get("lifecycle") not in LIFECYCLE
            or path.stem != recipe_key(event)
        ):
            raise ValueError("Invalid candidate event checksum or schema")
        yield event


def ingest_worker(pool_dir, attempt_dir):
    """Copy checksummed worker events. In-progress local attempts can also be recovered."""
    result = attempt_dir / "result.json"
    if result.is_file():
        expected = {
            name: expected
            for name, expected in read(result).get("files", {}).items()
            if name.startswith("candidate-events/")
        }
        actual = {
            f"candidate-events/{path.name}": {
                "sha256": sha(path.read_bytes()),
                "bytes": path.stat().st_size,
            }
            for path in (attempt_dir / "candidate-events").glob("*.json")
            if path.is_file() and not path.is_symlink()
        }
        if actual != expected:
            raise ValueError("Worker candidate event manifest does not match the attempt")
    return sum(_write_event(pool_dir / "candidate-events", event) for event in entries(attempt_dir))


def summary(pool_dir):
    grouped = defaultdict(list)
    for event in entries(pool_dir):
        grouped[event["candidate_id"]].append(event)
    lifecycle, flags = Counter(), Counter()
    repairs = incomplete_repairs = stage_g = complete = synthetic = 0
    for events in grouped.values():
        reached = max(LIFECYCLE.index(event["lifecycle"]) for event in events)
        lifecycle[LIFECYCLE[reached]] += 1
        full = any(event.get("complete") for event in events)
        is_synthetic = all(event["evidence_type"] == "SYNTHETIC" for event in events)
        synthetic += int(full and is_synthetic)
        full = full and not is_synthetic
        complete += int(full)
        stage_g += int(full and LIFECYCLE[reached] == "STAGE_G_VALIDATED")
        if reached < LIFECYCLE.index("STAGE_G_VALIDATED"):
            diagnostic = {flag for event in events for flag in event["flags"]}
            flags.update(diagnostic)
            pending = not is_synthetic and "NEEDS_REPAIR" in diagnostic
            repairs += int(pending)
            incomplete_repairs += int(not full and pending)
    return {
        "unique_candidates": complete,
        "stage_g_candidates": stage_g,
        "synthetic_candidates": synthetic,
        "pending_repairs": repairs,
        "incomplete_proposals_requiring_review": incomplete_repairs,
        "lifecycle_counts": dict(lifecycle),
        "flag_counts": dict(flags),
    }


def _read_history_file(path):
    if path.is_symlink() or path.stat().st_size > 4_000_000:
        raise ValueError("Unsafe historical Kuma receipt")
    return read(path)


def import_kuma_queue(pool_dir, campaign_dir, state_dir=None):
    """Reindex an approved historical Kuma queue using its scope and immutable receipts."""
    from scripts import zenodo_factory_analysis as analysis_module
    from scripts import zenodo_factory_synthesis as synthesis
    from scripts import zenodo_scitas as scitas
    from scripts.hpc.scitas_advisory_queue import SYNTHESIS_MODEL

    config = _read_history_file(campaign_dir / "config.json")
    policy = config["paired_advisor"]
    deployment = config["deployment"]
    approval = set(policy["notebook_sha256"])
    if not policy.get("local_synthesis") or policy.get("stage_h") != "QUEUE_ONLY":
        raise ValueError("Historical campaign lacks the approved local synthesis scope")
    state = Path(state_dir) if state_dir is not None else Path(deployment["state"])
    folder = campaign_dir / "advice"
    budget = _read_history_file(folder / "inference-budget.json")
    reservations = budget["reservations"]
    if (
        budget["config"]["policy_sha256"] != recipe_key(policy)
        or budget["config"]["max_requests"] != policy["max_requests"]
        or len(reservations) > policy["max_requests"]
    ):
        raise ValueError("Historical Kuma reservations do not match the approved policy")

    counts = Counter()
    _, eligible = scitas.inventory(state, scitas.load_rights(state, deployment.get("rights", [])))
    scope = {
        source["sha256"]: (source, rights)
        for nid, (source, rights) in eligible.items()
        if nid != 21 and (not config.get("ids") or nid in config["ids"])
    }
    for rid, reservation in sorted(reservations.items()):
        if not re.fullmatch(r"[0-9a-f]{64}\.synthesis", rid):
            continue
        counts["synthesis_reservations"] += 1
        digest = rid.removesuffix(".synthesis")
        if digest not in approval:
            raise ValueError("Historical Kuma receipt is outside its approved notebook scope")
        if reservation["status"] != "COMPLETED":
            counts["incomplete_requests"] += 1
            continue
        receipt = _read_history_file(folder / "receipts" / f"{rid}.json")
        request = _read_history_file(folder / "requests" / f"{rid}.json")
        reply = receipt["reply"]
        if (
            receipt != reservation
            or request["id"] != rid
            or recipe_key(request) != receipt["request_sha256"]
            or reply["context_sha256"] != request["context_sha256"]
        ):
            raise ValueError("Historical Kuma request and receipt hashes do not match")
        counts["completed_requests"] += 1
        if digest not in scope:
            counts["unavailable_approved_sources"] += 1
            continue
        source, rights = scope[digest]
        raw = (state / "notebooks" / f"{digest}.ipynb").read_bytes()
        if sha(raw) != digest:
            raise ValueError("Historical Kuma notebook differs from its approved hash")
        assets = scitas.synthesis_assets(source, rights)
        observed = analysis_module.inspect_notebook(raw)
        retention = Retention(pool_dir, source, rights)
        receipt_context = {
            "reply_source": "HISTORICAL_RECEIPT",
            "campaign": campaign_dir.name,
            "model_revision": budget["config"]["model"],
            "request_sha256": receipt["request_sha256"],
            "receipt_sha256": recipe_key(receipt),
            "slurm_job_id": receipt["job_id"],
            "prompt_tokens": receipt.get("prompt_tokens"),
            "completion_tokens": receipt.get("completion_tokens"),
        }
        backend = synthesis.ModelBackend(
            pool_dir / "historical-context",
            inputs_dir=state / "inputs",
            model=SYNTHESIS_MODEL,
            restrict_projection=True,
            observe=retention.model_observer("KUMA_LOCAL", receipt=receipt_context),
        )
        payload, schemas = backend.prepare_context(source, observed, assets)
        if synthesis.context_digest(payload) != request["context_sha256"]:
            counts["context_mismatch_requests"] += 1
            retain = retention.model_observer("KUMA_LOCAL", receipt=receipt_context)
            for index, proposal in enumerate(reply["recipes"]):
                retain(
                    proposal,
                    None,
                    ["CONTEXT_CHANGED", "NEEDS_REPAIR"],
                    {"context_sha256": request["context_sha256"], "proposal_index": index},
                    "The historical request is verified and the current input context differs.",
                    None,
                )
                counts["retained_uncompiled_proposals"] += 1
            continue
        authorized_names = {item["filename"] for item in payload["authorized_datasets"]}
        assets = {
            path: row
            for path, row in assets.items()
            if row["asset"]["filename"] in authorized_names
        }
        compiled = list(backend.validate_response(source, observed, assets, schemas, reply))
        counts["proposals_reviewed"] += len(reply["recipes"])
        counts["compiled_proposals"] += len(compiled)
        counts["rejected_proposals"] += backend.stats["rejected"]
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", required=True, type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("summary")
    ingest = sub.add_parser("ingest")
    ingest.add_argument("attempt", type=Path)
    history = sub.add_parser("import-kuma")
    history.add_argument("campaign", type=Path)
    history.add_argument("--state", type=Path)
    args = parser.parse_args()
    directory = private_root(args.pool)
    if args.command == "ingest":
        result = {"new_events": ingest_worker(directory, args.attempt.resolve())}
    elif args.command == "import-kuma":
        result = import_kuma_queue(directory, args.campaign.resolve(), args.state)
    else:
        result = summary(directory)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
