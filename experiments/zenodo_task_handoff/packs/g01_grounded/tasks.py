"""Source-grounded synthetic cases: Game of Life, FM tone synthesis, planar streamline field."""
from collections import Counter
from math import acos, atan2, comb, cos, fsum, hypot, log10, log2, pi, sin, sqrt

LIFE = ("The CSV is a square Conway Game of Life board: column row is the zero-based row index and column cells is a string "
        "whose k-th character (zero-based) is column k; '#' is alive and '.' is dead. The board is a torus (both directions wrap). "
        "One synchronous generation uses the 8 Moore neighbours: a live cell survives with 2 or 3 live neighbours, a dead cell "
        "becomes alive with exactly 3, every other cell is dead. ")
WAVE = ("The sampled frequency-modulated tone is x[n] = sin(2*pi*(carrier_hz*t + index*sin(2*pi*modulator_hz*t))) with "
        "t = n/sample_rate, n = 0..n_samples-1, in double precision. ")
FLOW = "Consider the planar flow dx/dt = U = -1 - x^2 + y, dy/dt = V = 1 + x - y^2. "


def case(inp, nb, cell, question, why):
    return {"data": "synthetic", "input": inp, "notebook": nb, "cell": cell, "question": question, "why": why}


CASES = {
    "life_mean_field_density_closure": case(
        "life_soup_dense", "983", 1,
        LIFE + "Compare the simulation with the mean-field (independent neighbours) closure. With density p, let "
        "P_k = C(8,k) p^k (1-p)^(8-k); the mean-field map is f(p) = p*(P_2+P_3) + (1-p)*P_3. Let d_t be the live fraction of "
        "the simulated board at generation t (d_0 is the input) and m_t the iterated map with m_0 = d_0, m_t = f(m_(t-1)). "
        "Return one row for each t = 1..8 in increasing order with keys generation (integer), observed_density (number, d_t), "
        "one_step_prediction (number, f(d_(t-1))), iterated_mean_field (number, m_t) and closure_error (number, d_t - f(d_(t-1))).",
        "Mean-field closure of a cellular automaton tests how neighbour correlations break the independence approximation."),
    "life_exhaustive_damage_spreading": case(
        "life_soup_damage", "983", 1,
        LIFE + "Perform an exhaustive damage-spreading (Derrida) experiment: for every cell of the input board, make a copy with "
        "only that cell flipped, evolve copy and original in parallel, and record the Hamming distance (number of differing cells) "
        "at each generation. Return one row for each t = 1..8 in increasing order with keys generation (integer), "
        "mean_damage (number, Hamming distance averaged over all single-cell flips), surviving_fraction (number, fraction of "
        "flips with nonzero distance at t) and max_damage (integer).",
        "Damage spreading measures the sensitivity of the automaton dynamics to single-site perturbations."),
    "life_spatial_block_entropy": case(
        "life_soup_blocks", "983", 1,
        LIFE + "For generations t = 0..8, compute the Shannon block entropy of all overlapping 2x2 blocks (one block anchored "
        "at every cell, wrapping around the torus), over the 16 possible patterns, using base-2 logarithms and omitting zero "
        "frequencies. Also compute the single-cell entropy of the live fraction. Return one row per t in increasing order with "
        "keys generation (integer), block_entropy_bits (number), cell_entropy_bits (number), total_correlation_bits "
        "(number, 4*cell entropy - block entropy) and distinct_blocks (integer, number of patterns present).",
        "Block entropy and total correlation quantify spatial order emerging in a cellular automaton."),
    "life_attractor_transient_and_period": case(
        "life_torus_set", "983", 1,
        LIFE.replace("The CSV is a square Conway Game of Life board:", "The CSV holds several 8x8 Conway Game of Life boards, identified by column board:")
        + "For each board find the attractor of its deterministic orbit s_0 (input), s_1, ...: the transient length is the "
        "smallest t >= 0 such that s_t occurs again later, and the period is the smallest L >= 1 with s_(t+L) = s_t. States are "
        "compared exactly (translated copies are different states). Return one row per board sorted by board label with keys "
        "board (string), transient (integer), period (integer), min_cycle_population (integer) and mean_cycle_population "
        "(number, mean live-cell count over the L states of the cycle).",
        "Orbit cycle detection characterises the attractors of a finite deterministic automaton."),
    "teager_kaiser_desa2_fm_demodulation": case(
        "fm_settings_teager", "824", 4,
        WAVE + "For each CSV setting, demodulate with the DESA-2 energy separation algorithm based on the Teager-Kaiser operator "
        "Psi(s)[n] = s[n]^2 - s[n-1]*s[n+1]. With y[n] = x[n+1] - x[n-1], the estimate is f[n] = sample_rate/(2*pi) * "
        "0.5*arccos(1 - Psi(y)[n]/(2*Psi(x)[n])) in Hz, evaluated for n = 2..n_samples-3. The reference instantaneous frequency "
        "is the analytic phase derivative divided by 2*pi at t = n/sample_rate. Return one row per setting in CSV order with keys "
        "setting (string), mean_estimate_hz (number), rmse_hz (number, against the reference), max_abs_error_hz (number) and "
        "estimated_half_swing_hz (number, (max f - min f)/2).",
        "Energy separation demodulates FM from three-to-five-sample nonlinear differences without a quadrature signal."),
    "interpolated_zero_crossing_fm_frequency": case(
        "fm_settings_zero", "824", 4,
        WAVE + "For each CSV setting, estimate frequency from upward zero crossings: whenever x[n] < 0 and x[n+1] >= 0, the "
        "crossing time is (n + (-x[n])/(x[n+1]-x[n]))/sample_rate. Each pair of consecutive crossings gives one cycle frequency "
        "1/(difference of times) in Hz. Return one row per setting in CSV order with keys setting (string), crossings (integer), "
        "mean_frequency_hz (number, (crossings-1)/(last time - first time)), min_cycle_hz (number), max_cycle_hz (number) and "
        "half_swing_hz (number, (max_cycle_hz - min_cycle_hz)/2).",
        "Zero-crossing period measurement is a time-domain frequency estimator that averages over each carrier cycle."),
    "pcm_truncation_quantization_noise": case(
        "fm_pcm_depths", "824", 4,
        WAVE + "Each CSV row is a PCM conversion of this tone. Scale s[n] = gain*x[n], set Q = 2^(bits-1) - 1, encode "
        "c[n] = s[n]*Q truncated toward zero to an integer, and decode r[n] = c[n]/Q. With e[n] = s[n] - r[n] over all samples, "
        "return one row per CSV row in order with keys bits (integer), sqnr_db (number, 10*log10(sum s^2 / sum e^2)), "
        "rms_error_lsb (number, sqrt(mean e^2)*Q), max_abs_error_lsb (number, max|e|*Q) and distinct_codes (integer).",
        "Measures signal-to-quantization-noise of truncating integer PCM encoding as a function of bit depth."),
    "newton_equilibria_linear_stability_planar_flow": case(
        "flow_guesses", "842", 1,
        FLOW + "From every CSV initial guess run Newton iteration with the analytic Jacobian until the Euclidean norm of the "
        "update is below 1e-13 (every guess converges within 100 iterations). Merge limits closer than 1e-6. For each distinct "
        "equilibrium compute the two real Jacobian eigenvalues and classify it as 'saddle' (opposite signs), 'stable_node' (both "
        "negative) or 'unstable_node' (both positive). Return rows sorted by increasing x with keys x (number), y (number), "
        "eigenvalue_min (number), eigenvalue_max (number), type (string) and basin_guesses (integer, number of CSV guesses that "
        "converged to it).",
        "Locates and classifies the equilibria of the streamline field by Newton iteration and linearisation."),
    "poincare_index_winding_number": case(
        "flow_circles", "842", 1,
        FLOW + "For each CSV circle compute the Poincare index of the vector field (U,V): sample points at angles 2*pi*k/points, "
        "k = 0..points-1, counterclockwise; take the field angle atan2(V,U) at each; sum the successive differences (including "
        "last back to first), each wrapped into (-pi, pi]; divide by 2*pi and round to the nearest integer. Return one row per "
        "circle in CSV order with keys circle (string), index (integer), min_speed (number, smallest sqrt(U^2+V^2) on the samples) "
        "and max_abs_turn_rad (number, largest absolute wrapped difference).",
        "The topological index counts equilibria inside a closed curve with their orientation without solving for them."),
    "saddle_unstable_manifold_rk4_tracing": case(
        "flow_saddle", "842", 1,
        FLOW + "The flow has a saddle at (0,1). Trace its unstable manifold: let v be the unit eigenvector of the positive "
        "Jacobian eigenvalue there, oriented with positive x component. For each CSV branch start at (0,1) + sign*offset*v and "
        "integrate n_steps classical fourth-order Runge-Kutta steps of size step. At every step index that is a multiple of "
        "report_every (excluding 0), output a row. Arc length is the cumulative sum of straight-line distances between "
        "successive RK4 points starting at the initial point. The potential is phi = -x - x^3/3 + x*y + y - y^3/3. Return rows "
        "in CSV branch order, then increasing step, with keys branch (string), step_index (integer), x (number), y (number), "
        "arc_length (number) and potential (number).",
        "Invariant-manifold tracing follows the separatrix leaving a saddle, which organises the global streamline pattern."),
}

