"""Independent oracle for pack g03_grounded, written from spec.json only."""

import cmath
import math

import numpy as np
from scipy import integrate, linalg, optimize, special, stats


def _col(rows, key):
    return np.array([float(r[key]) for r in rows])


def _distance(rows):
    out = []
    for r in rows:
        c = complex(float(r["cre"]), float(r["cim"]))
        z = dz = 0j
        res = (0, 200, 0.0)
        for n in range(1, 201):
            dz = 2 * z * dz + 1
            z = z * z + c
            if abs(z) > 1e6:
                res = (1, n, abs(z) * math.log(abs(z)) / abs(dz))
                break
        out.append({"id": int(r["id"]), "escaped": res[0], "iterations": res[1],
                    "distance": float(res[2])})
    return out


def _smooth(rows):
    out = []
    for r in rows:
        c = complex(float(r["cre"]), float(r["cim"]))
        z = 0j
        for n in range(1, 1001):
            z = z * z + c
            if abs(z) > 256:
                break
        else:
            raise ValueError("no escape")
        lz = math.log(abs(z))
        out.append({"id": int(r["id"]), "iterations": n,
                    "smooth_count": n + 1 - math.log2(lz / math.log(2)),
                    "potential": math.ldexp(lz, -n)})
    return out


def _nucleus(rows):
    def fd(c, p):
        z = d = 0j
        for _ in range(p):
            z, d = z * z + c, 2 * z * d + 1
        return z, d

    out = []
    for r in rows:
        p = int(r["period"])
        c = complex(float(r["guess_re"]), float(r["guess_im"]))
        for _ in range(60):
            f, d = fd(c, p)
            step = f / d
            c -= step
            if abs(step) < 1e-14:
                break
        out.append({"id": int(r["id"]), "nucleus_re": c.real, "nucleus_im": c.imag,
                    "modulus": abs(c), "derivative_modulus": abs(fd(c, p)[1])})
    return out


def _ulam(rows):
    out = []
    for row in rows:
        r = float(row["growth"])

        def g(y):
            return 0.5 - math.sqrt(max(0.25 - y / r, 0.0))

        p = np.zeros((8, 8))
        for j in range(8):
            lo, hi = g(j / 8), g((j + 1) / 8)
            for a, b in ((lo, hi), (1 - hi, 1 - lo)):
                for i in range(8):
                    p[i, j] += max(0.0, min(b, (i + 1) / 8) - max(a, i / 8)) * 8
        m = np.full(8, 0.125)
        for _ in range(5000):
            m = m @ p
            m /= m.sum()
        out += [{"growth": r, "cell": j, "density": float(8 * m[j])} for j in range(8)]
    return out


def _orbit(rows):
    out = []
    for row in rows:
        r, p, x = float(row["growth"]), int(row["period"]), float(row["guess"])

        def run(x0):
            v, mult = x0, 1.0
            for _ in range(p):
                mult *= r * (1 - 2 * v)
                v = r * v * (1 - v)
            return v, mult

        for _ in range(60):
            v, mult = run(x)
            step = (v - x) / (mult - 1)
            x -= step
            if abs(step) < 1e-14:
                break
        mult = run(x)[1]
        out.append({"id": int(row["id"]), "point": x, "multiplier": mult,
                    "exponent": math.log(abs(mult)) / p, "stable": int(abs(mult) < 1)})
    return out


def _laps(rows):
    out = []
    for row in rows:
        r = float(row["growth"])
        level = np.array([0.5])
        points = [level]
        for _ in range(11):
            y = level[level < r / 4]
            s = np.sqrt(0.25 - y / r)
            level = np.concatenate([0.5 - s, 0.5 + s])
            points.append(level)
        allp = np.sort(np.concatenate(points))
        laps = 1 + (1 + int(np.sum(np.diff(allp) >= 1e-12)))
        out.append({"growth": r, "laps": laps, "entropy": math.log(laps) / 12})
    return out


def _lorenz(s, sigma=10.0, rho=28.0, beta=8 / 3):
    x, y, z = s
    return np.array([sigma * (y - x), x * (rho - z) - y, x * y - beta * z])


def _jac(s, sigma=10.0, rho=28.0, beta=8 / 3):
    x, y, z = s
    return np.array([[-sigma, sigma, 0], [rho - z, -1, -x], [y, x, -beta]], float)


def _rk4(f, u, h):
    k1 = f(u)
    k2 = f(u + h / 2 * k1)
    k3 = f(u + h / 2 * k2)
    k4 = f(u + h * k3)
    return u + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)


