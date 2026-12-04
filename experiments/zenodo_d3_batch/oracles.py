"""Independent comparisons for the new Zenodo catalog candidates."""

import csv
import math
from bisect import bisect_left, bisect_right
from fractions import Fraction
from itertools import groupby
from operator import itemgetter


def ranked_metrics(labels, scores):
    """Count pairwise wins by rank and compute threshold precision by binary search."""
    positive = sorted(score for label, score in zip(labels, scores, strict=True) if label == 1)
    negative = sorted(score for label, score in zip(labels, scores, strict=True) if label == 0)
    doubled_wins = sum(bisect_left(negative, p) + bisect_right(negative, p) for p in positive)
    auc = Fraction(doubled_wins, 2 * len(positive) * len(negative))
    ap = Fraction()
    for p, tied in groupby(positive):
        weight = sum(1 for _ in tied)
        tp = len(positive) - bisect_left(positive, p)
        fp = len(negative) - bisect_left(negative, p)
        ap += Fraction(weight * tp, len(positive) * (tp + fp))
    return auc, ap


def polymer_reference(path):
    with path.open(encoding="utf-8", newline="") as stream:
        table = list(csv.DictReader(stream))
    phases = ("lamellar", "cylinder", "sphere", "gyroid", "disordered")
    expected = []
    macro = []
    for fold, data in groupby(table, key=itemgetter("fold")):
        data = list(data)
        metrics = [
            ranked_metrics(
                [int(row[f"label_{phase}"]) for row in data],
                [Fraction(row[f"score_{phase}"]) for row in data],
            )
            for phase in phases
        ]
        means = tuple(sum(metric) / len(phases) for metric in zip(*metrics, strict=True))
        macro.append(means)
        expected.append({"key": [f"fold_{fold}"], "values": [float(mean) for mean in means]})

    means, stderr = [], []
    for metric in zip(*macro, strict=True):
        mean = sum(metric) / len(metric)
        means.append(float(mean))
        sem_sq = sum((x - mean) ** 2 for x in metric) / (len(metric) * (len(metric) - 1))
        stderr.append(math.sqrt(float(sem_sq)))
    return [*expected, {"key": ["mean"], "values": means}, {"key": ["sem"], "values": stderr}]
