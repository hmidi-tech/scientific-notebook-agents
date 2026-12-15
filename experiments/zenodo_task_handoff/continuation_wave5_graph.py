"""County labor-force estimation, calibration, and marginal diagnostics."""

from collections import defaultdict
from math import exp, fsum, log, sqrt

_BLS = "task_zenodo_24599_hamilton_labor_apportionment"
_PANEL = "task_zenodo_20441_accounting_balance"
_WILSON = "task_zenodo_20474_wilson_pooled_binomial_interval"
_STATES = tuple("06 12 13 17 36 39 42 48".split())
_CUTS = (10000, 50000, 200000)
_BANDWIDTHS = (0.15, 0.30, 0.60, 1.20)
_SCOPE = "Use county rows with year 2009 and positive civilian_labor_force. "
_SELECTED = "Use state codes 06, 12, 13, 17, 36, 39, 42, and 48. "
_BINS = "Bin labor-force size into <10000, 10000–49999, 50000–199999, and >=200000 (indices 0–3). "
_OUTPUT = " Write a JSON array with exactly the specified keys to pred_results/result.json."


def _case(anchor, filename, question, rationale):
    return (
        anchor,
        f"benchmark/datasets/{filename}",
        f"Read {filename}. " + _SCOPE + question + _OUTPUT,
        rationale,
    )


CASES = {
    "county_three_way_loglinear_ipf": _case(
        _BLS,
        "geographic.csv",
        _SELECTED
        + _BINS
        + "Build a state × size-band × employment-status table from the labor-force totals "
        "and unemployment counts, with employed defined as labor force minus unemployed. "
        "Fit the hierarchical loglinear model containing all two-way interactions and "
        "no three-way interaction. Fitted positive counts must have exactly the observed "
        "two-way margins. Return state, size_band, observed_unemployed, and fitted_unemployed "
        "in ascending state and size_band order.",
        "SciPy solves the Poisson loglinear score equations using an identifiable design matrix.",
    ),
    "county_kernel_regression_bandwidth_cv": _case(
        _BLS,
        "geographic.csv",
        _SELECTED
        + "For each state, regress county unemployment fraction on the natural log of county "
        "labor force via Gaussian kernel averaging, weighing counties equally before applying "
        "the kernel. For each candidate bandwidth 0.15, 0.30, 0.60, and 1.20, predict every "
        "county with that county left out. The kernel weight for another county is "
        "exp(-0.5*(log-size difference/bandwidth)^2). Minimize the unweighted leave-one-out "
        "mean squared error; if tied, take the smallest bandwidth. Return state, counties, "
        "bandwidth, and cv_mse in state order.",
        "SciPy pairwise log-size distances and NumPy vectorized leave-one-out predictions.",
    ),
    "entropy_balanced_county_reweighting": _case(
        _WILSON,
        "geographic.csv",
        "Treat counties in California (state 06) and Texas (state 48) as equally weighted within "
        "each state before adjustment. Let x be natural-log labor force standardized by the "
        "California county mean and population standard deviation. Reweight California "
        "counties with positive weights summing to one, requiring the weighted California "
        "means of x and x² to equal the corresponding unweighted Texas means. Among these "
        "weights maximize Shannon entropy. Return one row with california_counties, "
        "texas_counties, effective_california_counties (1/sum of squared weights), "
        "adjusted_california_rate (weighted mean of county unemployment fractions), "
        "and texas_rate (unweighted mean of Texas county unemployment fractions).",
        "SciPy solves the moment equations for the normalized exponential-tilt weights.",
    ),
    "county_size_correspondence_analysis": _case(
        _PANEL,
        "panel.csv",
        _SELECTED
        + _BINS
        + "Build a state-by-size-band contingency table counting counties. In correspondence "
        "analysis let P be the table divided by its grand total and let r,c be row and column "
        "masses. Form Z=(P-r*cᵀ) divided elementwise by sqrt(r*cᵀ). Let v be a unit right "
        "singular vector for the largest singular value s. Return state and axis_contribution "
        "(the square of the state's entry of Z*v divided by s²) in state order.",
        "SciPy singular value decomposition of the standardized residual table.",
    ),
    "county_leave_state_out_brier_calibration": _case(
        _BLS,
        "geographic.csv",
        _BINS + "For each state code and size band, forecast unemployment probability using the "
        "pooled unemployment fraction from that band among all other state codes, rounded to "
        "the nearest whole percentage point with half-ties rounded up. Assign the resulting "
        "probability p to every labor-force member represented by the focal rows. Group "
        "by the resulting discrete p, letting N_g be group labor force, q_g its observed "
        "unemployment fraction, N total labor force and q the overall observed fraction. "
        "Return one row with forecast_groups (number of observed p values), labor_force (N), "
        "brier (mean squared error for the binary outcome), reliability "
        "(sum N_g/N*(p-q_g)^2), resolution (sum N_g/N*(q_g-q)^2), and "
        "uncertainty (q*(1-q)). Include all state codes present in the file.",
        "NumPy grouped counts and a direct Bernoulli Brier score.",
    ),
}
DIVERSITY = {
    "county_three_way_loglinear_ipf": "Fits an interaction model under three pairwise margins.",
    "county_kernel_regression_bandwidth_cv": "Selects a bandwidth using held-out errors.",
    "entropy_balanced_county_reweighting": "Reweights counties under exact moment constraints.",
    "county_size_correspondence_analysis": "Uses association axes of a two-way count table.",
    "county_leave_state_out_brier_calibration": "Decomposes out-of-state forecast skill.",
}


