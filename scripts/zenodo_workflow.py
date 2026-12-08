"""Compile selected notebook expressions to declarative, source-pinned workflows."""

from __future__ import annotations

import ast
import csv
import inspect
import io
import json
import math
import posixpath
import tokenize
import warnings
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from scripts import zenodo_factory_recipes as factory
from scripts import zenodo_numeric_seed as numeric
from scripts import zenodo_tabular_join as tabular
from scripts.zenodo_static_subflows import ROOT, same_rows, sha

PLOT_METHODS = {
    "figure",
    "plot",
    "hlines",
    "vlines",
    "legend",
    "grid",
    "xlim",
    "ylim",
    "xticks",
    "yticks",
    "xlabel",
    "ylabel",
    "title",
    "show",
    "tight_layout",
}


@dataclass(frozen=True)
class Binding:
    value: object
    locations: frozenset[tuple[int, int]]


def attr(node, field):
    return isinstance(node, ast.Attribute) and node.attr == field


def number(node):
    return isinstance(node, ast.Constant) and type(node.value) is int


def inert_default(node):
    return isinstance(node, ast.Constant) or (
        isinstance(node, ast.UnaryOp)
        and isinstance(node.op, (ast.UAdd, ast.USub))
        and isinstance(node.operand, ast.Constant)
        and type(node.operand.value) in (int, float)
    )


def call(node, bindings, module, method):
    return (
        isinstance(node, ast.Call)
        and attr(node.func, method)
        and isinstance(node.func.value, ast.Name)
        and bindings.get(node.func.value.id, Binding(None, frozenset())).value == ("module", module)
    )


def is_op(expr, op):
    return isinstance(expr, tuple) and bool(expr) and expr[0] == op


def lower(node, names):
    """Lower only the supported syntax. Unknown calls are never interpreted."""
    if isinstance(node, ast.Name):
        return names[node.id].value
    if isinstance(node, ast.Constant) and type(node.value) in (str, int, float):
        return node.value
    if isinstance(node, ast.List):
        return [lower(item, names) for item in node.elts]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = lower(node.left, names), lower(node.right, names)
        if isinstance(left, str) and isinstance(right, str):
            return left + right
    if isinstance(node, ast.Call):
        if (
            attr(node.func, "join")
            and attr(node.func.value, "path")
            and isinstance(node.func.value.value, ast.Name)
            and names.get(node.func.value.value.id, Binding(None, frozenset())).value
            == ("module", "os")
            and not node.keywords
            and 1 <= len(node.args) <= 8
        ):
            parts = [lower(arg, names) for arg in node.args]
            if all(isinstance(part, str) for part in parts):
                return posixpath.join(*parts)
        if call(node, names, "pandas", "read_csv") and len(node.args) == 1:
            path = lower(node.args[0], names)
            if isinstance(path, str):
                if not node.keywords and path.lower().endswith(".csv"):
                    return ("read", path)
                if (
                    path.lower().endswith(".tsv")
                    and len(node.keywords) == 1
                    and node.keywords[0].arg in {"sep", "delimiter"}
                    and lower(node.keywords[0].value, names) == chr(9)
                ):
                    return ("read", path, chr(9))
        if call(node, names, "numpy", "round") and len(node.args) == 2 and not node.keywords:
            value, digits = [lower(arg, names) for arg in node.args]
            if is_op(value, "first") and type(digits) is int and 0 <= digits <= 10:
                return ("round", value, digits)
        if call_range(node, names):
            return ("range", *(arg.value for arg in node.args))
        frame = tabular.frame_expression(
            node,
            lambda child: lower(child, names),
            lambda child: call(child, names, "pandas", "wide_to_long"),
        )
        if frame is not None:
            return frame
    if isinstance(node, ast.Subscript):
        counted = grouped_count(node, names)
        if counted is not None:
            return counted
        if isinstance(node.value, ast.Call) and call(node.value, names, "numpy", "array"):
            index = node.slice
            if (
                len(node.value.args) == 1
                and not node.value.keywords
                and isinstance(index, ast.Tuple)
                and len(index.elts) == 2
                and number(index.elts[0])
                and index.elts[0].value == 0
                and isinstance(index.elts[1], ast.Slice)
                and number(index.elts[1].lower)
                and not index.elts[1].upper
                and not index.elts[1].step
                and 0 <= index.elts[1].lower.value <= 20
            ):
                frame = lower(node.value.args[0], names)
                if is_op(frame, "filter"):
                    return ("row", frame, index.elts[1].lower.value)
        if attr(node.value, "values") and number(node.slice) and node.slice.value == 0:
            measure = node.value.value
            if isinstance(measure, ast.Attribute):
                frame = lower(measure.value, names)
                if is_op(frame, "read"):
                    return ("first", frame, measure.attr)
        frame = lower(node.value, names)
        if is_op(frame, "read") or is_op(frame, "filter"):
            check = node.slice
            if isinstance(check, ast.Constant) and isinstance(check.value, str):
                return ("column", frame, check.value)
            if (
                isinstance(check, ast.Compare)
                and len(check.ops) == 1
                and isinstance(check.ops[0], ast.Eq)
                and isinstance(check.left, ast.Subscript)
                and ast.dump(check.left.value) == ast.dump(node.value)
            ):
                field = lower(check.left.slice, names)
                value = lower(check.comparators[0], names)
                if isinstance(field, str) and isinstance(value, str):
                    return ("filter", frame, field, value)
    raise ValueError("unsupported operation")


