"""Generalized scientific input adapters for the Zenodo task factory (V2, P2).

The deterministic factory validates every task end to end against a *canonical
projected CSV*: a comma-delimited table with a named header whose columns are
exactly the ones the recipe's independent rational oracle
(``zenodo_factory_recipes.deterministic_oracle``) and the generated gold program
(``zenodo_factory_compute``) consume. Until now the only projection the factory
could produce was :func:`zenodo_factory_recipes.project_csv`, which requires a
clean, singly-named, comma-delimited CSV. That left six real scientific sources
blocked purely on *file format*, not on data rights or scientific content
(mission P2): duplicated condition headers, XLSX spreadsheets, a transposed
benchmark matrix, a numeric-indexed feature table, headerless whitespace
measurements and plain-text gene lists.

This module adds a thin, reusable *adapter layer* in front of that canonical
projection. Each adapter reads one real on-disk format and emits the *same*
canonical projected CSV bytes the rest of the factory already validates, so the
oracle, the gold program, the eight-control evaluator, the deduplicator and the
blinded solver are all reused unchanged. An adapter never guesses scientific
meaning: the projection spec states positions, sheet/range, orientation and the
exact output column names explicitly, and the transformation is recorded so the
derived artifact is reproducible and auditable (mission P2 provenance).

Design contract:

* The public entry point is :func:`adapt_to_csv(raw, projection)`. It returns
  canonical CSV *bytes* with a named header, ready for ``project_csv`` /
  ``deterministic_oracle`` to consume.
* ``projection["format"]`` selects the adapter. The default and the historical
  behaviour is ``"csv"`` -> delegate verbatim to ``project_csv`` so every
  existing recipe and committed batch keeps producing byte-identical tables.
* No adapter deserializes untrusted pickle. NumPy arrays are read with
  ``allow_pickle=False`` only (mission P2). XLSX is read with the already
  installed ``openpyxl`` in read-only/data-only mode; no macros are evaluated.
* Every adapter preserves the original bytes upstream (the caller keeps the
  source SHA-256); here we only record the deterministic transformation that
  produced the derived table.

No network, no Docker, no model inference. Pure in-memory byte transformation.
"""

from __future__ import annotations

import csv
import io
import json
import re

# ``project_csv`` is the canonical projector every adapter funnels back into or
# emulates. Importing it keeps the CSV path byte-identical to today's factory.
from scripts.zenodo_factory_recipes import project_csv

LABEL = re.compile(r"[A-Za-z_][A-Za-z0-9_.:+\- ]{0,63}")


def _check_names(names: list[str]) -> None:
    """Reject empty or implausible output column names.

    The adapter must never silently invent or blank a column name: every
    emitted column is named explicitly in the projection and validated here,
    so an ambiguous source column is a hard error, not a guess (mission P2:
    "Never silently rename ambiguous columns or guess their scientific
    meaning").
    """
    if not names:
        raise ValueError("Adapter projection must name at least one output column")
    for name in names:
        if not isinstance(name, str) or not LABEL.fullmatch(name):
            raise ValueError(f"Invalid output column name {name!r}")
    if len(set(names)) != len(names):
        raise ValueError(f"Output column names must be unique: {names}")


def _emit(header: list[str], rows: list[list[str]]) -> bytes:
    """Serialize a named header and string rows to canonical CSV bytes."""
    _check_names(header)
    target = io.StringIO(newline="")
    writer = csv.writer(target, lineterminator="\n")
    writer.writerow(header)
    width = len(header)
    for row in rows:
        if len(row) != width:
            raise ValueError(f"Row width {len(row)} does not match header width {width}")
        writer.writerow(row)
    return target.getvalue().encode("utf-8")


# --- duplicated-header / headerless / numeric-index CSV (positional) --------


