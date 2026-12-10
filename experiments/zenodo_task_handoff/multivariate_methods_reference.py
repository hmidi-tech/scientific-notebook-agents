"""Standard-library references for scientific inference on archived tables."""

import csv
import json
import math
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import mean, median, stdev


IRIS_COLUMNS = ("sepal_length", "sepal_width", "petal_length", "petal_width")
LABELS = ("setosa", "versicolor", "virginica")


def dot(left, right):
    return math.fsum(a * b for a, b in zip(left, right, strict=True))


def linear_system(matrix, target):
    """Return an elimination solution and the original determinant."""
    dimension = len(target)
    working = [list(row) + [value] for row, value in zip(matrix, target, strict=True)]
    determinant = 1.0
    for i in range(dimension):
        pivot = max(range(i, dimension), key=lambda j: abs(working[j][i]))
        if pivot != i:
            working[i], working[pivot] = working[pivot], working[i]
            determinant = -determinant
        scale = working[i][i]
        determinant *= scale
        working[i] = [value / scale for value in working[i]]
        for j, row in enumerate(working):
            if j != i:
                working[j] = [x - row[i] * y for x, y in zip(row, working[i], strict=True)]
    return [row[-1] for row in working], determinant


def centers_and_scatter(data):
    centers = list(map(mean, zip(*data, strict=True)))
    columns = [[x - center for x in column]
               for column, center in zip(zip(*data, strict=True), centers, strict=True)]
    scatter = [[dot(x, y) for y in columns] for x in columns]
    return centers, scatter


def group_iris(rows):
    return {label: [[float(row[key]) for key in IRIS_COLUMNS]
                    for row in rows if row["species"] == label] for label in LABELS}


def anderson_darling(groups):
    result = []
    for label, data in groups.items():
        for feature, observations in zip(IRIS_COLUMNS, zip(*data), strict=True):
            ordered = sorted(observations)
            mu, sigma = mean(ordered), stdev(ordered)
            size = len(ordered)
            score = 0.0
            for index, (left, right) in enumerate(zip(ordered, reversed(ordered), strict=True), 1):
                log_left = math.log(math.erfc((mu - left) / (sigma * math.sqrt(2))) / 2)
                log_right = math.log(math.erfc((right - mu) / (sigma * math.sqrt(2))) / 2)
                score += (2 * index - 1) * (log_left + log_right)
            result.append({"species": label, "feature": feature,
                           "a_squared": -size - score / size})
    return result


def double_center(values):
    distance = [[abs(a - b) for b in values] for a in values]
    row_means = [mean(row) for row in distance]
    grand = mean(row_means)
    return [value - row_means[i] - row_means[j] + grand
            for i, row in enumerate(distance) for j, value in enumerate(row)]


def distance_dependence(groups):
    result = []
    for label, data in groups.items():
        matrices = [double_center(column) for column in zip(*data, strict=True)]
        for i, j in combinations(range(len(IRIS_COLUMNS)), 2):
            a, b = matrices[i], matrices[j]
            coefficient = dot(a, b) / math.sqrt(dot(a, a) * dot(b, b))
            result.append({"species": label, "first": IRIS_COLUMNS[i], "second": IRIS_COLUMNS[j],
                           "distance_correlation_squared": coefficient})
    return result


def oracle_approximating_shrinkage(groups):
    data = [row for sub in groups.values() for row in sub]
    _, scatter = centers_and_scatter(data)
    n, p = len(data), len(data[0])
    cov = [[value / n for value in row] for row in scatter]
    mu = mean(cov[i][i] for i in range(p))
    alpha = mean(value * value for row in cov for value in row)
    concentration = min(1.0, (alpha + mu * mu) / ((n + 1) * (alpha - mu * mu / p)))
    return [{"first": first, "second": second, "shrinkage": concentration,
             "covariance": (1 - concentration) * cov[i][j] + concentration * mu * (i == j)}
            for i, first in enumerate(IRIS_COLUMNS) for j, second in enumerate(IRIS_COLUMNS) if j >= i]


