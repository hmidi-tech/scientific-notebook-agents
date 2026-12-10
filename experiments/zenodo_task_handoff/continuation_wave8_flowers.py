"""Instance-based, mixture and factorization methods on the published iris table."""

from math import atan2, cos, dist, exp, fsum, log, pi, sin, sqrt

FEATURES = ("sepal_length", "sepal_width", "petal_length", "petal_width")
_ANCHOR = "task_zenodo_3431_petal_width_gaussian_kde"
_SECOND = "task_zenodo_20467_median_levene"
_DATA = "benchmark/datasets/observations.csv"
_ORDER = "Use rows in file order and number them from 1. "

CASES = {
    "relief_nearest_hit_miss_weights": (
        _ANCHOR,
        _DATA,
        _ORDER + "Compute Relief feature weights for species from the four measurements. Divide "
        "each absolute feature difference by that feature's range over all rows. The distance "
        "between rows is the sum of these four scaled differences, rounded to 12 decimals "
        "before comparison. For each row take its nearest other row of the same species and "
        "its nearest row in each other species, breaking ties by the smaller row number. Each "
        "feature weight is the mean over rows of minus the scaled hit difference plus, for "
        "each other species c, P(c)/(1-P(own species)) times the scaled miss difference, where "
        "P is the species share. Return feature and weight, in the order sepal_length, "
        "sepal_width, petal_length, petal_width.",
        "NumPy distance matrix with masked nearest-neighbor selection.",
    ),
    "local_outlier_factor_density_ratio": (
        _ANCHOR,
        _DATA,
        _ORDER + "Compute the local outlier factor with k=10 on the four raw measurements "
        "using Euclidean distances rounded to 12 decimals. The k-distance of a row is its "
        "10th smallest distance to the other rows; its neighborhood holds every other row "
        "within that distance, ties included. Reachability distance from p to o is the larger "
        "of the k-distance of o and the distance between them. Local reachability density is "
        "the neighborhood size divided by the summed reachability distances, and the factor is "
        "the mean neighbor density divided by the row's density. Return the five largest as "
        "row and lof, by decreasing factor (compare after rounding to 12 decimals), ties by row.",
        "NumPy sorted distance matrix and vectorized reachability ratios.",
    ),
    "condensed_nearest_neighbor_prototype_set": (
        _ANCHOR,
        _DATA,
        _ORDER + "Build Hart's condensed nearest-neighbor prototype set on the four raw "
        "measurements. Start with row 1. Scan all rows in order; add a row not yet stored when "
        "its nearest stored row (Euclidean distance rounded to 12 decimals, ties by smaller "
        "row number) has another species. Repeat full scans until one adds nothing. Return one "
        "row per species in alphabetical order with species, prototypes (count stored) and "
        "first_row (smallest stored row number).",
        "NumPy implementation with a boolean membership mask.",
    ),
    "two_nearest_neighbor_intrinsic_dimension": (
        _ANCHOR,
        _DATA,
        "Estimate intrinsic dimension with the two-nearest-neighbor maximum likelihood "
        "estimator on the four measurements. First keep one copy of each distinct measurement "
        "vector. For each point let r1 and r2 be its nearest and second nearest Euclidean "
        "distances to other points. Return one row with unique_points and dimension, equal to "
        "the number of points divided by the sum of log(r2/r1).",
        "SciPy cKDTree neighbor queries.",
    ),
    "two_component_gaussian_mixture_em": (
        _ANCHOR,
        _DATA,
        "Fit a two-component Gaussian mixture to petal_length by expectation maximization. "
        "Initialize the means at the minimum and maximum, both variances at the population "
        "variance of all values, and both weights at 0.5. Run exactly 100 iterations of "
        "responsibilities followed by weighted maximum likelihood updates (variances divide by "
        "the effective component count and use the updated mean). Return two rows ordered by "
        "increasing mean with component (1 or 2), weight, mean, variance and log_likelihood "
        "(natural log, under the final parameters, repeated on both rows).",
        "NumPy vectorized EM with SciPy normal densities.",
    ),
    "multiplicative_update_nonnegative_factorization": (
        _ANCHOR,
        _DATA,
        _ORDER + "Factor the 150 by 4 measurement matrix V into nonnegative W (rows by 2) and "
        "H (2 by 4) with Lee-Seung updates for squared Frobenius error. With zero-based row i "
        "and component k, start W[i][k] at 1 if i mod 2 equals k and 0.5 otherwise. Start "
        "H[0][j]=1 and H[1][j]=(j+1)/4 for zero-based feature j. Run exactly 50 iterations, "
        "each updating H <- H*(W'V)/(W'WH) elementwise and then W <- W*(VH')/(WHH') using the "
        "new H. Return eight rows ordered by component (1, 2) then feature with component, "
        "feature, loading (H entry divided by its row sum) and frobenius_error (norm of V-WH, "
        "repeated).",
        "NumPy matrix multiplicative updates.",
    ),
    "varimax_rotated_principal_loadings": (
        _SECOND,
        _DATA,
        "Take the correlation matrix of the four measurements. Form loadings from its two "
        "largest eigenpairs, each eigenvector times the square root of its eigenvalue. Apply "
        "the orthogonal rotation that maximizes the raw varimax criterion (the sum over both "
        "factors of the variance of squared loadings), without Kaiser normalization. Order the "
        "factors by decreasing sum of squared loadings and flip each so its largest absolute "
        "loading is positive. Return feature, factor1 and factor2 in the order sepal_length, "
        "sepal_width, petal_length, petal_width.",
        "NumPy eigendecomposition and iterative SVD varimax rotation.",
    ),
}
DIVERSITY = {
    "relief_nearest_hit_miss_weights": "Supervised feature relevance from nearest hits and misses.",
    "local_outlier_factor_density_ratio": "Anomaly score from ratios of local densities.",
    "condensed_nearest_neighbor_prototype_set": "Selects a consistent prototype subset.",
    "two_nearest_neighbor_intrinsic_dimension": "Estimates manifold dimension from distances.",
    "two_component_gaussian_mixture_em": "Latent-class density estimation by EM.",
    "multiplicative_update_nonnegative_factorization": "Parts-based nonnegative factorization.",
    "varimax_rotated_principal_loadings": "Rotates factor loadings toward simple structure.",
}


