"""Extract precise public-input task drafts from literal pandas notebook subflows."""

from __future__ import annotations

import argparse
import ast
import os
from pathlib import Path, PurePosixPath

from scripts import zenodo_factory_analysis as analysis
from scripts import zenodo_task_factory as factory
from scripts.zenodo_mass_inventory import CACHE_ROOTS, OUTPUT

SCALARS = {"mean", "median", "min", "max", "std", "var", "count", "sum", "nunique"}


def names(value, known=None):
    if isinstance(value, ast.Name) and known is not None:
        binding = known.get(value.id)
        return binding if isinstance(binding, list) else []
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        return [value.value]
    if isinstance(value, (ast.List, ast.Tuple)) and all(
        isinstance(item, ast.Constant) and isinstance(item.value, str) for item in value.elts
    ):
        return [item.value for item in value.elts]
    return []


def input_path(node, known):
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Div)):
        left, right = input_path(node.left, known), input_path(node.right, known)
        if left and right:
            return left + right if isinstance(node.op, ast.Add) else f"{left}/{right}"
    if isinstance(node, ast.Call) and ast.unparse(node.func) in {"os.path.join", "Path"}:
        parts = [input_path(arg, known) for arg in node.args]
        if parts and all(parts) and not node.keywords:
            return str(PurePosixPath(*parts))
    labels = names(node, known)
    return labels[0] if len(labels) == 1 else None


def literal_keywords(node, allowed):
    if any(item.arg not in allowed for item in node.keywords):
        return None
    result = {}
    for item in node.keywords:
        if not isinstance(item.value, ast.Constant):
            return None
        result[item.arg] = item.value.value
    return result


def relation(node, known, aliases):
    if isinstance(node, ast.Name):
        value = known.get(node.id)
        return value if isinstance(value, dict) else None
    if isinstance(node, ast.Subscript):
        base = relation(node.value, known, aliases)
        fields = names(node.slice, known)
        if base and fields and not base["fields"]:
            return {**base, "fields": fields}
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return None
    fn = node.func
    if fn.attr == "read_csv" and isinstance(fn.value, ast.Name) and fn.value.id in aliases:
        if len(node.args) != 1:
            return None
        path = input_path(node.args[0], known)
        options = literal_keywords(node, {"sep", "delimiter", "encoding", "skiprows", "index_col"})
        if (
            not path
            or options is None
            or PurePosixPath(path).is_absolute()
            or ":" in path
            or "\\" in path
        ):
            return None
        if PurePosixPath(path).suffix.lower() not in {".csv", ".tsv", ".txt", ".dat"}:
            return None
        return {"path": path, "read_options": options, "fields": [], "groups": []}
    if fn.attr == "groupby" and len(node.args) == 1:
        base = relation(fn.value, known, aliases)
        fields = names(node.args[0], known)
        options = literal_keywords(node, {"dropna", "sort", "observed", "as_index"})
        if base and fields and options is not None and not base["groups"] and not base["fields"]:
            return {**base, "groups": fields, "group_options": options}
    return None


def computation(node, known, aliases):
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute) or node.args:
        return None
    fn = node.func
    base = relation(fn.value, known, aliases)
    if not base or not base["fields"]:
        return None
    if fn.attr in SCALARS:
        options = literal_keywords(node, {"skipna", "ddof", "min_count", "dropna", "numeric_only"})
    elif fn.attr == "corr" and not base["groups"] and len(base["fields"]) >= 2:
        options = literal_keywords(node, {"method", "min_periods", "numeric_only"})
        if options is not None and options.get("method", "pearson") not in {
            "pearson",
            "spearman",
            "kendall",
        }:
            return None
    else:
        return None
    if options is None:
        return None
    return {**base, "statistic": fn.attr, "options": options}


