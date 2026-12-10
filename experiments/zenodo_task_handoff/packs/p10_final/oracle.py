"""Independent oracle for pack p10_final, written from spec.json only."""

import heapq
import math

import numpy as np
from scipy import linalg, stats

NA = ("", "NA", None)


def _complete(rows, cols, **eq):
    return [r for r in rows
            if all(r[c] not in NA for c in cols)
            and all(r[k] == v for k, v in eq.items())]


def _mat(rows, cols):
    return np.array([[float(r[c]) for c in cols] for r in rows])


def _vec(rows, col):
    return np.array([float(r[col]) for r in rows])


def _ols(X, y):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    res = y - X @ beta
    return beta, float(res @ res)


def mood(rows):
    rs = _complete(rows, ["body_mass_g"])
    names = sorted({r["species"] for r in rs})
    groups = [_vec([r for r in rs if r["species"] == s], "body_mass_g") for s in names]
    res = stats.median_test(*groups, ties="below", correction=False)
    return [{"species": s, "grand_median": float(res.median),
             "above": int(res.table[0, i]), "not_above": int(res.table[1, i]),
             "chi_square": float(res.statistic)} for i, s in enumerate(names)]


def williams(rows):
    cols = ["body_mass_g", "flipper_length_mm", "bill_length_mm"]
    X = _mat(_complete(rows, cols, species="Gentoo"), cols)
    n = len(X)
    R = np.corrcoef(X.T)
    r12, r13, r23 = R[0, 1], R[0, 2], R[1, 2]
    det = np.linalg.det(R)
    rbar = (r12 + r13) / 2
    t = (r12 - r13) * math.sqrt((n - 1) * (1 + r23) / (
        2 * det * (n - 1) / (n - 3) + rbar ** 2 * (1 - r23) ** 3))
    return [{"n": n, "r12": float(r12), "r13": float(r13), "r23": float(r23),
             "t_statistic": float(t), "df": n - 3}]


def vasicek(rows):
    x = np.sort(_vec(_complete(rows, ["bill_depth_mm"], species="Chinstrap"), "bill_depth_mm"))
    n, m = len(x), 4
    idx = np.arange(n)
    gaps = x[np.minimum(idx + m, n - 1)] - x[np.maximum(idx - m, 0)]
    h = float(np.mean(np.log(n / (2 * m) * gaps)))
    k = math.exp(h) / float(x.std())
    lim = math.sqrt(2 * math.pi * math.e)
    return [{"n": n, "entropy": h, "k_statistic": k, "normal_limit": lim, "ratio": k / lim}]


def epps_pulley(rows):
    x = _vec(_complete(rows, ["body_mass_g"], species="Adelie", sex="female"), "body_mass_g")
    n = len(x)
    m2 = float(stats.moment(x, 2))
    pair = np.exp(-((x[:, None] - x[None, :]) ** 2) / (2 * m2))
    t = (1 + n / math.sqrt(3) + 2 / n * np.triu(pair, 1).sum()
         - math.sqrt(2) * np.exp(-((x - x.mean()) ** 2) / (4 * m2)).sum())
    return [{"n": n, "second_moment": m2, "t_statistic": float(t)}]


def kuiper(rows):
    c = "flipper_length_mm"
    a = np.sort(_vec(_complete(rows, [c, "sex"], species="Adelie", sex="male"), c))
    b = np.sort(_vec(_complete(rows, [c, "sex"], species="Adelie", sex="female"), c))
    grid = np.unique(np.concatenate([a, b]))
    diff = (np.searchsorted(a, grid, side="right") / len(a)
            - np.searchsorted(b, grid, side="right") / len(b))
    dp = max(0.0, float(diff.max()))
    dm = max(0.0, float((-diff).max()))
    v = dp + dm
    ne = len(a) * len(b) / (len(a) + len(b))
    lam = (math.sqrt(ne) + 0.155 + 0.24 / math.sqrt(ne)) * v
    return [{"n_male": len(a), "n_female": len(b), "d_plus": dp, "d_minus": dm,
             "v_statistic": v, "lambda_statistic": lam}]


