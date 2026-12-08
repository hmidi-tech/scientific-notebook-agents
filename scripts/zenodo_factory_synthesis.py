"""Turn static notebook observations into curated, reproducible task specifications."""

import csv
import fcntl
import hashlib
import json
import os
import posixpath
import re
import signal
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import Protocol

from scripts import zenodo_factory_recipes as recipes


class SynthesisBackend(Protocol):
    def proposals(self, source, analysis, assets):
        """Return recipe records for one pinned source."""


def normalized_input(path, notebook):
    if path.startswith("https://"):
        return path
    value = posixpath.normpath(posixpath.join(posixpath.dirname(notebook), path))
    return value if not value.startswith(("../", "/")) else None


def packaged_input(asset, group, columns, *, restrict_projection=False):
    """Return the reviewed input record with a delimiter projection when needed.

    The reviewed asset may carry a non-comma ``delimiter`` (and optional
    ``skip_rows``) that the downstream oracle and gold program do not read
    directly: they consume comma-delimited data. When the asset is not plain
    CSV, attach a deterministic projection onto exactly the group and value
    columns the recipe uses, so ``deterministic_files`` rewrites the raw table
    to the expected schema before the oracle runs. This is mechanical
    plumbing (the declared delimiter plus the recipe's own column choice); it
    never alters which columns are summarized or any numeric value.
    """
    record = dict(asset)
    delimiter = record.pop("delimiter", ",")
    skip_rows = record.pop("skip_rows", 0)
    needed = list(dict.fromkeys([*group, *columns]))
    projection = record.get("projection")
    if restrict_projection and projection:
        mapping = projection["mapping"]
        if not set(needed) <= set(mapping):
            raise ValueError("Model fields lie outside the reviewed table projection")
        record["projection"] = {**projection, "result_columns": needed}
        return record
    if delimiter != "," or skip_rows:
        record["projection"] = {
            "delimiter": delimiter,
            "mapping": {name: name for name in needed},
        }
        if skip_rows:
            record["projection"]["skip_rows"] = skip_rows
    return record


class TemplateBackend:
    """Use semantic column metadata only after matching actual source data lineage."""

    def proposals(self, source, analysis, assets):
        target = source.get("resolved_path", source["path"])
        loads = defaultdict(set)
        for cell in analysis["relevant_cells"]:
            for path in cell["data_paths"]:
                if key := normalized_input(path, target):
                    loads[key].add(cell["index"])
        proposals = []
        for candidate in analysis["automatic_proposals"]:
            path = normalized_input(candidate["data_path"], target)
            if path in assets:
                proposals.append((path, candidate))
        exact_paths = {path for path, _ in proposals}
        for path in sorted((loads.keys() & assets.keys()) - exact_paths):
            metadata = assets[path]
            if not metadata.get("measure") or not metadata.get("unit"):
                continue
            cells = sorted(loads[path])
            adjacent = [
                signal["cell"]
                for signal in analysis["subtasks"]
                if loads[path].intersection(signal["slice"])
            ]
            if not adjacent:
                continue
            proposals.append(
                (
                    path,
                    {
                        "template": "describe",
                        "metric": "describe",
                        "group": metadata.get("group", []),
                        "columns": [metadata["measure"]],
                        "slice": sorted({*cells, adjacent[0]}),
                        "derived": True,
                    },
                )
            )

        seen = set()
        for path, spec in proposals:
            asset = assets[path]
            identity = (path, spec["template"], spec["metric"], *spec["group"], *spec["columns"])
            if identity in seen:
                continue
            seen.add(identity)
            fingerprint = hashlib.sha256(repr(identity).encode()).hexdigest()[:10]
            slug = f"auto_{fingerprint}"
            measure = asset.get("measure", ", ".join(spec["columns"]))
            subject = asset.get("population", "the published input observations")
            unit = f" ({asset['unit']})" if asset.get("unit") else ""
            yield {
                "id": source["id"],
                "notebook_sha256": source["sha256"],
                "slug": slug,
                "cells": spec["slice"],
                "template": spec["template"],
                "metric": spec["metric"],
                "group": spec["group"],
                "columns": spec["columns"],
                "output": f"{slug}.json",
                "question": f"Summarize {measure}{unit} for {subject}.",
                "title": f"{spec['metric'].replace('_', ' ').capitalize()} of {measure}",
                "inputs": [packaged_input(asset["asset"], spec["group"], spec["columns"])],
                "domain": asset.get("domain"),
                "synthesis": "AUTOMATIC_TEMPLATE",
                "scientific_relation": "DERIVED_SUBTASK"
                if spec.get("derived")
                else "SOURCE_ALGORITHM",
                "oracle_method": (
                    "Independent exact rational arithmetic on the numeric input table."
                ),
                "output_schema": {
                    "key": spec["group"],
                    "values": recipes.metric_names(spec),
                },
            }