def grouped_count(node, bindings):
    count = node.value
    if not (
        isinstance(count, ast.Call)
        and attr(count.func, "count")
        and not count.args
        and not count.keywords
    ):
        return None
    grouped = count.func.value
    if not (
        isinstance(grouped, ast.Call)
        and attr(grouped.func, "groupby")
        and len(grouped.args) == 1
        and not grouped.keywords
    ):
        return None
    frame = lower(grouped.func.value, bindings)
    key_spec = lower(grouped.args[0], bindings)
    groups = [key_spec] if isinstance(key_spec, str) else key_spec
    value = lower(node.slice, bindings)
    if (
        is_op(frame, "read")
        and isinstance(groups, list)
        and 1 <= len(groups) <= 3
        and all(isinstance(key, str) for key in groups)
        and len(set(groups)) == len(groups)
        and isinstance(value, str)
        and value not in groups
    ):
        return ("group_count", frame, groups, value)
    return None


def call_range(node, names):
    return (
        call(node, names, "numpy", "arange")
        and not node.keywords
        and len(node.args) == 2
        and all(number(arg) for arg in node.args)
        and 0 < node.args[1].value - node.args[0].value <= 1000
    )


def table(node, names):
    if not (
        call(node, names, "pandas", "DataFrame")
        and len(node.args) == 1
        and len(node.keywords) == 1
        and node.keywords[0].arg == "columns"
    ):
        return None
    arg = node.args[0]
    if not (
        call(arg, names, "numpy", "array")
        and len(arg.args) == 1
        and len(arg.keywords) == 1
        and arg.keywords[0].arg == "dtype"
        and isinstance(arg.keywords[0].value, ast.Constant)
        and arg.keywords[0].value.value == "object"
    ):
        return None
    columns = lower(node.keywords[0].value, names)
    rows = lower(arg.args[0], names)
    if (
        isinstance(columns, list)
        and 2 <= len(columns) <= 12
        and all(isinstance(c, str) for c in columns)
        and len(set(columns)) == len(columns)
        and isinstance(rows, list)
        and 2 <= len(rows) <= 20
        and all(
            isinstance(row, list)
            and len(row) == len(columns)
            and isinstance(row[0], str)
            and all(is_op(v, "round") or is_op(v, "first") for v in row[1:])
            for row in rows
        )
    ):
        return ("table", columns, rows)
    return None


def passive(node, names):
    """Recognize display-only syntax without retaining its result."""
    if isinstance(node, (ast.Constant, ast.Name)):
        return True
    if isinstance(node, (ast.List, ast.Tuple)):
        return all(passive(arg, names) for arg in node.elts)
    if isinstance(node, ast.Dict):
        return all(item is not None and passive(item, names) for item in [*node.keys, *node.values])
    if isinstance(node, ast.Attribute) and not node.attr.startswith("_"):
        if isinstance(node.value, ast.Name):
            binding = names.get(node.value.id)
            return binding is not None and (
                is_op(binding.value, "read") or node.attr == "shape" and frame_value(binding.value)
            )
        return node.attr == "values" and passive(node.value, names)
    if isinstance(node, ast.UnaryOp):
        return passive(node.operand, names)
    if isinstance(node, ast.BinOp):
        return passive(node.left, names) and passive(node.right, names)
    if isinstance(node, ast.Call):
        owner = getattr(node.func, "value", None)
        module = names.get(owner.id) if isinstance(owner, ast.Name) else None
        allowed = (
            isinstance(node.func, ast.Name)
            and node.func.id == "print"
            and "print" not in names
            or module
            and module.value == ("module", "matplotlib.pyplot")
            and node.func.attr in PLOT_METHODS
            or module
            and module.value == ("module", "seaborn")
            and node.func.attr in {"set", "set_theme"}
            or module
            and module.value == ("module", "numpy")
            and node.func.attr in {"arange", "size", "shape", "array", "min", "max"}
            or isinstance(owner, ast.Name)
            and node.func.attr == "head"
            and module
            and frame_value(module.value)
        )
        return bool(allowed) and all(
            passive(arg, names) for arg in [*node.args, *(kw.value for kw in node.keywords)]
        )
    return False


