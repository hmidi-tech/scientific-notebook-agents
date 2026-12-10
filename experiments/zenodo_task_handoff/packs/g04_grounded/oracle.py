"""Independent oracle for pack g04_grounded, written from the instructions only."""
import itertools
import math

import numpy as np
from scipy import integrate, linalg, optimize, special, stats


def _col(rows, k, t=float):
    return [t(r[k]) for r in rows]


def lz(rows):
    s = "".join(r["turn"].strip() for r in sorted(rows, key=lambda r: int(r["position"])))
    n, i, lens = len(s), 0, []
    while i < n:
        k = 1
        while i + k <= n and s[i:i + k] in s[:i + k - 1]:
            k += 1
        k = min(k, n - i)
        lens.append(k)
        i += k
    return [{"phrases": len(lens), "longest_phrase": max(lens),
             "normalized_complexity": len(lens) * math.log2(n) / n}]


def bm(rows):
    s = [int(r["turn"]) for r in sorted(rows, key=lambda r: int(r["position"]))]
    # connection polynomials as integer bit masks
    c, b, L, m, changes = 1, 1, 0, 1, 0
    hist = 0
    for n, bit in enumerate(s):
        hist = (hist << 1) | bit  # bit j = s[n-j]
        d = bin(c & hist).count("1") & 1
        if not d:
            m += 1
            continue
        t = c
        c ^= b << m
        if 2 * L <= n:
            L, b, m = n + 1 - L, t, 1
            changes += 1
        else:
            m += 1
    return [{"linear_complexity": L, "length_changes": changes,
             "feedback_weight": bin(c >> 1).count("1")}]


def repair(rows):
    seq = [int(r["turn"]) for r in sorted(rows, key=lambda r: int(r["position"]))]
    rules, nxt = 0, 2
    while True:
        count, last = {}, {}
        for i in range(len(seq) - 1):
            p = (seq[i], seq[i + 1])
            if last.get(p, -5) == i - 1:
                continue
            last[p] = i
            count[p] = count.get(p, 0) + 1
        if not count:
            break
        best = min(count, key=lambda p: (-count[p], p))
        if count[best] < 2:
            break
        out, i = [], 0
        while i < len(seq):
            if i + 1 < len(seq) and (seq[i], seq[i + 1]) == best:
                out.append(nxt)
                i += 2
            else:
                out.append(seq[i])
                i += 1
        seq = out
        nxt += 1
        rules += 1
    return [{"rules": rules, "final_sequence_length": len(seq), "grammar_size": 2 * rules + len(seq)}]


def ifs(rows):
    maps = [(np.array([[float(r["a"]), float(r["b"])], [float(r["c"]), float(r["d"])]]),
             np.array([float(r["e"]), float(r["f"])]), float(r["p"])) for r in rows]
    mean = np.linalg.solve(np.eye(2) - sum(p * A for A, _, p in maps), sum(p * t for _, t, p in maps))
    K = np.eye(4) - sum(p * np.kron(A, A) for A, _, p in maps)
    rhs = sum(p * (np.outer(A @ mean, t) + np.outer(t, A @ mean) + np.outer(t, t)) for A, t, p in maps)
    S = np.linalg.solve(K, rhs.reshape(4)).reshape(2, 2) - np.outer(mean, mean)
    return [{"mean_x": float(mean[0]), "mean_y": float(mean[1]), "var_x": float(S[0, 0]),
             "cov_xy": float(S[0, 1]), "var_y": float(S[1, 1])}]


def _board(rows):
    return {(int(r["row"]), int(r["col"])) for r in rows if int(r["alive"]) == 1}


def percolation(rows):
    import networkx as nx
    live = _board(rows)
    G = nx.Graph()
    G.add_nodes_from(live)
    for i, j in live:
        for q in (((i + 1) % 10, j), (i, (j + 1) % 10)):
            if q in live:
                G.add_edge((i, j), q)
    sizes = sorted((len(c) for c in nx.connected_components(G)), reverse=True)
    rest = sizes[1:]
    return [{"clusters": len(sizes), "largest": sizes[0] if sizes else 0,
             "mean_finite_cluster_size": float(sum(s * s for s in rest) / sum(rest)) if rest else 0.0}]


