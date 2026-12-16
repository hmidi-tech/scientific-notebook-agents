"""Recompute the paper's corpus statistics from the private 1,064-task handoff.

Inputs are private curator material that is not in Git: the extracted handoff
directory (``evidence-ledger.PRIVATE.csv``) and the extracted union
(``matched_tasks/``). The tracked task packs under
``experiments/zenodo_task_handoff/packs/`` provide the same-pool candidate
comparison. Outputs are aggregate statistics only (no instructions, programs,
datasets or gold outputs) and are written to ``paper/data/``:

* ``union_metrics.json``: unit counts, concentration and evidence coverage.
* ``rarefaction.csv``: distinct units at equal task budgets, per pool.
* ``pack_gate.json``: exact versus semantic filtering on the same candidates.
* ``robustness.json``: sensitivity of richness to the structural proxy,
  merge/split examples, the suspected-overlap pairs, the matched-source
  comparison and the provenance of archived-output comparisons.
* ``abundances.json``: family-size vectors (counts only, no labels) from which
  the analytical rarefaction expectation is recomputed without private data.

Usage::

    python scripts/paper_union_audit.py \\
        --handoff <dir with evidence-ledger.PRIVATE.csv> \\
        --union <dir with matched_tasks/>

Runs no task code and makes no network or model calls.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from scientific_notebook_agents.corpus_diversity import (  # noqa: E402
    concentration,
    expected_richness,
    jaccard,
    method_signature,
    normalized_program_hash,
    normalized_text_hash,
    rarefaction,
    shingles,
)

PACKS = ROOT / "experiments" / "zenodo_task_handoff" / "packs"
OUT = ROOT / "paper" / "data"
SEED = 42
REPLICATES = 2000
UNION_SHA256 = "b9e3a284ecff43e29d855b69fc1577550316460b9685a53d23f49462072e0cf6"
# Packs whose validated cases entered the union; a01 is NOT_VALIDATED and s05
# was not integrated (see docs/SCIENTIFIC_TASK_FACTORY.md).
EXCLUDED_PACKS = {"a01_acquired", "s05_algorithms"}
# Explicit category for each free-text rejection reason (no keyword guessing).
REASON_MAP = ROOT / "paper" / "config" / "free_text_reasons.json"
POOLS = {
    "template_groupby": {"GROUPBY_AGGREGATION"},
    "named_method": {"NAMED_METHOD", "NAMED_METHOD_SHARED_DISPATCHER"},
}


def _sha_files(directory: Path) -> str:
    """Content hash of a directory; a missing directory never collides."""
    if not directory.is_dir():
        return f"missing:{directory.as_posix()}"
    digest = hashlib.sha256()
    for path in sorted(p for p in directory.rglob("*") if p.is_file()):
        digest.update(path.relative_to(directory).as_posix().encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def load_tasks(handoff: Path, union: Path) -> list[dict]:
    ledger = list(csv.DictReader((handoff / "evidence-ledger.PRIVATE.csv").open()))
    tasks = []
    for row in ledger:
        task_dir = union / "matched_tasks" / row["task_id"]
        if not task_dir.is_dir():
            raise SystemExit(f"union lacks task directory for {row['task_id']}")
        comp_path = task_dir / "computation.json"
        computation = json.loads(comp_path.read_text()) if comp_path.exists() else None
        program = (task_dir / "gold_program.py").read_text()
        instruction = (task_dir / "task_instruction.txt").read_text()
        provenance = json.loads((task_dir / "provenance.json").read_text())
        tasks.append(
            {
                **row,
                "instruction_hash": normalized_text_hash(instruction),
                "instruction_shingles": shingles(instruction),
                "program_bytes": row["reference_program_sha256"],
                "program_ast": normalized_program_hash(program),
                "program_skeleton": normalized_program_hash(program, abstract_constants=True),
                "method": method_signature(computation, row["diversity_family"], row["task_id"]),
                "method_fine": method_signature(
                    computation, row["diversity_family"], row["task_id"], fine=True
                ),
                "dataset": _sha_files(task_dir / "benchmark" / "datasets"),
                "dataset_files": sorted(
                    p.name for p in (task_dir / "benchmark" / "datasets").rglob("*") if p.is_file()
                ),
                "notebook": row["source_notebook_id"] or f"missing:{row['task_id']}",
                "origin": provenance.get("analysis_origin") or "NOT_RECORDED",
                "archive_kind": _archive_kind(task_dir),
            }
        )
    return tasks


def _archive_kind(task_dir: Path) -> str:
    """Which previously stored output, if any, the handoff compared against.

    Mirrors ``scripts/reexecute_references.py``: archived files are pipeline
    outputs stored in the task package (a pack validation reference, an earlier
    oracle result or evaluation files), never an original notebook output.
    """
    if (task_dir / "validation-reference.json").exists():
        return "PACK_VALIDATION_REFERENCE"
    if (task_dir / "independent-oracle-result.json").exists():
        return "EARLIER_ORACLE_RESULT"
    if (task_dir / "benchmark" / "eval_programs").is_dir():
        return "EARLIER_EVALUATION_FILES"
    return "NONE_STORED"


UNITS = (
    "instruction_hash",
    "program_bytes",
    "program_ast",
    "program_skeleton",
    "method",
    "method_fine",
    "dataset",
    "notebook",
)


def unit_table(tasks: list[dict]) -> dict:
    return {
        "tasks": len(tasks),
        **{unit: len({t[unit] for t in tasks}) for unit in UNITS},
    }


def nearest_neighbor_similarity(tasks: list[dict]) -> dict:
    """Max instruction Jaccard (word 3-grams) to any other task in the pool."""
    sims = []
    for i, a in enumerate(tasks):
        best = 0.0
        for j, b in enumerate(tasks):
            if i != j:
                best = max(best, jaccard(a["instruction_shingles"], b["instruction_shingles"]))
        sims.append(best)
    sims.sort()
    return {
        "median": statistics.median(sims) if sims else None,
        "share_ge_0.8": sum(s >= 0.8 for s in sims) / len(sims) if sims else None,
        "share_ge_0.5": sum(s >= 0.5 for s in sims) / len(sims) if sims else None,
    }


def evidence_tables(tasks: list[dict]) -> dict:
    fields = (
        "historical_correctness_evidence",
        "evidence_label",
        "reexecution",
        "evaluator_controls",
        "archived_output_match",
        "dataset_license",
        "origin",
        "archive_kind",
    )
    out = {}
    for field in fields:
        table = defaultdict(Counter)
        for t in tasks:
            table[t["diversity_family"]][t[field]] += 1
            table["ALL"][t[field]] += 1
        out[field] = {fam: dict(sorted(c.items())) for fam, c in sorted(table.items())}
    return out


def pack_gate(
    union: list[tuple[str, frozenset]], excluded: frozenset[str] = frozenset(EXCLUDED_PACKS)
) -> dict:
    """Exact deduplication versus the recorded semantic review, same candidates.

    ``union`` holds (operation label, instruction shingles) for every union task.
    Packs in ``excluded`` are skipped (by default the two packs that did not
    contribute to the union); pass an empty set for the survivorship check.
    """
    union_methods = {label for label, _ in union}
    reason_map = json.loads(REASON_MAP.read_text())["categories"]
    candidates = []
    for pack in sorted(p for p in PACKS.iterdir() if p.is_dir()):
        if pack.name in excluded or not (pack / "spec.json").exists():
            continue
        spec = json.loads((pack / "spec.json").read_text())
        check_path = pack / "check.json"
        check = json.loads(check_path.read_text()) if check_path.exists() else {}
        rejected = json.loads((pack / "rejected.json").read_text())
        for method, case in spec.items():
            question = case.get("question", "")
            in_union = f"method:{method}" in union_methods
            reason = rejected.get(method)
            reason_source = None
            if reason is not None:
                head = reason.split(":", 1)[0].strip()
                if head.isupper():
                    category = head
                elif method in reason_map:
                    category = reason_map[method]
                else:
                    raise SystemExit(
                        f"free-text rejection of {pack.name}/{method} has no category in "
                        f"{REASON_MAP.relative_to(ROOT)}; adjudicate it explicitly"
                    )
                reason_source = "EXPLICIT_LABEL" if head.isupper() else "ADJUDICATED_FREE_TEXT"
                decision = "REJECTED_" + category
            elif check.get(method) != "OK":
                decision = "FAILED_VALIDATION"
            elif in_union:
                decision = "ACCEPTED"
            else:
                decision = "HELD_BY_OVERLAP_GATE"
            candidates.append(
                {
                    "pack": pack.name,
                    "method": method,
                    "decision": decision,
                    "reason": reason,
                    "reason_source": reason_source,
                    "question_hash": normalized_text_hash(question),
                    "shingles": shingles(question),
                }
            )
    # Exact baseline: a candidate is a duplicate if its normalized question text
    # or its method name already appeared earlier in pack order.
    seen_text, seen_name, exact_dups = set(), set(), 0
    for c in candidates:
        dup = c["question_hash"] in seen_text or c["method"] in seen_name
        c["exact_duplicate"] = dup
        exact_dups += dup
        seen_text.add(c["question_hash"])
        seen_name.add(c["method"])
    # Lexical baseline: max Jaccard to any *earlier* candidate.
    for i, c in enumerate(candidates):
        c["max_prior_jaccard"] = max(
            (jaccard(c["shingles"], p["shingles"]) for p in candidates[:i]), default=0.0
        )
    # Order-free variants: compare with every *other* candidate, earlier or
    # later, so the result does not depend on the (alphabetical) pack order.
    text_counts = Counter(c["question_hash"] for c in candidates)
    name_counts = Counter(c["method"] for c in candidates)
    for i, c in enumerate(candidates):
        c["exact_any"] = text_counts[c["question_hash"]] > 1 or name_counts[c["method"]] > 1
        c["max_any_jaccard"] = max(
            (jaccard(c["shingles"], p["shingles"]) for j, p in enumerate(candidates) if j != i),
            default=0.0,
        )
    # Lexical baseline 2: max Jaccard to any union instruction except the
    # candidate's own task. Only an accepted candidate has its own task in the
    # union; a rejected one is compared with every union task, including an
    # accepted task that reuses its method name.
    for c in candidates:
        own = f"method:{c['method']}" if c["decision"] == "ACCEPTED" else None
        c["max_union_jaccard"] = max(
            (jaccard(c["shingles"], sh) for label, sh in union if label != own), default=0.0
        )
    decisions = Counter(c["decision"] for c in candidates)
    dup_sem = [c for c in candidates if c["decision"] == "REJECTED_DUPLICATE"]
    accepted = [c for c in candidates if c["decision"] == "ACCEPTED"]

    def share(rows, thr):
        return sum(r["max_prior_jaccard"] >= thr for r in rows) / len(rows) if rows else None

    return {
        "pool": (
            "validated task packs integrated in the union (a01, s05 excluded)"
            if excluded
            else "all tracked task packs (survivorship check)"
        ),
        "excluded_packs": sorted(excluded),
        "candidates": len(candidates),
        "decisions": dict(sorted(decisions.items())),
        "exact_duplicates_flagged": exact_dups,
        "exact_flagged_among_semantic_duplicates": sum(c["exact_duplicate"] for c in dup_sem),
        "semantic_duplicates": len(dup_sem),
        "lexical_max_prior_jaccard_median": {
            "semantic_duplicates": _median([c["max_prior_jaccard"] for c in dup_sem]),
            "accepted": _median([c["max_prior_jaccard"] for c in accepted]),
        },
        "lexical_max_union_jaccard_median": {
            "semantic_duplicates": _median([c["max_union_jaccard"] for c in dup_sem]),
            "accepted": _median([c["max_union_jaccard"] for c in accepted]),
        },
        "exact_any_order_among_semantic_duplicates": sum(c["exact_any"] for c in dup_sem),
        "exact_any_order_flagged": sum(c["exact_any"] for c in candidates),
        "lexical_max_any_jaccard_median": {
            "semantic_duplicates": _median([c["max_any_jaccard"] for c in dup_sem]),
            "accepted": _median([c["max_any_jaccard"] for c in accepted]),
        },
        "duplicate_reason_source": dict(Counter(c["reason_source"] for c in dup_sem)),
        "pack_order": "alphabetical by pack directory name; not the review order",
        "lexical_auc_duplicates_vs_accepted": {
            key: auc_with_bootstrap(
                [c[key] for c in dup_sem], [c[key] for c in accepted], seed=SEED
            )
            for key in ("max_prior_jaccard", "max_any_jaccard", "max_union_jaccard")
        },
        "semantic_duplicate_detail": [
            {
                "pack": c["pack"],
                "method": c["method"],
                "reason": c["reason"],
                "reason_source": c["reason_source"],
                "exact_duplicate": c["exact_duplicate"],
                "max_prior_jaccard": round(c["max_prior_jaccard"], 3),
                "max_any_jaccard": round(c["max_any_jaccard"], 3),
            }
            for c in dup_sem
        ],
        "lexical_share_ge_0.5": {
            "semantic_duplicates": share(dup_sem, 0.5),
            "accepted": share(accepted, 0.5),
        },
        "note": (
            "Reviewer decisions were made by model agents and are not ground truth; "
            "agreement with a lexical baseline is reported, not accuracy."
        ),
    }


PROXY_LEVELS = (
    ("program_bytes", "exact program bytes"),
    ("program_ast", "canonical AST"),
    ("program_skeleton", "AST without literals (skeleton)"),
    ("skeleton_method", "skeleton + declared operation"),
    ("method", "declared operation label"),
    ("method_fine", "operation + statistic set"),
)


def proxy_sensitivity(rows: list[dict]) -> dict:
    """Richness of one pool under increasingly coarse structural proxies.

    Also counts *merges* (one skeleton carrying several declared operations)
    and *splits* (one declared operation spread over several skeletons).
    """

    def unit(t: dict, key: str):
        if key == "skeleton_method":
            return (t["program_skeleton"], t["method"])
        return t[key]

    by_skeleton, by_method = defaultdict(set), defaultdict(set)
    for t in rows:
        by_skeleton[t["program_skeleton"]].add(t["method"])
        by_method[t["method"]].add(t["program_skeleton"])
    return {
        "tasks": len(rows),
        "richness": {key: len({unit(t, key) for t in rows}) for key, _ in PROXY_LEVELS},
        "unlabelled_tasks": sum(t["method"].startswith("unlabelled:") for t in rows),
        "skeletons_with_several_operations": sum(len(v) > 1 for v in by_skeleton.values()),
        "max_operations_per_skeleton": max((len(v) for v in by_skeleton.values()), default=0),
        "operations_with_several_skeletons": sum(len(v) > 1 for v in by_method.values()),
    }


def merge_examples(tasks: list[dict]) -> dict:
    """Concrete false-merge cases of the skeleton proxy (labels are public names)."""
    dispatch = [t for t in tasks if t["diversity_family"] == "NAMED_METHOD_SHARED_DISPATCHER"]
    groups = defaultdict(list)
    for t in dispatch:
        groups[t["program_skeleton"]].append(t["method"].split(":", 1)[-1])
    largest = max(groups.values(), key=len) if groups else []
    groupby = [t for t in tasks if t["diversity_family"] == "GROUPBY_AGGREGATION"]
    by_program = defaultdict(list)
    for t in groupby:
        by_program[t["program_bytes"]].append(t)
    big = max(by_program.values(), key=len) if by_program else []
    return {
        "dispatcher_largest_skeleton": {
            "tasks": len(largest),
            "distinct_operations": len(set(largest)),
            "examples": sorted(set(largest))[:6],
        },
        "groupby_largest_program": {
            "tasks": len(big),
            "distinct_statistic_sets": len({t["method_fine"] for t in big}),
            "distinct_operators": len({t["method"] for t in big}),
        },
        "groupby_operator_split": {
            "operator": "groupby",
            "skeletons": len({t["program_skeleton"] for t in groupby if t["method"] == "groupby"}),
        },
    }


_FLAG_ROW = re.compile(r"^\| `(task_[^`]+)` \| `([^`]+)` \| (HIGH|MEDIUM|LOW) \|")


def flagged_overlaps(tasks: list[dict], flags_md: Path) -> dict:
    """Do the model-flagged overlapping pairs share a structural unit?

    A pair in different skeletons is a candidate *false split* of the proxy:
    the methods are related (e.g. a special case or monotone transform) but
    their programs differ.
    """
    by_id = {t["task_id"]: t for t in tasks}
    by_method = defaultdict(list)
    for t in tasks:
        by_method[t["method"].split(":", 1)[-1]].append(t)
    pairs = []
    for line in flags_md.read_text().splitlines():
        match = _FLAG_ROW.match(line)
        if not match:
            continue
        task, other_method, confidence = match.groups()
        a, matches = by_id.get(task), by_method.get(other_method, [])
        # A method label shared by several tasks cannot identify the partner.
        if a is None or len(matches) != 1:
            reason = "TASK_UNKNOWN" if a is None else f"PARTNER_MATCHES_{len(matches)}"
            pairs.append({"task": task, "resolved": False, "reason": reason})
            continue
        b = matches[0]
        pairs.append(
            {
                "task": task,
                "other": b["task_id"],
                "confidence": confidence,
                "resolved": True,
                "same_program": a["program_bytes"] == b["program_bytes"],
                "same_skeleton": a["program_skeleton"] == b["program_skeleton"],
                "same_dataset": a["dataset"] == b["dataset"],
                "instruction_jaccard": round(
                    jaccard(a["instruction_shingles"], b["instruction_shingles"]), 3
                ),
            }
        )
    resolved = [p for p in pairs if p["resolved"]]
    return {
        "source": "DUPLICATE_FLAGS.md (model audit, not ground truth)",
        "pairs": len(pairs),
        "resolved": len(resolved),
        "same_skeleton": sum(p["same_skeleton"] for p in resolved),
        "same_program": sum(p["same_program"] for p in resolved),
        "same_dataset": sum(p["same_dataset"] for p in resolved),
        "instruction_jaccard_median": _median([p["instruction_jaccard"] for p in resolved]),
        "instruction_jaccard_max": max((p["instruction_jaccard"] for p in resolved), default=None),
        "detail": pairs,
    }


def matched_source(pools: dict[str, list[dict]], budgets: list[int]) -> dict:
    """Both routes restricted to the source notebooks they share.

    Holding the source notebooks fixed removes one confounder of the pool
    comparison (which notebooks were chosen); generators and datasets still
    differ, so the comparison remains observational.
    """
    a, b = pools["template_groupby"], pools["named_method"]
    shared = {t["notebook"] for t in a} & {t["notebook"] for t in b}
    # Placeholders for a missing notebook ID are unique per task, never shared.
    sub = {name: [t for t in rows if t["notebook"] in shared] for name, rows in pools.items()}
    limit = min(len(rows) for rows in sub.values())
    ks = [k for k in budgets if k <= limit] + ([limit] if limit not in budgets else [])
    out = {
        "shared_notebooks": len(shared),
        "tasks": {name: len(rows) for name, rows in sub.items()},
        "units": {name: unit_table(rows) for name, rows in sub.items()},
        "rarefaction": {},
    }
    for name, rows in sub.items():
        for unit in ("program_skeleton", "method", "dataset"):
            sizes = Counter(t[unit] for t in rows).values()
            out["rarefaction"].setdefault(name, {})[unit] = [
                {**r, "expected": expected_richness(sizes, r["k"])}
                for r in rarefaction([t[unit] for t in rows], ks, replicates=REPLICATES, seed=SEED)
            ]
    return out


def abundance_vectors(pools: dict[str, list[dict]]) -> dict:
    """Sorted family sizes per pool and unit; enough for analytical rarefaction."""
    return {
        name: {
            unit: sorted(Counter(t[unit] for t in rows).values(), reverse=True)
            for unit in ("method", "program_skeleton", "dataset", "notebook")
        }
        for name, rows in pools.items()
    }


def auc_with_bootstrap(
    positives: list[float], negatives: list[float], *, seed: int, replicates: int = 2000
) -> dict:
    """Probability that a duplicate scores higher than an accepted candidate.

    Mann-Whitney AUC (ties count one half) with a percentile bootstrap interval
    that resamples both groups. 0.5 means no separation; values below 0.5 mean
    duplicates score *lower*, so no similarity threshold can flag them first.
    """
    import random

    def auc(pos, neg):
        if not pos or not neg:
            return None
        wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
        return wins / (len(pos) * len(neg))

    if not positives or not negatives:
        return {
            "auc": None,
            "bootstrap_95": None,
            "n_duplicates": len(positives),
            "n_accepted": len(negatives),
        }
    rng = random.Random(seed)
    draws = sorted(
        auc(rng.choices(positives, k=len(positives)), rng.choices(negatives, k=len(negatives)))
        for _ in range(replicates)
    )
    return {
        "auc": auc(positives, negatives),
        "bootstrap_95": [
            draws[int(0.025 * (replicates - 1))],
            draws[int(0.975 * (replicates - 1))],
        ],
        "n_duplicates": len(positives),
        "n_accepted": len(negatives),
    }


def evidence_programs(tasks: list[dict]) -> dict:
    """Reference programs behind the group-by tasks without a correctness receipt."""
    rows = [
        t
        for t in tasks
        if t["diversity_family"] == "GROUPBY_AGGREGATION"
        and t["historical_correctness_evidence"] == "UNVERIFIED"
    ]
    return {
        "tasks": len(rows),
        "programs": len({t["program_bytes"] for t in rows}),
        "program_operation_paths": len({(t["program_bytes"], t["method"]) for t in rows}),
    }


def top_dataset_files(rows: list[dict], top: int = 5) -> list[dict]:
    """File names of the most used input datasets (public data, names only)."""
    counts = Counter(t["dataset"] for t in rows)
    names = {}
    for t in rows:
        names.setdefault(t["dataset"], t["dataset_files"])
    return [{"files": names[d], "tasks": n} for d, n in counts.most_common(top)]


def _median(values):
    return statistics.median(values) if values else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--union", type=Path, required=True)
    parser.add_argument("--union-zip", type=Path, help="Optional: verify its SHA-256.")
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()

    if args.union_zip:
        digest = hashlib.sha256(args.union_zip.read_bytes()).hexdigest()
        if digest != UNION_SHA256:
            raise SystemExit(f"union SHA-256 mismatch: {digest}")

    tasks = load_tasks(args.handoff, args.union)
    pools = {
        name: [t for t in tasks if t["diversity_family"] in fams] for name, fams in POOLS.items()
    }

    metrics = {
        "status": "MEASURED_IN_THIS_RUN",
        "source": {
            "union_sha256": UNION_SHA256,
            # True only when --union-zip was given and its hash matched above.
            "union_sha256_verified": bool(args.union_zip),
            "ledger": "evidence-ledger.PRIVATE.csv (handoff of 2026-12-10)",
            "script": "scripts/paper_union_audit.py",
            "seed": SEED,
            "replicates": REPLICATES,
        },
        "units": {
            "ALL": unit_table(tasks),
            **{name: unit_table(rows) for name, rows in pools.items()},
            **{
                fam: unit_table([t for t in tasks if t["diversity_family"] == fam])
                for fam in sorted({t["diversity_family"] for t in tasks})
            },
        },
        "concentration": {
            name: {
                unit: concentration([t[unit] for t in rows])
                for unit in ("method", "program_skeleton", "dataset", "notebook")
            }
            for name, rows in {"ALL": tasks, **pools}.items()
        },
        "instruction_nearest_neighbor": {
            name: nearest_neighbor_similarity(rows) for name, rows in pools.items()
        },
        "evidence": evidence_tables(tasks),
    }

    budgets = [25, 50, 100, 150, 200, 250, 300, 350, 400]
    rows = []
    for name, pool in pools.items():
        for unit in ("method", "program_skeleton", "dataset", "notebook"):
            for r in rarefaction(
                [t[unit] for t in pool], budgets, replicates=REPLICATES, seed=SEED
            ):
                rows.append({"pool": name, "unit": unit, **r})

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "union_metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    with (args.output / "rarefaction.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["pool", "unit", "k", "mean", "lo", "hi"])
        writer.writeheader()
        writer.writerows(rows)
    union_pairs = [(t["method"], t["instruction_shingles"]) for t in tasks]
    gate = pack_gate(union_pairs)
    (args.output / "pack_gate.json").write_text(json.dumps(gate, indent=2) + "\n")
    all_packs = pack_gate(union_pairs, excluded=frozenset())
    all_packs.pop("semantic_duplicate_detail")

    robustness = {
        "status": "MEASURED_IN_THIS_RUN",
        "proxy_sensitivity": {
            name: proxy_sensitivity(rows) for name, rows in {"ALL": tasks, **pools}.items()
        },
        "merge_examples": merge_examples(tasks),
        "unreceipted_groupby": evidence_programs(tasks),
        "top_named_method_datasets": top_dataset_files(pools["named_method"]),
        "flagged_overlaps": flagged_overlaps(tasks, args.handoff / "DUPLICATE_FLAGS.md"),
        "matched_source": matched_source(pools, budgets),
        "pack_gate_all_packs": all_packs,
        "note": (
            "Structural proxies neither prove nor exclude scientific equivalence; "
            "overlap flags and pack decisions are model judgements."
        ),
    }
    (args.output / "robustness.json").write_text(json.dumps(robustness, indent=2) + "\n")
    (args.output / "abundances.json").write_text(
        json.dumps({"status": "MEASURED_IN_THIS_RUN", "pools": abundance_vectors(pools)}, indent=1)
        + "\n"
    )
    print(json.dumps(metrics["units"], indent=1))
    print(json.dumps(gate, indent=1))


if __name__ == "__main__":
    main()
