"""Diversity and redundancy measures for a corpus of scientific coding tasks.

The functions here are pure and depend only on the standard library, so the
aggregate statistics reported in the paper can be recomputed and tested without
private task material.

Units are deliberately kept separate. A task, a byte-distinct reference program,
a normalized program structure, a method signature, an input dataset and a
source notebook are different things; none of them is proof of a distinct
scientific method.
"""

from __future__ import annotations

import ast
import builtins
import hashlib
import json
import math
import operator
import random
import re
from collections import Counter
from collections.abc import Hashable, Iterable, Mapping, Sequence

__all__ = [
    "GROUPBY_EXTRA_KEYS",
    "concentration",
    "expected_richness",
    "hill_numbers",
    "method_signature",
    "normalized_program_hash",
    "normalized_text_hash",
    "rarefaction",
    "richness_variance",
    "shingles",
    "jaccard",
]

# Keys of a group-by ``computation.json`` that change the operation, not the data.
GROUPBY_EXTRA_KEYS = ("correlation", "ecdf", "regression", "top", "missing_groups")


def normalized_text_hash(text: str) -> str:
    """SHA-256 of text after case folding and whitespace collapsing."""
    canonical = " ".join(text.casefold().split())
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class _Canonicalizer(ast.NodeTransformer):
    """Rename identifiers by first appearance and optionally abstract constants.

    Attribute names (``np.mean``, ``row.get``) and imported module names are kept,
    because they identify the library operation being called.
    """

    def __init__(self, abstract_constants: bool) -> None:
        self.abstract_constants = abstract_constants
        self.names: dict[str, str] = {}
        self.imported: set[str] = set()

    def _name(self, name: str) -> str:
        if name in self.imported or name in _BUILTINS:
            return name
        return self.names.setdefault(name, f"v{len(self.names)}")

    def visit_Import(self, node: ast.Import) -> ast.AST:
        for alias in node.names:
            self.imported.add((alias.asname or alias.name).split(".")[0])
        return node

    def visit_ImportFrom(self, node: ast.ImportFrom) -> ast.AST:
        for alias in node.names:
            self.imported.add(alias.asname or alias.name)
        return node

    def visit_Name(self, node: ast.Name) -> ast.AST:
        node.id = self._name(node.id)
        return node

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = self._name(node.arg)
        node.annotation = None
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        node.name = self._name(node.name)
        node.returns = None
        _strip_docstring(node)
        self.generic_visit(node)
        return node

    visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST:
        node.name = self._name(node.name)
        _strip_docstring(node)
        self.generic_visit(node)
        return node

    def visit_AnnAssign(self, node: ast.AnnAssign) -> ast.AST:
        """Drop the annotation: ``x: int = 1`` becomes ``x = 1``."""
        self.generic_visit(node)
        if node.value is None:
            return ast.copy_location(ast.Pass(), node)
        return ast.copy_location(ast.Assign(targets=[node.target], value=node.value), node)

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        if not self.abstract_constants:
            return node
        if isinstance(node.value, str):
            return ast.copy_location(ast.Constant(value="S"), node)
        if isinstance(node.value, (int, float, complex)) and not isinstance(node.value, bool):
            return ast.copy_location(ast.Constant(value=0), node)
        return node


_BUILTINS = frozenset(dir(builtins))


def _strip_docstring(node: ast.AST) -> None:
    body = getattr(node, "body", None)
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        node.body = body[1:] or [ast.Pass()]


def normalized_program_hash(source: str, *, abstract_constants: bool = False) -> str:
    """Hash of a Python program's canonical AST.

    Level 1 (``abstract_constants=False``) removes comments, docstrings, type
    annotations and identifier spelling. Level 2 also replaces every string and
    numeric literal, so programs that differ only in column names, thresholds or
    file names collapse to one *skeleton*. A skeleton shared by two tasks is a
    reason to review them together, not proof that they ask the same question.
    """
    tree = ast.parse(source)
    _strip_docstring(tree)
    tree = _Canonicalizer(abstract_constants).visit(tree)
    dumped = ast.dump(tree, annotate_fields=False, include_attributes=False)
    return hashlib.sha256(dumped.encode("utf-8")).hexdigest()


def method_signature(
    computation: Mapping | None, family: str, task_id: str, *, fine: bool = False
) -> str:
    """One uniform operation label per task, derived from ``computation.json``.

    * Named methods use their declared ``method`` (or ``family``/``kind``).
    * Group-by aggregations are one operator, labelled by its extra operations
      (correlation, ECDF, regression, ...). Standard reductions such as mean or
      count are parameters of that operator; with ``fine=True`` the set of
      statistics is added to the label (a generous, parameter-level count).
      Columns and grouping keys are always ignored.
    * A task without a computation record gets a unique label (counted, never
      merged).

    The label is an upper bound on distinct methods: differently named methods
    can still be mathematically related.
    """
    if not computation:
        return f"unlabelled:{task_id}"
    for key in ("method", "family", "kind"):
        if key in computation and isinstance(computation[key], str):
            return f"{key}:{computation[key]}"
    if "statistics" in computation:
        extras = [f"@{k}" for k in GROUPBY_EXTRA_KEYS if computation.get(k)]
        if not fine:
            return "groupby" + "".join(extras)
        declared = computation.get("statistics") or {}
        # Either {column: [statistics]} (union tasks) or a flat list (quickstart).
        groups = declared.values() if isinstance(declared, Mapping) else [declared]
        stats = set()
        for values in groups:
            stats.update(values if isinstance(values, list) else [values])
        return "groupby:" + "+".join(sorted(map(str, stats)) + extras)
    return f"{family.lower()}:" + json.dumps(sorted(computation), separators=(",", ":"))


