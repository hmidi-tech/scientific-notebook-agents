"""Final pack: distinct statistical, economic, financial and network methods."""
from math import erf, exp, fsum, log, pi, sqrt

CASES = {}


def _case(name, data, question, why):
    CASES[name] = {"data": data, "question": question, "why": why}


_case("mood_median_test_body_mass", "penguins",
      "Run Mood's median test of body_mass_g across the three species. Drop rows with body_mass_g equal to NA. "
      "Compute the grand median of all retained values (average of the two middle values if the count is even). "
      "Classify each observation as above (strictly greater than the grand median) or not above (less than or equal). "
      "Form the 2 x 3 table and compute the Pearson chi-square statistic without continuity correction. "
      "Return one row per species in ascending alphabetical order with "
      "keys species (string), grand_median (number), above (integer), not_above (integer), chi_square (number, same on "
      "every row).",
      "Rank-free k-sample location test based on exceedance counts of the pooled median.")

_case("williams_dependent_correlation_test", "penguins",
      "Among Gentoo penguins with non-NA flipper_length_mm, bill_length_mm and body_mass_g, use the Williams (Steiger 1980) "
      "t test to compare two dependent Pearson correlations sharing body mass: r12 = cor(body_mass_g, flipper_length_mm), "
      "r13 = cor(body_mass_g, bill_length_mm), r23 = cor(flipper_length_mm, bill_length_mm). With n rows, "
      "detR = 1 - r12^2 - r13^2 - r23^2 + 2 r12 r13 r23, rbar = (r12+r13)/2, "
      "t = (r12-r13) * sqrt((n-1)(1+r23) / (2 detR (n-1)/(n-3) + rbar^2 (1-r23)^3)), degrees of freedom n-3. "
      "Return one row with keys n (integer), r12, r13, r23, t_statistic (numbers), df (integer).",
      "Tests equality of two overlapping correlations while accounting for their dependence.")

_case("vasicek_spacing_entropy_normality", "penguins",
      "Apply Vasicek's sample-entropy normality statistic to bill_depth_mm of Chinstrap penguins (drop NA). Sort the n values "
      "ascending as x(1..n). For window m = 4, H = (1/n) * sum_{i=1..n} ln( (n/(2m)) * (x(min(i+m,n)) - x(max(i-m,1))) ), "
      "natural log. Let s be the standard deviation with divisor n and K = exp(H)/s. Also report the value for a normal "
      "law, sqrt(2*pi*e), and the ratio K divided by that value. Return one row with keys n (integer), entropy, "
      "k_statistic, normal_limit, ratio (numbers).",
      "Normality assessment through the maximum-entropy property of the Gaussian using order-statistic spacings.")

_case("epps_pulley_characteristic_normality", "penguins",
      "Compute the Epps-Pulley characteristic-function normality statistic for body_mass_g of female Adelie penguins "
      "(sex equals female; drop NA mass). With n values x_j, mean xbar and central second moment m2 (divisor n): "
      "T = 1 + n/sqrt(3) + (2/n) * sum_{j<k} exp(-(x_j-x_k)^2/(2 m2)) - sqrt(2) * sum_j exp(-(x_j-xbar)^2/(4 m2)). "
      "Return one row with keys n (integer), second_moment (number), t_statistic (number).",
      "Weighted distance between empirical and Gaussian characteristic functions.")

_case("kuiper_two_sample_circular_statistic", "penguins",
      "Compute the two-sample Kuiper statistic comparing flipper_length_mm of male versus female Adelie penguins (drop NA "
      "sex or flipper length). F is the male empirical CDF (proportion <= x), G the female one. Evaluate at every distinct "
      "pooled value. D_plus = max(0, max(F-G)), D_minus = max(0, max(G-F)), V = D_plus + D_minus. With Ne = n m/(n+m) and "
      "lambda = (sqrt(Ne) + 0.155 + 0.24/sqrt(Ne)) * V, also report lambda. Return one row with keys n_male, n_female "
      "(integers), d_plus, d_minus, v_statistic, lambda_statistic (numbers).",
      "Uses the sum of both one-sided CDF deviations, sensitive to spread as well as location.")