def _matrix(rows):
    return [[float(row[f]) for f in FEATURES] for row in rows], [row["species"] for row in rows]


def _relief(rows):
    x, y = _matrix(rows)
    n = len(x)
    spans = [max(c) - min(c) for c in zip(*x, strict=True)]
    share = {s: y.count(s) / n for s in set(y)}
    totals = [[] for _ in FEATURES]

    def delta(i, j, f):
        return abs(x[i][f] - x[j][f]) / spans[f]

    for i in range(n):
        keys = [round(fsum(delta(i, j, f) for f in range(4)), 12) for j in range(n)]
        for species in sorted(share):
            j = min((keys[j], j) for j in range(n) if j != i and y[j] == species)[1]
            factor = -1.0 if species == y[i] else share[species] / (1 - share[y[i]])
            for f in range(4):
                totals[f].append(factor * delta(i, j, f))
    return [{"feature": name, "weight": fsum(totals[f]) / n} for f, name in enumerate(FEATURES)]


def _lof(rows):
    x, _ = _matrix(rows)
    n = len(x)
    d = [[round(dist(a, b), 12) for b in x] for a in x]
    kd = [sorted(d[i][j] for j in range(n) if j != i)[9] for i in range(n)]
    hood = [[j for j in range(n) if j != i and d[i][j] <= kd[i]] for i in range(n)]
    lrd = [len(hood[i]) / fsum(max(kd[j], d[i][j]) for j in hood[i]) for i in range(n)]
    lof = [fsum(lrd[j] for j in hood[i]) / len(hood[i]) / lrd[i] for i in range(n)]
    order = sorted(range(n), key=lambda i: (-round(lof[i], 12), i))[:5]
    return [{"row": i + 1, "lof": lof[i]} for i in order]


