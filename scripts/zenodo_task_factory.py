#!/usr/bin/env python3
"""Rank, inspect, convert and export bounded batches of pinned Zenodo notebooks."""

import argparse
import fcntl
import json
import posixpath
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile, mkdtemp
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Reuse the bounded HTTPS downloader inspected for the recovery study.
from experiments.track_b_recovery_estimate.retrieve import (  # noqa: E402
    LIMIT,
    RAW,
    blob_hash,
    fetch,
)
from scripts import zenodo_d3_batch as batch  # noqa: E402
from scripts import zenodo_factory_recipes as recipes  # noqa: E402
from scripts import zenodo_factory_synthesis as synthesis  # noqa: E402
from scripts.zenodo_factory_analysis import LOAD, inspect_notebook  # noqa: E402

ROOT = batch.ROOT
CATALOG = ROOT / "reports/zenodo-reproducible-notebooks.json"
RECIPES = ROOT / "experiments/zenodo_d3_factory/recipes.json"
DEFAULT = ROOT / "data/raw/zenodo-task-factory"
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
COMMIT = re.compile(r"[a-f0-9]{40}")
LICENSE_LOCKS = {}


def private_root(value):
    value = value.resolve()
    allowed = (ROOT / "data/raw", ROOT / ".local", ROOT / "experiments/runs")
    if not any(parent in value.parents for parent in allowed):
        raise ValueError("Choose a private state directory in this worktree")
    return value


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def read(path):
    return batch.parse_json(path.read_bytes())


def source_key(repo, commit, path):
    return (repo.casefold(), commit, path)


def normalized_row(row, *, recovered=False):
    notebook_id = row.get("id" if recovered else "notebook_id")
    repo, commit = row.get("repository"), row.get("source_commit")
    path = row.get("path" if recovered else "notebook_path")
    if type(notebook_id) is not int or notebook_id <= 0:
        raise ValueError("Expected a positive notebook ID")
    if any(value is not None and not isinstance(value, str) for value in (repo, commit, path)):
        raise ValueError(f"Expected string source fields for notebook {notebook_id}")
    repo = (repo or "").strip("/")
    commit = (commit or "").lower()
    path = path or ""
    preselected = (
        bool(row.get("license_key")) if recovered else row["matches_exploratory_license_filter"]
    )
    if type(preselected) is not bool:
        raise ValueError(f"Nonboolean license flag for notebook {notebook_id}")
    url = urlsplit(row.get("notebook_url") or "")
    domain = row.get("domain") if recovered else url.hostname
    verified_path = (
        domain == "github.com"
        and REPO.fullmatch(repo)
        and COMMIT.fullmatch(commit)
        and not PurePosixPath(path).is_absolute()
        and ".." not in PurePosixPath(path).parts
        and "\\" not in path
        and PurePosixPath(path).suffix.casefold() == ".ipynb"
    )
    return {
        "id": notebook_id,
        "repo": repo,
        "repository_key": repo.casefold() or None,
        "commit": commit,
        "path": path,
        "language": row.get("language"),
        "article_doi": row.get("doi" if recovered else "article_doi"),
        "archived_code_license": row.get(
            "license_key" if recovered else "archived_repository_license"
        ),
        "license_preselected": preselected,
        "origin": "RECOVERY" if recovered else "CATALOG",
        "supported": bool(verified_path),
    }


def rank_score(row):
    name = PurePosixPath(row["path"]).stem.lower()
    path = row["path"].lower()
    components = {
        "preselected_license": 50 * row["license_preselected"],
        "scientific_analysis_name": 15
        * bool(re.search(r"analy|result|figure|validat|metric|stat|gait|climat", name)),
        "data_name": 8 * bool(re.search(r"data|measure|force|observation|score|csv", name)),
        "research_article": 4 * bool(row["article_doi"]),
        "setup_or_documentation": -18
        * bool(re.search(r"setup|install|how.to|workflow|overview|intro", name)),
        "tutorial_or_example": -12
        * bool(re.search(r"(?:^|/)(?:doc|docs|examples?|demos?|tutorials?)/", path)),
        "heavy_compute_hint": -9
        * bool(re.search(r"train|align|simulate|cnn|deep|segmen|mcmc", name)),
        "python": 6 * (row["language"] == "python"),
    }
    return components


def ranked_queue(recovered=None, reprocess=False):
    known = {value["notebook_id"] for value in batch.candidates().values()} | {22652}
    for manifest in RECIPES.parent.glob("batch-*/candidates.json"):
        known.update(item["notebook_id"] for item in read(manifest).values())
    historic = {9251, 22508}
    rows = [normalized_row(row) for row in read(CATALOG)["notebooks"]]
    if recovered:
        rows.extend(normalized_row(row, recovered=True) for row in read(recovered)["sample"])
    seen = set()
    for row in rows:
        if row["id"] in seen:
            raise ValueError(f"Repeated notebook ID: {row['id']}")
        seen.add(row["id"])
        components = rank_score(row)
        row.update(score=sum(components.values()), score_factors=components)
        if row["id"] == 6959:
            row["exclusion"] = "DATA_RIGHTS_UNRESOLVED"
        elif row["id"] in known and not reprocess:
            row["exclusion"] = "EXISTING_CANDIDATE"
        elif row["id"] in historic and not reprocess:
            row["exclusion"] = "HISTORICALLY_REVIEWED"
        elif not row["supported"] or row["language"] != "python":
            row["exclusion"] = "UNSUPPORTED_SOURCE"
    rows.sort(key=lambda row: (-row["score"], row["id"]))
    seen_sources = {}
    for row in rows:
        if "exclusion" in row:
            continue
        key = source_key(row["repo"], row["commit"], row["path"])
        if key in seen_sources:
            row.update(exclusion="DUPLICATE_SOURCE", duplicate_of=seen_sources[key])
        else:
            seen_sources[key] = row["id"]
    return rows