_case("johnson_neyman_significance_region", "penguins",
      "Use the Johnson-Neyman technique for body_mass_g regressed on flipper_length_mm in Adelie (group 0) and Gentoo "
      "(group 1), dropping NA. Fit the OLS model y = b0 + b1 g + b2 x + b3 g x with pooled residual variance "
      "(divisor n-4). The group difference at x is b1 + b3 x with variance V11 + 2 x V13 + x^2 V33, where V is the OLS "
      "coefficient covariance matrix. Using the fixed critical value 1.96, solve (b1 + b3 x)^2 = 1.96^2 * "
      "Var(b1 + b3 x) for its two real roots. Return one row with keys b1, b3, lower_boundary, upper_boundary (numbers, "
      "roots in ascending order), quadratic_leading_coefficient (number: b3^2 - 1.96^2 V33).",
      "Finds the covariate region where a heterogeneous-slope group effect is significant.")

_case("krishnamoorthy_yu_multivariate_behrens_fisher", "penguins",
      "Test equality of the mean vectors of (bill_length_mm, bill_depth_mm, flipper_length_mm) between male and female "
      "Chinstrap penguins without assuming equal covariances, using the Krishnamoorthy-Yu modified Nel-Van der Merwe "
      "test (drop NA). Let Ai = Si/ni (Si has divisor ni-1), A = A1+A2, d = mean_male - mean_female, T2 = d' A^-1 d, p = 3, "
      "nu = (p + p^2) / sum_i [ ( tr((Ai A^-1)^2) + (tr(Ai A^-1))^2 ) / (ni - 1) ], F = (nu-p+1) T2/(nu p). "
      "Return one row with keys t_squared, nu, f_statistic, df2 (numbers; df2 = nu-p+1), df1 (integer).",
      "Heteroscedastic multivariate two-sample test with estimated Wishart degrees of freedom.")

_case("neyman_smooth_goodness_of_fit", "penguins",
      "Apply Neyman's smooth test of order 4 to bill_length_mm of Gentoo penguins (drop NA) against a fitted normal. "
      "Let u_i = Phi((x_i - mean)/s), s with divisor n-1, Phi the standard normal CDF computed with erf. With y = 2u-1, "
      "the orthonormal shifted Legendre functions are h1 = sqrt(3) y, h2 = sqrt(5)(3y^2-1)/2, h3 = sqrt(7)(5y^3-3y)/2, "
      "h4 = 3(35y^4-30y^2+3)/8. For j=1..4 the component is V_j = sum_i h_j(u_i)/sqrt(n). Return four rows ordered by j "
      "with keys order (integer), component (number V_j), cumulative_statistic (number: sum of V_k^2 for k<=j). Do not "
      "adjust for parameter estimation.",
      "Decomposes departure from a distribution into smooth orthogonal alternatives.")

_case("huntington_hill_unemployed_apportionment", "unemployment",
      "Apportion 435 seats among all state codes in the data (column state) in proportion to the state total of "
      "unemployed, using the Huntington-Hill method: give every state 1 seat, then repeatedly award the next seat to the "
      "state with the largest priority P/sqrt(a(a+1)), where P is its total and a its current seats (ties: smaller state "
      "code as a string). Return the 10 states with most seats (ties by state code ascending) with keys state (string), "
      "unemployed_total (integer), seats (integer), next_priority (number: P/sqrt(a(a+1)) at the final a).",
      "Divisor apportionment with geometric-mean rounding.")

