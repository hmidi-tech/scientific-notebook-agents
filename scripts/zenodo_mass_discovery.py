"""Mass candidate discovery for the Zenodo task factory.

This implements the "generate first, flag, test, filter later" paradigm. It
inspects every acquired notebook's already-extracted computational graph (the
``subtasks`` produced by ``zenodo_factory_analysis.inspect_notebook``) and emits
one *candidate* record per identifiable computation, with full provenance and a
set of coexisting status flags. It never discards a computation: a missing
dataset, unresolved license, unsupported statistic or possible duplicate becomes
a flag on a retained candidate, not a reason to drop it.

It reuses, and does not rebuild, the existing factory: the AST analysis, the
recipe-identity helper, the supported-template vocabulary, the rights records
and the final-acceptance ledger. Downstream reference execution, evaluator
generation and blinded solving stay in their existing modules; this script only
creates the candidate artifacts those stages consume.

No network, no Docker, no model inference. Pure local inspection and file
writing, so an interrupted run loses at most the candidate being written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts import zenodo_factory_analysis as analysis

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE = ROOT / "data/raw/zenodo-task-factory-phase2"

# Map the AST operation vocabulary to a coarse scientific task type. A subtask
# can touch several operations; the first match in this priority order names it.
TASK_TYPES = [
    ("classification", {"accuracy_score", "roc_auc_score", "average_precision_score"}),
    ("regression", {"linregress", "r2_score", "mean_squared_error", "score"}),
    ("correlation", {"corr", "correlation"}),
    ("numerical_integration", {"integrate", "trapz", "trapezoid"}),
    ("time_series_resampling", {"resample"}),
    ("distribution_summary", {"describe", "quantile", "percentile", "median", "std", "var"}),
    ("grouped_aggregation", {"groupby", "aggregate", "agg", "value_counts"}),
    ("descriptive_statistic", {"mean", "sum", "count"}),
    ("figure_reproduction", analysis.PLOT),
    ("data_transformation", analysis.OUTPUT),
]

# Operations the existing deterministic templates/oracles can already validate
# end to end. Anything outside this set is retained but flagged
# UNSUPPORTED_COMPUTATION until a reviewed program is written.
SUPPORTED_OPS = {
    "mean", "sum", "count", "std", "var", "median", "describe",
    "quantile", "percentile", "groupby", "corr", "correlation",
    "linregress", "r2_score", "mean_squared_error", "integrate",
    "trapz", "trapezoid", "accuracy_score", "value_counts", "aggregate", "agg",
}

RAW = "https://raw.githubusercontent.com"


def _read(path: Path):
    return json.loads(path.read_text())


def classify(operations: list[str]) -> str:
    ops = set(operations)
    for name, members in TASK_TYPES:
        if ops & members:
            return name
    return "unclassified_computation"


def load_sources(state_root: Path) -> list[dict]:
    sources = []
    for path in sorted((state_root / "sources").glob("*.json")):
        sources.append(_read(path))
    return sorted(sources, key=lambda s: s["id"])


def accepted_signatures(ledger_path: Path) -> tuple[set, dict]:
    """(notebook_ids_with_accepted_tasks, {notebook_id: [accepted task cells]})."""
    accepted_nb: set[int] = set()
    cells_by_nb: dict[int, list] = {}
    if not ledger_path.exists():
        return accepted_nb, cells_by_nb
    ledger = _read(ledger_path)
    for row in ledger.get("tasks", []):
        if row.get("status") == "FINAL_ACCEPTED":
            nid = row.get("notebook_id")
            accepted_nb.add(nid)
            cells_by_nb.setdefault(nid, []).append(row.get("task_id"))
    return accepted_nb, cells_by_nb


def rights_index(state_root: Path) -> dict[int, list[dict]]:
    index: dict[int, list[dict]] = {}
    path = state_root / "production-rights.json"
    if path.exists():
        for rec in _read(path):
            index.setdefault(rec["notebook_id"], []).append(rec)
    return index


def code_license_status(source: dict) -> tuple[str | None, str]:
    """Return (spdx, human status) for the source's own repository code."""
    lic = source.get("code_license") or {}
    spdx = lic.get("archived_spdx")
    status = lic.get("status", "UNKNOWN")
    return spdx, status