def pillai_trace(groups):
    overall, total = centers_and_scatter([row for group in groups.values() for row in group])
    centroid_effects = [(len(group), [mean(axis) - mu for axis, mu in
                                      zip(zip(*group, strict=True), overall, strict=True)])
                        for group in groups.values()]
    trace = 0.0
    for weight, effect in centroid_effects:
        inverse_effect, _ = linear_system(total, effect)
        trace += weight * dot(effect, inverse_effect)
    return [{"pillai_trace": trace}]


def qda(groups):
    fitted = {}
    for label, data in groups.items():
        center, scatter = centers_and_scatter(data[::2])
        scale = len(data[::2]) - 1
        covariance = [[value / scale for value in row] for row in scatter]
        fitted[label] = (center, covariance)
    confusion = Counter()
    for actual, data in groups.items():
        for row in data[1::2]:
            scores = {}
            for label, (center, covariance) in fitted.items():
                diff = [x - y for x, y in zip(row, center, strict=True)]
                solved, determinant = linear_system(covariance, diff)
                scores[label] = math.log(determinant) + dot(diff, solved)
            prediction = min(scores, key=scores.get)
            confusion[actual, prediction] += 1
    return [{"actual": a, "predicted": b, "flowers": confusion[a, b]} for a in LABELS for b in LABELS]


def wilcoxon_paired(groups):
    result = []
    for label, data in groups.items():
        differences = [round(10 * a) - round(10 * b) for a, b, *_ in data]
        distinct = Counter(abs(x) for x in differences if x)
        lower = 0
        ranks = {}
        for magnitude, count in sorted(distinct.items()):
            ranks[magnitude] = (lower + 1 + lower + count) / 2
            lower += count
        positive = math.fsum(ranks[abs(value)] for value in differences if value > 0)
        negative = math.fsum(ranks[abs(value)] for value in differences if value < 0)
        result.append({"species": label, "nonzero_pairs": lower, "smaller_rank_sum": min(positive, negative)})
    return result


def medcouple(groups):
    result = []
    for label, data in groups.items():
        for column, field in enumerate(IRIS_COLUMNS):
            values = [round(row[column] * 10) for row in data]
            middle = median(values)
            lower = [x for x in values if x <= middle]
            upper = [x for x in values if x >= middle]
            pairs = [(a + b - 2 * middle) / (b - a) if b != a else 0.0
                     for a in lower for b in upper]
            result.append({"species": label, "feature": field, "median_centered_kernel_skew": median(pairs)})
    return result


def mardia(groups):
    result = []
    for label, data in groups.items():
        center, scatter = centers_and_scatter(data)
        covariance = [[value / len(data) for value in row] for row in scatter]
        distances = []
        for observation in data:
            diff = [x - y for x, y in zip(observation, center, strict=True)]
            solved, _ = linear_system(covariance, diff)
            distances.append(dot(diff, solved))
        result.append({"species": label, "kurtosis": mean(x*x for x in distances)})
    return result


def box_m(groups):
    scatter = []
    scaled_logdets = []
    for group in groups.values():
        _, sums = centers_and_scatter(group)
        df = len(group) - 1
        scatter.append(sums)
        _, determinant = linear_system([[x / df for x in row] for row in sums], [0] * 4)
        scaled_logdets.append(df * math.log(determinant))
    p = len(scatter[0])
    df_total = sum(len(group) - 1 for group in groups.values())
    pooled = [[math.fsum(matrix[i][j] for matrix in scatter) / df_total
               for j in range(p)] for i in range(p)]
    _, determinant = linear_system(pooled, [0] * p)
    return [{"uncorrected_box_m": df_total * math.log(determinant) - math.fsum(scaled_logdets)}]


def tetrads(groups):
    result = []
    for label, group in groups.items():
        _, sums = centers_and_scatter(group)
        denominator = math.sqrt(math.prod(sums[i][i] for i in range(4)))
        products = [sums[0][i] * sums[j][k] / denominator
                    for i, (j, k) in enumerate(((2, 3), (1, 3), (1, 2)), 1)]
        result.append({"species": label, "first_minus_second": products[0] - products[1],
                       "first_minus_third": products[0] - products[2]})
    return result


