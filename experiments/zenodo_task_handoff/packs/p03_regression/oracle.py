"""Independent oracle implementations for the p03_regression pack."""

import numpy as np
from scipy import linalg, optimize, special, stats
from scipy.interpolate import BSpline, CubicSpline


def _col(rows, name):
    return np.array([float(r[name]) for r in rows])


def _z(rows, name):
    x = _col(rows, name)
    return (x - x.mean()) / x.std(ddof=1)


def _design(rows, *names):
    return np.column_stack([np.ones(len(rows))] + [_z(rows, n) for n in names])


def _ols(X, y):
    return np.linalg.lstsq(X, y, rcond=None)[0]


def _rss(X, y):
    r = y - X @ _ols(X, y)
    return float(r @ r)


def _out(terms, values):
    return [{"term": t, "estimate": float(v)} for t, v in zip(terms, values)]


def _newton(fun, x0, tol=1e-12, maxit=500):
    """Damped Newton iteration; fun returns (objective, gradient, hessian), minimized."""
    x = np.array(x0, dtype=float)
    f, g, H = fun(x)
    for _ in range(maxit):
        step = np.linalg.solve(H, g)
        t = 1.0
        while True:
            cand = x - t * step
            f2, g2, H2 = fun(cand)
            if np.isfinite(f2) and f2 <= f + 1e-10 * (1 + abs(f)):
                break
            t *= 0.5
            if t < 1e-8:
                raise RuntimeError("line search failed")
        change = np.max(np.abs(cand - x))
        x, f, g, H = cand, f2, g2, H2
        if change < tol:
            return x
    raise RuntimeError("Newton iteration did not converge")


def _logistic(X, y):
    def fun(b):
        eta = X @ b
        p = special.expit(eta)
        f = np.sum(np.logaddexp(0, eta) - y * eta)
        return f, X.T @ (p - y), (X * (p * (1 - p))[:, None]).T @ X

    return _newton(fun, np.zeros(X.shape[1]))


def _cloglog(rows):
    X = _design(rows, "weight", "hp")
    y = (_col(rows, "mpg") >= 25).astype(float)

    def fun(b):
        with np.errstate(all="ignore"):
            u = np.exp(np.minimum(X @ b, 30))
            logp = np.log(-np.expm1(-u))
            f = -np.sum(np.where(y == 1, logp, -u))
            # r = u / (exp(u) - 1)
            r = np.where(u > 0, u / np.expm1(u), 1.0)
            d1 = np.where(y == 1, r, -u)
            d2 = np.where(y == 1, r * (1 - u - r), -u)
        return f, -X.T @ d1, -(X * d2[:, None]).T @ X

    start = np.array([np.log(-np.log1p(-y.mean())), 0.0, 0.0])
    b = _newton(fun, start)
    return _out(["intercept", "z_weight", "z_hp", "deviance"], [*b, 2 * fun(b)[0]])


def _invgauss(rows):
    X = _design(rows, "weight", "hp")
    y = _col(rows, "mpg")

    def score(b):
        eta = X @ b
        a, c = y * np.exp(-2 * eta), np.exp(-eta)
        return X.T @ (a - c), (X * (-2 * a + c)[:, None]).T @ X

    b = np.array([np.log(y.mean()), 0.0, 0.0])
    for _ in range(200):
        g, J = score(b)
        step = np.linalg.solve(J, g)
        b = b - step
        if np.max(np.abs(step)) < 1e-12:
            break
    else:
        raise RuntimeError("no convergence")
    mu = np.exp(X @ b)
    disp = np.sum((y - mu) ** 2 / mu**3) / (len(y) - 3)
    return _out(["intercept", "z_weight", "z_hp", "pearson_dispersion"], [*b, disp])


