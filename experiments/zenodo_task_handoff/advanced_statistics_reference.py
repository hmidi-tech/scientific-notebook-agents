"""Run distinct statistical analyses on the supplied observation table."""

import csv
import json
import math
import statistics as stats
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

FIELDS = ("sepal_length", "sepal_width", "petal_length", "petal_width")


def ranks(values):
    ordered = sorted(range(len(values)), key=values.__getitem__)
    result = [0.0] * len(values)
    start = 0
    while start < len(ordered):
        end = start + 1
        while end < len(ordered) and values[ordered[end]] == values[ordered[start]]:
            end += 1
        for index in ordered[start:end]:
            result[index] = (start + end + 1) / 2
        start = end
    return result


def anova(groups):
    n = sum(map(len, groups))
    overall = sum(map(sum, groups)) / n
    between = within = 0.0
    for group in groups:
        center = stats.fmean(group)
        between += len(group) * (center-overall)**2
        within += math.fsum((x-center)**2 for x in group)
    return (between / (len(groups)-1)) / (within / (n-len(groups)))


def kruskal(groups):
    values = [x for group in groups for x in group]
    all_ranks = ranks(values)
    n = len(values)
    offset = 0
    sum_of_squares = 0.0
    for group in groups:
        length = len(group)
        sum_of_squares += sum(all_ranks[offset:offset+length])**2 / length
        offset += length
    correction = 1 - sum(k**3-k for k in Counter(values).values())/(n**3-n)
    return (12*sum_of_squares/(n*(n+1)) - 3*(n+1)) / correction


def classifier(rows, *, nearest_neighbors):
    values = [tuple(float(r[k]) for k in FIELDS) for r in rows]
    labels = [r["species"] for r in rows]
    classes = sorted(set(labels))
    counts = Counter()
    for i, point in enumerate(values):
        if nearest_neighbors:
            selected = sorted((sum(round(10*(a-b))**2 for a,b in zip(point,row,strict=True)), j)
                              for j, row in enumerate(values) if j != i)[:5]
            tally = Counter(labels[j] for _, j in selected)
            prediction = min(tally, key=lambda label: (-tally[label], label))
        else:
            centers = {}
            for label in classes:
                peers = [row for j, row in enumerate(values) if j != i and labels[j] == label]
                centers[label] = tuple(stats.fmean(axis) for axis in zip(*peers, strict=True))
            prediction = min(classes, key=lambda label: (math.dist(point, centers[label]), label))
        counts[labels[i], prediction] += 1
    return [{"actual": a, "predicted": b, "flowers": counts[a,b]} for a in classes for b in classes]


def iris_analysis(rows, method):
    groups = defaultdict(list)
    for r in rows:
        groups[r["species"]].append(r)
    if method in {"classical_anova", "median_levene", "kruskal_tie_corrected"}:
        result = []
        for feature in FIELDS:
            values = [[float(r[feature]) for r in group] for group in groups.values()]
            if method == "median_levene":
                values = [[abs(x-stats.median(v)) for x in v] for v in values]
            statistic = kruskal(values) if method == "kruskal_tie_corrected" else anova(values)
            result.append({"feature": feature, "statistic": statistic})
        return result
    if method == "species_spearman_ranks":
        return [{"species": group, "rho": stats.correlation(
            ranks([float(r["petal_length"]) for r in values]), ranks([float(r["petal_width"]) for r in values])
        )} for group, values in sorted(groups.items())]
    if method == "species_kendall_taub":
        result = []
        for group, values in sorted(groups.items()):
            pairs = [(float(r["sepal_length"]), float(r["sepal_width"])) for r in values]
            positive = negative = tie_x = tie_y = 0
            for (x1,y1),(x2,y2) in combinations(pairs, 2):
                product = (x1-x2)*(y1-y2)
                positive += product > 0
                negative += product < 0
                tie_x += x1 == x2 and y1 != y2
                tie_y += x1 != x2 and y1 == y2
            ordered = positive+negative
            result.append({"species": group, "tau": (positive-negative)/math.sqrt(
                (ordered+tie_x)*(ordered+tie_y)
            )})
        return result
    if method == "class_pair_ks":
        result = []
        for a, b in combinations(sorted(groups), 2):
            x = [float(r["petal_width"]) for r in groups[a]]
            y = [float(r["petal_width"]) for r in groups[b]]
            critical = max(abs(sum(v <= s for v in x)/len(x) - sum(v <= s for v in y)/len(y))
                           for s in set(x+y))
            result.append({"first": a, "second": b, "distance": critical})
        return result
    if method in {"centroid_loo_confusion", "five_neighbor_loo_confusion"}:
        return classifier(rows, nearest_neighbors=method.startswith("five"))
    if method == "petal_principal_variances":
        x, y = ([float(r[f]) for r in rows] for f in ("petal_length", "petal_width"))
        a, b, cross = stats.variance(x), stats.variance(y), stats.covariance(x, y)
        radius = math.hypot(a-b, 2*cross)
        return [{"largest": (a+b+radius)/2, "smallest": (a+b-radius)/2,
                 "first_explained_fraction": (a+b+radius)/(2*(a+b))}]
    if method == "species_silhouette":
        values = [tuple(float(r[k]) for k in FIELDS) for r in rows]
        labels = [r["species"] for r in rows]
        scores = defaultdict(list)
        for i, point in enumerate(values):
            by_taxon = defaultdict(list)
            for j, other in enumerate(values):
                if i != j:
                    by_taxon[labels[j]].append(math.dist(point, other))
            a = stats.fmean(by_taxon.pop(labels[i]))
            b = min(map(stats.fmean, by_taxon.values()))
            scores[labels[i]].append((b-a)/max(a,b))
        return [{"species": label, "mean_silhouette": stats.fmean(group)} for label, group in sorted(scores.items())]
    if method == "petal_width_gaussian_kde":
        points = (0.5, 1.0, 1.5, 2.0)
        bandwidth = 0.2
        x = [float(row["petal_width"]) for row in rows]
        factor = 1/(len(x)*bandwidth*math.sqrt(2*math.pi))
        return [{"position": p, "density": factor*math.fsum(math.exp(-0.5*((p-v)/bandwidth)**2) for v in x)}
                for p in points]
    raise ValueError(f"Unknown Iris analysis: {method}")