def _condensed(rows):
    x, y = _matrix(rows)
    store = [0]
    changed = True
    while changed:
        changed = False
        for i in range(len(x)):
            if i in store:
                continue
            nearest = min((round(dist(x[i], x[j]), 12), j) for j in store)[1]
            if y[nearest] != y[i]:
                store.append(i)
                changed = True
    return [
        {
            "species": s,
            "prototypes": sum(y[j] == s for j in store),
            "first_row": min(j for j in store if y[j] == s) + 1,
        }
        for s in sorted(set(y))
    ]


def _two_nn(rows):
    x = [list(p) for p in dict.fromkeys(tuple(p) for p in _matrix(rows)[0])]
    logs = []
    for i, a in enumerate(x):
        r1, r2 = sorted(dist(a, b) for j, b in enumerate(x) if j != i)[:2]
        logs.append(log(r2 / r1))
    return [{"unique_points": len(x), "dimension": len(x) / fsum(logs)}]


def _mixture(rows):
    values = [float(row["petal_length"]) for row in rows]
    n = len(values)
    center = fsum(values) / n
    spread = fsum((v - center) ** 2 for v in values) / n
    mean, var, weight = [min(values), max(values)], [spread, spread], [0.5, 0.5]

    def densities(v):
        return [
            weight[k] * exp(-((v - mean[k]) ** 2) / (2 * var[k])) / sqrt(2 * pi * var[k])
            for k in (0, 1)
        ]

    for _ in range(100):
        resp = []
        for v in values:
            d = densities(v)
            resp.append([part / (d[0] + d[1]) for part in d])
        for k in (0, 1):
            total = fsum(r[k] for r in resp)
            mean[k] = fsum(r[k] * v for r, v in zip(resp, values, strict=True)) / total
            var[k] = fsum(r[k] * (v - mean[k]) ** 2 for r, v in zip(resp, values, strict=True))
            var[k] /= total
            weight[k] = total / n
    likelihood = fsum(log(sum(densities(v))) for v in values)
    order = sorted((0, 1), key=mean.__getitem__)
    return [
        {
            "component": c + 1,
            "weight": weight[k],
            "mean": mean[k],
            "variance": var[k],
            "log_likelihood": likelihood,
        }
        for c, k in enumerate(order)
    ]


def _product(a, b):
    columns = list(zip(*b, strict=True))
    return [[fsum(p * q for p, q in zip(row, col, strict=True)) for col in columns] for row in a]


def _transpose(a):
    return [list(col) for col in zip(*a, strict=True)]


def _factorization(rows):
    v, _ = _matrix(rows)
    w = [[1.0 if i % 2 == k else 0.5 for k in range(2)] for i in range(len(v))]
    h = [[1.0] * 4, [(j + 1) / 4 for j in range(4)]]
    for _ in range(50):
        top = _product(_transpose(w), v)
        bottom = _product(_product(_transpose(w), w), h)
        h = [[h[k][j] * top[k][j] / bottom[k][j] for j in range(4)] for k in range(2)]
        top = _product(v, _transpose(h))
        bottom = _product(w, _product(h, _transpose(h)))
        w = [[w[i][k] * top[i][k] / bottom[i][k] for k in range(2)] for i in range(len(v))]
    approx = _product(w, h)
    error = sqrt(fsum((v[i][j] - approx[i][j]) ** 2 for i in range(len(v)) for j in range(4)))
    return [
        {
            "component": k + 1,
            "feature": name,
            "loading": h[k][j] / fsum(h[k]),
            "frobenius_error": error,
        }
        for k in range(2)
        for j, name in enumerate(FEATURES)
    ]


