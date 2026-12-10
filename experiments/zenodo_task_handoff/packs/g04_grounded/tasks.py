"""Synthetic grounded cases tied to scientific computations in recovered notebooks."""
from math import fsum, log, sqrt, exp, pi, sin, cos, atan2, erf, lgamma
from itertools import product

CASES = {}
INPUTS = {}
FUN = {}


def case(name, nb, cell, csv, question, why):
    def add(f):
        CASES[name] = {"data": "synthetic", "input": name, "notebook": nb, "cell": cell,
                       "question": question, "why": why}
        INPUTS[name] = csv
        FUN[name] = f
    return add


def reference(method, rows):
    return FUN[method](rows)


def solve(a, b):
    n = len(b)
    m = [list(r) + [v] for r, v in zip(a, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def col(rows, k):
    return [float(r[k]) for r in rows]


def table(header, data):
    return header + "\n" + "".join(",".join(str(v) for v in r) + "\n" for r in data)


def folds(n):
    s = []
    for i in range(1, n + 1):
        k = i
        while k % 2 == 0:
            k //= 2
        s.append(1 if k % 4 == 1 else 0)
    return s


BITS = table("position,turn", [(i + 1, b) for i, b in enumerate(folds(200))])
BITTXT = ("The CSV holds the turn bits (1 or 0) of a dragon curve, ordered by position. ")


def lz(rows):
    s = "".join(r["turn"] for r in rows)
    i, words = 0, []
    while i < len(s):
        k = 1
        while i + k <= len(s) and s[i:i + k] in s[:i + k - 1]:
            k += 1
        words.append(len(s[i:i + k]))
        i += k
    return [{"phrases": len(words), "longest_phrase": max(words),
             "normalized_complexity": len(words) * log(len(s), 2) / len(s)}]


case("lempel_ziv_1976_exhaustive_complexity", "20493", 1, BITS, BITTXT +
     "Compute the Lempel-Ziv (1976) exhaustive-history parsing of the string s. Starting at index i=0, the next phrase is the "
     "shortest substring s[i..i+k-1] that does not occur as a substring of s[0..i+k-2] (the text before its last character, "
     "overlap allowed); if the string ends first, the remaining suffix is the final phrase and counts. Return one row: "
     "phrases (integer count), longest_phrase (integer length), normalized_complexity (number, phrases*log2(n)/n, n=string length).",
     "Dictionary-free production complexity of the symbolic turn sequence.")(lz)


def bm(rows):
    s = [int(r["turn"]) for r in rows]
    n = len(s)
    c, b, L, m, changes = [1] + [0] * n, [1] + [0] * n, 0, -1, 0
    for i in range(n):
        d = s[i]
        for j in range(1, L + 1):
            d ^= c[j] & s[i - j]
        if d:
            t = c[:]
            for j in range(0, n + 1 - (i - m)):
                c[j + i - m] ^= b[j]
            if 2 * L <= i:
                L, m, b = i + 1 - L, i, t
                changes += 1
    return [{"linear_complexity": L, "length_changes": changes,
             "feedback_weight": sum(c[1:L + 1])}]


case("berlekamp_massey_linear_complexity", "20493", 1, BITS, BITTXT +
     "Run the Berlekamp-Massey algorithm over GF(2) on the whole sequence to find the shortest linear feedback shift register "
     "generating it. Return one row, all integers: linear_complexity (final register length L), length_changes (number of "
     "times L increased), feedback_weight (number of nonzero coefficients c1..cL in the final connection polynomial "
     "1+c1 x+...+cL x^L).",
     "Algebraic shift-register synthesis of the folding sequence.")(bm)


def repair(rows):
    s = [r["turn"] for r in rows]
    rules = []
    nxt = 2
    while True:
        cnt, last = {}, {}
        for i in range(len(s) - 1):
            p = (int(s[i]), int(s[i + 1]))
            if last.get(p, -2) < i - 1:
                cnt[p] = cnt.get(p, 0) + 1
                last[p] = i
        if not cnt:
            break
        p = min(cnt, key=lambda k: (-cnt[k], k))
        if cnt[p] < 2:
            break
        out, i = [], 0
        while i < len(s):
            if i + 1 < len(s) and (int(s[i]), int(s[i + 1])) == p:
                out.append(str(nxt))
                i += 2
            else:
                out.append(s[i])
                i += 1
        s = out
        rules.append(p)
        nxt += 1
    return [{"rules": len(rules), "final_sequence_length": len(s), "grammar_size": 2 * len(rules) + len(s)}]


case("repair_grammar_compression", "20493", 1, BITS, BITTXT +
     "Apply Re-Pair grammar compression. Terminals are 0 and 1; new nonterminals are numbered 2,3,... in creation order. "
     "Repeatedly count non-overlapping occurrences of every adjacent symbol pair (greedy left to right), choose the most "
     "frequent pair (ties: smallest first symbol number, then smallest second), and if its count is at least 2 replace its "
     "occurrences left to right with a new nonterminal; otherwise stop. Return one row of integers: rules, "
     "final_sequence_length, grammar_size (2*rules + final_sequence_length).",
     "Hierarchical grammar inference, the inverse of L-system expansion.")(repair)


def ifs(rows):
    maps = [{k: float(v) for k, v in r.items()} for r in rows]
    A = [[0, 0], [0, 0]]
    t = [0, 0]
    for m in maps:
        for i, k in enumerate((("a", "b"), ("c", "d"))):
            for j in range(2):
                A[i][j] += m["p"] * m[k[j]]
        t[0] += m["p"] * m["e"]
        t[1] += m["p"] * m["f"]
    mu = solve([[1 - A[0][0], -A[0][1]], [-A[1][0], 1 - A[1][1]]], t)
    keys = [(0, 0), (0, 1), (1, 1)]
    M = [[0.0] * 3 for _ in range(3)]
    v = [0.0] * 3
    for m in maps:
        L = [[m["a"], m["b"]], [m["c"], m["d"]]]
        s = [m["e"], m["f"]]
        for r, (i, j) in enumerate(keys):
            for k in range(2):
                for l in range(2):
                    c = keys.index((min(k, l), max(k, l)))
                    M[r][c] += m["p"] * L[i][k] * L[j][l]
            Lm = [sum(L[a][k] * mu[k] for k in range(2)) for a in range(2)]
            v[r] += m["p"] * (Lm[i] * s[j] + s[i] * Lm[j] + s[i] * s[j])
    S = solve([[(i == j) - M[i][j] for j in range(3)] for i in range(3)], v)
    return [{"mean_x": mu[0], "mean_y": mu[1], "var_x": S[0] - mu[0] ** 2,
             "cov_xy": S[1] - mu[0] * mu[1], "var_y": S[2] - mu[1] ** 2}]


case("ifs_invariant_measure_moment_equations", "20493", 1,
     table("a,b,c,d,e,f,p", [(0.5, -0.5, 0.5, 0.5, 0, 0, 0.6), (-0.5, -0.5, 0.5, -0.5, 1, 0, 0.4)]),
     "Each row is an affine map w(z)=[[a,b],[c,d]]z+(e,f), chosen with probability p, of the iterated function system whose "
     "attractor is the dragon curve. For the unique invariant probability measure, solve the exact self-similarity "
     "(fixed-point) linear equations for the first and second moments (no sampling). Return one row of numbers: mean_x, "
     "mean_y, var_x, cov_xy, var_y (central second moments).",
     "Exact moments of the fractal's self-similar measure.")(ifs)

BOARD = ["0110001100", "0100101101", "0001100001", "1000000111", "1101011000", "0001010010", "0111000110", "0000110100", "1010000001", "1011001001"]
BT = table("row,col,alive", [(y, x, BOARD[y][x]) for y in range(10) for x in range(10)])


def grid(rows):
    return {(int(r["row"]), int(r["col"])) for r in rows if r["alive"] == "1"}


def hk(rows):
    live = grid(rows)
    seen, sizes = set(), []
    for c in sorted(live):
        if c in seen:
            continue
        seen.add(c)
        stack, n = [c], 0
        while stack:
            y, x = stack.pop()
            n += 1
            for q in (((y + 1) % 10, x), ((y - 1) % 10, x), (y, (x + 1) % 10), (y, (x - 1) % 10)):
                if q in live and q not in seen:
                    seen.add(q)
                    stack.append(q)
        sizes.append(n)
    big = max(sizes)
    rest = list(sizes)
    rest.remove(big)
    return [{"clusters": len(sizes), "largest": big,
             "mean_finite_cluster_size": sum(s * s for s in rest) / sum(rest)}]


case("percolation_cluster_labeling_mean_size", "983", 1, BT,
     "The CSV is a 10x10 Game of Life board on a torus (periodic in both directions). Label clusters of live cells using "
     "4-neighbour (von Neumann) connectivity. Return one row: clusters (integer), largest (integer size), "
     "mean_finite_cluster_size (number, sum s^2 / sum s over all clusters except one largest cluster).",
     "Percolation-theory cluster statistics of the live configuration.")(hk)


def mink(rows):
    live = grid(rows)
    V, E = set(), set()
    for y, x in live:
        for a, b in product((0, 1), repeat=2):
            V.add(((y + a) % 10, (x + b) % 10))
        E |= {("h", y, x), ("h", (y + 1) % 10, x), ("v", y, x), ("v", y, (x + 1) % 10)}
    F = len(live)
    return [{"area": F, "perimeter": 2 * len(E) - 4 * F, "euler_characteristic": len(V) - len(E) + F}]


case("minkowski_functionals_cubical_complex", "983", 1, BT,
     "The CSV is a 10x10 Game of Life board on a torus. Treat each live cell as a closed unit square (squares sharing an "
     "edge or corner are glued, with periodic wrapping). Compute the two-dimensional Minkowski functionals of the union. "
     "Return one row of integers: area (number of squares), perimeter (number of unit edges bordering exactly one live "
     "square), euler_characteristic (vertices - edges + faces of the cubical complex).",
     "Integral-geometric morphology of the pattern.")(mink)


def eden(rows):
    W = 4
    out = []
    images = {}
    for s in range(1 << 16):
        n = 0
        for y in range(4):
            for x in range(4):
                k = sum(s >> (((y + a) % W) * 4 + (x + b) % W) & 1 for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)
                if k == 3 or (k == 2 and s >> (y * 4 + x) & 1):
                    n |= 1 << (y * 4 + x)
        images[n] = images.get(n, 0) + 1
    for r in rows:
        t = sum(int(ch) << i for i, ch in enumerate(r["board_bits"].strip("b")))
        out.append({"pattern": r["pattern"], "predecessors": images.get(t, 0), "is_garden_of_eden": int(t not in images),
                    "total_garden_of_eden_states": 65536 - len(images)})
    return out


case("life_garden_of_eden_preimage_enumeration", "983", 1,
     table("pattern,board_bits", [("empty", "b" + "0" * 16), ("block", "b0000011001100000"), ("single", "b" + "1" + "0" * 15),
                                  ("row", "b1111000000000000"), ("diag", "b1000010000100001")]),
     "Each board_bits string (after the leading letter b) lists a 4x4 torus board row by row (16 cells, 1=alive). Under "
     "Conway's B3/S23 rule with the 8 neighbour offsets taken modulo 4 (each offset counted once), enumerate all 65536 "
     "states. For each input pattern in file order return: pattern (string), predecessors (integer number of states that "
     "map to it in one step), is_garden_of_eden (integer 1 if none, else 0), total_garden_of_eden_states (integer, number "
     "of the 65536 states with no predecessor).",
     "Reverse-dynamics (surjectivity) analysis of the automaton.")(eden)

SIG = [round(0.3 * sin(1.7 * i) + 0.4 * cos(0.9 * i * i) + (0 if i < 14 else 2.0 if i < 27 else -0.5), 3) for i in range(40)]


def ediv(rows):
    y = [[float(r["y1"]), float(r["y2"])] for r in rows]
    n = len(y)
    d = [[sqrt(sum((a - b) ** 2 for a, b in zip(p, q))) for q in y] for p in y]
    cuts = [0, n]
    out = []
    for step in (1, 2):
        best = None
        for s, e in zip(cuts, cuts[1:]):
            for t in range(s + 5, e - 4):
                for k in range(t + 5, e + 1):
                    a, b = range(s, t), range(t, k)
                    m, q = len(a), len(b)
                    cross = fsum(d[i][j] for i in a for j in b) * 2 / (m * q)
                    wa = fsum(d[i][j] for i in a for j in a) / (m * (m - 1))
                    wb = fsum(d[i][j] for i in b for j in b) / (q * (q - 1))
                    stat = m * q / (m + q) * (cross - wa - wb)
                    if best is None or stat > best[0]:
                        best = (stat, t, k)
        out.append({"step": step, "change_index": best[1], "right_window_end": best[2], "statistic": best[0]})
        cuts = sorted(cuts + [best[1]])
    return out


case("matteson_james_e_divisive_energy", "4867", 1,
     table("t,y1,y2", [(i, v, round(0.5 * v + 0.35 * sin(2.3 * i), 3)) for i, v in enumerate(SIG)]),
     "The CSV is a bivariate piecewise-constant noisy signal ordered by t (0-based). Perform two steps of the Matteson-James "
     "E-divisive procedure with Euclidean distance (exponent 1) and minimum segment size 5. Within each current segment "
     "[s,e), for every split t and right end k with t-s>=5, k-t>=5, k<=e, let A=[s,t), B=[t,k), m=|A|, q=|B| and "
     "Q = m*q/(m+q) * (2/(m q) sum_{A,B}|yi-yj| - sum_{i!=j in A}|yi-yj|/(m(m-1)) - sum_{i!=j in B}|yi-yj|/(q(q-1))). "
     "Take the maximizing (t,k) over all segments, add t as a change point (no permutation test), and repeat once. Return "
     "two rows: step (integer 1,2), change_index (integer t), right_window_end (integer k), statistic (number Q).",
     "Nonparametric energy-distance divergence segmentation.")(ediv)


def fearn(rows):
    y = col(rows, "y")
    n = len(y)
    p = 0.08

    def ml(s, t):
        seg = y[s:t]
        m = len(seg)
        S = fsum(seg)
        SS = fsum(v * v for v in seg)
        return exp(-0.5 * m * log(2 * pi) - 0.5 * log(1 + 4 * m) - 0.5 * (SS - 4 * S * S / (1 + 4 * m)))

    F = [1.0] + [0.0] * n
    for t in range(1, n + 1):
        F[t] = fsum(F[s] * (p if s else 1) * (1 - p) ** (t - s - 1) * ml(s, t) for s in range(t))
    B = [0.0] * n + [1.0]
    for s in range(n - 1, -1, -1):
        B[s] = fsum((1 - p) ** (t - s - 1) * ml(s, t) * (p * B[t] if t < n else 1) for t in range(s + 1, n + 1))
    pr = [(F[t] * p * B[t] / F[n], t) for t in range(1, n)]
    top = sorted(pr, key=lambda v: (-v[0], v[1]))[:3]
    return [{"rank": i + 1, "change_index": t, "posterior_probability": v,
             "expected_changes": fsum(x for x, _ in pr), "log_evidence": log(F[n])} for i, (v, t) in enumerate(top)]


case("fearnhead_exact_changepoint_posterior", "4867", 4, table("t,y", list(enumerate(SIG))),
     "The CSV is a noisy piecewise-constant signal y ordered by t=0..n-1. Use the exact offline Bayesian product-partition "
     "model (Fearnhead recursions): each gap t=1..n-1 independently starts a new segment with probability 0.08; each segment "
     "mean has prior Normal(0, variance 4); observations are Normal(segment mean, variance 1). Compute the exact posterior "
     "probability that a new segment starts at each index t. Return the 3 most probable (descending, ties smaller index): "
     "rank (integer), change_index (integer), posterior_probability (number), expected_changes (number, posterior expected "
     "number of change points), log_evidence (natural log of the marginal likelihood).",
     "Offline exact marginalisation over all segmentations rather than a single optimum.")(fearn)

PTS = [(0.1, 0.1), (0.9, 0.15), (0.2, 0.85), (0.8, 0.9), (0.45, 0.5), (0.65, 0.3), (0.3, 0.35), (0.7, 0.65), (0.15, 0.55), (0.5, 0.8)]
SC = table("x,y,z", [(a, b, round(sin(3 * a) + b * b, 4)) for a, b in PTS])


def krig(rows):
    P = [(float(r["x"]), float(r["y"])) for r in rows]
    z = col(rows, "z")

    def g(a, b):
        h = sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)
        return 0.0 if h == 0 else 0.05 + 0.95 * (1 - exp(-h / 0.4))

    out = []
    for i, q in enumerate([(0.5, 0.4), (0.35, 0.7)]):
        n = len(P)
        A = [[g(a, b) for b in P] + [1] for a in P] + [[1] * n + [0]]
        rhs = [g(a, q) for a in P] + [1]
        w = solve(A, rhs)
        out.append({"target": i + 1, "prediction": fsum(a * b for a, b in zip(w, z)),
                    "kriging_variance": fsum(a * b for a, b in zip(w, rhs)), "lagrange_multiplier": w[n]})
    return out


case("ordinary_kriging_exponential_variogram", "20521", 1, SC,
     "The CSV holds scattered samples z at (x,y). Predict by ordinary kriging with semivariogram gamma(0)=0 and "
     "gamma(h)=0.05+0.95*(1-exp(-h/0.4)) for h>0, Euclidean h, all samples as neighbours. Solve sum_j w_j gamma_ij + mu = "
     "gamma_i0, sum w=1. Targets in order: 1=(0.5,0.4), 2=(0.35,0.7). Return rows: target (integer), prediction, "
     "kriging_variance (sum_i w_i gamma_i0 + mu), lagrange_multiplier (mu).",
     "Geostatistical best linear unbiased prediction with uncertainty.")(krig)


def mls(rows):
    P = [(float(r["x"]), float(r["y"]), float(r["z"])) for r in rows]
    out = []
    for i, (qx, qy) in enumerate([(0.5, 0.4), (0.35, 0.7)]):
        A = [[0.0] * 3 for _ in range(3)]
        b = [0.0] * 3
        for x, y, z in P:
            w = exp(-((x - qx) ** 2 + (y - qy) ** 2) / 0.09)
            phi = (1, x - qx, y - qy)
            for r in range(3):
                b[r] += w * phi[r] * z
                for c in range(3):
                    A[r][c] += w * phi[r] * phi[c]
        s = solve(A, b)
        out.append({"target": i + 1, "value": s[0], "gradient_x": s[1], "gradient_y": s[2]})
    return out


case("moving_least_squares_surface", "20521", 2, SC,
     "The CSV holds scattered samples z at (x,y). At each target q, 1=(0.5,0.4) and 2=(0.35,0.7), fit by moving least squares "
     "the linear basis (1, x-qx, y-qy) minimising sum_i w_i (residual_i)^2 with w_i=exp(-d_i^2/0.09), d_i the Euclidean "
     "distance to q. Return rows: target (integer), value (fitted constant), gradient_x, gradient_y (fitted slopes).",
     "Meshfree locally weighted surface reconstruction.")(mls)


def bspl(rows):
    f = col(rows, "value")
    n = len(f)
    A = [[0.0] * n for _ in range(n)]
    for i in range(n):
        A[i][i] += 4 / 6
        for j in (i - 1, i + 1):
            k = -j if j < 0 else 2 * (n - 1) - j if j >= n else j
            A[i][k] += 1 / 6
    c = solve(A, f)
    out = []
    for q in (0.4, 3.25, 7.5, 10.8):
        i = int(q)
        t = q - i
        w = [(1 - t) ** 3 / 6, (3 * t ** 3 - 6 * t * t + 4) / 6, (-3 * t ** 3 + 3 * t * t + 3 * t + 1) / 6, t ** 3 / 6]
        v = 0
        for m in range(4):
            k = i - 1 + m
            k = -k if k < 0 else 2 * (n - 1) - k if k >= n else k
            v += w[m] * c[k]
        out.append({"position": q, "interpolated": v})
    return out


case("unser_cubic_bspline_prefilter_interpolation", "20521", 11,
     table("index,value", list(enumerate([0.2, 0.9, 0.4, -0.3, 0.1, 1.2, 1.1, 0.0, -0.8, -0.2, 0.6, 0.5]))),
     "The CSV is a uniformly sampled signal (index 0..n-1). Perform cubic B-spline interpolation (Unser): find coefficients c "
     "with (c[k-1]+4c[k]+c[k+1])/6 = value[k] for all k, using whole-sample mirror boundaries c[-j]=c[j], "
     "c[n-1+j]=c[n-1-j]; solve exactly. Evaluate the spline at positions 0.4, 3.25, 7.5, 10.8. Return rows in that order: "
     "position (number), interpolated (number).",
     "Inverse-filtered B-spline reconstruction of sampled images.")(bspl)

CTRL = table("x,y", [(-0.3, -0.3), (0, 0), (0.25, -0.25), (0.3, 0.3)])


def catm(rows):
    P = [(float(r["x"]), float(r["y"])) for r in rows]
    P = [tuple(2 * P[0][i] - P[1][i] for i in (0, 1))] + P + [tuple(2 * P[-1][i] - P[-2][i] for i in (0, 1))]
    out = []
    for s in range(len(P) - 3):
        p = P[s:s + 4]
        t = [0.0]
        for a, b in zip(p, p[1:]):
            t.append(t[-1] + ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.25)
        u = (t[1] + t[2]) / 2

        def L(a, b, ta, tb):
            return tuple(((tb - u) * a[i] + (u - ta) * b[i]) / (tb - ta) for i in (0, 1))

        A = [L(p[i], p[i + 1], t[i], t[i + 1]) for i in range(3)]
        B = [L(A[i], A[i + 1], t[i], t[i + 2]) for i in range(2)]
        C = L(B[0], B[1], t[1], t[2])
        out.append({"segment": s + 1, "knot_length": t[2] - t[1], "mid_x": C[0], "mid_y": C[1]})
    return out


case("centripetal_catmull_rom_spline", "20326", 1, CTRL,
     "The CSV lists ordered 2D points. Build a centripetal Catmull-Rom spline (knot increments = Euclidean distance^0.5) "
     "with phantom end points 2*P_first-P_second and 2*P_last-P_second_last, using the Barry-Goldman pyramidal evaluation. "
     "For each of the 3 segments between consecutive original points, evaluate at the middle of its knot interval. Return "
     "rows: segment (integer from 1), knot_length (number t2-t1), mid_x, mid_y.",
     "Cusp-free parameterisation-dependent interpolating spline.")(catm)


def arclen(rows):
    P = [(float(r["x"]), float(r["y"])) for r in rows]

    def speed(t):
        d = [3 * ((1 - t) ** 2 * (P[1][i] - P[0][i]) + 2 * (1 - t) * t * (P[2][i] - P[1][i]) + t * t * (P[3][i] - P[2][i])) for i in (0, 1)]
        return sqrt(d[0] ** 2 + d[1] ** 2)

    def length(a, b):
        def S(a, b):
            return (b - a) / 6 * (speed(a) + 4 * speed((a + b) / 2) + speed(b))
        h = (b - a) / 400
        return fsum(S(a + i * h, a + (i + 1) * h) for i in range(400))

    total = length(0, 1)
    out = []
    for f in (0.25, 0.5, 0.75):
        lo, hi = 0.0, 1.0
        for _ in range(45):
            m = (lo + hi) / 2
            if length(0, m) < f * total:
                lo = m
            else:
                hi = m
        t = (lo + hi) / 2
        pt = [(1 - t) ** 3 * P[0][i] + 3 * (1 - t) ** 2 * t * P[1][i] + 3 * (1 - t) * t * t * P[2][i] + t ** 3 * P[3][i] for i in (0, 1)]
        out.append({"fraction": f, "total_length": total, "parameter": t, "x": pt[0], "y": pt[1]})
    return out


case("bezier_arc_length_reparameterization", "20326", 1, CTRL,
     "The four CSV rows are, in order, the control points P0..P3 of a cubic Bezier curve. Reparameterise it by arc length: "
     "compute the exact total length (integral of |B'(t)| over [0,1], converged to at least 1e-11) and find the parameter t "
     "at which the arc length from 0 equals fractions 0.25, 0.5, 0.75 of the total. Return rows in that order: fraction, "
     "total_length, parameter, x, y (all numbers).",
     "Quadrature plus root finding for constant-speed curve traversal.")(arclen)


def gmle(rows):
    x = col(rows, "x")
    n = len(x)
    m = fsum(x) / n
    s = log(m) - fsum(log(v) for v in x) / n

    def psi(z):
        r = 0.0
        while z < 10:
            r -= 1 / z
            z += 1
        f = 1 / (z * z)
        return r + log(z) - 0.5 / z - f * (1 / 12 - f * (1 / 120 - f * (1 / 252 - f * (1 / 240 - f / 132))))

    lo, hi = 1e-3, 1e3
    for _ in range(100):
        mid = sqrt(lo * hi)
        if log(mid) - psi(mid) > s:
            lo = mid
        else:
            hi = mid
    k = sqrt(lo * hi)
    th = m / k
    ll = fsum((k - 1) * log(v) - v / th for v in x) - n * (lgamma(k) + k * log(th))
    return [{"shape": k, "scale": th, "log_likelihood": ll}]


case("gamma_maximum_likelihood_digamma_solve", "20501", 1,
     table("x", [(v,) for v in [0.31, 1.7, 2.4, 0.9, 5.2, 3.1, 0.55, 1.2, 4.4, 2.0, 0.75, 6.8, 1.45, 2.9, 0.18, 3.6]]),
     "Fit a Gamma(shape k, scale theta) distribution (location 0) to x by exact maximum likelihood: solve "
     "ln(k)-digamma(k) = ln(mean x) - mean(ln x) to full convergence and set theta=mean/k. Return one row: shape, scale, "
     "log_likelihood (natural log, full density).",
     "Likelihood estimation requiring digamma root solving, unlike moment matching.")(gmle)


def zig(rows):
    out = []
    for r0 in rows:
        N = int(r0["layers"])

        def f(x):
            return exp(-x * x / 2)

        def build(r):
            v = r * f(r) + sqrt(pi / 2) * (1 - erf(r / sqrt(2)))
            x, xs = r, [r]
            for _ in range(N - 2):
                y = f(x) + v / x
                if y >= 1:
                    return 1, v, xs
                x = sqrt(-2 * log(y))
                xs.append(x)
            return f(x) + v / x - 1, v, xs

        lo, hi = 1.0, 6.0
        for _ in range(100):
            m = (lo + hi) / 2
            if build(m)[0] > 0:
                lo = m
            else:
                hi = m
        r = (lo + hi) / 2
        _, v, xs = build(r)
        eff = sqrt(pi / 2) / (N * v)
        out.append({"layers": N, "tail_start": r, "layer_area": v, "acceptance_ratio": eff})
    return out


case("marsaglia_tsang_ziggurat_construction", "20501", 1, table("layers", [(8,), (32,), (128,)]),
     "For each row, construct the Marsaglia-Tsang ziggurat for the unnormalised half-normal f(x)=exp(-x^2/2), x>=0, with N="
     "layers equal-area regions: the base region (rectangle [0,r]x[0,f(r)] plus tail beyond r) has area v, and N-1 "
     "rectangles stacked above, with x_1=r, f(x_{i+1})=f(x_i)+v/x_i, the top rectangle ending exactly at height 1. Solve for r. "
     "Return rows: layers (integer), tail_start (r), layer_area (v), acceptance_ratio (sqrt(pi/2)/(N*v)).",
     "Design of the rejection sampler used to generate normal variates.")(zig)


def levinson(rows):
    x = col(rows, "amplitude")
    n = len(x)
    R = [fsum(x[i] * x[i + k] for i in range(n - k)) / n for k in range(7)]
    a, E, out = [], R[0], []
    for m in range(1, 7):
        k = (R[m] - fsum(a[j] * R[m - 1 - j] for j in range(m - 1))) / E
        a = [a[j] - k * a[m - 2 - j] for j in range(m - 1)] + [k]
        E *= 1 - k * k
        out.append({"order": m, "reflection": k, "prediction_error": E, "first_coefficient": a[0]})
    return out


FM = [round(sin(2 * pi * 220 * i / 2000 + sin(2 * pi * 220 * i / 2000)) + 0.05 * sin(1.9 * i * i), 6) for i in range(80)]
case("levinson_durbin_linear_prediction", "20511", 1, table("n,amplitude", list(enumerate(FM))),
     "The CSV is a sampled FM tone (with a small perturbation). Using biased autocorrelations r_k=(1/N) sum x_n x_{n+k} (no "
     "mean removal, no window), run the Levinson-Durbin recursion to order 6 for the predictor x_n ~ sum a_j x_{n-j}. "
     "Return rows for order 1..6: order (integer), reflection (k_m, equal to the new a_m), prediction_error (E_m, E_0=r_0), "
     "first_coefficient (a_1 at that order).",
     "All-pole spectral modelling of the modulated tone.")(levinson)


def adpcm(rows):
    steps = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143]
    adj = [-1, -1, -1, -1, 2, 4, 6, 8]
    pred, idx, errs, codes = 0, 0, [], 0
    for r in rows:
        s = int(r["sample"])
        st = steps[idx]
        d = s - pred
        sign = 8 if d < 0 else 0
        d = abs(d)
        code, diff = 0, st >> 3
        for bit, sh in ((4, 0), (2, 1), (1, 2)):
            if d >= st >> sh:
                code |= bit
                d -= st >> sh
                diff += st >> sh
        pred = max(-32768, min(32767, pred - diff if sign else pred + diff))
        idx = max(0, min(31, idx + adj[code]))
        codes += code | sign
        errs.append(s - pred)
    return [{"code_sum": codes, "final_predictor": pred, "final_step_index": idx,
             "mean_squared_error": sum(e * e for e in errs) / len(errs)}]


