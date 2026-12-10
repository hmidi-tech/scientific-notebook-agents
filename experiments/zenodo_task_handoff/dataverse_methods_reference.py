"""Reference calculations for inference on archival paired R script executions."""

import csv
import json
import math
from collections import Counter, defaultdict
from itertools import groupby, permutations
from pathlib import Path

OUTCOMES = {"failure", "success"}
MODES = ("configured", "default")
VERSIONS = ("r32", "r36", "r40")
ATTEMPTS = tuple(f"{mode}_{version}" for mode in MODES for version in VERSIONS)


def paired(rows):
    return [r for r in rows if r["configured"] in OUTCOMES and r["default"] in OUTCOMES]


def value(r, key):
    return int(r[key] == "success")


def mcnemar(rows):
    differences = Counter(value(r, "configured")-value(r, "default") for r in paired(rows))
    positive, negative = differences[1], differences[-1]
    n = positive + negative
    head = sum(math.comb(n, x) for x in range(min(positive, negative)+1))
    return [{"discordant": n, "log2_exact_p": min(0.0, 1+math.log2(head)-n)}]


def paired_cluster_signflip(rows):
    totals = defaultdict(int)
    for r in paired(rows):
        totals[r["doi"]] += value(r, "configured") - value(r, "default")
    nonzero = [x for x in totals.values() if x]
    observed = abs(sum(nonzero))
    distribution = {0: 1}
    for x in nonzero:
        next_ = defaultdict(int)
        for difference, ways in distribution.items():
            next_[difference+x] += ways
            next_[difference-x] += ways
        distribution = next_
    tail = sum(n for difference, n in distribution.items() if abs(difference) >= observed)
    return [{"nonzero_datasets": len(nonzero), "log2_exact_p": math.log2(tail)-len(nonzero)}]


def agreement(rows):
    pair = paired(rows)
    n = len(pair)
    p = sum(value(r, "configured") for r in pair) / n
    q = sum(value(r, "default") for r in pair) / n
    expected = p*q + (1-p)*(1-q)
    observed = sum(r["configured"] == r["default"] for r in pair)/n
    return [{"pairs": n, "observed_agreement": observed,
             "cohen_kappa": (observed-expected)/(1-expected)}]


def missing_bounds(rows):
    bounds = []
    for r in rows:
        configured, default = r["configured"], r["default"]
        low = int(configured == "success") - int(default != "failure")
        high = int(configured != "failure") - int(default == "success")
        bounds.append((low, high))
    return [{"scripts": len(rows), "lower_gain": sum(a for a, _ in bounds)/len(rows),
             "upper_gain": sum(b for _, b in bounds)/len(rows)}]


def rarefaction(rows):
    result = []
    for mode in MODES:
        n = sum(r[mode] in OUTCOMES for r in rows)
        successes = Counter(r["doi"] for r in rows if r[mode] == "success")
        probability_sum = []
        for capable in successes.values():
            p_none = math.fsum(math.log1p(-capable/(n-i)) for i in range(500))
            probability_sum.append(-math.expm1(p_none))
        result.append({"mode": mode, "known_scripts": n,
                       "expected_distinct_reproduced": math.fsum(probability_sum)})
    return result


def ordered_stop(rows):
    eligible = [r for r in rows if all(r[k] in OUTCOMES for k in ATTEMPTS)]
    masks = Counter(sum(1 << i for i, k in enumerate(ATTEMPTS) if r[k] == "success") for r in eligible)
    remaining = [sum(count for wins, count in masks.items() if wins & attempted == 0)
                 for attempted in range(1 << len(ATTEMPTS))]
    best = None
    for order in permutations(range(len(ATTEMPTS))):
        seen, total = 0, 0
        for option in order:
            total += remaining[seen]
            seen |= 1 << option
        if best is None or total < best[0]:
            best = (total, order)
    cost, order = best
    return [{"step": k+1, "attempt": ATTEMPTS[i], "mean_attempts_full_policy": cost/len(eligible)}
            for k, i in enumerate(order)]


def cochran_q(rows):
    out = []
    for mode in MODES:
        names = [f"{mode}_{v}" for v in VERSIONS]
        complete = [[value(r, name) for name in names] for r in rows
                    if all(r[name] in OUTCOMES for name in names)]
        columns = [sum(column) for column in zip(*complete)]
        total = sum(columns)
        sums_squared = sum(sum(row)**2 for row in complete)
        statistic = 2*(3*sum(c**2 for c in columns)-total**2)/(3*total-sums_squared)
        out.append({"mode": mode, "scripts": len(complete),
                    "q_statistic": statistic, "log10_p": -statistic/(2*math.log(10))})
    return out


