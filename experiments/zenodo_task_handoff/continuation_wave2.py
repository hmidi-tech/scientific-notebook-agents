"""Independent calculations for a second batch of notebook-derived tasks."""

import math
from collections import defaultdict
from itertools import combinations, pairwise
from statistics import linear_regression, mean

ICA = "task_zenodo_957_mardia_multivariate_kurtosis"
STOCK = "task_zenodo_20475_two_regime_gaussian_forward_filter"
ROUTES = "task_zenodo_20492_airport_planar_hull_extent"
MPG = "task_zenodo_936_hc3_regression_sandwich"
STOCK_FILE = "benchmark/datasets/temporal_models.csv"
IRIS_FILE = "benchmark/datasets/multivariate.csv"
CASES = {
    "fixed_hmm_viterbi_joint_path": (
        STOCK,
        STOCK_FILE,
        "For each ticker, sort by date and compute log returns from adjusted_close, retaining "
        "the last 120 returns. Use a two-state HMM with zero-mean Gaussian emission standard "
        "deviations 0.008 and 0.028, initial probabilities both 0.5, and transition matrix "
        "[[0.97,0.03],[0.15,0.85]] in lower-then-higher-volatility order. Decode the "
        "maximum joint-probability state path over the full 120-return sequence. "
        "Return ticker, high_sessions (states of high volatility), switches, and log_joint "
        "(natural log of the joint density of the path and observations), sorted by ticker.",
        "NetworkX shortest paths on a layered graph with nonnegative normalized log costs.",
    ),
    "dynamic_time_warping_return_alignment": (
        STOCK,
        STOCK_FILE,
        "Keep only dates common to all tickers. Compute log returns across consecutive common "
        "dates and retain the last 48 per ticker. For each pair of tickers, compute the DTW "
        "alignment cost. A path starts at (0,0), ends at (47,47), stays within |i-j|<=5, "
        "and moves by (1,0), (0,1), or (1,1). Sum (r_i - s_j)^2 over all path points, "
        "including both endpoints, and minimize over valid paths. Return first, second, "
        "and cost, sorted alphabetically by the two ticker fields.",
        "NetworkX Dijkstra distances on a diagonal-band directed grid.",
    ),
    "split_conformal_mpg_interval": (
        MPG,
        IRIS_FILE,
        "Preserve file row order, numbered from zero. Fit an OLS line with intercept "
        "for MPG on weight using rows with index mod 3 equal to 0. On the calibration rows "
        "(mod 3 equal to 1), sort absolute residuals and choose the ceil(0.90*(n_cal+1))-th "
        "value with one-based rank. For the test rows (mod 3 equal to 2), use fitted MPG plus "
        "or minus this common radius. Return calibration_size, test_size, radius, "
        "and covered (number of test observations inside closed intervals).",
        "NumPy QR least squares and order statistic by in-place partition.",
    ),
    "henze_zirkler_multivariate_normality": (
        ICA,
        IRIS_FILE,
        "Separate flowers by species. Within each species use all four measurements in "
        "listed column order. Let n be species size, p=4 and S the sample covariance with "
        "denominator n. Let D_ij be squared Mahalanobis distance between observations i "
        "and j using S, and D_i the squared Mahalanobis distance from i to the species "
        "mean. Set b=(1/sqrt(2))*((2p+1)*n/4)^(1/(p+4)). Compute HZ as n times "
        "the mean of exp(-b² D_ij/2) over all n² ordered pairs, minus "
        "2*(1+b²)^(-p/2) times the mean of exp(-b² D_i/(2*(1+b²))), plus "
        "(1+2*b²)^(-p/2), with all three terms inside the multiplication by n. "
        "Return species and hz in species order.",
        "Cholesky whitening followed by SciPy pairwise Euclidean distances.",
    ),
    "moran_airport_elevation_autocorrelation": (
        ROUTES,
        "benchmark/datasets/geographic.csv",
        "Extract one elevation and position per airport code from both endpoint fields. "
        "Map latitude and longitude in degrees to unit-sphere Cartesian coordinates. "
        "For each airport select its eight nearest other airports by Euclidean chord "
        "distance (ties by airport code). Form a symmetric binary weight matrix W with "
        "zero diagonal and W_ij=1 if either selects the other. Center elevations over all "
        "airports. Return airports, undirected_edges, and Moran's I as n/sum(W) times "
        "the sum of W_ij z_i z_j over ordered pairs divided by sum(z_i²). Use key moran_i.",
        "SciPy dense pairwise distances and NumPy quadratic form.",
    ),
    "tukey_pairwise_studentized_ranges": (
        ICA,
        IRIS_FILE,
        "For each flower measurement compare every pair of species using Tukey-Kramer "
        "studentized ranges. Pool within-species squared errors from all three species "
        "about their own means, dividing by N minus the number of species. For each pair "
        "divide its absolute mean difference by sqrt(pooled_variance*(1/n1+1/n2)/2). "
        "Return measurement, first, second and q in lexicographic order of the first "
        "three fields. Include no p-values.",
        "SciPy Tukey HSD standard errors inferred by its symmetric confidence interval.",
    ),
}
DIVERSITY = {
    "fixed_hmm_viterbi_joint_path": "Decodes a joint state path via max-product.",
    "dynamic_time_warping_return_alignment": "Minimizes cost over a warped time axis.",
    "split_conformal_mpg_interval": "Uses held-out residual ranks for intervals.",
    "henze_zirkler_multivariate_normality": "Uses characteristic-function distance.",
    "moran_airport_elevation_autocorrelation": "Uses symmetric spatial weights.",
    "tukey_pairwise_studentized_ranges": "Uses pooled-variance studentized ranges.",
}
FEATURES = ("sepal_length", "sepal_width", "petal_length", "petal_width")
TRANSITION = ((0.97, 0.03), (0.15, 0.85))
SCALES = (0.008, 0.028)