def _benettin(rows):
    out = []
    for r in rows:
        rho = float(r["rho"])

        def f(u):
            return np.concatenate([_lorenz(u[:3], rho=rho), _jac(u[:3], rho=rho) @ u[3:]])

        u = np.array([float(r["x0"]), float(r["y0"]), float(r["z0"]), 1, 0, 0])
        total = 0.0
        for step in range(1, 601):
            u = _rk4(f, u, 0.01)
            if step % 10 == 0:
                n = np.linalg.norm(u[3:])
                total += math.log(n)
                u[3:] /= n
        out.append({"id": int(r["id"]), "exponent": total / 6.0, "final_x": float(u[0])})
    return out


def _hurwitz(rows):
    out = []
    for r in rows:
        sigma, beta, rho = (float(r[k]) for k in ("sigma", "beta", "rho"))

        def coeffs(rh):
            q = math.sqrt(beta * (rh - 1))
            return np.real(np.poly(_jac((q, q, rh - 1), sigma, rh, beta)))[1:]

        def margin(rh):
            a2, a1, a0 = coeffs(rh)
            return a2 * a1 - a0

        a2, a1, a0 = (float(v) for v in coeffs(rho))
        # The margin is linear in rho, so its root follows from two evaluations.
        rh = sigma * (sigma + beta + 3) / (sigma - beta - 1)
        assert abs(margin(rh)) < 1e-7 * (1 + rh ** 2)
        out.append({"id": int(r["id"]), "a2": a2, "a1": a1, "a0": a0,
                    "margin": a2 * a1 - a0,
                    "stable": int(min(a2, a1, a0) > 0 and a2 * a1 - a0 > 0),
                    "rho_hopf": rh, "hopf_frequency": math.sqrt(beta * (sigma + rh))})
    return out


def _taylor(rows):
    out = []
    h = 0.01
    powers = h ** np.arange(11)
    for r in rows:
        s = [float(r["x0"]), float(r["y0"]), float(r["z0"])]
        for _ in range(int(r["steps"])):
            X, Y, Z = np.zeros(11), np.zeros(11), np.zeros(11)
            X[0], Y[0], Z[0] = s
            for k in range(10):
                X[k + 1] = 10 * (Y[k] - X[k]) / (k + 1)
                Y[k + 1] = (28 * X[k] - Y[k] - X[:k + 1] @ Z[:k + 1][::-1]) / (k + 1)
                Z[k + 1] = (X[:k + 1] @ Y[:k + 1][::-1] - 8 / 3 * Z[k]) / (k + 1)
            s = [float(X @ powers), float(Y @ powers), float(Z @ powers)]
        out.append({"id": int(r["id"]), "x": s[0], "y": s[1], "z": s[2]})
    return out


def _qr(rows):
    out = []
    for r in rows:
        rho = float(r["rho"])

        def f(u):
            t = u[3:].reshape(3, 3)
            return np.concatenate([_lorenz(u[:3], rho=rho),
                                   (_jac(u[:3], rho=rho) @ t).ravel()])

        u = np.concatenate([[float(r["x0"]), float(r["y0"]), float(r["z0"])],
                            np.eye(3).ravel()])
        acc = np.zeros(3)
        for step in range(1, 1001):
            u = _rk4(f, u, 0.005)
            if step % 10 == 0:
                # Householder QR with a positive diagonal equals Gram-Schmidt.
                q, rr = np.linalg.qr(u[3:].reshape(3, 3))
                sign = np.sign(np.diag(rr))
                acc += np.log(np.abs(np.diag(rr)))
                u[3:] = (q * sign).ravel()
        lam = acc / 5.0
        cum = np.cumsum(lam)
        j = max(i + 1 for i in range(3) if cum[i] >= 0)
        out.append({"id": int(r["id"]), "lambda1": float(lam[0]),
                    "lambda2": float(lam[1]), "lambda3": float(lam[2]),
                    "dimension": float(j + cum[j - 1] / abs(lam[j]))})
    return out


def _midpoint(rows):
    out = []
    for r in rows:
        s = np.array([float(r["x0"]), float(r["y0"]), float(r["z0"])])
        h = float(r["h"])
        for _ in range(int(r["steps"])):
            new = s.copy()
            for _ in range(30):
                mid = (s + new) / 2
                delta = linalg.solve(np.eye(3) - h / 2 * _jac(mid),
                                     -(new - s - h * _lorenz(mid)))
                new = new + delta
                if np.max(np.abs(delta)) < 1e-13:
                    break
            s = new
        out.append({"id": int(r["id"]), "x": float(s[0]), "y": float(s[1]),
                    "z": float(s[2])})
    return out