case("ima_adpcm_waveform_coding", "824", 4,
     table("n,sample", [(i, int(9 * sin(2 * pi * i / 31 + 2 * sin(2 * pi * i / 97)) * 10)) for i in range(120)]),
     "Encode the integer audio samples with IMA ADPCM (4-bit codes), predictor and step index starting at 0. Step table "
     "(indices 0..31, index clamped to this range): 7,8,9,10,11,12,13,14,16,17,19,21,23,25,28,31,34,37,41,45,50,55,60,66,73,"
     "80,88,97,107,118,130,143. Per sample: step=table[index]; d=sample-predictor; sign bit 8 if d<0, d=|d|; code=0, "
     "vpdiff=step>>3; for (bit,shift) in (4,0),(2,1),(1,2): if d>=step>>shift then set bit, d-=step>>shift, "
     "vpdiff+=step>>shift. predictor -= or += vpdiff by sign, clamp to int16; index += [-1,-1,-1,-1,2,4,6,8][code without "
     "sign]. Return one row: code_sum (integer sum of the 4-bit codes including sign bit), final_predictor (integer), "
     "final_step_index (integer), mean_squared_error (number, sample minus updated predictor).",
     "Adaptive differential codec for the generated audio.")(adpcm)


def rice(rows):
    x = [int(r["sample"]) for r in rows]
    out = []
    for order in range(4):
        res = []
        for i in range(3, len(x)):
            c = [[], [1], [2, -1], [3, -3, 1]][order]
            res.append(x[i] - sum(a * x[i - 1 - j] for j, a in enumerate(c)))
        u = [2 * e if e >= 0 else -2 * e - 1 for e in res]
        bits, k = min((sum((v >> k) + 1 + k for v in u), k) for k in range(15))
        out.append({"order": order, "rice_parameter": k, "residual_bits": bits})
    return out


