"""Independent oracle for pack s03_signals (written from the instructions only)."""

import heapq
import math
from collections import Counter
from fractions import Fraction

import numpy as np
from scipy import linalg, ndimage, signal, special


def _col(rows, name, order=None):
    if order:
        rows = sorted(rows, key=lambda r: int(r[order]))
    return np.array([float(r[name]) for r in rows])


def _image(rows, name):
    h = max(int(r["row"]) for r in rows) + 1
    w = max(int(r["col"]) for r in rows) + 1
    img = np.zeros((h, w), dtype=int)
    for r in rows:
        img[int(r["row"]), int(r["col"])] = int(r[name])
    return img


def _entropy(values):
    c = np.array(list(Counter(values).values()), float)
    p = c / c.sum()
    return float(-(p * np.log2(p)).sum())


def mu_law(rows):
    x = _col(rows, "x", "n")
    c = np.sign(x) * np.log1p(255 * np.abs(x)) / np.log(256)
    d = 2 / 16
    k = np.clip(np.floor((c + 1) / d), 0, 15).astype(int)
    cq = -1 + (k + 0.5) * d
    y = np.sign(cq) * np.expm1(np.abs(cq) * np.log(256)) / 255
    return [{"sqnr_db": float(10 * np.log10(np.sum(x**2) / np.sum((x - y) ** 2))),
             "max_abs_error": float(np.max(np.abs(x - y))),
             "distinct_codes": int(len(np.unique(k)))}]


def jayant(rows):
    x = _col(rows, "x", "n")
    e, s, prev = 0.0, 0.1, None
    err, plus, changes = [], 0, 0
    for v in x:
        b = 1 if v >= e else -1
        if prev is not None:
            s = min(0.5, max(0.02, s * 1.5 if b == prev else s / 1.5))
            changes += b != prev
        e += b * s
        prev = b
        plus += b == 1
        err.append((v - e) ** 2)
    return [{"mse": float(np.mean(err)), "final_step": float(s),
             "plus_bits": int(plus), "bit_changes": int(changes)}]


def goertzel(rows):
    x = _col(rows, "x", "n")
    spec = np.fft.fft(x)
    total = len(x) * np.sum(x**2)
    return [{"k": k, "power": float(abs(spec[k]) ** 2),
             "energy_fraction": float(2 * abs(spec[k]) ** 2 / total)}
            for k in (3, 4, 5, 11, 12)]


def yin(rows):
    x = _col(rows, "x", "n")
    d = np.array([np.sum((x[:32] - x[t:t + 32]) ** 2) for t in range(1, 31)])
    dn = d * np.arange(1, 31) / np.cumsum(d)
    f = {t: float(dn[t - 1]) for t in range(1, 31)}
    below = [t for t in f if f[t] < 0.2]
    if below:
        lag = below[0]
        while lag < 30 and f[lag + 1] < f[lag]:
            lag += 1
    else:
        lag = int(np.argmin(dn)) + 1
    ref = float(lag)
    if 2 <= lag <= 29:
        a, b, c = f[lag - 1], f[lag], f[lag + 1]
        ref = lag + 0.5 * (a - c) / (a - 2 * b + c)
    return [{"lag": int(lag), "dn_at_lag": f[lag], "refined_period": float(ref)}]


def hilbert(rows):
    y = _col(rows, "y", "n")
    z = signal.hilbert(y)
    f = np.angle(z[1:] * np.conj(z[:-1])) * 2000 / (2 * np.pi)
    return [{"mean_frequency_hz": float(f.mean()), "min_frequency_hz": float(f.min()),
             "max_frequency_hz": float(f.max()), "mean_envelope": float(np.abs(z).mean())}]


