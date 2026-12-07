"""Source-derived reference: notebook 11264 (FastMLST-Concordance Speedtest).

Extracted from the original notebook cells 1 and 3 at commit
3cb65123f696bc1da3a612dcfb6b6adc4c082246 (EnzoAndree/FastMLST-Concordance, MIT).

Original pandas code (verbatim scientific content preserved)::

    df = pd.read_csv('speedtest.csv', header=[0, 1, 2], index_col=0)
    df = df.T
    df['S1'] = df['n']/df['R1']*60
    df['S2'] = df['n']/df['R2']*60
    df['S3'] = df['n']/df['R3']*60
    df = df[['S1','S2','S3']]
    df = pd.melt(df.reset_index(), id_vars=['CPU', 'Tool', 'Specie'],
                 var_name='Replicates', value_name='Genomes/minute')
    ...
    for replicate, dfg in df.groupby('Replicates'):
        for scheme, dfgg in dfg.groupby('Specie'):
            base = dfgg.iloc[3]['Genomes/minute']
            dfgg['Fold-change'] = dfgg['Genomes/minute']/base

Scientific seed reproduced here, standard library only:

* Throughput ``Genomes/minute = n / R_k * 60`` for the three timing replicates
  R1, R2, R3 (units: genomes per minute; the source multiplies by 60 to turn
  per-second runtime into a per-minute rate).
* Fold-change normalization within each ``(Replicates, Specie)`` group against
  the fourth tool row (``iloc[3]``), which is the ``mlst`` baseline tool. The
  source's baseline selection and row ordering are preserved exactly: records
  stay in the melt order (S1 block, then S2, then S3; within each, the original
  column order of the transposed table).

The reference emits one output row per melted record, keyed by
``[CPU, Tool, Specie, Replicates]`` with values ``[genomes_per_minute,
fold_change]`` in that order. No missing-value imputation: the source data has
no gaps, and any non-finite value raises instead of being silently dropped.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

INPUT_NAME = "speedtest.csv"


def _load_transposed(path: Path) -> list[dict[str, str]]:
    """Read the multi-header ``speedtest.csv`` and transpose it.

    The file stores one measurement per column with the first column holding
    the row labels ``CPU, Tool, Specie, n, R1, R2, R3``. ``pd.read_csv(...,
    header=[0,1,2], index_col=0).T`` turns each measurement column into a record
    whose fields are those labels. We reproduce that transpose directly.
    """
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    if not rows:
        raise ValueError("Empty speedtest.csv")
    labels = [row[0] for row in rows]
    required = {"CPU", "Tool", "Specie", "n", "R1", "R2", "R3"}
    if not required.issubset(labels):
        raise ValueError(f"speedtest.csv missing required rows: {sorted(required - set(labels))}")
    width = len(rows[0])
    records = []
    for column in range(1, width):
        records.append({labels[i]: rows[i][column] for i in range(len(rows))})
    return records


def compute(base: Path) -> list[tuple[list[str], list[float]]]:
    # Baseline is the fourth tool (index 3), the native ``mlst`` row, per
    # ``iloc[3]`` in the source; kept inline so the extracted gold program is
    # self-contained.
    baseline_index = 3
    records = _load_transposed(base / "speedtest.csv")
    # Throughput and melt: S1, S2, S3 in source order, preserving the original
    # transposed column order within each replicate block.
    melted: list[dict[str, object]] = []
    for replicate, runtime in (("S1", "R1"), ("S2", "R2"), ("S3", "R3")):
        for record in records:
            genomes = float(record["n"])
            seconds = float(record[runtime])
            rate = genomes / seconds * 60.0
            if not math.isfinite(rate):
                raise ValueError("Non-finite throughput")
            melted.append(
                {
                    "CPU": record["CPU"],
                    "Tool": record["Tool"],
                    "Specie": record["Specie"],
                    "Replicates": replicate,
                    "rate": rate,
                }
            )
    # Fold-change within each (Replicates, Specie) group against iloc[3].
    group_members: dict[tuple[str, str], list[int]] = {}
    group_order: list[tuple[str, str]] = []
    for index, row in enumerate(melted):
        key = (row["Replicates"], row["Specie"])
        if key not in group_members:
            group_members[key] = []
            group_order.append(key)
        group_members[key].append(index)
    fold: dict[int, float] = {}
    for key in group_order:
        members = group_members[key]
        if len(members) <= baseline_index:
            raise ValueError("Group smaller than baseline position; source ordering broken")
        base_rate = melted[members[baseline_index]]["rate"]
        if base_rate == 0:
            raise ValueError("Zero baseline throughput")
        for index in members:
            fold[index] = melted[index]["rate"] / base_rate
    result = []
    for index, row in enumerate(melted):
        result.append(
            (
                [row["CPU"], row["Tool"], row["Specie"], row["Replicates"]],
                [row["rate"], fold[index]],
            )
        )
    return result


def main(base: Path) -> None:
    rows = compute(base)
    destination = Path("pred_results") / OUTPUT_NAME
    destination.parent.mkdir(exist_ok=True)
    payload = [{"key": key, "values": values} for key, values in rows]
    destination.write_text(json.dumps(payload, allow_nan=False) + "\n", encoding="utf-8")


# OUTPUT_NAME is injected by the factory wrapper; a default keeps this file
# runnable standalone for curator review.
OUTPUT_NAME = "source_11264_throughput_fold.json"

if __name__ == "__main__":
    main(Path("benchmark/datasets"))