_case("esteban_ray_polarization_index", "unemployment",
      "Compute the Esteban-Ray polarization of county unemployment across states. Each state is a group with population "
      "share p_i = state civilian_labor_force sum / national sum and location y_i = 100 * state unemployed sum / state "
      "civilian_labor_force sum. Let mu = sum p_i y_i. For alpha in {0, 1, 1.6}: "
      "ER = sum_i sum_j p_i^(1+alpha) p_j |y_i - y_j| / mu (no further normalization). Return three rows in increasing "
      "alpha with keys alpha (number), polarization (number), mean_rate (number mu).",
      "Polarization measure combining group identification and between-group alienation.")

_case("kitagawa_rate_difference_decomposition", "unemployment",
      "Decompose the difference in aggregate unemployment rate between state code 48 and state code 06 (48 minus 06) with "
      "Kitagawa's method. Strata are county civilian_labor_force classes: small (< 25000), medium (25000 to 99999), large "
      "(>= 100000). Within state and stratum, share c = stratum labor force / state labor force and rate r = unemployed / "
      "labor force (a proportion). Composition effect per stratum = (c48 - c06)(r48 + r06)/2; rate effect = "
      "(r48 - r06)(c48 + c06)/2. Every stratum is non-empty in both states. Return three rows in order small, medium, "
      "large with keys stratum (string), composition_effect, rate_effect, total_difference (numbers; the last is the "
      "aggregate rate difference, same on every row).",
      "Exact additive split of a crude-rate gap into population structure and stratum-rate parts.")

_case("zenga_point_inequality_index", "unemployment",
      "Compute Zenga's (2007) inequality index of the county variable unemployed. Sort the n values ascending (all rows). "
      "For i = 1..n-1 let L_i be the mean of the i smallest values and U_i the mean of the remaining n-i values, and "
      "I_i = 1 - L_i/U_i; set I_n = 1 - (overall mean)/x_(n). The index is the mean of I_1..I_n. Return one row with keys "
      "n (integer), zenga_index, i_at_first_quartile (I at i = floor(n/4)), i_at_median (I at i = floor(n/2)), "
      "i_at_third_quartile (I at i = floor(3n/4)) (numbers).",
      "Inequality from ratios of lower and upper conditional means at every quantile.")

_case("rao_additional_information_test", "iris",
      "Using only versicolor (group 1) and virginica (group 2), apply Rao's test of whether petal_length and petal_width "
      "add discriminating information beyond sepal_length and sepal_width. D2_p and D2_q are squared Mahalanobis distances "
      "between group means using all p=4 variables and the q=2 sepal variables, with pooled covariance (divisor n1+n2-2). "
      "F = ((n1+n2-p-1)/(p-q)) * n1 n2 (D2_p - D2_q) / ((n1+n2)(n1+n2-2) + n1 n2 D2_q). Return one row with keys "
      "d2_all, d2_sepal, f_statistic (numbers), df1, df2 (integers; df2 = n1+n2-p-1).",
      "Conditional test for redundancy of a variable block in discriminant analysis.")

_case("tyler_m_estimator_shape", "iris",
      "Compute Tyler's M-estimator of shape for the four iris measurements of all 150 rows, centred at the sample mean "
      "vector. Starting from the identity V, iterate V <- (p/n) sum_i z_i z_i' / (z_i' V^-1 z_i), p=4, then rescale V so "
      "that trace(V) = p, until the largest absolute elementwise change is below 1e-13. No row equals the mean. Return "
      "four rows in column order sepal_length, sepal_width, petal_length, petal_width with keys variable (string) and "
      "shape_sepal_length, shape_sepal_width, shape_petal_length, shape_petal_width (numbers).",
      "Distribution-free robust scatter shape for elliptical data.")

_case("utts_rainbow_linearity_test", "autompg",
      "Apply Utts' rainbow test to the OLS regression of mpg on an intercept, weight and hp (all rows). Compute leverages "
      "from the full fit, order rows by leverage ascending (ties by original row order), and take the first m = floor(n/2) "
      "rows as the central subset. Refit on the subset. With k = 3, F = ((SSE_full - SSE_central)/(n-m)) / "
      "(SSE_central/(m-k)). Return one row with keys sse_full, sse_central, f_statistic (numbers), df1 (integer n-m), "
      "df2 (integer m-k).",
      "Detects nonlinearity by comparing the global fit with a low-leverage central fit.")

