"""Offline tests for the paper's metrics, control derivation and quickstart.

All fixtures are SYNTHETIC. No Docker, network or model call is used: the
quickstart runs with its subprocess fallback.
"""

import json
import math

import pytest

from examples import quickstart
from scientific_notebook_agents.corpus_diversity import (
    concentration,
    expected_richness,
    hill_numbers,
    jaccard,
    method_signature,
    normalized_program_hash,
    normalized_text_hash,
    rarefaction,
    richness_variance,
    shingles,
)
from scripts import paper_figures
from scripts import paper_union_audit as union_audit
from scripts.paper_sandbox_audit import EXPECTED, derive_controls, wilson

# --- corpus_diversity --------------------------------------------------------


def test_text_hash_ignores_case_and_whitespace():
    assert normalized_text_hash("Mean  of X\n") == normalized_text_hash("mean of x")
    assert normalized_text_hash("mean of x") != normalized_text_hash("median of x")


def test_ast_levels_separate_renames_from_literal_changes():
    a = "def f(rows):\n    '''doc'''\n    return sum(r['x'] for r in rows)  # c\n"
    renamed = "def g(data):\n    return sum(item['x'] for item in data)\n"
    other_column = "def f(rows):\n    return sum(r['y'] for r in rows)\n"
    other_op = "def f(rows):\n    return max(r['x'] for r in rows)\n"
    assert normalized_program_hash(a) == normalized_program_hash(renamed)
    assert normalized_program_hash(a) != normalized_program_hash(other_column)
    skel = normalized_program_hash(a, abstract_constants=True)
    assert skel == normalized_program_hash(other_column, abstract_constants=True)
    # A different library call is a different skeleton.
    assert skel != normalized_program_hash(other_op, abstract_constants=True)


def test_ast_keeps_imported_module_and_attribute_names():
    np_mean = "import numpy as np\nx = np.mean([1])\n"
    np_median = "import numpy as np\nx = np.median([1])\n"
    assert normalized_program_hash(np_mean) != normalized_program_hash(np_median)


def test_method_signature_rules():
    gb = {"group": ["a"], "statistics": {"x": ["mean"], "*": ["count"]}}
    gb2 = {"group": ["b", "c"], "statistics": {"y": ["min"]}}
    corr = {"group": [], "statistics": {}, "correlation": ["u", "v"]}
    assert method_signature(gb, "GROUPBY_AGGREGATION", "t1") == "groupby"
    assert method_signature(gb2, "GROUPBY_AGGREGATION", "t2") == "groupby"
    assert method_signature(corr, "GROUPBY_AGGREGATION", "t3") == "groupby@correlation"
    assert method_signature(gb, "GROUPBY_AGGREGATION", "t1", fine=True) == "groupby:count+mean"
    assert method_signature({"method": "theil_sen"}, "NAMED_METHOD", "t4") == "method:theil_sen"
    # Missing records are never merged.
    assert method_signature(None, "NAMED_METHOD", "t5") != method_signature(None, "X", "t6")


def test_hill_numbers_and_concentration():
    even = hill_numbers([5, 5, 5, 5])
    assert even["richness"] == 4
    assert math.isclose(even["shannon_effective"], 4)
    assert math.isclose(even["simpson_effective"], 4)
    skewed = concentration(["a"] * 9 + ["b"])
    assert math.isclose(skewed["hhi"], 0.82)
    assert math.isclose(skewed["largest_share"], 0.9)
    assert hill_numbers([])["richness"] == 0


def test_rarefaction_is_seeded_and_bounded():
    labels = ["a"] * 50 + list("bcdefghij")
    first = rarefaction(labels, [5, 30, 100], replicates=200, seed=1)
    again = rarefaction(labels, [5, 30, 100], replicates=200, seed=1)
    assert first == again
    assert [r["k"] for r in first] == [5, 30]  # k above the pool size is skipped
    for r in first:
        assert 1 <= r["lo"] <= r["mean"] <= r["hi"] <= min(r["k"], 10)
    full = rarefaction(labels, [len(labels)], replicates=10)
    assert full[0]["mean"] == 10


def test_shingle_jaccard():
    a = shingles("compute the mean of x by group")
    assert jaccard(a, a) == 1.0
    assert jaccard(a, shingles("estimate a spectral density")) == 0.0
    assert jaccard(frozenset(), frozenset()) == 0.0


# --- evaluator controls --------------------------------------------------------


