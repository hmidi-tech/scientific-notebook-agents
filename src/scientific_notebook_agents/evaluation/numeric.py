"""Explicit shape/type/nonfinite policies for small numeric results."""

import math
from dataclasses import dataclass
from numbers import Integral, Real
from typing import Any


@dataclass(frozen=True)
class NumericPolicy:
    atol: float = 1e-8
    rtol: float = 1e-5
    equal_nan: bool = False
    allow_infinity: bool = False
    require_same_type: bool = True

    def __post_init__(self):
        if not all(math.isfinite(x) and x >= 0 for x in (self.atol, self.rtol)):
            raise ValueError("Tolerances must be finite and nonnegative")


@dataclass(frozen=True)
class Comparison:
    passed: bool
    reason: str
    checked: int


DEFAULT_POLICY = NumericPolicy()


def _shape(value: Any) -> tuple[int, ...]:
    if isinstance(value, (list, tuple)):
        shapes = [_shape(v) for v in value]
        if shapes and any(s != shapes[0] for s in shapes):
            raise ValueError("Ragged arrays are invalid")
        return (len(value), *(shapes[0] if shapes else ()))
    return ()


def compare_numeric(pred: Any, gold: Any, policy: NumericPolicy = DEFAULT_POLICY) -> Comparison:
    """Use abs(pred-gold) <= atol + rtol*abs(gold); integers remain exact.

    NumPy-like arrays are accepted via tolist(), with dtype checked before conversion.
    This is a value comparator, not an image evaluator or a statistical equivalence test.
    """
    pred_dtype, gold_dtype = getattr(pred, "dtype", None), getattr(gold, "dtype", None)
    if policy.require_same_type and str(pred_dtype) != str(gold_dtype):
        return Comparison(False, "dtype mismatch", 0)
    if hasattr(pred, "tolist"):
        pred = pred.tolist()
    if hasattr(gold, "tolist"):
        gold = gold.tolist()
    try:
        if _shape(pred) != _shape(gold):
            return Comparison(False, "shape mismatch", 0)
    except ValueError:
        return Comparison(False, "ragged array", 0)
    checked = 0

    def walk(p: Any, g: Any) -> str | None:
        nonlocal checked
        if isinstance(g, (list, tuple)):
            for p_item, g_item in zip(p, g, strict=True):
                reason = walk(p_item, g_item)
                if reason:
                    return reason
            return None
        checked += 1
        if isinstance(g, bool) or isinstance(p, bool):
            return None if type(p) is type(g) and p == g else "boolean mismatch"
        if not isinstance(g, Real) or not isinstance(p, Real):
            return "non-numeric field"
        if policy.require_same_type and isinstance(g, Integral) != isinstance(p, Integral):
            return "integer/float dtype mismatch"
        if isinstance(g, Integral):
            return None if p == g else "integer mismatch (exact field)"
        if math.isnan(g) or math.isnan(p):
            return None if policy.equal_nan and math.isnan(p) and math.isnan(g) else "NaN rejected"
        if math.isinf(g) or math.isinf(p):
            return None if policy.allow_infinity and p == g else "infinity rejected"
        if abs(p - g) > policy.atol + policy.rtol * abs(g):
            return "outside tolerance"
        return None

    reason = walk(pred, gold)
    if checked == 0:
        return Comparison(False, "no numeric observations", 0)
    return Comparison(reason is None, reason or "within declared policy", checked)


def compare_tables(
    pred: list[dict],
    gold: list[dict],
    *,
    keys: tuple[str, ...],
    numeric_columns: tuple[str, ...],
    policy: NumericPolicy = DEFAULT_POLICY,
) -> Comparison:
    """Align rows only on explicit unique keys; all other fields compare exactly."""
    if not keys or len(set(keys)) != len(keys) or set(keys) & set(numeric_columns):
        raise ValueError("Unique alignment keys, disjoint from numeric columns, are required")

    def index(rows):
        result = {}
        columns = set(rows[0]) if rows else set()
        if rows and not set((*keys, *numeric_columns)) <= columns:
            raise ValueError("Missing declared column")
        for row in rows:
            if set(row) != columns:
                raise ValueError("Inconsistent table columns")
            key = tuple(row[k] for k in keys)
            if any(k is None for k in key) or key in result:
                raise ValueError("Null or duplicate alignment key")
            result[key] = row
        return result, columns

    pi, pc = index(pred)
    gi, gc = index(gold)
    if not gold:
        return Comparison(False, "no table observations", 0)
    if pi.keys() != gi.keys() or pc != gc:
        return Comparison(False, "row keys or columns mismatch", 0)
    checked = 0
    for key, row in gi.items():
        for col in sorted(gc):
            p, g = pi[key][col], row[col]
            if col in numeric_columns:
                result = compare_numeric(p, g, policy)
                checked += result.checked
                if not result.passed:
                    return Comparison(False, f"column {col}: {result.reason}", checked)
            else:
                checked += 1
                if type(p) is not type(g) or p != g:
                    return Comparison(False, "exact field mismatch", checked)
    return Comparison(True, "aligned on explicit keys", checked)
