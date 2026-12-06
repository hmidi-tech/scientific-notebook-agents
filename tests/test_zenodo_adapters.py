"""Regression tests for the generalized scientific input adapters (mission P2/P16).

Each adapter must emit the *canonical projected CSV* the deterministic oracle
and gold program already consume, so the oracle round-trip is part of the
contract tested here, not only the byte shape. Fixtures are synthetic and
mirror the structure of the six real blocked sources (duplicated headers,
XLSX, transposed matrix, numeric-indexed, headerless whitespace, gene list).
"""

import io

import pytest

from scripts import zenodo_factory_adapters as adapters
from scripts import zenodo_factory_recipes as recipes


def test_csv_format_is_byte_identical_to_project_csv():
    """The default/``csv`` path must stay byte-for-byte the legacy projector."""
    data = b"a,b\n1,2\n3,4\n"
    spec = {"mapping": {"a": "a", "b": "b"}, "header": True}
    assert adapters.adapt_to_csv(data, spec) == recipes.project_csv(data, spec)
    # No ``format`` key behaves identically.
    assert adapters.adapt_to_csv(data, spec) == adapters.adapt_to_csv(
        data, {**spec, "format": "csv"}
    )


def test_unknown_format_fails_closed():
    with pytest.raises(ValueError, match="Unsupported input format"):
        adapters.adapt_to_csv(b"x\n", {"format": "pickle"})


def test_positional_handles_duplicated_headers_by_index():
    # Two columns both named "v"; a name lookup is ambiguous, position is not.
    data = b"t,v,v\n0,10,100\n1,20,200\n"
    out = adapters.adapt_to_csv(
        data,
        {
            "format": "positional",
            "header_rows": 1,
            "columns": [{"index": 0, "name": "t"}, {"index": 2, "name": "v_rep2"}],
        },
    )
    assert out == b"t,v_rep2\n0,100\n1,200\n"


def test_positional_numeric_index_column_is_addressable():
    # pandas index_col=0 export: blank leading header cell, data index 0..n.
    data = b",score,deg\n0,-1.5,3\n1,2.0,4\n"
    out = adapters.adapt_to_csv(
        data,
        {
            "format": "positional",
            "header_rows": 1,
            "columns": [{"index": 1, "name": "score"}, {"index": 2, "name": "deg"}],
        },
    )
    oracle = recipes.deterministic_oracle(
        out, {"template": "correlation", "group": [], "columns": ["score", "deg"]}
    )
    assert oracle[0]["key"] == []
    assert len(oracle[0]["values"]) == 1


def test_positional_drops_rows_with_missing_selected_cells():
    data = b"a,b\n1,2\n,3\n4,5\n"
    out = adapters.adapt_to_csv(
        data,
        {
            "format": "positional",
            "header_rows": 1,
            "columns": [{"index": 0, "name": "a"}, {"index": 1, "name": "b"}],
        },
    )
    assert out == b"a,b\n1,2\n4,5\n"


def test_whitespace_headerless_force_table():
    # Headerless, variable whitespace, like a .frc force export.
    data = b"0.0   1.2    3.4\n0.1   1.3    3.5\n"
    out = adapters.adapt_to_csv(
        data,
        {
            "format": "whitespace",
            "header_rows": 0,
            "columns": [{"index": 0, "name": "t"}, {"index": 2, "name": "fz"}],
        },
    )
    assert out == b"t,fz\n0.0,3.4\n0.1,3.5\n"


def test_transpose_turns_attribute_rows_into_columns():
    # Variables on rows, observations on columns (FastMLST concordance layout).
    data = b"Tool,A,B,C\nR1,10,20,30\nR2,11,21,31\n"
    out = adapters.adapt_to_csv(
        data,
        {
            "format": "transpose",
            "label_column": 0,
            "rows": [{"label": "R1", "name": "R1"}, {"label": "R2", "name": "R2"}],
        },
    )
    assert out == b"R1,R2\n10,11\n20,21\n30,31\n"