def frame_value(value):
    return any(
        is_op(value, kind)
        for kind in (
            "read",
            "filter",
            "column",
            "drop",
            "dropna",
            "wide",
            "joined",
        )
    )


def locations(node, names, location):
    result = {location}
    for ref in ast.walk(node):
        if isinstance(ref, ast.Name) and isinstance(ref.ctx, ast.Load) and ref.id in names:
            result.update(names[ref.id].locations)
    return frozenset(result)


def discover(raw, *, allow_display=False):
    """Return typed dependency closures with original zero-based cell and line locations."""
    book = json.loads(raw)
    if book.get("nbformat") != 4 or not isinstance(book.get("cells"), list):
        raise ValueError("Expected notebook format 4")
    names, found = {}, {}
    for cell, record in enumerate(book["cells"]):
        if record.get("cell_type") != "code":
            continue
        source = "".join(record.get("source", ""))
        try:
            if allow_display:
                source = mask_display_lines(source)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(source)
        except (SyntaxError, ValueError):
            names.clear()
            continue
        plots = []
        for stmt in tree.body:
            loc = (cell, stmt.lineno)
            if isinstance(stmt, ast.Import):
                if any(
                    item.name
                    not in {"pandas", "numpy", "matplotlib", "matplotlib.pyplot", "os", "seaborn"}
                    for item in stmt.names
                ):
                    names.clear()
                    continue
                for item in stmt.names:
                    alias = item.asname or item.name.split(".")[0]
                    names[alias] = Binding(("module", item.name), frozenset({loc}))
                continue
            if (
                isinstance(stmt, ast.FunctionDef)
                and not stmt.decorator_list
                and stmt.returns is None
                and not stmt.type_params
                and all(inert_default(default) for default in stmt.args.defaults)
                and all(
                    default is None or inert_default(default) for default in stmt.args.kw_defaults
                )
                and not any(
                    isinstance(node, ast.arg) and node.annotation is not None
                    for node in ast.walk(stmt.args)
                )
            ):
                names.pop(stmt.name, None)
                continue
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                target = stmt.targets[0]
                if not isinstance(target, ast.Name):
                    names.clear()
                    continue
            elif not isinstance(stmt, ast.Expr):
                names.clear()
                continue
            else:
                target = None
            node = stmt.value
            deps = locations(node, names, loc)
            try:
                structure = table(node, names)
                if structure:
                    columns, rows = structure[1:]
                    # Display labels are presentation. Keep the latest version of the same table.
                    signature = sha(json.dumps([columns[1:], [row[1:] for row in rows]]).encode())
                    found[signature] = make_plan("Reproduction", structure, deps, loc)
                    value = None
                elif call(node, names, "matplotlib.pyplot", "plot") and len(node.args) == 2:
                    axis, series = [lower(arg, names) for arg in node.args]
                    if not (is_op(axis, "range") and is_op(series, "row")):
                        raise ValueError("unsupported plot series")
                    if not all(passive(kw.value, names) for kw in node.keywords):
                        raise ValueError("unsupported plot option")
                    plots.append((axis, series, deps, loc))
                    value = None
                else:
                    value = lower(node, names)
                    if is_op(value, "group_count") or (
                        is_op(value, "joined") and target is not None
                    ):
                        signature = sha(json.dumps(value).encode())
                        found[signature] = make_plan("Subflow", value, deps, loc)
            except (ValueError, KeyError):
                # A simple unavailable column binding is inert and may be omitted from a slice.
                if passive(node, names) or (
                    isinstance(node, ast.Subscript)
                    and isinstance(node.value, ast.Name)
                    and isinstance(node.slice, ast.Constant)
                ):
                    value = None
                else:
                    names.clear()
                    continue
            if target is not None:
                names[target.id] = Binding(value, deps)
        if 2 <= len(plots) <= 12 and len({item[0] for item in plots}) == 1:
            axis = plots[0][0]
            series = [item[1] for item in plots]
            if len(set(series)) == len(series):
                structure = ("series", axis, series)
                deps = frozenset().union(*(item[2] for item in plots))
                found[sha(json.dumps(structure).encode())] = make_plan(
                    "Subflow", structure, deps, plots[-1][3]
                )
    return list(found.values())


def make_plan(category, structure, deps, anchor):
    return {
        "category": category,
        "ir": structure,
        "anchor": anchor,
        "cells": sorted({cell for cell, _ in deps}),
        "locations": sorted(deps),
    }


def walk(node):
    if isinstance(node, (tuple, list)):
        yield node
        for item in node:
            yield from walk(item)