class SessionBackend:
    """Accept hash-pinned adaptations authored in the current curator session."""

    def __init__(self, candidates):
        self.by_id = defaultdict(list)
        for candidate in candidates:
            self.by_id[candidate["id"]].append(candidate)

    def proposals(self, source, analysis, assets):
        for candidate in self.by_id[source["id"]]:
            if candidate["notebook_sha256"] != source["sha256"]:
                continue
            yield {
                **candidate,
                "synthesis": "SESSION_ASSISTED",
                "scientific_relation": candidate.get(
                    "scientific_relation", "ADAPTED_SOURCE_ALGORITHM"
                ),
            }


def approved_assets(records, notebook):
    by_path = {}
    for value in records:
        if value["notebook_id"] != notebook:
            continue
        key = value["path"]
        if key in by_path or not re.fullmatch(r"[ -~]+", key):
            raise ValueError("Invalid or duplicate input rights record")
        recipes.valid_input(value["asset"])
        by_path[key] = value
    return by_path


# --- Unattended model-assisted synthesis -----------------------------------
#
# ModelBackend lets the factory propose recipes for notebooks that have no
# hand-written recipe. It is distinct from TemplateBackend (deterministic,
# AUTOMATIC_TEMPLATE) and SessionBackend (recipes authored in an interactive
# curator session, SESSION_ASSISTED). Every proposal it yields is labelled
# UNATTENDED_MODEL so downstream accounting never conflates the three.
#
# Safety contract, matching the creation workflow transport:
#   * live inference only when an authorized argument-list command is
#     configured AND a positive budget remains; otherwise cache-only;
#   * a cache miss without authorization yields no proposal, never a
#     fabricated one;
#   * responses are cached by (notebook sha, context sha, backend, model)
#     so resume reuses prior calls and never re-bills them;
#   * the model proposes recipe fields only; the independent oracle, the
#     Docker reference replay and valid_input still gate acceptance, so the
#     model cannot weaken a scientific result or smuggle an unlicensed input.

MODEL_RELATION = {"DERIVED_SUBTASK", "SOURCE_ALGORITHM", "ADAPTED_SOURCE_ALGORITHM"}
MODEL_SELECTOR = re.compile(r"[A-Za-z0-9_.:/-]{1,80}")
CONTEXT_CELL_BUDGET = 40


def context_payload(source, analysis, assets, schemas=None):
    """Deterministic, side-effect-free context handed to a synthesis model.

    It carries exactly what Priority 2 requires: notebook cells and their
    dependency slices, the scientific computation context, the authorized
    dataset paths and schemas, and the source provenance. It never includes
    gold programs, oracles or any evaluation artifact.
    """
    target = source.get("resolved_path", source["path"])
    loads = defaultdict(set)
    for cell in analysis["relevant_cells"]:
        for path in cell["data_paths"]:
            if key := normalized_input(path, target):
                loads[key].add(cell["index"])
    datasets = []
    for path in sorted(loads.keys() & assets.keys()):
        asset = assets[path]
        filename = asset["asset"]["filename"]
        datasets.append(
            {
                "filename": filename,
                "repository_path": path,
                "measure": asset.get("measure"),
                "unit": asset.get("unit"),
                "group": asset.get("group", []),
                "domain": asset.get("domain"),
                "population": asset.get("population"),
                "license": asset["asset"]["license"],
                "load_cells": sorted(loads[path]),
                "columns": (schemas or {}).get(filename, []),
            }
        )
    return {
        "notebook_id": source["id"],
        "notebook_sha256": source["sha256"],
        "provenance": {
            "repository_key": source.get("repository_key"),
            "commit": source.get("commit"),
            "notebook_path": source["path"],
        },
        "headings": analysis["headings"],
        "imports": analysis["imports"],
        "data_paths": analysis["data_paths"],
        "dependency_slices": [
            {"cell": s["cell"], "slice": s["slice"], "operations": s["operations"]}
            for s in analysis["subtasks"][:CONTEXT_CELL_BUDGET]
        ],
        "static_proposals": [
            {"template": p["template"], "metric": p["metric"], "columns": p["columns"]}
            for p in analysis["automatic_proposals"]
        ],
        "authorized_datasets": datasets,
        "supported_templates": sorted(recipes.METRICS),
        "output_contract": (
            "Return a JSON object with a 'recipes' array. Each recipe must use "
            "a supported template, reference only an authorized dataset filename, "
            "and name the source cells it summarizes. Report finite numbers only."
        ),
    }