def drafts(raw, source):
    known, aliases, found = {}, set(), {}
    for index, tree, _ in analysis.ast_cells(analysis.notebook_document(raw)):
        if tree is None:
            known.clear()
            continue
        for statement in tree.body:
            if isinstance(statement, ast.Import):
                aliases.update(
                    alias.asname or alias.name
                    for alias in statement.names
                    if alias.name == "pandas"
                )
                continue
            if isinstance(statement, ast.ImportFrom):
                continue
            if not isinstance(statement, (ast.Assign, ast.AnnAssign, ast.Expr)):
                # A control-flow block may rebind or mutate an input.
                known.clear()
                continue
            expression = statement.value
            if (
                isinstance(expression, ast.Call)
                and isinstance(expression.func, ast.Name)
                and expression.func.id in {"print", "display"}
                and len(expression.args) == 1
            ):
                expression = expression.args[0]
            objective = computation(expression, known, aliases)
            if objective:
                fingerprint = factory.recipe_key([source["notebook_sha256"], objective])
                filename = f"source_{fingerprint[:20]}.json"
                groups = objective["groups"]
                fields = objective["fields"]
                statistic = objective["statistic"]
                keys = ["row_column", "column_column"] if statistic == "corr" else groups
                values = ["coefficient"] if statistic == "corr" else fields
                instruction = (
                    f"Read the notebook input {objective['path']!r} with pandas read_csv using "
                    f"the recorded options {objective['read_options']!r}. "
                    f"Use {fields!r} as values. "
                    + (
                        f"Use the source grouping {groups!r} with options "
                        f"{objective['group_options']!r}. "
                        if groups
                        else ""
                    )
                    + f"Compute pandas {statistic} with options {objective['options']!r}. "
                    f"Write {filename} as JSON rows with keys {keys!r} and values {values!r}. "
                    "Use field order as listed and represent undefined numerical results as null."
                )
                found.setdefault(
                    fingerprint,
                    {
                        "draft_id": f"draft_zenodo_{fingerprint[:24]}",
                        "scientific_fingerprint": fingerprint,
                        "notebook_id": source["id"],
                        "notebook_sha256": source["notebook_sha256"],
                        "source_commit": source["commit"],
                        "source_path": source["path"],
                        "source_repository": source["repo"],
                        "source_cell": index,
                        "scientific_objective": objective,
                        "task_instruction": instruction,
                        "expected_output_file": filename,
                        "output_schema": {"key": keys, "values": values},
                        "lifecycle": "CANDIDATE_GENERATED",
                        "executable": "NOT_RUN",
                        "reference": "NOT_RUN",
                        "evaluator": "NOT_RUN",
                        "solver": "NOT_RUN",
                        "flags": ["DEPENDENCY_UNRESOLVED", "SOLVER_PENDING"],
                    },
                )
            if isinstance(statement, (ast.Assign, ast.AnnAssign)):
                bound = relation(expression, known, aliases)
                if not bound:
                    path = input_path(expression, known)
                    bound = [path] if path else names(expression, known)
                targets = (
                    statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                )
                for target in targets:
                    if not isinstance(target, ast.Name):
                        known.clear()
                    elif bound:
                        known[target.id] = bound
                    else:
                        known.pop(target.id, None)
            elif isinstance(expression, ast.Call) and not objective:
                attr = expression.func.attr if isinstance(expression.func, ast.Attribute) else ""
                if attr not in {"head", "tail", "info", "describe", "plot"}:
                    known.clear()
    return list(found.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=OUTPUT)
    args = parser.parse_args()
    os.umask(0o077)
    root = factory.private_root(args.workspace)
    scan = factory.read(root / "inventory.json")
    processed = set(scan["local_assignment"]["notebook_ids"])
    checkpoint = root / "tabular-checkpoints-v2"
    for source in scan["sources"]:
        nid = source["id"]
        if nid not in processed:
            continue
        marker = checkpoint / f"{nid}.json"
        if marker.is_file():
            continue
        digest = source["notebook_sha256"]
        paths = [cache / "notebooks" / f"{digest}.ipynb" for cache in CACHE_ROOTS]
        try:
            path = next(path for path in paths if path.is_file() and not path.is_symlink())
            raw = path.read_bytes()
            if factory.batch.sha(raw) != digest:
                raise ValueError("Notebook checksum changed")
            records = drafts(raw, source)
            for row in records:
                row["code_rights"] = source["code_rights"]
                row["data_rights"] = source["data_rights"]
                if source["data_rights"] != "REVIEWED_CACHED_ASSET":
                    row["flags"].append("LICENSE_PENDING")
            result = {"notebook_id": nid, "drafts": records}
        except (OSError, ValueError, KeyError, TypeError, StopIteration, SyntaxError) as exc:
            result = {"notebook_id": nid, "drafts": [], "reason": type(exc).__name__}
        factory.atomic_json(marker, result)
    rows = [factory.read(path) for path in sorted(checkpoint.glob("*.json"))]
    unique = {item["scientific_fingerprint"]: item for row in rows for item in row["drafts"]}
    factory.atomic_json(root / "local-tabular-candidates.json", list(unique.values()))
    print({"notebooks": len(rows), "unique_source_grounded_drafts": len(unique)})


if __name__ == "__main__":
    main()