_case("yatchew_differencing_specification_test", "autompg",
      "Apply Yatchew's differencing test of linearity of mpg in weight (all n rows). Sort rows by weight ascending, ties "
      "by original row order. s2_diff = sum_{i=2..n} (mpg_i - mpg_{i-1})^2 / (2n). s2_linear = residual sum of squares of "
      "the OLS line mpg ~ weight divided by n. V = sqrt(n) (s2_linear - s2_diff)/s2_diff. Return one row with keys n "
      "(integer), s2_diff, s2_linear, v_statistic (numbers).",
      "Compares a parametric residual variance with a nonparametric first-difference variance estimator.")

_case("yang_zhang_range_volatility", "stocks",
      "For ticker AAPL, sorted by date, compute the Yang-Zhang volatility estimator from raw open, high, low, close "
      "(not adjusted_close), separately for calendar years 2001, 2002 and 2003. Use days within each year that have a "
      "previous trading row within the same year (so the first row of each year is excluded from all terms); n is their "
      "number. o = ln(open_t/close_{t-1}), c = ln(close_t/open_t), u = ln(high_t/open_t), d = ln(low_t/open_t). "
      "var_o and var_c are sample variances (divisor n-1) of o and c; var_rs = mean of u(u-c) + d(d-c). "
      "k = 0.34/(1.34 + (n+1)/(n-1)); variance = var_o + k var_c + (1-k) var_rs. Do not annualize. Return three rows by "
      "year with keys year (integer), n (integer), overnight_variance, open_close_variance, rogers_satchell_variance, "
      "yang_zhang_volatility (numbers; the last is the square root).",
      "Drift-independent volatility estimator that also handles opening jumps.")

_case("leaderrank_ground_node_ranking", "airports",
      "Compute LeaderRank on the directed airport graph with one unweighted edge per distinct (origin, destination) pair "
      "(ignore carriers and self-loops). Add a ground node linked in both directions with every airport. Give each airport "
      "score 1 and the ground node 0, and iterate the random walk s_new(j) = sum over edges i->j of s(i)/outdegree(i) "
      "(degrees include ground links) to its stationary point (until max absolute change < 1e-13). Finally add the ground "
      "node's score divided equally among all airports to each airport. Return the 10 highest airports (score descending, "
      "ties by code ascending) with keys airport (string), score (number).",
      "Parameter-free PageRank alternative using a bidirectional ground node.")


def _mean(x):
    return fsum(x) / len(x)


