"""Independent oracle for the s02_numerics pack (SYNTHETIC inputs)."""

import math

import numpy as np
from scipy import integrate, interpolate, optimize, special


def _col(rows, key):
    return np.array([float(r[key]) for r in rows])


def romberg_richardson_integration(rows):
    rows = sorted(rows, key=lambda r: int(r["index"]))
    x, f = _col(rows, "x"), _col(rows, "f")
    table, out = [], []
    for k in range(6):
        v = f[:: 2 ** (5 - k)]
        row = [float(integrate.trapezoid(v, dx=(x[-1] - x[0]) / 2**k))]
        for j in range(1, k + 1):
            row.append(row[j - 1] + (row[j - 1] - table[k - 1][j - 1]) / (4**j - 1))
        table.append(row)
        out.append({"level": k, "trapezoid": row[0], "romberg": row[k]})
    return out


def clenshaw_curtis_quadrature(rows):
    rows = sorted(rows, key=lambda r: int(r["j"]))
    f = _col(rows, "f")
    n = 16
    h = np.ones(n + 1)
    h[0] = h[n] = 0.5
    j = np.arange(n + 1)
    a = np.array([2 / n * np.sum(h * f * np.cos(np.pi * j * k / n)) for k in range(n + 1)])
    total = sum(h[k] * a[k] * 2 / (1 - k * k) for k in range(0, n + 1, 2))
    return [{"integral": float(total), "a0": float(a[0]), "a8": float(a[8]), "a16": float(a[16])}]


def adaptive_simpson_quadrature(rows):
    peaks = [(float(r["center"]), float(r["width"]), float(r["height"])) for r in rows]
    cache = {}

    def f(x):
        if x not in cache:
            cache[x] = sum(h / (1 + ((x - c) / w) ** 2) for c, w, h in peaks)
        return cache[x]

    def simpson(a, b):
        return (b - a) / 6 * (f(a) + 4 * f((a + b) / 2) + f(b))

    stack = [(0.0, 1.0, 1e-6, 0)]
    parts, depths = [], []
    while stack:
        a, b, tol, d = stack.pop()
        m = (a + b) / 2
        s, s2 = simpson(a, b), simpson(a, m) + simpson(m, b)
        if abs(s2 - s) <= 15 * tol or d == 30:
            parts.append(s2 + (s2 - s) / 15)
            depths.append(d)
        else:
            stack += [(m, b, tol / 2, d + 1), (a, m, tol / 2, d + 1)]
    return [{"integral": math.fsum(parts), "accepted_intervals": len(parts),
             "max_depth": max(depths), "function_points": len(cache)}]


def fornberg_finite_difference_weights(rows):
    rows = sorted(rows, key=lambda r: int(r["node"]))
    x, f = _col(rows, "x"), _col(rows, "f")
    n = len(x)
    vander = np.array([x**p for p in range(n)])
    weights = []
    for order in (1, 2):
        rhs = np.zeros(n)
        rhs[order] = math.factorial(order)
        weights.append(np.linalg.solve(vander, rhs))
    d1, d2 = weights
    return [{"node": int(r["node"]), "weight_d1": float(d1[i]), "weight_d2": float(d2[i]),
             "contribution_d1": float(d1[i] * f[i]), "contribution_d2": float(d2[i] * f[i])}
            for i, r in enumerate(rows)]


def natural_cubic_spline_interpolation(rows):
    rows = sorted(rows, key=lambda r: float(r["x"]))
    x, y = _col(rows, "x"), _col(rows, "y")
    s = interpolate.CubicSpline(x, y, bc_type="natural")
    out = []
    for k in range(len(x) - 1):
        m = (x[k] + x[k + 1]) / 2
        out.append({"interval": k, "second_derivative_left": float(s(x[k], 2)),
                    "midpoint_value": float(s(m)), "midpoint_slope": float(s(m, 1)),
                    "integral": float(s.integrate(x[k], x[k + 1]))})
    return out