def assets(plan):
    return {item[1] for item in walk(plan["ir"]) if is_op(item, "read") or is_op(item, "mot_read")}


def read_table(base, name, delimiter=","):
    import csv

    with (base / name).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=delimiter)
        header = next(reader)
        rows = [row for row in reader if row]
    if len(set(header)) != len(header) or not rows or len(rows) > 100_000:
        raise ValueError("unsupported CSV dimensions or duplicate columns")
    if any(len(row) != len(header) for row in rows):
        raise ValueError("ragged CSV")
    return header, rows


def evaluate(node, tables):
    kind, *args = node
    if kind == "read":
        return tables[args[0]]
    if kind == "filter":
        columns, rows = evaluate(args[0], tables)
        index = columns.index(args[1])
        return columns, [row for row in rows if row[index] == args[2]]
    if kind == "first":
        columns, rows = evaluate(args[0], tables)
        return float(rows[0][columns.index(args[1])])
    if kind == "row":
        _, rows = evaluate(args[0], tables)
        if len(rows) != 1:
            raise ValueError("expected exactly one matching source row")
        return [float(value) for value in rows[0][args[1] :]]
    if kind == "round":
        return round(evaluate(args[0], tables), args[1])
    raise ValueError("unsupported reference operation")


def output_rows(ir, tables):
    if ir[0] == "group_count":
        missing = {
            "",
            "#N/A",
            "#N/A N/A",
            "#NA",
            "-1.#IND",
            "-1.#QNAN",
            "-NaN",
            "-nan",
            "1.#IND",
            "1.#QNAN",
            "<NA>",
            "N/A",
            "NA",
            "NULL",
            "NaN",
            "None",
            "n/a",
            "nan",
            "null",
        }
        columns, rows = tables[ir[1][1]]
        groups = [columns.index(key) for key in ir[2]]
        count_col = columns.index(ir[3])
        counts = {}
        for row in rows:
            key = tuple(row[i] for i in groups)
            if not any(part in missing for part in key):
                counts[key] = counts.get(key, 0) + (row[count_col] not in missing)
        return sorted((list(key), [float(count)]) for key, count in counts.items())
    if ir[0] == "table":
        result = [([row[0]], [evaluate(op, tables) for op in row[1:]]) for row in ir[2]]
    else:
        axis = range(*ir[1][1:])
        series = [evaluate(op, tables) for op in ir[2]]
        result = [([str(key)], list(values)) for key, *values in zip(axis, *series, strict=True)]
    return sorted(result)


def pandas_rows(ir, original):
    """Reconstruct the retained source operations with pandas and NumPy."""
    import numpy as np
    import pandas as pd

    separators = delimited_assets(ir)
    tables = {
        name: pd.read_csv(io.BytesIO(raw), sep=separators[name]) for name, raw in original.items()
    }

    if ir[0] == "group_count":
        series = tables[ir[1][1]].groupby(ir[2], dropna=True).count()[ir[3]]
        return sorted(
            ([str(part) for part in (key if isinstance(key, tuple) else (key,))], [float(count)])
            for key, count in series.items()
        )

    def run(node):
        kind, *args = node
        if kind == "read":
            return tables[args[0]]
        if kind == "filter":
            frame = run(args[0])
            return frame[frame[args[1]] == args[2]]
        if kind == "first":
            return run(args[0])[args[1]].values[0]
        if kind == "row":
            frame = run(args[0])
            if len(frame) != 1:
                raise ValueError("ambiguous source row")
            return np.array(frame)[0, args[1] :]
        if kind == "round":
            return np.round(run(args[0]), args[1])
        raise ValueError("unsupported oracle operation")

    if ir[0] == "table":
        rows = [[row[0], *(run(op) for op in row[1:])] for row in ir[2]]
        frame = pd.DataFrame(np.array(rows, dtype="object"), columns=ir[1])
        return sorted(
            ([row[0]], list(map(float, row[1:]))) for row in frame.itertuples(index=False)
        )
    first, stop = ir[1][1:]
    series = [run(op) for op in ir[2]]
    return sorted(
        ([str(key)], list(map(float, values)))
        for key, *values in zip(np.arange(first, stop), *series, strict=True)
    )