def cell_sources(raw: bytes) -> dict[int, str]:
    """Map notebook cell index -> raw source text, for provenance."""
    try:
        document = analysis.notebook_document(raw)
    except ValueError:
        return {}
    out = {}
    for index, cell in enumerate(document.cells):
        if cell.cell_type == "code":
            out[index] = cell.source
    return out


def asset_index(state_root: Path) -> dict[tuple[int, str], dict]:
    """Map (notebook_id, notebook_data_path) -> cached asset metadata.

    ``phase2-assets.json`` is the authoritative record of which input bytes the
    factory has already downloaded and checksummed. Using it lets a candidate be
    correctly marked data-available (and gain a pinned URL + checksum) instead of
    being flagged DATA_MISSING when the bytes are in fact on disk.
    """
    path = state_root / "phase2-assets.json"
    index: dict[tuple[int, str], dict] = {}
    if not path.exists():
        return index
    for key, meta in _read(path).items():
        nid_text, _, data_path = key.partition(":")
        try:
            nid = int(nid_text)
        except ValueError:
            continue
        index[(nid, data_path)] = meta
    return index


def resolve_inputs(source: dict, state_root: Path, assets: dict) -> list[dict]:
    """Best-effort pin of each declared data path to a raw GitHub URL + flags.

    This does not download anything. It records the pinned URL, whether the
    bytes are already cached under ``inputs/`` (by the authoritative asset index
    or a matching rights asset), and a per-input availability flag. Unknown
    paths are retained with their notebook-relative path so the candidate still
    carries its real dependency.
    """
    repo = source["repo"]
    commit = source["commit"]
    nid = source["id"]
    rights = {
        rec.get("source_path"): rec
        for rec in (source.get("_rights") or [])
    }
    inputs = []
    for path in source.get("analysis", {}).get("data_paths", []):
        rec = rights.get(path)
        asset = (rec or {}).get("asset") or {}
        cached_asset = assets.get((nid, path))
        sha = asset.get("sha256") or (cached_asset or {}).get("sha256")
        url = asset.get("url") or (cached_asset or {}).get("url") or (
            f"{RAW}/{repo}/{commit}/{path}"
        )
        size = asset.get("bytes") or (cached_asset or {}).get("bytes")
        cached = bool(sha and (state_root / "inputs" / sha).exists())
        inputs.append(
            {
                "notebook_data_path": path,
                "pinned_url": url,
                "license": asset.get("license"),
                "sha256": sha,
                "bytes": size,
                "cached_locally": cached,
                "data_rights": (rec or {}).get("data_rights", "UNREVIEWED"),
            }
        )
    return inputs


def candidate_id(notebook_id: int, cells: list[int], operations: list[str]) -> str:
    digest = hashlib.sha256(
        f"{notebook_id}:{sorted(cells)}:{sorted(operations)}".encode()
    ).hexdigest()[:12]
    return f"cand_zenodo_{notebook_id}_{digest}"


def objective_and_instruction(
    task_type: str,
    operations: list[str],
    slice_source: str,
    headings: list[str],
    inputs: list[dict],
) -> tuple[str, str]:
    """Write an independent scientific objective and a task instruction.

    The text is derived from the detected operations, the notebook section
    headings and the declared inputs. It is a faithful description of the
    computation the source cell performs, authored here (not copied verbatim),
    so it is safe to retain even for rights-pending data.
    """
    op_text = ", ".join(sorted(set(operations)))
    heading = next((h.lstrip("# ").strip() for h in headings if h.strip("# ").strip()), "")
    context = f" in the context of '{heading}'" if heading else ""
    files = ", ".join(i["notebook_data_path"] for i in inputs) or "the notebook's input data"
    readable = task_type.replace("_", " ")
    objective = (
        f"Reproduce the {readable} computed in the source notebook{context}, "
        f"which applies {op_text} to {files}."
    )
    instruction = (
        f"Using {files}, reproduce the {readable} that the source notebook "
        f"performs with the operations: {op_text}. Load the input exactly as "
        "provided, apply the same computation the notebook applies to those "
        "columns, and write the resulting numeric values to "
        "pred_results/output.json as a JSON object. Preserve full numeric "
        "precision. Do not re-download or alter the input data."
    )
    return objective, instruction