def context_digest(payload):
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _reserve_inference(root, task, model):
    """Atomic single-call reservation against the configured budget ceiling."""
    ledger_path = root / "model-budget.json"
    with (root / ".model-budget.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        ledger = json.loads(ledger_path.read_text()) if ledger_path.exists() else {"reserved": 0}
        if ledger["reserved"] >= root_budget(root):
            return False
        ledger["reserved"] += 1
        ledger.setdefault("calls", []).append({"notebook": task, "model": model})
        tmp = ledger_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(ledger, indent=2))
        os.replace(tmp, ledger_path)
        return True


def root_budget(root):
    marker = root / "model-budget-ceiling"
    return int(marker.read_text()) if marker.exists() else 0


# Field-name synonyms a synthesis model may emit for the recipe schema. The
# model chooses the science (template, columns, grouping, source cells); it
# should not be rejected for naming a field ``dataset`` instead of
# ``filename`` or ``group_by`` instead of ``group``. Normalizing here keeps
# the model's scientific choices intact while _finalize validates them, and
# every downstream gate (valid_input, the independent oracle, the Docker
# reference replay) still applies unchanged.
_RECIPE_FIELD_ALIASES = {
    "dataset": "filename",
    "file": "filename",
    "source_cells": "cells",
    "cell_indices": "cells",
    "group_by": "group",
    "groupby": "group",
    "column": "columns",
}


def _normalize_model_record(record):
    """Return a copy of one model recipe with canonical field names.

    Only renames keys the model commonly varies and coerces a scalar group
    key into a single-element list. It never invents a template, column,
    dataset or cell the model did not provide, so it cannot fabricate science.
    """
    if not isinstance(record, dict):
        return record
    normalized = dict(record)
    for alias, canonical in _RECIPE_FIELD_ALIASES.items():
        if alias in record:
            normalized.setdefault(canonical, record[alias])
    group = normalized.get("group")
    if isinstance(group, str):
        normalized["group"] = [group] if group else []
    columns = normalized.get("columns")
    if isinstance(columns, str):
        normalized["columns"] = [columns]
    return normalized


class ProposalRejected(ValueError):
    def __init__(self, flag, message):
        super().__init__(message)
        self.flag = flag


def explicit_value_columns(record):
    """Use declared value roles when the remaining listed fields are explicit group keys."""
    values = record.get("value_columns")
    columns = record.get("columns")
    group = record.get("group")
    if values is None:
        return record, None
    if (
        not isinstance(values, list)
        or not isinstance(columns, list)
        or not isinstance(group, list)
        or not all(isinstance(name, str) and name for name in [*values, *columns, *group])
        or len(set(columns)) != len(columns)
        or set(values).intersection(group)
        or [name for name in columns if name not in group] != values
    ):
        raise ProposalRejected("WRONG_COLUMN_ARITY", "Conflicting explicit value and group roles")
    if columns == values:
        return record, None
    return {**record, "columns": values}, {
        "category": "EXPLICIT_COLUMN_ROLES",
        "original_columns": columns,
        "value_columns": values,
        "group_columns": group,
    }