def fritsch_carlson_monotone_hermite(rows):
    rows = sorted(rows, key=lambda r: float(r["x"]))
    x, y = _col(rows, "x"), _col(rows, "y")
    d = np.diff(y) / np.diff(x)
    m = [d[0]] + [0.0 if d[k - 1] * d[k] <= 0 else (d[k - 1] + d[k]) / 2
                  for k in range(1, len(d))] + [d[-1]]
    for k in range(len(d)):
        if d[k] == 0:
            m[k] = m[k + 1] = 0.0
            continue
        a, b = m[k] / d[k], m[k + 1] / d[k]
        if a * a + b * b > 9:
            tau = 3 / math.sqrt(a * a + b * b)
            m[k], m[k + 1] = tau * a * d[k], tau * b * d[k]
    s = interpolate.CubicHermiteSpline(x, y, m)
    return [{"interval": k, "tangent_left": float(m[k]), "tangent_right": float(m[k + 1]),
             "midpoint_value": float(s((x[k] + x[k + 1]) / 2))} for k in range(len(d))]


def barycentric_lagrange_interpolation(rows):
    x, f = _col(rows, "x"), _col(rows, "f")
    out = []
    for t in (-0.9, -0.5, 0.1, 0.6, 0.95):
        basis = [np.prod([(t - x[k]) / (x[j] - x[k]) for k in range(len(x)) if k != j])
                 for j in range(len(x))]
        out.append({"t": t, "value": float(np.dot(basis, f)),
                    "lebesgue_function": float(np.sum(np.abs(basis)))})
    return out


def keys_cubic_convolution_interpolation(rows):
    def k(s):
        t = abs(s)
        if t <= 1:
            return 1.5 * t**3 - 2.5 * t**2 + 1
        if t < 2:
            return -0.5 * t**3 + 2.5 * t**2 - 4 * t + 2
        return 0.0

    def dk(s):
        t = abs(s)
        if t <= 1:
            v = 4.5 * t**2 - 5 * t
        elif t < 2:
            v = -1.5 * t**2 + 5 * t - 4
        else:
            v = 0.0
        return math.copysign(1.0, s) * v

    data = [(int(r["i"]), int(r["j"]), float(r["value"])) for r in rows]
    return [{"u": u, "v": v,
             "value": float(sum(z * k(u - i) * k(v - j) for i, j, z in data)),
             "du": float(sum(z * dk(u - i) * k(v - j) for i, j, z in data))}
            for u, v in ((1.25, 2.75), (2.5, 2.5), (3.8, 1.1), (1.6, 3.4))]


def multiquadric_rbf_interpolation(rows):
    p = np.column_stack([_col(rows, "x"), _col(rows, "y")])
    z = _col(rows, "z")
    n = len(z)
    poly = np.column_stack([np.ones(n), p])
    phi = np.sqrt(np.sum((p[:, None] - p[None]) ** 2, axis=2) + 0.25)
    a = np.block([[phi, poly], [poly.T, np.zeros((3, 3))]])
    sol = np.linalg.solve(a, np.concatenate([z, np.zeros(3)]))
    c, b = sol[:n], sol[n:]
    out = []
    for x, y in ((0.0, 0.0), (0.25, 0.25), (-0.2, 0.15)):
        r2 = np.sum((p - [x, y]) ** 2, axis=1)
        val = c @ np.sqrt(r2 + 0.25) + b @ [1, x, y]
        out.append({"x": x, "y": y, "value": float(val), "b0": float(b[0]),
                    "b1": float(b[1]), "b2": float(b[2])})
    return out


