import math

import pytest

from scientific_notebook_agents.evaluation.numeric import (
    NumericPolicy,
    compare_numeric,
    compare_tables,
)
from scientific_notebook_agents.evaluation.quality import verifier_metrics


@pytest.mark.parametrize(
    "pred,gold,passed",
    [
        (1.0 + 1e-9, 1.0, True),
        (1.1, 1.0, False),
        (0.0, 0.0, True),
        (1, 2, False),
        (4, 4, True),
        (4.0, 4, False),
        (True, 1, False),
        ([1.0, 2.0], [1.0, 2.0], True),
        ([1.0], [[1.0]], False),
        ([[1.0], [2.0, 3.0]], [[1.0], [2.0]], False),
        ("5", 5, False),
        (math.nan, math.nan, False),
        (math.inf, math.inf, False),
    ],
)
def test_numeric_policies(pred, gold, passed):
    assert compare_numeric(pred, gold).passed is passed


def test_nonfinite_policy():
    policy = NumericPolicy(equal_nan=True, allow_infinity=True)
    assert compare_numeric(math.nan, math.nan, policy).passed
    assert compare_numeric(math.inf, math.inf, policy).passed
    assert not compare_numeric(math.inf, -math.inf, policy).passed
    assert not compare_numeric(math.nan, 1.0, policy).passed


def test_empty_results_are_not_success():
    assert not compare_numeric([], []).passed
    assert not compare_tables([], [], keys=("id",), numeric_columns=("v",)).passed


def test_array_dtype_checked_before_conversion():
    class ArrayFixture:
        def __init__(self, dtype):
            self.dtype = dtype

        def tolist(self):
            return [1.0, 2.0]

    assert not compare_numeric(ArrayFixture("float32"), ArrayFixture("float64")).passed
    assert compare_numeric(ArrayFixture("float64"), ArrayFixture("float64")).passed


@pytest.mark.parametrize("kwargs", [{"atol": -1}, {"rtol": math.nan}, {"atol": math.inf}])
def test_bad_tolerance(kwargs):
    with pytest.raises(ValueError):
        NumericPolicy(**kwargs)


def test_tolerance_boundary_and_exact_integer():
    policy = NumericPolicy(atol=0.125, rtol=0)
    assert compare_numeric(1.125, 1.0, policy).passed
    assert not compare_numeric(1.126, 1.0, policy).passed
    assert not compare_numeric(2, 1, NumericPolicy(atol=100)).passed


def test_table_alignment_explicit_keys():
    gold = [{"id": "a", "value": 1.0}, {"id": "b", "value": 2.0}]
    assert compare_tables(
        list(reversed(gold)), gold, keys=("id",), numeric_columns=("value",)
    ).passed
    with pytest.raises(ValueError, match="duplicate"):
        compare_tables([gold[0], gold[0]], gold, keys=("id",), numeric_columns=("value",))
    assert not compare_tables(gold[:1], gold, keys=("id",), numeric_columns=("value",)).passed
    with pytest.raises(ValueError):
        compare_tables(gold, gold, keys=(), numeric_columns=("value",))


def test_quality_empty_and_errors():
    empty = verifier_metrics([], [])
    assert empty["agreement"] is None and empty["false_positive_rate"] is None
    metrics = verifier_metrics([True, True, False, False], [True, False, True, False])
    assert metrics["false_pass"] == 1 and metrics["false_fail"] == 1
    assert metrics["false_positive_rate"] == metrics["false_negative_rate"] == 0.5
    with pytest.raises(ValueError):
        verifier_metrics([True], [])