def expected_output(task_type: str) -> dict:
    schemas = {
        "classification": {"values": ["accuracy"], "note": "one scalar per group"},
        "regression": {"values": ["ols_slope", "ols_intercept", "r_squared"]},
        "correlation": {"values": ["pearson_r"]},
        "numerical_integration": {"values": ["trapezoidal_integral"]},
        "distribution_summary": {
            "values": ["count", "mean", "sample_std", "minimum", "maximum"]
        },
        "descriptive_statistic": {"values": ["the requested scalar statistic"]},
        "grouped_aggregation": {"values": ["per-group scalar statistics"]},
        "time_series_resampling": {"values": ["resampled aggregate series"]},
        "figure_reproduction": {"values": ["the plotted data series backing the figure"]},
        "data_transformation": {"values": ["the transformed table"]},
    }
    return schemas.get(task_type, {"values": ["the computed numeric result"]})


def build_candidate(
    source: dict,
    subtask: dict,
    state_root: Path,
    accepted_nb: set,
    rights_by_nb: dict,
    assets: dict,
) -> dict:
    nid = source["id"]
    operations = subtask["operations"]
    cells = subtask["slice"]
    task_type = classify(operations)
    source["_rights"] = rights_by_nb.get(nid, [])
    inputs = resolve_inputs(source, state_root, assets)
    spdx, lic_status = code_license_status(source)
    raw = (state_root / "notebooks" / f"{source['sha256']}.ipynb").read_bytes()
    sources_by_cell = cell_sources(raw)
    slice_source = "\n\n# --- cell break ---\n".join(
        sources_by_cell.get(c, "") for c in cells if c in sources_by_cell
    )
    headings = source.get("analysis", {}).get("headings", [])
    objective, instruction = objective_and_instruction(
        task_type, operations, slice_source, headings, inputs
    )

    flags: list[str] = []
    # Computation support flag.
    if not (set(operations) & SUPPORTED_OPS):
        flags.append("UNSUPPORTED_COMPUTATION")
    # Data availability / rights flags (coexist).
    if not inputs:
        flags.append("DATA_MISSING")
    else:
        any_cached = any(i["cached_locally"] for i in inputs)
        covered = any(i["data_rights"] == "CONTENT_LICENSE_COVERS_DATA" for i in inputs)
        if not any_cached:
            flags.append("DATA_MISSING")
        if covered:
            pass  # data rights established at file level
        elif spdx and lic_status in {"NOTICE_ACQUIRED", "ARCHIVED"}:
            flags.append("LICENSE_PENDING_REVIEW")
        else:
            flags.append("LICENSE_PENDING_REVIEW")
    # Duplicate flag: a notebook that already has an accepted task may re-derive
    # the same computation; mark for dedup, never drop.
    if nid in accepted_nb:
        flags.append("POTENTIAL_DUPLICATE")

    status = "GENERATED"
    cid = candidate_id(nid, cells, operations)
    return {
        "candidate_id": cid,
        "status": status,
        "flags": sorted(set(flags)),
        "task_type": task_type,
        "notebook_id": nid,
        "notebook_sha256": source["sha256"],
        "repository_key": source.get("repository_key"),
        "repo": source["repo"],
        "commit": source["commit"],
        "notebook_path": source["path"],
        "article_doi": source.get("article_doi"),
        "source_cells": cells,
        "anchor_cell": subtask["cell"],
        "operations": sorted(operations),
        "scientific_objective": objective,
        "task_instruction": instruction,
        "inputs": inputs,
        "expected_output": expected_output(task_type),
        "code_license_spdx": spdx,
        "code_license_status": lic_status,
        "provenance_source_excerpt": slice_source[:4000],
        "execution_plan": (
            "Pin inputs by the recorded URLs and checksums, project the columns "
            "used in the source cells, generate a reference program for the "
            f"{task_type} computation, execute it in the existing isolated "
            "network-disabled Docker reference runner, and compare against an "
            "independent oracle. Then generate and control a deterministic "
            "evaluator before blinded solving."
        ),
        "verification_plan": (
            "Deterministic independent oracle for supported computations; a "
            "reviewed reference program for the rest. Evaluator validated with "
            "the existing 8-control harness. Blinded Codex solve with verified "
            "isolation."
        ),
    }