def logistic_superstable_newton_feigenbaum(rows):
    out, rs = [], []
    for row in rows:
        k, period, r = int(row["k"]), int(row["period"]), float(row["initial_r"])
        for _ in range(100):
            x, dx = 0.5, 0.0
            for _ in range(period):
                x, dx = r * x * (1 - x), x * (1 - x) + r * (1 - 2 * x) * dx
            step = (x - 0.5) / dx
            r -= step
            if abs(step) < 1e-15:
                break
        x = 0.5
        for _ in range(period // 2):
            x = r * x * (1 - x)
        rs.append(r)
        i = len(rs) - 1
        delta = (rs[i - 1] - rs[i - 2]) / (rs[i] - rs[i - 1]) if k >= 2 else 0.0
        out.append({"k": k, "r": float(r), "orbit_distance": float(x - 0.5) if k else 0.0,
                    "delta_estimate": float(delta)})
    return out


def steffensen_aitken_fixed_point(rows):
    out = []
    for row in rows:
        r, x = float(row["r"]), float(row["x0"])

        def g(v):
            return r * v * (1 - v)

        def step(v):
            x1 = g(v)
            x2 = g(x1)
            den = x2 - 2 * x1 + v
            return v if den == 0 else v - (x1 - v) ** 2 / den

        x = step(step(x))
        second = x
        for _ in range(200):
            if abs(g(x) - x) < 1e-13:
                break
            x = step(x)
        out.append({"case": int(row["case"]), "second_iterate": second, "fixed_point": x,
                    "multiplier": r * (1 - 2 * x)})
    return out


def durand_kerner_simultaneous_roots(rows):
    coef = {int(r["power"]): float(r["coefficient"]) for r in rows}
    poly = np.array([coef.get(p, 0.0) for p in range(max(coef), -1, -1)])
    der = np.polyder(poly)
    roots = []
    for z in np.roots(poly):
        for _ in range(5):
            z = z - np.polyval(poly, z) / np.polyval(der, z)
        z = complex(z)
        if abs(z.imag) < 1e-9:
            z = complex(z.real, 0.0)
        roots.append(z)
    roots.sort(key=lambda z: z.real)
    groups = [[roots[0]]]
    for z in roots[1:]:
        if z.real - groups[-1][-1].real <= 1e-8:
            groups[-1].append(z)
        else:
            groups.append([z])
    return [{"real": z.real, "imag": z.imag, "modulus": abs(z),
             "derivative_modulus": float(abs(np.polyval(der, z)))}
            for g in groups for z in sorted(g, key=lambda w: w.imag)]


def illinois_false_position_level_set(rows):
    out = []
    for row in rows:
        y, level = float(row["y"]), float(row["level"])

        def g(x):
            return math.sin(x * x + y**3) - level

        a, b = float(row["lower"]), float(row["upper"])
        fa, fb = g(a), g(b)
        third, c = None, b
        for it in range(1, 200):
            c = b - fb * (b - a) / (fb - fa)
            fc = g(c)
            if it == 3:
                third = c
            if fc * fb < 0:
                a, fa = b, fb
            else:
                fa /= 2
            b, fb = c, fc
            if abs(fc) < 1e-13:
                break
        norm = abs(math.cos(c * c + y**3)) * math.hypot(2 * c, 3 * y * y)
        out.append({"ray": int(row["ray"]), "third_iterate": c if third is None else third,
                    "root": c, "gradient_norm": norm})
    return out


def marching_squares_isoline_length(rows):
    v = {(int(r["i"]), int(r["j"])): float(r["value"]) for r in rows}
    out = []
    for level in (-0.35, 0.15, 0.65):
        segments, length, saddles = 0, 0.0, 0
        for i in range(6):
            for j in range(6):
                c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                above = [v[p] > level for p in c]
                cross = {}
                for e in range(4):
                    p, q = c[e], c[(e + 1) % 4]
                    if above[e] != above[(e + 1) % 4]:
                        t = (level - v[p]) / (v[q] - v[p])
                        cross[e] = (0.5 * (p[0] + t * (q[0] - p[0])) - 1.5,
                                    0.5 * (p[1] + t * (q[1] - p[1])) - 1.5)
                pairs = []
                if len(cross) == 2:
                    pairs = [tuple(cross.values())]
                elif len(cross) == 4:
                    saddles += 1
                    centre = sum(v[p] for p in c) / 4 > level
                    pairs = [(cross[(e - 1) % 4], cross[e]) for e in range(4)
                             if above[e] != centre]
                for a, b in pairs:
                    segments += 1
                    length += math.dist(a, b)
        out.append({"level": level, "segments": segments, "total_length": length,
                    "saddle_cells": saddles})
    return out


def _lorenz(rows):
    d = {r["variable"]: r for r in rows}
    y0 = np.array([float(d[k]["initial"]) for k in "xyz"])
    s, rho, beta = (float(d[k]["parameter"]) for k in "xyz")

    def f(u):
        x, y, z = u
        return np.array([s * (y - x), x * (rho - z) - y, x * y - beta * z])

    def jac(u):
        x, y, z = u
        return np.array([[-s, s, 0], [rho - z, -1, -x], [y, x, -beta]])

    return y0, f, jac


def _rk4(f, u, h):
    k1 = f(u)
    k2 = f(u + h / 2 * k1)
    k3 = f(u + h / 2 * k2)
    k4 = f(u + h * k3)
    return u + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)