case("flac_fixed_prediction_golomb_rice_coding", "824", 4,
     table("n,sample", [(i, int(9830 * sin(2 * pi * (i / 60 + 0.3 * sin(2 * pi * i / 150))))) for i in range(150)]),
     "Evaluate FLAC-style lossless coding of the integer samples. For fixed predictor orders 0..3 (predictions 0; x[i-1]; "
     "2x[i-1]-x[i-2]; 3x[i-1]-3x[i-2]+x[i-3]), form residuals for i>=3 for every order, zigzag map e>=0 to 2e and e<0 to "
     "-2e-1, and choose the Rice parameter k in 0..14 minimising total bits sum((u>>k)+1+k) (ties smallest k). Return rows by "
     "order: order, rice_parameter, residual_bits (all integers).",
     "Entropy-coding cost of linear prediction residuals.")(rice)


def isid(rows):
    tr = {}
    for r in rows:
        tr.setdefault(r["train"], []).append(float(r["time"]))
    names = sorted(tr)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            A, B = sorted(tr[a]), sorted(tr[b])
            ev = sorted(set([0.0, 100.0] + A + B))
            tot = 0
            for lo, hi in zip(ev, ev[1:]):
                v = []
                for T in (A, B):
                    full = [0.0] + T + [100.0]
                    v.append(next(q - p for p, q in zip(full, full[1:]) if p <= lo and q >= hi and q > p))
                tot += abs(v[0] - v[1]) / max(v) * (hi - lo)
            out.append({"train_a": a, "train_b": b, "isi_distance": tot / 100})
    return out