def hill_numbers(counts: Iterable[int]) -> dict[str, float]:
    """Richness, Shannon (exp entropy) and Simpson (1/HHI) effective numbers."""
    values = [c for c in counts if c > 0]
    total = sum(values)
    if total == 0:
        return {"richness": 0, "shannon_effective": 0.0, "simpson_effective": 0.0}
    shares = [c / total for c in values]
    entropy = -sum(p * math.log(p) for p in shares)
    hhi = sum(p * p for p in shares)
    return {
        "richness": len(values),
        "shannon_effective": math.exp(entropy),
        "simpson_effective": 1.0 / hhi,
    }


def concentration(labels: Sequence[Hashable], top: int = 5) -> dict[str, float]:
    """Concentration summary of a labelled collection."""
    counts = Counter(labels)
    total = sum(counts.values())
    shares = [c / total for _, c in counts.most_common()] if total else []
    return {
        "n": total,
        **hill_numbers(counts.values()),
        "hhi": sum(p * p for p in shares),
        f"top{top}_share": sum(shares[:top]),
        "largest_share": shares[0] if shares else 0.0,
    }


def rarefaction(
    labels: Sequence[Hashable],
    sizes: Iterable[int],
    *,
    replicates: int = 1000,
    seed: int = 42,
    alpha: float = 0.05,
) -> list[dict[str, float]]:
    """Distinct labels in random subsamples of fixed size, without replacement.

    Returns, for each size ``k <= len(labels)``, the mean number of distinct
    labels and the empirical ``alpha/2`` and ``1-alpha/2`` quantiles over
    ``replicates`` subsamples. This compares pools at an *equal task budget*.
    The band describes subsampling variability within this collection only; it
    is not a confidence interval for an unobserved population.
    """
    rng = random.Random(seed)
    pool = list(labels)
    out = []
    for k in sizes:
        if k > len(pool) or k <= 0:
            continue
        draws = sorted(len(set(rng.sample(pool, k))) for _ in range(replicates))
        lo = draws[int(math.floor((alpha / 2) * (replicates - 1)))]
        hi = draws[int(math.ceil((1 - alpha / 2) * (replicates - 1)))]
        out.append({"k": k, "mean": sum(draws) / replicates, "lo": lo, "hi": hi})
    return out


def _log_comb(n: int, k: int) -> float:
    """``log C(n, k)`` for ``0 <= k <= n`` via log-gamma (no overflow)."""
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def _absent_probability(total: int, size: int, k: int) -> float:
    """Probability that a family of ``size`` items is absent from a k-subsample.

    Equals ``C(total - size, k) / C(total, k)``; zero when ``total - size < k``.
    """
    if total - size < k:
        return 0.0
    return math.exp(_log_comb(total - size, k) - _log_comb(total, k))


def _validated_counts(counts: Iterable[int], k: int) -> tuple[list[int], int]:
    # operator.index rejects floats such as 2.5 instead of truncating them.
    k = operator.index(k)
    values = [operator.index(c) for c in counts]
    if any(c < 0 for c in values):
        raise ValueError("family sizes must be non-negative")
    values = [c for c in values if c > 0]
    total = sum(values)
    if not 0 <= k <= total:
        raise ValueError(f"subsample size k={k} outside [0, {total}]")
    return values, total


def expected_richness(counts: Iterable[int], k: int) -> float:
    """Expected number of distinct families in a uniform k-subsample.

    Hurlbert's (1971) rarefaction expectation for sampling *without*
    replacement from a fixed collection of ``N = sum(counts)`` items::

        E[D_k] = sum_f [1 - C(N - n_f, k) / C(N, k)]

    Binomial ratios are computed in log space and ``1 - p`` with ``expm1``
    for accuracy. ``k = 0`` gives 0 and ``k = N`` gives the richness.
    """
    values, total = _validated_counts(counts, k)
    k = operator.index(k)
    if k == 0:
        return 0.0
    log_all = _log_comb(total, k)
    result = 0.0
    for size in values:
        if total - size < k:
            result += 1.0
        else:
            result += -math.expm1(_log_comb(total - size, k) - log_all)
    return result


def richness_variance(counts: Iterable[int], k: int) -> float:
    """Variance of the number of distinct families in a uniform k-subsample.

    Heck, van Belle and Simberloff (1975), written with absence probabilities
    ``q_i = P(family i absent)`` and ``q_ij = P(families i and j both absent)``::

        Var = sum_i q_i (1 - q_i) + 2 sum_{i<j} (q_ij - q_i q_j)

    The cost is quadratic in the number of families.
    """
    values, total = _validated_counts(counts, k)
    if k in (0, total) or max(values) == 1:
        return 0.0  # deterministic: every draw has k distinct singletons
    q = [_absent_probability(total, size, k) for size in values]
    terms = [qi * (1.0 - qi) for qi in q]
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            qij = _absent_probability(total, values[i] + values[j], k)
            terms.append(2.0 * (qij - q[i] * q[j]))
    return max(math.fsum(terms), 0.0)


_WORD = re.compile(r"[a-z0-9]+")


def shingles(text: str, n: int = 3) -> frozenset[tuple[str, ...]]:
    """Word n-gram shingles of case-folded text."""
    words = _WORD.findall(text.casefold())
    if len(words) < n:
        return frozenset([tuple(words)]) if words else frozenset()
    return frozenset(tuple(words[i : i + n]) for i in range(len(words) - n + 1))


def jaccard(a: frozenset, b: frozenset) -> float:
    """Jaccard similarity of two sets (0 when both are empty)."""
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)