def test_controls_cover_contract_cases():
    gold = json.dumps([{"k": "a", "v": 1.5, "n": 2}, {"k": "b", "v": 2.5, "n": 3}]).encode()
    controls = derive_controls({"result.json": gold})
    assert set(controls) == set(EXPECTED)
    assert controls["positive"] == {"result.json": gold}
    assert controls["missing_output"] == {}
    with pytest.raises(json.JSONDecodeError):
        json.loads(controls["malformed_json"]["result.json"])
    wrong = json.loads(controls["wrong_value"]["result.json"])
    assert wrong != json.loads(gold)
    assert math.isnan(json.loads(controls["non_finite"]["result.json"])[0]["v"])
    assert json.loads(controls["int_as_float"]["result.json"])[0]["n"] == 2.0


def test_controls_match_the_evaluator_contract_near_zero_and_at_scale():
    """Each derived control gets its expected verdict from the real evaluator."""
    from scripts.tolerant_evaluator import agrees

    for doc in (
        [{"k": "a", "v": 1.5e6, "n": 2}, {"k": "b", "v": 2.5, "n": 3}],
        {"small": 0.004, "big": 12.0, "n": 7, "rows": [1.0, 2.0]},
        {"zero": 0.0, "x": 3.25, "rows": [3, 1]},
    ):
        gold = json.dumps(doc).encode()
        for name, files in derive_controls({"result.json": gold}).items():
            if files is None or name in {"missing_output", "malformed_json"}:
                continue
            actual = json.loads(files["result.json"])
            assert agrees(actual, doc) is EXPECTED[name], (name, doc)


def test_tolerance_controls_skip_values_below_the_absolute_floor():
    controls = derive_controls({"result.json": json.dumps({"tiny": 1e-6}).encode()})
    assert controls["within_tolerance"] is None and controls["beyond_tolerance"] is None
    assert controls["near_zero_beyond"] is not None and controls["absolute_within"] is not None


def test_expected_richness_matches_exhaustive_enumeration():
    from itertools import combinations

    from scientific_notebook_agents.corpus_diversity import richness_variance

    for counts in ([3, 1, 2], [1, 1, 1, 1], [5], [2, 2, 1, 4]):
        labels = [i for i, c in enumerate(counts) for _ in range(c)]
        for k in range(len(labels) + 1):
            draws = [len({labels[j] for j in c}) for c in combinations(range(len(labels)), k)]
            mean = sum(draws) / len(draws)
            var = sum((d - mean) ** 2 for d in draws) / len(draws)
            assert math.isclose(expected_richness(counts, k), mean, abs_tol=1e-12)
            assert math.isclose(richness_variance(counts, k), var, abs_tol=1e-12)
    with pytest.raises(ValueError):
        expected_richness([2, 1], 4)


def test_expected_richness_agrees_with_monte_carlo():
    counts = [50, 20, 5, 5, 1, 1, 1]
    labels = [i for i, c in enumerate(counts) for _ in range(c)]
    simulated = rarefaction(labels, [10, 40], replicates=4000, seed=1)
    for row in simulated:
        assert math.isclose(row["mean"], expected_richness(counts, row["k"]), abs_tol=0.05)


def test_controls_skip_inapplicable_cases():
    controls = derive_controls({"result.json": b'["only"]'})
    assert controls["non_finite"] is None
    assert controls["int_as_float"] is None
    assert controls["reversed_list"] is None


def test_wilson_interval():
    lo, hi = wilson(19, 20)
    assert math.isclose(lo, 0.7639, abs_tol=1e-3) and math.isclose(hi, 0.9911, abs_tol=1e-3)
    assert wilson(60, 60)[1] == 1.0


# --- quickstart and paper macros ---------------------------------------------


def test_quickstart_end_to_end(tmp_path, capsys):
    assert quickstart.main(["--output", str(tmp_path)]) == 0
    receipt = json.loads(next(tmp_path.glob("*/receipt.json")).read_text())
    assert receipt["passed"] and receipt["evidence_label"] == "SYNTHETIC"
    assert receipt["external_model_calls"] == 0
    for task in receipt["tasks"].values():
        assert task["repeatable"] and task["matches_independent_oracle"]
        # Every control that applies must behave as expected; the core contract
        # cases always apply to these outputs. The near-zero controls apply only
        # to values with |v| < 0.05 (absolute offset) or |v| < 1e-2 (beyond).
        core = set(EXPECTED) - {"near_zero_beyond", "absolute_within"}
        assert core <= set(task["controls"]) <= set(EXPECTED)
        assert all(c["as_expected"] for c in task["controls"].values())


