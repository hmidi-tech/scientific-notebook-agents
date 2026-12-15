"""Independent oracle for pack g01_grounded, written from spec.json only."""

import math

import numpy as np
from scipy.signal import convolve2d
from scipy.stats import binom


def _board(rows):
    ordered = sorted(rows, key=lambda r: int(r["row"]))
    return np.array([[1 if c == "#" else 0 for c in r["cells"]] for r in ordered], dtype=int)


def _step(b):
    kernel = np.ones((3, 3), dtype=int)
    kernel[1, 1] = 0
    n = convolve2d(b, kernel, mode="same", boundary="wrap")
    return ((n == 3) | ((b == 1) & (n == 2))).astype(int)


def _mean_field(rows):
    def f(p):
        p2, p3 = binom.pmf([2, 3], 8, p)
        return float(p * (p2 + p3) + (1 - p) * p3)

    b = _board(rows)
    prev = m = float(b.mean())
    out = []
    for t in range(1, 9):
        b = _step(b)
        d = float(b.mean())
        pred, m = f(prev), f(m)
        out.append({"generation": t, "observed_density": d, "one_step_prediction": pred,
                    "iterated_mean_field": m, "closure_error": d - pred})
        prev = d
    return out


def _damage(rows):
    base = _board(rows)
    copies = []
    for idx in np.ndindex(base.shape):
        c = base.copy()
        c[idx] ^= 1
        copies.append(c)
    out = []
    for t in range(1, 9):
        base = _step(base)
        copies = [_step(c) for c in copies]
        h = [int(np.count_nonzero(c != base)) for c in copies]
        out.append({"generation": t, "mean_damage": float(sum(h) / len(h)),
                    "surviving_fraction": float(sum(v > 0 for v in h) / len(h)),
                    "max_damage": int(max(h))})
    return out


def _block_entropy(rows):
    def entropy(counts):
        p = np.asarray(counts, dtype=float)
        p = p[p > 0] / p.sum()
        return float(-(p * np.log2(p)).sum()) + 0.0

    b = _board(rows)
    out = []
    for t in range(9):
        code = (b + 2 * np.roll(b, -1, 1) + 4 * np.roll(b, -1, 0)
                + 8 * np.roll(b, (-1, -1), (0, 1)))
        counts = np.bincount(code.ravel(), minlength=16)
        block = entropy(counts)
        cell = entropy([b.sum(), b.size - b.sum()])
        out.append({"generation": t, "block_entropy_bits": block, "cell_entropy_bits": cell,
                    "total_correlation_bits": 4 * cell - block,
                    "distinct_blocks": int(np.count_nonzero(counts))})
        b = _step(b)
    return out


def _attractor(rows):
    out = []
    for label in sorted({r["board"] for r in rows}):
        b = _board([r for r in rows if r["board"] == label])
        seen, populations = {}, []
        while b.tobytes() not in seen:
            seen[b.tobytes()] = len(populations)
            populations.append(int(b.sum()))
            b = _step(b)
        start = seen[b.tobytes()]
        cycle = populations[start:]
        out.append({"board": label, "transient": start, "period": len(cycle),
                    "min_cycle_population": min(cycle),
                    "mean_cycle_population": float(sum(cycle) / len(cycle))})
    return out


def _tone(r):
    fs, fc, fm = float(r["sample_rate"]), float(r["carrier_hz"]), float(r["modulator_hz"])
    index = float(r["index"])
    t = np.arange(int(r["n_samples"])) / fs
    x = np.sin(2 * np.pi * (fc * t + index * np.sin(2 * np.pi * fm * t)))
    return fs, fc, fm, index, t, x


def _desa2(rows):
    def psi(s):
        return s[1:-1] ** 2 - s[:-2] * s[2:]

    out = []
    for r in rows:
        fs, fc, fm, index, t, x = _tone(r)
        y = x[2:] - x[:-2]          # y[n] for n = 1..N-2
        py = psi(y)                 # n = 2..N-3
        px = psi(x)[1:-1]           # n = 2..N-3
        f = fs / (2 * np.pi) * 0.5 * np.arccos(1 - py / (2 * px))
        ref = fc + index * 2 * np.pi * fm * np.cos(2 * np.pi * fm * t[2:-2])
        err = f - ref
        out.append({"setting": r["setting"], "mean_estimate_hz": float(f.mean()),
                    "rmse_hz": float(np.sqrt(np.mean(err ** 2))),
                    "max_abs_error_hz": float(np.abs(err).max()),
                    "estimated_half_swing_hz": float(np.ptp(f) / 2)})
    return out