def weighted_model(x, y, weights):
    columns = list(zip(*x, strict=True))
    normal = [[dot([w * value for w, value in zip(weights, a, strict=True)], b)
               for b in columns] for a in columns]
    target = [dot([w * value for w, value in zip(weights, col, strict=True)], y)
              for col in columns]
    return linear_system(normal, target)[0], normal


def squared_errors(x, y, beta):
    return math.fsum((response - dot(row, beta))**2 for row, response in zip(x, y, strict=True))


def coefficients(predictors, response, penalty=0.0):
    columns = list(zip(*predictors, strict=True))
    normal = [[dot(a, b) + (penalty if i == j and i != 0 else 0)
               for j, b in enumerate(columns)] for i, a in enumerate(columns)]
    return linear_system(normal, [dot(column, response) for column in columns])[0]


def chisquare_cylinder_origin(rows):
    cross = Counter((row["origin"], row["cyl"]) for row in rows)
    origins, cylinders = map(sorted, zip(*cross))
    origins, cylinders = sorted(set(origins)), sorted(set(cylinders))
    expected = {}
    for origin in origins:
        for cylinder in cylinders:
            subtotal = sum(cross[origin, c] for c in cylinders)
            cross_total = sum(cross[o, cylinder] for o in origins)
            expected[origin, cylinder] = subtotal * cross_total / len(rows)
    statistic = math.fsum((cross[key] - value)**2 / value for key, value in expected.items())
    df = (len(origins) - 1) * (len(cylinders) - 1)
    return [{"chi_square": statistic, "df": df}]


def ridge_fuel(rows):
    data = [[float(row[key]) for key in ("weight", "displ", "accel", "mpg")] for row in rows]
    labels = ("intercept", "weight", "displ", "accel")
    raw = list(zip(*data, strict=True))
    normalized = [[(x - mean(column)) / stdev(column) for x in column] for column in raw[:-1]]
    predictors = list(zip([1] * len(rows), *normalized, strict=True))
    fit = coefficients(predictors, raw[-1], penalty=12)
    return [{"term": name, "coefficient": value} for name, value in zip(labels, fit, strict=True)]


def hinge_fuel(rows):
    result = []
    for row in rows:
        if row["hp"]:
            weight = float(row["weight"]) / 1000
            result.append((weight, float(row["hp"]) / 100, float(row["mpg"])))
    x = [(1, wt, hp, max(0.0, wt-3.0)) for wt, hp, _ in result]
    y = [mpg for _, _, mpg in result]
    beta = coefficients(x, y)
    return [{"slope_light": beta[1], "slope_heavy": beta[1] + beta[3],
             "hp_coefficient": beta[2]}]


def heteroscedastic_sandwich(rows):
    data = [(float(row["weight"]) / 1000, float(row["mpg"])) for row in rows]
    x, y = zip(*data, strict=True)
    design = [(1, value) for value in x]
    beta, normal = weighted_model(design, y, [1.0] * len(x))
    variance = [0.0, 0.0]
    for row, response in zip(design, y, strict=True):
        mapping, _ = linear_system(normal, row)
        leverage = dot(mapping, row)
        adjusted = (response - dot(row, beta)) / (1 - leverage)
        for i, value in enumerate(mapping):
            variance[i] += (value * adjusted)**2
    return [{"term": name, "coefficient": beta[i], "hc3_se": math.sqrt(variance[i])}
            for i, name in enumerate(("intercept", "weight"))]


def aicc(rows):
    result = []
    data = [(float(row["weight"]) / 1000, float(row["hp"]) / 100, float(row["mpg"]))
            for row in rows if row["hp"]]
    y = [mpg for _, _, mpg in data]
    variants = {
        "horsepower": [(1, hp) for _, hp, _ in data],
        "weight": [(1, wt) for wt, _, _ in data],
        "weight_and_horsepower": [(1, wt, hp) for wt, hp, _ in data],
        "weight_horsepower_interaction": [(1, wt, hp, wt*hp) for wt, hp, _ in data],
    }
    count = len(y)
    for model, design in variants.items():
        k = len(design[0]) + 1
        mse = squared_errors(design, y, coefficients(design, y)) / count
        score = count * math.log(mse) + 2*k + 2*k*(k+1)/(count-k-1)
        result.append({"model": model, "aicc_without_common_constant": score})
    return result


