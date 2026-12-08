"""Verify versioned Zenodo grants and compile eligible notebook data paths."""

from __future__ import annotations

import ast
import json
import posixpath
import re
from pathlib import PurePosixPath

from scripts import zenodo_factory_analysis as analysis
from scripts import zenodo_factory_recipes as recipes
from scripts import zenodo_task_factory as factory
from scripts.hpc.scitas_intake import CREDENTIAL
from scripts.hpc.scitas_zenodo_recovery import pinned_file

LICENSES = {"cc-by-4.0": "CC-BY-4.0", "cc0-1.0": "CC0-1.0"}
NAMESPACE = 1_000_000_000_000
SENSOR_RECORD = 15130001
SENSOR_COLUMNS = ("Temperature", "Humidity")


def grant(record, record_id):
    """Bind the record's single published grant to its exact version and inventory."""
    metadata = record["metadata"]
    license_id = metadata["license"]["id"]
    doi = metadata["doi"]
    if (
        record["id"] != record_id
        or metadata["access_right"] != "open"
        or license_id not in LICENSES
        or doi.casefold() != f"10.5281/zenodo.{record_id}"
    ):
        raise ValueError("Record has no supported open grant on the exact Zenodo version")
    for row in metadata.get("rights", []):
        if not isinstance(row, dict) or row.get("id") != license_id:
            raise ValueError("Multiple or conflicting record rights statements")
    description = re.sub(r"<[^>]+>", " ", metadata.get("description", ""))
    if re.search(
        r"\b(?:third[- ]party (?:content|software|datasets?|materials?)|"
        r"except where otherwise (?:noted|indicated)|separate licen[cs]e|"
        r"used under (?:a )?licen[cs]e|all rights reserved)\b",
        description,
        re.I,
    ):
        raise ValueError("Record includes an exception requiring asset-specific review")
    authors = [creator["name"] for creator in metadata["creators"]]
    if not authors or not all(isinstance(name, str) and name.strip() for name in authors):
        raise ValueError("Missing depositor attribution")
    return {
        "doi": doi,
        "license": LICENSES[license_id],
        "license_url": f"https://zenodo.org/records/{record_id}#rights",
        "attribution": f"{'; '.join(authors)}. {metadata['title']}. DOI {doi}.",
    }


def verify_notebook(raw, license_id):
    if CREDENTIAL.search(raw):
        raise ValueError("Notebook requires sensitive-content review")
    notebook = json.loads(raw)
    for cell in notebook["cells"]:
        if cell["cell_type"] != "markdown":
            continue
        text = "".join(cell.get("source", ""))
        declared = re.findall(r"SPDX-License-Identifier:\s*([^\n\r]+)", text)
        if any(value.strip() != license_id for value in declared):
            raise ValueError("Notebook-specific license differs from the record grant")
        if re.search(r"\b(?:all rights reserved|separately licen[cs]ed)\b", text, re.I):
            raise ValueError("Notebook rights exception requires review")
    return analysis.inspect_notebook(raw)


def local_ref(reference, virtual_path):
    if reference.startswith("/") or ":" in reference or "\\" in reference:
        return None
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(virtual_path), reference))
    if resolved.startswith(("../", "/")):
        return None
    return resolved


def source_record(record_id, ordinal, file, raw, rights, meta_sha, state):
    fingerprint = factory.batch.sha(raw)
    inspection = verify_notebook(raw, rights["license"])
    name = file["filename"]
    identity = NAMESPACE + record_id * 1_000 + ordinal
    code_receipt = {
        "status": "NOTICE_ACQUIRED",
        "type": "ZENODO_RECORD_CODE_GRANT",
        "sha256": meta_sha,
        "url": rights["license_url"],
        "license": rights["license"],
        "published_file_checksum": file["published_checksum"],
        "attachment": name,
    }
    source = {
        "id": identity,
        "zenodo_record_id": record_id,
        "state": "SOURCE_ACQUIRED",
        "origin": "VERSIONED_ZENODO_RECORD",
        "repository_key": f"zenodo/{record_id}",
        "repository_doi": rights["doi"],
        "source_url": file["url"],
        "path": f"notebooks/{name}",
        "commit": None,
        "article_doi": None,
        "sha256": fingerprint,
        "bytes": len(raw),
        "code_license": code_receipt,
        "analysis": inspection,
    }
    factory.save_blob(state / "notebooks" / f"{fingerprint}.ipynb", raw)
    destination = state / "sources" / f"{identity}.json"
    if destination.exists() and factory.read(destination) != source:
        raise ValueError("Zenodo notebook identity changed across resume")
    if not destination.exists():
        factory.atomic_json(destination, source)
    return source