def price_series(rows):
    groups = defaultdict(dict)
    for row in rows:
        groups[row["ticker"]][row["date"]] = float(row["adjusted_close"])
    return dict(sorted(groups.items()))


def returns(series, dates, count):
    return [math.log(series[b] / series[a]) for a, b in pairwise(dates[-count - 1 :])]


def emission(x, state):
    scale = SCALES[state]
    return -math.log(scale * math.sqrt(2 * math.pi)) - 0.5 * (x / scale) ** 2


def path_row(ticker, states, log_joint):
    return {
        "ticker": ticker,
        "high_sessions": sum(states),
        "switches": sum(i != j for i, j in pairwise(states)),
        "log_joint": log_joint,
    }


def viterbi(ticker, values):
    scores = [emission(values[0], state) - math.log(2) for state in (0, 1)]
    parents = []
    for value in values[1:]:
        next_scores = []
        step = []
        for j in (0, 1):
            options = [scores[i] + math.log(TRANSITION[i][j]) for i in (0, 1)]
            i = max(range(2), key=options.__getitem__)
            step.append(i)
            next_scores.append(options[i] + emission(value, j))
        scores = next_scores
        parents.append(step)
    state = max(range(2), key=scores.__getitem__)
    path, score = [state], scores[state]
    for step in reversed(parents):
        state = step[state]
        path.append(state)
    return path_row(ticker, path, score)


def return_blocks(rows):
    series = price_series(rows)
    dates = sorted(set.intersection(*(set(group) for group in series.values())))
    return {ticker: returns(group, dates, 48) for ticker, group in series.items()}


def warp_cost(x, y):
    grid = {(-1, -1): 0.0}
    for i, a in enumerate(x):
        for j in range(max(0, i - 5), min(len(y), i + 6)):
            prior = min(grid.get(key, math.inf) for key in ((i - 1, j), (i, j - 1), (i - 1, j - 1)))
            grid[i, j] = prior + (a - y[j]) ** 2
    return grid[len(x) - 1, len(y) - 1]


def conformal(rows):
    x = [float(row["weight"]) for row in rows]
    y = [float(row["mpg"]) for row in rows]
    slope, intercept = linear_regression(x[::3], y[::3])
    errors = [abs(a * slope + intercept - b) for a, b in zip(x, y, strict=True)]
    calibration = sorted(errors[1::3])
    test = errors[2::3]
    radius = calibration[math.ceil(0.90 * (len(calibration) + 1)) - 1]
    return [
        {
            "calibration_size": len(calibration),
            "test_size": len(test),
            "radius": radius,
            "covered": sum(value <= radius for value in test),
        }
    ]


def groups(rows):
    result = defaultdict(list)
    for row in rows:
        result[row["species"]].append([float(row[key]) for key in FEATURES])
    return dict(sorted(result.items()))


def covariance_inverse(samples):
    width = len(samples[0])
    cov = [[mean(row[i] * row[j] for row in samples) for j in range(width)] for i in range(width)]
    block = [row + [float(i == j) for j in range(width)] for i, row in enumerate(cov)]
    for i in range(width):
        divisor = block[i][i]
        block[i] = [value / divisor for value in block[i]]
        for j in range(width):
            if j != i:
                coefficient = block[j][i]
                block[j] = [a - coefficient * b for a, b in zip(block[j], block[i], strict=True)]
    return [row[width:] for row in block]


