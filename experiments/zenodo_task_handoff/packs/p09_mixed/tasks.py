"""Mixed published-data pack: multivariate, regression, network, inequality and time-series methods."""
from datetime import datetime
from math import cos, exp, fsum, log, pi, sin, sqrt
from statistics import NormalDist

CASES = {}
FNS = {}
IRIS = ("Features are, in this order, sepal_length, sepal_width, petal_length, petal_width (no missing values). "
        "Rows keep their data order (index 0 first). ")
MPG = "Use all rows in data order (no missing values). "
NET = ("Build an undirected simple unweighted graph: nodes are airport codes, and two airports are adjacent if any row "
       "has them as origin and destination in either direction (all carriers pooled, no self-loops, no multi-edges). ")
CNT = ("Each row is one county. Use the column civilian_labor_force (positive integers, no missing values). ")


def case(name, data, why, question):
    def add(fn):
        CASES[name] = {"data": data, "question": question, "why": why}
        FNS[name] = fn
        return fn
    return add


def reference(method, rows):
    return FNS[method](rows)


def solve(a, b):
    n = len(a)
    m = [list(a[i]) + list(b[i]) for i in range(n)]
    det = 1.0
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if p != c:
            m[c], m[p] = m[p], m[c]
            det = -det
        det *= m[c][c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            if f:
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    w = len(m[0]) - n
    x = [[0.0] * w for _ in range(n)]
    for i in range(n - 1, -1, -1):
        for k in range(w):
            x[i][k] = (m[i][n + k] - fsum(m[i][j] * x[j][k] for j in range(i + 1, n))) / m[i][i]
    return x, det


def iris(rows):
    keys = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
    return [[float(r[k]) for k in keys] for r in rows], [r["species"] for r in rows]


def itenths(x):
    return [[round(10 * v) for v in row] for row in x]


def sqd(a, b):
    return sum((u - v) ** 2 for u, v in zip(a, b))


def scatter(x):
    n, p = len(x), len(x[0])
    mu = [fsum(r[j] for r in x) / n for j in range(p)]
    return [[fsum((r[j] - mu[j]) * (r[k] - mu[k]) for r in x) for k in range(p)] for j in range(p)], mu


def two_species(rows):
    x, y = iris(rows)
    keep = [i for i in range(len(y)) if y[i] in ("versicolor", "virginica")]
    return [x[i] for i in keep], [y[i] for i in keep]


TWO = "Keep only species versicolor and virginica (100 rows, data order). "


@case("friedman_rafsky_mst_runs_test", "iris", "Multivariate Wald-Wolfowitz runs test on a minimum spanning tree.",
      IRIS + TWO + "Run the Friedman-Rafsky two-sample test. Build the Euclidean minimum spanning tree of the pooled points "
      "with Kruskal's algorithm; compare edges by exact squared distance (measurements are multiples of 0.1), breaking ties "
      "by the smaller endpoint index then the larger endpoint index. R = 1 + number of tree edges joining different species. "
      "With m=n=50, N=m+n, E[R] = 2mn/N + 1. C = number of unordered pairs of tree edges sharing a node = sum_i d_i(d_i-1)/2. "
      "Var[R|C] = (2mn/(N(N-1))) * ((2mn-N)/N + (C-N+2)/((N-2)(N-3)) * (N(N-1)-4mn+2)). z=(R-E[R])/sqrt(Var). "
      "Return one row: runs (int), shared_node_pairs (int), expected_runs (number), z (number).")
def _fr(rows):
    x, y = two_species(rows)
    x = itenths(x)
    n = len(x)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    deg = [0] * n
    r = 1
    for _, i, j in sorted((sqd(x[i], x[j]), i, j) for i in range(n) for j in range(i + 1, n)):
        a, b = find(i), find(j)
        if a != b:
            parent[a] = b
            deg[i] += 1
            deg[j] += 1
            r += y[i] != y[j]
    m = k = 50
    c = sum(d * (d - 1) // 2 for d in deg)
    e = 2 * m * k / n + 1
    v = 2 * m * k / (n * (n - 1)) * ((2 * m * k - n) / n + (c - n + 2) / ((n - 2) * (n - 3)) * (n * (n - 1) - 4 * m * k + 2))
    return [{"runs": r, "shared_node_pairs": c, "expected_runs": e, "z": (r - e) / sqrt(v)}]


@case("szekely_rizzo_energy_distance", "iris", "Energy statistic compares two multivariate distributions via expected pairwise distances.",
      IRIS + TWO + "Compute the Szekely-Rizzo energy two-sample statistic with Euclidean distance, using V-statistic means "
      "(all ordered pairs, including zero self-distances): A = mean distance versicolor-virginica, B = mean distance within "
      "versicolor, C = mean distance within virginica. energy = 2A-B-C, statistic = (n1*n2/(n1+n2))*energy, "
      "h = energy/(2A). Return one row: between_mean, within_versicolor, within_virginica, energy, statistic, h (all numbers).")
def _energy(rows):
    x, y = two_species(rows)
    a = [p for p, s in zip(x, y) if s == "versicolor"]
    b = [p for p, s in zip(x, y) if s == "virginica"]

    def md(u, v):
        return fsum(sqrt(sqd(p, q)) for p in u for q in v) / (len(u) * len(v))
    A, B, C = md(a, b), md(a, a), md(b, b)
    e = 2 * A - B - C
    return [{"between_mean": A, "within_versicolor": B, "within_virginica": C, "energy": e,
             "statistic": len(a) * len(b) / (len(a) + len(b)) * e, "h": e / (2 * A)}]


@case("schilling_henze_neighbor_coincidence", "iris", "Nearest-neighbor label coincidence test for equality of two multivariate distributions.",
      IRIS + TWO + "Compute the Schilling-Henze k-nearest-neighbor coincidence statistic with k=3. For each point find its 3 "
      "nearest other points by exact squared Euclidean distance (measurements are multiples of 0.1), ties broken by smaller "
      "row index. same = number of the n*k directed neighbor pairs whose two points share a species; T = same/(n*k). "
      "Under random labelling with fixed neighbor graph, mu = (n1(n1-1)+n2(n2-1))/(n(n-1)). Also report mutual_pairs = number "
      "of unordered pairs {i,j} that are in each other's neighbor lists, and max_indegree = largest number of lists any point "
      "appears in. Return one row: same (int), T (number), null_mean (number), excess = T - mu (number), "
      "mutual_pairs (int), max_indegree (int).")
def _sh(rows):
    x, y = two_species(rows)
    x = itenths(x)
    n = len(x)
    nb = [[j for _, j in sorted((sqd(x[i], x[j]), j) for j in range(n) if j != i)[:3]] for i in range(n)]
    same = sum(y[i] == y[j] for i in range(n) for j in nb[i])
    mu = 2 * 50 * 49 / (n * (n - 1))
    return [{"same": same, "T": same / (3 * n), "null_mean": mu, "excess": same / (3 * n) - mu,
             "mutual_pairs": sum(i < j and i in nb[j] for i in range(n) for j in nb[i]),
             "max_indegree": max(sum(i in v for v in nb) for i in range(n))}]


@case("mardia_multivariate_skewness", "iris", "Third-order Mahalanobis cross-moment tests multivariate asymmetry.",
      IRIS + "For each species separately compute Mardia's multivariate skewness b1 = (1/n^2) sum_i sum_j g_ij^3 with "
      "g_ij = (x_i-mean)' S^-1 (x_j-mean) and S the covariance with denominator n. statistic = n*b1/6, df = p(p+1)(p+2)/6. "
      "Return one row per species sorted alphabetically: species (string), skewness, statistic (numbers), df (int).")
def _mardia(rows):
    x, y = iris(rows)
    out = []
    for s in sorted(set(y)):
        d = [p for p, t in zip(x, y) if t == s]
        A, mu = scatter(d)
        n = len(d)
        c = [[v - m for v, m in zip(r, mu)] for r in d]
        z, _ = solve([[v / n for v in r] for r in A], [list(t) for t in zip(*c)])
        b = fsum(fsum(c[i][k] * z[k][j] for k in range(4)) ** 3 for i in range(n) for j in range(n)) / n ** 2
        out.append({"species": s, "skewness": b, "statistic": n * b / 6, "df": 20})
    return out


@case("mauchly_sphericity_test", "iris", "Likelihood-ratio test that a covariance matrix is proportional to the identity.",
      IRIS + "For each species separately run Mauchly's sphericity test on the 4 raw features (no contrasts): S = sample "
      "covariance (denominator n-1), W = det(S)/(trace(S)/p)^p, p=4, correction c = 1 - (2p^2+p+2)/(6p(n-1)), "
      "chi_square = -(n-1)*c*ln(W), df = p(p+1)/2 - 1. Return one row per species sorted alphabetically: "
      "species (string), W, chi_square (numbers), df (int).")
def _mauchly(rows):
    x, y = iris(rows)
    out = []
    for s in sorted(set(y)):
        d = [p for p, t in zip(x, y) if t == s]
        n = len(d)
        A = [[v / (n - 1) for v in r] for r in scatter(d)[0]]
        _, det = solve(A, [[1.0]] * 4)
        w = det / (sum(A[i][i] for i in range(4)) / 4) ** 4
        out.append({"species": s, "W": w, "chi_square": -(n - 1) * (1 - 38 / (24 * (n - 1))) * log(w), "df": 9})
    return out


@case("kaiser_meyer_olkin_adequacy", "iris", "Compares simple with anti-image partial correlations to judge factorability.",
      IRIS + "Using all 150 rows pooled, compute the Kaiser-Meyer-Olkin measure. R = Pearson correlation matrix, Q = R^-1, "
      "partial a_ij = -Q_ij/sqrt(Q_ii Q_jj). Per-feature MSA_i = sum_{j!=i} R_ij^2 / (sum_{j!=i} R_ij^2 + sum_{j!=i} a_ij^2); "
      "overall KMO uses the same ratio summed over all off-diagonal pairs. Return 5 rows in order sepal_length, sepal_width, "
      "petal_length, petal_width, overall: variable (string), msa (number).")
def _kmo(rows):
    x, _ = iris(rows)
    A, _ = scatter(x)
    R = [[A[i][j] / sqrt(A[i][i] * A[j][j]) for j in range(4)] for i in range(4)]
    Q, _ = solve(R, [[float(i == j) for j in range(4)] for i in range(4)])
    r2 = [fsum(R[i][j] ** 2 for j in range(4) if j != i) for i in range(4)]
    a2 = [fsum(Q[i][j] ** 2 / (Q[i][i] * Q[j][j]) for j in range(4) if j != i) for i in range(4)]
    names = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
    out = [{"variable": names[i], "msa": r2[i] / (r2[i] + a2[i])} for i in range(4)]
    return out + [{"variable": "overall", "msa": sum(r2) / (sum(r2) + sum(a2))}]


@case("tomek_link_boundary_pairs", "iris", "Mutual opposite-class nearest neighbors identify class-boundary or noisy pairs.",
      IRIS + "Find all Tomek links using all 150 rows. Squared Euclidean distances must be exact (measurements are multiples "
      "of 0.1). The nearest neighbor of a row is the other row with smallest distance, ties broken by smaller index. "
      "A Tomek link is a pair i<j that are each other's nearest neighbor and have different species. Return one row per link "
      "sorted by i then j: i (int, 0-based), j (int), distance (Euclidean, number). If there are none return a single row "
      "with i=-1, j=-1, distance=0.0.")
def _tomek(rows):
    x, y = iris(rows)
    t = itenths(x)
    nb = [min((sqd(t[i], t[j]), j) for j in range(150) if j != i) for i in range(150)]
    out = [{"i": i, "j": j, "distance": sqrt(d) / 10} for i, (d, j) in enumerate(nb) if i < j and nb[j][1] == i and y[i] != y[j]]
    return out or [{"i": -1, "j": -1, "distance": 0.0}]


@case("laplacian_score_feature_ranking", "iris", "Ranks features by how well they preserve the local neighborhood graph (He et al.).",
      IRIS + "Compute the unsupervised Laplacian Score. Neighbor lists: 5 nearest other rows by exact squared Euclidean "
      "distance on raw features (multiples of 0.1), ties by smaller index. W_ij = exp(-||x_i-x_j||^2 / 1.0) if j is in i's "
      "list or i is in j's list, else 0. D = diag(row sums of W), L = D-W. For each feature f: f_c = f - (f'D1/1'D1)1, "
      "score = (f_c' L f_c)/(f_c' D f_c). Return one row per feature sorted by ascending score: feature (string), score (number).")
def _lap(rows):
    x, _ = iris(rows)
    t = itenths(x)
    nb = [{j for _, j in sorted((sqd(t[i], t[j]), j) for j in range(150) if j != i)[:5]} for i in range(150)]
    E = [(i, j, exp(-sqd(t[i], t[j]) / 100)) for i in range(150) for j in range(i + 1, 150) if j in nb[i] or i in nb[j]]
    D = [0.0] * 150
    for i, j, w in E:
        D[i] += w
        D[j] += w
    out = []
    for k, name in enumerate(["sepal_length", "sepal_width", "petal_length", "petal_width"]):
        f = [r[k] for r in x]
        m = fsum(a * d for a, d in zip(f, D)) / fsum(D)
        out.append({"feature": name, "score": fsum(w * (f[i] - f[j]) ** 2 for i, j, w in E) / fsum(d * (a - m) ** 2 for a, d in zip(f, D))})
    return sorted(out, key=lambda r: r["score"])


@case("centered_kernel_target_alignment", "iris", "Measures agreement between a Gaussian Gram matrix and the class-label Gram matrix.",
      IRIS + "Using all 150 rows compute centered kernel-target alignment (Cortes et al.). K_ij = exp(-||x_i-x_j||^2/2) on raw "
      "features; Y_ij = 1 if same species else 0. Center both: Mc = H M H with H = I - 11'/n. alignment = <Kc,Yc>_F / "
      "sqrt(<Kc,Kc>_F <Yc,Yc>_F). Also report the uncentered alignment <K,Y>_F/sqrt(<K,K>_F <Y,Y>_F). Return one row: "
      "centered_alignment, uncentered_alignment (numbers).")
def _kta(rows):
    x, y = iris(rows)
    n = 150
    K = [[exp(-sqd(a, b) / 2) for b in x] for a in x]
    Y = [[float(a == b) for b in y] for a in y]

    def center(M):
        m = [fsum(r) / n for r in M]
        g = fsum(m) / n
        return [M[i][j] - m[i] - m[j] + g for i in range(n) for j in range(n)]

    def al(a, b):
        return fsum(u * v for u, v in zip(a, b)) / sqrt(fsum(u * u for u in a) * fsum(v * v for v in b))
    return [{"centered_alignment": al(center(K), center(Y)),
             "uncentered_alignment": al([v for r in K for v in r], [v for r in Y for v in r])}]


@case("wilks_scatter_ratio_outlier", "iris", "Determinant-ratio statistic for the single most extreme multivariate observation.",
      IRIS + "For each species separately apply Wilks' single-outlier statistic: A = sum of squares and cross-products about "
      "the mean of all n rows; A_(i) the same without row i (mean recomputed); Lambda_i = det(A_(i))/det(A). The suspect is "
      "the row with minimal Lambda (ties: smallest index). Also report D2 = squared Mahalanobis distance of that row from the "
      "full mean using covariance A/(n-1). Return one row per species sorted alphabetically: species (string), "
      "row_index (int, 0-based in the full data), wilks_lambda, d2 (numbers).")
def _wilks(rows):
    x, y = iris(rows)
    out = []
    for s in sorted(set(y)):
        idx = [i for i in range(150) if y[i] == s]
        n = len(idx)
        A, mu = scatter([x[i] for i in idx])
        det = solve(A, [[1.0]] * 4)[1]
        lam, i = min((solve(scatter([x[j] for j in idx if j != i])[0], [[1.0]] * 4)[1] / det, i) for i in idx)
        c = [v - m for v, m in zip(x[i], mu)]
        z = solve(A, [[v] for v in c])[0]
        out.append({"species": s, "row_index": i, "wilks_lambda": lam, "d2": (n - 1) * fsum(c[k] * z[k][0] for k in range(4))})
    return out


def col(rows, k):
    return [float(r[k]) for r in rows]


def ols(X, y):
    p = len(X[0])
    G = [[fsum(r[i] * r[j] for r in X) for j in range(p)] for i in range(p)]
    b = [v[0] for v in solve(G, [[fsum(r[i] * t for r, t in zip(X, y))] for i in range(p)])[0]]
    return b, fsum((t - fsum(a * c for a, c in zip(r, b))) ** 2 for r, t in zip(X, y))


def midranks(v):
    order = sorted(range(len(v)), key=v.__getitem__)
    out = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j < len(v) and v[order[j]] == v[order[i]]:
            j += 1
        for k in order[i:j]:
            out[k] = (i + j + 1) / 2
        i = j
    return out


@case("goldfeld_quandt_variance_split", "autompg", "Split-sample F ratio for variance that changes with a regressor.",
      MPG + "Run the Goldfeld-Quandt test for the model mpg = b0 + b1*weight + b2*hp ordered by weight (stable sort: ties keep "
      "data order). Drop the central 78 observations, leaving the first 157 and last 157. Fit OLS separately; "
      "F = (RSS_high/df)/(RSS_low/df), df = 157-3. Return one row: rss_low, rss_high, F (numbers), df (int).")
def _gq(rows):
    d = sorted(rows, key=lambda r: float(r["weight"]))
    res = [ols([[1, float(r["weight"]), float(r["hp"])] for r in part], col(part, "mpg"))[1] for part in (d[:157], d[-157:])]
    return [{"rss_low": res[0], "rss_high": res[1], "F": res[1] / res[0], "df": 154}]


@case("chow_structural_break_test", "autompg", "F test for equality of all regression coefficients across two regimes.",
      MPG + "Run the Chow test for mpg = b0 + b1*weight between model years yr<=75 and yr>=76. The model has "
      "k=2 coefficients. F = ((RSS_pooled - RSS_1 - RSS_2)/k)/((RSS_1+RSS_2)/(n-2k)). Return one row: n_early, n_late (ints), "
      "slope_early, slope_late, rss_pooled, F (numbers).")
def _chow(rows):
    parts = [rows, [r for r in rows if int(r["yr"]) <= 75], [r for r in rows if int(r["yr"]) >= 76]]
    f = [ols([[1, float(r["weight"])] for r in p], col(p, "mpg")) for p in parts]
    s = f[1][1] + f[2][1]
    return [{"n_early": len(parts[1]), "n_late": len(parts[2]), "slope_early": f[1][0][1], "slope_late": f[2][0][1],
             "rss_pooled": f[0][1], "F": (f[0][1] - s) / 2 / (s / (len(rows) - 4))}]


@case("mallows_cp_exhaustive_subsets", "autompg", "All-subsets selection by Mallows' estimate of scaled prediction error.",
      MPG + "Response mpg; candidate predictors cyl, displ, hp, weight, accel, yr. Fit all 64 OLS subsets (always with an "
      "intercept). Cp = RSS_subset/s2 - n + 2q where q counts coefficients including intercept and s2 = RSS_full/(n-7). "
      "Return the 5 subsets with smallest Cp in ascending order: rank (int from 1), predictors (string: names joined by '+' "
      "in the order listed above, or 'none'), q (int), cp (number).")
def _cp(rows):
    names = ["cyl", "displ", "hp", "weight", "accel", "yr"]
    C = [col(rows, k) for k in names]
    C = [[v - fsum(c) / len(c) for v in c] for c in C]
    y = col(rows, "mpg")
    res = []
    for m in range(64):
        s = [i for i in range(6) if m >> i & 1]
        res.append((ols([[1] + [C[i][t] for i in s] for t in range(len(y))], y)[1], s))
    s2 = res[63][0] / (len(y) - 7)
    cp = sorted((r / s2 - len(y) + 2 * (len(s) + 1), s) for r, s in res)[:5]
    return [{"rank": i + 1, "predictors": "+".join(names[j] for j in s) or "none", "q": len(s) + 1, "cp": v} for i, (v, s) in enumerate(cp)]


@case("cuzick_ordered_rank_trend", "autompg", "Cuzick's score-weighted rank-sum test for trend across ordered groups.",
      MPG + "Apply Cuzick's trend test to mpg across cylinder groups cyl = 4, 6, 8 (drop other cyl values) with scores 1,2,3. "
      "Rank mpg jointly with midranks. T = sum score_i * rank_i, L = sum score_i * 1 over observations, N the retained count, "
      "E = (N+1)L/2, Var = (N+1)/12 * (N*sum score_i^2 - L^2) (no tie correction), z = (T-E)/sqrt(Var). Return one row: "
      "n (int), T, expected, variance, z (numbers).")
def _cuz(rows):
    d = [r for r in rows if r["cyl"] in ("4", "6", "8")]
    s = [{"4": 1, "6": 2, "8": 3}[r["cyl"]] for r in d]
    rk = midranks(col(d, "mpg"))
    N, L = len(d), sum(s)
    T = fsum(a * b for a, b in zip(s, rk))
    E = (N + 1) * L / 2
    V = (N + 1) / 12 * (N * sum(a * a for a in s) - L * L)
    return [{"n": N, "T": T, "expected": E, "variance": V, "z": (T - E) / sqrt(V)}]


@case("van_der_waerden_normal_scores_location", "autompg", "k-sample location test on normal quantiles of ranks.",
      MPG + "Run the van der Waerden test for acceleration (accel) across the three origin groups. Rank all values with "
      "midranks r, score a = Phi^-1(r/(N+1)). s2 = sum a^2/(N-1), T = sum_g n_g * mean_g(a)^2 / s2, df = 2. Return one row per "
      "origin in ascending order: origin (int), n (int), mean_score (number), statistic (the overall T, repeated), df (int).")
def _vdw(rows):
    rk = midranks(col(rows, "accel"))
    N = len(rows)
    a = [NormalDist().inv_cdf(r / (N + 1)) for r in rk]
    G = {g: [v for v, r in zip(a, rows) if int(r["origin"]) == g] for g in (1, 2, 3)}
    T = fsum(fsum(v) ** 2 / len(v) for v in G.values()) / (fsum(v * v for v in a) / (N - 1))
    return [{"origin": g, "n": len(v), "mean_score": fsum(v) / len(v), "statistic": T, "df": 2} for g, v in G.items()]


@case("hoeffding_d_independence", "autompg", "Rank functional that detects any form of bivariate dependence, including non-monotone.",
      MPG + "Compute Hoeffding's D between accel (x) and hp (y). R_i, S_i are midranks of x and y. With phi(a,b)=1 if a<b, 0.5 "
      "if a=b, 0 otherwise, Q_i = 1 + sum_{j!=i} phi(x_j,x_i)*phi(y_j,y_i). D1 = sum (Q-1)(Q-2), D2 = sum (R-1)(R-2)(S-1)(S-2), "
      "D3 = sum (R-2)(S-2)(Q-1). D = 30*((n-2)(n-3)D1 + D2 - 2(n-2)D3)/(n(n-1)(n-2)(n-3)(n-4)). Return one row: n (int), D1, D2, "
      "D3, D (numbers).")
def _hoef(rows):
    x, y = col(rows, "accel"), col(rows, "hp")
    n = len(x)
    R, S = midranks(x), midranks(y)

    def ph(a, b):
        return 1.0 if a < b else 0.5 if a == b else 0.0
    Q = [1 + sum(ph(x[j], x[i]) * ph(y[j], y[i]) for j in range(n) if j != i) for i in range(n)]
    d1 = fsum((q - 1) * (q - 2) for q in Q)
    d2 = fsum((r - 1) * (r - 2) * (s - 1) * (s - 2) for r, s in zip(R, S))
    d3 = fsum((r - 2) * (s - 2) * (q - 1) for r, s, q in zip(R, S, Q))
    D = 30 * ((n - 2) * (n - 3) * d1 + d2 - 2 * (n - 2) * d3) / (n * (n - 1) * (n - 2) * (n - 3) * (n - 4))
    return [{"n": n, "D1": d1, "D2": d2, "D3": d3, "D": D}]


@case("chatterjee_rank_correlation", "autompg", "Asymmetric rank coefficient measuring how well y is a function of x.",
      MPG + "Compute Chatterjee's xi in both directions between weight and mpg. For xi(x->y): sort rows by x ascending, ties kept "
      "in data order; r_i = number of observations with y <= y_(i), l_i = number with y >= y_(i); "
      "xi = 1 - n*sum_{i<n}|r_{i+1}-r_i| / (2*sum_i l_i(n-l_i)). Return two rows in order direction 'weight_to_mpg', "
      "'mpg_to_weight': direction (string), xi (number).")
def _xi(rows):
    out = []
    for a, b in (("weight", "mpg"), ("mpg", "weight")):
        x, y = col(rows, a), col(rows, b)
        n = len(x)
        z = [y[i] for i in sorted(range(n), key=x.__getitem__)]
        r = [sum(v <= t for v in y) for t in z]
        l = [sum(v >= t for v in y) for t in z]
        out.append({"direction": a + "_to_" + b, "xi": 1 - n * sum(abs(r[i + 1] - r[i]) for i in range(n - 1)) / (2 * sum(v * (n - v) for v in l))})
    return out


def graph(rows):
    g = {}
    for r in rows:
        a, b = r["origin"], r["destination"]
        if a != b:
            g.setdefault(a, set()).add(b)
            g.setdefault(b, set()).add(a)
    return g


def bfs(g, s, allowed=None):
    d = {s: 0}
    q = [s]
    for u in q:
        for v in g[u]:
            if v not in d and (allowed is None or v in allowed):
                d[v] = d[u] + 1
                q.append(v)
    return d


@case("katz_attenuated_walk_centrality", "airports", "Counts all walks with geometric attenuation by length.",
      NET + "Compute Katz centrality x solving x = alpha*A*x + 1 (vector of ones) with alpha = 0.01 (exact solution; it is below "
      "1/lambda_max). Do not normalize. Return the 10 airports with largest x, descending (ties by code ascending): "
      "airport (string), katz (number).")
def _katz(rows):
    g = graph(rows)
    x = dict.fromkeys(g, 1.0)
    for _ in range(500):
        new = {u: 1 + 0.01 * fsum(x[v] for v in g[u]) for u in g}
        done = max(abs(new[u] - x[u]) for u in g) < 1e-13
        x = new
        if done:
            break
    return [{"airport": u, "katz": x[u]} for u in sorted(g, key=lambda u: (-x[u], u))[:10]]


@case("latora_marchiori_network_efficiency", "airports", "Harmonic path-length efficiency globally and for each node's neighborhood fault tolerance.",
      NET + "Compute Latora-Marchiori efficiency. E(H) of a graph H with m nodes = sum over ordered pairs i!=j of 1/d_ij / (m(m-1)), "
      "with 1/d=0 if unreachable and E=0 if m<2. global = E(G). local = mean over all nodes i of E(G_i), where G_i is the subgraph "
      "induced on the neighbors of i (excluding i; distances measured within G_i). Return one row: nodes (int), edges (int), "
      "global_efficiency, local_efficiency (numbers).")
def _eff(rows):
    g = graph(rows)

    def E(nodes):
        m = len(nodes)
        if m < 2:
            return 0.0
        return fsum(1 / d for s in nodes for d in bfs(g, s, nodes).values() if d) / (m * (m - 1))
    return [{"nodes": len(g), "edges": sum(map(len, g.values())) // 2, "global_efficiency": E(set(g)),
             "local_efficiency": fsum(E(g[u]) for u in sorted(g)) / len(g)}]


@case("onion_decomposition_layers", "airports", "Refines k-core shells into peeling layers describing internal network organization.",
      NET + "Perform the onion decomposition (Hebert-Dufresne et al.): start with core=1 and layer=0. While nodes remain: let m be "
      "the minimum current degree; core = max(core, m); layer += 1; simultaneously remove all remaining nodes with current "
      "degree <= core, assigning them that layer and coreness, then update degrees. Return one row: max_coreness (int), "
      "layers (int), nodes_in_layer_1 (int), nodes_in_last_layer (int), mean_layer (number).")
def _onion(rows):
    g = graph(rows)
    deg = {u: len(v) for u, v in g.items()}
    core, layer, lay = 1, 0, {}
    while deg:
        core = max(core, min(deg.values()))
        layer += 1
        rem = [u for u in deg if deg[u] <= core]
        for u in rem:
            lay[u] = layer
            del deg[u]
        for u in rem:
            for v in g[u]:
                if v in deg:
                    deg[v] -= 1
    v = list(lay.values())
    return [{"max_coreness": core, "layers": layer, "nodes_in_layer_1": v.count(1), "nodes_in_last_layer": v.count(layer), "mean_layer": sum(v) / len(v)}]


def carrier_lcc(rows, c):
    g = graph([r for r in rows if r["carrier"] == c])
    comps, seen = [], set()
    for u in sorted(g):
        if u not in seen:
            k = set(bfs(g, u))
            seen |= k
            comps.append(k)
    k = max(comps, key=len)
    return {u: g[u] for u in k}


@case("estrada_subgraph_centrality", "airports", "Weights closed walks by inverse factorial length via the diagonal of the matrix exponential.",
      "Use only rows with carrier AS. Build the undirected simple unweighted graph of airports (adjacent if a row links them in "
      "either direction) and keep the largest connected component. Compute Estrada-Rodriguez-Velazquez subgraph centrality "
      "SC(i) = [exp(A)]_ii and the Estrada index EE = sum_i SC(i). Return the 8 airports with largest SC, descending (ties by "
      "code ascending): airport (string), subgraph_centrality (number), estrada_index (the overall EE, repeated).")
def _estrada(rows):
    g = carrier_lcc(rows, "AS")
    sc = {}
    for s in g:
        v = {s: 1.0}
        tot, k = 1.0, 0
        while k < 300:
            k += 1
            new = {}
            for u, val in v.items():
                for w in g[u]:
                    new[w] = new.get(w, 0.0) + val / k
            v = new
            tot += v.get(s, 0.0)
            if k > 20 and max(v.values()) < 1e-17 * tot:
                break
        sc[s] = tot
    ee = fsum(sc.values())
    return [{"airport": u, "subgraph_centrality": sc[u], "estrada_index": ee} for u in sorted(g, key=lambda u: (-sc[u], u))[:8]]


@case("kemeny_constant_random_walk", "airports", "Start-independent mean first-passage time characterizing random-walk mixing.",
      "Use only rows with carrier DL. Build the undirected simple unweighted graph of airports (adjacent if a row links them in "
      "either direction) and keep the largest connected component. For the simple random walk P_ij = A_ij/deg_i with stationary "
      "pi_i = deg_i/sum deg, compute Kemeny's constant K = sum_{j != i} pi_j m_ij (mean first-passage times m_ij; independent of "
      "i; excludes the return term). Return one row: nodes (int), edges (int), kemeny_constant (number).")
def _kem(rows):
    g = carrier_lcc(rows, "DL")
    u = sorted(g)
    tot = sum(len(g[a]) for a in u)
    M = [[(a == b) - (1 / len(g[a]) if b in g[a] else 0) + len(g[b]) / tot for b in u] for a in u]
    Z = solve(M, [[float(a == b) for b in u] for a in u])[0]
    return [{"nodes": len(u), "edges": tot // 2, "kemeny_constant": fsum(Z[i][i] for i in range(len(u))) - 1}]


@case("multiplex_participation_coefficient", "airports", "Measures how evenly each node's links spread across network layers (carriers).",
      "Treat each carrier as a layer of a multiplex network: within a layer, airports are adjacent (undirected, simple) if that "
      "carrier has a row linking them in either direction. M = number of carriers in the data. k_a(i) = degree of i in layer a, "
      "o_i = sum_a k_a(i). Participation P_i = M/(M-1) * (1 - sum_a (k_a(i)/o_i)^2). Classify P<1/3 focused, 1/3<=P<=2/3 mixed, "
      "P>2/3 multiplex. Return 3 rows in order focused, mixed, multiplex: class (string), airports (int), "
      "mean_participation (0.0 if empty), mean_overlapping_degree (0.0 if empty) (numbers).")
def _part(rows):
    cs = sorted({r["carrier"] for r in rows})
    layers = [graph([r for r in rows if r["carrier"] == c]) for c in cs]
    M = len(cs)
    G = {"focused": [], "mixed": [], "multiplex": []}
    for u in sorted(set().union(*layers)):
        k = [len(layer.get(u, ())) for layer in layers]
        o = sum(k)
        q = sum(v * v for v in k)
        P = M / (M - 1) * (1 - q / o ** 2)
        num, den = M * (o * o - q), (M - 1) * o * o
        G["focused" if 3 * num < den else "mixed" if 3 * num <= 2 * den else "multiplex"].append((P, o))
    return [{"class": n, "airports": len(v), "mean_participation": fsum(a for a, _ in v) / len(v) if v else 0.0,
             "mean_overlapping_degree": sum(b for _, b in v) / len(v) if v else 0.0} for n, v in G.items()]


def lf(rows):
    return [int(r["civilian_labor_force"]) for r in rows]


@case("spiegelhalter_funnel_overdispersion_limits", "unemployment", "Funnel-plot z-scores with winsorised multiplicative overdispersion for institutional comparison.",
      "Each row is a county. Using all counties, target p0 = sum(unemployed)/sum(civilian_labor_force). n_i = civilian_labor_force, "
      "z_i = (unemployed_i/n_i - p0)/sqrt(p0(1-p0)/n_i). Winsorise z at 10% per tail: with g = floor(0.1*N), set the g smallest to "
      "the (g+1)-th smallest and the g largest to the (g+1)-th largest. phi = mean of squared winsorised z. Flag counties with "
      "|z_i| > 1.959963984540054*sqrt(phi) (adjusted) and |z_i| > 1.959963984540054 (naive). Return one row: p0, phi (numbers), "
      "naive_flags, adjusted_high, adjusted_low (ints).")
def _funnel(rows):
    n = lf(rows)
    e = [int(r["unemployed"]) for r in rows]
    p = sum(e) / sum(n)
    z = [(a / b - p) / sqrt(p * (1 - p) / b) for a, b in zip(e, n)]
    s = sorted(z)
    g = len(z) // 10
    w = [min(max(v, s[g]), s[-g - 1]) for v in z]
    phi = fsum(v * v for v in w) / len(w)
    c = 1.959963984540054
    return [{"p0": p, "phi": phi, "naive_flags": sum(abs(v) > c for v in z),
             "adjusted_high": sum(v > c * sqrt(phi) for v in z), "adjusted_low": sum(v < -c * sqrt(phi) for v in z)}]


@case("atkinson_welfare_inequality", "unemployment", "Welfare-based inequality index with an explicit inequality-aversion parameter.",
      CNT + "Compute the Atkinson index of county labor-force size for inequality aversion epsilon = 0.5, 1 and 2: "
      "A = 1 - ede/mean, where ede = (mean of x^(1-eps))^(1/(1-eps)) for eps != 1 and the geometric mean for eps = 1. Return 3 rows "
      "in increasing epsilon: epsilon, equally_distributed_equivalent, atkinson (numbers).")
def _atk(rows):
    x = lf(rows)
    n = len(x)
    m = sum(x) / n
    ede = [(fsum(sqrt(v) for v in x) / n) ** 2, exp(fsum(log(v) for v in x) / n), n / fsum(1 / v for v in x)]
    return [{"epsilon": e, "equally_distributed_equivalent": d, "atkinson": 1 - d / m} for e, d in zip((0.5, 1.0, 2.0), ede)]


@case("dalenius_hodges_cum_root_f_strata", "unemployment", "Classical near-optimal stratum boundaries from the cumulative square root of frequency.",
      "Each row is a county. Stratify unemployment_rate (percent) into 4 strata by the Dalenius-Hodges cumulative-sqrt(f) rule. "
      "Work with the rate in integer tenths t = round(10*rate). Use bins of width 5 tenths: bin index b = t // 5, for all b from "
      "the minimum to maximum observed (empty bins have f=0). c_b = cumulative sum of sqrt(f_b); total T. For h=1,2,3 choose the "
      "bin whose c_b is closest to h*T/4 (ties: lower bin); the boundary is that bin's upper edge (5*(b+1))/10 in percent. Strata "
      "are t < first edge, then [edge, next edge), last t >= third edge. Return 4 rows by stratum 1..4: stratum (int), "
      "upper_boundary (number; for stratum 4 the maximum observed rate), counties (int), mean_rate (number).")
def _dh(rows):
    t = [round(10 * float(r["unemployment_rate"])) for r in rows]
    bins = list(range(min(t) // 5, max(t) // 5 + 1))
    f = dict.fromkeys(bins, 0)
    for v in t:
        f[v // 5] += 1
    c, s = {}, 0.0
    for b in bins:
        s += sqrt(f[b])
        c[b] = s
    edges = [5 * (min(bins, key=lambda b: (abs(c[b] - h * s / 4), b)) + 1) for h in (1, 2, 3)]
    out, lo = [], 0
    for h, hi in enumerate(edges + [10 ** 9]):
        v = [a for a in t if lo <= a < hi]
        out.append({"stratum": h + 1, "upper_boundary": (hi if h < 3 else max(t)) / 10, "counties": len(v), "mean_rate": sum(v) / len(v) / 10})
        lo = hi
    return out


@case("huntington_hill_equal_proportions", "unemployment", "Divisor apportionment with geometric-mean rounding (equal proportions).",
      "Aggregate civilian_labor_force by the state column (all states and territories in the data). Apportion 435 seats by the "
      "Huntington-Hill method: give every state 1 seat, then repeatedly award the next seat to the state with largest "
      "L/sqrt(s(s+1)), s its current seats (ties: smaller state code). Return the 8 states with most seats, ordered by seats "
      "descending then state code: state (string, two-digit code), labor_force (int), seats (int), "
      "last_priority (L/sqrt((s-1)s) for its final seat, number).")
def _hh(rows):
    L = {}
    for r in rows:
        L[r["state"]] = L.get(r["state"], 0) + int(r["civilian_labor_force"])
    s = dict.fromkeys(L, 1)
    for _ in range(435 - len(L)):
        k = max(sorted(L), key=lambda a: L[a] / sqrt(s[a] * (s[a] + 1)))
        s[k] += 1
    return [{"state": k, "labor_force": L[k], "seats": s[k], "last_priority": L[k] / sqrt((s[k] - 1) * s[k])}
            for k in sorted(L, key=lambda a: (-s[a], a))[:8]]


@case("fisher_jenks_optimal_breaks", "unemployment", "Globally optimal one-dimensional partition by dynamic programming.",
      "Each row is a county. Consider only counties whose state code is 48. Sort unemployment_rate ascending and split into 4 "
      "contiguous classes of the sorted sequence minimizing the total within-class sum of squared deviations from class means "
      "(Fisher-Jenks exact dynamic programming), with equal values constrained to the same class. Return 4 rows in class order: "
      "class_id (int 1..4), lower, upper (min and max rate, numbers), counties (int), gvf (overall goodness of variance fit "
      "1 - SSW/SST, repeated, number).")
def _fj(rows):
    v = sorted(round(10 * float(r["unemployment_rate"])) for r in rows if r["state"] == "48")
    u = sorted(set(v))
    w = [v.count(a) for a in u]
    P = [(0, 0, 0)]
    for a, c in zip(u, w):
        n, s, q = P[-1]
        P.append((n + c, s + a * c, q + a * a * c))

    def cost(i, j):
        n, s, q = (b - a for a, b in zip(P[i], P[j]))
        return q - s * s / n
    m = len(u)
    D = [{0: (0.0, [])}]
    for k in range(1, 5):
        D.append({j: min((D[-1][i][0] + cost(i, j), D[-1][i][1] + [i]) for i in D[-1] if i < j) for j in range(k, m + 1)})
    ssw, st = D[4][m]
    cuts = st + [m]
    gvf = 1 - ssw / cost(0, m)
    return [{"class_id": k + 1, "lower": u[cuts[k]] / 10, "upper": u[cuts[k + 1] - 1] / 10, "counties": sum(w[cuts[k]:cuts[k + 1]]), "gvf": gvf} for k in range(4)]


@case("gabaix_ibragimov_rank_size_tail", "unemployment", "Bias-corrected log rank-size regression for a Pareto tail exponent.",
      CNT + "Take the 200 largest county labor forces, sorted descending, with rank i = 1..200 (ties get consecutive ranks). Fit OLS "
      "ln(i - 1/2) = a - zeta*ln(size_i). Report zeta (positive), its Gabaix-Ibragimov standard error zeta*sqrt(2/200), intercept a, "
      "and R^2. Return one row: zeta, standard_error, intercept, r_squared (numbers).")
def _gi(rows):
    s = sorted(lf(rows), reverse=True)[:200]
    x = [log(v) for v in s]
    y = [log(i + 0.5) for i in range(200)]
    mx, my = fsum(x) / 200, fsum(y) / 200
    sxx = fsum((a - mx) ** 2 for a in x)
    b = fsum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    return [{"zeta": -b, "standard_error": -b * 0.1, "intercept": my - b * mx, "r_squared": b * b * sxx / fsum((c - my) ** 2 for c in y)}]


def ticker(rows, t):
    return sorted((r for r in rows if r["ticker"] == t), key=lambda r: r["date"])


@case("yang_zhang_drift_independent_volatility", "stocks", "Combines overnight, open-close and Rogers-Satchell variance, robust to drift and opening jumps.",
      "For ticker MSFT, sorted by date, use raw open, high, low, close (not adjusted). For days t=2..T: o=ln(O_t/C_{t-1}), "
      "u=ln(H_t/O_t), d=ln(L_t/O_t), c=ln(C_t/O_t), n = T-1. var_o, var_c = sample variances (denominator n-1) of o and c; "
      "var_rs = mean of u(u-c)+d(d-c). k = 0.34/(1.34+(n+1)/(n-1)). yz = var_o + k*var_c + (1-k)*var_rs. Return one row: n (int), "
      "overnight_variance, open_close_variance, rogers_satchell_variance, yang_zhang_variance, annualized_volatility=sqrt(252*yz) (all numbers).")
def _yz(rows):
    d = ticker(rows, "MSFT")
    o, c, rs = [], [], []
    for p, r in zip(d, d[1:]):
        O = float(r["open"])
        u, low, cl = (log(float(r[k]) / O) for k in ("high", "low", "close"))
        o.append(log(O / float(p["close"])))
        c.append(cl)
        rs.append(u * (u - cl) + low * (low - cl))
    n = len(o)

    def var(v):
        m = fsum(v) / n
        return fsum((a - m) ** 2 for a in v) / (n - 1)
    k = 0.34 / (1.34 + (n + 1) / (n - 1))
    vrs = fsum(rs) / n
    yz = var(o) + k * var(c) + (1 - k) * vrs
    return [{"n": n, "overnight_variance": var(o), "open_close_variance": var(c), "rogers_satchell_variance": vrs,
             "yang_zhang_variance": yz, "annualized_volatility": sqrt(252 * yz)}]


def logret(rows, t):
    p = [float(r["adjusted_close"]) for r in ticker(rows, t)]
    return [log(b / a) for a, b in zip(p, p[1:])]


@case("lo_modified_rescaled_range", "stocks", "Long-memory statistic whose scale absorbs short-range autocorrelation (Lo 1991).",
      "For ticker IBM sorted by date, take x = absolute value of daily log returns of adjusted_close (n values). Compute Lo's "
      "modified rescaled range with q=20 lags: R = max_k S_k - min_k S_k, S_k = sum_{t<=k}(x_t - mean), k=1..n. "
      "gamma_j = (1/n) sum_{t>j} (x_t-mean)(x_{t-j}-mean). sigma2(q) = gamma_0 + 2 sum_{j=1}^q (1 - j/(q+1)) gamma_j. "
      "V(q) = R/(sqrt(sigma2(q))*sqrt(n)); classical V0 uses gamma_0 only. Return one row: n (int), range, classical_v, modified_v (numbers).")
def _lo(rows):
    x = [abs(v) for v in logret(rows, "IBM")]
    n = len(x)
    m = fsum(x) / n
    e = [v - m for v in x]
    s, hi, lo = 0.0, None, None
    for v in e:
        s += v
        hi = s if hi is None else max(hi, s)
        lo = s if lo is None else min(lo, s)
    g = [fsum(e[t] * e[t - j] for t in range(j, n)) / n for j in range(21)]
    s2 = g[0] + 2 * fsum((1 - j / 21) * g[j] for j in range(1, 21))
    R = hi - lo
    return [{"n": n, "range": R, "classical_v": R / sqrt(g[0] * n), "modified_v": R / sqrt(s2 * n)}]


@case("roll_effective_spread_autocovariance", "stocks", "Infers the bid-ask spread from negative serial covariance of price changes.",
      "For each ticker AAPL, IBM, MSFT sorted by date, compute daily log returns r of adjusted_close and Roll's implied spread by "
      "calendar year of the later date: within each year form pairs of consecutive returns (r_t, r_{t-1}) both dated in that year, "
      "cov = sum (a-mean_a)(b-mean_b)/(m-1) with means taken over the m pairs' respective members. spread = 2*sqrt(-cov) if cov<0 "
      "else 0. Return one row per ticker in alphabetical order: ticker (string), years (int), negative_cov_years (int), "
      "mean_spread (mean over all years, zeros included, number).")
def _roll(rows):
    out = []
    for t in ("AAPL", "IBM", "MSFT"):
        d = ticker(rows, t)
        r = logret(rows, t)
        yr = [a["date"][:4] for a in d[1:]]
        sp = []
        for y in sorted(set(yr)):
            pairs = [(r[i], r[i - 1]) for i in range(1, len(r)) if yr[i] == y and yr[i - 1] == y]
            m = len(pairs)
            if m < 2:
                continue
            a = fsum(p[0] for p in pairs) / m
            b = fsum(p[1] for p in pairs) / m
            c = fsum((p - a) * (q - b) for p, q in pairs) / (m - 1)
            sp.append(2 * sqrt(-c) if c < 0 else 0.0)
        out.append({"ticker": t, "years": len(sp), "negative_cov_years": sum(v > 0 for v in sp), "mean_spread": fsum(sp) / len(sp)})
    return out


def wgraph(rows):
    g = {}
    for r in rows:
        a, b, w = r["source"], r["target"], float(r["weight"])
        g.setdefault(a, {})[b] = w
        g.setdefault(b, {})[a] = w
    return g


@case("serrano_disparity_filter_backbone", "les_mis", "Extracts statistically significant weighted edges against a uniform strength-splitting null.",
      "Treat rows as undirected weighted edges (each pair appears once). Apply the Serrano-Boguna-Vespignani disparity filter: for "
      "node i with degree k>1 and strength s, the edge to j has alpha_ij = (1 - w/s)^(k-1); for k=1 alpha_ij=1. Keep an edge if "
      "min(alpha_ij, alpha_ji) < 0.05. Return one row: backbone_edges (int), backbone_nodes (nodes with a kept edge, int), "
      "weight_fraction (kept weight / total weight, number), largest_component_nodes (int).")
def _disp(rows):
    g = wgraph(rows)

    def al(i, j):
        k = len(g[i])
        return (1 - g[i][j] / sum(g[i].values())) ** (k - 1) if k > 1 else 1.0
    kept = [r for r in rows if min(al(r["source"], r["target"]), al(r["target"], r["source"])) < 0.05]
    h = graph([{"origin": r["source"], "destination": r["target"]} for r in kept])
    return [{"backbone_edges": len(kept), "backbone_nodes": len(h), "weight_fraction": sum(float(r["weight"]) for r in kept) / sum(float(r["weight"]) for r in rows),
             "largest_component_nodes": max(len(bfs(h, u)) for u in h)}]


@case("barrat_weighted_clustering", "les_mis", "Strength-aware local clustering that detects whether triangles carry the heavy edges.",
      "Treat rows as undirected weighted edges. For node i with degree k>=2 and strength s, Barrat's coefficient is "
      "Cw_i = 1/(s(k-1)) * sum over ordered neighbor pairs (j,h) that are adjacent of (w_ij+w_ih)/2; C_i is the ordinary local "
      "clustering. Nodes with k<2 are excluded. Return the 8 nodes with largest degree (ties by name ascending), in that order, then "
      "one final row with node 'MEAN' holding averages over all nodes with k>=2: node (string), degree (number), "
      "weighted_clustering, clustering (numbers).")
def _barrat(rows):
    g = wgraph(rows)
    v = {}
    for i, nb in g.items():
        k = len(nb)
        if k < 2:
            continue
        pr = [(j, h) for j in nb for h in nb if j != h and h in g[j]]
        v[i] = (k, fsum((nb[j] + nb[h]) / 2 for j, h in pr) / (sum(nb.values()) * (k - 1)), len(pr) / (k * (k - 1)))
    out = [{"node": i, "degree": float(v[i][0]), "weighted_clustering": v[i][1], "clustering": v[i][2]}
           for i in sorted(v, key=lambda i: (-v[i][0], i))[:8]]
    m = [fsum(a[t] for a in v.values()) / len(v) for t in range(3)]
    return out + [{"node": "MEAN", "degree": m[0], "weighted_clustering": m[1], "clustering": m[2]}]


@case("tidal_diurnal_harmonic_analysis", "sst", "Least-squares fit of fixed astronomical constituents to an irregularly sampled record.",
      "Use all rows; t = hours elapsed since the first timestamp (computed from the time column). By ordinary least squares fit "
      "temperature_c = a0 + a1*cos(2*pi*t/8766) + a2*sin(2*pi*t/8766) (annual cycle) + sum over constituents [p*cos(2*pi*t/T) + q*sin(2*pi*t/T)], with periods T (hours) "
      "M2 = 12.4206012, S2 = 12.0, K1 = 23.93447213, solved jointly. For each constituent amplitude = sqrt(p^2+q^2), phase_deg = "
      "atan2(q,p) in degrees mapped to [0,360). Return 3 rows in order M2, S2, K1: constituent (string), amplitude, phase_deg, "
      "residual_rss (of the joint fit, repeated) (numbers).")
def _tide(rows):
    from math import atan2, degrees
    t0 = datetime.fromisoformat(rows[0]["time"][:19])
    t = [(datetime.fromisoformat(r["time"][:19]) - t0).total_seconds() / 3600 for r in rows]
    per = [12.4206012, 12.0, 23.93447213]
    X = [[1.0, cos(2 * pi * h / 8766), sin(2 * pi * h / 8766)] + [f(2 * pi * h / T) for T in per for f in (cos, sin)] for h in t]
    b, rss = ols(X, col(rows, "temperature_c"))
    return [{"constituent": n, "amplitude": sqrt(b[3 + 2 * i] ** 2 + b[4 + 2 * i] ** 2),
             "phase_deg": degrees(atan2(b[4 + 2 * i], b[3 + 2 * i])) % 360, "residual_rss": rss} for i, n in enumerate(["M2", "S2", "K1"])]