def _rows(rows):
    return sorted(
        (
            row["state"],
            row["fips"],
            int(row["civilian_labor_force"]),
            int(row["unemployed"]),
        )
        for row in rows
        if row["year"] == "2009" and int(row["civilian_labor_force"]) > 0
    )


def _band(n):
    return sum(n >= cut for cut in _CUTS)


def _table(rows):
    indices = {state: i for i, state in enumerate(_STATES)}
    observed = [[[0, 0] for _ in range(4)] for _ in _STATES]
    for state, _, n, u in rows:
        if state in indices:
            cell = observed[indices[state]][_band(n)]
            cell[0] += n - u
            cell[1] += u
    return observed


def _table_rows(observed, fitted):
    return [
        {
            "state": state,
            "size_band": size,
            "observed_unemployed": int(observed[i][size][1]),
            "fitted_unemployed": float(fitted[i][size][1]),
        }
        for i, state in enumerate(_STATES)
        for size in range(4)
    ]


def _ipf(rows):
    observed = _table(rows)
    cells = [(i, j, k) for i in range(len(_STATES)) for j in range(4) for k in range(2)]
    margins = []
    for dim1, dim2 in [(0, 1), (0, 2), (1, 2)]:
        grouped = defaultdict(list)
        for cell in cells:
            grouped[cell[dim1], cell[dim2]].append(cell)
        for coordinates in grouped.values():
            total = sum(observed[i][j][k] for i, j, k in coordinates)
            margins.append((coordinates, total))
    fitted = [[[1.0, 1.0] for _ in range(4)] for _ in _STATES]
    for _ in range(10000):
        largest = 0.0
        for coordinates, total in margins:
            actual = fsum(fitted[i][j][k] for i, j, k in coordinates)
            factor = total / actual
            largest = max(largest, abs(factor - 1))
            for i, j, k in coordinates:
                fitted[i][j][k] *= factor
        if largest < 1e-13:
            return _table_rows(observed, fitted)
    raise ValueError("Iterative proportional fitting did not converge")


def _groups(rows):
    groups = defaultdict(list)
    for state, _, n, u in rows:
        groups[state].append((log(n), u / n))
    return groups


def _bandwidth_row(state, size, errors):
    best = min(range(len(errors)), key=lambda i: (errors[i], _BANDWIDTHS[i]))
    return {
        "state": state,
        "counties": size,
        "bandwidth": _BANDWIDTHS[best],
        "cv_mse": float(errors[best]),
    }


