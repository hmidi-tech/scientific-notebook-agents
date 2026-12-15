"""Independent oracle for pack g02_grounded, written from spec.json instructions only."""

import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import logsumexp
from scipy.stats import norm


def _signal(rows):
    return np.array([[float(r[k]) for k in ("x1", "x2", "x3")] for r in rows])


def _coster(x):
    z = np.zeros((1, x.shape[1]))
    s1 = np.vstack([z, np.cumsum(x, axis=0)])
    s2 = np.vstack([z, np.cumsum(x * x, axis=0)])

    def cost(a, b):
        total = s1[b] - s1[a]
        return float(np.sum(s2[b] - s2[a] - total * total / (b - a)))

    return cost


def _binseg(rows):
    x = _signal(rows)
    c = _coster(x)
    segments = [(0, len(x))]
    out = []
    for step in range(1, 5):
        gain, s, a, b = max(
            ((c(a, b) - c(a, s) - c(s, b), s, a, b)
             for a, b in segments for s in range(a + 2, b - 1)),
            key=lambda item: (item[0], -item[1]),
        )
        segments.remove((a, b))
        segments += [(a, s), (s, b)]
        out.append({"step": step, "breakpoint": int(s), "gain": float(gain),
                    "total_cost": float(sum(c(*seg) for seg in segments))})
    return out


def _bottom_up(rows):
    x = _signal(rows)
    c = _coster(x)
    edges = list(range(0, len(x) + 1, 2))
    while len(edges) - 1 > 5:
        i = min(range(1, len(edges) - 1),
                key=lambda i: (c(edges[i - 1], edges[i + 1]) - c(edges[i - 1], edges[i])
                               - c(edges[i], edges[i + 1]), edges[i]))
        del edges[i]
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        seg = x[a:b]
        mean = seg.mean(axis=0)
        out.append({"start": int(a), "end": int(b), "cost": float(((seg - mean) ** 2).sum()),
                    "mean_x1": float(mean[0]), "mean_x2": float(mean[1]),
                    "mean_x3": float(mean[2])})
    return out


def _window(rows):
    x = _signal(rows)
    c = _coster(x)
    w = 8
    d = {s: c(s - w, s + w) - c(s - w, s) - c(s, s + w) for s in range(w, len(x) - w + 1)}
    live = set(d)
    chosen = []
    for rank in range(1, 5):
        s = max(live, key=lambda u: (d[u], -u))
        chosen.append((s, rank))
        live = {u for u in live if abs(u - s) >= w}
    return [{"breakpoint": int(s), "discrepancy": float(d[s]), "selection_rank": rank}
            for s, rank in sorted(chosen)]


def _bocpd(rows):
    x = _signal(rows)
    h = 1.0 / 15.0
    logp = np.array([0.0])
    out = []
    wanted = {5, 11, 17, 23, 29, 35, 41, 47, 53, 59}
    for t in range(len(x)):
        joint = np.empty(len(logp))
        for r in range(len(logp)):
            v = 1.0 / (1.0 / 9.0 + r / 4.0)
            mean = v * x[t - r:t].sum(axis=0) / 4.0
            joint[r] = logp[r] + norm.logpdf(x[t], mean, math.sqrt(4.0 + v)).sum()
        new = np.concatenate([[logsumexp(joint) + math.log(h)], joint + math.log1p(-h)])
        logp = new - logsumexp(new)
        if t in wanted:
            p = np.exp(logp)
            best = int(np.argmax(p))
            out.append({"t": t, "map_run_length": best,
                        "expected_run_length": float(np.dot(np.arange(len(p)), p)),
                        "map_probability": float(p[best])})
    return out


def _subpixel(rows):
    eps = 1.7 ** 2
    r2 = 49.7 ** 2
    offsets = (np.arange(16) + 0.5) / 16.0
    out = []
    for row in sorted(rows, key=lambda r: int(r["cell_id"])):
        i, j = int(row["i"]), int(row["j"])
        dx = i + offsets - 50.0
        dy = j + offsets - 50.0
        f = float(np.mean(np.add.outer(dx * dx, dy * dy) < r2))
        inside = (i + 0.5 - 50.0) ** 2 + (j + 0.5 - 50.0) ** 2 < r2
        out.append({"cell_id": int(row["cell_id"]), "fill_fraction": f,
                    "staircase_permittivity": float(eps if inside else 1.0),
                    "eps_parallel": float(f * eps + (1 - f)),
                    "eps_perpendicular": float(1.0 / (f / eps + (1 - f)))})
    return out