class ModelBackend:
    """Unattended recipe synthesis through an authorized CLI/model backend.

    Parameters
    ----------
    cache_dir:
        Directory holding cached model responses, keyed by context digest.
        Always consulted first so resume never re-bills a prior call.
    command:
        Optional argument-list template (no shell) for the authorized CLI.
        ``{prompt_file}`` is substituted with a path to the context JSON.
        When ``None`` the backend is cache-only and makes no process calls.
    transport:
        Optional callable ``payload -> parsed_dict | None`` for a non-CLI
        provider (e.g. the Swiss AI HTTP adapter). Exactly one of ``command``
        or ``transport`` may be live at a time. Both route through the same
        cache, budget ledger and validation, and both require a budget
        directory so no live call escapes the single-call reservation.
    budget_dir:
        Directory for the shared single-call reservation ledger. Required
        for any live call; a positive ceiling must be written by the caller.
    """

    def __init__(
        self,
        cache_dir,
        *,
        command=None,
        transport=None,
        budget_dir=None,
        model=None,
        timeout=120,
        provenance="UNATTENDED_MODEL",
        inputs_dir=None,
        restrict_projection=False,
        observe=None,
    ):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.command = list(command) if command else None
        self.transport = transport
        if self.command and self.transport:
            raise ValueError("Use either a CLI command or an HTTP transport, not both")
        self.budget_dir = Path(budget_dir) if budget_dir else None
        self.model = model
        self.timeout = timeout
        self.inputs_dir = Path(inputs_dir) if inputs_dir else None
        self.restrict_projection = restrict_projection
        self.observe = observe
        if (self.command or self.transport) and not self.budget_dir:
            raise ValueError("A live synthesis backend requires a budget directory")
        if model and not MODEL_SELECTOR.fullmatch(model):
            raise ValueError("Invalid synthesis model selector")
        if provenance not in ("UNATTENDED_MODEL", "SYNTHETIC_BACKEND"):
            raise ValueError("Synthesis provenance must be UNATTENDED_MODEL or SYNTHETIC_BACKEND")
        # Only a genuine authorized provider earns UNATTENDED_MODEL. A stand-in
        # or test CLI must be declared SYNTHETIC_BACKEND so its proposals can
        # never be counted as real unattended model results.
        self.provenance = provenance
        self.stats = {
            "cache_hits": 0,
            "model_calls": 0,
            "cache_misses": 0,
            "rejected": 0,
            "last_outcome": None,
        }

    def _cached(self, digest):
        path = self.cache / f"{digest}.json"
        if path.exists():
            return json.loads(path.read_text())
        return None

    def _store(self, digest, response):
        path = self.cache / f"{digest}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(response, indent=2, sort_keys=True))
        os.replace(tmp, path)

    def _invoke(self, payload, digest):
        """Run the authorized backend once, under budget and bounded time.

        Routes either to the HTTP transport or the argument-list CLI. Both
        reserve exactly one budgeted call before contacting a provider and
        store a successful parsed response in the content-addressed cache.
        """
        if not self.command and not self.transport:
            self.stats["cache_misses"] += 1
            return None
        if not _reserve_inference(self.budget_dir, payload["notebook_id"], self.model or "cli"):
            self.stats["cache_misses"] += 1
            return None
        if self.transport:
            return self._invoke_transport(payload, digest)
        return self._invoke_cli(payload, digest)

    def _invoke_transport(self, payload, digest):
        """One HTTP (or other callable) provider call via the transport."""
        try:
            response = self.transport(payload)
        except Exception as exc:  # noqa: BLE001 - a transport bug must not fake science
            self.stats["last_outcome"] = f"TRANSPORT_EXCEPTION:{type(exc).__name__}"
            return None
        self.stats["model_calls"] += 1
        if not response:
            # Record the transport's typed reason when it exposes one, so an
            # infrastructure failure is never silently an empty proposal.
            outcome = getattr(self.transport, "last_outcome", None)
            if outcome is not None:
                self.stats["last_outcome"] = getattr(outcome, "kind", str(outcome))
            return None
        self._store(digest, response)
        return response

    def _invoke_cli(self, payload, digest):
        """Run the authorized CLI once, under a bounded timeout."""
        prompt_file = self.cache / f"{digest}.prompt.json"
        prompt_file.write_text(json.dumps(payload, indent=2, sort_keys=True))
        command = [arg.replace("{prompt_file}", str(prompt_file)) for arg in self.command]
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                env={**os.environ, "GIT_ALLOW_PROTOCOL": ""},
            )
            try:
                out, _ = process.communicate(timeout=self.timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                return None
        except OSError:
            return None
        self.stats["model_calls"] += 1
        if process.returncode != 0:
            return None
        try:
            response = json.loads(out.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None
        self._store(digest, response)
        return response

    def _finalize(self, source, analysis, record, assets, schemas=None):
        """Turn one model recipe field set into a validated factory recipe.

        The model chooses template and columns; we attach the reviewed,
        checksum-pinned dataset and oracle metadata ourselves so the model
        cannot introduce an unlicensed input or alter a numerical result.

        When the real dataset header is known (``schemas``), the proposed
        columns and group keys are checked against it here, at synthesis time.
        A recipe naming a column that does not exist in the actual file is
        rejected cheaply as ``rejected`` instead of surviving into
        proposals.json and failing later with a Docker ``KeyError`` (mission
        P4: validate schemas and columns before execution). This never changes
        the model's scientific intent; it only refuses an unrunnable recipe.
        """
        record = _normalize_model_record(record)
        if not isinstance(record, dict):
            raise ProposalRejected("DATA_SCHEMA_MISMATCH", "Expected a recipe object")
        template = record.get("template")
        filename = record.get("filename")
        if not isinstance(template, str) or template not in recipes.METRICS:
            raise ProposalRejected(
                "UNSUPPORTED_WORKFLOW", "Model recipe used an unsupported template"
            )
        if any(record.get(key) for key in ("filter", "filters", "join", "joins", "join_keys")):
            raise ProposalRejected("UNSUPPORTED_WORKFLOW", "Recipe specifies filters or joins")
        match = [a for a in assets.values() if a["asset"]["filename"] == filename]
        if len(match) != 1:
            raise ProposalRejected(
                "DEPENDENCY_UNRESOLVED", "Model recipe did not name exactly one authorized dataset"
            )
        asset = match[0]
        recipes.valid_input(asset["asset"])
        columns = record.get("columns")
        group = record.get("group", asset.get("group", []))
        if (
            not isinstance(columns, list)
            or not isinstance(group, list)
            or not all(isinstance(name, str) and name for name in [*columns, *group])
        ):
            raise ProposalRejected("DATA_SCHEMA_MISMATCH", "Model recipe needs named columns")
        try:
            recipes.require_column_arity({"template": template, "columns": columns})
        except ValueError as exc:
            raise ProposalRejected("WRONG_COLUMN_ARITY", str(exc)) from exc
        # Validate the proposed columns and group keys against the real header.
        known = (schemas or {}).get(filename)
        if known:
            header = set(known)
            missing = [c for c in [*columns, *group] if c not in header]
            if missing:
                raise ProposalRejected(
                    "DATA_SCHEMA_MISMATCH",
                    f"Model recipe names column(s) absent from {filename}: {missing}"
                )
        cells = record.get("cells")
        count = analysis["cell_count"]
        if (
            not isinstance(cells, list)
            or not cells
            or not all(type(c) is int and 0 <= c < count for c in cells)
        ):
            raise ProposalRejected(
                "DEPENDENCY_UNRESOLVED", "Model recipe referenced cells outside the notebook"
            )
        identity = (filename, template, record.get("metric", template), *group, *columns)
        slug = "model_" + hashlib.sha256(repr(identity).encode()).hexdigest()[:10]
        # Describe the columns the model actually chose, not the asset's
        # reference measure, so the instruction text matches the computation.
        measure = ", ".join(columns)
        subject = asset.get("population", "the published input observations")
        same_measure = [asset.get("measure")] == columns
        unit = f" ({asset['unit']})" if same_measure and asset.get("unit") else ""
        spec = {"template": template, "group": group, "columns": columns}
        if template == "summary":
            spec["metric"] = record.get("metric", "mean")
            if (not isinstance(spec["metric"], str)
                    or spec["metric"] not in recipes.SUMMARY_METRICS):
                raise ProposalRejected("UNSUPPORTED_WORKFLOW", "Unsupported summary metric")
        # Build the input record from the reviewed asset, attaching a
        # delimiter projection onto the model's own columns when the asset is
        # not plain CSV. This is mechanical plumbing, not a hand-authored
        # recipe, and it never changes which columns are summarized.
        source_input = packaged_input(
            asset["asset"], group, columns, restrict_projection=self.restrict_projection
        )
        return {
            "id": source["id"],
            "notebook_sha256": source["sha256"],
            "slug": slug,
            "cells": sorted(set(cells)),
            "template": template,
            "metric": spec.get("metric", template),
            "group": group,
            "columns": columns,
            "output": f"{slug}.json",
            "question": f"Summarize {measure}{unit} for {subject}.",
            "title": f"{template.replace('_', ' ').capitalize()} of {measure}",
            "inputs": [source_input],
            "domain": asset.get("domain"),
            "synthesis": self.provenance,
            "scientific_relation": record.get("scientific_relation", "DERIVED_SUBTASK")
            if record.get("scientific_relation", "DERIVED_SUBTASK") in MODEL_RELATION
            else "DERIVED_SUBTASK",
            "oracle_method": "Independent exact rational arithmetic on the numeric input table.",
            "output_schema": {"key": group, "values": recipes.metric_names(spec)},
            "model": self.model,
        }

    def _schemas(self, assets):
        """Read the header row (column names) of each authorized dataset.

        Deterministic and read-only: lets the model see the real column
        schema so it can propose a genuinely new computation, without the
        model touching any file itself. Handles plain CSV/TSV and OpenSim
        motion/force files (``.mot``/``.frc``), whose column header follows a
        metadata block terminated by an ``endheader`` line.
        """
        if not self.inputs_dir:
            return {}
        schemas = {}
        for asset in assets.values():
            meta = asset["asset"]
            blob = self.inputs_dir / meta["sha256"]
            if not blob.exists():
                continue
            try:
                header, delimiter = self._header_row(blob, meta)
            except (OSError, ValueError):
                continue
            if header:
                reader = csv.reader([header], delimiter=delimiter)
                columns = [name.strip() for name in next(reader, []) if name.strip()]
                if columns:
                    schemas[meta["filename"]] = columns
        return schemas

    @staticmethod
    def _header_row(blob, meta):
        """Return (header_line, delimiter) for one dataset, format-aware."""
        suffix = Path(meta["filename"]).suffix.lower()
        declared = meta.get("delimiter")
        with blob.open("r", encoding="utf-8-sig", newline="") as stream:
            if suffix in (".mot", ".frc"):
                # OpenSim: skip the metadata block up to and including
                # 'endheader', then the next non-empty line is the header.
                for _ in range(200):
                    line = stream.readline()
                    if not line or line.strip().lower() == "endheader":
                        break
                header = stream.readline()
                while header and not header.strip():
                    header = stream.readline()
                return header, declared or "\t"
            header = stream.readline()
            if declared:
                return header, declared
            if suffix == ".tsv" or "\t" in header:
                return header, "\t"
            return header, ","

    def prepare_context(self, source, analysis, assets):
        schemas = self._schemas(assets)
        return context_payload(source, analysis, assets, schemas), schemas

    def validate_response(self, source, analysis, assets, schemas, response, *, digest=None):
        if not isinstance(response, dict) or not isinstance(response.get("recipes"), list):
            return
        context = {
            "context_sha256": digest or response.get("context_sha256"),
            "response_sha256": context_digest(response),
            "model": self.model,
            "evidence_type": self.provenance,
        }
        for index, record in enumerate(response["recipes"]):
            recipe = reason = repair = None
            flags = []
            try:
                normalized = _normalize_model_record(record)
                if isinstance(normalized, dict):
                    normalized, repair = explicit_value_columns(normalized)
                recipe = self._finalize(source, analysis, normalized, assets, schemas)
            except (ValueError, TypeError, KeyError) as exc:
                self.stats["rejected"] += 1
                flags = ["COMPILER_REJECTED", "NEEDS_REPAIR"]
                if isinstance(exc, ProposalRejected):
                    flags.append(exc.flag)
                    reason = str(exc)[:300]
                else:
                    reason = type(exc).__name__
            if self.observe:
                key = self.observe(record, recipe, flags, {**context, "proposal_index": index},
                                   reason, repair)
                if recipe is not None:
                    recipe = {**recipe, "candidate_pool_id": key}
            if recipe is not None:
                yield recipe

    def proposals(self, source, analysis, assets):
        if not assets:
            return
        payload, schemas = self.prepare_context(source, analysis, assets)
        digest = context_digest(payload)
        response = self._cached(digest)
        if response is not None:
            self.stats["cache_hits"] += 1
        else:
            response = self._invoke(payload, digest)
        yield from self.validate_response(
            source, analysis, assets, schemas, response, digest=digest
        )