def test_transpose_rejects_missing_or_duplicate_labels():
    data = b"Tool,A,B\nR1,1,2\nR1,3,4\n"
    with pytest.raises(ValueError, match="unique row labels"):
        adapters.adapt_to_csv(
            data,
            {"format": "transpose", "rows": [{"label": "R1", "name": "r1"}]},
        )
    data2 = b"Tool,A,B\nR1,1,2\n"
    with pytest.raises(ValueError, match="rows not found"):
        adapters.adapt_to_csv(
            data2,
            {"format": "transpose", "rows": [{"label": "R9", "name": "r9"}]},
        )


def test_xlsx_sheet_and_positional_columns():
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Data"
    sheet.append(["strain", "count"])
    sheet.append(["WT", 100])
    sheet.append(["MUT", 200])
    buffer = io.BytesIO()
    workbook.save(buffer)
    out = adapters.adapt_to_csv(
        buffer.getvalue(),
        {
            "format": "xlsx",
            "sheet": "Data",
            "header_rows": 1,
            "columns": [{"index": 0, "name": "strain"}, {"index": 1, "name": "count"}],
        },
    )
    assert out == b"strain,count\nWT,100\nMUT,200\n"


def test_json_array_of_objects():
    data = b'[{"g":"a","x":1},{"g":"b","x":2},{"g":"a"}]'
    out = adapters.adapt_to_csv(
        data,
        {
            "format": "json",
            "columns": [{"key": "g", "name": "g"}, {"key": "x", "name": "x"}],
        },
    )
    # The third record misses "x" and is dropped.
    assert out == b"g,x\na,1\nb,2\n"


def test_jsonl_records():
    data = b'{"a":1,"b":2}\n{"a":3,"b":4}\n'
    out = adapters.adapt_to_csv(
        data,
        {"format": "jsonl", "columns": [{"key": "a", "name": "a"}, {"key": "b", "name": "b"}]},
    )
    assert out == b"a,b\n1,2\n3,4\n"


def test_lines_gene_list_with_header_token():
    data = b"parent\nYBL085W\nYBR112C\n\nYBR114W\n"
    out = adapters.adapt_to_csv(
        data, {"format": "lines", "name": "gene", "header_rows": 1}
    )
    assert out == b"gene\nYBL085W\nYBR112C\nYBR114W\n"


def test_lines_unique_deduplicates_preserving_order():
    data = b"g1\ng2\ng1\n"
    out = adapters.adapt_to_csv(
        data, {"format": "lines", "name": "gene", "header_rows": 0, "unique": True}
    )
    assert out == b"gene\ng1\ng2\n"


def test_numpy_requires_allow_pickle_false_and_2d():
    np = pytest.importorskip("numpy")
    array = np.array([[1.0, 2.0], [3.0, 4.0]])
    buffer = io.BytesIO()
    np.save(buffer, array, allow_pickle=False)
    out = adapters.adapt_to_csv(
        buffer.getvalue(),
        {"format": "numpy", "columns": [{"index": 0, "name": "x"}, {"index": 1, "name": "y"}]},
    )
    header, *rows = out.decode().splitlines()
    assert header == "x,y"
    assert len(rows) == 2

    # A 1-D array must fail closed.
    buffer1d = io.BytesIO()
    np.save(buffer1d, np.array([1.0, 2.0, 3.0]), allow_pickle=False)
    with pytest.raises(ValueError, match="2-D array"):
        adapters.adapt_to_csv(
            buffer1d.getvalue(), {"format": "numpy", "columns": [{"index": 0, "name": "x"}]}
        )


def test_adapter_rejects_blank_and_duplicate_output_names():
    data = b"a,b\n1,2\n"
    with pytest.raises(ValueError, match="Invalid output column name"):
        adapters.adapt_to_csv(
            data,
            {"format": "positional", "columns": [{"index": 0, "name": ""}]},
        )
    with pytest.raises(ValueError, match="unique"):
        adapters.adapt_to_csv(
            data,
            {
                "format": "positional",
                "columns": [{"index": 0, "name": "c"}, {"index": 1, "name": "c"}],
            },
        )
