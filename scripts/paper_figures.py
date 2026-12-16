"""Build the paper's figures and number macros from the aggregate data files.

Reads only ``paper/data/*.json|csv`` (aggregates written by
``scripts/paper_union_audit.py`` and ``scripts/paper_sandbox_audit.py``), so it
runs from a clean clone without private material::

    python scripts/paper_figures.py

Writes ``paper/figures/rarefaction.pdf``, ``paper/generated/numbers.tex`` and
``paper/generated/rarefaction_check.csv`` (Monte Carlo means next to Hurlbert's
analytical expectation and its standard deviation). Every number measured in
this run and quoted in the paper is a macro from ``numbers.tex``.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from scientific_notebook_agents.corpus_diversity import (  # noqa: E402
    expected_richness,
    richness_variance,
)

DATA = ROOT / "paper" / "data"
FIGURES = ROOT / "paper" / "figures"
GENERATED = ROOT / "paper" / "generated"

# Colour-blind-safe pair (Okabe-Ito) with distinct markers for greyscale print.
STYLE = {
    "template_groupby": {"color": "#D55E00", "marker": "s", "label": "Template group-by"},
    "named_method": {"color": "#0072B2", "marker": "o", "label": "Named method"},
}
PANELS = [
    ("program_skeleton", "Distinct program skeletons"),
    ("dataset", "Distinct input datasets"),
    ("notebook", "Distinct source notebooks"),
]


def load_rarefaction() -> dict:
    curves: dict = {}
    with (DATA / "rarefaction.csv").open() as handle:
        for row in csv.DictReader(handle):
            key = (row["pool"], row["unit"])
            curves.setdefault(key, []).append(
                (int(row["k"]), float(row["mean"]), float(row["lo"]), float(row["hi"]))
            )
    return curves


def analytical_check(curves: dict) -> list[dict]:
    """Hurlbert expectation and Heck variance for every simulated point."""
    pools = json.loads((DATA / "abundances.json").read_text())["pools"]
    rows = []
    for (pool, unit), points in sorted(curves.items()):
        counts = pools[pool][unit]
        for k, mean, lo, hi in sorted(points):
            expected = expected_richness(counts, k)
            rows.append(
                {
                    "pool": pool,
                    "unit": unit,
                    "k": k,
                    "monte_carlo_mean": mean,
                    "expected": round(expected, 6),
                    "sd": round(math.sqrt(richness_variance(counts, k)), 6),
                    "abs_difference": round(abs(mean - expected), 6),
                    "lo": lo,
                    "hi": hi,
                }
            )
    return rows


def figure_rarefaction(curves: dict, check: list[dict]) -> None:
    import matplotlib

    pools = json.loads((DATA / "abundances.json").read_text())["pools"]
    sizes = {pool: sum(by_unit["program_skeleton"]) for pool, by_unit in pools.items()}

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {"font.size": 8, "axes.titlesize": 8, "legend.fontsize": 7, "pdf.fonttype": 42}
    )
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.1), constrained_layout=True)
    for ax, (unit, title) in zip(axes, PANELS, strict=True):
        for pool, style in STYLE.items():
            points = sorted(curves.get((pool, unit), []))
            if not points:
                continue
            ks, mean, lo, hi = zip(*points, strict=True)
            ax.fill_between(ks, lo, hi, color=style["color"], alpha=0.2, linewidth=0)
            ax.plot(
                ks,
                mean,
                color=style["color"],
                marker=style["marker"],
                markersize=3,
                linewidth=1.2,
                label=f"{style['label']} ({sizes[pool]})",
            )
            exact = sorted(
                (r["k"], r["expected"]) for r in check if (r["pool"], r["unit"]) == (pool, unit)
            )
            ax.plot(
                *zip(*exact, strict=True),
                color="black",
                linestyle=":",
                linewidth=0.8,
                label="Analytical $E[D_k]$" if pool == "named_method" else None,
            )
        ax.set_title(title)
        ax.set_xlabel("Tasks sampled (budget $k$)")
        ax.set_xlim(0, 410)
        ax.set_ylim(bottom=0)
        ax.grid(alpha=0.3, linewidth=0.5)
    axes[0].set_ylabel("Distinct units (mean)")
    axes[0].legend(loc="center right", bbox_to_anchor=(1.0, 0.33), frameon=False)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "rarefaction.pdf")
    plt.close(fig)


def _fmt(value) -> str:
    if isinstance(value, float):
        return f"{value:.2f}" if abs(value) < 1 else f"{value:.1f}"
    return f"{value:,}".replace(",", "{,}")


NOAA_GROUPS = ("noaa_air", "noaa_ocean", "noaa_precipitation")
BUDGET_STYLE = (
    ("creation", "D3-Gym creation export", "#555555", "-"),
    ("union", "Frozen union", "#000000", "--"),
    ("named_method", "Union: named methods", "#0072B2", "-"),
    ("template_groupby", "Union: template group-by", "#D55E00", "-"),
)


def figure_budget() -> None:
    """Expected distinct skeletons versus task budget (exact rarefaction)."""
    path = DATA / "creation_audit.json"
    if not path.exists():
        return
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    audit = json.loads(path.read_text())
    pools = json.loads((DATA / "abundances.json").read_text())["pools"]
    vectors = {
        "creation": audit["creation"]["skeleton_abundance"],
        "union": audit["union"]["skeleton_abundance"],
        **{name: pools[name]["program_skeleton"] for name in ("named_method", "template_groupby")},
    }
    plt.rcParams.update({"font.size": 8, "legend.fontsize": 7, "pdf.fonttype": 42})
    fig, ax = plt.subplots(figsize=(3.45, 2.2), constrained_layout=True)
    for key, label, color, style in BUDGET_STYLE:
        counts = vectors[key]
        total = sum(counts)
        ks = sorted({*range(1, min(total, 50) + 1), *range(50, total + 1, 10), total})
        ys = [expected_richness(counts, k) for k in ks]
        ax.plot(ks, ys, color=color, linestyle=style, linewidth=1.3,
                label=f"{label} ({total:,} tasks)")  # fmt: skip
        ax.plot([total], [ys[-1]], marker="o", markersize=3, color=color)
    ax.set_xlabel("Tasks drawn at random (budget $k$)")
    ax.set_ylabel("Expected distinct skeletons")
    ax.set_xlim(0, 2000)
    ax.set_ylim(bottom=0)
    ax.grid(alpha=0.3, linewidth=0.5)
    ax.legend(loc="center right", frameon=False)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "skeleton_budget.pdf")
    plt.close(fig)


def creation_macros() -> dict[str, object]:
    """Macros for the 1,958-task creation export and its evaluator sample."""
    macros: dict[str, object] = {}
    path = DATA / "creation_audit.json"
    if path.exists():
        audit = json.loads(path.read_text())
        cr = audit["creation"]
        for group, tag in (
            ("ALL", "All"),
            ("noaa_air", "Air"),
            ("noaa_ocean", "Ocean"),
            ("noaa_precipitation", "Precip"),
            ("zenodo_8276087", "Battery"),
            ("zenodo_other", "Other"),
        ):
            for unit, utag in (
                ("tasks", "Tasks"),
                ("program_bytes", "Prog"),
                ("program_skeleton", "Skel"),
                ("analysis", "Analyses"),
                ("dataset", "Data"),
                ("records", "Records"),
            ):
                macros[f"Cr{tag}{utag}"] = cr[group][unit]
        macros["CrNoaaTasks"] = sum(cr[g]["tasks"] for g in NOAA_GROUPS)
        macros["CrNoaaProg"] = sum(cr[g]["program_bytes"] for g in NOAA_GROUPS)
        macros["CrZenodoTasks"] = cr["zenodo_8276087"]["tasks"] + cr["zenodo_other"]["tasks"]
        macros["CrNoaaAnalyses"] = cr["noaa_labelled_analyses"]
        macros["CrBatteryAnalyses"] = cr["battery_labelled_analyses"]
        macros["CrEvalDistinct"] = cr["ALL"]["evaluator_bytes"]
        macros["CrEvalNotPython"] = cr["unparseable_evaluators"]
        macros["CrEvalNotPythonPct"] = 100 * cr["unparseable_evaluators"] / cr["ALL"]["tasks"]
        macros["CrEvalPython"] = cr["ALL"]["tasks"] - cr["unparseable_evaluators"]
        macros["CrSkelShannon"] = cr["skeleton_concentration"]["shannon_effective"]
        macros["CrSkelLargest"] = 100 * cr["skeleton_concentration"]["largest_share"]
        macros["CrSkelLargestTasks"] = cr["skeleton_abundance"][0]
        macros["CrSkelTopFive"] = 100 * cr["skeleton_concentration"]["top5_share"]
        un = audit["union"]
        macros["UnSkelShannon"] = un["skeleton_concentration"]["shannon_effective"]
        macros["UnSkelLargest"] = 100 * un["skeleton_concentration"]["largest_share"]
        macros["UnSkelTopFive"] = 100 * un["skeleton_concentration"]["top5_share"]
        for k in ("100", "400", "1000"):
            word = {"100": "Hundred", "400": "Four", "1000": "Thousand"}[k]
            macros[f"CrExpSkel{word}"] = cr["expected_skeletons"][k]
            macros[f"UnExpSkel{word}"] = un["expected_skeletons"][k]
        macros["SkelRatioThousand"] = (
            un["expected_skeletons"]["1000"] / cr["expected_skeletons"]["1000"]
        )
        overlap = audit["overlap_distinct_units"]
        macros["CrOverlapInstr"] = overlap["instruction_hash"]
        macros["CrOverlapProg"] = overlap["program_bytes"]
        macros["CrOverlapSkel"] = overlap["program_skeleton"]
    path = DATA / "creation_evaluators.json"
    if path.exists():
        ev = json.loads(path.read_text())
        summary = ev["summary"]
        macros["CeSampled"] = summary["ALL"]["tasks"]
        macros["CePerGroup"] = ev["design"]["per_group"]
        macros["CeAllOk"] = summary["ALL"]["all_controls_as_expected"]
        macros["CePython"] = summary["evaluators_that_are_python"]
        macros["CeNotPython"] = summary["ALL"]["tasks"] - summary["evaluators_that_are_python"]
        macros["CePythonOk"] = summary["python_evaluators_all_controls_as_expected"]
        for name in ("positive", "wrong_value", "missing_output", "malformed_json"):
            tag = "".join(part.capitalize() for part in name.split("_"))
            macros[f"Ce{tag}Ok"] = summary["ALL"][name]["as_expected"]
            macros[f"Ce{tag}App"] = summary["ALL"][name]["applicable"]
        lo, hi = summary["ALL"]["positive"]["wilson95"]
        macros["CeAllOkLo"], macros["CeAllOkHi"] = 100 * lo, 100 * hi
        audit_path = DATA / "creation_audit.json"
        if audit_path.exists():
            sizes = json.loads(audit_path.read_text())["creation"]
            est, half = stratified_estimate(
                {g: sizes[g]["tasks"] for g in EVAL_GROUPS},
                {g: summary[g]["all_controls_as_expected"] for g in EVAL_GROUPS},
                {g: summary[g]["tasks"] for g in EVAL_GROUPS},
            )
            macros["CeWeighted"] = 100 * est
            macros["CeWeightedLo"], macros["CeWeightedHi"] = 100 * (est - half), 100 * (est + half)
    path = DATA / "solver_summary.json"
    if path.exists():
        sv = json.loads(path.read_text())
        macros["SvAttempted"] = sv["attempted_tasks"]
        macros["SvSolved"] = sv["solved_first_attempt"]
        macros["SvNotebooks"] = sv["notebooks"]
        macros["SvNotRun"] = sum(sv["ledger_tasks_not_attempted"].values())
        macros["SvWilsonLo"] = 100 * sv["micro_wilson95"][0]
        macros["SvWilsonHi"] = 100 * sv["micro_wilson95"][1]
        macros["SvMacro"] = 100 * sv["macro_rate"]
        macros["SvBootLo"] = 100 * sv["grouped_bootstrap"]["micro95"][0]
        macros["SvTokens"] = round(sv["tokens_per_attempt"]["median"])
        macros["SvSeconds"] = round(sv["seconds_per_attempt"]["median"])
    return macros


EVAL_GROUPS = ("noaa_air", "noaa_ocean", "noaa_precipitation", "zenodo_8276087", "zenodo_other")


def stratified_estimate(
    sizes: dict[str, int], hits: dict[str, int], n: dict[str, int], z: float = 1.959964
) -> tuple[float, float]:
    """Population-weighted share from a stratified sample, normal 95% half-width.

    Each group is weighted by its population size; the variance uses the
    finite-population correction. Tasks are treated as independent within a
    group.
    """
    total = sum(sizes.values())
    est = sum(sizes[g] * hits[g] / n[g] for g in sizes) / total
    var = 0.0
    for g in sizes:
        p = hits[g] / n[g]
        var += (sizes[g] / total) ** 2 * p * (1 - p) / (n[g] - 1) * (1 - n[g] / sizes[g])
    return est, z * var**0.5


def numbers(curves: dict, check: list[dict] | None = None) -> str:
    metrics = json.loads((DATA / "union_metrics.json").read_text())
    gate = json.loads((DATA / "pack_gate.json").read_text())
    macros: dict[str, object] = {}
    if check is None:
        check = analytical_check(curves)
    units = metrics["units"]
    for pool, tag in (("ALL", "All"), ("template_groupby", "Gb"), ("named_method", "Nm")):
        for unit, utag in (
            ("tasks", "Tasks"),
            ("instruction_hash", "Instr"),
            ("program_bytes", "Prog"),
            ("program_skeleton", "Skel"),
            ("method", "Meth"),
            ("method_fine", "MethFine"),
            ("dataset", "Data"),
            ("notebook", "Nb"),
        ):
            macros[f"{tag}{utag}"] = units[pool][unit]
    conc = metrics["concentration"]
    for pool, tag in (("template_groupby", "Gb"), ("named_method", "Nm"), ("ALL", "All")):
        macros[f"{tag}SkelShannon"] = conc[pool]["program_skeleton"]["shannon_effective"]
        macros[f"{tag}SkelLargest"] = 100 * conc[pool]["program_skeleton"]["largest_share"]
        macros[f"{tag}SkelLargestTasks"] = round(
            conc[pool]["program_skeleton"]["largest_share"] * conc[pool]["program_skeleton"]["n"]
        )
        macros[f"{tag}DataTopFive"] = 100 * conc[pool]["dataset"]["top5_share"]
        macros[f"{tag}DataShannon"] = conc[pool]["dataset"]["shannon_effective"]
    nn = metrics["instruction_nearest_neighbor"]
    macros["GbNNMedian"] = nn["template_groupby"]["median"]
    macros["NmNNMedian"] = nn["named_method"]["median"]
    macros["GbNNHigh"] = 100 * nn["template_groupby"]["share_ge_0.8"]
    macros["NmNNHigh"] = 100 * nn["named_method"]["share_ge_0.8"]
    for pool, tag in (("template_groupby", "Gb"), ("named_method", "Nm")):
        for unit, utag in (("program_skeleton", "Skel"), ("dataset", "Data"), ("notebook", "Nb")):
            point = {k: (m, lo, hi) for k, m, lo, hi in curves[(pool, unit)]}[400]
            macros[f"{tag}{utag}AtFour"] = point[0]
            macros[f"{tag}{utag}AtFourLo"] = int(point[1])
            macros[f"{tag}{utag}AtFourHi"] = int(point[2])
    for pool, tag in (("template_groupby", "Gb"), ("named_method", "Nm")):
        point = {k: m for k, m, _, _ in curves[(pool, "dataset")]}[100]
        macros[f"{tag}DataAtHundred"] = point
    ev = metrics["evidence"]["historical_correctness_evidence"]["ALL"]
    macros["EvSeparate"] = ev.get("SEPARATE_AGENT_ORACLE_RECORDED", 0)
    macros["EvSame"] = ev.get("SAME_AUTHOR_ORACLE_RECORDED", 0)
    macros["EvArchived"] = ev.get("ARCHIVED_RECEIPT_NOT_REVERIFIED", 0)
    macros["EvNone"] = ev.get("UNVERIFIED", 0)
    labels = metrics["evidence"]["evidence_label"]["ALL"]
    macros["LabReal"] = labels.get("REAL", 0)
    macros["LabSynthetic"] = labels.get("SYNTHETIC", 0)
    macros["LabUnknown"] = labels.get("UNKNOWN", 0)
    arch = metrics["evidence"]["archived_output_match"]["ALL"]
    macros["ArchMatch"] = arch.get("MATCH", 0)
    macros["ArchNone"] = arch.get("NO_ARCHIVE", 0)
    lic = metrics["evidence"]["dataset_license"]["ALL"]
    macros["LicUnknown"] = lic.get("UNKNOWN", 0)
    macros["PackCandidates"] = gate["candidates"]
    d = gate["decisions"]
    macros["PackAccepted"] = d.get("ACCEPTED", 0)
    macros["PackHeld"] = d.get("HELD_BY_OVERLAP_GATE", 0)
    macros["PackFailed"] = d.get("FAILED_VALIDATION", 0)
    macros["PackRejected"] = sum(v for k, v in d.items() if k.startswith("REJECTED_"))
    macros["PackRejDup"] = d.get("REJECTED_DUPLICATE", 0)
    macros["PackRejLoose"] = d.get("REJECTED_LOOSE", 0) + d.get("REJECTED_LOOSE_SOURCE", 0)
    macros["PackRejTrivial"] = d.get("REJECTED_TRIVIAL", 0)
    macros["PackRejOther"] = d.get("REJECTED_MEANINGLESS", 0) + d.get("REJECTED_OTHER", 0)
    macros["PackExactDups"] = gate["exact_duplicates_flagged"]
    macros["PackExactAmongSem"] = gate["exact_flagged_among_semantic_duplicates"]
    macros["PackLexDup"] = gate["lexical_max_prior_jaccard_median"]["semantic_duplicates"]
    macros["PackLexAcc"] = gate["lexical_max_prior_jaccard_median"]["accepted"]
    macros["PackLexUnionDup"] = gate["lexical_max_union_jaccard_median"]["semantic_duplicates"]
    macros["PackLexUnionAcc"] = gate["lexical_max_union_jaccard_median"]["accepted"]
    for fam, tag in (("NAMED_METHOD", "Pt"), ("NAMED_METHOD_SHARED_DISPATCHER", "Disp")):
        macros[f"{tag}Tasks"] = units[fam]["tasks"]
        macros[f"{tag}Skel"] = units[fam]["program_skeleton"]
    macros["SkelRatioAtFour"] = macros["NmSkelAtFour"] / macros["GbSkelAtFour"]
    macros["PackExactAny"] = gate["exact_any_order_flagged"]
    macros["PackExactAnyAmongSem"] = gate["exact_any_order_among_semantic_duplicates"]
    macros["PackLexAnyDup"] = gate["lexical_max_any_jaccard_median"]["semantic_duplicates"]
    macros["PackLexAnyAcc"] = gate["lexical_max_any_jaccard_median"]["accepted"]
    macros["PackDupLabel"] = gate["duplicate_reason_source"].get("EXPLICIT_LABEL", 0)
    macros["PackDupHeur"] = gate["duplicate_reason_source"].get("ADJUDICATED_FREE_TEXT", 0)
    auc = gate["lexical_auc_duplicates_vs_accepted"]
    macros["PackAucPrior"] = auc["max_prior_jaccard"]["auc"]
    macros["PackAucPriorLo"], macros["PackAucPriorHi"] = auc["max_prior_jaccard"]["bootstrap_95"]
    macros["PackAucAny"] = auc["max_any_jaccard"]["auc"]
    macros["PackAucAnyLo"], macros["PackAucAnyHi"] = auc["max_any_jaccard"]["bootstrap_95"]
    kinds = metrics["evidence"]["archive_kind"]["ALL"]
    macros["ArchPackRef"] = kinds.get("PACK_VALIDATION_REFERENCE", 0)
    macros["ArchEarlier"] = kinds.get("EARLIER_ORACLE_RESULT", 0) + kinds.get(
        "EARLIER_EVALUATION_FILES", 0
    )

    # Analytical rarefaction check (Hurlbert 1971; Heck et al. 1975).
    macros["RarMaxAbsDiff"] = max(r["abs_difference"] for r in check)
    # Monte Carlo standard error of a mean over REPLICATES draws is sd / sqrt(R).
    macros["RarMaxZ"] = max(
        r["abs_difference"] / (r["sd"] / math.sqrt(metrics["source"]["replicates"]))
        for r in check
        if r["sd"] > 0
    )
    at400 = {(r["pool"], r["unit"]): r for r in check if r["k"] == 400}
    macros["NmSkelAtFourExp"] = at400[("named_method", "program_skeleton")]["expected"]
    macros["NmSkelAtFourSd"] = at400[("named_method", "program_skeleton")]["sd"]

    robustness_path = DATA / "robustness.json"
    if robustness_path.exists():
        rob = json.loads(robustness_path.read_text())
        prox = rob["proxy_sensitivity"]
        macros["AllSkelMethod"] = prox["ALL"]["richness"]["skeleton_method"]
        macros["GbSkelMethod"] = prox["template_groupby"]["richness"]["skeleton_method"]
        macros["NmSkelMethod"] = prox["named_method"]["richness"]["skeleton_method"]
        macros["NmSkelMultiOp"] = prox["named_method"]["skeletons_with_several_operations"]
        macros["NmMaxOpsPerSkel"] = prox["named_method"]["max_operations_per_skeleton"]
        merge = rob["merge_examples"]
        macros["DispLargestOps"] = merge["dispatcher_largest_skeleton"]["distinct_operations"]
        macros["GbBigProgTasks"] = merge["groupby_largest_program"]["tasks"]
        macros["GbBigProgStatSets"] = merge["groupby_largest_program"]["distinct_statistic_sets"]
        macros["GbOperatorSkeletons"] = merge["groupby_operator_split"]["skeletons"]
        flags = rob["flagged_overlaps"]
        macros["FlagPairs"] = flags["pairs"]
        macros["FlagSameSkel"] = flags["same_skeleton"]
        macros["FlagDiffSkel"] = flags["resolved"] - flags["same_skeleton"]
        macros["FlagSameData"] = flags["same_dataset"]
        macros["FlagJacMed"] = flags["instruction_jaccard_median"]
        macros["FlagJacMax"] = flags["instruction_jaccard_max"]
        ms = rob["matched_source"]
        macros["MsNotebooks"] = ms["shared_notebooks"]
        macros["MsGbTasks"] = ms["tasks"]["template_groupby"]
        macros["MsNmTasks"] = ms["tasks"]["named_method"]
        last = {
            (pool, unit): rows[-1]
            for pool, by_unit in ms["rarefaction"].items()
            for unit, rows in by_unit.items()
        }
        macros["MsK"] = last[("template_groupby", "program_skeleton")]["k"]
        for pool, tag in (("template_groupby", "Gb"), ("named_method", "Nm")):
            macros[f"Ms{tag}Skel"] = last[(pool, "program_skeleton")]["expected"]
            macros[f"Ms{tag}Data"] = last[(pool, "dataset")]["expected"]
        macros["MsSkelRatio"] = macros["MsNmSkel"] / macros["MsGbSkel"]
        # Same budget on the full pools, for a like-for-like contrast with MsSkelRatio.
        pools = json.loads((DATA / "abundances.json").read_text())["pools"]
        full = {
            pool: expected_richness(pools[pool]["program_skeleton"], macros["MsK"])
            for pool in ("template_groupby", "named_method")
        }
        macros["FullSkelRatioAtMs"] = full["named_method"] / full["template_groupby"]
        unrec = rob["unreceipted_groupby"]
        macros["UnrecGbTasks"] = unrec["tasks"]
        macros["UnrecGbPrograms"] = unrec["programs"]
        macros["UnrecGbPaths"] = unrec["program_operation_paths"]
        allp = rob["pack_gate_all_packs"]
        macros["AllPackCandidates"] = allp["candidates"]
        macros["AllPackDup"] = allp["decisions"].get("REJECTED_DUPLICATE", 0)
        macros["AllPackExactAmongSem"] = allp["exact_flagged_among_semantic_duplicates"]

    sandbox_path = DATA / "sandbox_audit.json"
    if sandbox_path.exists():
        sb = json.loads(sandbox_path.read_text())
        macros["SbSampled"] = sb["sampled"]
        macros["SbPopulation"] = sb["population"]
        macros["SbReexec"] = sb["reexecuted_twice_identical_and_matching_archive"]
        macros["SbWilsonLo"] = 100 * sb["wilson95_unweighted"][0]
        macros["SbWilsonHi"] = 100 * sb["wilson95_unweighted"][1]
        per_family = {}
        for task in sb["tasks"]:
            fam = per_family.setdefault(task["diversity_family"], [0, 0])
            fam[1] += 1
            fam[0] += bool(task["repeatable"] and task["matches_archived_gold"])
        macros["SbPerFamily"] = per_family["GROUPBY_AGGREGATION"][1]
        fams = sb.get("per_family", {})
        if fams:
            programs = {f: v["distinct_reference_programs_in_sample"] for f, v in fams.items()}
            macros["SbGbPrograms"] = programs["GROUPBY_AGGREGATION"]
            macros["SbPtPrograms"] = programs["NAMED_METHOD"]
            macros["SbDispPrograms"] = programs["NAMED_METHOD_SHARED_DISPATCHER"]
            macros["SbFamilyLowerBound"] = 100 * min(
                v["exact_one_sided_95_lower_bound"] or 0.0 for v in fams.values()
            )
            order = sb["reversed_list_instruction_mentions_order"]
            macros["SbOrderMentions"] = order["mentions_order"]
        macros["SbAllFamiliesFull"] = int(all(k == n for k, n in per_family.values()))
        for name, row in sb["controls"].items():
            tag = "".join(part.capitalize() for part in name.split("_"))
            macros[f"Sb{tag}App"] = row["applicable"]
            macros[f"Sb{tag}Ok"] = row["as_expected"]
    macros.update(creation_macros())
    lines = ["% Generated by scripts/paper_figures.py from paper/data. Do not edit."]
    for name, value in macros.items():
        lines.append(f"\\newcommand{{\\n{name}}}{{{_fmt(value)}}}")
    return "\n".join(lines) + "\n"


def main() -> None:
    curves = load_rarefaction()
    check = analytical_check(curves)
    figure_rarefaction(curves, check)
    figure_budget()
    GENERATED.mkdir(parents=True, exist_ok=True)
    (GENERATED / "numbers.tex").write_text(numbers(curves, check))
    with (GENERATED / "rarefaction_check.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(check[0]))
        writer.writeheader()
        writer.writerows(check)
    print("Wrote", FIGURES / "rarefaction.pdf", "and", GENERATED / "numbers.tex")


if __name__ == "__main__":
    main()