def partial_mpg(rows):
    data = [(float(row["yr"]), float(row["weight"]), float(row["mpg"])) for row in rows]
    year, weight, mpg = zip(*data, strict=True)
    design = [(1, value) for value in year]
    fitted_weight = coefficients(design, weight)
    fitted_mpg = coefficients(design, mpg)
    residual_weight = [value - dot(row, fitted_weight) for row, value in zip(design, weight, strict=True)]
    residual_mpg = [value - dot(row, fitted_mpg) for row, value in zip(design, mpg, strict=True)]
    correlation = dot(residual_weight, residual_mpg) / math.sqrt(
        dot(residual_weight, residual_weight) * dot(residual_mpg, residual_mpg))
    return [{"partial_correlation": correlation}]


def logistic(rows):
    rows = [row for row in rows if row["cyl"] in {"4", "8"} and row["hp"]]
    targets = [int(row["cyl"] == "8") for row in rows]
    data = [[1, float(row["weight"]) / 1000, float(row["hp"]) / 100] for row in rows]
    beta = [0.0] * len(data[0])
    cols = list(zip(*data, strict=True))
    for _ in range(20):
        p = [1 / (1 + math.exp(-dot(row, beta))) for row in data]
        residual = [a - b for a, b in zip(targets, p, strict=True)]
        weights = [value * (1 - value) for value in p]
        score = [dot(col, residual) - (beta[i] if i > 0 else 0) for i, col in enumerate(cols)]
        information = [[dot([w * a for w, a in zip(weights, left, strict=True)], right)
                        + (1 if i == j and i > 0 else 0)
                        for j, right in enumerate(cols)] for i, left in enumerate(cols)]
        step, _ = linear_system(information, score)
        beta = [x + delta for x, delta in zip(beta, step, strict=True)]
    return [{"term": term, "coefficient": value}
            for term, value in zip(("intercept", "weight", "hp"), beta, strict=True)]


def quantile_lad(rows):
    selected = [(float(row["weight"]) / 1000, float(row["mpg"])) for row in rows if row["cyl"] == "6"]
    points = selected
    candidates = []
    for (x, y), (u, v) in combinations(points, 2):
        if x == u:
            continue
        slope = (v-y) / (u-x)
        intercept = y - slope*x
        loss = math.fsum(abs(observed - intercept - slope*weight) for weight, observed in points)
        candidates.append((loss, intercept, slope))
    loss, intercept, slope = min(candidates, key=lambda row: (round(row[0], 10), row[1], row[2]))
    return [{"intercept": intercept, "slope": slope, "sum_absolute_errors": loss}]


def wls_mpg(rows):
    result = []
    for code in sorted({row["origin"] for row in rows}):
        points = [(float(row["weight"]) / 1000, float(row["mpg"])) for row in rows if row["origin"] == code]
        weights = [1 / weight**2 for weight, _ in points]
        design = [(1, weight) for weight, _ in points]
        observed = [mpg for _, mpg in points]
        beta, _ = weighted_model(design, observed, weights)
        result.append({"origin": code, "intercept": beta[0], "slope": beta[1]})
    return result


def cochran_mantel_haenszel(rows):
    contingency = Counter((row["yr"], row["origin"] == "1", float(row["mpg"]) >= 24) for row in rows)
    year_values = sorted({row["yr"] for row in rows})
    numerator = denominator = 0.0
    for year in year_values:
        a, b, c, d = (contingency[year, origin, high] for origin, high
                       in ((True, True), (True, False), (False, True), (False, False)))
        n = a+b+c+d
        numerator += a*d/n
        denominator += b*c/n
    return [{"common_mantel_haenszel_odds_ratio": numerator / denominator}]


def white_test(rows):
    x, y = zip(*[(float(row["weight"]) / 1000, float(row["mpg"])) for row in rows], strict=True)
    design = [(1, value) for value in x]
    beta = coefficients(design, y)
    squared = [(observed - dot(row, beta))**2 for row, observed in zip(design, y, strict=True)]
    expanded = [(1, value, value**2) for value in x]
    fitted = coefficients(expanded, squared)
    variation = math.fsum((value - mean(squared))**2 for value in squared)
    return [{"lm": len(x) * (1 - squared_errors(expanded, squared, fitted) / variation),
             "df": len(expanded[0]) - 1}]