case("kreuz_isi_distance", "20370", 4,
     table("train,time", [(n, t) for n, ts in (("a", [4, 11, 23, 31, 47, 52, 68, 83, 91]), ("b", [7, 13, 22, 40, 55, 61, 79, 95]),
                                              ("c", [2, 5, 9, 30, 33, 36, 70, 74])) for t in ts]),
     "Compute the Kreuz ISI-distance between every pair of spike trains on the window [0,100]. Treat 0 and 100 as auxiliary "
     "spikes of every train. At time t, nu(t) is the length of the interval between consecutive (real or auxiliary) spikes "
     "containing t; I(t)=|nu_a-nu_b|/max(nu_a,nu_b); the distance is the time average of I over [0,100]. Return rows for pairs "
     "ordered alphabetically: train_a, train_b (strings), isi_distance (number).",
     "Time-scale-free instantaneous rate dissimilarity.")(isid)


def mur(rows):
    out = []
    for r in rows:
        S = float(r["courant"])
        res = []
        for N, mur_on in ((101, True), (401, False)):
            off = 0 if mur_on else 150
            a = [0.0] * N
            b = [0.0] * N
            probe = []
            for n in range(200):
                c = [0.0] * N
                for i in range(1, N - 1):
                    c[i] = 2 * b[i] - a[i] + S * S * (b[i + 1] - 2 * b[i] + b[i - 1])
                if n < 60:
                    c[50 + off] += sin(pi * n / 60) ** 4
                if mur_on:
                    k = (S - 1) / (S + 1)
                    c[0] = b[1] + k * (c[1] - b[0])
                    c[-1] = b[-2] + k * (c[-2] - b[-1])
                a, b = b, c
                probe.append(c[75 + off])
            res.append(probe)
        err = max(abs(p - q) for p, q in zip(*res))
        ref = max(abs(q) for q in res[1])
        out.append({"courant": S, "max_reflection_error": err, "reference_peak": ref, "relative_error": err / ref})
    return out