def _kernel_cv(rows):
    groups = _groups(rows)
    result = []
    for state in _STATES:
        values = groups[state]
        errors = []
        for bandwidth in _BANDWIDTHS:
            errors_sq = []
            for i, (x, outcome) in enumerate(values):
                terms = [
                    (exp(-0.5 * ((x - z) / bandwidth) ** 2), y)
                    for j, (z, y) in enumerate(values)
                    if i != j
                ]
                predicted = fsum(w * y for w, y in terms) / fsum(w for w, _ in terms)
                errors_sq.append((predicted - outcome) ** 2)
            errors.append(fsum(errors_sq) / len(values))
        result.append(_bandwidth_row(state, len(values), errors))
    return result


def _balance_row(county_ca, county_tx, weights):
    return {
        "california_counties": len(county_ca),
        "texas_counties": len(county_tx),
        "effective_california_counties": 1 / fsum(w * w for w in weights),
        "adjusted_california_rate": fsum(
            w * outcome for w, (_, outcome) in zip(weights, county_ca, strict=True)
        ),
        "texas_rate": fsum(outcome for _, outcome in county_tx) / len(county_tx),
    }


def _balance(rows):
    groups = _groups(rows)
    ca, tx = groups["06"], groups["48"]
    center = fsum(x for x, _ in ca) / len(ca)
    scale = sqrt(fsum((x - center) ** 2 for x, _ in ca) / len(ca))

    def polynomials(values):
        x = [(x - center) / scale for x, _ in values]
        return [(z, z * z) for z in x]

    features = polynomials(ca)
    target = [fsum(col) / len(tx) for col in zip(*polynomials(tx), strict=True)]

    def objective(a, b):
        linear = [a * x + b * z for x, z in features]
        peak = max(linear)
        terms = [exp(x - peak) for x in linear]
        total = fsum(terms)
        return peak + log(total) - a * target[0] - b * target[1], [w / total for w in terms]

    a, b = 0.0, 0.0
    for _ in range(100):
        current, weights = objective(a, b)
        mean_x = fsum(w * x for w, (x, _) in zip(weights, features, strict=True))
        mean_z = fsum(w * z for w, (_, z) in zip(weights, features, strict=True))
        g, h = mean_x - target[0], mean_z - target[1]
        if max(abs(g), abs(h)) < 1e-11:
            return [_balance_row(ca, tx, weights)]
        a11 = fsum(w * (x - mean_x) ** 2 for w, (x, _) in zip(weights, features, strict=True))
        a12 = fsum(
            w * (x - mean_x) * (z - mean_z) for w, (x, z) in zip(weights, features, strict=True)
        )
        a22 = fsum(w * (z - mean_z) ** 2 for w, (_, z) in zip(weights, features, strict=True))
        det = a11 * a22 - a12 * a12
        delta_a, delta_b = (a22 * g - a12 * h) / det, (a11 * h - a12 * g) / det
        step = 1.0
        while objective(a - step * delta_a, b - step * delta_b)[0] > current + 1e-14:
            step *= 0.5
        a -= step * delta_a
        b -= step * delta_b
    raise ValueError("Entropy balancing did not converge")


def _county_sizes(rows):
    table = {state: [0] * 4 for state in _STATES}
    for state, _, n, _ in rows:
        if state in table:
            table[state][_band(n)] += 1
    return list(table.values())


def _ca_rows(contributions):
    return [
        {"state": s, "axis_contribution": float(value)}
        for s, value in zip(_STATES, contributions, strict=True)
    ]


