"""Offline SYNTHETIC tests for conversion v2 helpers (no model, no container)."""

from types import SimpleNamespace

import pytest

from scripts import zenodo_conversion_v2 as v2


def notebook(*sources):
    return SimpleNamespace(cells=[SimpleNamespace(cell_type="code", source=s) for s in sources])


def test_dependency_chain_keeps_computation_and_drops_plots():
    doc = notebook(
        "import pandas as pd",
        "df = pd.read_csv('data/flux.csv')",
        "unrelated = 3",
        "m = df.groupby('site')['flux'].mean()",
        "plt.plot(m)\nplt.title('x')",
    )
    contexts = v2.anchors_and_contexts(doc, ["data/flux.csv"])
    assert [anchor for anchor, _ in contexts] == [3]
    assert 2 not in contexts[0][1] and {0, 1, 3} <= set(contexts[0][1])
    assert v2.strip_plots("y = x.sum()\nplt.plot(y)\nax.set_title('t')") == "y = x.sum()"


def test_schema_types_ranges_and_samples():
    data = b"site,flux,n\nA,1.5,3\nB,2.5,4\nC,,5\n"
    out = v2.schema(data, "flux.csv")
    cols = {c["name"]: c for c in out["columns"]}
    assert cols["flux"]["type"] == "float" and cols["flux"]["missing"] == 1
    assert cols["n"]["type"] == "int" and cols["n"]["max"] == 5
    assert cols["site"]["type"] == "str" and out["rows"] == 3


def test_schema_whitespace_delimited():
    out = v2.schema(b"t  a  b\n0.0  1.0  2.0\n0.1  1.5  2.5\n", "x.txt")
    assert out["delimiter"] == "whitespace" and len(out["columns"]) == 3


def test_parse_gold_separates_metadata_and_program():
    text = '```json\n{"verdict": "TASK", "slug": "a_b"}\n```\n```python\nprint(1)\n```'
    spec = v2.parse_gold(text)
    assert spec["slug"] == "a_b" and spec["gold_program"].strip() == "print(1)"
    with pytest.raises(ValueError):
        v2.program_from("no code")


def test_agreement_tolerance_and_keys():
    a = [{"key": ["x"], "values": [1.0, 2.0]}]
    assert v2.agree(a, [{"key": ["x"], "values": [1.0 + 1e-9, 2.0]}])
    assert not v2.agree(a, [{"key": ["x"], "values": [1.01, 2.0]}])
    assert not v2.agree(a, [{"key": ["y"], "values": [1.0, 2.0]}])


def test_scientific_runtime_swaps_image_and_limits():
    argv = v2.sci_docker_command("/tmp/task", "out.json")
    assert v2.RUNTIME["docker_image_id"] in argv and "--network=none" in argv
    assert "--memory=1g" in argv and "--read-only" in argv
