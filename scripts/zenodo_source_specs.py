"""Turn observed notebook calculations into private review specifications."""

import argparse
import ast
import os
import posixpath
import re
from collections import Counter
from pathlib import Path

from scripts import zenodo_factory_analysis as analysis
from scripts import zenodo_task_factory as factory
from scripts.hpc.scitas_intake import CREDENTIAL
from scripts.zenodo_autoproduction import _CampaignLock
from scripts.zenodo_mass_inventory import CACHE_ROOTS, OUTPUT

METRICS = (analysis.ANALYSIS - {"groupby", "resample", "score", "integrate"}) | {"confusion_matrix"}
FIGURES = {"bar", "barplot", "boxplot", "hist", "lineplot", "plot", "scatter", "scatterplot"}
EXTENDED_METRICS = {
    "classification_report",
    "balanced_accuracy_score",
    "precision_score",
    "recall_score",
    "f1_score",
    "log_loss",
    "mean_absolute_error",
    "median_absolute_error",
    "explained_variance_score",
    "precision_recall_curve",
    "roc_curve",
    "cohen_kappa_score",
    "matthews_corrcoef",
    "silhouette_score",
    "adjusted_rand_score",
    "brier_score_loss",
    "pearsonr",
    "spearmanr",
    "kendalltau",
    "ttest_ind",
    "ttest_rel",
    "ttest_1samp",
    "wilcoxon",
    "mannwhitneyu",
    "kruskal",
    "f_oneway",
    "chi2_contingency",
    "fisher_exact",
    "binomtest",
    "ks_2samp",
    "shapiro",
    "levene",
    "bootstrap",
    "permutation_test",
    "histogram",
    "histogram2d",
    "nansum",
    "nanmean",
    "nanmedian",
    "nanquantile",
    "nanstd",
    "average",
    "cov",
    "corrcoef",
    "gradient",
    "percentileofscore",
    "cumulative_trapezoid",
    "lstsq",
    "eig",
    "eigh",
    "svd",
    "curve_fit",
    "polyfit",
    "find_peaks",
}
EXTENDED_NAMESPACES = ("numpy.", "scipy.", "sklearn.")
WORKFLOW_METRICS = {
    "min",
    "max",
    "median",
    "sem",
    "skew",
    "kurt",
    "kurtosis",
    "nunique",
    "mode",
    "idxmin",
    "idxmax",
    "argmin",
    "argmax",
    "corrwith",
    "cumsum",
    "cumprod",
    "cummax",
    "cummin",
    "diff",
    "pct_change",
    "interpolate",
    "predict",
    "predict_proba",
    "fit_predict",
    "pivot_table",
    "crosstab",
    "rank",
    "integrate",
    "simpson",
}
MEASUREMENT_TRANSFORM = re.compile(
    r"(?:^|_)(?:adjusted|baseline|bias|centered|change|contrast|corrected|delta|"
    r"difference|error|fraction|normalized|percent|percentage|rate|ratio|residual|"
    r"scaled|velocity|volume)(?:_|$)",
    re.I,
)


GRID_GENERATORS = {"numpy.linspace", "numpy.logspace", "numpy.geomspace", "numpy.arange"}


def dependency_paths(statement, constants, aliases, *, generated_inputs=False):
    for node in ast.walk(statement):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        qualified = analysis.qualified(node.func, aliases)
        method = qualified.rsplit(".", 1)[-1]
        if generated_inputs and qualified in GRID_GENERATORS:
            rendered = ast.unparse(node)
            if len(rendered) <= 180 and not CREDENTIAL.search(rendered.encode()):
                yield "source_generated", rendered
        if method in analysis.LOAD:
            if method == "open":
                positional = node.args[1:2]
                mode = next((kw.value for kw in node.keywords if kw.arg == "mode"), None)
                mode = mode or (positional[0] if positional else None)
                if mode is not None and analysis.static_value(mode, constants, aliases) not in {
                    "r",
                    "rt",
                    "rb",
                    "rU",
                }:
                    continue
            value = analysis.static_value(node.args[0], constants, aliases)
            if isinstance(value, str) and analysis.SUFFIX.search(value):
                if not any(
                    char in value for char in ("\n", "\r", "?", "#")
                ) and not CREDENTIAL.search(value.encode()):
                    yield "literal", value
            elif value is None and method.startswith("read_"):
                dependency = ast.unparse(node.args[0])
                if len(dependency) <= 180 and not CREDENTIAL.search(dependency.encode()):
                    yield "dynamic", f"{method}({dependency})"