def fetch_retry(url, limit, attempts=3):
    for attempt in range(attempts):
        try:
            return fetch(url, limit)
        except HTTPError as exc:
            if exc.code not in {408, 429, 500, 502, 503, 504} or attempt == attempts - 1:
                raise
        except (URLError, TimeoutError):
            if attempt == attempts - 1:
                raise
        time.sleep(2**attempt)
    raise AssertionError("Unreachable retry state")


def fetch_license_notice(row, root, *, fetcher=None):
    download = fetcher or fetch_retry
    for filename in ("LICENSE", "License", "LICENSE.md", "LICENSE.txt", "COPYING"):
        url = f"{RAW}/{row['repo']}/{row['commit']}/{filename}"
        try:
            payload = download(url, 100_000)
        except HTTPError as exc:
            if exc.code == 404:
                continue
            raise
        digest = batch.sha(payload)
        save_blob(root / "licenses" / digest, payload)
        return {
            "url": url,
            "sha256": digest,
            "archived_spdx": row["archived_code_license"],
            "status": "NOTICE_ACQUIRED",
        }
    return {"status": "UNVERIFIED", "reason": "No license notice at the probed pinned paths"}


def repository_path(notebook_path, reference):
    if not reference or reference.startswith("/") or "\\" in reference or ":" in reference:
        raise ValueError("Expected a repository-relative path")
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(notebook_path), reference))
    if resolved == ".." or resolved.startswith("../") or ".git" in resolved.split("/"):
        raise ValueError("Input path escapes the pinned repository")
    return resolved


def source_bytes(row, root, *, fetcher=None):
    download = fetcher or fetch_retry
    path = row["path"]
    visited = []
    for _ in range(4):
        if path in visited:
            raise ValueError("Notebook pointer loop")
        visited.append(path)
        equivalent = next(
            (
                item
                for item in load_sources(root)
                if item["state"] == "SOURCE_ACQUIRED"
                and item["repository_key"] == row["repository_key"]
                and item["commit"] == row["commit"]
                and item.get("resolved_path", item["path"]) == path
            ),
            None,
        )
        if equivalent:
            data = (root / "notebooks" / f"{equivalent['sha256']}.ipynb").read_bytes()
            if batch.sha(data) != equivalent["sha256"]:
                raise ValueError("Cached pointer target hash differs")
            return data, path, visited
        raw = download(f"{RAW}/{row['repo']}/{row['commit']}/{quote(path, safe='/')}", LIMIT)
        if len(raw) > 512 or raw.lstrip().startswith(b"{"):
            return raw, path, visited
        try:
            target = raw.decode("utf-8").strip()
        except UnicodeDecodeError:
            return raw, path, visited
        if not re.fullmatch(r"[A-Za-z0-9_./ +()%-]+\.ipynb", target):
            return raw, path, visited
        path = repository_path(path, target)
    raise ValueError("Notebook pointer depth exceeded")


def fetch_license(row, root, *, fetcher=None):
    identity = batch.sha(f"{row['repository_key']}@{row['commit']}".encode())
    cache = root / "license-receipts" / f"{identity}.json"
    with LICENSE_LOCKS.setdefault(identity, Lock()):
        if cache.exists():
            return read(cache)
        result = (
            fetch_license_notice(row, root, fetcher=fetcher)
            if fetcher
            else fetch_license_notice(row, root)
        )
        atomic_json(cache, result)
        return result


def save_blob(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent) as stream:
        stream.write(payload)
        stream.flush()
        try:
            path.hardlink_to(stream.name)
        except FileExistsError:
            if path.read_bytes() != payload:
                raise ValueError("Content cache differs from requested bytes") from None


def acquire_one(row, root, retry=False, *, fetcher=None):
    receipt = root / "sources" / f"{row['id']}.json"
    if receipt.exists():
        old = read(receipt)
        if (old["repo"], old["commit"], old["path"]) != (row["repo"], row["commit"], row["path"]):
            raise ValueError(f"Source identity drift for notebook {row['id']}")
        if old["state"] == "SOURCE_ACQUIRED" or not retry:
            if old["state"] == "SOURCE_ACQUIRED":
                data = (root / "notebooks" / f"{old['sha256']}.ipynb").read_bytes()
                if batch.sha(data) != old["sha256"]:
                    raise ValueError(f"Cached notebook hash mismatch for {row['id']}")
            return old, False
    url = f"{RAW}/{row['repo']}/{row['commit']}/{quote(row['path'], safe='/')}"
    result = {**row, "source_url": url, "state": "BLOCKED"}
    started = time.monotonic()
    try:
        raw, path, visited = (
            source_bytes(row, root, fetcher=fetcher) if fetcher else source_bytes(row, root)
        )
        digest = batch.sha(raw)
        result.update(sha256=digest, git_blob_sha1_computed=blob_hash(raw), bytes=len(raw))
        if len(visited) > 1:
            result.update(resolved_path=path, pointer_chain=visited)
        result["analysis"] = inspect_notebook(raw)
        save_blob(root / "notebooks" / f"{digest}.ipynb", raw)
        result["state"] = "SOURCE_ACQUIRED"
    except (OSError, ValueError, RecursionError) as exc:
        result["reason"] = f"{type(exc).__name__}: {exc}"
    if result["state"] == "SOURCE_ACQUIRED":
        try:
            result["code_license"] = (
                fetch_license(row, root, fetcher=fetcher) if fetcher else fetch_license(row, root)
            )
        except (OSError, ValueError) as exc:
            result["code_license"] = {
                "status": "UNVERIFIED",
                "reason": f"{type(exc).__name__}: {exc}",
            }
        result["data_license"] = "UNREVIEWED"
    result["elapsed_seconds"] = round(time.monotonic() - started, 6)
    atomic_json(receipt, result)
    return result, True