def iq_fm(rows):
    y = _col(rows, "y", "n")
    n = np.arange(len(y))
    mixed = 2 * y * np.exp(-2j * np.pi * 250 * n / 2000)
    z = np.convolve(mixed, np.ones(4) / 4, mode="valid")
    f = np.imag(np.conj(z[:-1]) * z[1:]) / np.abs(z[1:]) ** 2 * 2000 / (2 * np.pi)
    return [{"mean_deviation_hz": float(f.mean()),
             "rms_deviation_hz": float(np.sqrt(np.mean(f**2))),
             "peak_deviation_hz": float(np.abs(f).max())}]


def pll(rows):
    y = _col(rows, "y", "n")
    theta = v = 0.0
    us, es = [], []
    for s in y:
        e = s * math.cos(theta)
        v += 0.02 * e
        u = 0.2 * e + v
        theta += 2 * math.pi * 250 / 2000 + u
        us.append(u)
        es.append(e)
    return [{"final_integrator": float(v), "final_phase_rad": float(theta),
             "mean_control_last64": float(np.mean(us[-64:])),
             "rms_error_last64": float(np.sqrt(np.mean(np.square(es[-64:]))))}]


def bessel(rows):
    out = []
    for r in sorted(rows, key=lambda r: int(r["setting"])):
        fm, beta = float(r["message_hz"]), float(r["beta"])
        j = special.jv(np.arange(60), beta)
        power = j[0] ** 2 + 2 * np.concatenate([[0], np.cumsum(j[1:] ** 2)])
        k = int(np.argmax(power >= 0.99))
        out.append({"setting": int(r["setting"]), "carrier_amplitude": float(j[0]),
                    "significant_pairs": k, "bandwidth_hz": float(2 * k * fm),
                    "carson_bandwidth_hz": float(2 * (beta + 1) * fm)})
    return out


def harris(rows):
    img = _image(rows, "value").astype(float)
    kx = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], float)
    gx = ndimage.correlate(img, kx)
    gy = ndimage.correlate(img, kx.T)
    box = np.ones((3, 3))
    sxx, syy, sxy = (ndimage.correlate(a, box) for a in (gx * gx, gy * gy, gx * gy))
    resp = sxx * syy - sxy**2 - 0.04 * (sxx + syy) ** 2
    cand = sorted((-resp[r, c], r, c) for r in range(2, 10) for c in range(2, 10))
    return [{"row": r, "col": c, "response": float(-v)} for v, r, c in cand[:4]]


def otsu(rows):
    v = _image(rows, "value").ravel()
    best = None
    for t in range(v.min(), v.max()):
        lo, hi = v[v <= t], v[v > t]
        # exact rational criterion so ties are decided exactly
        n0, n1 = len(lo), len(hi)
        diff = Fraction(int(lo.sum()), n0) - Fraction(int(hi.sum()), n1)
        crit = Fraction(n0 * n1, len(v) ** 2) * diff * diff
        if best is None or crit > best[0]:
            best = (crit, int(t), n1)
    return [{"threshold": best[1], "between_class_variance": float(best[0]),
             "separability": float(best[0]) / float(v.var()),
             "foreground_pixels": int(best[2])}]


def keys(rows):
    img = _image(rows, "value").astype(float)

    def w(s):
        s, a = abs(s), -0.5
        if s <= 1:
            return (a + 2) * s**3 - (a + 3) * s**2 + 1
        if s < 2:
            return a * s**3 - 5 * a * s**2 + 8 * a * s - 4 * a
        return 0.0

    pts = [(2.5, 3.5), (3.25, 4.75), (7.5, 9.25), (8.75, 3.5), (5.4, 5.6)]
    out = []
    for idx, (r, c) in enumerate(pts, 1):
        fr, fc = math.floor(r), math.floor(c)
        val = sum(img[i, j] * w(r - i) * w(c - j)
                  for i in range(fr - 1, fr + 3) for j in range(fc - 1, fc + 3))
        bil = ndimage.map_coordinates(img, [[r], [c]], order=1)[0]
        out.append({"point": idx, "cubic_value": float(val),
                    "bilinear_difference": float(val - bil)})
    return out