def _ordinal(rows):
    z = _z(rows, "weight")
    mpg = _col(rows, "mpg")
    k = np.where(mpg < 20, 0, np.where(mpg < 28, 1, 2))
    n = len(z)
    # Linear predictors for the upper and lower cut of each observation.
    U = np.zeros((n, 3))
    L = np.zeros((n, 3))
    for i in range(n):
        if k[i] < 2:
            U[i, k[i]] = 1
            U[i, 2] = -z[i]
        if k[i] > 0:
            L[i, k[i] - 1] = 1
            L[i, 2] = -z[i]

    def fun(p):
        if p[1] <= p[0]:
            return np.inf, np.zeros(3), np.eye(3)
        Fu = np.where(k < 2, special.expit(U @ p), 1.0)
        Fl = np.where(k > 0, special.expit(L @ p), 0.0)
        P = Fu - Fl
        fu, fl = Fu * (1 - Fu), Fl * (1 - Fl)
        D = (U * fu[:, None] - L * fl[:, None]) / P[:, None]
        H = (U * (fu * (1 - 2 * Fu) / P)[:, None]).T @ U
        H -= (L * (fl * (1 - 2 * Fl) / P)[:, None]).T @ L
        H -= D.T @ D
        return -np.sum(np.log(P)), -D.sum(axis=0), -H

    p = _newton(fun, [-1.0, 1.0, 0.0])
    return _out(["theta_1", "theta_2", "beta", "log_likelihood"], [*p, -fun(p)[0]])


def _multinomial(rows):
    X = _design(rows, "weight", "accel")
    o = _col(rows, "origin").astype(int)
    Y = np.column_stack([o == 2, o == 3]).astype(float)

    def fun(v):
        B = v.reshape(2, 3).T
        eta = np.column_stack([np.zeros(len(X)), X @ B])
        logP = eta - special.logsumexp(eta, axis=1)[:, None]
        P = np.exp(logP[:, 1:])
        f = -np.sum(logP[np.arange(len(X)), o - 1])
        g = (X.T @ (P - Y)).T.ravel()
        H = np.block([[(X * (P[:, a] * ((a == b) - P[:, b]))[:, None]).T @ X
                       for b in range(2)] for a in range(2)])
        return f, g, H

    v = _newton(fun, np.zeros(6))
    return _out(["a_2", "b_2", "c_2", "a_3", "b_3", "c_3", "log_likelihood"], [*v, -fun(v)[0]])


def _firth(rows):
    X = _design(rows, "weight", "hp")
    y = (_col(rows, "origin") == 3).astype(float)
    b = np.zeros(3)
    for _ in range(2000):
        p = special.expit(X @ b)
        W = p * (1 - p)
        Q = np.linalg.qr(X * np.sqrt(W)[:, None])[0]
        h = np.sum(Q**2, axis=1)
        info = (X * W[:, None]).T @ X
        step = np.linalg.solve(info, X.T @ (y - p + h * (0.5 - p)))
        step *= min(1.0, 2.0 / max(np.max(np.abs(step)), 1e-300))
        b = b + step
        if np.max(np.abs(step)) < 1e-13:
            break
    else:
        raise RuntimeError("no convergence")
    eta = X @ b
    p = special.expit(eta)
    info = (X * (p * (1 - p))[:, None]).T @ X
    pll = np.sum(y * eta - np.logaddexp(0, eta)) + 0.5 * np.linalg.slogdet(info)[1]
    return _out(["intercept", "z_weight", "z_hp", "penalized_log_likelihood"], [*b, pll])


def _tobit(rows):
    X = _design(rows, "weight", "yr")
    mpg = _col(rows, "mpg")
    cens = mpg >= 34
    y = np.where(cens, 34.0, mpg)
    obs = ~cens

    # Olsen reparameterization: delta = b / sigma, theta = 1 / sigma (concave).
    A = np.column_stack([-X, y])  # standardized residual = A @ (delta, theta)

    def fun(p):
        if p[3] <= 0:
            return np.inf, np.zeros(4), np.eye(4)
        r = A @ p
        lam = np.exp(stats.norm.logpdf(r[cens]) - stats.norm.logsf(r[cens]))
        nobs = obs.sum()
        f = -(nobs * np.log(p[3]) + np.sum(stats.norm.logpdf(r[obs]))
              + np.sum(stats.norm.logsf(r[cens])))
        g = A[obs].T @ r[obs] + A[cens].T @ lam
        g[3] -= nobs / p[3]
        H = A[obs].T @ A[obs] + (A[cens] * (lam * (lam - r[cens]))[:, None]).T @ A[cens]
        H[3, 3] += nobs / p[3] ** 2
        return f, g, H

    b0 = _ols(X, y)
    s0 = np.std(y - X @ b0)
    p = _newton(fun, [*(b0 / s0), 1 / s0])
    sigma = 1 / p[3]
    return _out(["intercept", "z_weight", "z_yr", "sigma", "censored_count"],
                [*(p[:3] * sigma), sigma, cens.sum()])