def _sindy(rows):
    x, y, z = _col(rows, "x"), _col(rows, "y"), _col(rows, "z")
    names = ["1", "x", "y", "z", "x^2", "x*y", "x*z", "y^2", "y*z", "z^2"]
    lib = np.column_stack([np.ones_like(x), x, y, z, x * x, x * y, x * z,
                           y * y, y * z, z * z])
    out = []
    for eq in ("dx", "dy", "dz"):
        d = _col(rows, eq)
        coef = linalg.lstsq(lib, d)[0]
        for _ in range(10):
            keep = np.abs(coef) >= 0.5
            coef = np.zeros(10)
            if keep.any():
                coef[keep] = linalg.lstsq(lib[:, keep], d)[0]
        out += [{"equation": eq, "term": names[i], "coefficient": float(coef[i])}
                for i in range(10) if coef[i] != 0]
    return out


def _weibull(rows):
    v = np.sort(_col(rows, "value"))
    f = (np.arange(1, len(v) + 1) - 0.3) / (len(v) + 0.4)
    fit = stats.linregress(np.log(v), np.log(-np.log1p(-f)))
    return [{"shape": float(fit.slope),
             "scale": float(math.exp(-fit.intercept / fit.slope)),
             "r_squared": float(fit.rvalue ** 2)}]


def _gamma(rows):
    v = _col(rows, "value")
    s = math.log(v.mean()) - np.log(v).mean()
    # Root of the score equation: the fixed point of Minka's update.
    k = optimize.brentq(lambda a: math.log(a) - special.digamma(a) - s, 1e-3, 1e3,
                        xtol=1e-15, rtol=8.9e-16)
    theta = v.mean() / k
    return [{"shape": float(k), "scale": float(theta),
             "log_likelihood": float(stats.gamma.logpdf(v, k, scale=theta).sum())}]


def _finney(rows):
    y = np.log(_col(rows, "value"))
    n, m, s2 = len(y), y.mean(), y.var(ddof=1)
    g = special.hyp0f1((n - 1) / 2, (n - 1) ** 2 * (s2 / 2) / (2 * n))
    return [{"umvu_mean": float(math.exp(m) * g),
             "ml_mean": float(math.exp(m + s2 * (n - 1) / (2 * n)))}]


def _cvm(rows):
    v = _col(rows, "value")
    n = len(v)
    w2 = float(stats.cramervonmises(v, "norm", args=(0, 0.5)).statistic)
    return [{"w2": w2, "w2_modified": (w2 - 0.4 / n + 0.6 / n ** 2) * (1 + 1 / n)}]


def _polder(rows):
    out = []
    for r in rows:
        gain, a, b, t = (float(r[k]) for k in ("gain", "a", "b", "time"))
        q = math.sqrt(b)

        def step(tt):
            u = math.sqrt(tt / a)
            return gain / 2 * (math.exp(2 * q) * math.erfc(q / u + u)
                               + math.exp(-2 * q) * math.erfc(q / u - u))

        out.append({"id": int(r["id"]), "step": step(t), "block": step(t) - step(t - 1),
                    "fraction": step(t) / (gain * math.exp(-2 * q))})
    return out


def _varpro(rows):
    rech, head = _col(rows, "recharge"), _col(rows, "head")
    n = len(head)
    k = np.arange(n, dtype=float)

    def solve(a):
        w = np.exp(-k / a) - np.exp(-(k + 1) / a)
        dw = (k * np.exp(-k / a) - (k + 1) * np.exp(-(k + 1) / a)) / a ** 2
        c = np.convolve(rech, w)[:n]
        dc = np.convolve(rech, dw)[:n]
        design = np.column_stack([np.ones(n), c])
        beta = linalg.lstsq(design, head)[0]
        res = head - design @ beta
        return beta, res, -2 * beta[1] * (res @ dc)

    grid = np.linspace(1, 30, 291)
    sse = [float(np.sum(solve(a)[1] ** 2)) for a in grid]
    i = int(np.argmin(sse))
    if 0 < i < len(grid) - 1:
        a = optimize.brentq(lambda v: solve(v)[2], grid[i - 1], grid[i + 1],
                            xtol=1e-15, rtol=8.9e-16)
    else:
        a = float(grid[i])
    beta, res, _ = solve(a)
    return [{"a": float(a), "gain": float(beta[1]), "base": float(beta[0]),
             "sse": float(res @ res)}]


def _fourparam(rows):
    out = []
    for r in rows:
        n, a, b, time = (float(r[k]) for k in ("n", "a", "b", "time"))
        arg = 2 * math.sqrt(b)
        total = 2 * (a * a * b) ** (n / 2) * special.kv(n, arg)

        def g(v):
            return math.exp(n * v - math.exp(v) / a - a * b * math.exp(-v))

        peak = math.log(a * (n + math.sqrt(n * n + 4 * b)) / 2)
        lo, hi = math.log(a * b / 800), math.log(time)
        pts = [peak] if lo < peak < hi else None
        part = integrate.quad(g, lo, hi, points=pts, epsabs=0, epsrel=1e-13,
                              limit=500)[0]
        mean = a * math.sqrt(b) * special.kv(n + 1, arg) / special.kv(n, arg)
        out.append({"id": int(r["id"]), "step_fraction": float(part / total),
                    "mean_time": float(mean)})
    return out