def _zero_crossing(rows):
    out = []
    for r in rows:
        fs, *_, x = _tone(r)
        n = np.nonzero((x[:-1] < 0) & (x[1:] >= 0))[0]
        times = (n + (-x[n]) / (x[n + 1] - x[n])) / fs
        cyc = 1.0 / np.diff(times)
        out.append({"setting": r["setting"], "crossings": int(len(times)),
                    "mean_frequency_hz": float((len(times) - 1) / (times[-1] - times[0])),
                    "min_cycle_hz": float(cyc.min()), "max_cycle_hz": float(cyc.max()),
                    "half_swing_hz": float((cyc.max() - cyc.min()) / 2)})
    return out


def _pcm(rows):
    out = []
    for r in rows:
        *_, x = _tone(r)
        s = float(r["gain"]) * x
        q = 2 ** (int(r["bits"]) - 1) - 1
        c = np.fix(s * q).astype(np.int64)
        e = s - c / q
        out.append({"bits": int(r["bits"]),
                    "sqnr_db": float(10 * np.log10(np.sum(s ** 2) / np.sum(e ** 2))),
                    "rms_error_lsb": float(np.sqrt(np.mean(e ** 2)) * q),
                    "max_abs_error_lsb": float(np.abs(e).max() * q),
                    "distinct_codes": int(np.unique(c).size)})
    return out


def _field(p):
    x, y = p
    return np.array([-1 - x ** 2 + y, 1 + x - y ** 2])


def _jacobian(p):
    x, y = p
    return np.array([[-2 * x, 1.0], [1.0, -2 * y]])


def _newton(rows):
    found = []  # [point, count]
    for r in rows:
        p = np.array([float(r["x"]), float(r["y"])])
        for _ in range(100):
            d = np.linalg.solve(_jacobian(p), -_field(p))
            p = p + d
            if np.linalg.norm(d) < 1e-13:
                break
        else:
            raise RuntimeError("Newton did not converge")
        for entry in found:
            if np.linalg.norm(entry[0] - p) < 1e-6:
                entry[1] += 1
                break
        else:
            found.append([p, 1])
    out = []
    for p, count in sorted(found, key=lambda e: e[0][0]):
        lo, hi = (float(v) for v in np.linalg.eigvalsh(_jacobian(p)))
        kind = "saddle" if lo < 0 < hi else ("stable_node" if hi < 0 else "unstable_node")
        out.append({"x": float(p[0]) + 0.0, "y": float(p[1]) + 0.0, "eigenvalue_min": lo,
                    "eigenvalue_max": hi, "type": kind, "basin_guesses": int(count)})
    return out


def _poincare(rows):
    out = []
    for r in rows:
        n = int(r["points"])
        th = 2 * np.pi * np.arange(n) / n
        pts = np.array([float(r["cx"]) + float(r["radius"]) * np.cos(th),
                        float(r["cy"]) + float(r["radius"]) * np.sin(th)])
        u, v = _field(pts)
        ang = np.arctan2(v, u)
        diff = np.roll(ang, -1) - ang
        wrapped = np.pi - np.mod(np.pi - diff, 2 * np.pi)
        out.append({"circle": r["circle"],
                    "index": int(round(float(wrapped.sum()) / (2 * math.pi))),
                    "min_speed": float(np.hypot(u, v).min()),
                    "max_abs_turn_rad": float(np.abs(wrapped).max())})
    return out


def _manifold(rows):
    saddle = np.array([0.0, 1.0])
    values, vectors = np.linalg.eigh(_jacobian(saddle))
    v = vectors[:, int(np.argmax(values))]
    if v[0] < 0:
        v = -v
    out = []
    for r in rows:
        h, every = float(r["step"]), int(r["report_every"])
        p = saddle + float(r["sign"]) * float(r["offset"]) * v
        arc = 0.0
        for i in range(1, int(r["n_steps"]) + 1):
            k1 = _field(p)
            k2 = _field(p + 0.5 * h * k1)
            k3 = _field(p + 0.5 * h * k2)
            k4 = _field(p + h * k3)
            q = p + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
            arc += math.dist(p, q)
            p = q
            if i % every == 0:
                x, y = float(p[0]), float(p[1])
                out.append({"branch": r["branch"], "step_index": i, "x": x, "y": y,
                            "arc_length": float(arc),
                            "potential": -x - x ** 3 / 3 + x * y + y - y ** 3 / 3})
    return out


_METHODS = {
    "life_mean_field_density_closure": _mean_field,
    "life_exhaustive_damage_spreading": _damage,
    "life_spatial_block_entropy": _block_entropy,
    "life_attractor_transient_and_period": _attractor,
    "teager_kaiser_desa2_fm_demodulation": _desa2,
    "interpolated_zero_crossing_fm_frequency": _zero_crossing,
    "pcm_truncation_quantization_noise": _pcm,
    "newton_equilibria_linear_stability_planar_flow": _newton,
    "poincare_index_winding_number": _poincare,
    "saddle_unstable_manifold_rk4_tracing": _manifold,
}


def oracle(method, rows):
    return _METHODS[method](rows)