def evidence_for(live, earlier):
    indices, paths = set(), set()
    for cell, _, reads, defined, changed, loaded in reversed(earlier):
        if live & (defined | changed):
            indices.add(cell)
            paths.update(loaded)
            live = (live - defined) | reads
    return sorted(indices), sorted(paths)


def operation(expression, aliases, *, extended_only=False):
    if isinstance(expression, ast.Call) and analysis.dotted(expression.func) in {
        "print",
        "display",
    }:
        expression = expression.args[0] if len(expression.args) == 1 else None
    if not isinstance(expression, ast.Call):
        return None
    qualified = analysis.qualified(expression.func, aliases)
    method = qualified.rsplit(".", 1)[-1]
    if extended_only:
        if method in EXTENDED_METRICS and qualified.startswith(EXTENDED_NAMESPACES):
            return method, expression, "OBSERVED_OPERATION"
        return None
    if method in METRICS:
        return method, expression, "OBSERVED_OPERATION"
    if method in FIGURES and (
        any(kw.arg in {"x", "y"} for kw in expression.keywords) or expression.args
    ):
        return method, expression, "SOURCE_GROUNDED_EXTENSION"
    return None


def operations(expression, aliases, *, extended_only, workflow_only):
    if workflow_only:
        if expression is not None:
            stack = [expression]
            while stack:
                node = stack.pop()
                if isinstance(node, ast.Lambda):
                    continue
                if isinstance(node, ast.Call):
                    name = analysis.qualified(node.func, aliases).rsplit(".", 1)[-1]
                    if name in WORKFLOW_METRICS:
                        yield name, node, "OBSERVED_OPERATION"
                stack.extend(ast.iter_child_nodes(node))
        return
    result = operation(expression, aliases, extended_only=extended_only)
    if result:
        yield result
    if not extended_only or expression is None:
        return
    ordinary = operation(expression, aliases)
    stack = list(ast.iter_child_nodes(expression))
    while stack:
        node = stack.pop()
        if isinstance(node, ast.Lambda):
            continue
        if (ordinary is None or node is not ordinary[1]) and (
            result is None or node is not result[1]
        ):
            nested = operation(node, aliases, extended_only=True) or operation(node, aliases)
            if nested and nested[2] == "OBSERVED_OPERATION" and nested[1] is node:
                yield nested
        stack.extend(ast.iter_child_nodes(node))


def controlled_block(body, aliases, guards, inherited):
    prior = list(inherited)
    for statement in body:
        yield from controlled_operations(statement, aliases, guards, tuple(prior))
        if isinstance(statement, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Expr)):
            prior.append(statement)


def controlled_operations(statement, aliases, guards=(), prior=()):
    if isinstance(statement, ast.For):
        guard = (f"for {ast.unparse(statement.target)} in", statement.iter)
        yield from controlled_block(statement.body, aliases, (*guards, guard), prior)
    elif isinstance(statement, ast.If):
        for label, body in (("if", statement.body), ("else of", statement.orelse)):
            yield from controlled_block(body, aliases, (*guards, (label, statement.test)), prior)
    elif guards and isinstance(statement, (ast.Expr, ast.Assign, ast.AnnAssign)):
        result = operation(statement.value, aliases) or operation(
            statement.value, aliases, extended_only=True
        )
        if result:
            yield *result, guards, statement.lineno, prior


def observed_formula(statement):
    if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
        return
    target = statement.targets[0]
    if isinstance(target, ast.Name):
        label = target.id
    elif isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Constant):
        label = target.slice.value
    else:
        return
    expression = statement.value
    if (
        isinstance(label, str)
        and MEASUREMENT_TRANSFORM.search(label)
        and isinstance(expression, ast.BinOp)
        and isinstance(expression.op, (ast.Sub, ast.Div, ast.Mult))
    ):
        yield label, expression, "OBSERVED_OPERATION", (), statement.lineno, ()