def _adapt_positional(raw: bytes, projection: dict) -> bytes:
    """Select columns by integer position and assign explicit output names.

    Handles three real blocked cases with one mechanism, because all three are
    "the header is unusable, address the data by position":

    * duplicated condition headers (18914): several columns share a name, so a
      name-based lookup is ambiguous; positional selection is unambiguous.
    * headerless numerical tables (22624 ``.frc``): there is no header row at
      all; ``header_rows: 0`` and positions name every column.
    * numeric-indexed feature tables (19661): the first header cell is blank
      (a pandas ``index_col=0`` export); the index column is simply the
      position that is not selected, or selected and named.

    Projection keys:
      ``format``        "positional"
      ``delimiter``     field delimiter (default ",")
      ``header_rows``   number of leading rows to drop (default 1; 0 = headerless)
      ``skip_rows``     extra leading rows to drop before the header (default 0)
      ``columns``       ordered list of {"index": int, "name": str}
    """
    delimiter = projection.get("delimiter", ",")
    header_rows = projection.get("header_rows", 1)
    skip_rows = projection.get("skip_rows", 0)
    columns = projection["columns"]
    if not columns:
        raise ValueError("positional adapter requires a non-empty 'columns' list")
    indexes = [int(col["index"]) for col in columns]
    names = [col["name"] for col in columns]
    text = raw.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    all_rows = list(reader)
    body = all_rows[skip_rows + header_rows :]
    out_rows: list[list[str]] = []
    for raw_row in body:
        if not raw_row or all(cell.strip() == "" for cell in raw_row):
            continue
        if max(indexes) >= len(raw_row):
            continue
        values = [raw_row[i].strip() for i in indexes]
        if any(value == "" for value in values):
            continue
        out_rows.append(values)
    return _emit(names, out_rows)


# --- whitespace-delimited scientific files ----------------------------------


def _adapt_whitespace(raw: bytes, projection: dict) -> bytes:
    """Read a whitespace/variable-space-delimited table (e.g. ``.frc``, ``.dat``).

    Collapses runs of spaces/tabs, then reuses the positional selector so the
    same explicit index->name mapping applies. ``header_rows``/``skip_rows``
    behave as in :func:`_adapt_positional`.
    """
    header_rows = projection.get("header_rows", 0)
    skip_rows = projection.get("skip_rows", 0)
    columns = projection["columns"]
    indexes = [int(col["index"]) for col in columns]
    names = [col["name"] for col in columns]
    out_rows: list[list[str]] = []
    lines = raw.decode("utf-8-sig").splitlines()
    for line in lines[skip_rows + header_rows :]:
        fields = line.split()
        if not fields:
            continue
        if max(indexes) >= len(fields):
            continue
        values = [fields[i].strip() for i in indexes]
        if any(value == "" for value in values):
            continue
        out_rows.append(values)
    return _emit(names, out_rows)


# --- transposed table / matrix-shaped dataset -------------------------------


def _adapt_transpose(raw: bytes, projection: dict) -> bytes:
    """Transpose a matrix where variables are *rows* and observations are columns.

    The FastMLST concordance benchmark (11264) stores each attribute on its own
    row (``CPU``, ``Tool``, ``Specie``, ``n``, ``R1``, ``R2`` ...) with one
    column per benchmark run. Scientifically the tidy unit is one run, so the
    table must be transposed: each data column becomes a row, each selected
    source row becomes a named output column.

    Projection keys:
      ``format``        "transpose"
      ``delimiter``     field delimiter (default ",")
      ``label_column``  index of the column holding the row labels (default 0)
      ``rows``          ordered list of {"label": str, "name": str} selecting
                        which source rows (by their label) become output columns
    """
    delimiter = projection.get("delimiter", ",")
    label_column = projection.get("label_column", 0)
    selectors = projection["rows"]
    names = [sel["name"] for sel in selectors]
    wanted = [sel["label"] for sel in selectors]
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=delimiter)
    by_label: dict[str, list[str]] = {}
    order: list[str] = []
    for raw_row in reader:
        if len(raw_row) <= label_column:
            continue
        label = raw_row[label_column].strip()
        if label == "":
            continue
        if label in by_label:
            raise ValueError(f"Transpose adapter needs unique row labels; {label!r} repeats")
        by_label[label] = [cell.strip() for cell in raw_row[label_column + 1 :]]
        order.append(label)
    missing = [label for label in wanted if label not in by_label]
    if missing:
        raise ValueError(f"Transpose adapter: source rows not found: {missing}")
    width = len(by_label[wanted[0]])
    if any(len(by_label[label]) != width for label in wanted):
        raise ValueError("Transpose adapter: selected rows have inconsistent lengths")
    out_rows: list[list[str]] = []
    for position in range(width):
        values = [by_label[label][position] for label in wanted]
        if any(value == "" for value in values):
            continue
        out_rows.append(values)
    return _emit(names, out_rows)