def generate(state_root: Path, run_dir: Path, limit: int | None) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    tasks_dir = run_dir / "tasks"
    tasks_dir.mkdir(exist_ok=True)
    accepted_nb, _ = accepted_signatures(ROOT / "reports/final-acceptance.json")
    rights_by_nb = rights_index(state_root)
    assets = asset_index(state_root)

    sources = load_sources(state_root)
    acquired = [
        s for s in sources
        if s["state"] == "SOURCE_ACQUIRED" and "duplicate_content_of" not in s
    ]
    # Deduplicate by notebook content so identical notebooks are inspected once.
    seen_content: set[str] = set()
    unique = []
    for s in acquired:
        if s["sha256"] in seen_content:
            continue
        seen_content.add(s["sha256"])
        unique.append(s)

    # Unexploited notebooks (no accepted task) first, then partially exploited.
    unique.sort(key=lambda s: (s["id"] in accepted_nb, s["id"]))

    jsonl = run_dir / "candidates.jsonl"
    seen_candidate: set[str] = set()
    counts: dict[str, int] = {}
    flag_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    inspected = 0
    generated = 0
    with jsonl.open("w") as stream:
        for source in unique:
            subtasks = source.get("analysis", {}).get("subtasks", [])
            if not subtasks:
                inspected += 1
                continue
            inspected += 1
            for subtask in subtasks:
                candidate = build_candidate(
                    source, subtask, state_root, accepted_nb, rights_by_nb, assets
                )
                cid = candidate["candidate_id"]
                if cid in seen_candidate:
                    continue
                seen_candidate.add(cid)
                stream.write(json.dumps(candidate) + "\n")
                task_dir = tasks_dir / cid
                task_dir.mkdir(exist_ok=True)
                (task_dir / "candidate.json").write_text(
                    json.dumps(candidate, indent=2) + "\n"
                )
                (task_dir / "task_instruction.txt").write_text(
                    candidate["task_instruction"] + "\n"
                )
                generated += 1
                counts[candidate["status"]] = counts.get(candidate["status"], 0) + 1
                type_counts[candidate["task_type"]] = (
                    type_counts.get(candidate["task_type"], 0) + 1
                )
                for flag in candidate["flags"]:
                    flag_counts[flag] = flag_counts.get(flag, 0) + 1
                if limit and generated >= limit:
                    break
            if limit and generated >= limit:
                break

    summary = {
        "state_root": str(state_root),
        "notebooks_inspected": inspected,
        "unique_acquired_notebooks": len(unique),
        "candidates_generated": generated,
        "candidate_artifacts_saved": generated,
        "status_counts": counts,
        "flag_counts": flag_counts,
        "task_type_counts": type_counts,
        "candidates_jsonl": str(jsonl),
        "tasks_dir": str(tasks_dir),
    }
    (run_dir / "production-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "experiments/runs/mass_production_01"
    )
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents and output != ROOT:
        raise SystemExit("Output directory must be inside this checkout")
    summary = generate(args.state, output, args.limit)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
