"""Compute longitudinal, weather and labor metrics from the task tables."""

import csv
import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from itertools import pairwise
from pathlib import Path

REGIONS = ("East Asia & Pacific", "South Asia")


def demographics(rows, method):
    data = [r for r in rows if r["region"] in REGIONS and r["life_expectancy"] and r["population"]]
    if method == "population_weighted_longevity":
        groups = defaultdict(list)
        for r in data:
            groups[r["region"], r["year"]].append((int(r["population"]), float(r["life_expectancy"])))
        output = []
        for (region, year), observations in sorted(groups.items()):
            total = sum(pop for pop, _ in observations)
            weights = math.fsum(pop*life for pop, life in observations)
            output.append({"region": region, "year": year, "population": total, "life_years": weights / total})
        return output
    endpoints = defaultdict(dict)
    for r in data:
        if r["year"] in {"1964", "2013"}:
            endpoints[r["region"], r["country"]][r["year"]] = r
    changes = defaultdict(list)
    for (region, country), years in endpoints.items():
        if years.keys() != {"1964", "2013"}:
            continue
        a, b = years["1964"], years["2013"]
        delta = float(b["life_expectancy"]) - float(a["life_expectancy"])
        changes[region].append((country, delta, a, b))
    if method == "paired_growth":
        return [{"region": region, "countries": len(cohort),
                 "improving": sum(delta > 0 for _, delta, _, _ in cohort),
                 "mean_gain_years": math.fsum(delta for _, delta, _, _ in cohort) / len(cohort)}
                for region, cohort in sorted(changes.items())]
    if method == "population_standardized_gain":
        result = []
        for region, cohort in sorted(changes.items()):
            n = sum(int(a["population"]) for _, _, a, _ in cohort)
            gain = math.fsum(delta * int(a["population"]) for _, delta, a, _ in cohort)
            result.append({"region": region, "countries": len(cohort), "baseline_population": n,
                           "fixed_weight_gain_years": gain / n})
        return result
    if method == "converging_longevity":
        result = []
        for region, cohort in sorted(changes.items()):
            starts = sorted(float(a["life_expectancy"]) for _, _, a, _ in cohort)
            ends = sorted(float(b["life_expectancy"]) for _, _, _, b in cohort)
            start_span, end_span = starts[-1] - starts[0], ends[-1] - ends[0]
            result.append({"region": region, "countries": len(cohort), "span_1964_years": start_span,
                           "span_2013_years": end_span, "change_in_span_years": end_span-start_span})
        return result
    raise ValueError(f"Unknown demographic analysis: {method}")


def sea_surface(rows, method):
    series = [(datetime.fromisoformat(r["time"]), float(r["temperature_c"])) for r in rows]
    if method == "daily_peak_hour":
        days = defaultdict(list)
        for stamp, temp in series:
            days[stamp.date()].append((stamp, temp))
        counts = Counter()
        for values in days.values():
            if len(values) == 48:
                stamp, _ = max(values, key=lambda item: item[1])
                counts[stamp.strftime("%Y-%m"), stamp.hour] += 1
        return [{"year_month": month, "utc_hour": hour, "days": count}
                for (month, hour), count in sorted(counts.items())]
    if method == "half_hour_gaps":
        missing = Counter()
        for (stamp, _), (next_stamp, _) in pairwise(series):
            spacing = int((next_stamp-stamp).total_seconds()) // 1800
            missing[stamp.strftime("%Y-%m")] += spacing - 1
        return [{"year_month": month, "missing_half_hours": count} for month, count in sorted(missing.items())]
    if method == "cold_run":
        runs = defaultdict(int)
        current = 0
        previous = None
        for stamp, temp in series:
            month = stamp.strftime("%Y-%m")
            runs[month] += 0
            if temp < 5:
                contiguous = previous is not None and (stamp-previous).total_seconds() == 1800
                current = current+1 if contiguous and previous.strftime("%Y-%m") == month else 1
                previous = stamp
                runs[month] = max(runs[month], current)
            else:
                previous = None
        return [{"year_month": month, "longest_samples_below_5c": length} for month, length in sorted(runs.items())]
    groups = defaultdict(list)
    for (stamp, temp), (next_stamp, next_temp) in pairwise(series):
        if (next_stamp - stamp).total_seconds() == 1800:
            key = stamp.strftime("%Y-%m")
            groups[key].append((temp, next_temp))
    if method == "thermal_exposure":
        return [{"year_month": key, "intervals": len(values),
                 "degree_hours": math.fsum(max(t-10, 0)*0.5 for t, _ in values)}
                for key, values in sorted(groups.items())]
    if method == "sharp_temperature_changes":
        return [{"year_month": key, "intervals": len(values),
                 "biggest_rise_c": max(0.0, max(b-a for a, b in values)),
                 "biggest_drop_c": max(0.0, max(a-b for a, b in values))}
                for key, values in sorted(groups.items())]
    raise ValueError(f"Unknown weather analysis: {method}")


def county_metrics(rows, method):
    output = []
    if method == "texas_jobless_concentration":
        eligible = [r for r in rows if r["state"] == "48"]
        ranked = sorted(eligible, key=lambda r: (-int(r["unemployed"]), r["fips"]))
        total = sum(int(r["unemployed"]) for r in ranked)
        return [{"fips": r["fips"], "unemployed": int(r["unemployed"]),
                 "state_share": int(r["unemployed"])/total} for r in ranked[:10]]
    groups = defaultdict(list)
    for r in rows:
        groups[r["state"]].append(r)
    for state, counties in sorted(groups.items()):
        if method == "state_weighted_rate":
            workers = sum(int(r["civilian_labor_force"]) for r in counties)
            unemployed = sum(int(r["unemployed"]) for r in counties)
            equal = math.fsum(float(r["unemployment_rate"]) for r in counties) / len(counties)
            weighted = 100 * unemployed / workers
            output.append({"state": state, "labor_force_rate": weighted, "equal_county_rate": equal,
                           "weighted_minus_equal_pp": weighted-equal})
        elif method == "accounting_balance":
            discrepancies = [int(r["civilian_labor_force"])-int(r["employed"])-int(r["unemployed"]) for r in counties]
            output.append({"state": state, "counties": len(counties),
                           "inconsistent": sum(value != 0 for value in discrepancies),
                           "signed_residual": sum(discrepancies)})
        elif method == "state_largest_labor_market":
            largest = min(counties, key=lambda r: (-int(r["civilian_labor_force"]), r["fips"]))
            workers = sum(int(r["civilian_labor_force"]) for r in counties)
            output.append({"state": state, "fips": largest["fips"],
                           "share": int(largest["civilian_labor_force"])/workers})
        else:
            raise ValueError(f"Unknown labor analysis: {method}")
    return output


def main():
    root = Path(__file__).resolve().parent
    config = json.loads((root / "computation.json").read_text())
    with (root / "benchmark/datasets/panel.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    analyze = {"demographics": demographics, "sst": sea_surface, "counties": county_metrics}
    result = analyze[config["dataset"]](rows, config["method"])
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