def data_claim(source, path, file, raw, rights, meta_sha, state, *, member=None):
    if CREDENTIAL.search(raw) or b"\0" in raw:
        raise ValueError("Dataset requires sensitive-content or format review")
    raw.decode("utf-8-sig")
    sha = factory.batch.sha(raw)
    if member is not None and sha != member["sha256"]:
        raise ValueError("Published archive member differs from recovery evidence")
    zenodo = {
        "record_id": source["zenodo_record_id"],
        "filename": file["filename"],
        "published_checksum": file["published_checksum"],
        "metadata_sha256": meta_sha,
    }
    if member:
        zenodo["archive_member"] = member["member"]
        zenodo["archive_sha256"] = file["sha256"]
    name = PurePosixPath(path).name.replace(" ", "_")
    header = raw.split(b"\n", 1)[0]
    delimiter = (
        ";"
        if header.count(b";") > header.count(b",")
        else ("\t" if header.count(b"\t") > header.count(b",") else ",")
    )
    asset = {
        "url": file["url"],
        "sha256": sha,
        "bytes": len(raw),
        "filename": name,
        "license": rights["license"],
        "license_url": rights["license_url"],
        "attribution": rights["attribution"],
        "source_path": path,
        "zenodo": zenodo,
        "delimiter": delimiter,
    }
    recipes.valid_input(asset)
    factory.save_blob(state / "inputs" / sha, raw)
    return {
        "notebook_id": source["id"],
        "notebook_sha256": source["sha256"],
        "path": path,
        "asset": asset,
        "data_rights": "CONTENT_LICENSE_COVERS_DATA",
        "data_license_scope": "VERSIONED_ZENODO_DATA_ATTACHMENT",
        "data_license_evidence_sha256": meta_sha,
    }


def two_column_profile(notebook_bytes):
    notebook = analysis.notebook_document(notebook_bytes)
    methods = {"min", "max", "mean", "std", "median", "quantile"}
    for index, tree, _ in analysis.ast_cells(notebook):
        if tree is None:
            continue
        members = set()
        csv_load = False
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                continue
            operation = call.func.attr
            if operation == "read_csv" and any(
                keyword.arg == "sep"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value == ";"
                for keyword in call.keywords
            ):
                csv_load = True
            value = call.func.value
            if (
                operation not in methods
                or not isinstance(value, ast.Subscript)
                or not isinstance(value.slice, ast.List)
                or tuple(getattr(node, "value", None) for node in value.slice.elts)
                != SENSOR_COLUMNS
                or call.keywords
            ):
                continue
            if operation == "quantile":
                if len(call.args) != 1 or not isinstance(call.args[0], ast.List):
                    continue
                if [getattr(node, "value", None) for node in call.args[0].elts] != [0.25, 0.75]:
                    continue
            elif call.args:
                continue
            members.add(operation)
        loops_over_members = any(
            isinstance(node, ast.For)
            and isinstance(node.iter, ast.Name)
            and node.iter.id == "datasets_preprocessed"
            for node in ast.walk(tree)
        )
        uses_archive_member_names = any(
            isinstance(node, ast.JoinedStr)
            and any(getattr(item, "value", None) == "_preprocessed.csv" for item in node.values)
            for node in ast.walk(tree)
        )
        if csv_load and members == methods and loops_over_members and uses_archive_member_names:
            return index
    return None