def specifications(
    raw,
    source,
    *,
    restricted_code=False,
    extended_only=False,
    workflow_only=False,
    control_only=False,
    formula_only=False,
    generated_inputs=False,
):
    """Retain only an observed operation with a traceable input dependency."""
    if CREDENTIAL.search(raw):
        return [], "SENSITIVE_CONTENT_REVIEW"
    discovered, constants, aliases, earlier = {}, {}, {}, []
    source_path = source.get("resolved_path") or source["path"]
    repository = source.get("repository_key") or source.get("repo")
    for cell, tree, _ in analysis.ast_cells(analysis.notebook_document(raw)):
        if tree is None:
            continue
        for statement in tree.body:
            if isinstance(statement, (ast.Import, ast.ImportFrom)):
                prefix = f"{statement.module}." if isinstance(statement, ast.ImportFrom) else ""
                for item in statement.names:
                    aliases[item.asname or item.name.split(".")[0]] = prefix + item.name
            expression = getattr(statement, "value", None)
            reads, defined, changed = analysis.statement_dependencies(statement)
            paths = set(
                dependency_paths(
                    statement,
                    constants,
                    aliases,
                    generated_inputs=generated_inputs,
                )
            )
            if control_only:
                observed_operations = controlled_operations(statement, aliases)
            elif formula_only:
                observed_operations = observed_formula(statement)
            else:
                observed_operations = (
                    (*result, (), statement.lineno, ())
                    for result in operations(
                        expression,
                        aliases,
                        extended_only=extended_only,
                        workflow_only=workflow_only,
                    )
                )
            for method, observed, relation, guards, source_line, prior in observed_operations:
                observed_reads = reads
                direct_paths = paths
                if (extended_only or workflow_only or control_only) and observed is not expression:
                    observed_statement = ast.Expr(value=observed)
                    observed_reads, _, _ = analysis.statement_dependencies(observed_statement)
                    direct_paths = set(dependency_paths(observed, constants, aliases))
                context = []
                for label, guard in guards:
                    context.append(f"{label} {ast.unparse(guard)}")
                    observed_reads.update(
                        item.id for item in ast.walk(guard) if isinstance(item, ast.Name)
                    )
                enclosed = []
                for binding in prior:
                    scope_reads, names, mutations = analysis.statement_dependencies(binding)
                    sources = set(dependency_paths(binding, constants, aliases))
                    enclosed.append((cell, binding.lineno, scope_reads, names, mutations, sources))
                source_cells, prior_paths = evidence_for(observed_reads, [*earlier, *enclosed])
                dependencies = set(prior_paths) | direct_paths
                inputs = sorted({value for kind, value in dependencies if kind.endswith("literal")})
                loaders = sorted(
                    {value for kind, value in dependencies if kind.endswith("dynamic")}
                )
                generated = sorted(
                    value for kind, value in dependencies if kind == "source_generated"
                )
                rendered = ast.unparse(observed)
                if (
                    dependencies
                    and (not generated_inputs or (generated and not (inputs or loaders)))
                    and len(rendered) <= 300
                    and not CREDENTIAL.search(rendered.encode())
                    and sum(map(len, context)) <= 300
                    and not CREDENTIAL.search("\n".join(context).encode())
                ):
                    rooted = []
                    for path in inputs:
                        if not path.startswith(("/", "~")) and ":" not in path and "\\" not in path:
                            normalized = posixpath.normpath(
                                posixpath.join(posixpath.dirname(source_path), path)
                            )
                            if not normalized.startswith("../"):
                                rooted.append(normalized)
                    identity = factory.recipe_key(
                        [
                            repository,
                            source.get("commit"),
                            sorted(rooted) or inputs or [source_path, *loaders, *generated],
                            analysis.qualified(observed.func, aliases)
                            if isinstance(observed, ast.Call)
                            else method,
                            ast.dump(observed),
                            *context,
                        ]
                    )
                    question = (
                        f"What numerical inputs produce the notebook's {method} figure "
                        f"for `{rendered}`? "
                        "Return only the arrays and labels passed to the plot."
                        if relation.endswith("EXTENSION")
                        else f"What result does the notebook compute with `{rendered}` "
                        "on its source inputs? "
                        "Return the numerical values and their original index or group labels."
                    )
                    if context:
                        question += " Preserve the source iteration and branch selection."
                    if formula_only:
                        question = (
                            f"Reproduce the source calculation of {method!r} as `{rendered}`. "
                            "Return the resulting values with the original measurement labels."
                        )
                    discovered.setdefault(
                        identity,
                        {
                            "candidate_id": f"spec-{identity[:24]}",
                            "scientific_fingerprint": identity,
                            "notebook_id": source["id"],
                            "notebook_sha256": source["sha256"],
                            "repository": repository,
                            "commit": source.get("commit"),
                            "source_path": source_path,
                            "anchor_cell": cell,
                            "source_line": source_line,
                            "dependency_cells": sorted({cell, *source_cells}),
                            "method": method,
                            "scientific_relation": relation,
                            "question": question,
                            "scientific_operation": rendered,
                            **({"control_flow": context} if context else {}),
                            "input_dependencies": inputs,
                            "observed_dynamic_loaders": loaders,
                            **({"source_generated_inputs": generated} if generated else {}),
                            "repository_relative_inputs": sorted(rooted),
                            "output_contract": "PLOT_DATA_JSON"
                            if relation.endswith("EXTENSION")
                            else "LABELED_RESULT_JSON",
                            "status": "SPECIFICATION_FOR_REVIEW",
                            "reference": "NOT_RUN",
                            "evaluator": "NOT_RUN",
                            "flags": [
                                "DEPENDENCY_UNRESOLVED",
                                "SOURCE_OPERATION_UNVERIFIED",
                                "SOLVER_PENDING",
                                "DATA_RIGHTS_REVIEW",
                                *(["CONTROL_FLOW_REVIEW"] if context else []),
                                *(["SOURCE_GENERATED_INPUT_REVIEW"] if generated else []),
                                *(["DATA_MISSING", "DYNAMIC_INPUT_REVIEW"] if loaders else []),
                                *(["DERIVATIVE_SHARING_REVIEW"] if restricted_code else []),
                            ],
                        },
                    )
            older_constants = dict(constants)
            for name in defined | changed:
                constants.pop(name, None)
            if len(defined) == 1:
                if (
                    literal := analysis.static_value(expression, older_constants, aliases)
                ) is not None:
                    constants[next(iter(defined))] = literal
            earlier.append((cell, statement.lineno, reads, defined, changed, paths))
    return list(discovered.values()), "PARSED"