def deming(groups):
    result = []
    for name, points in groups.items():
        (x_bar, y_bar), sums = centers_and_scatter(points)
        xx, xy, yy = sums[0][0], sums[0][1], sums[1][1]
        rc = yy - xx
        beta = (rc + math.hypot(rc, 2*xy))/(2*xy)
        result.append({"series": name, "slope": beta, "intercept": y_bar - beta*x_bar})
    return result


def loess(groups):
    output = []
    for name, points in groups.items():
        for x0 in sorted({x for x, _ in points}):
            distances = [abs(x-x0) for x, _ in points]
            radius = sorted(distances)[6]
            weights = [(1-(d/radius)**3)**3 if d < radius else 0 for d in distances] if radius else [
                float(d == 0) for d in distances]
            gain = sum(weights)
            if len({x for (x, _), w in zip(points, weights, strict=True) if w}) < 2:
                fitted = dot([y for _, y in points], weights) / gain
            else:
                beta, _ = weighted_model([(1, x-x0) for x, _ in points], [y for _, y in points], weights)
                fitted = beta[0]
            output.append({"series": name, "x": x0, "fitted": fitted})
    return output


def maximum_consensus(groups):
    result = []
    for name, points in groups.items():
        candidates = []
        for i, j in combinations(range(len(points)), 2):
            x, y = points[i]
            u, v = points[j]
            if x != u:
                slope = (v-y)/(u-x)
                intercept = y-slope*x
                errors = [observed - (slope*predictor + intercept) for predictor, observed in points]
                inliers = [error for error in errors if abs(error) <= 0.35 + 1e-12]
                candidates.append((-len(inliers), round(dot(inliers, inliers), 10), i, j))
        count, _, i, j = min(candidates)
        a, b = points[i], points[j]
        slope = (b[1]-a[1]) / (b[0]-a[0])
        result.append({"series": name, "first_observation": i+1, "second_observation": j+1,
                       "inliers": -count, "slope": slope})
    return result



IRIS = {
    "anderson_darling_fitted_normal": anderson_darling,
    "double_centered_distance_dependence": distance_dependence,
    "oracle_approximating_covariance_shrinkage": oracle_approximating_shrinkage,
    "multivariate_pillai_trace": pillai_trace,
    "full_covariance_quadratic_discriminant": qda,
    "paired_wilcoxon_signed_ranks": wilcoxon_paired,
    "median_centered_kernel_skewness": medcouple,
    "mardia_multivariate_kurtosis": mardia,
    "covariance_homogeneity_box_m": box_m,
    "one_factor_correlation_tetrads": tetrads,
}
MPG = {
    "pearson_contingency_independence": chisquare_cylinder_origin,
    "ridge_fuel_economy_calibration": ridge_fuel,
    "continuous_hinge_with_covariate": hinge_fuel,
    "hc3_regression_sandwich": heteroscedastic_sandwich,
    "gaussian_model_small_sample_aicc": aicc,
    "partial_correlation_residualization": partial_mpg,
    "penalized_logistic_likelihood": logistic,
    "least_absolute_deviations_line": quantile_lad,
    "weighted_least_squares_precision_model": wls_mpg,
    "stratified_mantel_haenszel_common_odds": cochran_mantel_haenszel,
    "white_auxiliary_lagrange_multiplier": white_test,
}
QUARTET = {
    "deming_equal_error_calibration": deming,
    "local_tricube_regression": loess,
    "maximum_consensus_pairwise_lines": maximum_consensus,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    with Path("benchmark/datasets/multivariate.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if method in IRIS:
        result = IRIS[method](group_iris(rows))
    elif method in MPG:
        result = MPG[method](rows)
    else:
        groups = {name: [(float(row["x"]), float(row["y"])) for row in rows if row["dataset"] == name]
                  for name in sorted({row["dataset"] for row in rows})}
        result = QUARTET[method](groups)
    path = Path("pred_results/result.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
