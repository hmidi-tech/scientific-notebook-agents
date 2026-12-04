"""Recover the monomers-only macro validation summary from notebook 4083."""

import csv
import json
import math
import statistics
from collections import defaultdict
from itertools import groupby
from operator import itemgetter
from pathlib import Path

PHASES = ("lamellar", "cylinder", "sphere", "gyroid", "disordered")


def binary_metrics(labels, scores):
    pairs = sorted(zip(scores, labels, strict=True), reverse=True)
    positives = sum(labels)
    negatives = len(labels) - positives
    if min(positives, negatives) <= 0:
        raise ValueError("ROC AUC requires both classes in each fold")
    true_positives = false_positives = 0
    twice_roc_area = 0
    precision_steps = []
    for _, group in groupby(pairs, key=itemgetter(0)):
        block = list(group)
        gained = sum(label for _, label in block)
        new_false_positives = len(block) - gained
        twice_roc_area += new_false_positives * (2 * true_positives + gained)
        true_positives += gained
        false_positives += new_false_positives
        precision_steps.append(
            gained / positives * true_positives / (true_positives + false_positives)
        )
    return twice_roc_area / (2 * positives * negatives), math.fsum(precision_steps)


def main():
    folds = defaultdict(list)
    with Path("benchmark/datasets/diblock_fold_scores.csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        for row in csv.DictReader(stream):
            folds[int(row["fold"])].append(row)

    output = []
    for fold in sorted(folds):
        metrics = [
            binary_metrics(
                [int(row[f"label_{phase}"]) for row in folds[fold]],
                [float(row[f"score_{phase}"]) for row in folds[fold]],
            )
            for phase in PHASES
        ]
        output.append(
            {
                "key": [f"fold_{fold}"],
                "values": [statistics.mean(metric) for metric in zip(*metrics, strict=True)],
            }
        )
    roc, ap = zip(*(row["values"] for row in output), strict=True)
    output.extend(
        [
            {"key": ["mean"], "values": [statistics.mean(metric) for metric in (roc, ap)]},
            {
                "key": ["sem"],
                "values": [
                    statistics.stdev(metric) / math.sqrt(len(metric)) for metric in (roc, ap)
                ],
            },
        ]
    )

    path = Path("pred_results/diblock_metrics.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(output, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