def _correspondence(rows):
    table = _county_sizes(rows)
    grand_total = sum(map(sum, table))
    row_totals = [sum(row) for row in table]
    col_totals = [sum(col) for col in zip(*table, strict=True)]
    z = [
        [
            (obs * grand_total - row_totals[i] * col_totals[j])
            / (grand_total * sqrt(row_totals[i] * col_totals[j]))
            for j, obs in enumerate(row)
        ]
        for i, row in enumerate(table)
    ]
    cols = list(zip(*z, strict=True))
    strongest = max(range(len(cols)), key=lambda i: fsum(x * x for x in cols[i]))
    vector = [float(j == strongest) for j in range(len(cols))]
    for _ in range(1000):
        scores = [fsum(x * y for x, y in zip(row, vector, strict=True)) for row in z]
        update = [fsum(x * y for x, y in zip(col, scores, strict=True)) for col in cols]
        norm = sqrt(fsum(x * x for x in update))
        direction = [x / norm for x in update]
        if max(abs(a - b) for a, b in zip(vector, direction, strict=True)) < 1e-13:
            variance = fsum(x * x for x in scores)
            return _ca_rows(x * x / variance for x in scores)
        vector = direction
    raise ValueError("Correspondence analysis did not converge")


def _brier_row(groups):
    total_n = sum(n for n, _ in groups.values())
    q = sum(u for _, u in groups.values()) / total_n
    reliability = fsum(n * (level / 100 - u / n) ** 2 for level, (n, u) in groups.items()) / total_n
    resolution = fsum(n * (u / n - q) ** 2 for n, u in groups.values()) / total_n
    uncertainty = q * (1 - q)
    return {
        "forecast_groups": len(groups),
        "labor_force": total_n,
        "brier": reliability - resolution + uncertainty,
        "reliability": reliability,
        "resolution": resolution,
        "uncertainty": uncertainty,
    }


def _calibration(rows):
    states = defaultdict(lambda: [0, 0])
    bands = defaultdict(lambda: [0, 0])
    groups = defaultdict(lambda: [0, 0])
    for state, _, n, u in rows:
        size = _band(n)
        states[state, size][0] += n
        states[state, size][1] += u
        bands[size][0] += n
        bands[size][1] += u
    for (_, size), (n, u) in states.items():
        train_n, train_u = bands[size][0] - n, bands[size][1] - u
        forecast = (200 * train_u + train_n) // (2 * train_n)
        groups[forecast][0] += n
        groups[forecast][1] += u
    return [_brier_row(groups)]


_METHODS = {
    "county_three_way_loglinear_ipf": _ipf,
    "county_kernel_regression_bandwidth_cv": _kernel_cv,
    "entropy_balanced_county_reweighting": _balance,
    "county_size_correspondence_analysis": _correspondence,
    "county_leave_state_out_brier_calibration": _calibration,
}


def reference(method, rows):
    """Run the Python-standard-library calculation."""
    return _METHODS[method](_rows(rows))


def _loglinear_oracle(rows):
    import numpy as np
    from scipy.optimize import least_squares

    observed = np.array(_table(rows), dtype=float)
    counts = observed.ravel()
    probs = counts / counts.sum()
    design = []
    for i, j, k in np.ndindex(observed.shape):
        first = [i == a for a in range(1, len(_STATES))]
        second = [j == b for b in range(1, 4)]
        third = [k == 1]
        design.append(
            [
                1,
                *first,
                *second,
                *third,
                *(a * b for a in first for b in second),
                *(a * b for a in first for b in third),
                *(a * b for a in second for b in third),
            ]
        )
    x = np.array(design, dtype=float)

    def score(coeff):
        return x.T @ (np.exp(x @ coeff) - probs)

    def derivative(coeff):
        return x.T @ (np.exp(x @ coeff)[:, None] * x)

    initial = np.zeros(x.shape[1])
    initial[0] = -log(len(counts))
    fitted = least_squares(score, initial, jac=derivative, gtol=1e-15, xtol=1e-15, ftol=1e-15)
    if not fitted.success or max(abs(score(fitted.x))) > 1e-12:
        raise ValueError("Score equations of the loglinear model did not converge")
    expected = counts.sum() * np.exp(x @ fitted.x)
    return _table_rows(observed, expected.reshape(observed.shape))


