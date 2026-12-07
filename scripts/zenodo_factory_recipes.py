"""Curator recipes and rational oracles for the Zenodo task factory."""

import ast
import csv
import io
import json
import math
import re
from collections import defaultdict
from fractions import Fraction
from pathlib import Path, PurePosixPath
from pprint import pformat
from urllib.parse import quote, urlsplit

METRICS = {
    "describe": "count, arithmetic mean, sample standard deviation, minimum, maximum",
    "quantile_profile": (
        "minimum, maximum, arithmetic mean, sample standard deviation, "
        "25th percentile, median, and 75th percentile"
    ),
    "paired_error": "count, mean error (observed minus predicted), mean squared error, and R²",
    "summary": "the requested scalar statistic",
    "correlation": "Pearson's sample correlation coefficient",
    "regression": "OLS slope, intercept and R² for the second column against the first",
    "binary_metrics": "binary classification accuracy, using labels 0 and 1",
    "integration": "the trapezoidal integral of the second column over the first, in file order",
}
LABEL = re.compile(r"[a-z][a-z0-9_]{1,40}")
BASENAME = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,65}")
SHA256 = re.compile(r"[a-f0-9]{64}")
UCI_ADULT = "https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.data"
PANDAS_DEFAULT_NA = {
    "", "#N/A", "#N/A N/A", "#NA", "-1.#IND", "-1.#QNAN", "-NaN", "-nan",
    "1.#IND", "1.#QNAN", "<NA>", "N/A", "NA", "NULL", "NaN", "None", "n/a", "nan", "null",
}


def metric_names(spec):
    if spec["template"] == "summary":
        return [spec["metric"]]
    return {
        "describe": ["count", "mean", "sample_std", "minimum", "maximum"],
        "quantile_profile": ["minimum", "maximum", "mean", "sample_std", "q25", "median", "q75"],
        "paired_error": ["count", "mean_error", "mse", "r_squared"],
        "correlation": ["pearson_r"],
        "regression": ["ols_slope", "ols_intercept", "r_squared"],
        "binary_metrics": ["accuracy"],
        "integration": ["trapezoidal_integral"],
    }[spec["template"]]


# How many value columns each template actually consumes. ``describe`` and
# ``summary`` reduce a single column to scalar moments; the paired templates
# read exactly the first two columns (observed/predicted, x/y, label/pred).
# Enforcing this closes the batch-05 ambiguity where a ``describe`` recipe
# named two columns but the oracle silently summarized only the first.
COLUMN_ARITY = {
    "describe": 1,
    "quantile_profile": 1,
    "summary": 1,
    "paired_error": 2,
    "correlation": 2,
    "regression": 2,
    "binary_metrics": 2,
    "integration": 2,
}


def require_column_arity(spec):
    """Reject recipes whose column count does not match the template.

    This guarantees the instruction text, the independent oracle and the
    gold program all operate on exactly the columns a reader would expect:
    one measured column for ``describe``/``summary``, an ordered pair for the
    relational templates. Extra columns are never silently dropped.
    """
    template = spec["template"]
    arity = COLUMN_ARITY.get(template)
    if arity is None:
        raise ValueError(f"Unknown template {template!r}")
    columns = spec.get("columns") or []
    if len(columns) != arity:
        raise ValueError(
            f"Template {template!r} summarizes exactly {arity} column(s); "
            f"got {len(columns)}: {columns}"
        )


# The scalar statistics a ``summary`` recipe may request. These are exactly the
# keys the oracle computes below (plus ``std``); any other metric is unsupported
# and must be rejected before reference execution rather than crashing the oracle.
SUMMARY_METRICS = frozenset({"count", "mean", "sum", "min", "max", "median", "std"})