INPUTS = {
    "life_soup_dense": """row,cells
0,......#...###..#
1,....##.####.....
2,...#....####.#.#
3,..##...##..###..
4,####.#..#.#.#.##
5,..#.##..#.##.###
6,#.#.#.....##..##
7,..#....##.#.#..#
8,#.##...#.###.###
9,.##.....###...#.
10,..#.#.......#...
11,#....#..#....#..
12,..#.#..#....###.
13,##....#.#....#.#
14,#.....##.###..#.
15,..##.#..#.##.#.#
""",
    "life_soup_damage": """row,cells
0,......#....#
1,.#..###..#.#
2,.##.##..#...
3,#....######.
4,#.##..#..#.#
5,..#.#.###.#.
6,..##..#...#.
7,##..#..#####
8,..##...#....
9,#.#..#....#.
10,#.#........#
11,.##....###..
""",
    "life_soup_blocks": """row,cells
0,...#...##.#.##..
1,...#..........##
2,.....###.#####..
3,#.##..##...#....
4,#.#.#........#..
5,##.#..##.#..#...
6,#........##.....
7,#.#..#.#..#....#
8,..#.#.#..#......
9,#.#......####.#.
10,....#####..#.#..
11,.#.#..#.#.#.#...
12,##..#..##.#.....
13,...###.#.#......
14,..#...#...#....#
15,.##....##..#....
""",
    "life_torus_set": """board,row,cells
B1,0,...#...#
B1,1,....#..#
B1,2,....#...
B1,3,.#......
B1,4,#..#.#..
B1,5,#..##.#.
B1,6,#...##..
B1,7,#.......
B2,0,...####.
B2,1,....#.#.
B2,2,#.#.#..#
B2,3,#..#..#.
B2,4,##.#.##.
B2,5,....##..
B2,6,..##..##
B2,7,#...#...
B3,0,.#..#...
B3,1,###..#..
B3,2,..#..#.#
B3,3,..##..##
B3,4,###.##.#
B3,5,##...###
B3,6,.#...#.#
B3,7,#.##.##.
B4,0,.#......
B4,1,..#.....
B4,2,###.....
B4,3,........
B4,4,........
B4,5,........
B4,6,........
B4,7,........
""",
    "fm_settings_teager": """setting,sample_rate,carrier_hz,modulator_hz,index,n_samples
A,2000,123.7,2.3,2.0,2000
B,2000,157.3,3.1,1.2,1500
C,4000,211.9,5.7,0.8,2000
""",
    "fm_settings_zero": """setting,sample_rate,carrier_hz,modulator_hz,index,n_samples
A,8000,119.3,2.1,2.0,8000
B,8000,181.7,3.7,1.5,6000
C,8000,97.9,1.3,3.0,12000
""",
    "fm_pcm_depths": """bits,sample_rate,carrier_hz,modulator_hz,index,gain,n_samples
6,8000,119.3,2.1,2.0,0.3,4000
8,8000,119.3,2.1,2.0,0.3,4000
12,8000,119.3,2.1,2.0,0.3,4000
16,8000,119.3,2.1,2.0,0.3,4000
""",
    "flow_guesses": """guess,x,y
g1,-1.5,0.5
g2,-0.2,0.8
g3,0.2,1.1
g4,0.8,1.5
g5,2.0,2.0
g6,-0.5,1.8
""",
    "flow_circles": """circle,cx,cy,radius,points
C1,0.0,1.0,0.2,360
C2,0.45,1.2,0.2,360
C3,0.2,1.1,1.0,360
C4,-1.5,-1.0,0.8,360
C5,0.0,0.0,2.5,720
C6,0.9,1.2,0.3,360
""",
    "flow_saddle": """branch,sign,offset,step,n_steps,report_every
forward,1,0.01,0.01,1000,200
backward,-1,0.01,0.01,600,200
""",
}