def _kernel_oracle(rows):
    import numpy as np
    from scipy.spatial.distance import cdist

    groups = _groups(rows)
    result = []
    for state in _STATES:
        predictors, outcomes = np.array(groups[state]).T
        distances = cdist(predictors[:, None], predictors[:, None], "sqeuclidean")
        np.fill_diagonal(distances, np.inf)
        errors = []
        for bandwidth in _BANDWIDTHS:
            weights = np.exp(-distances / (2 * bandwidth**2))
            prediction = (weights @ outcomes) / weights.sum(axis=1)
            errors.append(np.mean((prediction - outcomes) ** 2))
        result.append(_bandwidth_row(state, len(outcomes), errors))
    return result


def _balance_oracle(rows):
    import numpy as np
    from scipy.optimize import root
    from scipy.special import softmax

    groups = _groups(rows)
    ca, tx = groups["06"], groups["48"]
    x = np.array([x for x, _ in ca])
    z = (x - x.mean()) / x.std()
    tx_log = np.array([x for x, _ in tx])
    target = (tx_log - x.mean()) / x.std()
    design = np.column_stack((z, z * z))
    moments = np.array([target.mean(), np.mean(target**2)])
    fit = root(lambda b: softmax(design @ b) @ design - moments, np.zeros(2), tol=1e-11)
    if not fit.success and max(abs(fit.fun)) > 1e-10:
        raise ValueError("Entropy-balancing moment equations did not converge")
    return [_balance_row(ca, tx, softmax(design @ fit.x))]


def _correspondence_oracle(rows):
    import numpy as np
    from scipy.linalg import svd

    table = np.array(_county_sizes(rows))
    p = table / table.sum()
    independence = np.outer(p.sum(axis=1), p.sum(axis=0))
    standardized = (p - independence) / np.sqrt(independence)
    left, _, _ = svd(standardized, full_matrices=False)
    return _ca_rows(left[:, 0] ** 2)


def _calibration_oracle(rows):
    import numpy as np

    states, codes = np.unique([state for state, _, _, _ in rows], return_inverse=True)
    n = np.array([n for _, _, n, _ in rows], dtype=np.int64)
    u = np.array([u for _, _, _, u in rows], dtype=np.int64)
    bands = np.searchsorted(np.array(_CUTS), n, side="right")
    state_n = np.zeros((len(states), 4), dtype=np.int64)
    state_u = np.zeros_like(state_n)
    np.add.at(state_n, (codes, bands), n)
    np.add.at(state_u, (codes, bands), u)
    pooled_n = state_n.sum(axis=0)[bands] - state_n[codes, bands]
    pooled_u = state_u.sum(axis=0)[bands] - state_u[codes, bands]
    codes = (200 * pooled_u + pooled_n) // (2 * pooled_n)
    unique, rates = np.unique(codes, return_inverse=True)
    trials = np.bincount(rates, weights=n)
    positives = np.bincount(rates, weights=u)
    p = unique / 100
    q = u.sum() / n.sum()
    return [
        {
            "forecast_groups": len(unique),
            "labor_force": int(n.sum()),
            "brier": float(
                np.sum(positives * (1 - p) ** 2 + (trials - positives) * p * p) / n.sum()
            ),
            "reliability": float(np.average((p - positives / trials) ** 2, weights=trials)),
            "resolution": float(np.average((positives / trials - q) ** 2, weights=trials)),
            "uncertainty": float(q * (1 - q)),
        }
    ]


def oracle(method, rows):
    """Run the independent curator calculation."""
    methods = {
        "county_three_way_loglinear_ipf": _loglinear_oracle,
        "county_kernel_regression_bandwidth_cv": _kernel_oracle,
        "entropy_balanced_county_reweighting": _balance_oracle,
        "county_size_correspondence_analysis": _correspondence_oracle,
        "county_leave_state_out_brier_calibration": _calibration_oracle,
    }
    return methods[method](_rows(rows))