def _jacobi(matrix):
    a = [list(row) for row in matrix]
    n = len(a)
    v = [[float(i == j) for j in range(n)] for i in range(n)]
    for _ in range(100):
        for p in range(n):
            for q in range(p + 1, n):
                if abs(a[p][q]) < 1e-15:
                    continue
                angle = 0.5 * atan2(2 * a[p][q], a[q][q] - a[p][p])
                c, s = cos(angle), sin(angle)
                for k in range(n):
                    a[k][p], a[k][q] = c * a[k][p] - s * a[k][q], s * a[k][p] + c * a[k][q]
                    v[k][p], v[k][q] = c * v[k][p] - s * v[k][q], s * v[k][p] + c * v[k][q]
                for k in range(n):
                    a[p][k], a[q][k] = c * a[p][k] - s * a[q][k], s * a[p][k] + c * a[q][k]
    return sorted(((a[i][i], [v[k][i] for k in range(n)]) for i in range(n)), reverse=True)


def _loading_rows(first, second):
    columns = sorted((first, second), key=lambda c: -fsum(x * x for x in c))
    columns = [[-x for x in c] if max(c, key=abs) < 0 else c for c in columns]
    return [
        {"feature": name, "factor1": float(columns[0][j]), "factor2": float(columns[1][j])}
        for j, name in enumerate(FEATURES)
    ]


def _varimax(rows):
    x, _ = _matrix(rows)
    n = len(x)
    z = []
    for column in zip(*x, strict=True):
        center = fsum(column) / n
        scale = sqrt(fsum((v - center) ** 2 for v in column))
        z.append([(v - center) / scale for v in column])
    correlation = _product(z, _transpose(z))
    pairs = _jacobi(correlation)[:2]
    a, b = ([sqrt(value) * e for e in vector] for value, vector in pairs)
    u = [p * p - q * q for p, q in zip(a, b, strict=True)]
    v = [2 * p * q for p, q in zip(a, b, strict=True)]
    su, sv = fsum(u), fsum(v)
    c = fsum(p * p - q * q for p, q in zip(u, v, strict=True))
    d = 2 * fsum(p * q for p, q in zip(u, v, strict=True))
    phi = atan2(d - 2 * su * sv / 4, c - (su * su - sv * sv) / 4) / 4
    first = [p * cos(phi) + q * sin(phi) for p, q in zip(a, b, strict=True)]
    second = [-p * sin(phi) + q * cos(phi) for p, q in zip(a, b, strict=True)]
    return _loading_rows(first, second)


def reference(method, rows):
    """Calculate the result using only the Python standard library."""
    return {
        "relief_nearest_hit_miss_weights": _relief,
        "local_outlier_factor_density_ratio": _lof,
        "condensed_nearest_neighbor_prototype_set": _condensed,
        "two_nearest_neighbor_intrinsic_dimension": _two_nn,
        "two_component_gaussian_mixture_em": _mixture,
        "multiplicative_update_nonnegative_factorization": _factorization,
        "varimax_rotated_principal_loadings": _varimax,
    }[method](rows)


def _relief_oracle(x, y):
    import numpy as np

    scaled = x / np.ptp(x, axis=0)
    distance = np.round(np.abs(scaled[:, None] - scaled[None]).sum(axis=2), 12)
    np.fill_diagonal(distance, np.inf)
    total = np.zeros(4)
    names, counts = np.unique(y, return_counts=True)
    share = dict(zip(names, counts / len(y), strict=True))
    for i in range(len(y)):
        for name in names:
            j = np.where(y == name, distance[i], np.inf).argmin()
            factor = -1 if name == y[i] else share[name] / (1 - share[y[i]])
            total += factor * np.abs(scaled[i] - scaled[j])
    return [
        {"feature": f, "weight": float(v / len(y))} for f, v in zip(FEATURES, total, strict=True)
    ]


def _lof_oracle(x, y):
    import numpy as np

    d = np.round(np.linalg.norm(x[:, None] - x[None], axis=2), 12)
    np.fill_diagonal(d, np.inf)
    kd = np.sort(d, axis=1)[:, 9]
    mask = d <= kd[:, None]
    reach = np.maximum(d, kd[None, :])
    lrd = mask.sum(1) / np.where(mask, reach, 0).sum(1)
    lof = (mask @ lrd) / mask.sum(1) / lrd
    order = np.lexsort((np.arange(len(x)), -np.round(lof, 12)))[:5]
    return [{"row": int(i) + 1, "lof": float(lof[i])} for i in order]


