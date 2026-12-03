"""Draw the recovery sample and estimate the number of task-ready notebooks."""

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from scientific_notebook_agents.corpus.sqlite import readonly_database  # noqa: E402
from scientific_notebook_agents.safety import project_output  # noqa: E402

SQL = """
SELECT e.notebook_id AS id, e.id AS execution_id, e.reason, e.processed, e.mode,
       n.language, n.code_cells, n.name AS path, r.domain, r.repository,
       r."commit" AS source_commit, rd.license_key, a.doi,
       CASE
           WHEN e.reason = '<Install Dependency Error>' THEN 'dependency_install'
           WHEN (e.processed & 8) != 0 THEN 'timeout'
           WHEN e.reason LIKE 'ImportError%' OR e.reason LIKE 'ModuleNotFoundError%'
               THEN 'import_error'
           WHEN e.reason LIKE 'FileNotFoundError%' OR e.reason LIKE 'IOError%'
               THEN 'file_io'
           ELSE 'other_exception'
       END AS stratum
FROM executions e
LEFT JOIN notebooks n ON n.id=e.notebook_id
LEFT JOIN repositories r ON r.id=n.repository_id
LEFT JOIN repository_data rd ON rd.repository_id=r.id
LEFT JOIN article a ON a.id=r.article_id
WHERE e.skip=0 AND ((e.processed & 12)!=0 OR e.reason='<Install Dependency Error>')
ORDER BY e.notebook_id
"""
OUTCOMES = {"TASK_READY", "NOT_TASK_READY", "UNRESOLVED"}


def draw(database, protocol):
    database = database.resolve(strict=True)
    before = database.stat()
    with database.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != protocol["database_sha256"]:
        raise ValueError("Unexpected Zenodo database checksum")
    if any(database.with_name(database.name + x).exists() for x in ("-wal", "-journal")):
        raise ValueError("The database must be a stable export")
    with readonly_database(database, seconds=25) as connection:
        rows = [dict(row) for row in connection.execute(SQL)]
    after = database.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("The database changed during sampling")
    if len({r["id"] for r in rows}) != len(rows) or any(r["id"] is None for r in rows):
        raise ValueError("Expected unique, non-null notebook IDs")

    def rank(row):
        key = f"{protocol['seed']}:{row['id']}"
        return hashlib.sha256(key.encode()).hexdigest(), row["id"]

    population = Counter(row["stratum"] for row in rows)
    sample = []
    for stratum in sorted(population):
        candidates = sorted((row for row in rows if row["stratum"] == stratum), key=rank)
        sample.extend(candidates[: protocol["per_stratum"]])
    return {
        "evidence_type": "REAL_CORPUS_SAMPLE",
        "protocol_version": protocol["version"],
        "seed": protocol["seed"],
        "database_sha256": digest,
        "population": dict(sorted(population.items())),
        "sample": sample,
    }


def finite_population_limits(population, draws, confirmed, possible, tail):
    """Invert the sampling tails at the two extremes of unresolved outcomes."""
    denominator = math.comb(population, draws)

    def probability(total, outcomes):
        return (
            sum(
                math.comb(total, k) * math.comb(population - total, draws - k)
                for k in outcomes
                if k <= total and draws - k <= population - total
            )
            / denominator
        )

    low, high = 0, population
    while low < high:
        mid = (low + high) // 2
        if probability(mid, range(confirmed, draws + 1)) >= tail:
            high = mid
        else:
            low = mid + 1
    lower = low
    low, high = 0, population
    while low < high:
        mid = (low + high + 1) // 2
        if probability(mid, range(possible + 1)) >= tail:
            low = mid
        else:
            high = mid - 1
    return lower, low


def estimate(sample, observations):
    by_id = {row["id"]: row for row in observations}
    ids = {row["id"] for row in sample["sample"]}
    if len(by_id) != len(observations) or set(by_id) != ids:
        raise ValueError("Observations must cover each sampled ID exactly once")
    if any(row["outcome"] not in OUTCOMES for row in observations):
        raise ValueError("Unknown classification")
    population = sample["population"]
    tail = 0.05 / (2 * len(population))
    strata = {}
    for name, size in population.items():
        members = [row for row in sample["sample"] if row["stratum"] == name]
        counts = Counter(by_id[row["id"]]["outcome"] for row in members)
        n = len(members)
        confirmed = counts["TASK_READY"]
        possible = confirmed + counts["UNRESOLVED"]
        strata[name] = {
            "population": size,
            "sampled": n,
            "task_ready": confirmed,
            "not_task_ready": counts["NOT_TASK_READY"],
            "unresolved": counts["UNRESOLVED"],
            "weighted_confirmed": size * confirmed / n,
            "weighted_possible": size * possible / n,
            "simultaneous_95_percent_limits": finite_population_limits(
                size, n, confirmed, possible, tail
            ),
        }
    return {
        "evidence_type": "REAL_CORPUS_EXPLORATORY_ESTIMATE",
        "population": sum(population.values()),
        "sampled": len(ids),
        "strata": strata,
        "weighted_confirmed": sum(row["weighted_confirmed"] for row in strata.values()),
        "weighted_possible": sum(row["weighted_possible"] for row in strata.values()),
        "conservative_95_percent_limits": [
            sum(row["simultaneous_95_percent_limits"][i] for row in strata.values())
            for i in range(2)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--sample", type=Path)
    parser.add_argument("--observations", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.database and args.sample is None and args.observations is None:
        result = draw(args.database, json.loads((HERE / "protocol.json").read_text()))
    elif args.database is None and args.sample and args.observations:
        result = estimate(
            json.loads(args.sample.read_text()), json.loads(args.observations.read_text())["cases"]
        )
    else:
        parser.error("Supply --database, or both --sample and --observations")
    output = project_output(args.output)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