def bind_assets(state, source, paths, rights):
    """Match original paths to distinct reviewed assets and recheck cached bytes."""
    bound, payloads = {}, {}
    from scripts.zenodo_production import RIGHTS_BLOCKED_FILENAMES

    for path in sorted(paths):
        source_path = posixpath.normpath(
            posixpath.join(posixpath.dirname(source.get("resolved_path") or source["path"]), path)
        )
        if source_path.startswith(("../", "/")) or ":" in source_path:
            raise ValueError("UNSAFE_SOURCE_PATH")
        expected = (source["repository_key"].casefold(), source["commit"], source_path)
        matches = {}
        for record in rights:
            data = record["asset"]
            if source.get("zenodo_record_id"):
                same_origin = (
                    data.get("zenodo", {}).get("record_id") == source["zenodo_record_id"]
                    and record.get("notebook_sha256") == source["sha256"]
                    and record.get("path") == source_path
                )
            else:
                parts = unquote(urlsplit(data["url"]).path).split("/", 4)
                if len(parts) != 5:
                    continue
                _, user, repo, commit, relative = parts
                same_origin = (f"{user}/{repo}".casefold(), commit, relative) == expected
            if (
                record["notebook_id"] != source["id"]
                or not same_origin
                or Path(source_path).name in RIGHTS_BLOCKED_FILENAMES
                or data["filename"] in RIGHTS_BLOCKED_FILENAMES
            ):
                continue
            factory.valid_input(data)
            matches[data["sha256"]] = record
        if len(matches) != 1:
            raise ValueError(f"ASSET_RIGHTS_MISSING_OR_CONFLICTING: {source_path}")
        record = next(iter(matches.values()))
        item = {k: v for k, v in record["asset"].items() if k != "projection"}
        item["source_path"] = source_path
        item["rights_receipt"] = record["receipt"]
        name = item["filename"]
        if name in payloads:
            raise ValueError("DUPLICATE_PACKAGED_FILENAME")
        raw = (state / "inputs" / item["sha256"]).read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("ORIGINAL_ASSET_CHECKSUM_MISMATCH")
        payloads[name] = raw
        bound[path] = item
    return bound, payloads


def remap(node, bound):
    if is_op(node, "read") or is_op(node, "mot_read"):
        return (node[0], bound[node[1]]["filename"], *node[2:])
    if isinstance(node, tuple):
        return tuple(remap(item, bound) for item in node)
    if isinstance(node, list):
        return [remap(item, bound) for item in node]
    return node


def delimited_assets(ir):
    return {node[1]: node[2] if len(node) > 2 else "," for node in walk(ir) if is_op(node, "read")}


def describe(node):
    if is_op(node, "round"):
        return f"{describe(node[1])}, rounded to {node[2]} decimal places"
    if is_op(node, "first"):
        return f"the first row of column {node[2]!r} in {node[1][1]}"
    if is_op(node, "filter"):
        return f"{describe(node[1])} where {node[2]!r} equals {node[3]!r}"
    return node[1]


def instructions(ir, output):
    base = "Read inputs from benchmark/datasets/. "
    if ir[0] == "joined":
        body, schema = tabular.instruction(ir)
        return base + body + (
            f"Write pred_results/{output} as a JSON array of objects with key and values "
            "arrays. Sort by the key.\n"
        ), schema
    if ir[0] == "group_count":
        key, values = ir[2], [f"{ir[3]}_count"]
        source = ir[1]
        kind = "tab-separated" if len(source) > 2 else "comma-separated"
        base += (
            f"Read {source[1]}, a {kind} table. Group observations by {key!r}. "
            f"For each group count nonmissing {ir[3]!r} entries, retaining zero counts. "
            "Exclude rows with missing group keys and use the default pandas CSV missing tokens. "
        )
        base += (
            f"Write pred_results/{output} as a JSON array with the group key fields as strings "
            "in a key array and the count in a one-element values array. Sort rows by the key.\n"
        )
        return base, {"key": key, "values": values}
    if ir[0] == "table":
        columns = ir[1]
        base += f"Reproduce the source results table with columns {columns!r}.\n"
        for row in ir[2]:
            base += f"For {row[0]!r}, use " + "; ".join(describe(op) for op in row[1:]) + ".\n"
        key, values = columns[:1], columns[1:]
    else:
        start, stop = ir[1][1:]
        base += f"Recover the plotted series for years {start} through {stop - 1}.\n"
        for i, op in enumerate(ir[2], 1):
            base += (
                f"Series {i} uses exactly one row from {describe(op[1])}. "
                f"Read numeric values after the first {op[2]} columns, in source column order.\n"
            )
        key, values = ["year"], [f"series_{i}" for i in range(1, len(ir[2]) + 1)]
    base += (
        f"Write pred_results/{output} as a JSON array. Each row has a key array "
        f"containing the {key[0]} as a string and a values array of numbers "
        f"in this order {values!r}. Sort by the key.\n"
    )
    return base, {"key": key, "values": values}


