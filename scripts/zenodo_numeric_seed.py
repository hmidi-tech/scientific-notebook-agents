"""Strict source closure for aligned OpenSim array products."""

from __future__ import annotations

import ast
import io
import json
import warnings


def slice_start(node):
    if not (
        isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Name)
        and isinstance(node.slice, ast.Tuple)
        and len(node.slice.elts) == 2
    ):
        return None
    rows, columns = node.slice.elts
    if not (
        isinstance(rows, ast.Slice)
        and not any((rows.lower, rows.upper, rows.step))
        and isinstance(columns, ast.Slice)
        and not any((columns.upper, columns.step))
        and isinstance(columns.lower, ast.Constant)
        and columns.lower.value == 2
    ):
        return None
    return node.value.id


def discover(raw):
    """Require exact loaders, an isolated copy and an aligned positional product."""
    aliases, loaders, plans = {}, {}, []
    for cell_id, cell in enumerate(json.loads(raw)["cells"]):
        if cell.get("cell_type") != "code":
            continue
        try:
            from scripts.zenodo_workflow import mask_display_lines

            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(mask_display_lines("".join(cell.get("source", ""))))
        except (SyntaxError, ValueError):
            loaders.clear()
            continue
        stmts = tree.body
        for i, stmt in enumerate(stmts):
            loc = cell_id, stmt.lineno
            if isinstance(stmt, ast.Import):
                for entry in stmt.names:
                    alias = entry.asname or entry.name.split(".")[0]
                    aliases.pop(alias, None)
                    if entry.name == "numpy":
                        aliases[alias] = loc
                continue
            if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
                loaders.clear()
                continue
            lhs, rhs = stmt.targets[0], stmt.value
            if (
                isinstance(lhs, ast.Name)
                and isinstance(rhs, ast.Call)
                and isinstance(rhs.func, ast.Attribute)
                and rhs.func.attr == "loadtxt"
                and isinstance(rhs.func.value, ast.Name)
                and rhs.func.value.id in aliases
                and len(rhs.args) == 1
                and isinstance(rhs.args[0], ast.Constant)
                and isinstance(rhs.args[0].value, str)
                and rhs.args[0].value.endswith(".mot")
                and len(rhs.keywords) == 1
                and rhs.keywords[0].arg == "skiprows"
                and isinstance(rhs.keywords[0].value, ast.Constant)
                and type(rhs.keywords[0].value.value) is int
                and 1 <= rhs.keywords[0].value.value <= 32
            ):
                loaders[lhs.id] = (
                    ("mot_read", rhs.args[0].value, rhs.keywords[0].value.value),
                    (aliases[rhs.func.value.id], loc),
                )
                aliases.pop(lhs.id, None)
                continue
            if (
                isinstance(lhs, ast.Name)
                and isinstance(rhs, ast.BinOp)
                and isinstance(rhs.op, ast.Mult)
                and isinstance(rhs.left, ast.Name)
                and rhs.left.id in loaders
                and isinstance(rhs.right, ast.Constant)
                and rhs.right.value == 1
                and i + 1 < len(stmts)
                and lhs.id not in loaders
            ):
                nxt = stmts[i + 1]
                if (
                    isinstance(nxt, ast.Assign)
                    and len(nxt.targets) == 1
                    and slice_start(nxt.targets[0]) == lhs.id
                    and isinstance(nxt.value, ast.BinOp)
                    and isinstance(nxt.value.op, ast.Mult)
                ):
                    left, right = slice_start(nxt.value.left), slice_start(nxt.value.right)
                    if left == rhs.left.id and right in loaders and left != right:
                        a, a_locs = loaders[left]
                        b, b_locs = loaders[right]
                        anchor = cell_id, nxt.lineno
                        places = sorted({*a_locs, *b_locs, loc, anchor})
                        if a[1] != b[1]:
                            plans.append(
                                {
                                    "category": "Subflow",
                                    "anchor": anchor,
                                    "cells": sorted({p[0] for p in places}),
                                    "locations": places,
                                    "ir": ("mot_product", a, b),
                                }
                            )
            loaders.clear()
            if isinstance(lhs, ast.Name):
                aliases.pop(lhs.id, None)
    return plans


def read_mot(text, skip):
    lines = text.splitlines()
    header = lines[skip - 1].split()
    rows = [line.split() for line in lines[skip:] if line.strip()]
    if (
        not 3 <= len(header) <= 16
        or len(set(header)) != len(header)
        or not 2 <= len(rows) <= 1000
        or any(len(row) != len(header) for row in rows)
    ):
        raise ValueError("Invalid OpenSim table shape")
    return header, rows


def products(ir, tables):
    from math import isfinite

    (_, a, b) = ir
    h1, r1 = tables[a[1]]
    h2, r2 = tables[b[1]]
    if h1[2:] != h2[2:] or len(r1) != len(r2):
        raise ValueError("Unaligned OpenSim tables")
    output = []
    for left, right in zip(r1, r2, strict=True):
        x, y = list(map(float, left)), list(map(float, right))
        if not all(map(isfinite, [*x, *y])) or x[:2] != y[:2]:
            raise ValueError("Nonfinite data or disagreeing alignment columns")
        output.append(([str(x[0]), str(x[1])], [u * v for u, v in zip(x[2:], y[2:], strict=True)]))
    return sorted(output)


def oracle(ir, original):
    import numpy as np

    a, b = ir[1:]
    x, y = [np.loadtxt(io.BytesIO(original[op[1]]), skiprows=op[2]) for op in (a, b)]
    return sorted(
        ([str(float(t)), str(float(angle))], [float(v) for v in row])
        for (t, angle), row in zip(x[:, :2], x[:, 2:] * y[:, 2:], strict=True)
    )