def _huber(rows):
    X = _design(rows, "weight", "hp")
    y = _col(rows, "mpg")
    c = 1.345

    def scale_weights(b):
        r = y - X @ b
        s = np.median(np.abs(r - np.median(r))) / 0.6745
        a = np.abs(r)
        w = np.ones_like(r)
        big = a > c * s
        w[big] = c * s / a[big]
        return s, w

    b = _ols(X, y)
    for _ in range(5000):
        _, w = scale_weights(b)
        sw = np.sqrt(w)
        new = _ols(X * sw[:, None], y * sw)
        done = np.max(np.abs(new - b)) < 1e-13
        b = new
        if done:
            break
    else:
        raise RuntimeError("no convergence")
    s, w = scale_weights(b)
    return _out(["intercept", "z_weight", "z_hp", "scale", "downweighted_count"],
                [*b, s, np.sum(w < 1)])


def _siegel(rows):
    x, y = _col(rows, "weight"), _col(rows, "mpg")
    inner = []
    for i in range(len(x)):
        m = x != x[i]
        inner.append(np.median((y[m] - y[i]) / (x[m] - x[i])))
    b = np.median(inner)
    return _out(["slope", "intercept"], [b, np.median(y - b * x)])


def _jaeckel(rows):
    x, y = _col(rows, "hp"), _col(rows, "mpg")
    i, j = np.triu_indices(len(x), 1)
    dx, dy = x[j] - x[i], y[j] - y[i]
    keep = dx != 0
    s = dy[keep] / dx[keep]
    w = np.abs(dx[keep])
    order = np.argsort(s, kind="stable")
    s, cw = s[order], np.cumsum(w[order])
    half = cw[-1] / 2
    k = int(np.searchsorted(cw, half, side="left"))
    b = (s[k] + s[k + 1]) / 2 if cw[k] == half else s[k]
    e = y - b * x
    disp = np.mean(np.abs(e[j] - e[i]))
    return _out(["slope", "intercept", "dispersion"], [b, np.median(e), disp])


