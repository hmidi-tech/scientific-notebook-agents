"""Static, conservative analysis of notebook slices and numeric table expressions."""

import ast
import json
import posixpath
import re
import symtable
import warnings
from types import SimpleNamespace

LOAD = {
    "load",
    "loadtxt",
    "genfromtxt",
    "open",
    "read_csv",
    "read_excel",
    "read_table",
    "read_json",
    "read_parquet",
    "loadmat",
    "read_fwf",
    "fetch_openml",
}
ANALYSIS = {
    "aggregate",
    "agg",
    "accuracy_score",
    "average_precision_score",
    "correlation",
    "corr",
    "count",
    "describe",
    "groupby",
    "integrate",
    "linregress",
    "mean",
    "median",
    "mean_squared_error",
    "percentile",
    "quantile",
    "resample",
    "r2_score",
    "roc_auc_score",
    "score",
    "std",
    "sum",
    "trapz",
    "trapezoid",
    "value_counts",
    "var",
}
OUTPUT = {"save", "savefig", "savetxt", "to_csv", "to_json", "to_excel", "to_parquet"}
PLOT = {"bar", "barplot", "boxplot", "hist", "imshow", "lineplot", "plot", "scatter", "scatterplot"}
SUFFIX = re.compile(
    r"\.(csv|tsv|json|xlsx?|txt|dat|npy|npz|mat|parquet|nc|trc|mot|frc)(?:$|[?#])", re.I
)
SERIES_METRICS = {
    "corr": "correlation",
    "mean_squared_error": "paired_error",
    "r2_score": "paired_error",
    "accuracy_score": "binary_metrics",
    "linregress": "regression",
}
SCALAR_METRICS = {"mean", "std", "sum", "min", "max", "count", "median", "describe"}
STATEFUL_METHODS = {"append", "extend", "fit", "fit_transform", "partial_fit", "update"}


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = dotted(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def qualified(node, aliases):
    path = dotted(node).split(".")
    return ".".join((aliases.get(path[0], path[0]), *path[1:]))


def static_value(node, values, aliases):
    if isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float, type(None))):
        return node.value
    if isinstance(node, ast.Name):
        return values.get(node.id)
    if isinstance(node, ast.JoinedStr):
        parts = [
            static_value(part.value, values, aliases)
            if isinstance(part, ast.FormattedValue)
            and part.conversion in (-1, 115)
            and not part.format_spec
            else static_value(part, values, aliases)
            for part in node.values
        ]
        return "".join(map(str, parts)) if all(part is not None for part in parts) else None
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Div)):
        left, right = (static_value(part, values, aliases) for part in (node.left, node.right))
        if isinstance(left, str) and isinstance(right, str):
            return left + right if isinstance(node.op, ast.Add) else posixpath.join(left, right)
    if isinstance(node, ast.Call):
        name = qualified(node.func, aliases)
        args = [static_value(arg, values, aliases) for arg in node.args]
        if name in ("os.path.join", "posixpath.join", "pathlib.Path", "Path") and args:
            if all(isinstance(arg, str) for arg in args):
                return posixpath.join(*args)
    return None


def root_name(node):
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def column(node):
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
        if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
            return node.value.id, node.slice.value
    return None