def conditional_information(rows):
    joint = Counter((r["year"], r["configured_error"], r["default_error"]) for r in rows
                    if r["year"] and r["configured"] == r["default"] == "failure")
    sample = joint.total()
    first, second, strata = Counter(), Counter(), Counter()
    for (y, a, b), n in joint.items():
        first[y, a] += n
        second[y, b] += n
        strata[y] += n
    terms = (n/sample*math.log2(n*strata[y]/(first[y, a]*second[y, b]))
             for (y, a, b), n in joint.items())
    return [{"scripts": sample, "conditional_information_bits": math.fsum(terms)}]


def historical_first_success(rows):
    output = []
    for mode in MODES:
        risk = rows
        survival = 1.0
        for version in VERSIONS:
            key = f"{mode}_{version}"
            known = [r for r in risk if r[key] in OUTCOMES]
            events = sum(value(r, key) for r in known)
            censored = len(risk)-len(known)
            survival *= 1 - events/len(known)
            output.append({"mode": mode, "version": version, "at_risk": len(known),
                           "events": events, "early_censored": censored,
                           "survival": survival})
            risk = [r for r in known if r[key] == "failure"]
    return output


def scored(rows):
    keys = [f"configured_{v}" for v in VERSIONS]
    return [(r, sum(value(r, key) for key in keys)) for r in rows if r["default"] in OUTCOMES
            and all(r[key] in OUTCOMES for key in keys)]


def brier_decomposition(rows):
    probability_counts = Counter()
    evaluation = defaultdict(list)
    for r, score in scored(rows):
        if "2015" <= r["year"] <= "2018":
            probability_counts[score, r["default"]] += 1
        elif r["year"] in {"2019", "2020"}:
            evaluation[score].append(value(r, "default"))
    n = sum(len(v) for v in evaluation.values())
    prevalence = sum(sum(v) for v in evaluation.values())/n
    brier, resolution, reliability_sum = [], [], []
    by_forecast = defaultdict(list)
    for score, outcomes in evaluation.items():
        successes = probability_counts[score, "success"]
        fails = probability_counts[score, "failure"]
        p = (successes+1)/(successes+fails+2)
        by_forecast[p].extend(outcomes)
    for p, outcomes in by_forecast.items():
        weight = len(outcomes)/n
        observed = sum(outcomes)/len(outcomes)
        brier.extend((x-p)**2/n for x in outcomes)
        resolution.append(weight*(observed-prevalence)**2)
        reliability_sum.append(weight*(observed-p)**2)
    return [{"evaluation_scripts": n, "brier": math.fsum(brier),
             "reliability": math.fsum(reliability_sum), "resolution": math.fsum(resolution),
             "uncertainty": prevalence*(1-prevalence)}]


def average_precision(rows):
    ordered = sorted(((score, value(r, "default")) for r, score in scored(rows)), reverse=True)
    cumulative, total, terms = 0, 0, []
    positives = sum(success for _, success in ordered)
    for _, observations in groupby(ordered, key=lambda pair: pair[0]):
        entries = list(observations)
        events = sum(value for _, value in entries)
        cumulative += events
        total += len(entries)
        terms.append((events/positives) * (cumulative/total))
    return [{"scripts": len(ordered), "positives": positives,
             "average_precision": math.fsum(terms)}]


def observation_weighting(rows):
    suitable = [r for r in rows if "2015" <= r["year"] <= "2020"]
    complete = paired(suitable)
    population = Counter(r["year"] for r in suitable)
    observed = Counter(r["year"] for r in complete)
    terms = ((value(r, "configured")-value(r, "default"))
             * population[r["year"]]/observed[r["year"]] for r in complete)
    return [{"target_scripts": len(suitable), "known_pairs": len(complete),
             "ipw_gain": math.fsum(terms)/len(suitable)}]


METHODS = {
    "paired_exact_mcnemar": mcnemar,
    "doi_cluster_exact_sign_flip": paired_cluster_signflip,
    "chance_adjusted_binary_agreement": agreement,
    "manski_paired_missing_outcome_bounds": missing_bounds,
    "hypergeometric_deposit_rarefaction": rarefaction,
    "empirical_optimum_early_stop_order": ordered_stop,
    "cochran_q_repeated_binary_outcomes": cochran_q,
    "conditional_error_mutual_information": conditional_information,
    "kaplan_meier_historical_first_success": historical_first_success,
    "out_of_time_brier_decomposition": brier_decomposition,
    "threshold_integrated_average_precision": average_precision,
    "inverse_probability_complete_pair_weighting": observation_weighting,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    with Path("benchmark/datasets/runs.csv").open(newline="") as stream:
        result = METHODS[method](list(csv.DictReader(stream)))
    path = Path("pred_results/result.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