def _yee(rows):
    out = []
    for row in sorted(rows, key=lambda r: int(r["case_id"])):
        n = float(row["refractive_index"])
        cells = float(row["cells_per_vacuum_wavelength"])
        a = math.radians(float(row["angle_deg"]))
        s = float(row["courant_number"])
        w = 2 * math.pi / cells
        lhs = (n * math.sin(w * s / 2) / s) ** 2

        def residual(k):
            return (math.sin(k * math.cos(a) / 2) ** 2
                    + math.sin(k * math.sin(a) / 2) ** 2 - lhs)

        lo, hi = 0.0, 0.001
        while residual(hi) < 0:
            lo, hi = hi, hi + 0.001
            if hi > 20:
                raise ValueError("no propagating root")
        k = float(brentq(residual, lo, hi, xtol=1e-16, rtol=4 * np.finfo(float).eps))
        out.append({"case_id": int(row["case_id"]), "numerical_wavenumber": k,
                    "phase_velocity_ratio": float(n * w / k),
                    "phase_error_deg_per_vacuum_wavelength":
                        float(math.degrees((k - n * w) * cells))})
    return out


def _pml(rows):
    eta = 376.730313668
    out = []
    for row in sorted(rows, key=lambda r: int(r["profile_id"])):
        cells = int(row["thickness_cells"])
        dx = float(row["grid_spacing_m"])
        m = float(row["grading_order"])
        r0 = float(row["target_normal_reflection"])
        cos = math.cos(math.radians(float(row["angle_deg"])))
        length = cells * dx
        smax = -(m + 1) * math.log(r0) / (2 * eta * length)
        integral = smax * length / (m + 1)
        mids = (np.arange(cells) + 0.5) * dx
        sampled = dx * float(np.sum(smax * (mids / length) ** m))
        out.append({"profile_id": int(row["profile_id"]), "sigma_max": float(smax),
                    "reflection_continuous": float(math.exp(-2 * eta * cos * integral)),
                    "reflection_sampled": float(math.exp(-2 * eta * cos * sampled))})
    return out


def _refract(d, normal, ratio):
    """Vector Snell law; normal points against the incoming direction d."""
    cos_i = -float(np.dot(normal, d))
    cos_t = math.sqrt(1 - ratio ** 2 * (1 - cos_i ** 2))
    return ratio * d + (ratio * cos_i - cos_t) * normal


def _lens(rows):
    radius, n = 5.0, 1.7
    out = []
    for row in sorted(rows, key=lambda r: int(r["ray_id"])):
        h = float(row["height_um"])
        p1 = np.array([-math.sqrt(radius ** 2 - h ** 2), h])
        d1 = _refract(np.array([1.0, 0.0]), p1 / radius, 1 / n)
        p2 = p1 - 2 * float(np.dot(p1, d1)) * d1
        d2 = _refract(d1, -p2 / radius, n)
        cross = float(p2[0] - p2[1] * d2[0] / d2[1])
        out.append({"ray_id": int(row["ray_id"]),
                    "deviation_deg": float(math.degrees(math.atan2(-d2[1], d2[0]))),
                    "axis_crossing_um": cross,
                    "longitudinal_aberration_um": float(cross - n * radius / (2 * (n - 1)))})
    return out


_METHODS = {
    "binary_segmentation_l2_changepoints": _binseg,
    "bottom_up_merging_segmentation": _bottom_up,
    "sliding_window_discrepancy_peaks": _window,
    "bayesian_online_changepoint_run_length": _bocpd,
    "subpixel_permittivity_smoothing_cylinder": _subpixel,
    "yee_grid_numerical_dispersion_anisotropy": _yee,
    "graded_pml_reflection_design": _pml,
    "exact_ray_trace_cylindrical_lens_aberration": _lens,
}


def oracle(method, rows):
    return _METHODS[method](rows)