def minkowski(rows):
    live = _board(rows)
    V, E = set(), {}
    for i, j in live:
        for di in (0, 1):
            for dj in (0, 1):
                V.add(((i + di) % 10, (j + dj) % 10))
        for e in (("h", i, j), ("h", (i + 1) % 10, j), ("v", i, j), ("v", i, (j + 1) % 10)):
            E[e] = E.get(e, 0) + 1
    return [{"area": len(live), "perimeter": sum(v == 1 for v in E.values()),
             "euler_characteristic": len(V) - len(E) + len(live)}]


def eden(rows):
    states = np.arange(65536)
    grid = ((states[:, None] >> np.arange(15, -1, -1)) & 1).reshape(-1, 4, 4)
    nb = sum(np.roll(grid, (a, b), axis=(1, 2)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)
    new = ((nb == 3) | ((grid == 1) & (nb == 2))).reshape(-1, 16)
    image = new @ (1 << np.arange(15, -1, -1))
    counts = np.bincount(image, minlength=65536)
    total = int((counts == 0).sum())
    out = []
    for r in rows:
        c = int(counts[int(r["board_bits"].strip()[1:], 2)])
        out.append({"pattern": r["pattern"], "predecessors": c, "is_garden_of_eden": int(c == 0),
                    "total_garden_of_eden_states": total})
    return out


def edivisive(rows):
    rows = sorted(rows, key=lambda r: int(r["t"]))
    Y = np.array([[float(r["y1"]), float(r["y2"])] for r in rows])
    n = len(Y)
    D = np.sqrt(((Y[:, None] - Y[None]) ** 2).sum(-1))
    cuts, out = [0, n], []
    for step in (1, 2):
        best = None
        for s, e in zip(cuts[:-1], cuts[1:]):
            for t in range(s + 5, e - 4):
                for k in range(t + 5, e + 1):
                    m, q = t - s, k - t
                    Q = m * q / (m + q) * (2 * D[s:t, t:k].sum() / (m * q)
                                           - D[s:t, s:t].sum() / (m * (m - 1))
                                           - D[t:k, t:k].sum() / (q * (q - 1)))
                    if best is None or Q > best[0]:
                        best = (float(Q), t, k)
        out.append({"step": step, "change_index": best[1], "right_window_end": best[2], "statistic": best[0]})
        cuts = sorted(cuts + [best[1]])
    return out


def fearnhead(rows):
    y = np.array([float(r["y"]) for r in sorted(rows, key=lambda r: int(r["t"]))])
    n, p = len(y), 0.08
    seg = np.full((n + 1, n + 1), -np.inf)
    for s in range(n):
        for e in range(s + 1, n + 1):
            x = y[s:e]
            m = e - s
            quad = x @ x - 4 * x.sum() ** 2 / (1 + 4 * m)
            ml = -0.5 * (m * math.log(2 * math.pi) + math.log1p(4 * m) + quad)
            prior = (m - 1) * math.log1p(-p) + (math.log(p) if e < n else 0.0)
            seg[s, e] = ml + prior
    F = np.full(n + 1, -np.inf)
    B = np.full(n + 1, -np.inf)
    F[0] = 0
    B[n] = 0
    for e in range(1, n + 1):
        F[e] = special.logsumexp(F[:e] + seg[:e, e])
    for s in range(n - 1, -1, -1):
        B[s] = special.logsumexp(seg[s, s + 1:] + B[s + 1:])
    post = [(t, float(math.exp(F[t] + B[t] - F[n]))) for t in range(1, n)]
    exp = float(sum(v for _, v in post))
    top = sorted(post, key=lambda a: (-a[1], a[0]))[:3]
    return [{"rank": i + 1, "change_index": t, "posterior_probability": v, "expected_changes": exp,
             "log_evidence": float(F[n])} for i, (t, v) in enumerate(top)]


TARGETS = [(0.5, 0.4), (0.35, 0.7)]


def _xyz(rows):
    return (np.array([[float(r["x"]), float(r["y"])] for r in rows]),
            np.array([float(r["z"]) for r in rows]))


def kriging(rows):
    X, z = _xyz(rows)
    n = len(z)

    def g(h):
        return np.where(h > 0, 0.05 + 0.95 * (1 - np.exp(-h / 0.4)), 0.0)
    A = np.ones((n + 1, n + 1))
    A[:n, :n] = g(np.linalg.norm(X[:, None] - X[None], axis=2))
    A[n, n] = 0
    out = []
    for i, q in enumerate(TARGETS):
        g0 = g(np.linalg.norm(X - q, axis=1))
        s = np.linalg.solve(A, np.append(g0, 1))
        out.append({"target": i + 1, "prediction": float(s[:n] @ z),
                    "kriging_variance": float(s[:n] @ g0 + s[n]), "lagrange_multiplier": float(s[n])})
    return out


def mls(rows):
    X, z = _xyz(rows)
    out = []
    for i, q in enumerate(TARGETS):
        d = X - q
        sw = np.exp(-(d ** 2).sum(1) / 0.09 / 2)
        A = np.column_stack([np.ones(len(z)), d])
        c = np.linalg.lstsq(A * sw[:, None], z * sw, rcond=None)[0]
        out.append({"target": i + 1, "value": float(c[0]), "gradient_x": float(c[1]), "gradient_y": float(c[2])})
    return out


def unser(rows):
    v = np.array([float(r["value"]) for r in sorted(rows, key=lambda r: int(r["index"]))])
    n = len(v)

    def mirror(k):
        k %= 2 * (n - 1)
        return 2 * (n - 1) - k if k > n - 1 else k
    A = np.zeros((n, n))
    for k in range(n):
        for o, w in ((-1, 1), (0, 4), (1, 1)):
            A[k, mirror(k + o)] += w / 6
    c = np.linalg.solve(A, v)

    def beta(x):
        x = abs(x)
        if x < 1:
            return 2 / 3 - x * x + x ** 3 / 2
        return (2 - x) ** 3 / 6 if x < 2 else 0.0
    out = []
    for x in (0.4, 3.25, 7.5, 10.8):
        base = math.floor(x)
        out.append({"position": x, "interpolated": float(sum(c[mirror(k)] * beta(x - k)
                                                              for k in range(base - 1, base + 3)))})
    return out


def catmull(rows):
    P = [np.array([float(r["x"]), float(r["y"])]) for r in rows]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for s in range(len(P) - 3):
        p = P[s:s + 4]
        t = [0.0]
        for a, b in zip(p[:-1], p[1:]):
            t.append(t[-1] + math.sqrt(np.linalg.norm(b - a)))
        u = (t[1] + t[2]) / 2

        def L(a, b, ta, tb):
            return ((tb - u) * a + (u - ta) * b) / (tb - ta)
        A = [L(p[i], p[i + 1], t[i], t[i + 1]) for i in range(3)]
        B = [L(A[i], A[i + 1], t[i], t[i + 2]) for i in range(2)]
        C = L(B[0], B[1], t[1], t[2])
        out.append({"segment": s + 1, "knot_length": float(t[2] - t[1]), "mid_x": float(C[0]), "mid_y": float(C[1])})
    return out


def bezier(rows):
    P = np.array([[float(r["x"]), float(r["y"])] for r in rows])
    d = 3 * np.diff(P, axis=0)

    def speed(t):
        v = (1 - t) ** 2 * d[0] + 2 * (1 - t) * t * d[1] + t * t * d[2]
        return math.hypot(*v)

    def length(t):
        return integrate.quad(speed, 0, t, epsabs=1e-14, epsrel=1e-13, limit=500)[0]
    total = length(1.0)
    out = []
    for f in (0.25, 0.5, 0.75):
        t = optimize.brentq(lambda u: length(u) - f * total, 0, 1, xtol=1e-14)
        w = np.array([(1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3])
        x, y = w @ P
        out.append({"fraction": f, "total_length": float(total), "parameter": float(t), "x": float(x), "y": float(y)})
    return out


def gamma_mle(rows):
    x = np.array(_col(rows, "x"))
    s = math.log(x.mean()) - np.log(x).mean()
    k = optimize.brentq(lambda k: math.log(k) - special.digamma(k) - s, 1e-6, 1e8, xtol=1e-15, maxiter=500)
    th = x.mean() / k
    return [{"shape": float(k), "scale": float(th), "log_likelihood": float(stats.gamma.logpdf(x, k, scale=th).sum())}]


def ziggurat(rows):
    out = []
    for r_ in rows:
        N = int(r_["layers"])

        def area(r):
            return r * math.exp(-r * r / 2) + math.sqrt(math.pi / 2) * math.erfc(r / math.sqrt(2))

        def gap(r):
            v, x = area(r), r
            h = math.exp(-r * r / 2)
            for i in range(1, N):
                h += v / x
                if i < N - 1:
                    if h >= 1:
                        return 1.0 + (N - i)  # overshoot: r too small
                    x = math.sqrt(-2 * math.log(h))
            return h - 1
        r = optimize.brentq(gap, 0.2, 10, xtol=1e-15, maxiter=500)
        v = area(r)
        out.append({"layers": N, "tail_start": float(r), "layer_area": float(v),
                    "acceptance_ratio": float(math.sqrt(math.pi / 2) / (N * v))})
    return out


def levinson(rows):
    x = np.array([float(r["amplitude"]) for r in sorted(rows, key=lambda r: int(r["n"]))])
    N = len(x)
    r = np.array([x[:N - k] @ x[k:] / N for k in range(7)])
    out = []
    for m in range(1, 7):
        a = linalg.solve_toeplitz(r[:m], r[1:m + 1])
        out.append({"order": m, "reflection": float(a[-1]), "prediction_error": float(r[0] - a @ r[1:m + 1]),
                    "first_coefficient": float(a[0])})
    return out


def adpcm(rows):
    table = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66,
             73, 80, 88, 97, 107, 118, 130, 143]
    pred, idx, total, err = 0, 0, 0, []
    for row in sorted(rows, key=lambda r: int(r["n"])):
        x = int(row["sample"])
        step = table[idx]
        d = x - pred
        sign = 8 if d < 0 else 0
        d = abs(d)
        code, vp = 0, step >> 3
        for bit, sh in ((4, 0), (2, 1), (1, 2)):
            if d >= step >> sh:
                code |= bit
                d -= step >> sh
                vp += step >> sh
        pred = max(-32768, min(32767, pred - vp if sign else pred + vp))
        idx = max(0, min(31, idx + [-1, -1, -1, -1, 2, 4, 6, 8][code]))
        total += code | sign
        err.append((x - pred) ** 2)
    return [{"code_sum": total, "final_predictor": pred, "final_step_index": idx,
             "mean_squared_error": sum(err) / len(err)}]


def flac(rows):
    x = np.array([int(r["sample"]) for r in sorted(rows, key=lambda r: int(r["n"]))], dtype=np.int64)
    out = []
    for order in range(4):
        e = np.diff(x, n=order)[3 - order:]
        u = np.where(e >= 0, 2 * e, -2 * e - 1)
        bits, k = min((int(((u >> k) + 1 + k).sum()), k) for k in range(15))
        out.append({"order": order, "rice_parameter": k, "residual_bits": bits})
    return out


def isi(rows):
    trains = {}
    for r in rows:
        trains.setdefault(r["train"], []).append(float(r["time"]))
    trains = {k: np.array(sorted(set(v) | {0.0, 100.0})) for k, v in trains.items()}
    out = []
    for a, b in itertools.combinations(sorted(trains), 2):
        A, B = trains[a], trains[b]
        grid = np.union1d(A, B)
        grid = grid[(grid >= 0) & (grid <= 100)]
        mid = (grid[:-1] + grid[1:]) / 2
        na = np.diff(A)[np.searchsorted(A, mid) - 1]
        nb = np.diff(B)[np.searchsorted(B, mid) - 1]
        val = (np.abs(na - nb) / np.maximum(na, nb) * np.diff(grid)).sum() / 100
        out.append({"train_a": a, "train_b": b, "isi_distance": float(val)})
    return out


def mur(rows):
    def run(S, size, src, probe, absorbing):
        old, cur = np.zeros(size), np.zeros(size)
        trace = []
        for n in range(200):
            new = np.zeros(size)
            new[1:-1] = 2 * cur[1:-1] - old[1:-1] + S * S * (cur[2:] - 2 * cur[1:-1] + cur[:-2])
            if n < 60:
                new[src] += math.sin(math.pi * n / 60) ** 4
            if absorbing:
                k = (S - 1) / (S + 1)
                new[0] = cur[1] + k * (new[1] - cur[0])
                new[-1] = cur[-2] + k * (new[-2] - cur[-1])
            trace.append(new[probe])
            old, cur = cur, new
        return np.array(trace)
    out = []
    for r in rows:
        S = float(r["courant"])
        A, B = run(S, 101, 50, 75, True), run(S, 401, 200, 225, False)
        err, peak = float(np.abs(A - B).max()), float(np.abs(B).max())
        out.append({"courant": S, "max_reflection_error": err, "reference_peak": peak, "relative_error": err / peak})
    return out


def zero_one(rows):
    series = {}
    for r in rows:
        series.setdefault(float(r["r"]), []).append((int(r["j"]), float(r["x"])))
    out = []
    for rate in sorted(series):
        phi = np.array([v for _, v in sorted(series[rate])])
        j = np.arange(1, len(phi) + 1)
        lags = np.arange(1, 31)
        Ks = []
        for c in (0.8, 1.7, 2.3):
            z = np.cumsum(phi * np.exp(1j * c * j))
            M = np.array([np.mean(np.abs(z[n:n + 270] - z[:270]) ** 2) for n in lags])
            D = M - phi.mean() ** 2 * (1 - np.cos(lags * c)) / (1 - math.cos(c))
            Ks.append(np.corrcoef(lags, D)[0, 1])
        out.append({"r": rate, "median_K": float(np.median(Ks))})
    return out


def halton(rows):
    from scipy.stats import qmc
    b = {r["variable"]: (float(r["lower"]), float(r["upper"])) for r in rows}
    lo = np.array([b[k][0] for k in "xyz"])
    hi = np.array([b[k][1] for k in "xyz"])
    out = []
    for N in (64, 256, 1024):
        u = qmc.Halton(d=3, scramble=False).random(N + 1)[1:]
        p = lo + u * (hi - lo)
        val = np.prod(hi - lo) * np.mean(p[:, 0] ** 2 + 2 * p[:, 1] + np.sin(p[:, 2]))
        out.append({"points": N, "estimate": float(val)})
    return out


METHODS = {
    "lempel_ziv_1976_exhaustive_complexity": lz,
    "berlekamp_massey_linear_complexity": bm,
    "repair_grammar_compression": repair,
    "ifs_invariant_measure_moment_equations": ifs,
    "percolation_cluster_labeling_mean_size": percolation,
    "minkowski_functionals_cubical_complex": minkowski,
    "life_garden_of_eden_preimage_enumeration": eden,
    "matteson_james_e_divisive_energy": edivisive,
    "fearnhead_exact_changepoint_posterior": fearnhead,
    "ordinary_kriging_exponential_variogram": kriging,
    "moving_least_squares_surface": mls,
    "unser_cubic_bspline_prefilter_interpolation": unser,
    "centripetal_catmull_rom_spline": catmull,
    "bezier_arc_length_reparameterization": bezier,
    "gamma_maximum_likelihood_digamma_solve": gamma_mle,
    "marsaglia_tsang_ziggurat_construction": ziggurat,
    "levinson_durbin_linear_prediction": levinson,
    "ima_adpcm_waveform_coding": adpcm,
    "flac_fixed_prediction_golomb_rice_coding": flac,
    "kreuz_isi_distance": isi,
    "mur_first_order_absorbing_boundary": mur,
    "gottwald_melbourne_zero_one_chaos_test": zero_one,
    "halton_quasi_monte_carlo_integration": halton,
}


def oracle(method, rows):
    return METHODS[method](rows)