def load_sources(root):
    items = sorted((read(p) for p in (root / "sources").glob("*.json")), key=lambda x: x["id"])
    seen = {}
    for item in items:
        if item["state"] == "SOURCE_ACQUIRED":
            if item["sha256"] in seen:
                item["duplicate_content_of"] = seen[item["sha256"]]
            else:
                seen[item["sha256"]] = item["id"]
    return items


def synthesis_queue(root, reviewed):
    ids = {recipe["id"] for recipe in reviewed}
    rows = []
    for source in load_sources(root):
        found = source.get("analysis", {})
        data_calls = sum(
            bool(set(cell["calls"]) & LOAD) for cell in found.get("relevant_cells", [])
        )
        count = len(found.get("subtasks", []))
        imports = len(found.get("imports", []))
        score = source["score"] + 4 * min(data_calls, 4) + 2 * min(count, 5) - min(imports, 20)
        reason = source.get("reason")
        if reason is None and source["id"] not in ids:
            if source.get("duplicate_content_of"):
                reason = "Duplicate notebook content"
            elif not count:
                reason = "No AST-recognized scientific computation"
            elif not data_calls:
                reason = "No recognized data loader; trace input provenance manually"
            else:
                reason = "Review input availability, data rights and scientific oracle"
        rows.append(
            {
                "id": source["id"],
                "score": score,
                "source_state": source["state"],
                "scientific_signals": count,
                "data_loading_cells": data_calls,
                "imports": imports,
                "reviewed_recipe": source["id"] in ids,
                "review_reason": reason,
            }
        )
    return sorted(rows, key=lambda row: (-row["score"], row["id"]))


def summarize(root):
    sources = load_sources(root)
    queue = read(root / "queue.json") if (root / "queue.json").exists() else []
    validation = [read(p) for p in (root / "tasks").glob("*/state.json")]
    return {
        "ranked": len(queue),
        "exploratory_license_matches": sum(row["license_preselected"] for row in queue),
        "normalized_repositories": len(
            {row["repository_key"] for row in queue if row["repository_key"]}
        ),
        "sources": len(sources),
        "source_states": dict(Counter(item["state"] for item in sources)),
        "unique_acquired_contents": sum(
            x["state"] == "SOURCE_ACQUIRED" and "duplicate_content_of" not in x for x in sources
        ),
        "subtask_signals": sum(
            len(item.get("analysis", {}).get("subtasks", [])) for item in sources
        ),
        "source_failures": dict(
            Counter(item["reason"] for item in sources if item["state"] == "BLOCKED")
        ),
        "task_states": dict(Counter(item["state"] for item in validation)),
        "conversion_attempts": sum(item.get("attempts", 0) for item in validation),
        "inference_invocations": model_inference_invocations(root),
    }


def model_inference_invocations(root):
    """Count reserved live synthesis calls from the budget ledger.

    The reservation ledger is the single source of truth for how many live
    provider/CLI calls the factory made (one entry per reserved call). Reading
    it keeps the summary honest instead of hardcoding zero when real inference
    occurred; it returns 0 only when no ledger exists.
    """
    ledger = root / "model-synthesis-cache" / "model-budget.json"
    if not ledger.exists():
        return 0
    try:
        data = json.loads(ledger.read_text())
    except (ValueError, OSError):
        return 0
    calls = data.get("calls")
    if isinstance(calls, list):
        return len(calls)
    reserved = data.get("reserved")
    return reserved if isinstance(reserved, int) else 0


def select(queue, ids, limit, root, retry):
    if ids:
        rows = {row["id"]: row for row in queue}
        missing = set(ids) - rows.keys()
        if missing:
            raise ValueError(f"Notebook IDs not in queue: {sorted(missing)}")
        return [rows[i] for i in dict.fromkeys(ids) if "exclusion" not in rows[i]]
    rows = []
    for row in queue:
        if "exclusion" in row:
            continue
        p = root / "sources" / f"{row['id']}.json"
        if not p.exists() or (retry and read(p)["state"] == "BLOCKED"):
            rows.append(row)
            if len(rows) == limit:
                break
    return rows


def asset_bytes(root, item, *, cached_only=False):
    recipes.valid_input(item)
    path = root / "inputs" / item["sha256"]
    if not path.exists():
        if cached_only or item.get("zenodo"):
            raise ValueError(f"Cached-only input missing: {item['filename']}")
        data = download_asset(item["url"], item["bytes"])
        if len(data) != item["bytes"] or batch.sha(data) != item["sha256"]:
            raise ValueError("Downloaded input differs from the reviewed checksum")
        save_blob(path, data)
    data = path.read_bytes()
    if len(data) != item["bytes"] or batch.sha(data) != item["sha256"]:
        raise ValueError("Cached input differs from the reviewed checksum")
    return data


def download_asset(url, size):
    if url != recipes.UCI_ADULT:
        return fetch_retry(url, size)
    with urlopen(Request(url, headers={"User-Agent": "SNA-task-factory"}), timeout=12) as body:
        if body.url != url:
            raise ValueError("Unexpected endpoint for the UCI source")
        if int(body.headers.get("Content-Length", 0)) > size:
            raise ValueError("Response exceeds byte budget")
        return body.read(size + 1)


def recipe_key(value):
    return batch.sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


# Scalar summary schemas used to detect stale multi-column recipes, such as
# task_zenodo_22604_model_53ec7a5710. Reviewed conditional counts record their
# input roles explicitly in the workflow.
SINGLE_COLUMN_VALUE_SETS = (
    {"count", "mean", "sample_std", "minimum", "maximum"},  # describe
    {"mean"},
    {"std"},
    {"count"},
    {"sum"},
    {"min"},
    {"max"},
    {"median"},
)