def johnson_neyman(rows):
    rs = [r for r in _complete(rows, ["body_mass_g", "flipper_length_mm"])
          if r["species"] in ("Adelie", "Gentoo")]
    g = np.array([float(r["species"] == "Gentoo") for r in rs])
    x = _vec(rs, "flipper_length_mm")
    y = _vec(rs, "body_mass_g")
    X = np.column_stack([np.ones_like(x), g, x, g * x])
    beta, sse = _ols(X, y)
    Q, R = np.linalg.qr(X)
    Ri = np.linalg.inv(R)
    V = Ri @ Ri.T * sse / (len(y) - 4)
    z2 = 1.96 ** 2
    qa = beta[3] ** 2 - z2 * V[3, 3]
    qb = 2 * (beta[1] * beta[3] - z2 * V[1, 3])
    qc = beta[1] ** 2 - z2 * V[1, 1]
    roots = sorted(float(v.real) for v in np.roots([qa, qb, qc]))
    return [{"b1": float(beta[1]), "b3": float(beta[3]), "lower_boundary": roots[0],
             "upper_boundary": roots[1], "quadratic_leading_coefficient": float(qa)}]


def krishnamoorthy_yu(rows):
    cols = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm"]
    X = [_mat(_complete(rows, cols + ["sex"], species="Chinstrap", sex=s), cols)
         for s in ("male", "female")]
    parts = [np.cov(m.T) / len(m) for m in X]
    A = parts[0] + parts[1]
    d = X[0].mean(0) - X[1].mean(0)
    t2 = float(d @ np.linalg.solve(A, d))
    p = 3
    den = 0.0
    for Ai, m in zip(parts, X):
        M = np.linalg.solve(A.T, Ai.T).T
        den += (np.trace(M @ M) + np.trace(M) ** 2) / (len(m) - 1)
    nu = float((p + p * p) / den)
    return [{"t_squared": t2, "nu": nu, "f_statistic": (nu - p + 1) * t2 / (nu * p),
             "df2": nu - p + 1, "df1": p}]


def neyman(rows):
    x = _vec(_complete(rows, ["bill_length_mm"], species="Gentoo"), "bill_length_mm")
    z = (x - x.mean()) / x.std(ddof=1)
    u = np.array([0.5 * (1 + math.erf(v / math.sqrt(2))) for v in z])
    out, total = [], 0.0
    for j in range(1, 5):
        h = math.sqrt(2 * j + 1) * np.polynomial.legendre.legval(2 * u - 1, [0] * j + [1])
        comp = float(h.sum() / math.sqrt(len(x)))
        total += comp ** 2
        out.append({"order": j, "component": comp, "cumulative_statistic": total})
    return out


def _state_sums(rows, col):
    out = {}
    for r in rows:
        if r[col] not in NA:
            out[r["state"]] = out.get(r["state"], 0) + int(float(r[col]))
    return out


def huntington_hill(rows):
    tot = _state_sums(rows, "unemployed")
    seats = dict.fromkeys(tot, 1)
    heap = [(-p / math.sqrt(2), s) for s, p in tot.items()]
    heapq.heapify(heap)
    for _ in range(435 - len(tot)):
        _, s = heapq.heappop(heap)
        seats[s] += 1
        a = seats[s]
        heapq.heappush(heap, (-tot[s] / math.sqrt(a * (a + 1)), s))
    top = sorted(tot, key=lambda s: (-seats[s], s))[:10]
    return [{"state": s, "unemployed_total": tot[s], "seats": seats[s],
             "next_priority": tot[s] / math.sqrt(seats[s] * (seats[s] + 1))} for s in top]