def build(state, run, source, plan, rights):
    paths = assets(plan)
    if not 1 <= len(paths) <= 4:
        raise ValueError("UNSUPPORTED_ASSET_WIDTH")
    bound, original = bind_assets(state, source, paths, rights)
    ir = remap(plan["ir"], bound)
    joined = ir[0] == "joined"
    mot_product = ir[0] == "mot_product"
    reference = (
        numeric.products if mot_product else tabular.reference_rows if joined else output_rows
    )
    mot_inputs = {op[1]: op[2] for op in ir[1:]} if mot_product else {}
    tables = {}
    separators = delimited_assets(ir)
    for name, raw in original.items():
        if mot_product:
            tables[name] = numeric.read_mot(raw.decode("utf-8-sig"), mot_inputs[name])
            continue
        reader = csv.reader(
            io.StringIO(raw.decode("utf-8-sig"), newline=""), delimiter=separators[name]
        )
        header = next(reader)
        rows = [row for row in reader if row]
        if (
            not rows
            or len(rows) > 100_000
            or len(set(header)) != len(header)
            or any(len(row) != len(header) for row in rows)
        ):
            raise ValueError("UNSUPPORTED_CSV_SCHEMA")
        tables[name] = (header, rows)
    actual = reference(ir, tables)
    oracle_fn = numeric.oracle if mot_product else tabular.oracle_rows if joined else pandas_rows
    expected = oracle_fn(ir, original)
    if not expected or len({tuple(k) for k, _ in expected}) != len(expected):
        raise ValueError("NON_UNIQUE_OUTPUT_KEYS")
    if not same_rows(actual, expected):
        raise ValueError("SOURCE_NUMERICAL_DISAGREEMENT")
    measures = {
        child[1][1]: {n[2] for n in walk(ir) if is_op(n, "first") and n[1] == child[1]}
        for child in walk(ir)
        if is_op(child, "first")
    }
    controls = (
        tabular.measurement_columns(ir, {name: header for name, (header, _) in tables.items()})
        if joined
        else measures
    )
    checks = {}
    for path, item in bound.items():
        name = item["filename"]
        header, rows = tables[name]
        columns = controls.get(name)
        if columns and not joined:
            item["projection"] = {"mapping": {c: c for c in sorted(columns)}}
        if ir[0] == "group_count":
            index = header.index(ir[3])
            changed = reference(
                ir,
                {
                    **tables,
                    name: (
                        header,
                        [
                            ["" if i == index else field for i, field in enumerate(row)]
                            for row in rows
                        ],
                    ),
                },
            )
            if same_rows(changed, expected):
                raise ValueError(f"DATA_DEPENDENCY_FAILED: {path}")
            checks[name] = "SYNTHETIC_MISSING_VALUES_CHANGED_GROUP_COUNTS"
            continue
        # Perturb numerical dependencies while holding row-selection keys fixed.
        indices = [header.index(c) for c in sorted(columns)] if columns else range(2, len(header))
        mutated = [row.copy() for row in rows]
        for row in mutated:
            for i in indices:
                try:
                    value = float(row[i])
                except ValueError:
                    continue
                if math.isfinite(value):
                    row[i] = str(value + max(0.125, abs(value) * 0.01))
        changed = reference(ir, {**tables, name: (header, mutated)})
        if same_rows(changed, expected):
            raise ValueError(f"DATA_DEPENDENCY_FAILED: {path}")
        checks[name] = "SYNTHETIC_PERTURBATION_CHANGED_RESULT"

    identity = [plan["ir"], {path: item["sha256"] for path, item in bound.items()}]
    fingerprint = sha(json.dumps(identity, sort_keys=True).encode())
    family = sha(
        json.dumps(
            [source["repository_key"].lower(), sorted(item["sha256"] for item in bound.values())]
        ).encode()
    )
    slug = f"workflow_{fingerprint[:20]}"
    output = f"{slug}.json"
    if mot_product:
        left, right = ir[1:]
        columns = tables[left[1]][0]
        schema = {"key": columns[:2], "values": columns[2:]}
        instruction = (
            f"Read the two original OpenSim tables benchmark/datasets/{left[1]} and "
            f"benchmark/datasets/{right[1]}. Skip {left[2]} and {right[2]} header lines "
            "respectively. Check that their first two columns agree row by row. "
            "For each row multiply the remaining aligned moment-arm and maximal-force "
            "columns to reproduce the source maximum moments. Keep the first two "
            f"columns as string keys and use {columns[2:]!r} in source order for the "
            f"numeric values. Sort by key. Write pred_results/{output} as a JSON "
            "array of objects with key and values arrays.\n"
        )
        ref = "\n\n".join(inspect.getsource(fn) for fn in (numeric.read_mot, numeric.products))
        ref += (
            f"\n\ndef compute(base):\n    tables = {{name: read_mot((base / name)"
            ".read_text(encoding='utf-8-sig'), skip) "
            f"for name, skip in {tuple(mot_inputs.items())!r}}}"
            f"\n    return products({ir!r}, tables)\n"
        )
    else:
        instruction, schema = instructions(ir, output)
        helpers = (read_table, reference) if joined else (read_table, evaluate, output_rows)
        ref = "\n\n".join(inspect.getsource(fun) for fun in helpers)
        ref += (
            f"\n\ndef compute(base):\n    tables = {{name: read_table(base, name, delim) "
            f"for name, delim in {tuple(separators.items())!r}}}\n"
            f"    return {reference.__name__}({ir!r}, tables)\n"
        )
    oracle = [{"key": key, "values": vals} for key, vals in expected]
    folder = run / "artifacts" / f"{source['id']}_{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    recipe = {
        "id": source["id"],
        "notebook_sha256": source["sha256"],
        "cells": plan["cells"],
        "slug": slug,
        "title": {
            "table": "Reproduce the source results table",
            "series": "Recover the source figure series",
            "joined": "Reconstruct the source-matched observations",
            "group_count": "Reproduce the source grouping and nonmissing counts",
            "mot_product": "Reconstruct maximum moments from aligned OpenSim tables",
        }[ir[0]],
        "output": output,
        "template": "reviewed_program",
        "function": "compute",
        "inputs": list(bound.values()),
        "output_schema": schema,
        "oracle_method": "pandas/NumPy replay of supported original operations",
        "oracle_source": "SOURCE_DERIVED",
        "scientific_relation": "SOURCE_REPRODUCTION",
        "synthesis": "SOURCE_WORKFLOW_IR",
        "workflow": {
            "category": plan["category"],
            "fingerprint": fingerprint,
            "family": family,
            "locations": plan["locations"],
            "anchor": plan["anchor"],
            "operations": plan["ir"],
            "dependency_controls": checks,
        },
    }
    for kind, suffix, body in (
        ("instruction", "txt", instruction),
        ("reference", "py", ref),
        ("oracle", "json", json.dumps(oracle, allow_nan=False)),
    ):
        data = body.encode()
        file = folder / f"{kind}.{suffix}"
        if len(data) > 65_536:
            raise ValueError("ARTIFACT_TOO_LARGE")
        file.write_bytes(data)
        recipe[kind] = {"path": file.relative_to(ROOT).as_posix(), "sha256": sha(data)}
    factory.supported_recipe(recipe)
    factory.synthesize(ROOT, recipe, original)
    return recipe