def squared_distance(x, inverse):
    return sum(x[i] * coef * x[j] for i, row in enumerate(inverse) for j, coef in enumerate(row))


def hz_value(n, beta, across, centered):
    return n * (across - 2 * (1 + beta) ** -2 * centered + (1 + 2 * beta) ** -2)


def hz_reference(rows):
    output = []
    for species, observations in groups(rows).items():
        n = len(observations)
        center = [mean(col) for col in zip(*observations, strict=True)]
        obs = [[x - y for x, y in zip(row, center, strict=True)] for row in observations]
        inverse = covariance_inverse(obs)
        beta = 0.5 * (9 * n / 4) ** 0.25
        across = (
            n
            + 2
            * sum(
                math.exp(
                    -beta
                    * squared_distance([u - v for u, v in zip(a, b, strict=True)], inverse)
                    / 2
                )
                for a, b in combinations(obs, 2)
            )
        ) / n**2
        middle = mean(
            math.exp(-beta * squared_distance(a, inverse) / (2 * (1 + beta))) for a in obs
        )
        output.append({"species": species, "hz": hz_value(n, beta, across, middle)})
    return output


def airport_coordinates(rows):
    result = {}
    for row in rows:
        for key in ("origin", "destination"):
            values = tuple(float(row[key + suffix]) for suffix in ("_lat", "_lon", "_alt_ft"))
            if result.setdefault(row[key], values) != values:
                raise ValueError("Inconsistent airport coordinates")
    return dict(sorted(result.items()))


def spatial_moran(rows):
    coordinates, z = [], []
    for lat, lon, elevation in airport_coordinates(rows).values():
        a, b = math.radians(lat), math.radians(lon)
        coordinates.append((math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)))
        z.append(elevation)
    n = len(z)
    center = mean(z)
    z = [value - center for value in z]
    edges = set()
    for i, source in enumerate(coordinates):
        order = sorted((math.dist(source, dest), j) for j, dest in enumerate(coordinates) if j != i)
        edges.update((min(i, j), max(i, j)) for _, j in order[:8])
    spatial_sum = math.fsum(z[i] * z[j] for i, j in sorted(edges))
    return [
        {
            "airports": n,
            "undirected_edges": len(edges),
            "moran_i": n * spatial_sum / (len(edges) * math.fsum(x * x for x in z)),
        }
    ]


def tukey(rows):
    observations = groups(rows)
    result = []
    for col, measurement in enumerate(FEATURES):
        values = {species: [x[col] for x in points] for species, points in observations.items()}
        averages = {species: mean(vals) for species, vals in values.items()}
        pool = sum((x - averages[species]) ** 2 for species, vals in values.items() for x in vals)
        pool /= len(rows) - len(values)
        for a, b in combinations(values, 2):
            error = math.sqrt(pool / 2 * (1 / len(values[a]) + 1 / len(values[b])))
            result.append(
                {
                    "measurement": measurement,
                    "first": a,
                    "second": b,
                    "q": abs(averages[a] - averages[b]) / error,
                }
            )
    return sorted(result, key=lambda row: (row["measurement"], row["first"], row["second"]))


def reference(method, rows):
    if method == "fixed_hmm_viterbi_joint_path":
        return [
            viterbi(ticker, returns(group, sorted(group), 120))
            for ticker, group in price_series(rows).items()
        ]
    if method == "dynamic_time_warping_return_alignment":
        blocks = return_blocks(rows)
        return [
            {"first": a, "second": b, "cost": warp_cost(blocks[a], blocks[b])}
            for a, b in combinations(blocks, 2)
        ]
    return {
        "split_conformal_mpg_interval": conformal,
        "henze_zirkler_multivariate_normality": hz_reference,
        "moran_airport_elevation_autocorrelation": spatial_moran,
        "tukey_pairwise_studentized_ranges": tukey,
    }[method](rows)


