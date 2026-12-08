import json

from scripts import zenodo_workflow as workflow


def notebook(*cells):
    return json.dumps(
        {
            "nbformat": 4,
            "cells": [{"cell_type": "code", "source": cell} for cell in cells],
        }
    ).encode()


def test_SYNTHETIC_table_closure_uses_exact_cells_and_both_assets():
    book = notebook(
        "import pandas as pd\nimport numpy as np",
        "a = pd.read_csv('SYNTHETIC_a.csv')\nb = pd.read_csv('SYNTHETIC_b.csv')",
        "left = ['a', np.round(a.score.values[0], 3)]",
        "right = ['b', np.round(b.score.values[0], 3)]",
        "pd.DataFrame(np.array([left, right], dtype='object'), columns=['Model', 'Score'])",
    )
    [plan] = workflow.discover(book)
    assert plan["category"] == "Reproduction"
    assert plan["cells"] == [0, 1, 2, 3, 4]
    assert workflow.assets(plan) == {"SYNTHETIC_a.csv", "SYNTHETIC_b.csv"}


def test_SYNTHETIC_unknown_mutation_breaks_closure():
    book = notebook(
        "import pandas as pd\nimport numpy as np",
        "a = pd.read_csv('SYNTHETIC_a.csv')",
        "unknown(a)",
        "pd.DataFrame(np.array([['a', a.score.values[0]]], dtype='object'), "
        "columns=['Model', 'Score'])",
    )
    assert workflow.discover(book) == []


def test_SYNTHETIC_advice_may_mask_only_display_magic():
    import pytest

    book = notebook(
        "import pandas as pd\nimport numpy as np\n%matplotlib inline",
        "a = pd.read_csv('SYNTHETIC_a.csv')\nb = pd.read_csv('SYNTHETIC_b.csv')",
        "pd.DataFrame(np.array([['a', a.score.values[0]], ['b', b.score.values[0]]], "
        "dtype='object'), columns=['Model', 'Score'])",
    )
    assert workflow.discover(book) == []
    candidate = workflow.apply_advice(
        book, {"anchor": [2, 1], "cells": [0, 1, 2], "mask": [[0, 3]]}
    )
    assert workflow.assets(candidate) == {"SYNTHETIC_a.csv", "SYNTHETIC_b.csv"}
    with pytest.raises(ValueError, match="change original"):
        workflow.apply_advice(book, {"anchor": [2, 1], "cells": [0, 1, 2], "mask": [[1, 1]]})


def test_SYNTHETIC_reshape_and_join_replay_agrees_with_pandas(tmp_path):
    from scripts import zenodo_tabular_join as joined

    book = notebook(
        "import os\nimport pandas as pd\n%matplotlib inline",
        "left = pd.read_csv(os.path.join('data', 'SYNTHETIC_weather.csv'))\n"
        "left = left.drop(['ignored'], axis=1)\nprint(left.shape)",
        "right = pd.read_csv('SYNTHETIC_signal.csv').dropna(subset=['signal'])",
        "long = pd.wide_to_long(left, stubnames=['temp'], i=['site'], j='year', "
        "sep='_').reset_index().dropna()",
        "result = long.merge(right, on=['site', 'year'])",
    )
    [plan] = workflow.discover(book, allow_display=True)
    assert plan["cells"] == [0, 1, 2, 3, 4]
    assert workflow.assets(plan) == {"data/SYNTHETIC_weather.csv", "SYNTHETIC_signal.csv"}
    original = {
        "SYNTHETIC_weather.csv": b"site,temp_2020,temp_2021,ignored\na,1,,x\nb,2,3,y\n",
        "SYNTHETIC_signal.csv": b"site,year,signal\na,2020,4\na,2021,5\nb,2020,NA\nb,2021,6\n",
    }
    for name, raw in original.items():
        (tmp_path / name).write_bytes(raw)
    ir = workflow.remap(
        plan["ir"], {path: {"filename": path.split("/")[-1]} for path in workflow.assets(plan)}
    )
    tables = {name: workflow.read_table(tmp_path, name) for name in original}
    expected = [(["a", "2020"], [1.0, 4.0]), (["b", "2021"], [3.0, 6.0])]
    assert joined.reference_rows(ir, tables) == expected
    assert joined.oracle_rows(ir, original) == expected


def test_SYNTHETIC_join_does_not_mix_distinct_years():
    book = notebook(
        "import pandas as pd",
        "left = pd.read_csv('SYNTHETIC_weather.csv')\n"
        "right = pd.read_csv('SYNTHETIC_signal.csv').dropna(subset=['signal'])",
        "long = pd.wide_to_long(left, stubnames=['temp'], i=['site'], j='year', "
        "sep='_').reset_index().dropna()",
        "result = long.merge(right, on=['site'])",
    )
    assert workflow.discover(book) == []


def test_SYNTHETIC_grouped_tsv_count_preserves_string_ids_and_missing_values(tmp_path):
    book = notebook(
        "import pandas as pd",
        "df = pd.read_csv('SYNTHETIC_structures.tsv', delimiter='\\t')",
        "df.groupby(['Method']).count()['record']",
    )
    [plan] = workflow.discover(book)
    original = {
        "SYNTHETIC_structures.tsv": b"Method\trecord\nX-ray\t01a\nX-ray\tNA\nEM\t03c\n\t04d\n",
    }
    for name, raw in original.items():
        (tmp_path / name).write_bytes(raw)
    tables = {name: workflow.read_table(tmp_path, name, "\t") for name in original}
    expected = [(["EM"], [1.0]), (["X-ray"], [1.0])]
    assert workflow.output_rows(plan["ir"], tables) == expected
    assert workflow.pandas_rows(plan["ir"], original) == expected