def dormand_prince_adaptive_step_control(rows):
    y, f, _ = _lorenz(rows)
    a = integrate.RK45.A
    b5 = integrate.RK45.B
    e = integrate.RK45.E  # b4 - b5 up to sign
    t, h, acc, rej = 0.0, 0.01, 0, 0
    while 0.5 - t >= 1e-12:
        h = min(h, 0.5 - t)
        k = [f(y)]
        for s in range(1, 6):
            k.append(f(y + h * sum(a[s][j] * k[j] for j in range(s))))
        y5 = y + h * sum(b5[j] * k[j] for j in range(6))
        k.append(f(y5))
        err_vec = h * sum(e[j] * k[j] for j in range(7))
        sc = 1e-6 + 1e-6 * np.maximum(np.abs(y), np.abs(y5))
        err = float(np.sqrt(np.mean((err_vec / sc) ** 2)))
        if err <= 1:
            t += h
            y = y5
            acc += 1
        else:
            rej += 1
        h *= 5 if err == 0 else min(5, max(0.2, 0.9 * err ** (-0.2)))
    return [{"accepted_steps": acc, "rejected_steps": rej, "x": float(y[0]),
             "y": float(y[1]), "z": float(y[2])}]


def adams_bashforth_moulton_predictor_corrector(rows):
    y, f, _ = _lorenz(rows)
    h = 0.005
    ys = [y]
    for _ in range(3):
        ys.append(_rk4(f, ys[-1], h))
    fs = [f(u) for u in ys]
    out = []
    for n in range(4, 101):
        pred = ys[-1] + h / 24 * (55 * fs[-1] - 59 * fs[-2] + 37 * fs[-3] - 9 * fs[-4])
        corr = ys[-1] + h / 24 * (9 * f(pred) + 19 * fs[-1] - 5 * fs[-2] + fs[-3])
        ys.append(corr)
        fs.append(f(corr))
        if n in (25, 50, 75, 100):
            out.append({"step": n, "x": float(corr[0]), "y": float(corr[1]),
                        "z": float(corr[2]),
                        "milne_error_x": float(19 / 270 * abs(corr[0] - pred[0]))})
    return out


def bdf2_implicit_newton_integration(rows):
    y0, f, jac = _lorenz(rows)
    h = 0.01

    def solve(const, coef, start):
        u = start.copy()
        for _ in range(60):
            d = np.linalg.solve(np.eye(3) - coef * jac(u), u - const - coef * f(u))
            u = u - d
            if np.max(np.abs(d)) < 1e-13:
                break
        return u

    ys = [y0, solve(y0, h, y0)]
    for _ in range(2, 61):
        ys.append(solve((4 * ys[-1] - ys[-2]) / 3, 2 * h / 3, ys[-1]))
    return [{"step": n, "x": float(ys[n][0]), "y": float(ys[n][1]), "z": float(ys[n][2])}
            for n in (1, 15, 30, 45, 60)]


def henon_poincare_section_crossings(rows):
    y, f, _ = _lorenz(rows)
    h, out = 0.005, []

    def g(s):  # state (x, y, t) as a function of z; z passed as 4th component
        d = f(np.array([s[0], s[1], s[3]]))
        return np.array([d[0] / d[2], d[1] / d[2], 1 / d[2], 1.0])

    for n in range(600):
        nxt = _rk4(f, y, h)
        if y[2] < 27 <= nxt[2]:
            s = _rk4(g, np.array([y[0], y[1], n * h, y[2]]), 27 - y[2])
            out.append({"crossing": len(out) + 1, "time": float(s[2]), "x": float(s[0]),
                        "y": float(s[1])})
        y = nxt
    return out


def lentz_continued_fraction_incomplete_gamma(rows):
    out = []
    for r in rows:
        gain, a, scale, t = (float(r[k]) for k in ("gain", "shape", "scale", "time"))
        x = t / scale
        pdf = math.exp((a - 1) * math.log(x) - x - math.lgamma(a))
        out.append({"response": int(r["response"]),
                    "method": "series" if x < a + 1 else "continued_fraction",
                    "step": float(gain * special.gammainc(a, x)),
                    "impulse": gain * pdf / scale})
    return out


def tanh_sinh_hantush_well_function(rows):
    out = []
    for r in rows:
        u, beta = float(r["u"]), float(r["beta"])
        # substitution y = exp(s)
        w = integrate.quad(lambda s: math.exp(-math.exp(s) - beta**2 / 4 * math.exp(-s)),
                           math.log(u), math.log(800.0), epsabs=0, epsrel=1e-13,
                           limit=400)[0]
        out.append({"well": int(r["well"]), "W": w,
                    "fraction_of_steady": float(w / (2 * special.k0(beta)))})
    return out


