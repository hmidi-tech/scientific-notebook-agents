"""Recognize and independently replay a bounded reshape-and-join workflow."""

from __future__ import annotations

import ast
import io


def operation(value, name):
    return isinstance(value, tuple) and bool(value) and value[0] == name


def names(value):
    if not (
        isinstance(value, list)
        and 1 <= len(value) <= 32
        and all(isinstance(item, str) and item for item in value)
        and len(set(value)) == len(value)
    ):
        raise ValueError("Expected a bounded set of literal column names")
    return tuple(value)


def frame_expression(node, lower, is_pandas_wide):
    """Read the AST shape without invoking any notebook method."""
    if not isinstance(node.func, ast.Attribute) or any(kw.arg is None for kw in node.keywords):
        return None
    method = node.func.attr
    if method == "reset_index" and not node.args and not node.keywords:
        base = node.func.value
        if (
            isinstance(base, ast.Call)
            and is_pandas_wide(base)
            and len(base.args) == 1
            and {kw.arg for kw in base.keywords} == {"stubnames", "i", "j", "sep"}
            and len(base.keywords) == 4
        ):
            options = {kw.arg: lower(kw.value) for kw in base.keywords}
            fields, keys = names(options["stubnames"]), names(options["i"])
            period, separator = options["j"], options["sep"]
            frame = lower(base.args[0])
            if (
                (operation(frame, "read") or operation(frame, "drop"))
                and isinstance(period, str)
                and period
                and period not in {*fields, *keys}
                and not set(fields) & set(keys)
                and separator in {"_", "-"}
            ):
                return ("wide", frame, fields, keys, period, separator)
        return None

    if method not in {"drop", "dropna", "merge"}:
        return None
    options = {kw.arg: lower(kw.value) for kw in node.keywords}
    if len(options) != len(node.keywords):
        return None
    frame = lower(node.func.value)
    if method == "drop" and operation(frame, "read"):
        if len(node.args) == 1 and options == {"axis": 1}:
            return ("drop", frame, names(lower(node.args[0])))
        if not node.args and set(options) == {"columns"}:
            return ("drop", frame, names(options["columns"]))
    if method == "dropna" and any(operation(frame, role) for role in ("read", "drop", "wide")):
        if not node.args and set(options) <= {"subset"}:
            subset = names(options["subset"]) if "subset" in options else ()
            return ("dropna", frame, subset)
    if method == "merge" and len(node.args) == 1:
        if set(options) not in ({"on"}, {"on", "how"}) or options.get("how", "inner") != "inner":
            return None
        right = lower(node.args[0])
        if not (operation(frame, "dropna") and operation(right, "dropna")):
            return None
        wide = frame[1]
        if not operation(wide, "wide") or frame[2] or not right[2]:
            return None
        join = names(options["on"])
        if set(join) != {*wide[3], wide[4]}:
            return None
        # Keep one source-declared numeric feature from each input. The first
        # two features on each side are retained when available.
        groups = (wide[3][0], wide[4])
        values = (*wide[2][:2], *right[2][:2])
        if len(set(values)) == len(values) and not set(join) & set(values):
            return ("joined", frame, right, join, groups, values)
    return None


def measurement_columns(ir, headers):
    left, right = ir[1:3]
    wide = left[1]
    left_input = wide[1][1] if operation(wide[1], "drop") else wide[1]
    right_input = right[1][1] if operation(right[1], "drop") else right[1]
    if left_input[1] == right_input[1]:
        raise ValueError("Join requires distinct input assets")
    selected_stems = set(wide[2][:2])
    selected_fields = set()
    for column in headers[left_input[1]]:
        stem, _, period = column.rpartition(wide[5])
        if stem in selected_stems and period.isascii() and period.isdigit():
            selected_fields.add(column)
    return {
        left_input[1]: selected_fields,
        right_input[1]: set(right[2][:2]),
    }