def local(
    workspace,
    output,
    *,
    extended_only=False,
    workflow_only=False,
    control_only=False,
    formula_only=False,
    generated_inputs=False,
):
    inv = factory.read(workspace / "inventory.json")
    chosen = set(inv["local_assignment"]["notebook_ids"])
    checkpoints = output / "notebooks"
    for row in inv["sources"]:
        nid = row["id"]
        if nid not in chosen or nid == 21:
            continue
        marker = checkpoints / f"{nid}.json"
        if marker.is_file():
            continue
        digest = row["notebook_sha256"]
        source = {**row, "sha256": digest}
        try:
            locations = [cache / "notebooks" / f"{digest}.ipynb" for cache in CACHE_ROOTS]
            for receipt in row["receipts"]:
                if receipt["status"] == "VERIFIED_LOCAL" and receipt["sha256"] == digest:
                    original = factory.ROOT / receipt["receipt"]
                    locations.append(original.parent / "original.ipynb")
            blob = next(path for path in locations if path.is_file())
            raw = blob.read_bytes()
            if factory.batch.sha(raw) != digest:
                raise ValueError("Notebook checksum changed")
            values, status = specifications(
                raw,
                source,
                extended_only=extended_only,
                workflow_only=workflow_only,
                control_only=control_only,
                formula_only=formula_only,
                generated_inputs=generated_inputs,
            )
        except (OSError, ValueError, KeyError, StopIteration, RecursionError, SyntaxError) as exc:
            values, status = [], type(exc).__name__
        factory.atomic_json(
            marker, {"notebook_id": nid, "sha256": digest, "status": status, "specs": values}
        )
    rows = [factory.read(path) for path in sorted(checkpoints.glob("*.json"))]
    specs = {item["scientific_fingerprint"]: item for row in rows for item in row["specs"]}
    factory.atomic_json(output / "candidate-specifications.json", list(specs.values()))
    result = {
        "notebooks": len(rows),
        "outcomes": dict(Counter(row["status"] for row in rows)),
        "unique_review_specifications": len(specs),
        "notebook_execution": "NOT_RUN",
    }
    factory.atomic_json(output / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=OUTPUT)
    parser.add_argument("--output", type=Path, default=OUTPUT / "source-specifications-01")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--extended-only", action="store_true")
    modes.add_argument("--workflow-only", action="store_true")
    modes.add_argument("--control-only", action="store_true")
    modes.add_argument("--formula-only", action="store_true")
    modes.add_argument("--generated-inputs", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    output = factory.private_root(args.output)
    with _CampaignLock(output / "extract"):
        print(
            local(
                args.workspace,
                output,
                extended_only=args.extended_only,
                workflow_only=args.workflow_only,
                control_only=args.control_only,
                formula_only=args.formula_only,
                generated_inputs=args.generated_inputs,
            )
        )