def test_quickstart_oracle_rejects_a_perturbed_answer():
    rows = quickstart.synthetic_rows()
    expected = quickstart.oracle("quickstart_theil_sen_trend", rows)
    perturbed = json.loads(json.dumps(expected))
    perturbed[0]["slope_per_day"] *= 1 + 1e-6
    assert quickstart.agrees_with_oracle(expected, expected)
    assert not quickstart.agrees_with_oracle(perturbed, expected)


def test_paper_macros_build_from_tracked_data():
    text = paper_figures.numbers(paper_figures.load_rarefaction())
    assert "\\newcommand{\\nAllTasks}{1{,}064}" in text
    assert "\\nSbReexec" in text and "\\nPackRejDup" in text


# --- review-driven regression tests (SYNTHETIC inputs) ---------------------


def test_method_signature_accepts_flat_statistics_list():
    comp = {"statistics": ["mean", "count"], "correlation": False}
    assert method_signature(comp, "GROUPBY_AGGREGATION", "t", fine=True) == "groupby:count+mean"
    nested = {"statistics": {"x": ["mean"], "y": "count"}}
    assert method_signature(nested, "GROUPBY_AGGREGATION", "t", fine=True) == "groupby:count+mean"


def test_expected_richness_rejects_non_integer_or_out_of_range_input():
    with pytest.raises(TypeError):
        expected_richness([2, 3], 2.5)
    with pytest.raises(ValueError):
        expected_richness([2, -1], 1)
    with pytest.raises(ValueError):
        expected_richness([2, 3], 6)


def test_richness_variance_matches_exhaustive_enumeration():
    from itertools import combinations
    from statistics import pvariance

    counts = [3, 2, 1, 1]
    items = [f for f, n in enumerate(counts) for _ in range(n)]
    for k in range(len(items) + 1):
        richness = [len(set(draw)) for draw in combinations(items, k)]
        assert math.isclose(richness_variance(counts, k), pvariance(richness), abs_tol=1e-12)
    assert richness_variance([1, 1, 1, 1], 2) == 0.0


def test_malformed_control_never_parses_even_for_scalar_outputs():
    for raw in (b"12", b"[1, 2]", b'{"a": 1}'):
        broken = derive_controls({"result.json": raw})["malformed_json"]["result.json"]
        with pytest.raises(json.JSONDecodeError):
            json.loads(broken)


def _task(tid, skel, method, prog="p", data="d"):
    return {
        "task_id": tid,
        "program_skeleton": skel,
        "program_bytes": prog,
        "program_ast": prog,
        "method": method,
        "method_fine": method,
        "dataset": data,
        "instruction_shingles": {("a", "b", "c")},
    }


def test_proxy_sensitivity_counts_merges_without_mutating_rows():
    rows = [_task("t1", "S", "m:a"), _task("t2", "S", "m:b"), _task("t3", "T", "m:b")]
    before = [dict(r) for r in rows]
    out = union_audit.proxy_sensitivity(rows)
    assert rows == before
    assert out["richness"]["program_skeleton"] == 2
    assert out["richness"]["skeleton_method"] == 3
    assert out["skeletons_with_several_operations"] == 1
    assert out["operations_with_several_skeletons"] == 1


def test_flagged_overlaps_leaves_ambiguous_partners_unresolved(tmp_path):
    tasks = [
        _task("task_a", "S", "method:alpha"),
        _task("task_b", "S", "method:beta"),
        _task("task_c", "T", "method:shared"),
        _task("task_d", "U", "method:shared"),
    ]
    flags = tmp_path / "flags.md"
    flags.write_text("| `task_a` | `beta` | HIGH | note |\n| `task_b` | `shared` | LOW | note |\n")
    out = union_audit.flagged_overlaps(tasks, flags)
    assert out["pairs"] == 2 and out["resolved"] == 1
    assert out["same_skeleton"] == 1
    assert out["detail"][1]["reason"] == "PARTNER_MATCHES_2"


def test_auc_with_bootstrap_extremes_and_missing_dataset_hash(tmp_path):
    assert union_audit.auc_with_bootstrap([0.9, 0.8], [0.1, 0.2], seed=1)["auc"] == 1.0
    assert union_audit.auc_with_bootstrap([0.1], [0.5, 0.6], seed=1)["auc"] == 0.0
    assert union_audit.auc_with_bootstrap([], [0.5], seed=1)["auc"] is None
    a, b = tmp_path / "a" / "datasets", tmp_path / "b" / "datasets"
    assert union_audit._sha_files(a) != union_audit._sha_files(b)