def esteban_ray(rows):
    lf = _state_sums(rows, "civilian_labor_force")
    un = _state_sums(rows, "unemployed")
    keys = sorted(lf)
    L = np.array([lf[s] for s in keys], float)
    y = 100 * np.array([un[s] for s in keys], float) / L
    p = L / L.sum()
    mu = float(p @ y)
    D = np.abs(y[:, None] - y[None, :])
    return [{"alpha": float(a), "polarization": float(p ** (1 + a) @ D @ p / mu),
             "mean_rate": mu} for a in (0, 1, 1.6)]


def kitagawa(rows):
    def cls(v):
        return 0 if v < 25000 else (1 if v < 100000 else 2)

    res = {}
    for st in ("48", "06"):
        lf, un = np.zeros(3), np.zeros(3)
        for r in rows:
            if r["state"].zfill(2) == st:
                v = float(r["civilian_labor_force"])
                lf[cls(v)] += v
                un[cls(v)] += float(r["unemployed"])
        res[st] = (lf / lf.sum(), un / lf, un.sum() / lf.sum())
    c1, r1, t1 = res["48"]
    c0, r0, t0 = res["06"]
    return [{"stratum": name,
             "composition_effect": float((c1[i] - c0[i]) * (r1[i] + r0[i]) / 2),
             "rate_effect": float((r1[i] - r0[i]) * (c1[i] + c0[i]) / 2),
             "total_difference": float(t1 - t0)}
            for i, name in enumerate(("small", "medium", "large"))]