def projected_columns(config):
    """Columns delivered by the manifest's input projections."""
    columns = set()
    for item in config.get("source", {}).get("data", []):
        projection = item.get("projection") or {}
        mapping = projection.get("mapping") or {}
        columns.update(projection.get("result_columns", mapping.values()))
    return columns


def reviewed_conditional_count(config, projected):
    """Check the exact source-reviewed equality-filter and category-count schema."""
    workflow = config.get("workflow")
    schema = config["output_schema"]
    if (
        schema["values"] != ["count"]
        or config.get("synthesis") != "CURATOR_REVIEWED"
        or config.get("oracle_source") != "SOURCE_DERIVED"
        or config.get("scientific_relation") != "SOURCE_REPRODUCTION"
        or len(config["source"]["data"]) != 1
        or not isinstance(workflow, dict)
        or workflow.get("category") != "Subflow"
    ):
        return False
    operations = workflow.get("operations")
    if not isinstance(operations, dict) or operations.keys() != {"filters", "outcome"}:
        return False
    outcome, filters = operations["outcome"], operations["filters"]
    if (
        not isinstance(outcome, str)
        or not outcome
        or schema.get("key") != [outcome]
        or not isinstance(filters, (list, tuple))
        or not filters
        or not all(
            isinstance(predicate, (list, tuple))
            and len(predicate) == 2
            and isinstance(predicate[0], str)
            and predicate[0]
            and isinstance(predicate[1], str)
            for predicate in filters
        )
    ):
        return False
    filter_columns = {column for column, _ in filters}
    return (
        len(filter_columns) == len(filters)
        and outcome not in filter_columns
        and projected == filter_columns | {outcome}
    )


def export_consistency(config):
    """Re-validate a stored manifest against current recipe rules at export time.

    Reference validation happened when the task was first prepared, possibly
    under older rules. The export step is the last gate before a task leaves
    for a delivery package, so it must re-check the invariants that acceptance
    depends on rather than trusting a stale ``REFERENCE_VALIDATED`` flag:

      * a describe/summary output schema may consume one measured column
        (with an explicit role check for reviewed conditional counts);
      * the output schema must be present and nonempty.

    Returns ``None`` when consistent, or a short reason string when the
    manifest must be rejected. It never mutates anything.
    """
    schema = config.get("output_schema")
    if not schema or not schema.get("values"):
        return "manifest has no output schema"
    values = set(schema["values"])
    if any(values == allowed for allowed in SINGLE_COLUMN_VALUE_SETS):
        projected = projected_columns(config)
        measured = projected - set(schema.get("key", []))
        if len(measured) > 1 and not reviewed_conditional_count(config, projected):
            return (
                "describe/summary schema over "
                f"{len(measured)} projected columns {sorted(measured)}; "
                "single-column arity rule rejects it"
            )
    return None


