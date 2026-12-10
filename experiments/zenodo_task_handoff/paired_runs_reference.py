"""Analyze archived execution outcomes and matched environment comparisons."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ENVIRONMENTS = ("configured", "default")
VERSIONS = ("r32", "r36", "r40")


def summarize(rows, method):
    if method == "coverage":
        counts = Counter(row["configured_present"] + row["default_present"] for row in rows)
        return [{"presence": group, "scripts": counts[group]} for group in ("01", "10", "11")]
    if method == "paired_success":
        counts = Counter((row["configured"], row["default"]) for row in rows)
        return [{"configured": a, "default": b, "scripts": counts[a, b]}
                for a in ("failure", "success") for b in ("failure", "success")]
    if method == "dataset_reach":
        reach = defaultdict(set)
        for row in rows:
            reach[row["doi"]].update(env for env in ENVIRONMENTS if row[env] == "success")
        counts = Counter(tuple(sorted(envs)) for envs in reach.values())
        return [{"configured": a, "default": b, "datasets": counts[
            tuple(env for env, enabled in zip(ENVIRONMENTS, (a, b), strict=True) if enabled)
        ]} for a in (False, True) for b in (False, True)]
    if method == "annual_matched_gain":
        cohorts = defaultdict(lambda: [0, 0, 0])
        for row in rows:
            a, b, year = row["configured"], row["default"], row["year"]
            if a != "missing" and b != "missing" and year:
                stats = cohorts[year]
                stats[0] += 1
                stats[1] += a == "success" and b == "failure"
                stats[2] += a == "failure" and b == "success"
        return [{"year": year, "pairs": n, "rescued": up, "lost": down, "net_gain": (up-down)/n}
                for year, (n, up, down) in sorted(cohorts.items())]
    if method == "annual_coverage_gap":
        cohorts = defaultdict(Counter)
        for row in rows:
            if row["year"]:
                cohorts[row["year"]][row["configured_present"] + row["default_present"]] += 1
        return [{"year": year, "configured_only": c["10"], "default_only": c["01"],
                 "both": c["11"]} for year, c in sorted(cohorts.items())]
    if method == "failure_transition":
        counts = Counter((r["default_error"], r["configured_error"]) for r in rows
                         if r["configured"] == r["default"] == "failure")
        return [{"default_error": a, "configured_error": b, "scripts": n}
                for (a, b), n in sorted(counts.items())]
    if method == "dependency_recovery":
        counts = Counter(r["configured"] for r in rows if r["default_error"] == "dependency")
        return [{"configured": a, "scripts": counts[a]} for a in ("failure", "missing", "success")]
    result = []
    for env in ENVIRONMENTS:
        if method == "version_discordance":
            a, b = (f"{env}_{version}" for version in ("r32", "r40"))
            paired = Counter((row[a], row[b]) for row in rows)
            result.extend({"environment": env, "r32": first, "r40": last, "scripts": paired[first, last]}
                          for first in ("failure", "success") for last in ("failure", "success"))
            continue
        for version in VERSIONS:
            if method == "version_coverage":
                counts = Counter(row[f"{env}_{version}"] for row in rows if row[f"{env}_present"] == "1")
                result.append({"environment": env, "version": version, "recorded": counts["success"] + counts["failure"],
                               "missing": counts["missing"]})
            elif method == "matched_version_rates":
                counts = Counter(row[f"{env}_{version}"] for row in rows
                                 if all(row[f"{which}_{version}"] != "missing" for which in ENVIRONMENTS))
                n = counts["success"] + counts["failure"]
                result.append({"environment": env, "version": version, "pairs": n, "successes": counts["success"],
                               "rate": counts["success"] / n if n else None})
            else:
                raise ValueError(f"Unknown archive analysis: {method}")
    return result


def main():
    root = Path(__file__).resolve().parent
    method = json.loads((root / "computation.json").read_text())["method"]
    with (root / "benchmark/datasets/runs.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(summarize(rows, method), allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