def supported_recipe(recipe):
    """Cheap, deterministic pre-flight validation of a reviewed recipe.

    This rejects a structurally unsupported proposal *before* it reaches
    dataset download or reference execution, so an invalid schema costs no
    Docker runs and, crucially, never aborts a whole batch: the caller records
    the raised reason as a per-task ``BLOCKED`` outcome and keeps processing the
    remaining recipes. It checks only what can be decided from the recipe text
    (known template, column arity, a valid ``summary`` metric, a well-formed
    slug and at least one declared input). Column existence and data-rights are
    still verified downstream against the real projected table.
    """
    template = recipe.get("template")

    if template == "reviewed_program":
        root = Path(__file__).resolve().parent.parent

        task_identity(recipe)

        inputs = recipe.get("inputs", [])
        if not 1 <= len(inputs) <= 4:
            raise ValueError("Expected one to four reviewed inputs")

        for item in inputs:
            valid_input(item)

        if len({item["filename"] for item in inputs}) != len(inputs):
            raise ValueError("Duplicate input filenames")

        output = recipe.get("output", "")
        if not BASENAME.fullmatch(output) or not output.endswith(".json"):
            raise ValueError("Invalid reviewed program output")

        if not recipe.get("oracle_method"):
            raise ValueError("Missing independent oracle method")

        for key in ("instruction", "reference", "oracle"):
            read_reviewed_artifact(root, recipe[key])

        if recipe.get("function") and not LABEL.fullmatch(recipe["function"]):
            raise ValueError("Invalid reviewed function")

        return

    if template not in COLUMN_ARITY:
        raise ValueError(f"Unsupported template {template!r}")
    require_column_arity(recipe)
    if template == "summary":
        metric = recipe.get("metric")
        if metric not in SUMMARY_METRICS:
            raise ValueError(
                f"Unsupported summary metric {metric!r}; "
                f"expected one of {sorted(SUMMARY_METRICS)}"
            )
    slug = recipe.get("slug")
    if slug is not None and not LABEL.fullmatch(slug):
        raise ValueError(f"Invalid subtask slug {slug!r}")
    if not recipe.get("inputs"):
        raise ValueError("Recipe declares no inputs")