def loco(rows):
    img = _image(rows, "value")
    res, raw = [], []
    for r in range(1, img.shape[0]):
        for c in range(1, img.shape[1]):
            a, b, d = int(img[r, c - 1]), int(img[r - 1, c]), int(img[r - 1, c - 1])
            if d >= max(a, b):
                p = min(a, b)
            elif d <= min(a, b):
                p = max(a, b)
            else:
                p = a + b - d
            res.append(int(img[r, c]) - p)
            raw.append(int(img[r, c]))
    return [{"mean_abs_residual": float(np.mean(np.abs(res))),
             "residual_entropy_bits": _entropy(res), "raw_entropy_bits": _entropy(raw),
             "zero_residuals": res.count(0)}]


def histeq(rows):
    img = _image(rows, "level")
    count = np.bincount(img.ravel(), minlength=8)
    cdf = np.cumsum(count)
    n = int(cdf[-1])
    kmin = int(img.min())
    cmin = int(cdf[kmin])
    out = []
    for k in range(8):
        mapped = 0
        if k >= kmin:
            mapped = math.floor(Fraction((int(cdf[k]) - cmin) * 7, n - cmin) + Fraction(1, 2))
        out.append({"level": k, "count": int(count[k]), "mapped_level": int(mapped),
                    "cdf_fraction": float(cdf[k] / n)})
    return out


def glcm(rows):
    img = _image(rows, "level")
    m = np.zeros((8, 8))
    np.add.at(m, (img[:, :-1].ravel(), img[:, 1:].ravel()), 1)
    p = (m + m.T) / (2 * m.sum())
    a, b = np.indices(p.shape)
    mean = (a * p).sum()
    var = ((a - mean) ** 2 * p).sum()
    nz = p[p > 0]
    return [{"contrast": float((p * (a - b) ** 2).sum()),
             "homogeneity": float((p / (1 + (a - b) ** 2)).sum()),
             "angular_second_moment": float((p**2).sum()),
             "entropy_bits": float(-(nz * np.log2(nz)).sum()),
             "correlation": float((p * (a - mean) * (b - mean)).sum() / var)}]


def bilateral(rows):
    img = _image(rows, "level").astype(float)
    out = []
    for r, c in [(1, 1), (3, 7), (5, 5), (7, 2), (8, 8)]:
        r0, c0 = max(r - 1, 0), max(c - 1, 0)
        win = img[r0:r + 2, c0:c + 2]
        i, j = np.indices(win.shape)
        w = np.exp(-((i + r0 - r) ** 2 + (j + c0 - c) ** 2) / 2.0
                   - (win - img[r, c]) ** 2 / (2 * 1.5**2))
        out.append({"row": r, "col": c, "filtered": float((w * win).sum() / w.sum())})
    return out


def morphology(rows):
    img = _image(rows, "inside").astype(bool)
    plus = ndimage.generate_binary_structure(2, 1)

    def ero(a):
        return ndimage.binary_erosion(a, plus, border_value=0)

    def dil(a):
        return ndimage.binary_dilation(a, plus, border_value=0)

    return [{"operation": name, "foreground": int(a.sum()),
             "components": int(ndimage.label(a, plus)[1])}
            for name, a in (("original", img), ("opening", dil(ero(img))),
                            ("closing", ero(dil(img))))]


def chamfer(rows):
    img = np.pad(_image(rows, "inside"), 1)
    h, w = img.shape
    dist = np.where(img == 0, 0, 10**9)
    heap = [(0, int(r), int(c)) for r, c in zip(*np.nonzero(img == 0))]
    heapq.heapify(heap)
    while heap:
        d, r, c = heapq.heappop(heap)
        if d > dist[r, c]:
            continue
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                y, x = r + dr, c + dc
                if (dr or dc) and 0 <= y < h and 0 <= x < w:
                    nd = d + (4 if dr and dc else 3)
                    if nd < dist[y, x]:
                        dist[y, x] = nd
                        heapq.heappush(heap, (nd, y, x))
    inner = dist[1:-1, 1:-1]
    r, c = np.unravel_index(np.argmax(inner), inner.shape)
    return [{"max_distance": int(inner.max()), "sum_distance": int(inner.sum()),
             "max_row": int(r), "max_col": int(c),
             "pixels_at_distance_3": int((inner == 3).sum())}]