def archive_recipes(source, notebook, rights):
    """Reproduce the source cell's per-sensor distributions on exact archive members."""
    if source.get("zenodo_record_id") != SENSOR_RECORD:
        return []
    cell = two_column_profile(notebook)
    if cell is None:
        return []
    result = []
    for claim in sorted(rights, key=lambda row: row["path"]):
        asset = claim["asset"]
        origin = asset.get("zenodo", {})
        member = origin.get("archive_member", "")
        match = re.fullmatch(r"(SENSOR0[1-9])_preprocessed\.csv", member)
        if origin.get("filename") != "Preprocessed.zip" or not match:
            continue
        sensor = match[1]
        for variable in SENSOR_COLUMNS:
            slug = f"{sensor.lower()}_{variable.lower()}_profile"
            spec = {"template": "quantile_profile", "group": [], "columns": [variable]}
            package = {
                **asset,
                "projection": {
                    "delimiter": ";",
                    "mapping": {variable: variable},
                    "pandas_default_na": True,
                },
            }
            result.append(
                {
                    **spec,
                    "id": source["id"],
                    "notebook_sha256": source["sha256"],
                    "slug": slug,
                    "cells": [cell],
                    "metric": "quantile_profile",
                    "output": f"{slug}.json",
                    "title": f"{variable} distribution for cold-room sensor {sensor}",
                    "question": f"Reproduce the seven published {variable.lower()} statistics "
                    f"for cold-room sensor {sensor} from the available measurements.",
                    "inputs": [package],
                    "domain": "Environmental sensor monitoring",
                    "synthesis": "SOURCE_GROUNDED_EXTRACTION",
                    "scientific_relation": "DERIVED_SUBTASK",
                    "oracle_method": "Exact rational moments and linear quantile interpolation.",
                    "output_schema": {"key": [], "values": recipes.metric_names(spec)},
                    "workflow": {
                        "category": "Subflow",
                        "family": source["sha256"],
                        "fingerprint": factory.recipe_key([asset["sha256"], spec, cell]),
                        "cells": [cell],
                        "operations": {**spec, "sensor": sensor},
                    },
                }
            )
    return result


def acquire(record_id, state, budget, recovered=None):
    """Admit published files after independent code and data attachment checks."""
    if recovered:
        recovery = factory.read(recovered / "report.json")
        raw_metadata = (recovered / "metadata" / recovery["metadata_sha256"]).read_bytes()
        if factory.batch.sha(raw_metadata) != recovery["metadata_sha256"]:
            raise ValueError("Recovered metadata checksum changed")
    else:
        raw_metadata = budget.fetch(f"https://zenodo.org/api/records/{record_id}", 1_000_000)
    record = json.loads(raw_metadata)
    rights = grant(record, record_id)
    meta_sha = factory.batch.sha(raw_metadata)
    factory.save_blob(state / "licenses" / meta_sha, raw_metadata)
    files = sorted(record["files"], key=lambda row: row["key"])
    tables = {
        row["key"]: row
        for row in files
        if row["key"].lower().endswith((".csv", ".tsv")) and row["size"] <= 2_000_000
    }
    if not tables and not recovered:
        return {"status": "DATASET_RECOVERY_REQUIRED", "claims": [], "notebooks": 0}
    notebooks = 0
    claims = []
    reviewed_sources = []
    for ordinal, file in enumerate(files):
        if not file["key"].lower().endswith(".ipynb") or file["size"] > 2_000_000:
            continue
        if recovered:
            note = next(
                item for item in recovery["code_evidence"] if item["filename"] == file["key"]
            )
            raw = (recovered / "notebooks" / note["sha256"]).read_bytes()
            if factory.batch.sha(raw) != note["sha256"]:
                raise ValueError("Recovered notebook checksum changed")
        else:
            raw, note = pinned_file(file, record_id, budget)
        source = source_record(record_id, ordinal, note, raw, rights, meta_sha, state)
        notebooks += 1
        try:
            for reference in source["analysis"]["data_paths"]:
                path = local_ref(reference, source["path"])
                base = PurePosixPath(path).name if path else None
                if base not in tables:
                    continue
                if recovered:
                    data = next(
                        item for item in recovery["data_evidence"] if item["filename"] == base
                    )
                    payload = (recovered / "datasets" / data["sha256"]).read_bytes()
                    if factory.batch.sha(payload) != data["sha256"]:
                        raise ValueError("Recovered table checksum changed")
                else:
                    payload, data = pinned_file(tables[base], record_id, budget)
                claims.append(data_claim(source, path, data, payload, rights, meta_sha, state))
            if recovered and record_id == SENSOR_RECORD and two_column_profile(raw) is not None:
                archive = next(
                    row
                    for row in recovery["data_evidence"]
                    if row["filename"] == "Preprocessed.zip"
                )
                for member in archive["csv_members"]:
                    payload = (recovered / "archive-csv" / member["sha256"]).read_bytes()
                    claims.append(
                        data_claim(
                            source,
                            f"Data/Preprocessed/{member['member']}",
                            archive,
                            payload,
                            rights,
                            meta_sha,
                            state,
                            member=member,
                        )
                    )
        except (OSError, ValueError, TypeError, KeyError, StopIteration) as exc:
            reviewed_sources.append({"notebook": file["key"], "reason": str(exc)[:180]})
    return {
        "status": "ADMITTED" if claims else "NO_CHECKSUM_PINNED_DATA_DEPENDENCIES",
        "notebooks": notebooks,
        "claims": claims,
        "review": reviewed_sources,
    }