def deterministic_oracle(data, spec):
    """Compute via exact rational moments, independent of the float reference."""
    require_column_arity(spec)
    groups = defaultdict(list)
    for row in csv.DictReader(io.StringIO(data.decode("utf-8"))):
        key = tuple(row[column] for column in spec["group"])
        groups[key].append(tuple(Fraction(row[column]) for column in spec["columns"]))
    results = []
    for key, tuples in sorted(groups.items()):
        size = len(tuples)
        true = [row[0] for row in tuples]
        total = sum(true)
        centered_squares = sum(x**2 for x in true) - total**2 / size
        kind = spec["template"]
        if kind == "summary":
            ordered = sorted(true)
            metrics = {
                "count": size,
                "mean": float(total / size),
                "sum": float(total),
                "min": float(ordered[0]),
                "max": float(ordered[-1]),
                "median": float((ordered[(size - 1) // 2] + ordered[size // 2]) / 2),
            }
            value = (
                math.sqrt(centered_squares / (size - 1))
                if spec["metric"] == "std"
                else metrics[spec["metric"]]
            )
            values = [value]
        elif kind == "describe":
            values = [
                size,
                float(total / size),
                math.sqrt(centered_squares / (size - 1)),
                float(min(true)),
                float(max(true)),
            ]
        elif kind == "quantile_profile":
            ordered = sorted(true)
            quantiles = []
            for fraction in (Fraction(1, 4), Fraction(1, 2), Fraction(3, 4)):
                rank = (size - 1) * fraction
                lower = int(rank)
                upper = min(size - 1, lower + 1)
                quantiles.append(float(ordered[lower] + (rank - lower) *
                                       (ordered[upper] - ordered[lower])))
            values = [
                float(ordered[0]), float(ordered[-1]), float(total / size),
                math.sqrt(centered_squares / (size - 1)), *quantiles,
            ]
        elif kind == "paired_error":
            pred = [row[1] for row in tuples]
            sse = sum(x * x + y * y - 2 * x * y for x, y in tuples)
            values = [
                size,
                float((total - sum(pred)) / size),
                float(sse / size),
                float(1 - sse / centered_squares),
            ]
        elif kind == "binary_metrics":
            if any(a not in (0, 1) or b not in (0, 1) for a, b in tuples):
                raise ValueError("Expected binary labels and predictions")
            values = [sum(int(a == b) for a, b in tuples) / size]
        elif kind == "integration":
            if size < 2 or any(b[0] <= a[0] for a, b in zip(tuples[:-1], tuples[1:], strict=True)):
                raise ValueError("Expected strictly increasing coordinates")
            trapezoids = sum(
                (x1 - x0) * (y0 + y1)
                for (x0, y0), (x1, y1) in zip(tuples[:-1], tuples[1:], strict=True)
            )
            values = [float(trapezoids / 2)]
        else:
            y_sum = sum(y for _, y in tuples)
            cross = sum(x * y for x, y in tuples) - total * y_sum / size
            y_squares = sum(y * y for _, y in tuples) - y_sum**2 / size
            r2 = cross**2 / (centered_squares * y_squares)
            if kind == "correlation":
                values = [math.copysign(math.sqrt(r2), cross)]
            else:
                slope = cross / centered_squares
                values = [float(slope), float((y_sum - slope * total) / size), float(r2)]
        results.append({"key": list(key), "values": values})
    return results


def apply_projection(data, projection):
    """Produce canonical projected CSV bytes for any supported source format.

    The CSV path (no ``format`` or ``format == "csv"``) stays byte-identical to
    :func:`project_csv`, so every committed recipe and batch is unchanged. Any
    other format is routed to the generalized adapter layer
    (:mod:`scripts.zenodo_factory_adapters`), imported lazily to avoid a circular
    import (adapters depends on ``project_csv``). The adapters emit the same
    canonical CSV the oracle and gold program already consume, so the rest of
    the factory is reused unchanged (mission P2).
    """
    if not projection or projection.get("format", "csv") == "csv":
        projected = project_csv(data, projection)
    else:
        from scripts.zenodo_factory_adapters import adapt_to_csv

        projected = adapt_to_csv(data, projection)
    # Apply the reviewed mapping and row-selection rule before narrowing the
    # public table to the recipe's actual inputs.
    if projection and "result_columns" in projection:
        columns = projection["result_columns"]
        if not columns or len(set(columns)) != len(columns) or not set(columns) <= set(
            projection["mapping"]
        ):
            raise ValueError("Invalid projected result columns")
        projected = project_csv(projected, {"mapping": {column: column for column in columns}})
    return projected


def project_csv(data, spec):
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter=spec.get("delimiter", ","))
    for _ in range(spec.get("skip_rows", 0)):
        next(rows)
    header = next(rows) if spec.get("header", True) else None
    mapping = spec["mapping"]
    indexes = [header.index(key) if isinstance(key, str) else key for key in mapping.values()]
    target = io.StringIO(newline="")
    writer = csv.writer(target, lineterminator="\n")
    writer.writerow(mapping)
    missing = PANDAS_DEFAULT_NA if spec.get("pandas_default_na") else {""}
    for raw in rows:
        if not raw or len(raw) <= max(indexes):
            continue
        values = [raw[i].strip() for i in indexes]
        if any(value in missing for value in values):
            continue
        if (
            "select" in spec
            and values[list(mapping).index(spec["select"][0])] not in spec["select"][1]
        ):
            continue
        writer.writerow(values)
    return target.getvalue().encode("utf-8")


def valid_input(item):
    url = urlsplit(item["url"])
    pinned_github = (
        url.scheme == "https"
        and url.netloc == "raw.githubusercontent.com"
        and re.fullmatch(r"/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/[a-f0-9]{40}/.+", url.path)
        and not url.query
        and not url.fragment
        and ".." not in url.path.split("/")
    )
    zenodo = item.get("zenodo")
    pinned_zenodo = False
    if isinstance(zenodo, dict):
        record = zenodo.get("record_id")
        filename = zenodo.get("filename")
        member = zenodo.get("archive_member")
        pinned_zenodo = (
            type(record) is int
            and record > 0
            and isinstance(filename, str)
            and bool(re.fullmatch(r"[^/\\\x00-\x1f]{1,240}", filename))
            and filename not in {".", ".."}
            and item["url"] == (
                f"https://zenodo.org/records/{record}/files/{quote(filename, safe='')}?download=1"
            )
            and bool(re.fullmatch(r"md5:[a-f0-9]{32}", zenodo.get("published_checksum", "")))
            and bool(SHA256.fullmatch(zenodo.get("metadata_sha256", "")))
            and bool(SHA256.fullmatch(zenodo.get("archive_sha256", item["sha256"])))
            and (
                member is None
                or (
                    isinstance(member, str)
                    and bool(member)
                    and not PurePosixPath(member).is_absolute()
                    and ".." not in PurePosixPath(member).parts
                    and "\\" not in member
                    and bool(zenodo.get("archive_sha256"))
                )
            )
        )
    if (
        not (pinned_zenodo if zenodo is not None else pinned_github or item["url"] == UCI_ADULT)
        or not SHA256.fullmatch(item["sha256"])
        or not 0 < item["bytes"] <= 8_000_000
        or not item["license"]
        or item["license"] in {"UNKNOWN", "UNVERIFIED"}
        or not item["license_url"].startswith("https://")
        or not item["attribution"]
        or not BASENAME.fullmatch(item["filename"])
    ):
        raise ValueError(
            "Expected a bounded checksum-pinned input and a separate data-rights review"
        )


def task_identity(recipe):
    task = f"task_zenodo_{recipe['id']}"
    if recipe.get("slug"):
        if not LABEL.fullmatch(recipe["slug"]):
            raise ValueError("Invalid subtask slug")
        task += "_" + recipe["slug"]
    return task


def deterministic_files(recipe, datasets):
    template = recipe["template"]
    filename = recipe.get("table", recipe["inputs"][0]["filename"])
    if not BASENAME.fullmatch(filename):
        raise ValueError("Invalid projected table filename")
    chunks = []
    for item in recipe["inputs"]:
        raw = datasets[item["filename"]]
        projection = item.get("projection")
        chunks.append(
            (apply_projection(raw, projection) if projection else raw).splitlines(keepends=True)
        )
    if any(not chunk or chunk[0] != chunks[0][0] for chunk in chunks):
        raise ValueError("Projected tables have incompatible headers")
    data = b"".join([chunks[0][0], *(line for chunk in chunks for line in chunk[1:])])
    spec = {key: recipe[key] for key in ("template", "group", "columns", "output")}
    if "metric" in recipe:
        spec["metric"] = recipe["metric"]
    spec["filename"] = filename
    program = Path(__file__).with_name("zenodo_factory_compute.py").read_text(encoding="utf-8")
    parameters = pformat(spec, width=65, sort_dicts=False)
    lines = "\n".join(f"        {line}" for line in parameters.splitlines())
    program += f'\n\nif __name__ == "__main__":\n    run(\n{lines}\n    )\n'
    oracle = deterministic_oracle(data, spec)
    groups = (
        f"Group by {', '.join(spec['group'])}."
        if spec["group"]
        else "Use one group with an empty key."
    )
    caveat = ""
    if template == "paired_error":
        caveat = (
            " Use the first column as observed and the second as predicted. Compute R² as 1 "
            "minus the error sum of squares divided by the observed total sum of squares "
            "around its mean."
        )
    elif template == "describe":
        # The five statistics describe exactly one column; be explicit so a
        # blinded solver cannot misread the output width or column intent.
        caveat = (
            f" These five statistics describe the single column {spec['columns'][0]}; "
            "emit exactly five values per group row in the stated order."
        )
    elif template == "quantile_profile":
        caveat = (
            " Use linear interpolation at zero-based rank (n - 1) p for each quantile. "
            "Use n - 1 in the denominator of the sample variance. "
            "The supplied table contains the available values for the selected variable."
        )
    metrics = METRICS[template]
    if template == "summary":
        metrics = {"std": "sample standard deviation", "count": "row count"}.get(
            spec["metric"], spec["metric"]
        )
    instruction = (
        f"{recipe['question']} Use benchmark/datasets/{filename}. {groups} "
        f"Use columns {', '.join(spec['columns'])}. Report {metrics} in that order."
        f"{caveat}\n\nWrite pred_results/{spec['output']} as a JSON array ordered "
        'lexicographically by the group key. Each row must contain "key" (an array of group '
        'labels) and "values" (an array of the requested finite numbers). Preserve precision.\n'
    )
    return instruction.encode(), program.encode(), oracle, {filename: data}


def read_reviewed_artifact(root, record):
    if not SHA256.fullmatch(record["sha256"]):
        raise ValueError("Reviewed artifact requires SHA-256")
    path = (root / record["path"]).resolve(strict=True)
    if root not in path.parents or not path.is_file() or path.stat().st_size > 65_536:
        raise ValueError("Reviewed artifact must be a bounded regular project file")
    import hashlib

    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("Reviewed artifact changed")
    return data


def selected_program(source, target):
    """Extract one reviewed function and its referenced imports and helpers."""
    tree = ast.parse(source)
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    todo = [target]
    selected, names = set(), set()
    while todo:
        name = todo.pop()
        if name in selected:
            continue
        selected.add(name)
        related = {node.id for node in ast.walk(functions[name]) if isinstance(node, ast.Name)}
        todo.extend(related & functions.keys())
        names.update(related)
    imports = [
        node
        for node in tree.body
        if isinstance(node, (ast.Import, ast.ImportFrom))
        and any((item.asname or item.name.split(".")[0]) in names for item in node.names)
    ]
    blocks = []
    if imports:
        blocks.append("\n".join(ast.get_source_segment(source, node) for node in imports))
    blocks.extend(
        ast.get_source_segment(source, node) for name, node in functions.items() if name in selected
    )
    return "\n\n\n".join(blocks) + "\n"


def synthesize(root, recipe, datasets):
    if recipe["template"] in METRICS:
        instruction, reference, oracle, data = deterministic_files(recipe, datasets)
    elif recipe["template"] == "reviewed_program":
        instruction = read_reviewed_artifact(root, recipe["instruction"])
        reference = read_reviewed_artifact(root, recipe["reference"])
        oracle = json.loads(read_reviewed_artifact(root, recipe["oracle"]))
        data = {
            item["filename"]: (
                apply_projection(datasets[item["filename"]], item["projection"])
                if "projection" in item
                else datasets[item["filename"]]
            )
            for item in recipe["inputs"]
        }
        if function := recipe.get("function"):
            if not LABEL.fullmatch(function):
                raise ValueError("Invalid reviewed function")
            reference = selected_program(reference.decode("utf-8"), function).encode()
            reference += (
                '\n\nif __name__ == "__main__":\n'
                "    import json\n"
                "    from pathlib import Path\n"
                f'    rows = {function}(Path("benchmark/datasets"))\n'
                f'    destination = Path("pred_results") / {recipe["output"]!r}\n'
                "    destination.parent.mkdir(exist_ok=True)\n"
                "    values = [dict(key=key, values=metrics) for key, metrics in rows]\n"
                '    destination.write_text(json.dumps(values, allow_nan=False) + "\\n", '
                'encoding="utf-8")\n'
            ).encode()
    else:
        raise ValueError("Unknown synthesis template")
    if not oracle or any(not row.get("values") for row in oracle):
        raise ValueError("Expected a nonempty independent numerical oracle")
    compile(reference, "gold_program.py", "exec")
    return instruction, reference, oracle, data