def zhang_suen(rows):
    img = np.pad(_image(rows, "inside"), 1)
    off = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]

    def nb(r, c):
        return [int(img[r + a, c + b]) for a, b in off]

    passes = 0
    while True:
        deleted = False
        for step in (0, 1):
            kill = []
            for r, c in zip(*np.nonzero(img)):
                p = nb(r, c)
                p2, p4, p6, p8 = p[0], p[2], p[4], p[6]
                a = sum(p[i] == 0 and p[(i + 1) % 8] == 1 for i in range(8))
                if not (2 <= sum(p) <= 6 and a == 1):
                    continue
                if step == 0:
                    ok = p2 * p4 * p6 == 0 and p4 * p6 * p8 == 0
                else:
                    ok = p2 * p4 * p8 == 0 and p2 * p6 * p8 == 0
                if ok:
                    kill.append((r, c))
            for r, c in kill:
                img[r, c] = 0
            deleted |= bool(kill)
        if not deleted:
            break
        passes += 1
    pix = [(int(r), int(c)) for r, c in zip(*np.nonzero(img))]
    return [{"skeleton_pixels": len(pix), "passes_with_deletions": passes,
             "endpoints": sum(sum(nb(r, c)) == 1 for r, c in pix),
             "row_sum": sum(r - 1 for r, _ in pix), "col_sum": sum(c - 1 for _, c in pix)}]


def hu(rows):
    ys, xs = np.nonzero(_image(rows, "inside"))
    dx, dy = xs - xs.mean(), ys - ys.mean()

    def mu(p, q):
        return float(np.sum(dx**p * dy**q))

    def eta(p, q):
        return mu(p, q) / len(xs) ** (1 + (p + q) / 2)

    return [{"hu1": eta(2, 0) + eta(0, 2),
             "hu2": (eta(2, 0) - eta(0, 2)) ** 2 + 4 * eta(1, 1) ** 2,
             "hu3": (eta(3, 0) - 3 * eta(1, 2)) ** 2 + (3 * eta(2, 1) - eta(0, 3)) ** 2,
             "hu4": (eta(3, 0) + eta(1, 2)) ** 2 + (eta(2, 1) + eta(0, 3)) ** 2,
             "orientation_rad": 0.5 * math.atan2(2 * mu(1, 1), mu(2, 0) - mu(0, 2))}]


def _seq(rows):
    return [int(r["intensity"]) for r in sorted(rows, key=lambda r: int(r["index"]))]


def huffman(rows):
    s = _seq(rows)
    counts = Counter(s)
    heap = list(counts.values())
    heapq.heapify(heap)
    total = 0
    while len(heap) > 1:
        m = heapq.heappop(heap) + heapq.heappop(heap)
        total += m
        heapq.heappush(heap, m)
    h = _entropy(s)
    return [{"symbols": len(counts), "total_encoded_bits": int(total),
             "average_length": total / len(s), "entropy_bits": h,
             "redundancy_bits": total / len(s) - h}]


def arithmetic(rows):
    bits = [int(v > 0) for v in _seq(rows)][:24]
    low, w = Fraction(0), Fraction(1)
    for b in bits:
        if b:
            low += w * Fraction(5, 8)
            w *= Fraction(3, 8)
        else:
            w *= Fraction(5, 8)
    k = 0
    while Fraction(math.ceil(low * 2**k) + 1, 2**k) > low + w:
        k += 1
    return [{"ones": sum(bits), "low": float(low),
             "ideal_bits": math.log2(w.denominator) - math.log2(w.numerator),
             "code_length": k}]