def _perron(rows):
    # Symbol order: F, X, Y, +, -; columns are the images of each symbol.
    m = np.zeros((5, 5), dtype=object)
    rules = {"F": "F", "X": "X+YF+", "Y": "-FX-Y", "+": "+", "-": "-"}
    sym = "FXY+-"
    for i, a in enumerate(sym):
        for j, b in enumerate(sym):
            m[i, j] = rules[b].count(a)
    out = []
    for row in rows:
        n = int(row["iterations"])
        v = np.array([1, 1, 0, 0, 0], dtype=object)
        prev = 2
        for _ in range(n):
            prev = int(sum(v))
            v = m.dot(v)
        length = int(sum(v))
        out.append({"iterations": n, "forward_count": int(v[0]), "x_count": int(v[1]),
                    "y_count": int(v[2]), "plus_count": int(v[3]),
                    "minus_count": int(v[4]), "length": length,
                    "growth_ratio": length / prev})
    return out


def _boxes(rows):
    cache = {}
    counts, sizes = [], []
    for row in rows:
        n, s = int(row["iterations"]), int(row["box"])
        if n not in cache:
            string = "FX"
            table = str.maketrans({"X": "X+YF+", "Y": "-FX-Y"})
            for _ in range(n):
                string = string.translate(table)
            pos, head, mids = 0j, 1 + 0j, []
            for ch in string:
                if ch == "F":
                    mids.append(pos + head / 2)
                    pos += head
                elif ch == "+":
                    head *= -1j
                elif ch == "-":
                    head *= 1j
            cache[n] = mids
        counts.append(len({(math.floor((p.real + 0.25) / s),
                            math.floor((p.imag + 0.25) / s)) for p in cache[n]}))
        sizes.append(s)
    dim = float(-np.polyfit(np.log(sizes), np.log(counts), 1)[0])
    return [{"box": s, "occupied": c, "dimension": dim} for s, c in zip(sizes, counts)]


def _desa(rows):
    x = {int(r["n"]): float(r["signal"]) for r in rows}

    def psi(f, n):
        return f(n) ** 2 - f(n - 1) * f(n + 1)

    def y(n):
        return x[n + 1] - x[n - 1]

    out = []
    for n in range(4, 33, 4):
        px, py = psi(x.__getitem__, n), psi(y, n)
        omega = 0.5 * math.acos(1 - py / (2 * px))
        out.append({"n": n, "frequency_hz": omega * 2000 / (2 * math.pi),
                    "amplitude": 2 * px / math.sqrt(py)})
    return out


def _complexstep(rows):
    out = []
    h = 1e-20

    def f(x, y, z):
        return x ** 2 + 2 * y + cmath.sin(z)

    for r in rows:
        x, y, z = (float(r[k]) for k in ("x", "y", "z"))
        dx = f(complex(x, h), y, z).imag / h
        dy = f(x, complex(y, h), z).imag / h
        dz = f(x, y, complex(z, h)).imag / h
        fwd = (f(x, y, z + 0.001).real - f(x, y, z).real) / 0.001
        out.append({"id": int(r["id"]), "dfdx": dx, "dfdy": dy, "dfdz": dz,
                    "forward_dfdz_error": abs(fwd - dz)})
    return out


_METHODS = {
    "mandelbrot_exterior_distance_estimate": _distance,
    "mandelbrot_smooth_escape_potential": _smooth,
    "mandelbrot_component_nucleus_newton": _nucleus,
    "logistic_ulam_invariant_density": _ulam,
    "logistic_periodic_orbit_multiplier": _orbit,
    "logistic_lap_number_topological_entropy": _laps,
    "lorenz_benettin_largest_exponent": _benettin,
    "lorenz_routh_hurwitz_hopf_threshold": _hurwitz,
    "lorenz_taylor_series_integrator": _taylor,
    "lorenz_kaplan_yorke_qr_spectrum": _qr,
    "lorenz_implicit_midpoint_newton": _midpoint,
    "lorenz_sindy_sequential_thresholding": _sindy,
    "weibull_median_rank_regression": _weibull,
    "gamma_minka_generalized_newton_ml": _gamma,
    "lognormal_finney_umvu_mean": _finney,
    "cramer_von_mises_specified_normal": _cvm,
    "polder_leakage_response_functions": _polder,
    "exponential_response_variable_projection_fit": _varpro,
    "four_parameter_response_step_quadrature": _fourparam,
    "dragon_lsystem_perron_frobenius_growth": _perron,
    "dragon_curve_box_counting_dimension": _boxes,
    "teager_kaiser_desa2_demodulation": _desa,
    "complex_step_derivative_gradient": _complexstep,
}


def oracle(method, rows):
    return _METHODS[method](rows)