def reference_rows(ir, tables):
    """Independent standard-library reconstruction of the retained source operations."""
    from decimal import Decimal, InvalidOperation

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

    def reshape(rows, columns, fields, keys, period, sep):
        if any(name in columns for name in [*fields, period]) or not set(keys) <= set(columns):
            raise ValueError("wide-to-long name collision or absent index column")
        by_field = {}
        for field in fields:
            stem = field + sep
            mapping = {
                name[len(stem) :]: name
                for name in columns
                if name.startswith(stem)
                and name[len(stem) :].isascii()
                and name[len(stem) :].isdigit()
            }
            if not mapping or len({int(label) for label in mapping}) != len(mapping):
                raise ValueError("missing or ambiguous numeric periods")
            by_field[field] = mapping
        periods = set(next(iter(by_field.values())))
        if (
            any(set(mapping) != periods for mapping in by_field.values())
            or len(rows) * len(periods) > 100_000
        ):
            raise ValueError("unsupported sparse or oversized reshape")
        shaped = {name for mapping in by_field.values() for name in mapping.values()}
        if len(shaped) != len(fields) * len(periods):
            raise ValueError("ambiguous reshape column")
        carried = [name for name in columns if name not in shaped]
        return [*carried, period, *fields], [
            {
                **{name: row[name] for name in carried},
                period: str(int(label)),
                **{field: row[by_field[field][label]] for field in fields},
            }
            for row in rows
            for label in sorted(periods)
        ]

    def materialize(node):
        kind, base, *options = node
        if kind == "read":
            columns, rows = tables[base]
            return columns, [dict(zip(columns, row, strict=True)) for row in rows]
        columns, rows = materialize(base)
        if kind == "drop":
            if not set(options[0]) <= set(columns):
                raise ValueError("missing dropped source column")
            keep = [name for name in columns if name not in options[0]]
            return keep, [{name: row[name] for name in keep} for row in rows]
        if kind == "dropna":
            subset = options[0] or columns
            return columns, [
                row for row in rows if all(row[name] not in missing for name in subset)
            ]
        if kind == "wide":
            return reshape(rows, columns, *options)
        raise ValueError("Unsupported tabular operation")

    def dtype(rows, field):
        try:
            values = [Decimal(row[field]) for row in rows]
        except InvalidOperation:
            return str
        if not all(value.is_finite() for value in values):
            raise ValueError("Nonfinite join key")
        return Decimal

    def index(rows, fields, types):
        result = {}
        for row in rows:
            if any(row[field] in missing for field in fields):
                raise ValueError("Null join key")
            key = tuple(cast(row[field]) for field, cast in zip(fields, types, strict=True))
            if key in result:
                raise ValueError("Join requires unique keys on each side")
            result[key] = row
        return result

    _, left_expr, right_expr, join, groups, values = ir
    lcols, left = materialize(left_expr)
    rcols, right = materialize(right_expr)
    if not left or not right or (set(lcols) & set(rcols)) - set(join):
        raise ValueError("Empty inputs or overlapping non-key columns")
    types = [dtype(left, name) for name in join]
    if types != [dtype(right, name) for name in join]:
        raise ValueError("Join key representation differs between inputs")
    if types[join.index(left_expr[1][4])] is not Decimal:
        raise ValueError("Reshaped period must be numeric on both sides")
    lindex, rindex = index(left, join, types), index(right, join, types)
    output = []
    for key in lindex.keys() & rindex.keys():
        row = {**lindex[key], **rindex[key]}
        labels = [
            str(int(key[join.index(name)])) if name == left_expr[1][4] else row[name]
            for name in groups
        ]
        output.append((labels, [float(row[name]) for name in values]))
    return sorted(output)


def oracle_rows(ir, original):
    """Replay the original pandas semantics independently of the standard-library path."""
    import pandas as pd

    def run(node):
        kind, base, *options = node
        if kind == "read":
            return pd.read_csv(io.BytesIO(original[base]), sep=options[0] if options else ",")
        frame = run(base)
        if kind == "drop":
            return frame.drop(columns=list(options[0]))
        if kind == "dropna":
            return frame.dropna(subset=list(options[0]) or None)
        if kind == "wide":
            fields, keys, period, sep = options
            return pd.wide_to_long(
                frame, stubnames=list(fields), i=list(keys), j=period, sep=sep
            ).reset_index()
        raise ValueError("Unsupported pandas replay operation")

    _, lhs, rhs, join, group, measures = ir
    left, right = run(lhs), run(rhs)
    if left[list(join)].isna().any().any() or right[list(join)].isna().any().any():
        raise ValueError("Null join key")
    result = left.merge(right, on=list(join), validate="one_to_one")
    if any(not pd.api.types.is_numeric_dtype(result[name]) for name in measures):
        raise ValueError("Selected output must contain numeric measurements")
    return sorted(
        ([str(row[0]), str(row[1])], list(map(float, row[2:])))
        for row in result[[*group, *measures]].itertuples(index=False, name=None)
    )


def instruction(ir):
    _, left, right, join, group, values = ir
    wide = left[1]

    def input_text(expr):
        if operation(expr, "drop"):
            return f"read {expr[1][1]} and remove {list(expr[2])!r}"
        return f"read {expr[1]}"

    result = (
        f"For the first input, {input_text(wide[1])}. Reshape the fields "
        f"{list(wide[2])!r} from wide to long using index {list(wide[3])!r}. "
        f"Parse the numeric suffix after {wide[5]!r} as {wide[4]!r}. "
        "Preserve other fields and drop rows with any missing field after the reshape.\n"
        f"For the second input, {input_text(right[1])}. Drop rows missing any of "
        f"{list(right[2])!r}. Treat standard pandas CSV missing-value tokens as missing.\n"
        f"Inner join on all columns {list(join)!r}. Return the source-matched observations "
        f"before later filtering, with key fields {list(group)!r} as strings and numeric "
        f"values {list(values)!r}, both in this order.\n"
    )
    return result, {"key": list(group), "values": list(values)}