def proposal(node, bindings, aliases):
    if not isinstance(node, ast.Call):
        return None
    method = qualified(node.func, aliases).rsplit(".", 1)[-1]
    if method in SCALAR_METRICS and not node.args and not node.keywords:
        receiver = node.func.value if isinstance(node.func, ast.Attribute) else None
        field = column(receiver)
        group = []
        if field is None and isinstance(receiver, ast.Subscript):
            base = receiver.value
            if (
                isinstance(base, ast.Call)
                and isinstance(base.func, ast.Attribute)
                and base.func.attr == "groupby"
                and isinstance(base.func.value, ast.Name)
                and len(base.args) == 1
                and isinstance(base.args[0], ast.Constant)
                and isinstance(base.args[0].value, str)
                and not base.keywords
                and isinstance(receiver.slice, ast.Constant)
                and isinstance(receiver.slice.value, str)
            ):
                field = base.func.value.id, receiver.slice.value
                group = [base.args[0].value]
        if field and field[0] in bindings:
            return {
                "template": "describe" if method == "describe" else "summary",
                "metric": method,
                "group": group,
                "columns": [field[1]],
                **bindings[field[0]],
            }
    if method in SERIES_METRICS and not node.keywords:
        if method == "corr" and isinstance(node.func, ast.Attribute):
            inputs = [column(node.func.value), *(column(arg) for arg in node.args)]
        else:
            inputs = [column(arg) for arg in node.args]
        if (
            len(inputs) == 2
            and all(inputs)
            and inputs[0][0] == inputs[1][0]
            and inputs[0][0] in bindings
        ):
            return {
                "template": SERIES_METRICS[method],
                "metric": method,
                "group": [],
                "columns": [item[1] for item in inputs],
                **bindings[inputs[0][0]],
            }
    return None


def ast_cells(notebook):
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != "code":
            continue
        lines = cell.source.splitlines()
        magic = any(line.lstrip().startswith(("%", "!", "?")) for line in lines)
        if any(line.lstrip().startswith("%%") for line in lines):
            yield index, None, True
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(
                    "\n".join(
                        "" if line.lstrip().startswith(("%", "!", "?")) else line for line in lines
                    )
                )
        except (SyntaxError, ValueError):
            tree = None
        yield index, tree, magic


def notebook_document(raw):
    try:
        notebook = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Malformed notebook document") from exc
    if not isinstance(notebook, dict) or notebook.get("nbformat") != 4:
        raise ValueError("Only notebook format 4 is supported")
    if not isinstance(notebook.get("cells"), list):
        raise ValueError("Malformed notebook cell list")
    cells = []
    for record in notebook["cells"]:
        if not isinstance(record, dict) or not isinstance(record.get("cell_type"), str):
            raise ValueError("Malformed notebook cell")
        source = record.get("source", "")
        if isinstance(source, list) and all(isinstance(line, str) for line in source):
            source = "".join(source)
        if not isinstance(source, str):
            raise ValueError("Malformed notebook cell source")
        cells.append(SimpleNamespace(cell_type=record["cell_type"], source=source))
    return SimpleNamespace(nbformat=4, cells=cells)


def mutation(node):
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return None
    if node.func.attr in STATEFUL_METHODS or any(
        k.arg == "inplace" and isinstance(k.value, ast.Constant) and k.value.value is True
        for k in node.keywords
    ):
        return root_name(node.func.value)
    return None


def statement_dependencies(statement):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        table = symtable.symtable(ast.unparse(statement), "<notebook statement>", "exec")
    reads = {symbol.get_name() for symbol in table.get_symbols() if symbol.is_referenced()}
    defined = {
        symbol.get_name()
        for symbol in table.get_symbols()
        if symbol.is_assigned() or symbol.is_imported() or symbol.is_namespace()
    }
    scopes = list(table.get_children())
    while scopes:
        scope = scopes.pop()
        reads.update(
            s.get_name() for s in scope.get_symbols() if s.is_global() and s.is_referenced()
        )
        scopes.extend(scope.get_children())
    changed = {name for node in ast.walk(statement) if (name := mutation(node))}
    targets = []
    if isinstance(statement, ast.Assign):
        targets = statement.targets
    elif isinstance(statement, (ast.AnnAssign, ast.AugAssign)):
        targets = [statement.target]
    for target in targets:
        for node in ast.walk(target):
            if isinstance(node, (ast.Attribute, ast.Subscript)) or (
                node == target and isinstance(statement, ast.AugAssign)
            ):
                if name := root_name(node):
                    changed.add(name)
    return reads | changed, defined - changed, changed


def statement_slice(raw, final_cell, outputs):
    """Return source statements needed by named outputs at a pinned cell boundary."""
    notebook = notebook_document(raw)
    selected = []
    live = set(outputs)
    for index, tree, _ in reversed(list(ast_cells(notebook))):
        if index > final_cell or tree is None:
            continue
        for statement in reversed(tree.body):
            reads, defined, changed = statement_dependencies(statement)
            if live & (defined | changed):
                live.difference_update(defined)
                live.update(reads)
                selected.append((index, statement.lineno, statement.end_lineno))
    return sorted(selected)