MAX_REPAIR_ROUNDS = 3
DISPLAY_MAGICS = {
    "%matplotlib inline",
    "%matplotlib notebook",
    "%config Completer.use_jedi = False",
}


def mask_display_lines(source):
    lines = source.splitlines(keepends=True)
    if not any(line.rstrip() in DISPLAY_MAGICS for line in lines):
        return source
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            line, column = token.start
            if token.string == "%" and column == 0 and lines[line - 1].rstrip() in DISPLAY_MAGICS:
                lines[line - 1] = "\n"
    except (tokenize.TokenError, SyntaxError) as exc:
        raise ValueError("Unable to verify notebook display magic") from exc
    return "".join(lines)


def code_lines(raw):
    book = json.loads(raw)
    return book, {
        i: "".join(c.get("source", "")).splitlines(keepends=True)
        for i, c in enumerate(book["cells"])
        if c.get("cell_type") == "code"
    }


def advice_request(raw, round_number, diagnostic):
    """Return a bounded source-only planner request for an explicitly approved notebook."""
    _, cells = code_lines(raw)
    options = numeric.discover(raw)
    relevant = {i for plan in options for i in plan["cells"]}
    source = {str(i): "".join(lines) for i, lines in cells.items() if not options or i in relevant}
    if not 1 <= round_number <= MAX_REPAIR_ROUNDS or len(json.dumps(source)) > 12000:
        raise ValueError("Notebook exceeds the scoped advisory context bound")
    instructions = (
        "Select an output and its exact dependency cells from the supplied Python notebook. "
        "Choose a pandas results table, a matplotlib numeric series, a reshape-and-inner-join, "
        "or a source-aligned array product. Use the supplied compiler anchors if present. "
        "Return JSON with anchor [zero-based cell, one-based line], cells "
        "[sorted zero-based cell IDs], and mask [[cell,line],...]. "
        "Mask only %matplotlib inline or %matplotlib notebook lines. "
        "Keep every scientific operation unchanged. Never return executable code or outputs."
    )
    return {
        "id": f"{sha(raw)}.{round_number}",
        "messages": [
            {"role": "system", "content": instructions},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "diagnostic": diagnostic,
                        "cells": source,
                        "compiler_anchors": [
                            {"anchor": p["anchor"], "cells": p["cells"], "mask": []}
                            for p in options
                        ],
                    }
                ),
            },
        ],
    }