def gaver_stehfest_laplace_inversion(rows):
    fact = math.factorial

    def invert(t, a, b, n):
        m = n // 2
        total = []
        for k in range(1, n + 1):
            v = sum(j**m * fact(2 * j) / (fact(m - j) * fact(j) * fact(j - 1)
                                          * fact(k - j) * fact(2 * j - k))
                    for j in range((k + 1) // 2, min(k, m) + 1))
            s = k * math.log(2) / t
            total.append((-1) ** (k + m) * v / ((s + a) * (s + b + math.sqrt(s))))
        return math.log(2) / t * math.fsum(total)

    out = []
    for r in rows:
        t, a, b = float(r["time"]), float(r["a"]), float(r["b"])
        out.append({"evaluation": int(r["evaluation"]), "order10": invert(t, a, b, 10),
                    "order8": invert(t, a, b, 8)})
    return out


def miller_backward_bessel_recurrence(rows):
    out = []
    for r in rows:
        x = float(r["radius"])
        row = {"point": int(r["point"])}
        for n in (0, 1, 5, 10):
            row[f"j{n}"] = float(special.jv(n, x))
        out.append(row)
    return out


def successive_over_relaxation_poisson(rows):
    f = np.zeros((9, 9))
    for r in rows:
        f[int(r["i"]), int(r["j"])] = float(r["source"])
    u = np.zeros((9, 9))
    h2 = 1 / 64
    w = 2 / (1 + math.sin(math.pi / 8))
    for _ in range(12):
        for i in range(1, 8):
            for j in range(1, 8):
                gs = (u[i - 1, j] + u[i + 1, j] + u[i, j - 1] + u[i, j + 1] + h2 * f[i, j]) / 4
                u[i, j] += w * (gs - u[i, j])
    lap = (4 * u[1:8, 1:8] - u[:7, 1:8] - u[2:, 1:8] - u[1:8, :7] - u[1:8, 2:]) / h2
    return [{"center": float(u[4, 4]), "max_abs_u": float(np.abs(u).max()),
             "sum_u": float(u.sum()),
             "residual_l2": float(np.linalg.norm(f[1:8, 1:8] - lap))}]


def jacobi_preconditioned_conjugate_gradient(rows):
    rows = sorted(rows, key=lambda r: int(r["i"]))
    diag, coup, b = _col(rows, "diagonal"), _col(rows, "coupling"), _col(rows, "rhs")
    a = np.diag(diag)
    for i in range(11):
        a[i, i + 1] = a[i + 1, i] = coup[i]
    for i in range(8):
        a[i, i + 4] = a[i + 4, i] = 0.5
    x, r = np.zeros(12), b.copy()
    z = r / diag
    p, out = z.copy(), []
    for k in range(1, 5):
        ap = a @ p
        alpha = (r @ z) / (p @ ap)
        x = x + alpha * p
        rn = r - alpha * ap
        zn = rn / diag
        p = zn + (rn @ zn) / (r @ z) * p
        r, z = rn, zn
        out.append({"iteration": k, "alpha": float(alpha),
                    "residual_norm": float(np.linalg.norm(r)),
                    "energy": float(0.5 * x @ a @ x - b @ x)})
    return out


def crank_nicolson_heat_diffusion(rows):
    rows = sorted(rows, key=lambda r: int(r["node"]))
    u = _col(rows, "u0")[1:20]
    ratio = 0.005 / 0.05**2
    lap = np.diag(-2 * np.ones(19)) + np.diag(np.ones(18), 1) + np.diag(np.ones(18), -1)
    left = np.eye(19) - ratio / 2 * lap
    right = np.eye(19) + ratio / 2 * lap
    for _ in range(10):
        u = np.linalg.solve(left, right @ u)
    return [{"node": n, "u": float(u[n - 1]), "explicit_stability_ratio": ratio}
            for n in (2, 5, 7, 10, 15, 18)]


def linear_triangle_finite_element_poisson(rows):
    nodes = {int(r["id"]): (float(r["a"]), float(r["b"]), int(float(r["c"])))
             for r in rows if r["kind"] == "node"}
    index = {n: i for i, n in enumerate(sorted(nodes))}
    k = np.zeros((len(index), len(index)))
    load = np.zeros(len(index))
    for r in rows:
        if r["kind"] != "triangle":
            continue
        ids = [int(float(r[c])) for c in "abc"]
        m = np.array([[1, nodes[n][0], nodes[n][1]] for n in ids])
        area = abs(np.linalg.det(m)) / 2
        grad = np.linalg.inv(m)[1:]
        loc = area * grad.T @ grad
        f = 1 + sum(nodes[n][0] for n in ids) / 3
        for p, n in enumerate(ids):
            load[index[n]] += area * f / 3
            for q, o in enumerate(ids):
                k[index[n], index[o]] += loc[p, q]
    free = [n for n in sorted(nodes) if nodes[n][2] == 1]
    ix = [index[n] for n in free]
    u = np.linalg.solve(k[np.ix_(ix, ix)], load[ix])
    return [{"node": n, "u": float(u[i]), "load": float(load[index[n]]),
             "diagonal_stiffness": float(k[index[n], index[n]])} for i, n in enumerate(free)]


def lanczos_tridiagonalization_ritz_values(rows):
    lap = np.zeros((10, 10))
    for r in rows:
        i, j, w = int(r["source"]), int(r["target"]), float(r["weight"])
        lap[i, i] += w
        lap[j, j] += w
        lap[i, j] -= w
        lap[j, i] -= w
    q = np.arange(1.0, 11.0)
    basis = [q / np.linalg.norm(q)]
    alpha, beta = [], []
    for _ in range(4):
        w = lap @ basis[-1]
        alpha.append(float(basis[-1] @ w))
        for _ in range(2):
            for v in basis:
                w = w - (v @ w) * v
        beta.append(float(np.linalg.norm(w)))
        basis.append(w / beta[-1])
    t = np.diag(alpha) + np.diag(beta[:3], 1) + np.diag(beta[:3], -1)
    val, vec = np.linalg.eigh(t)
    return [{"index": i + 1, "ritz_value": float(val[i]),
             "residual_bound": float(beta[3] * abs(vec[-1, i]))} for i in range(4)]


def levenberg_marquardt_sinusoid_fit(rows):
    x, y = _col(rows, "x"), _col(rows, "y")

    def res(p):
        return p[0] * np.sin(p[1] * x + p[2]) - y

    def jac(p):
        s, c = np.sin(p[1] * x + p[2]), np.cos(p[1] * x + p[2])
        return np.column_stack([s, p[0] * x * c, p[0] * c])

    sol = optimize.least_squares(res, [2, 1.6, 0.4], jac=jac, method="lm",
                                 xtol=1e-15, ftol=1e-15, gtol=1e-15)
    p = sol.x
    for _ in range(5):
        p = p - np.linalg.lstsq(jac(p), res(p), rcond=None)[0]
    rss = float(np.sum(res(p) ** 2))
    cov = rss / (len(x) - 3) * np.linalg.inv(jac(p).T @ jac(p))
    return [{"amplitude": float(p[0]), "frequency": float(p[1]), "phase": float(p[2]),
             "rss": rss, "se_frequency": float(math.sqrt(cov[1, 1]))}]


def golub_welsch_gauss_hermite_lognormal(rows):
    nodes, weights = np.polynomial.hermite_e.hermegauss(7)
    weights = weights / weights.sum()
    out = []
    for r in rows:
        mu, sigma, thr = float(r["mu"]), float(r["sigma"]), float(r["threshold"])
        x = np.exp(mu + sigma * nodes)
        g = x / (x + thr)
        mean = float(weights @ g)
        out.append({"variable": int(r["variable"]), "mean": mean,
                    "variance": float(weights @ (g - mean) ** 2),
                    "largest_node": float(nodes[-1]),
                    "largest_node_weight": float(weights[-1])})
    return out


def polynomial_chaos_hermite_projection(rows):
    out = []
    for r in rows:
        a, b, c = float(r["a"]), float(r["b"]), float(r["c"])
        quad = [b, 0, 2 * b, 0, 0]  # E[b Z^2 He_k]
        sine = [0, 1, 0, -1, 0]  # E[sin(Z) He_k] * exp(1/2)
        y = [(a**k * math.exp(a * a / 2) + quad[k] + c * sine[k] * math.exp(-0.5))
             / math.factorial(k) for k in range(5)]
        row = {"model": int(r["model"])}
        row.update({f"y{k}": float(y[k]) for k in range(5)})
        row["truncated_variance"] = float(sum(math.factorial(k) * y[k] ** 2
                                              for k in range(1, 5)))
        out.append(row)
    return out


def oracle(method, rows):
    return globals()[method](rows)