def _condensed_oracle(x, y):
    import numpy as np

    stored = np.zeros(len(x), bool)
    stored[0] = True
    while True:
        before = stored.sum()
        for i in np.arange(len(x)):
            if not stored[i]:
                index = np.flatnonzero(stored)
                d = np.round(np.linalg.norm(x[index] - x[i], axis=1), 12)
                stored[i] = y[index[d.argmin()]] != y[i]
        if stored.sum() == before:
            break
    return [
        {
            "species": str(s),
            "prototypes": int((stored & (y == s)).sum()),
            "first_row": int(np.flatnonzero(stored & (y == s))[0]) + 1,
        }
        for s in np.unique(y)
    ]


def _two_nn_oracle(x, y):
    import numpy as np
    from scipy.spatial import cKDTree

    points = np.unique(x, axis=0)
    d, _ = cKDTree(points).query(points, k=3)
    return [
        {
            "unique_points": len(points),
            "dimension": float(len(points) / np.log(d[:, 2] / d[:, 1]).sum()),
        }
    ]


def _mixture_oracle(x, y):
    import numpy as np
    from scipy.stats import norm

    v = x[:, 2]
    mean = np.array([v.min(), v.max()])
    var = np.full(2, v.var())
    weight = np.full(2, 0.5)
    for _ in range(100):
        d = weight * norm.pdf(v[:, None], mean, np.sqrt(var))
        r = d / d.sum(1, keepdims=True)
        total = r.sum(0)
        mean = r.T @ v / total
        var = (r * (v[:, None] - mean) ** 2).sum(0) / total
        weight = total / len(v)
    likelihood = float(np.log((weight * norm.pdf(v[:, None], mean, np.sqrt(var))).sum(1)).sum())
    return [
        {
            "component": c + 1,
            "weight": float(weight[k]),
            "mean": float(mean[k]),
            "variance": float(var[k]),
            "log_likelihood": likelihood,
        }
        for c, k in enumerate(np.argsort(mean))
    ]


def _factorization_oracle(x, y):
    import numpy as np

    index = np.arange(len(x))
    w = np.where(index[:, None] % 2 == np.arange(2), 1.0, 0.5)
    h = np.vstack([np.ones(4), np.arange(1, 5) / 4])
    for _ in range(50):
        h *= (w.T @ x) / (w.T @ w @ h)
        w *= (x @ h.T) / (w @ h @ h.T)
    error = float(np.linalg.norm(x - w @ h))
    return [
        {
            "component": k + 1,
            "feature": f,
            "loading": float(h[k, j] / h[k].sum()),
            "frobenius_error": error,
        }
        for k in range(2)
        for j, f in enumerate(FEATURES)
    ]


def _varimax_oracle(x, y):
    import numpy as np

    values, vectors = np.linalg.eigh(np.corrcoef(x.T))
    loadings = vectors[:, [3, 2]] * np.sqrt(values[[3, 2]])
    rotation = np.eye(2)
    for _ in range(2000):
        current = loadings @ rotation
        target = current**3 - current * (current**2).sum(0) / 4
        u, _, vt = np.linalg.svd(loadings.T @ target)
        rotation = u @ vt
    result = loadings @ rotation
    return _loading_rows(list(result[:, 0]), list(result[:, 1]))


def oracle(method, rows):
    """Run the second calculation written by the same curator with other algorithms."""
    import numpy as np

    x, y = _matrix(rows)
    return {
        "relief_nearest_hit_miss_weights": _relief_oracle,
        "local_outlier_factor_density_ratio": _lof_oracle,
        "condensed_nearest_neighbor_prototype_set": _condensed_oracle,
        "two_nearest_neighbor_intrinsic_dimension": _two_nn_oracle,
        "two_component_gaussian_mixture_em": _mixture_oracle,
        "multiplicative_update_nonnegative_factorization": _factorization_oracle,
        "varimax_rotated_principal_loadings": _varimax_oracle,
    }[method](np.array(x), np.array(y))