def apply_advice(raw, reply):
    """Accept only a compiler-proven closure with optional display magic masking."""
    if not isinstance(reply, dict) or set(reply) != {"anchor", "cells", "mask"}:
        raise ValueError("Invalid source closure response")
    book, cells = code_lines(raw)
    masks = reply["mask"]
    if not isinstance(masks, list) or len(masks) > 16:
        raise ValueError("Invalid display mask")
    for location in masks:
        if (
            not isinstance(location, list)
            or len(location) != 2
            or any(type(part) is not int for part in location)
        ):
            raise ValueError("Invalid display mask location")
        cell, line = location
        lines = cells.get(cell, [])
        if not 1 <= line <= len(lines) or lines[line - 1].rstrip() not in DISPLAY_MAGICS:
            raise ValueError("Advisory mask would change original scientific source")
        try:
            tokens = list(tokenize.generate_tokens(io.StringIO("".join(lines)).readline))
        except (tokenize.TokenError, SyntaxError) as exc:
            raise ValueError("Unable to verify advisory mask") from exc
        if not any(t.string == "%" and t.start == (line, 0) for t in tokens):
            raise ValueError("Advisory mask is not a standalone display instruction")
        lines[line - 1] = "\n"
    for i, lines in cells.items():
        book["cells"][i]["source"] = "".join(lines)
    prepared = json.dumps(book).encode()
    candidates = [
        plan
        for plan in [*discover(prepared), *numeric.discover(prepared)]
        if list(plan["anchor"]) == reply["anchor"] and plan["cells"] == reply["cells"]
    ]
    if len(candidates) != 1:
        raise ValueError("Suggested closure is not supported by the static compiler")
    return candidates[0]


def experimental_series(state, out, source, plan, rights, recipe, oracle):
    """Create private Completion and Correction drafts with a shared verified parent."""
    if plan["ir"][0] != "series" or not recipe["workflow"]["dependency_controls"]:
        return []
    bound, originals = bind_assets(state, source, assets(plan), rights)
    ir = remap(plan["ir"], bound)
    values = [row["values"] for row in oracle]
    shifted = values[1:] + values[:1]
    wrong = [(row["key"], vals) for row, vals in zip(oracle, shifted, strict=True)]
    expected = [(row["key"], row["values"]) for row in oracle]
    if same_rows(wrong, expected):
        raise ValueError("Experimental correction has no numerical effect")
    helpers = "\n\n".join(inspect.getsource(fn) for fn in (read_table, evaluate))
    drafts = []
    for category, text in (
        ("Completion", "Extend the starter from the first scenario to all requested scenarios."),
        ("Correction", "Diagnose and correct the year alignment in the supplied starter."),
    ):
        directory = out / "experimental" / recipe["slug"] / category.lower()
        directory.mkdir(parents=True, exist_ok=True)
        completion = category == "Completion"
        spec = (*ir[:2], ir[2][:1]) if completion else ir
        # Preserve an incomplete source subflow or a seeded scientific fault.
        scaffold = (
            f"\n\nSPEC = {spec!r}\nFILES = {tuple(originals)!r}\n"
            "\ndef compute(base):\n"
            "    tables = {name: read_table(base, name) for name in FILES}\n"
            "    years = range(*SPEC[1][1:])\n"
        )
        if completion:
            scaffold += (
                "    first_scenario = evaluate(SPEC[2][0], tables)\n"
                '    raise NotImplementedError("Complete the remaining scenario computations.")\n'
            )
        else:
            scaffold += (
                "    series = [evaluate(op, tables) for op in SPEC[2]]\n"
                "    series = [values[1:] + values[:1] for values in series]\n"
                "    return [([str(year)], values) for year, *values in "
                "zip(years, *series, strict=True)]\n"
            )
        starter = (helpers + scaffold).encode()
        compile(starter, "starter.py", "exec")
        (directory / "starter.py").write_bytes(starter)
        instruction = (ROOT / recipe["instruction"]["path"]).read_text()
        (directory / "task_instruction.txt").write_text(f"{text}\n\n{instruction}")
        draft = {
            "category": category,
            "task_id": f"{factory.task_identity(recipe)}_{category.lower()}",
            "parent_task_id": factory.task_identity(recipe),
            "family": recipe["workflow"]["family"],
            "environment": recipe["environment"],
            "source_locations": plan["locations"],
            "input_sha256": {item["filename"]: item["sha256"] for item in bound.values()},
            "starter_sha256": sha(starter),
            "starter_control": "SYNTHETIC_MISSING_SCENARIOS"
            if completion
            else "SYNTHETIC_SHIFTED_VALUES_DIFFER_FROM_ORACLE",
            "status": "EXPERIMENTAL_REVIEW_REQUIRED",
        }
        (directory / "experimental-draft.json").write_text(json.dumps(draft, indent=2) + "\n")
        drafts.append(draft)
    return drafts