def quartet_analysis(rows, method):
    groups = defaultdict(list)
    for row in rows:
        groups[row["dataset"]].append((float(row["x"]), float(row["y"])))
    result = []
    for label, pairs in sorted(groups.items()):
        x, y = zip(*pairs, strict=True)
        if method == "theil_sen_line":
            slopes = [(b2-b1)/(a2-a1) for (a1,b1),(a2,b2) in combinations(pairs,2) if a1 != a2]
            slope = stats.median(slopes)
            result.append({"dataset": label, "slope": slope, "intercept": stats.median(y)-slope*stats.median(x)})
        elif method == "ols_press":
            fit = stats.linear_regression(x,y)
            n = len(x)
            center = stats.fmean(x)
            spread = math.fsum((value-center)**2 for value in x)
            errors = []
            for a,b in pairs:
                leverage = 1/n + (a-center)**2 / spread
                if leverage < 1-1e-12:
                    errors.append(((b-fit.intercept-fit.slope*a)/(1-leverage))**2)
            result.append({"dataset": label, "valid_folds": len(errors), "press": math.fsum(errors)})
        elif method == "ols_most_influential":
            fit = stats.linear_regression(x,y)
            n = len(x)
            center = stats.fmean(x)
            spread = math.fsum((value-center)**2 for value in x)
            residuals = [b-fit.intercept-fit.slope*a for a,b in pairs]
            mse = math.fsum(e*e for e in residuals)/(n-2)
            scores = []
            for i, (a,e) in enumerate(zip(x,residuals,strict=True),1):
                leverage = 1/n + (a-center)**2/spread
                if leverage < 1-1e-12:
                    scores.append((e*e*leverage/(2*mse*(1-leverage)**2),i))
            maximum = max(score for score,_ in scores)
            index = min(i for score,i in scores if math.isclose(score,maximum,abs_tol=1e-12))
            result.append({"dataset": label, "observation": index, "cooks_distance": maximum})
        elif method == "quadratic_residual_gain":
            xm = stats.fmean(x)
            ym = stats.fmean(y)
            z = [a-xm for a in x]
            q = [a*a for a in z]
            zsq = math.fsum(q)
            if len(set(x)) < 3:
                result.append({"dataset": label, "sse_reduction": None})
                continue
            q_slope = math.fsum(a*b for a,b in zip(z,q,strict=True))/zsq
            q_center = stats.fmean(q)
            q_resid = [b-q_center-q_slope*a for a,b in zip(z,q,strict=True)]
            cross = math.fsum(a*(b-ym) for a,b in zip(q_resid,y,strict=True))
            result.append({"dataset": label, "sse_reduction": cross**2/math.fsum(a*a for a in q_resid)})
        else:
            raise ValueError(f"Unknown regression analysis: {method}")
    return result


def main():
    root = Path(__file__).resolve().parent
    config = json.loads((root/"computation.json").read_text())
    with (root/"benchmark/datasets/observations.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    analyze = iris_analysis if config["dataset"] == "iris" else quartet_analysis
    result = analyze(rows, config["method"])
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