case("mur_first_order_absorbing_boundary", "1714", 1, table("courant", [(0.5,), (0.7,), (0.9,)]),
     "For each Courant number S, simulate the 1D scalar wave equation u_i^{n+1}=2u_i^n-u_i^{n-1}+S^2(u_{i+1}-2u_i+u_{i-1}) "
     "for n=0..199 from zero initial levels, adding soft source sin^4(pi n/60) (for n<60) to u^{n+1} at the source node. Case "
     "A: 101 nodes, source node 50, probe node 75, first-order Mur boundaries u_0^{n+1}=u_1^n+(S-1)/(S+1)(u_1^{n+1}-u_0^n) "
     "(mirrored on the right). Case B (reference): 401 nodes with ends fixed at 0, source 200, probe 225. Compare probe values "
     "of u^{n+1}. Return rows: courant, max_reflection_error (max |A-B|), reference_peak (max |B|), relative_error (ratio).",
     "Quantifies spurious reflection of an absorbing boundary, the role of the PML.")(mur)


def zeroone(rows):
    series = {}
    for row in rows:
        series.setdefault(float(row["r"]), []).append(float(row["x"]))
    out = []
    for r in series:
        phi = series[r]
        Ks = []
        for c in (0.8, 1.7, 2.3):
            p = q = 0.0
            P, Q = [], []
            for j, v in enumerate(phi, 1):
                p += v * cos(j * c)
                q += v * sin(j * c)
                P.append(p)
                Q.append(q)
            mean = fsum(phi) / 300
            D = []
            for n in range(1, 31):
                M = fsum((P[j + n] - P[j]) ** 2 + (Q[j + n] - Q[j]) ** 2 for j in range(270)) / 270
                D.append(M - mean ** 2 * (1 - cos(n * c)) / (1 - cos(c)))
            a = list(range(1, 31))
            ma, md = fsum(a) / 30, fsum(D) / 30
            cov = fsum((i - ma) * (d - md) for i, d in zip(a, D))
            Ks.append(cov / sqrt(fsum((i - ma) ** 2 for i in a) * fsum((d - md) ** 2 for d in D)))
        out.append({"r": r, "median_K": sorted(Ks)[1]})
    return out