# --- XLSX spreadsheets (sheet + explicit cell range) ------------------------


def _adapt_xlsx(raw: bytes, projection: dict) -> bytes:
    """Read one sheet (and optional cell range) of an XLSX into canonical CSV.

    Uses the already-installed ``openpyxl`` in read-only, data-only mode (cached
    cell values, no formula evaluation, no macros). The projection names the
    sheet, an optional explicit range, how many header rows to drop, and the
    output column names by position so an ambiguous spreadsheet header is never
    silently reused.

    Projection keys:
      ``format``        "xlsx"
      ``sheet``         sheet name (default: the active sheet)
      ``cell_range``    optional "A1:D20" explicit range
      ``header_rows``   leading rows in the selected range to drop (default 1)
      ``columns``       ordered list of {"index": int, "name": str} (index is
                        relative to the selected range, 0-based)
    """
    import openpyxl  # already a transitive dependency via pandas' optional stack

    columns = projection["columns"]
    indexes = [int(col["index"]) for col in columns]
    names = [col["name"] for col in columns]
    header_rows = projection.get("header_rows", 1)
    workbook = openpyxl.load_workbook(
        io.BytesIO(raw), read_only=True, data_only=True, keep_vba=False
    )
    try:
        sheet_name = projection.get("sheet")
        worksheet = workbook[sheet_name] if sheet_name else workbook.active
        cell_range = projection.get("cell_range")
        iterator = worksheet[cell_range] if cell_range else worksheet.iter_rows()
        grid = [
            [("" if cell.value is None else str(cell.value)).strip() for cell in row]
            for row in iterator
        ]
    finally:
        workbook.close()
    body = grid[header_rows:]
    out_rows: list[list[str]] = []
    for row in body:
        if not row or all(cell == "" for cell in row):
            continue
        if max(indexes) >= len(row):
            continue
        values = [row[i] for i in indexes]
        if any(value == "" for value in values):
            continue
        out_rows.append(values)
    return _emit(names, out_rows)


# --- JSON / JSONL records ---------------------------------------------------


def _adapt_json(raw: bytes, projection: dict) -> bytes:
    """Flatten a JSON array of objects (or JSONL) into canonical CSV.

    Projection keys:
      ``format``        "json" (a single JSON array of objects) or "jsonl"
      ``record_path``   optional dotted path to the array inside a JSON object
      ``columns``       ordered list of {"key": str, "name": str}
    """
    columns = projection["columns"]
    keys = [col["key"] for col in columns]
    names = [col["name"] for col in columns]
    fmt = projection.get("format")
    text = raw.decode("utf-8-sig")
    if fmt == "jsonl":
        records = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        document = json.loads(text)
        for step in (projection.get("record_path") or "").split("."):
            if step:
                document = document[step]
        records = document
    if not isinstance(records, list):
        raise ValueError("JSON adapter expects an array of records")
    out_rows: list[list[str]] = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("JSON adapter expects objects; got a scalar/array element")
        if any(key not in record for key in keys):
            continue
        values = [record[key] for key in keys]
        if any(value is None or value == "" for value in values):
            continue
        out_rows.append([str(value) for value in values])
    return _emit(names, out_rows)