def prepare_task(root, source, recipe, payload, *, cached_only=False, repaired_program=None):
    task_id = recipes.task_identity(recipe)
    raw = (root / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
    if batch.sha(raw) != source["sha256"] or source["sha256"] != recipe["notebook_sha256"]:
        raise ValueError("Recipe notebook hash differs from the acquired source")
    if not recipe["cells"] or not all(
        type(i) is int and 0 <= i < source["analysis"]["cell_count"] for i in recipe["cells"]
    ):
        raise ValueError("Recipe requires reviewed source cell indices")
    if source["code_license"]["status"] != "NOTICE_ACQUIRED":
        raise ValueError("Pinned upstream code license was not verified")
    if (
        not 1 <= len(recipe["inputs"]) <= 4
        or not recipes.BASENAME.fullmatch(recipe["output"])
        or not recipe["output"].endswith(".json")
    ):
        raise ValueError("Expected one to four reviewed inputs and a bounded JSON result name")
    datasets = {}
    for item in recipe["inputs"]:
        if item["filename"] in datasets:
            raise ValueError("Duplicate packaged input filename")
        datasets[item["filename"]] = asset_bytes(root, item, cached_only=cached_only)
    instruction, reference, oracle, datasets = recipes.synthesize(ROOT, recipe, datasets)
    if repaired_program is not None:
        compile(repaired_program, "gold_program.py", "exec")
        reference = repaired_program
    files = {
        "task_instruction.txt": instruction,
        "gold_program.py": reference,
        **{f"benchmark/datasets/{n}": data for n, data in datasets.items()},
    }
    for name, content in files.items():
        save_blob(payload / name, content)
    config = {
        "task_id": task_id,
        "notebook_id": source["id"],
        "title": recipe["title"],
        "output": recipe["output"],
        "recipe_sha256": recipe_key(recipe),
        "source": {
            "origin": source["origin"],
            "notebook": source["source_url"],
            "notebook_sha256": source["sha256"],
            "commit": source["commit"],
            "article_doi": source["article_doi"],
            "cells": recipe["cells"],
            "code_license": source["code_license"],
            "data": recipe["inputs"],
            **{
                field: source[field]
                for field in ("repository_doi", "provenance_correction")
                if source.get(field)
            },
        },
        "atol": batch.ATOL,
        "rtol": batch.RTOL,
        "expected_rows": len(oracle),
        "expected_values": sum(len(row["values"]) for row in oracle),
        "files": {n: {"bytes": len(data), "sha256": batch.sha(data)} for n, data in files.items()},
    }
    for field in (
        "synthesis",
        "scientific_relation",
        "domain",
        "oracle_method",
        "oracle_source",
        "output_schema",
        "workflow",
        "environment",
    ):
        if field in recipe:
            config[field] = recipe[field]
    return config, oracle


def process_task(source, recipe, root, args):
    from scripts import zenodo_factory_repair as recovery

    task = root / "tasks" / recipes.task_identity(recipe)
    task.mkdir(parents=True, exist_ok=True)
    with (task / ".task.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = task_attempt(source, recipe, root, args)
        limit = min(args.attempts, 3)
        while getattr(args, "auto_repair", False) and result.get("attempts", limit) < limit:
            if result.get("state") != "FAILED" or "payload" not in result:
                break
            task = root / "tasks" / result["task_id"]
            program = (task / result["payload"] / "gold_program.py").read_bytes()
            repaired = recovery.repair(program, recipe, result["reason"])
            if repaired is None:
                break
            result = task_attempt(source, recipe, root, args, repaired_program=repaired)
        return result


def task_attempt(source, recipe, root, args, *, repaired_program=None):
    from scripts import zenodo_factory_repair as recovery

    started = time.monotonic()
    task_id = recipes.task_identity(recipe)
    task = root / "tasks" / task_id
    status_file = task / "state.json"
    history = read(status_file) if status_file.exists() else {}
    attempts = history.get("attempts", 0)
    if history.get("state") == "REFERENCE_VALIDATED":
        if history["recipe_sha256"] != recipe_key(recipe):
            raise ValueError(
                f"Validated recipe changed for {task_id}. Select a fresh state directory."
            )
        batch.checked_payload(
            read(task / "manifest.json"), task / history.get("payload", "candidate")
        )
        return history
    if attempts >= args.attempts or (attempts and not (args.retry_failed or repaired_program)):
        return history
    task.mkdir(parents=True, exist_ok=True)
    run = task / f"attempt_{attempts + 1:02d}"
    # The staged attempt remains available if the process is interrupted.
    run.mkdir(exist_ok=True)
    receipt = run / "reference-receipt.json"
    payload = run / "candidate"
    status = {
        "task_id": task_id,
        "notebook_id": source["id"],
        "attempts": attempts + 1,
        "recipe_sha256": recipe_key(recipe),
        "state": "BLOCKED",
        "phase": "PREPARATION",
    }
    if repaired_program is not None:
        status["repair"] = {
            "category": recovery.classification(history["reason"]),
            "program_sha256": batch.sha(repaired_program),
        }
    try:
        config, oracle = prepare_task(
            root,
            source,
            recipe,
            payload,
            cached_only=getattr(args, "cached_only", False),
            repaired_program=repaired_program,
        )
        atomic_json(task / "manifest.json", config)
        atomic_json(task / "oracle.json", oracle)
        status.update(
            state="CANDIDATE_PREPARED",
            phase="REFERENCE",
            payload=str(payload.relative_to(task)),
        )
        if not receipt.exists():
            ref_run = Path(mkdtemp(dir=run, prefix="docker-"))
            result = batch.execute_reference(
                task_id,
                config,
                payload,
                ref_run,
                None,
                oracle_rows=oracle,
                manifest_hash=recipe_key(config),
                execution_seconds=args.execution_seconds,
                **({"executor": args.executor} if getattr(args, "executor", None) else {}),
            )
            atomic_json(receipt, result)
        else:
            result = read(receipt)
        status.update(state=result["status"], receipt=str(receipt.relative_to(root)))
        if result.get("reason"):
            status["reason"] = result["reason"]
    except (OSError, ValueError, KeyError, ZeroDivisionError, StopIteration) as exc:
        status.update(state="BLOCKED", reason=f"{type(exc).__name__}: {exc}")
    status["elapsed_seconds"] = round(time.monotonic() - started, 6)
    if "reason" in status:
        status["failure_category"] = recovery.classification(status["reason"])
    atomic_json(run / "state.json", status)
    atomic_json(status_file, status)
    return status


def process_batch(root, args):
    source_rows = {row["id"]: row for row in load_sources(root)}
    selected = read(args.recipes)
    work = []
    rejected = []
    seen_identity = {}
    legacy = batch.candidates()
    for recipe in selected:
        if args.id and recipe["id"] not in args.id:
            continue
        # A malformed recipe must not crash the whole batch. Resolve its task
        # identity defensively and reject it on its own if even that fails.
        try:
            task_id = recipes.task_identity(recipe)
        except (ValueError, KeyError, TypeError) as exc:
            rejected.append(
                {
                    "task_id": None,
                    "notebook_id": recipe.get("id"),
                    "state": "BLOCKED",
                    "reason": f"{type(exc).__name__}: {exc}",
                    "phase": "PREPARATION",
                }
            )
            continue
        # A duplicate task identity, a legacy-ID collision or a structurally
        # unsupported schema is rejected for this one recipe only; the rest of
        # the batch proceeds. Previously any of these raised and aborted the
        # entire run before a single reference executed.
        reason = None
        if task_id in seen_identity:
            reason = (
                "Duplicate task identity "
                f"(already produced by notebook {seen_identity[task_id]})"
            )
        elif task_id in legacy:
            reason = "Factory recipe collides with a legacy task ID"
        else:
            try:
                recipes.supported_recipe(recipe)
            except (ValueError, KeyError, TypeError) as exc:
                reason = f"{type(exc).__name__}: {exc}"
        if reason is not None:
            rejected.append(
                {
                    "task_id": task_id,
                    "notebook_id": recipe["id"],
                    "state": "BLOCKED",
                    "reason": reason,
                    "phase": "PREPARATION",
                }
            )
            continue
        seen_identity[task_id] = recipe["id"]
        source = source_rows.get(recipe["id"])
        if source is None or source["state"] != "SOURCE_ACQUIRED":
            continue
        if "duplicate_content_of" in source:
            continue
        work.append((source, recipe))
    missing = {
        item["sha256"]: item["bytes"]
        for _, recipe in work
        for item in recipe["inputs"]
        if not (root / "inputs" / item["sha256"]).exists()
    }
    if sum(missing.values()) > 30_000_000:
        raise ValueError("Select fewer recipes to keep reviewed dataset downloads below 30 MB")
    for record in rejected:
        print(json.dumps(record))
    with ThreadPoolExecutor(max_workers=args.execution_workers) as executor:
        pending = [executor.submit(process_task, *pair, root, args) for pair in work]
        for (_, recipe), future in zip(work, pending, strict=True):
            try:
                result = future.result()
            except (OSError, ValueError, KeyError, TypeError) as exc:
                result = {
                    "task_id": recipes.task_identity(recipe),
                    "state": "BLOCKED",
                    "reason": f"{type(exc).__name__}: {exc}",
                }
            print(json.dumps(result))


def propose_recipes(root, args):
    if not args.output:
        raise ValueError("synthesize requires --output")
    output = args.output.resolve()
    if ROOT not in output.parents:
        raise ValueError("Synthesis output must be in this checkout")
    access = read(args.rights) if args.rights else []
    backends = [synthesis.TemplateBackend()]
    if args.session_recipes:
        backends.append(synthesis.SessionBackend(read(args.session_recipes)))
    model_backend = None
    if getattr(args, "model_synthesis", False):
        cache_dir = root / "model-synthesis-cache"
        command = None
        transport = None
        provider = getattr(args, "backend_provider", "cli")
        if args.execute_models:
            if not 1 <= args.inference_budget <= 200:
                raise ValueError("Live model synthesis needs a 1–200 call budget")
            if provider == "swissai":
                # HTTP transport to the Swiss AI research platform. The key is
                # read from the environment inside the client at call time; it
                # is never passed here, logged, or cached.
                from scripts import zenodo_swissai_backend as swissai

                config = swissai.SwissAIConfig(
                    model=args.model or swissai.VERIFIED_MODEL,
                    enable_thinking=args.swissai_thinking,
                    max_tokens=args.model_max_tokens,
                    timeout=args.model_timeout,
                )
                transport = swissai.make_transport(config)
            else:
                if not args.model_command:
                    raise ValueError("Live CLI synthesis needs an authorized --model-command")
                command = args.model_command
            budget_marker = cache_dir / "model-budget-ceiling"
            budget_marker.parent.mkdir(parents=True, exist_ok=True)
            budget_marker.write_text(str(args.inference_budget))
        live = command or transport
        model_backend = synthesis.ModelBackend(
            cache_dir,
            command=command,
            transport=transport,
            budget_dir=cache_dir if live else None,
            model=args.model,
            timeout=args.model_timeout,
            provenance="SYNTHETIC_BACKEND" if args.synthetic_backend else "UNATTENDED_MODEL",
            inputs_dir=root / "inputs",
        )
        backends.append(model_backend)
    selected, decisions = [], []
    for source in load_sources(root):
        if args.id and source["id"] not in args.id:
            continue
        if source["state"] != "SOURCE_ACQUIRED" or "duplicate_content_of" in source:
            continue
        raw = (root / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
        if batch.sha(raw) != source["sha256"]:
            decisions.append(
                {"id": source["id"], "state": "BLOCKED", "reason": "Notebook cache hash mismatch"}
            )
            continue
        try:
            analysis = inspect_notebook(raw)
            assets = synthesis.approved_assets(access, source["id"])
            produced = [
                spec for backend in backends for spec in backend.proposals(source, analysis, assets)
            ]
        except (ValueError, TypeError, KeyError) as exc:
            decisions.append({"id": source["id"], "state": "BLOCKED", "reason": str(exc)})
            continue
        selected.extend(produced)
        decisions.append(
            {
                "id": source["id"],
                "signals": len(analysis["subtasks"]),
                "dependencies": analysis["imports"],
                "paths": analysis["data_paths"],
                "automatic_signals": len(analysis["automatic_proposals"]),
                "state": "PROPOSED" if produced else "BLOCKED",
                "reason": None
                if produced
                else "No supported computation with approved data provenance",
                "proposals": [recipes.task_identity(spec) for spec in produced],
            }
        )
    atomic_json(output, selected)
    atomic_json(root / "synthesis-decisions.json", decisions)
    summary = {"proposals": len(selected), "sources_examined": len(decisions)}
    if model_backend is not None:
        summary["model_synthesis"] = model_backend.stats
    print(json.dumps(summary))


def export(root, args):
    out = args.output.resolve()
    delivery_root = ROOT / "experiments/zenodo_d3_factory"
    if delivery_root not in out.parents:
        private_root(out)
    selection = []
    for state in sorted((root / "tasks").glob("*/state.json")):
        result = read(state)
        if not (
            result["state"] == "REFERENCE_VALIDATED"
            and (not args.id or result["notebook_id"] in args.id)
            and (not args.task or result["task_id"] == args.task)
        ):
            continue
        task_dir = state.parent
        # An operator-recorded invalidation sentinel overrides a stale
        # REFERENCE_VALIDATED flag. The evidence stays on disk; it is never
        # exported or reused as a receipt.
        if (task_dir / "INVALIDATED.json").exists():
            print(
                json.dumps(
                    {
                        "task_id": result["task_id"],
                        "export": "SKIPPED_INVALIDATED",
                        "reason": read(task_dir / "INVALIDATED.json").get(
                            "reason", "task marked invalidated"
                        ),
                    }
                )
            )
            continue
        # Re-validate the stored manifest against current recipe rules. A task
        # validated under older rules (e.g. a two-column describe from before
        # the arity guard) is refused here rather than silently re-exported.
        manifest = read(task_dir / "manifest.json")
        reason = export_consistency(manifest)
        if reason is not None:
            print(
                json.dumps(
                    {
                        "task_id": result["task_id"],
                        "export": "SKIPPED_INCONSISTENT",
                        "reason": reason,
                    }
                )
            )
            continue
        selection.append((task_dir, result))
    if not selection or (args.action == "creation-plan" and len(selection) != 1):
        raise ValueError("Select validated tasks for export, or one validated task for creation")
    incremental = args.incremental and args.action == "export"
    if incremental and out == delivery_root / "batch-01":
        raise ValueError("Batch 01 is frozen")
    out.mkdir(parents=True, exist_ok=incremental)
    manifest_path, readiness_path = out / "candidates.json", out / "readiness.json"
    manifests = read(manifest_path) if manifest_path.exists() else {}
    readiness = read(readiness_path) if readiness_path.exists() else {}
    for task, state in selection:
        config = read(task / "manifest.json")
        task_id = config["task_id"]
        source = task / state.get("payload", "candidate")
        batch.checked_payload(config, source)
        if task_id in manifests and manifests[task_id] != config:
            raise ValueError(f"Incremental export cannot replace {task_id}")
        destination = out / "matched_tasks" / task_id
        if destination.exists():
            batch.checked_payload(config, destination)
        else:
            destination.parent.mkdir(exist_ok=True)
            staged = Path(mkdtemp(dir=out, prefix=".export-"))
            batch.copy_candidate(config, source, staged).rename(destination)
            staged.rmdir()
        src = config["source"]["code_license"]["sha256"]
        save_blob(out / "licenses" / f"{src}.txt", (root / "licenses" / src).read_bytes())
        manifests[task_id] = config
        ready = {**state, "d3_creation": "NOT_RUN", "blinded_solver": "NOT_RUN"}
        ready.pop("payload", None)
        receipt = out / "evidence" / f"{task_id}.json"
        frozen = read(root / state["receipt"])
        if receipt.exists():
            if read(receipt) != frozen:
                raise ValueError(f"Incremental export cannot replace the receipt for {task_id}")
        else:
            atomic_json(receipt, frozen)
        ready["receipt"] = receipt.relative_to(out).as_posix()
        oracle = (task / "oracle.json").read_bytes()
        oracle_copy = out / "verification" / f"{task_id}.json"
        save_blob(oracle_copy, oracle)
        ready["oracle_sha256"] = batch.sha(oracle)
        readiness.setdefault(task_id, ready)
    atomic_json(manifest_path, manifests)
    atomic_json(readiness_path, readiness)
    if args.action == "creation-plan":
        engine = f"claude_cli:{args.model}" if args.backend == "claude_cli" else args.backend
        filter_opts = ["--filter-model", args.model] if args.backend == "claude_cli" else []
        common = ["python", "run_d3_creation_workflow.py", "--output-dir", str(out / "creation")]
        p = str(out / "creation")
        stages = [
            [
                *common,
                "--start-from",
                "1",
                "--stop-at",
                "1",
                "--input-dir",
                str(out / "matched_tasks"),
                "--filter-backend",
                args.backend,
                "--filter-workers",
                "1",
                *filter_opts,
            ],
            [
                "python",
                str(Path(__file__).resolve()),
                "reference",
                "--package",
                str(out),
                "--task",
                next(iter(manifests)),
                "--filtered",
                f"{p}/step1_filtered",
                "--output",
                str(out / "after_filter"),
            ],
            [
                *common,
                "--start-from",
                "3",
                "--stop-at",
                "3",
                "--input-dir",
                str(out / "after_filter/step2_executed"),
                "--judge-engine",
                engine,
                "--judge-workers",
                "1",
            ],
            [
                *common,
                "--start-from",
                "4",
                "--stop-at",
                "4",
                "--input-dir",
                f"{p}/step3_validated",
                "--eval-engine",
                engine,
                "--eval-workers",
                "1",
            ],
        ]
        atomic_json(
            out / "creation-plan.json",
            {
                "status": "NOT_RUN",
                "maximum_inference_invocations": args.inference_budget,
                "expected_cli_invocations": 4,
                "argv_by_stage": stages,
            },
        )


def replay_after_filter(root, args):
    if args.package:
        config, oracle, source = verified_export(args.package, args.task)
    else:
        task = root / "tasks" / args.task
        config = read(task / "manifest.json")
        state = read(task / "state.json")
        if state["state"] != "REFERENCE_VALIDATED":
            raise ValueError("Select a reference-validated factory candidate")
        source = task / state.get("payload", "candidate")
        oracle = read(task / "oracle.json")
    run = batch.new_run(args.output)
    batch.checked_payload(config, source)
    return batch.execute_reference(
        args.task,
        config,
        source,
        run,
        args.filtered,
        oracle_rows=oracle,
        manifest_hash=recipe_key(config),
        execution_seconds=args.execution_seconds,
    )


def verified_export(package, task_id):
    if not re.fullmatch(r"task_zenodo_[0-9]+(?:_[a-z][a-z0-9_]{1,40})?", task_id):
        raise ValueError("Invalid Zenodo task identifier")
    config = read(package / "candidates.json")[task_id]
    status = read(package / "readiness.json")[task_id]
    receipt = read(package / "evidence" / f"{task_id}.json")
    oracle = (package / "verification" / f"{task_id}.json").read_bytes()
    essential = {"gold_program.py", "task_instruction.txt"}
    files = config["files"].keys()
    datasets = files - essential
    dataset_path = re.compile(r"benchmark/datasets/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,65}")
    if (
        config["task_id"] != task_id
        or receipt["task_id"] != task_id
        or receipt["manifest_sha256"] != recipe_key(config)
        or receipt["status"] != "REFERENCE_VALIDATED"
        or status["state"] != "REFERENCE_VALIDATED"
        or status["oracle_sha256"] != batch.sha(oracle)
        or not essential <= files
        or not datasets
        or not all(dataset_path.fullmatch(path) for path in datasets)
        or not recipes.BASENAME.fullmatch(config["output"])
    ):
        raise ValueError("Export fails its reviewed candidate, receipt or oracle contract")
    source = package / "matched_tasks" / task_id
    batch.checked_payload(config, source)
    return config, batch.parse_json(oracle), source


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "rank",
            "acquire",
            "batch",
            "status",
            "export",
            "creation-plan",
            "reference",
            "synthesize",
            "create",
            "solver-export",
        ),
    )
    parser.add_argument("--state", type=Path, default=DEFAULT)
    parser.add_argument("--recovered", type=Path)
    parser.add_argument("--rights", type=Path)
    parser.add_argument("--session-recipes", type=Path)
    parser.add_argument("--recipes", type=Path, default=RECIPES)
    parser.add_argument("--cached-only", action="store_true")
    parser.add_argument("--id", type=int, nargs="+")
    parser.add_argument("--limit", type=int, default=12, choices=range(1, 41), metavar="1–40")
    parser.add_argument(
        "--download-workers", type=int, default=6, choices=range(1, 9), metavar="1–8"
    )
    parser.add_argument(
        "--execution-workers", type=int, default=2, choices=range(1, 5), metavar="1–4"
    )
    parser.add_argument(
        "--execution-seconds", type=int, default=20, choices=range(1, 61), metavar="1–60"
    )
    parser.add_argument("--attempts", type=int, default=2, choices=range(1, 5), metavar="1–4")
    parser.add_argument("--inference-budget", type=int, default=0)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--creation-only", action="store_true", help="Stop after Stage 4 without evaluator controls")
    parser.add_argument("--auto-repair", action="store_true")
    parser.add_argument("--reprocess", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--package", type=Path)
    parser.add_argument("--backend", choices=("claude_cli", "codex_cli"), default="claude_cli")
    parser.add_argument("--model")
    parser.add_argument("--task")
    parser.add_argument("--filtered", type=Path)
    parser.add_argument("--incremental", action="store_true")
    parser.add_argument("--workflow", type=Path)
    parser.add_argument(
        "--model-timeout", type=int, default=120, choices=range(1, 241), metavar="1–240"
    )
    parser.add_argument("--execute-models", action="store_true")
    parser.add_argument("--model-synthesis", action="store_true")
    parser.add_argument(
        "--synthetic-backend",
        action="store_true",
        help="Label model proposals SYNTHETIC_BACKEND (stand-in CLI, not a real provider).",
    )
    parser.add_argument("--model-command", nargs="+")
    parser.add_argument(
        "--backend-provider",
        choices=("cli", "swissai"),
        default="cli",
        help="Live synthesis transport: argument-list CLI (default) or Swiss AI HTTP.",
    )
    parser.add_argument(
        "--swissai-thinking",
        action="store_true",
        help="Enable server-side thinking (default off; thinking returns null content).",
    )
    parser.add_argument(
        "--model-max-tokens",
        type=int,
        default=2048,
        choices=range(64, 8193),
        metavar="64–8192",
    )
    parser.add_argument("--reviewed-evaluators", type=Path)
    args = parser.parse_args()
    if (
        args.action not in ("creation-plan", "create")
        and not (args.action == "synthesize" and args.model_synthesis)
        and args.inference_budget != 0
    ):
        parser.error(
            "Factory synthesis consumes zero provider calls. "
            "Supply reviewed recipes for model-assisted synthesis."
        )
    if args.id and len(set(args.id)) > 40:
        parser.error("Select at most 40 unique IDs per batch")
    if args.task and not re.fullmatch(r"task_zenodo_[0-9]+(?:_[a-z][a-z0-9_]{1,40})?", args.task):
        parser.error("Invalid Zenodo task identifier")
    root = private_root(args.state)
    if args.action in ("create", "solver-export"):
        from scripts import zenodo_factory_creation as creation

        return creation.run_cli(args)
    if args.action == "synthesize":
        propose_recipes(root, args)
        return 0
    if args.action in ("rank", "acquire", "batch"):
        queue = ranked_queue(args.recovered, args.reprocess)
        atomic_json(root / "queue.json", queue)
        if args.action in ("acquire", "batch") and not args.cached_only:
            selected = select(queue, args.id, args.limit, root, args.retry_failed)
            with ThreadPoolExecutor(max_workers=args.download_workers) as executor:
                fetched = list(
                    executor.map(lambda row: acquire_one(row, root, args.retry_failed), selected)
                )
            print(
                json.dumps(
                    {
                        "selected": len(selected),
                        "acquisition_attempts": sum(changed for _, changed in fetched),
                    }
                )
            )
        if args.action in ("acquire", "batch"):
            reviewed = read(args.recipes) if args.recipes.exists() else []
            atomic_json(root / "synthesis-queue.json", synthesis_queue(root, reviewed))
        if args.action == "batch":
            process_batch(root, args)
    elif args.action in ("export", "creation-plan"):
        if not args.output:
            parser.error("--output is required")
        if args.action == "creation-plan" and args.backend == "claude_cli" and not args.model:
            parser.error("--model is required for a Claude creation plan")
        if args.action == "creation-plan" and args.inference_budget not in (0, 4):
            parser.error("A single creation plan expects four CLI calls, or zero for a dry plan")
        export(root, args)
    elif args.action == "reference":
        if not (args.task and args.output and args.filtered):
            parser.error("reference requires --task, --output and --filtered")
        result = replay_after_filter(root, args)
        print(json.dumps(result))
        return int(result["status"] != "REFERENCE_VALIDATED")
    print(json.dumps(summarize(root), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