def lzw(rows):
    s = _seq(rows)
    table = {(i,): i for i in range(17)}
    w, emitted = (s[0],), []
    for k in s[1:]:
        if w + (k,) in table:
            w += (k,)
        else:
            emitted.append(w)
            table[w + (k,)] = len(table)
            w = (k,)
    emitted.append(w)
    n, size = len(emitted), len(table)
    return [{"emitted_codes": n, "dictionary_size": size,
             "longest_phrase_emitted": max(map(len, emitted)),
             "sum_of_codes": sum(table[p] for p in emitted),
             "compression_ratio": 64 * 5 / (n * math.ceil(math.log2(size)))}]


def rice(rows):
    runs, z = [], 0
    for v in _seq(rows):
        if v > 0:
            runs.append(z)
            z = 0
        else:
            z += 1
    out = []
    for k in range(4):
        total = sum((r >> k) + 1 + k for r in runs)
        out.append({"k": k, "total_bits": total, "bits_per_run": total / len(runs)})
    return out


def visushrink(rows):
    x = _col(rows, "signal", "t")
    a, details = x.copy(), []
    for _ in range(3):
        details.append((a[0::2] - a[1::2]) / math.sqrt(2))
        a = (a[0::2] + a[1::2]) / math.sqrt(2)
    sigma = float(np.median(np.abs(details[0])) / 0.6745)
    lam = sigma * math.sqrt(2 * math.log(64))
    thr = [np.sign(d) * np.maximum(np.abs(d) - lam, 0) for d in details]
    for d in reversed(thr):
        up = np.empty(2 * len(a))
        up[0::2] = (a + d) / math.sqrt(2)
        up[1::2] = (a - d) / math.sqrt(2)
        a = up
    return [{"sigma": sigma, "threshold": lam,
             "nonzero_details": int(sum(np.count_nonzero(d) for d in thr)),
             "removed_energy": float(np.sum((x - a) ** 2)),
             "xhat_first": float(a[0]), "xhat_t30": float(a[30])}]


def hampel(rows):
    ordered = sorted(rows, key=lambda r: int(r["t"]))
    x = _col(ordered, "signal")
    out = []
    for i, v in enumerate(x):
        win = x[max(0, i - 3):i + 4]
        m = np.median(win)
        s = 1.4826 * np.median(np.abs(win - m))
        if abs(v - m) > 3 * s:
            out.append({"t": int(ordered[i]["t"]), "original": float(v),
                        "replacement": float(m), "robust_scale": float(s)})
    return out


def matched(rows):
    ordered = sorted(rows, key=lambda r: int(r["t"]))
    h = np.array([float(r["template"]) for r in ordered if r["template"].strip()])
    r = _col(ordered, "received")
    y = np.correlate(r, h, mode="valid")
    k = int(np.argmax(y))
    rho = y[k] / math.sqrt(np.sum(h**2) * np.sum(r[k:k + len(h)] ** 2))
    side = np.abs(y[np.abs(np.arange(len(y)) - k) >= 7])
    return [{"peak_lag": k, "peak_output": float(y[k]), "peak_correlation": float(rho),
             "largest_sidelobe": float(side.max()),
             "amplitude_estimate": float(y[k] / np.sum(h**2))}]


def nlms(rows):
    u = _col(rows, "reference", "t")
    d = _col(rows, "desired", "t")
    padded = np.concatenate([[0, 0], u])
    w, err = np.zeros(3), []
    for t in range(len(u)):
        v = padded[t:t + 3][::-1]
        e = d[t] - w @ v
        w = w + 0.5 * e * v / (0.001 + v @ v)
        err.append(e * e)
    return [{"w0": float(w[0]), "w1": float(w[1]), "w2": float(w[2]),
             "mse_first20": float(np.mean(err[:20])), "mse_last20": float(np.mean(err[-20:]))}]