# --- plain-text feature / gene lists ----------------------------------------


def _adapt_lines(raw: bytes, projection: dict) -> bytes:
    """Turn a one-token-per-line list (e.g. a gene list) into a one-column CSV.

    The LUTI gene list (8325) is a newline-separated list of systematic yeast
    gene names with a single header token. Set-based biological computations
    (overlap, membership) consume exactly such a single-column table.

    Projection keys:
      ``format``        "lines"
      ``name``          output column name (required)
      ``header_rows``   leading lines to drop (default 0; 1 if the file has a
                        header token such as ``parent``)
      ``strip``         optional characters to strip from each token
    """
    name = projection["name"]
    header_rows = projection.get("header_rows", 0)
    strip = projection.get("strip")
    out_rows: list[list[str]] = []
    seen: set[str] = set()
    lines = raw.decode("utf-8-sig").splitlines()
    for line in lines[header_rows:]:
        token = line.strip()
        if strip is not None:
            token = token.strip(strip)
        if token == "":
            continue
        if projection.get("unique", False):
            if token in seen:
                continue
            seen.add(token)
        out_rows.append([token])
    return _emit([name], out_rows)


# --- NumPy arrays (allow_pickle=False only) ---------------------------------


def _adapt_numpy(raw: bytes, projection: dict) -> bytes:
    """Read a ``.npy`` numeric array with ``allow_pickle=False`` into CSV.

    Mission P2 forbids deserializing untrusted pickle; ``allow_pickle=False``
    makes object/pickled arrays fail closed. The array must be 2-D; each
    selected column index becomes a named output column.

    Projection keys:
      ``format``        "numpy"
      ``columns``       ordered list of {"index": int, "name": str}
    """
    import numpy as np

    columns = projection["columns"]
    indexes = [int(col["index"]) for col in columns]
    names = [col["name"] for col in columns]
    array = np.load(io.BytesIO(raw), allow_pickle=False)
    if array.ndim != 2:
        raise ValueError(f"NumPy adapter expects a 2-D array; got {array.ndim}-D")
    if max(indexes) >= array.shape[1]:
        raise ValueError("NumPy adapter column index out of range")
    out_rows: list[list[str]] = []
    for row in array:
        values = [row[i] for i in indexes]
        out_rows.append([repr(float(value)) for value in values])
    return _emit(names, out_rows)


_ADAPTERS = {
    "csv": None,  # sentinel: delegate to project_csv verbatim
    "positional": _adapt_positional,
    "whitespace": _adapt_whitespace,
    "transpose": _adapt_transpose,
    "xlsx": _adapt_xlsx,
    "json": _adapt_json,
    "jsonl": _adapt_json,
    "lines": _adapt_lines,
    "numpy": _adapt_numpy,
}


def supported_formats() -> list[str]:
    return sorted(_ADAPTERS)


def adapt_to_csv(raw: bytes, projection: dict) -> bytes:
    """Produce canonical projected CSV bytes from any supported source format.

    ``projection["format"]`` selects the adapter; its absence or ``"csv"``
    preserves the exact historical behaviour by delegating to
    :func:`zenodo_factory_recipes.project_csv`, so every committed recipe and
    batch is byte-for-byte unchanged. All other formats funnel through an
    explicit, position/label-addressed adapter that names every output column.
    """
    fmt = (projection or {}).get("format", "csv")
    if fmt not in _ADAPTERS:
        raise ValueError(
            f"Unsupported input format {fmt!r}; supported: {supported_formats()}"
        )
    if fmt == "csv":
        return project_csv(raw, projection)
    return _ADAPTERS[fmt](raw, projection)