def _step(b):
    n = len(b)
    out = []
    for y in range(n):
        row = []
        for x in range(n):
            k = sum(b[(y + dy) % n][(x + dx) % n] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy)
            row.append(1 if k == 3 or (k == 2 and b[y][x]) else 0)
        out.append(tuple(row))
    return tuple(out)


def _board(rows):
    return tuple(tuple(int(c == "#") for c in r["cells"]) for r in sorted(rows, key=lambda r: int(r["row"])))


def _density(b):
    return sum(map(sum, b)) / (len(b) ** 2)


def _wave(r):
    fs, fc, fm, i = (float(r[k]) for k in ("sample_rate", "carrier_hz", "modulator_hz", "index"))
    x = [sin(2 * pi * (fc * (n / fs) + i * sin(2 * pi * fm * (n / fs)))) for n in range(int(r["n_samples"]))]
    return x, fs, fc, fm, i


def _uv(x, y):
    return -1 - x * x + y, 1 + x - y * y


def reference(method, rows):
    out = []
    if method == "life_mean_field_density_closure":
        def f(p):
            q = [comb(8, k) * p ** k * (1 - p) ** (8 - k) for k in (2, 3)]
            return p * (q[0] + q[1]) + (1 - p) * q[1]
        b = _board(rows)
        m = _density(b)
        for t in range(1, 9):
            pred = f(_density(b))
            b = _step(b)
            m = f(m)
            out.append({"generation": t, "observed_density": _density(b), "one_step_prediction": pred,
                        "iterated_mean_field": m, "closure_error": _density(b) - pred})
    elif method == "life_exhaustive_damage_spreading":
        base = [_board(rows)]
        n = len(base[0])
        for t in range(8):
            base.append(_step(base[-1]))
        dist = [[] for _ in range(9)]
        for i in range(n):
            for j in range(n):
                c = [list(r) for r in base[0]]
                c[i][j] ^= 1
                c = tuple(map(tuple, c))
                for t in range(1, 9):
                    c = _step(c)
                    dist[t].append(sum(c[a][d] != base[t][a][d] for a in range(n) for d in range(n)))
        for t in range(1, 9):
            d = dist[t]
            out.append({"generation": t, "mean_damage": sum(d) / len(d),
                        "surviving_fraction": sum(v > 0 for v in d) / len(d), "max_damage": max(d)})
    elif method == "life_spatial_block_entropy":
        b = _board(rows)
        n = len(b)
        for t in range(9):
            c = Counter((b[i][j], b[i][(j + 1) % n], b[(i + 1) % n][j], b[(i + 1) % n][(j + 1) % n])
                        for i in range(n) for j in range(n))
            h = -fsum(v / n ** 2 * log2(v / n ** 2) for v in c.values())
            p = _density(b)
            h1 = -fsum(v * log2(v) for v in (p, 1 - p) if v > 0)
            out.append({"generation": t, "block_entropy_bits": h, "cell_entropy_bits": h1,
                        "total_correlation_bits": 4 * h1 - h, "distinct_blocks": len(c)})
            b = _step(b)
    elif method == "life_attractor_transient_and_period":
        for name in sorted({r["board"] for r in rows}):
            b = _board([r for r in rows if r["board"] == name])
            seen, orbit = {}, []
            while b not in seen:
                seen[b] = len(orbit)
                orbit.append(b)
                b = _step(b)
            cycle = orbit[seen[b]:]
            pops = [sum(map(sum, s)) for s in cycle]
            out.append({"board": name, "transient": seen[b], "period": len(cycle),
                        "min_cycle_population": min(pops), "mean_cycle_population": sum(pops) / len(pops)})
    elif method == "teager_kaiser_desa2_fm_demodulation":
        for r in rows:
            x, fs, fc, fm, i = _wave(r)
            size = len(x)
            est, err = [], []
            y = [0.0] + [x[n + 1] - x[n - 1] for n in range(1, size - 1)] + [0.0]
            for n in range(2, size - 2):
                px = x[n] ** 2 - x[n - 1] * x[n + 1]
                py = y[n] ** 2 - y[n - 1] * y[n + 1]
                f = fs / (2 * pi) * 0.5 * acos(1 - py / (2 * px))
                est.append(f)
                err.append(f - (fc + i * 2 * pi * fm * cos(2 * pi * fm * (n / fs))))
            out.append({"setting": r["setting"], "mean_estimate_hz": fsum(est) / len(est),
                        "rmse_hz": sqrt(fsum(e * e for e in err) / len(err)),
                        "max_abs_error_hz": max(map(abs, err)), "estimated_half_swing_hz": (max(est) - min(est)) / 2})
    elif method == "interpolated_zero_crossing_fm_frequency":
        for r in rows:
            x, fs = _wave(r)[:2]
            t = [(n - x[n] / (x[n + 1] - x[n])) / fs for n in range(len(x) - 1) if x[n] < 0 <= x[n + 1]]
            f = [1 / (b - a) for a, b in zip(t, t[1:])]
            out.append({"setting": r["setting"], "crossings": len(t), "mean_frequency_hz": (len(t) - 1) / (t[-1] - t[0]),
                        "min_cycle_hz": min(f), "max_cycle_hz": max(f), "half_swing_hz": (max(f) - min(f)) / 2})
    elif method == "pcm_truncation_quantization_noise":
        for r in rows:
            s = [float(r["gain"]) * v for v in _wave(r)[0]]
            q = 2 ** (int(r["bits"]) - 1) - 1
            codes = [int(v * q) for v in s]
            e = [v - c / q for v, c in zip(s, codes)]
            ee = fsum(v * v for v in e)
            out.append({"bits": int(r["bits"]), "sqnr_db": 10 * log10(fsum(v * v for v in s) / ee),
                        "rms_error_lsb": sqrt(ee / len(e)) * q, "max_abs_error_lsb": max(map(abs, e)) * q,
                        "distinct_codes": len(set(codes))})
    elif method == "newton_equilibria_linear_stability_planar_flow":
        found = []
        for r in rows:
            x, y = float(r["x"]), float(r["y"])
            for _ in range(100):
                u, v = _uv(x, y)
                a, d = -2 * x, -2 * y
                det = a * d - 1
                dx, dy = (-u * d + v) / det, (-v * a + u) / det
                x, y = x + dx, y + dy
                if hypot(dx, dy) < 1e-13:
                    break
            for item in found:
                if hypot(item[0] - x, item[1] - y) < 1e-6:
                    item[2] += 1
                    break
            else:
                found.append([x, y, 1])
        for x, y, count in sorted(found):
            mid, rad = -x - y, hypot(y - x, 1)
            lo, hi = mid - rad, mid + rad
            kind = "saddle" if lo < 0 < hi else ("stable_node" if hi < 0 else "unstable_node")
            out.append({"x": x, "y": y, "eigenvalue_min": lo, "eigenvalue_max": hi, "type": kind, "basin_guesses": count})
    elif method == "poincare_index_winding_number":
        for r in rows:
            cx, cy, rad = float(r["cx"]), float(r["cy"]), float(r["radius"])
            n = int(r["points"])
            f = [_uv(cx + rad * cos(2 * pi * k / n), cy + rad * sin(2 * pi * k / n)) for k in range(n)]
            ang = [atan2(v, u) for u, v in f]
            turns = []
            for k in range(n):
                d = ang[(k + 1) % n] - ang[k]
                while d <= -pi:
                    d += 2 * pi
                while d > pi:
                    d -= 2 * pi
                turns.append(d)
            out.append({"circle": r["circle"], "index": round(fsum(turns) / (2 * pi)),
                        "min_speed": min(hypot(*p) for p in f), "max_abs_turn_rad": max(map(abs, turns))})
    elif method == "saddle_unstable_manifold_rk4_tracing":
        lam = sqrt(2) - 1
        norm = hypot(1, lam)
        for r in rows:
            s = int(r["sign"]) * float(r["offset"]) / norm
            x, y, h, length = s, 1 + s * lam, float(r["step"]), 0.0
            for k in range(1, int(r["n_steps"]) + 1):
                a = _uv(x, y)
                b = _uv(x + h / 2 * a[0], y + h / 2 * a[1])
                c = _uv(x + h / 2 * b[0], y + h / 2 * b[1])
                d = _uv(x + h * c[0], y + h * c[1])
                nx = x + h / 6 * (a[0] + 2 * b[0] + 2 * c[0] + d[0])
                ny = y + h / 6 * (a[1] + 2 * b[1] + 2 * c[1] + d[1])
                length += hypot(nx - x, ny - y)
                x, y = nx, ny
                if k % int(r["report_every"]) == 0:
                    out.append({"branch": r["branch"], "step_index": k, "x": x, "y": y, "arc_length": length,
                                "potential": -x - x ** 3 / 3 + x * y + y - y ** 3 / 3})
    return out