def _params(rows):
    p = {r["parameter"]: float(r["value"]) for r in rows}
    return p["sigma"], p["rho"], p["beta"]


def _lorenz_eq(rows):
    s, r, b = _params(rows)
    q = math.sqrt(b * (r - 1))
    z = r - 1
    return np.array([[-s, s, 0], [r - z, -1, -q], [q, q, -b]])


def ackermann(rows):
    a = _lorenz_eq(rows)
    b = np.array([0.0, 1.0, 0.0])
    ctrb = np.column_stack([b, a @ b, a @ a @ b])
    phi = np.eye(3)
    for pole in (-2, -3, -4):
        phi = phi @ (a - pole * np.eye(3))
    k = np.linalg.solve(ctrb.T, np.array([0.0, 0.0, 1.0])) @ phi
    return [{"k_x": float(k[0]), "k_y": float(k[1]), "k_z": float(k[2]),
             "controllability_determinant": float(np.linalg.det(ctrb))}]


def lyapunov(rows):
    a = _lorenz_eq(rows)
    b = np.array([[0.0], [1.0], [0.0]])
    p = linalg.solve_continuous_lyapunov(a, -b @ b.T)
    return [{"p_xx": float(p[0, 0]), "p_yy": float(p[1, 1]), "p_zz": float(p[2, 2]),
             "trace_p": float(np.trace(p)), "h2_norm": float(math.sqrt(p[0, 0]))}]


def dlqr(rows):
    s, r, beta = _params(rows)
    a = np.array([[-s, s, 0], [r, -1, 0], [0, 0, -beta]])
    ad = np.eye(3) + 0.05 * a
    bd = np.array([[0.0], [0.05], [0.0]])
    rr = np.array([[0.1]])
    p = linalg.solve_discrete_are(ad, bd, np.eye(3), rr)
    k = np.linalg.solve(rr + bd.T @ p @ bd, bd.T @ p @ ad)
    return [{"k_x": float(k[0, 0]), "k_y": float(k[0, 1]), "k_z": float(k[0, 2]),
             "trace_p": float(np.trace(p)),
             "closed_loop_trace": float(np.trace(ad - bd @ k))}]


METHODS = {
    "mu_law_companding_quantization": mu_law,
    "adaptive_delta_modulation_jayant": jayant,
    "goertzel_tone_detection": goertzel,
    "yin_cumulative_mean_pitch_period": yin,
    "hilbert_analytic_instantaneous_frequency": hilbert,
    "iq_quadrature_fm_discriminator": iq_fm,
    "second_order_phase_locked_loop": pll,
    "bessel_sideband_fm_bandwidth": bessel,
    "harris_stephens_corner_response": harris,
    "otsu_between_class_variance_threshold": otsu,
    "keys_cubic_convolution_resampling": keys,
    "loco_i_median_edge_prediction": loco,
    "histogram_equalization_cdf_mapping": histeq,
    "haralick_glcm_texture_features": glcm,
    "bilateral_edge_preserving_filter": bilateral,
    "morphological_opening_closing": morphology,
    "chamfer_3_4_distance_transform": chamfer,
    "zhang_suen_skeleton_thinning": zhang_suen,
    "hu_moment_shape_invariants": hu,
    "huffman_prefix_code_lengths": huffman,
    "static_arithmetic_coding_interval": arithmetic,
    "lzw_dictionary_compression": lzw,
    "golomb_rice_run_length_coding": rice,
    "donoho_johnstone_visushrink_haar": visushrink,
    "hampel_identifier_impulse_filter": hampel,
    "matched_filter_barker_detection": matched,
    "normalized_lms_system_identification": nlms,
    "ackermann_pole_placement_lorenz": ackermann,
    "lyapunov_h2_norm_lorenz": lyapunov,
    "discrete_lqr_riccati_lorenz_origin": dlqr,
}


def oracle(method, rows):
    return METHODS[method](rows)