def orbit(r):
    x = 0.3
    out = []
    for i in range(400):
        x = r * x * (1 - x)
        if i >= 100:
            out.append(round(x, 6))
    return out


case("gottwald_melbourne_zero_one_chaos_test", "20473", 1,
     table("r,j,x", [(r, j + 1, v) for r in (3.2, 3.5, 3.7, 3.9) for j, v in enumerate(orbit(r))]),
     "The CSV holds, for each logistic growth rate r, a series phi_j=x (j=1..300) of the logistic map; use the values as given. "
     "Apply the Gottwald-Melbourne 0-1 test (correlation version) with c in {0.8,1.7,2.3}: "
     "p(n)=sum_{j<=n} phi_j cos(jc), q likewise with sin; for lags n=1..30, M(n)=(1/270) sum_{j=1}^{270} "
     "[(p(j+n)-p(j))^2+(q(j+n)-q(j))^2]; D(n)=M(n)-mean(phi)^2 (1-cos nc)/(1-cos c), mean over all 300 values. K_c is the "
     "Pearson correlation of n with D(n). Return rows in increasing r: r, median_K (median of the three K_c).",
     "Model-free binary diagnostic of chaos from a time series.")(zeroone)


def halton(rows):
    def vdc(i, b):
        f, r = 1.0, 0.0
        while i:
            f /= b
            r += f * (i % b)
            i //= b
        return r

    box = {r["variable"]: (float(r["lower"]), float(r["upper"])) for r in rows}
    out = []
    vol = 1
    for lo, hi in box.values():
        vol *= hi - lo
    for N in (64, 256, 1024):
        s = []
        for i in range(1, N + 1):
            x, y, z = [box[v][0] + (box[v][1] - box[v][0]) * vdc(i, b) for v, b in (("x", 2), ("y", 3), ("z", 5))]
            s.append(x * x + 2 * y + sin(z))
        out.append({"points": N, "estimate": vol * fsum(s) / N})
    return out


case("halton_quasi_monte_carlo_integration", "21573", 5, table("variable,lower,upper", [("x", 0, 2), ("y", -1, 3), ("z", 0, 2.5)]),
     "Integrate e(x,y,z)=x^2+2y+sin(z) over the box given by the CSV bounds using the unscrambled Halton sequence: points "
     "i=1..N with radical inverses in base 2 for x, 3 for y, 5 for z, mapped linearly to the bounds; estimate = volume times "
     "mean of e. Return rows for N=64,256,1024: points (integer), estimate (number).",
     "Low-discrepancy cubature of the symbolic integrand.")(halton)