def _solve(a, b):
    n = len(a)
    m = [list(a[i]) + list(b[i]) for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[piv] = m[piv], m[c]
        m[c] = [v / m[c][c] for v in m[c]]
        for r in range(n):
            if r != c:
                f = m[r][c]
                m[r] = [v - f * w for v, w in zip(m[r], m[c])]
    return [row[n:] for row in m]


def _inv(a):
    return _solve(a, [[float(i == j) for j in range(len(a))] for i in range(len(a))])


def _cross(x, y=None):
    y = x if y is None else y
    return [[fsum(r[i] * s[j] for r, s in zip(x, y)) for j in range(len(y[0]))] for i in range(len(x[0]))]


def _cov(x):
    mu = [_mean(c) for c in zip(*x)]
    z = [[v - m for v, m in zip(r, mu)] for r in x]
    return mu, [[v / (len(x) - 1) for v in row] for row in _cross(z)]


def _ols(x, y):
    inv = _inv(_cross(x))
    xty = [fsum(r[i] * v for r, v in zip(x, y)) for i in range(len(x[0]))]
    b = [fsum(p * q for p, q in zip(row, xty)) for row in inv]
    sse = fsum((v - fsum(p * q for p, q in zip(r, b))) ** 2 for r, v in zip(x, y))
    return b, inv, sse


def _corr(a, b):
    ma, mb = _mean(a), _mean(b)
    return fsum((p - ma) * (q - mb) for p, q in zip(a, b)) / sqrt(
        fsum((p - ma) ** 2 for p in a) * fsum((q - mb) ** 2 for q in b))


def _quad(a, d):
    return fsum(v * w[0] for v, w in zip(d, _solve(a, [[v] for v in d])))


def reference(method, rows):
    def pick(cols, **eq):
        return [[float(r[c]) for c in cols] for r in rows
                if all(r[k] == v for k, v in eq.items()) and all(r[c] != "NA" for c in cols)]

    if method == "mood_median_test_body_mass":
        data = [(r["species"], float(r["body_mass_g"])) for r in rows if r["body_mass_g"] != "NA"]
        v = sorted(x for _, x in data)
        n = len(v)
        med = (v[(n - 1) // 2] + v[n // 2]) / 2
        names = sorted({s for s, _ in data})
        tab = {s: [sum(t == s and x > med for t, x in data), sum(t == s and x <= med for t, x in data)] for s in names}
        col = [sum(tab[s][i] for s in names) for i in range(2)]
        chi = fsum((tab[s][i] - sum(tab[s]) * col[i] / n) ** 2 / (sum(tab[s]) * col[i] / n)
                   for s in names for i in range(2))
        return [{"species": s, "grand_median": med, "above": tab[s][0], "not_above": tab[s][1],
                 "chi_square": chi} for s in names]
    if method == "williams_dependent_correlation_test":
        m, f, b = zip(*pick(["body_mass_g", "flipper_length_mm", "bill_length_mm"], species="Gentoo"))
        n = len(m)
        a, c, d = _corr(m, f), _corr(m, b), _corr(f, b)
        det = 1 - a * a - c * c - d * d + 2 * a * c * d
        t = (a - c) * sqrt((n - 1) * (1 + d) / (2 * det * (n - 1) / (n - 3) + ((a + c) / 2) ** 2 * (1 - d) ** 3))
        return [{"n": n, "r12": a, "r13": c, "r23": d, "t_statistic": t, "df": n - 3}]
    if method == "vasicek_spacing_entropy_normality":
        x = sorted(v[0] for v in pick(["bill_depth_mm"], species="Chinstrap"))
        n = len(x)
        h = fsum(log(n / 8 * (x[min(i + 4, n - 1)] - x[max(i - 4, 0)])) for i in range(n)) / n
        mu = _mean(x)
        k = exp(h) / sqrt(fsum((v - mu) ** 2 for v in x) / n)
        lim = sqrt(2 * pi * exp(1))
        return [{"n": n, "entropy": h, "k_statistic": k, "normal_limit": lim, "ratio": k / lim}]
    if method == "epps_pulley_characteristic_normality":
        x = [v[0] for v in pick(["body_mass_g"], species="Adelie", sex="female")]
        n = len(x)
        mu = _mean(x)
        m2 = fsum((v - mu) ** 2 for v in x) / n
        t = (1 + n / sqrt(3)
             + 2 / n * fsum(exp(-(x[j] - x[k]) ** 2 / (2 * m2)) for k in range(n) for j in range(k))
             - sqrt(2) * fsum(exp(-(v - mu) ** 2 / (4 * m2)) for v in x))
        return [{"n": n, "second_moment": m2, "t_statistic": t}]
    if method == "kuiper_two_sample_circular_statistic":
        a = [v[0] for v in pick(["flipper_length_mm"], species="Adelie", sex="male")]
        b = [v[0] for v in pick(["flipper_length_mm"], species="Adelie", sex="female")]
        d = [sum(v <= t for v in a) / len(a) - sum(v <= t for v in b) / len(b) for t in set(a + b)]
        p, q = max(0.0, max(d)), max(0.0, -min(d))
        ne = len(a) * len(b) / (len(a) + len(b))
        return [{"n_male": len(a), "n_female": len(b), "d_plus": p, "d_minus": q, "v_statistic": p + q,
                 "lambda_statistic": (sqrt(ne) + 0.155 + 0.24 / sqrt(ne)) * (p + q)}]
    if method == "johnson_neyman_significance_region":
        x, y = [], []
        for g, s in enumerate(["Adelie", "Gentoo"]):
            for f, m in pick(["flipper_length_mm", "body_mass_g"], species=s):
                x.append([1.0, float(g), f, g * f])
                y.append(m)
        # Centre the covariate for conditioning, then map back.
        c = _mean([r[2] for r in x])
        z = [[1.0, r[1], r[2] - c, r[1] * (r[2] - c)] for r in x]
        b, inv, sse = _ols(z, y)
        s2 = sse / (len(y) - 4)
        b1, b3 = b[1], b[3]
        v11, v13, v33 = s2 * inv[1][1], s2 * inv[1][3], s2 * inv[3][3]
        k = 1.96 ** 2
        qa, qb, qc = b3 * b3 - k * v33, 2 * (b1 * b3 - k * v13), b1 * b1 - k * v11
        root = sqrt(qb * qb - 4 * qa * qc)
        lo, hi = sorted([(-qb - root) / (2 * qa), (-qb + root) / (2 * qa)])
        return [{"b1": b1 - b3 * c, "b3": b3, "lower_boundary": lo + c, "upper_boundary": hi + c,
                 "quadratic_leading_coefficient": qa}]
    if method == "krishnamoorthy_yu_multivariate_behrens_fisher":
        cols = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm"]
        mus, mats, ns = [], [], []
        for sex in ["male", "female"]:
            x = pick(cols, species="Chinstrap", sex=sex)
            mu, s = _cov(x)
            mus.append(mu)
            ns.append(len(x))
            mats.append([[v / len(x) for v in row] for row in s])
        a = [[mats[0][i][j] + mats[1][i][j] for j in range(3)] for i in range(3)]
        t2 = _quad(a, [p - q for p, q in zip(*mus)])
        inv = _inv(a)
        den = 0.0
        for m, n in zip(mats, ns):
            w = [[fsum(m[i][k] * inv[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
            tr2 = fsum(w[i][j] * w[j][i] for i in range(3) for j in range(3))
            den += (tr2 + fsum(w[i][i] for i in range(3)) ** 2) / (n - 1)
        nu = 12 / den
        return [{"t_squared": t2, "nu": nu, "f_statistic": (nu - 2) * t2 / (nu * 3), "df2": nu - 2, "df1": 3}]
    if method == "neyman_smooth_goodness_of_fit":
        x = [v[0] for v in pick(["bill_length_mm"], species="Gentoo")]
        n = len(x)
        mu = _mean(x)
        s = sqrt(fsum((v - mu) ** 2 for v in x) / (n - 1))
        y = [erf((v - mu) / s / sqrt(2)) for v in x]
        hs = [lambda t: sqrt(3) * t, lambda t: sqrt(5) * (3 * t * t - 1) / 2,
              lambda t: sqrt(7) * (5 * t ** 3 - 3 * t) / 2, lambda t: 3 * (35 * t ** 4 - 30 * t * t + 3) / 8]
        out, total = [], 0.0
        for j, h in enumerate(hs, 1):
            v = fsum(h(t) for t in y) / sqrt(n)
            total += v * v
            out.append({"order": j, "component": v, "cumulative_statistic": total})
        return out
    if method == "huntington_hill_unemployed_apportionment":
        tot = {}
        for r in rows:
            tot[r["state"]] = tot.get(r["state"], 0) + int(r["unemployed"])
        seats = dict.fromkeys(tot, 1)

        def pr(s):
            return tot[s] / sqrt(seats[s] * (seats[s] + 1))

        for _ in range(435 - len(tot)):
            seats[min(tot, key=lambda s: (-pr(s), s))] += 1
        return [{"state": s, "unemployed_total": tot[s], "seats": seats[s], "next_priority": pr(s)}
                for s in sorted(tot, key=lambda s: (-seats[s], s))[:10]]
    if method == "esteban_ray_polarization_index":
        g = {}
        for r in rows:
            v = g.setdefault(r["state"], [0, 0])
            v[0] += int(r["civilian_labor_force"])
            v[1] += int(r["unemployed"])
        total = sum(v[0] for v in g.values())
        pts = [(v[0] / total, 100 * v[1] / v[0]) for v in g.values()]
        mu = fsum(p * y for p, y in pts)
        return [{"alpha": float(a), "polarization": fsum(p ** (1 + a) * q * abs(y - z) for p, y in pts
                                                         for q, z in pts) / mu, "mean_rate": mu}
                for a in (0, 1, 1.6)]
    if method == "kitagawa_rate_difference_decomposition":
        res = {}
        for s in ["48", "06"]:
            t = [[0, 0], [0, 0], [0, 0]]
            for r in rows:
                if r["state"] == s:
                    lf = int(r["civilian_labor_force"])
                    k = 0 if lf < 25000 else (1 if lf < 100000 else 2)
                    t[k][0] += lf
                    t[k][1] += int(r["unemployed"])
            all_lf = sum(v[0] for v in t)
            res[s] = ([v[0] / all_lf for v in t], [v[1] / v[0] for v in t], sum(v[1] for v in t) / all_lf)
        a, b = res["48"], res["06"]
        return [{"stratum": name, "composition_effect": (a[0][k] - b[0][k]) * (a[1][k] + b[1][k]) / 2,
                 "rate_effect": (a[1][k] - b[1][k]) * (a[0][k] + b[0][k]) / 2, "total_difference": a[2] - b[2]}
                for k, name in enumerate(["small", "medium", "large"])]
    if method == "zenga_point_inequality_index":
        x = sorted(int(r["unemployed"]) for r in rows)
        n, total, acc, vals = len(x), sum(x), 0, []
        for i in range(1, n):
            acc += x[i - 1]
            vals.append(1 - (acc / i) / ((total - acc) / (n - i)))
        vals.append(1 - (total / n) / x[-1])
        return [{"n": n, "zenga_index": _mean(vals), "i_at_first_quartile": vals[n // 4 - 1],
                 "i_at_median": vals[n // 2 - 1], "i_at_third_quartile": vals[3 * n // 4 - 1]}]
    if method == "rao_additional_information_test":
        cols = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
        a, b = pick(cols, species="versicolor"), pick(cols, species="virginica")
        n1, n2 = len(a), len(b)
        (m1, s1), (m2, s2) = _cov(a), _cov(b)
        s = [[((n1 - 1) * s1[i][j] + (n2 - 1) * s2[i][j]) / (n1 + n2 - 2) for j in range(4)] for i in range(4)]
        d = [p - q for p, q in zip(m1, m2)]
        dp, dq = _quad(s, d), _quad([r[:2] for r in s[:2]], d[:2])
        df2 = n1 + n2 - 5
        f = df2 / 2 * n1 * n2 * (dp - dq) / ((n1 + n2) * (n1 + n2 - 2) + n1 * n2 * dq)
        return [{"d2_all": dp, "d2_sepal": dq, "f_statistic": f, "df1": 2, "df2": df2}]
    if method == "tyler_m_estimator_shape":
        cols = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
        x = pick(cols)
        mu = [_mean(c) for c in zip(*x)]
        z = [[v - m for v, m in zip(r, mu)] for r in x]
        v = [[float(i == j) for j in range(4)] for i in range(4)]
        for _ in range(1000):
            inv = _inv(v)
            w = []
            for r in z:
                q = sqrt(fsum(r[i] * inv[i][j] * r[j] for i in range(4) for j in range(4)))
                w.append([t / q for t in r])
            new = _cross(w)
            tr = fsum(new[i][i] for i in range(4))
            new = [[4 * t / tr for t in row] for row in new]
            delta = max(abs(new[i][j] - v[i][j]) for i in range(4) for j in range(4))
            v = new
            if delta < 1e-13:
                break
        return [{"variable": c, **{"shape_" + d: v[i][j] for j, d in enumerate(cols)}} for i, c in enumerate(cols)]
    if method == "utts_rainbow_linearity_test":
        w = [float(r["weight"]) for r in rows]
        h = [float(r["hp"]) for r in rows]
        y = [float(r["mpg"]) for r in rows]
        mw, mh = _mean(w), _mean(h)
        x = [[1.0, a - mw, b - mh] for a, b in zip(w, h)]
        _, inv, full = _ols(x, y)
        lev = [fsum(r[i] * inv[i][j] * r[j] for i in range(3) for j in range(3)) for r in x]
        m = len(y) // 2
        idx = sorted(range(len(y)), key=lambda i: (lev[i], i))[:m]
        sub = _ols([x[i] for i in idx], [y[i] for i in idx])[2]
        return [{"sse_full": full, "sse_central": sub, "f_statistic": (full - sub) / (len(y) - m) / (sub / (m - 3)),
                 "df1": len(y) - m, "df2": m - 3}]
    if method == "yatchew_differencing_specification_test":
        data = sorted(((float(r["weight"]), i, float(r["mpg"])) for i, r in enumerate(rows)))
        n = len(data)
        d = fsum((data[i][2] - data[i - 1][2]) ** 2 for i in range(1, n)) / (2 * n)
        mw = _mean([t[0] for t in data])
        lin = _ols([[1.0, t[0] - mw] for t in data], [t[2] for t in data])[2] / n
        return [{"n": n, "s2_diff": d, "s2_linear": lin, "v_statistic": sqrt(n) * (lin - d) / d}]
    if method == "yang_zhang_range_volatility":
        data = sorted((r for r in rows if r["ticker"] == "AAPL"), key=lambda r: r["date"])
        out = []
        for year in (2001, 2002, 2003):
            ys = [r for r in data if int(r["year"]) == year]
            o, c, rs = [], [], []
            for p, r in zip(ys, ys[1:]):
                op = float(r["open"])
                o.append(log(op / float(p["close"])))
                cc = log(float(r["close"]) / op)
                u, d = log(float(r["high"]) / op), log(float(r["low"]) / op)
                c.append(cc)
                rs.append(u * (u - cc) + d * (d - cc))
            n = len(o)
            vo, vc = (fsum((t - _mean(s)) ** 2 for t in s) / (n - 1) for s in (o, c))
            vr = _mean(rs)
            k = 0.34 / (1.34 + (n + 1) / (n - 1))
            out.append({"year": year, "n": n, "overnight_variance": vo, "open_close_variance": vc,
                        "rogers_satchell_variance": vr, "yang_zhang_volatility": sqrt(vo + k * vc + (1 - k) * vr)})
        return out
    if method == "leaderrank_ground_node_ranking":
        edges = {(r["origin"], r["destination"]) for r in rows if r["origin"] != r["destination"]}
        nodes = sorted({v for e in edges for v in e})
        deg = dict.fromkeys(nodes, 1)
        for a, _ in edges:
            deg[a] += 1
        s, g, n = dict.fromkeys(nodes, 1.0), 0.0, len(nodes)
        for _ in range(5000):
            new = dict.fromkeys(nodes, g / n)
            for a, b in edges:
                new[b] += s[a] / deg[a]
            ng = fsum(s[a] / deg[a] for a in nodes)
            delta = max(abs(ng - g), max(abs(new[a] - s[a]) for a in nodes))
            s, g = new, ng
            if delta < 1e-13:
                break
        top = sorted(nodes, key=lambda a: (-round(s[a], 9), a))[:10]
        return [{"airport": a, "score": s[a] + g / n} for a in top]
    raise ValueError(method)