def zenga(rows):
    x = np.sort(_vec(rows, "unemployed"))
    n = len(x)
    cum = np.cumsum(x)
    k = np.arange(1, n)
    vals = np.append(1 - (cum[:-1] / k) / ((cum[-1] - cum[:-1]) / (n - k)),
                     1 - x.mean() / x[-1])
    return [{"n": n, "zenga_index": float(vals.mean()),
             "i_at_first_quartile": float(vals[n // 4 - 1]),
             "i_at_median": float(vals[n // 2 - 1]),
             "i_at_third_quartile": float(vals[3 * n // 4 - 1])}]


def rao(rows):
    cols = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
    a = _mat([r for r in rows if r["species"].endswith("versicolor")], cols)
    b = _mat([r for r in rows if r["species"].endswith("virginica")], cols)
    n1, n2 = len(a), len(b)
    S = ((n1 - 1) * np.cov(a.T) + (n2 - 1) * np.cov(b.T)) / (n1 + n2 - 2)
    d = a.mean(0) - b.mean(0)
    dp = float(d @ np.linalg.solve(S, d))
    dq = float(d[:2] @ np.linalg.solve(S[:2, :2], d[:2]))
    df2 = n1 + n2 - 5
    f = df2 / 2 * n1 * n2 * (dp - dq) / ((n1 + n2) * (n1 + n2 - 2) + n1 * n2 * dq)
    return [{"d2_all": dp, "d2_sepal": dq, "f_statistic": f, "df1": 2, "df2": df2}]


def tyler(rows):
    cols = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
    Z = _mat(rows, cols)
    Z = Z - Z.mean(0)
    n, p = Z.shape
    V = np.eye(p)
    for _ in range(100000):
        w = np.sum(Z * linalg.solve(V, Z.T, assume_a="pos").T, axis=1)
        W = p / n * (Z / w[:, None]).T @ Z
        W *= p / np.trace(W)
        change = np.abs(W - V).max()
        V = W
        if change < 1e-13:
            break
    return [{"variable": c, **{"shape_" + d: float(V[i, j]) for j, d in enumerate(cols)}}
            for i, c in enumerate(cols)]


def rainbow(rows):
    X = np.column_stack([np.ones(len(rows)), _vec(rows, "weight"), _vec(rows, "hp")])
    y = _vec(rows, "mpg")
    n, k = X.shape
    Q = np.linalg.qr(X)[0]
    lev = np.sum(Q * Q, axis=1)
    m = n // 2
    sub = sorted(range(n), key=lambda i: (lev[i], i))[:m]
    full = _ols(X, y)[1]
    cen = _ols(X[sub], y[sub])[1]
    return [{"sse_full": full, "sse_central": cen,
             "f_statistic": ((full - cen) / (n - m)) / (cen / (m - k)),
             "df1": n - m, "df2": m - k}]


def yatchew(rows):
    w, y = _vec(rows, "weight"), _vec(rows, "mpg")
    n = len(y)
    order = np.argsort(w, kind="stable")
    s2d = float(np.sum(np.diff(y[order]) ** 2) / (2 * n))
    s2l = _ols(np.column_stack([np.ones(n), w]), y)[1] / n
    return [{"n": n, "s2_diff": s2d, "s2_linear": s2l,
             "v_statistic": math.sqrt(n) * (s2l - s2d) / s2d}]


def yang_zhang(rows):
    out = []
    for year in (2001, 2002, 2003):
        rs = sorted((r for r in rows if r["ticker"] == "AAPL"
                     and int(r["date"][:4]) == year), key=lambda r: r["date"])
        M = _mat(rs, ["open", "high", "low", "close"])
        op, hi, lo, cl = M[1:].T
        o = np.log(op / M[:-1, 3])
        c, u, d = np.log(cl / op), np.log(hi / op), np.log(lo / op)
        n = len(o)
        vo, vc = float(o.var(ddof=1)), float(c.var(ddof=1))
        rsv = float(np.mean(u * (u - c) + d * (d - c)))
        k = 0.34 / (1.34 + (n + 1) / (n - 1))
        out.append({"year": year, "n": n, "overnight_variance": vo,
                    "open_close_variance": vc, "rogers_satchell_variance": rsv,
                    "yang_zhang_volatility": math.sqrt(vo + k * vc + (1 - k) * rsv)})
    return out


def leaderrank(rows):
    from scipy import sparse

    edges = sorted({(r["origin"], r["destination"]) for r in rows
                    if r["origin"] != r["destination"]})
    nodes = sorted({r[c] for r in rows for c in ("origin", "destination")})
    idx = {v: i for i, v in enumerate(nodes)}
    n = len(nodes)
    src = [idx[a] for a, _ in edges] + list(range(n)) + [n] * n
    dst = [idx[b] for _, b in edges] + [n] * n + list(range(n))
    A = sparse.csr_matrix((np.ones(len(src)), (src, dst)), shape=(n + 1, n + 1))
    out = np.asarray(A.sum(1)).ravel()
    T = (sparse.diags(1 / out) @ A).T.tocsr()
    s = np.ones(n + 1)
    s[n] = 0
    for _ in range(100000):
        new = T @ s
        change = np.abs(new - s).max()
        s = new
        if change < 1e-13:
            break
    final = s[:n] + s[n] / n
    top = sorted(range(n), key=lambda i: (-final[i], nodes[i]))[:10]
    return [{"airport": nodes[i], "score": float(final[i])} for i in top]


METHODS = {
    "mood_median_test_body_mass": mood,
    "williams_dependent_correlation_test": williams,
    "vasicek_spacing_entropy_normality": vasicek,
    "epps_pulley_characteristic_normality": epps_pulley,
    "kuiper_two_sample_circular_statistic": kuiper,
    "johnson_neyman_significance_region": johnson_neyman,
    "krishnamoorthy_yu_multivariate_behrens_fisher": krishnamoorthy_yu,
    "neyman_smooth_goodness_of_fit": neyman,
    "huntington_hill_unemployed_apportionment": huntington_hill,
    "esteban_ray_polarization_index": esteban_ray,
    "kitagawa_rate_difference_decomposition": kitagawa,
    "zenga_point_inequality_index": zenga,
    "rao_additional_information_test": rao,
    "tyler_m_estimator_shape": tyler,
    "utts_rainbow_linearity_test": rainbow,
    "yatchew_differencing_specification_test": yatchew,
    "yang_zhang_range_volatility": yang_zhang,
    "leaderrank_ground_node_ranking": leaderrank,
}


def oracle(method, rows):
    return METHODS[method](rows)