def _passing_bablok(rows):
    x, y = _col(rows, "hp"), _col(rows, "displ")
    n = len(x)
    i, j = np.triu_indices(n, 1)
    dx, dy = x[j] - x[i], y[j] - y[i]
    keep = ~((dx == 0) & (dy == 0))
    dx, dy = dx[keep], dy[keep]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = np.where(dx == 0, np.inf, dy / np.where(dx == 0, 1.0, dx))
    s = np.sort(s[s != -1])
    N = len(s)
    K = int(np.sum(s < -1))

    def at(k):
        return s[k - 1]

    if N % 2:
        b = at((N + 1) // 2 + K)
    else:
        b = (at(N // 2 + K) + at(N // 2 + 1 + K)) / 2
    C = 1.959963984540054 * np.sqrt(n * (n - 1) * (2 * n + 5) / 18)
    M1 = int(round((N - C) / 2))
    M2 = N - M1 + 1
    return _out(["slope", "intercept", "slope_lower", "slope_upper"],
                [b, np.median(y - b * x), at(M1 + K), at(M2 + K)])


def _box_tidwell(rows):
    u, y = _col(rows, "weight") / 1000, _col(rows, "mpg")
    one = np.ones_like(u)
    a = 1.0
    for _ in range(500):
        p = u**a
        b1 = _ols(np.column_stack([one, p]), y)[1]
        g = _ols(np.column_stack([one, p, p * np.log(u)]), y)[2]
        a += g / b1
        if abs(g / b1) < 1e-12:
            break
    else:
        raise RuntimeError("no convergence")
    X = np.column_stack([one, u**a])
    b = _ols(X, y)
    return _out(["alpha", "intercept", "slope", "residual_sum_squares"], [a, *b, _rss(X, y)])


def _duan(rows):
    w, h, y = _col(rows, "weight"), _col(rows, "hp"), _col(rows, "mpg")
    X = np.column_stack([np.ones_like(w), w / 1000, h / 100])
    b = _ols(X, np.log(y))
    fac = np.mean(np.exp(np.log(y) - X @ b))
    pred = np.exp(X @ b) * fac
    return _out(["smearing_factor", "prediction_3000_100", "mean_smeared_prediction",
                 "mean_bias_vs_observed"],
                [fac, np.exp(b @ [1, 3, 1]) * fac, pred.mean(), pred.mean() - y.mean()])


def _reset(rows):
    y = _col(rows, "mpg")
    X = _design(rows, "weight", "hp")
    fit = X @ _ols(X, y)
    v = (fit - fit.mean()) / fit.std()
    # Centered and scaled powers span the same augmented space.
    Xu = np.column_stack([X, v**2, v**3])
    r, u = _rss(X, y), _rss(Xu, y)
    F = ((r - u) / 2) / (u / (len(y) - 5))
    return _out(["rss_restricted", "rss_augmented", "f_statistic"], [r, u, F])


def _harvey_collier(rows):
    w, y = _col(rows, "weight") / 1000, _col(rows, "mpg")
    order = np.argsort(w, kind="stable")
    X = np.column_stack([np.ones_like(w), w])[order]
    y = y[order]
    res = []
    for t in range(2, len(y)):
        Q, R = np.linalg.qr(X[:t])
        b = linalg.solve_triangular(R, Q.T @ y[:t])
        v = linalg.solve_triangular(R, X[t], trans="T")
        res.append((y[t] - X[t] @ b) / np.sqrt(1 + v @ v))
    res = np.array(res)
    t = res.mean() / (res.std(ddof=1) / np.sqrt(len(res)))
    return _out(["mean_recursive_residual", "sum_squared_recursive_residuals", "t_statistic"],
                [res.mean(), res @ res, t])


def _j_test(rows):
    y = _col(rows, "mpg")
    A = _design(rows, "weight", "accel")
    B = _design(rows, "displ", "hp")

    def test(M, other):
        X = np.column_stack([M, other @ _ols(other, y)])
        b = _ols(X, y)
        r = y - X @ b
        V = np.linalg.inv(X.T @ X) * (r @ r) / (len(y) - X.shape[1])
        return b[-1], b[-1] / np.sqrt(V[-1, -1])

    return _out(["coefficient_test_a", "t_test_a", "coefficient_test_b", "t_test_b"],
                [*test(A, B), *test(B, A)])


def _belsley(rows):
    names = ["displ", "hp", "weight", "accel"]
    X = np.column_stack([np.ones(len(rows))] + [_col(rows, n) for n in names])
    X = X / np.linalg.norm(X, axis=0)
    _, s, Vt = np.linalg.svd(X, full_matrices=False)
    phi = (Vt.T / s) ** 2
    prop = phi / phi.sum(axis=1)[:, None]
    out = []
    for j in range(len(s)):  # singular values descending = condition index ascending
        row = {"component": j + 1, "condition_index": float(s[0] / s[j])}
        for k, name in enumerate(["intercept", *names]):
            row["prop_" + name] = float(prop[k, j])
        out.append(row)
    return out


def _natural_spline(rows):
    u, y = _col(rows, "weight") / 1000, _col(rows, "mpg")
    knots = np.array([2.0, 2.4, 2.8, 3.5, 4.4])
    sp = CubicSpline(knots, np.eye(5), bc_type="natural")
    d = sp.derivative()

    def basis(t):
        t = np.asarray(t, dtype=float)
        c = np.clip(t, knots[0], knots[-1])
        return sp(c) + d(c) * (t - c)[:, None]

    B = basis(u)
    coef = _ols(B, y)
    fits = basis([1.8, 2.2, 3.0, 4.0, 4.8]) @ coef
    return _out(["fit_1.8", "fit_2.2", "fit_3.0", "fit_4.0", "fit_4.8", "residual_sum_squares"],
                [*fits, _rss(B, y)])


def _pspline(rows):
    x, y = _col(rows, "hp"), _col(rows, "mpg")
    lo, hi = x.min(), x.max()
    step = (hi - lo) / 20
    t = lo + step * np.arange(-3, 24)
    t[3], t[23] = lo, hi
    B = BSpline.design_matrix(x, t, 3).toarray()
    D = np.diff(np.eye(B.shape[1]), 2, axis=0)
    n = len(y)
    best = None
    for lam in [0.01, 0.1, 1, 10, 100, 1000, 10000]:
        aug = np.vstack([B, np.sqrt(lam) * D])
        Q, R = np.linalg.qr(aug)
        Q1 = Q[:n]
        a = linalg.solve_triangular(R, Q1.T @ y)
        edf = np.sum(Q1**2)
        gcv = n * np.sum((y - B @ a) ** 2) / (n - edf) ** 2
        if best is None or gcv < best[2]:
            best = (lam, edf, gcv, a)
    lam, edf, gcv, a = best
    fits = BSpline(t, a, 3)(np.array([75.0, 100.0, 150.0, 200.0]))
    return _out(["lambda", "edf", "gcv", "fit_75", "fit_100", "fit_150", "fit_200"],
                [lam, edf, gcv, *fits])


def _gasser_muller(rows):
    w, y = _col(rows, "weight"), _col(rows, "mpg")
    x, inv = np.unique(w, return_inverse=True)
    ybar = np.bincount(inv, weights=y) / np.bincount(inv)
    s = np.concatenate([[-np.inf], (x[:-1] + x[1:]) / 2, [np.inf]])
    out = []
    for t in [2000, 2500, 3000, 3500, 4000, 4500]:
        Phi = special.ndtr((t - s) / 150)
        out.append({"weight": t, "estimate": float(ybar @ (Phi[:-1] - Phi[1:]))})
    return out


def _nig(rows):
    X = _design(rows, "weight", "hp", "accel")
    y = _col(rows, "mpg")
    n = len(y)
    # Augmented least squares form of the conjugate posterior.
    Xa = np.vstack([X, np.eye(4) / 10])
    ya = np.concatenate([y, np.zeros(4)])
    m = _ols(Xa, ya)
    V = np.linalg.inv(Xa.T @ Xa)
    an = 2 + n / 2
    bn = 10 + 0.5 * np.sum((ya - Xa @ m) ** 2)
    sd = np.sqrt(bn / (an - 1) * np.diag(V))
    lml = stats.multivariate_t(
        loc=np.zeros(n), shape=(10 / 2) * (np.eye(n) + 100 * X @ X.T), df=4,
        allow_singular=False,
    ).logpdf(y)
    names = ["intercept", "z_weight", "z_hp", "z_accel"]
    return _out(["mean_" + k for k in names] + ["sd_" + k for k in names]
                + ["posterior_shape", "posterior_scale", "log_marginal_likelihood"],
                [*m, *sd, an, bn, lml])


def _mackay(rows):
    names = ["cyl", "displ", "hp", "weight", "accel", "yr"]
    X = np.column_stack([_z(rows, n) for n in names])
    y = _col(rows, "mpg")
    y = y - y.mean()
    n = len(y)
    lam, V = np.linalg.eigh(X.T @ X)
    Xty = V.T @ (X.T @ y)
    alpha, beta = 1.0, 1.0
    for _ in range(100000):
        d = alpha + beta * lam
        m = V @ (beta * Xty / d)
        gamma = 6 - alpha * np.sum(1 / d)
        a2 = gamma / (m @ m)
        b2 = (n - gamma) / np.sum((y - X @ m) ** 2)
        done = abs(a2 - alpha) / alpha < 1e-13 and abs(b2 - beta) / beta < 1e-13
        alpha, beta = a2, b2
        if done:
            break
    else:
        raise RuntimeError("no convergence")
    d = alpha + beta * lam
    m = V @ (beta * Xty / d)
    gamma = 6 - alpha * np.sum(1 / d)
    return _out(["alpha", "beta", "effective_parameters"] + ["w_" + k for k in names],
                [alpha, beta, gamma, *m])


def _propensity(rows):
    X = _design(rows, "weight", "accel", "yr")
    T = (_col(rows, "origin") != 1).astype(float)
    return X, T, special.expit(X @ _logistic(X, T))


def _hajek(rows):
    _, T, e = _propensity(rows)
    y = _col(rows, "mpg")
    w1, w0 = T / e, (1 - T) / (1 - e)
    mu1, mu0 = np.average(y, weights=w1), np.average(y, weights=w0)
    return _out(["mu1", "mu0", "ate", "ess_treated", "ess_control"],
                [mu1, mu0, mu1 - mu0, w1.sum() ** 2 / (w1 @ w1), w0.sum() ** 2 / (w0 @ w0)])


def _aipw(rows):
    X, T, e = _propensity(rows)
    y = _col(rows, "mpg")
    m1 = X @ _ols(X[T == 1], y[T == 1])
    m0 = X @ _ols(X[T == 0], y[T == 0])
    psi = m1 - m0 + T * (y - m1) / e - (1 - T) * (y - m0) / (1 - e)
    return _out(["ate", "standard_error", "regression_only"],
                [psi.mean(), stats.sem(psi), np.mean(m1 - m0)])


def _liml(rows):
    y = _col(rows, "mpg")
    w = _col(rows, "weight") / 1000
    yr = _col(rows, "yr")
    one = np.ones_like(y)
    X1 = np.column_stack([one, yr])
    Z = np.column_stack([one, yr, _col(rows, "displ"), _col(rows, "cyl")])
    W = np.column_stack([y, w])

    def resid(A, B):
        Q = np.linalg.qr(A)[0]
        return B - Q @ (Q.T @ B)

    R1, R = resid(X1, W), resid(Z, W)
    kappa = linalg.eigh(R1.T @ R1, R.T @ R, eigvals_only=True)[0]
    X = np.column_stack([one, w, yr])
    A = X - kappa * resid(Z, X)
    b = np.linalg.solve(A.T @ X, A.T @ y)
    return _out(["kappa", "intercept", "weight_thousands", "yr"], [kappa, *b])


def _sur(rows):
    n = len(rows)
    one = np.ones(n)
    X1 = np.column_stack([one, _col(rows, "weight") / 1000])
    X2 = np.column_stack([one, _col(rows, "hp") / 100])
    y1, y2 = _col(rows, "mpg"), _col(rows, "accel")
    E = np.column_stack([y1 - X1 @ _ols(X1, y1), y2 - X2 @ _ols(X2, y2)])
    S = E.T @ E / n
    # Whiten the stacked system with the Cholesky factor of Sigma.
    P = linalg.solve_triangular(np.linalg.cholesky(S), np.eye(2), lower=True)
    X = np.kron(P, np.eye(n)) @ linalg.block_diag(X1, X2)
    y = np.kron(P, np.eye(n)) @ np.concatenate([y1, y2])
    b = _ols(X, y)
    rho = S[0, 1] / np.sqrt(S[0, 0] * S[1, 1])
    return _out(["mpg_intercept", "mpg_weight", "accel_intercept", "accel_hp",
                 "residual_correlation"], [*b, rho])


_METHODS = {
    "complementary_loglog_regression": _cloglog,
    "inverse_gaussian_log_link_glm": _invgauss,
    "proportional_odds_ordinal_logit": _ordinal,
    "multinomial_baseline_category_logit": _multinomial,
    "firth_bias_reduced_logistic": _firth,
    "tobit_right_censored_regression": _tobit,
    "huber_m_estimator_regression": _huber,
    "siegel_repeated_median_line": _siegel,
    "jaeckel_wilcoxon_rank_regression": _jaeckel,
    "passing_bablok_method_comparison": _passing_bablok,
    "box_tidwell_power_transformation": _box_tidwell,
    "duan_smearing_retransformation": _duan,
    "ramsey_reset_specification_test": _reset,
    "harvey_collier_recursive_residuals": _harvey_collier,
    "davidson_mackinnon_j_test": _j_test,
    "belsley_collinearity_decomposition": _belsley,
    "restricted_natural_cubic_spline": _natural_spline,
    "eilers_marx_pspline_gcv": _pspline,
    "gasser_muller_kernel_regression": _gasser_muller,
    "normal_inverse_gamma_bayesian_regression": _nig,
    "mackay_evidence_approximation_regression": _mackay,
    "hajek_inverse_probability_weighting": _hajek,
    "augmented_ipw_doubly_robust": _aipw,
    "limited_information_maximum_likelihood": _liml,
    "zellner_seemingly_unrelated_regressions": _sur,
}


def oracle(method, rows):
    return _METHODS[method](rows)