def inspect_notebook(raw):
    notebook = notebook_document(raw)

    imports, summaries, unparsed, paths, subtasks, proposals = set(), [], [], set(), [], []
    definitions, dependencies, aliases, values, bindings = {}, {}, {}, {}, {}
    headings = [
        line.strip()[:200]
        for cell in notebook.cells
        if cell.cell_type == "markdown"
        for line in cell.source.splitlines()
        if line.startswith("#")
    ][:12]
    for index, tree, magic in ast_cells(notebook):
        if magic or tree is None:
            unparsed.append(index)
        if tree is None:
            continue
        reads = set().union(*(statement_dependencies(s)[0] for s in tree.body))
        direct = {definitions[n] for n in reads if n in definitions}
        closure = direct.union(*(dependencies[d] for d in direct))
        dependencies[index] = closure
        calls, local_paths = set(), set()
        for statement in tree.body:
            if isinstance(statement, (ast.Import, ast.ImportFrom)):
                prefix = f"{statement.module}." if isinstance(statement, ast.ImportFrom) else ""
                for item in statement.names:
                    name = item.asname or item.name.split(".")[0]
                    aliases[name] = prefix + item.name
                    imports.add((prefix + item.name).split(".")[0])
                    definitions[name] = index
                continue
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                definitions[statement.name] = index
            expression = getattr(statement, "value", None)
            for node in ast.walk(statement):
                if not isinstance(node, ast.Call):
                    continue
                name = qualified(node.func, aliases).rsplit(".", 1)[-1]
                calls.add(name)
                if name in LOAD and node.args:
                    path = static_value(node.args[0], values, aliases)
                    if isinstance(path, str) and SUFFIX.search(path):
                        local_paths.add(path)
                if root := mutation(node):
                    definitions[root] = index
                    bindings.pop(root, None)
            if expression is not None and (supported := proposal(expression, bindings, aliases)):
                proposals.append({**supported, "cell": index, "slice": sorted({index, *closure})})
            if isinstance(statement, ast.Assign):
                targets = statement.targets
            elif isinstance(statement, (ast.AnnAssign, ast.AugAssign)):
                targets = [statement.target]
            else:
                targets = []
            for target in targets:
                for element in (
                    target.elts if isinstance(target, (ast.Tuple, ast.List)) else [target]
                ):
                    root = root_name(element)
                    if not root:
                        continue
                    definitions[root] = index
                    bindings.pop(root, None)
                    values.pop(root, None)
                    if isinstance(element, ast.Name) and not isinstance(statement, ast.AugAssign):
                        if (value := static_value(expression, values, aliases)) is not None:
                            values[root] = value
                        if (
                            isinstance(expression, ast.Call)
                            and expression.args
                            and qualified(expression.func, aliases) == "pandas.read_csv"
                            and not expression.keywords
                            and len(expression.args) == 1
                        ):
                            path = static_value(expression.args[0], values, aliases)
                            if isinstance(path, str) and path.lower().endswith(".csv"):
                                bindings[root] = {"data_path": path, "load_cell": index}
        paths.update(local_paths)
        if relevant := sorted(calls & (LOAD | ANALYSIS | OUTPUT | PLOT)):
            summaries.append({"index": index, "calls": relevant, "data_paths": sorted(local_paths)})
        if operations := sorted(calls & (ANALYSIS | OUTPUT | PLOT)):
            subtasks.append(
                {"cell": index, "slice": sorted({index, *closure}), "operations": operations}
            )
    return {
        "cell_count": len(notebook.cells),
        "headings": headings,
        "imports": sorted(imports),
        "data_paths": sorted(paths),
        "unparsed_cells": unparsed,
        "relevant_cells": summaries,
        "subtasks": subtasks,
        "automatic_proposals": proposals,
    }