def oracle(method, rows):
    import networkx as nx
    import numpy as np
    from scipy.linalg import solve_triangular
    from scipy.spatial.distance import cdist, pdist
    from scipy.stats import norm, studentized_range, tukey_hsd

    if method == "fixed_hmm_viterbi_joint_path":
        output = []
        for ticker, group in price_series(rows).items():
            x = np.diff(np.log([group[day] for day in sorted(group)[-121:]]))
            density = norm.logpdf(x[:, None], scale=[0.008, 0.028])
            offsets = density.max(axis=1)
            cost = offsets[:, None] - density
            graph = nx.DiGraph()
            for j in (0, 1):
                graph.add_edge("start", (0, j), weight=float(cost[0, j] + math.log(2)))
                graph.add_edge((len(x) - 1, j), "end", weight=0.0)
            for t in range(1, len(x)):
                for i in (0, 1):
                    for j in (0, 1):
                        graph.add_edge(
                            (t - 1, i),
                            (t, j),
                            weight=float(cost[t, j] - math.log(TRANSITION[i][j])),
                        )
            score, path = nx.single_source_dijkstra(graph, "start", "end")
            output.append(
                path_row(ticker, [i for _, i in path[1:-1]], float(offsets.sum() - score))
            )
        return output
    if method == "dynamic_time_warping_return_alignment":
        blocks = return_blocks(rows)
        output = []
        for a, b in combinations(blocks, 2):
            x, y = blocks[a], blocks[b]
            distances = cdist(np.array(x)[:, None], np.array(y)[:, None], "sqeuclidean")
            graph = nx.DiGraph()
            graph.add_edge("start", (0, 0), weight=distances[0, 0])
            for i in range(len(x)):
                for j in range(max(0, i - 5), min(len(y), i + 6)):
                    for p, q in ((i + 1, j), (i, j + 1), (i + 1, j + 1)):
                        if p < len(x) and q < len(y) and abs(p - q) <= 5:
                            graph.add_edge((i, j), (p, q), weight=distances[p, q])
            cost = nx.shortest_path_length(
                graph, "start", (len(x) - 1, len(y) - 1), weight="weight"
            )
            output.append({"first": a, "second": b, "cost": float(cost)})
        return output
    if method == "split_conformal_mpg_interval":
        design = np.array([[1, float(row["weight"])] for row in rows])
        target = np.array([float(row["mpg"]) for row in rows])
        q, r = np.linalg.qr(design[::3])
        coef = np.linalg.solve(r, q.T @ target[::3])
        errors = np.abs(target - design @ coef)
        calibration, test = errors[1::3], errors[2::3]
        k = math.ceil(0.90 * (len(calibration) + 1)) - 1
        radius = np.partition(calibration, k)[k]
        return [
            {
                "calibration_size": len(calibration),
                "test_size": len(test),
                "radius": float(radius),
                "covered": int(np.count_nonzero(test <= np.nextafter(radius, np.inf))),
            }
        ]
    if method == "henze_zirkler_multivariate_normality":
        output = []
        for species, observations in groups(rows).items():
            n = len(observations)
            data = np.array(observations, dtype=float)
            whitened = solve_triangular(
                np.linalg.cholesky(np.cov(data, rowvar=False, bias=True)),
                (data - data.mean(axis=0)).T,
                lower=True,
            ).T
            beta = 0.5 * (9 * n / 4) ** 0.25
            across = (n + 2 * np.exp(-beta * pdist(whitened, "sqeuclidean") / 2).sum()) / n**2
            mid = np.exp(-beta * np.square(whitened).sum(axis=1) / (2 * (1 + beta))).mean()
            output.append({"species": species, "hz": float(hz_value(n, beta, across, mid))})
        return output
    if method == "moran_airport_elevation_autocorrelation":
        points = np.array(list(airport_coordinates(rows).values()))
        a, b = np.radians(points[:, :2]).T
        space = np.column_stack([np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)])
        dist = cdist(space, space)
        np.fill_diagonal(dist, np.inf)
        n = len(points)
        weights = np.zeros((n, n), dtype=int)
        weights[np.arange(n)[:, None], np.argsort(dist, axis=1, kind="stable")[:, :8]] = 1
        weights = np.maximum(weights, weights.T)
        z = points[:, 2] - points[:, 2].mean()
        return [
            {
                "airports": n,
                "undirected_edges": int(weights.sum()) // 2,
                "moran_i": float(n * (z @ weights @ z) / (weights.sum() * (z @ z))),
            }
        ]
    result = []
    grouped = groups(rows)
    for col, measurement in enumerate(FEATURES):
        samples = [np.array(points)[:, col] for points in grouped.values()]
        obj = tukey_hsd(*samples)
        ci = obj.confidence_interval(0.95)
        critical = studentized_range.ppf(0.95, len(samples), len(rows) - len(samples))
        for i, j in combinations(range(len(samples)), 2):
            error = (ci.high[i, j] - obj.statistic[i, j]) / critical
            result.append(
                {
                    "measurement": measurement,
                    "first": list(grouped)[i],
                    "second": list(grouped)[j],
                    "q": abs(float(obj.statistic[i, j] / error)),
                }
            )
    return sorted(result, key=lambda row: (row["measurement"], row["first"], row["second"]))
