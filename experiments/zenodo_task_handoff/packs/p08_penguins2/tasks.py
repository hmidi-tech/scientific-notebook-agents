"""Penguin tasks: psychometrics, quality control, order statistics, copulas, design, discrimination."""
from math import comb, exp, fsum, lgamma, log, sqrt

M = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
SP = ["Adelie", "Chinstrap", "Gentoo"]
CC = ("Use only rows where all four of bill_length_mm, bill_depth_mm, flipper_length_mm and "
      "body_mass_g are not 'NA', keeping file order. ")
ITEMS = ("Build four binary items per row: item bill_length_mm, flipper_length_mm and body_mass_g equal 1 if the "
         "value is strictly greater than the arithmetic mean of that column (over the used rows), else 0; item bill_depth_mm "
         "equals 1 if the value is strictly less than its mean, else 0. ")

CASES = {}


def add(name, question, why):
    CASES[name] = {"data": "penguins", "question": question, "why": why}


add("kaiser_meyer_olkin_adequacy",
    CC + "Compute the Pearson correlation matrix R of the four measurements and the Kaiser-Meyer-Olkin sampling "
    "adequacy. With Q = inverse of R, the anti-image partial correlation is p_ij = -Q_ij/sqrt(Q_ii Q_jj). For variable "
    "i, MSA_i = sum_{j!=i} r_ij^2 / (sum_{j!=i} r_ij^2 + sum_{j!=i} p_ij^2); the overall KMO uses the same ratio with "
    "both sums over all i!=j. Output one row per variable in the order listed, then a row for the overall value: keys "
    "variable (string; column name, or 'overall') and msa (number).",
    "Compares marginal with anti-image partial correlations to judge factorability.")
add("mokken_loevinger_scalability",
    CC + ITEMS + "Compute Mokken scale analysis Loevinger coefficients. For items i<j with proportions p_i, p_j of ones "
    "and joint proportion p_ij: cov = p_ij - p_i p_j and covmax = min(p_i,p_j) - p_i p_j. H_i = (sum over j!=i of cov) / "
    "(sum over j!=i of covmax); H = (sum over pairs of cov)/(sum over pairs of covmax). Output rows for the items in the "
    "order bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, then 'scale': keys item (string), "
    "h (number).",
    "Nonparametric item response scalability relative to the Guttman maximum.")
add("rasch_conditional_maximum_likelihood",
    CC + ITEMS + "Fit the dichotomous Rasch model P(x=1) = exp(theta - b_i)/(1+exp(theta - b_i)) to these four items by "
    "conditional maximum likelihood (conditioning on each person's total score; scores 0 and 4 carry no information), "
    "using the exact converged solution, with the identification sum of b_i = 0. Output four rows in the order "
    "bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g: keys item (string), difficulty (number, natural "
    "logit scale), solved (integer: number of rows with item = 1 among rows with total score 1, 2 or 3).",
    "Item calibration free of person parameters through elementary symmetric functions.")
add("principal_axis_one_factor_communalities",
    CC + "Restrict to species Adelie. Fit a one-factor model to the Pearson correlation matrix R of the four measurements by iterated principal-axis "
    "factoring. Start communalities at the squared multiple correlations 1 - 1/(R^-1)_ii. Repeatedly replace the "
    "diagonal of R by the current communalities, take the largest eigenvalue L and unit eigenvector v, set loadings "
    "a = sqrt(L) v and communalities a_i^2, until the fixed point (change below 1e-13). Choose the sign so the "
    "flipper_length_mm loading is positive. Output one row per variable in listed order: keys variable (string), "
    "loading (number), uniqueness (number, 1 - a_i^2).",
    "Common-factor extraction with communalities estimated self-consistently.")
add("sullivan_woodall_successive_difference_t2",
    CC + "Restrict to species Adelie. Build an individuals multivariate control chart on the four measurements with the "
    "Sullivan-Woodall successive-difference covariance S = sum_{t=1}^{n-1} d_t d_t' / (2(n-1)), d_t = x_{t+1}-x_t, and "
    "T2_t = (x_t - mean)' S^-1 (x_t - mean). Output one row: n (integer), max_t2 (number), argmax_position (integer, "
    "1-based position within the Adelie used rows, earliest if tied), mean_t2 (number), signals (integer count of T2_t "
    "> 14.86).",
    "Shift-robust covariance estimation for multivariate individuals charts.")
add("lowry_multivariate_ewma_chart",
    CC + "Run the Lowry multivariate EWMA chart on the four measurements. The in-control mean mu and sample covariance S "
    "(denominator n-1) come from the first 100 used rows. With lambda = 0.2 and z_0 = 0, z_t = lambda (x_t - mu) + "
    "(1-lambda) z_{t-1} over all used rows, Q_t = z_t' C_t^-1 z_t where C_t = lambda/(2-lambda) (1-(1-lambda)^(2t)) S. "
    "A signal is Q_t > 14.0. Output one row: first_signal (integer, 1-based t; 0 if none), signals (integer), max_q "
    "(number), final_q (number).",
    "Memory-type multivariate process monitoring with exact time-varying covariance.")
add("western_electric_zone_rules",
    CC + "Chart bill_depth_mm of all used rows (species pooled) as an individuals chart in file order: center = mean, sigma "
    "= (mean absolute difference of consecutive values)/1.128. With z = (x-center)/sigma, a point t signals: rule 1 if "
    "|z_t|>3; rule 2 if at least 2 of the points t-2..t have z>2, or at least 2 have z<-2; rule 3 if at least 4 of "
    "t-4..t have z>1, or at least 4 have z<-1; rule 4 if all of t-7..t have z>0, or all have z<0. Rules 2-4 are "
    "evaluated only when the full window exists, and point t need not itself be beyond the zone. Output four rows in rule "
    "order: keys rule (integer), signals (integer), first_position (integer, 1-based, 0 if none).",
    "Supplementary run rules detecting non-random patterns on Shewhart charts.")
add("laney_p_prime_overdispersion_chart",
    "Use rows with sex 'male' or 'female'. Subgroups are the observed (year, species, island) combinations, ordered by "
    "year, then species, then island alphabetically. For each, p_i = male proportion, n_i = size, pbar = total males / "
    "total rows, s_i = sqrt(pbar(1-pbar)/n_i), z_i = (p_i-pbar)/s_i. Laney's sigma_z = (mean absolute difference of "
    "consecutive z_i)/1.128. Limits are pbar +/- 3 s_i sigma_z. Output one row per subgroup: keys year (integer), "
    "species (string), island (string), z_prime (number, z_i/sigma_z), upper (number), lower (number; do not truncate "
    "limits).",
    "Attribute control chart adjusted for between-subgroup over- or under-dispersion.")
add("foster_stuart_record_test",
    CC + "For each species separately (file order) apply the Foster-Stuart records test to body_mass_g. For t>=2, an "
    "upper record means x_t is strictly greater than all earlier values, a lower record strictly smaller than all earlier "
    "values; U and L count them. d = U-L and s = U+L. Under randomness E[s] = 2 sum_{t=2}^n 1/t, Var(d) = E[s], Var(s) "
    "= E[s] - 4 sum_{t=2}^n 1/t^2. Output rows for Adelie, Chinstrap, Gentoo: keys species (string), upper (integer), "
    "lower (integer), z_trend (number, d/sqrt(Var d)), z_dispersion (number, (s-E[s])/sqrt(Var s)).",
    "Record counts test for trend in location and in spread.")
add("rosner_generalized_esd",
    CC + "Apply Rosner's generalized extreme Studentized deviate test to bill_length_mm of species Chinstrap with at "
    "most r = 5 outliers and alpha = 0.05. At step i (1..5), from the remaining n-i+1 values compute R_i = max|x - "
    "mean|/s (s with denominator count-1), then remove that value (earliest row if tied). With n the original count, p = "
    "1 - alpha/(2(n-i+1)), t the p-quantile of Student t with n-i-1 degrees of freedom, lambda_i = (n-i) t / "
    "sqrt((n-i-1+t^2)(n-i+1)). Output five rows: keys step (integer), removed (number, the value), r_stat (number), "
    "critical (number), outliers (integer: the largest i with R_i > lambda_i, 0 if none, same in every row).",
    "Sequential multiple-outlier test robust to masking.")
add("mcintyre_ranked_set_sampling",
    CC + "Emulate McIntyre ranked set sampling with set size 3 to estimate mean body_mass_g, ranking on the concomitant "
    "flipper_length_mm. Split the used rows into consecutive blocks of 9 (discard any remainder); each block is one cycle "
    "of three consecutive sets of 3 rows. Sort each set by flipper length ascending (ties by file order) and measure the "
    "body mass of rank 1 from the first set, rank 2 from the second and rank 3 from the third. With m = cycles, rank "
    "means ybar_h and sample variances s_h^2 (denominator m-1): estimate = mean of ybar_h, variance = sum_h s_h^2/(9 m). "
    "Also compare with simple random sampling of the same size: srs_variance = S^2/(3m), S^2 the sample variance of body "
    "mass over all rows in the complete blocks. Output one row: cycles (integer), estimate (number), variance (number), "
    "srs_variance (number), relative_precision (number, srs_variance/variance).",
    "Judgement-ranking sampling design that gains precision from cheap ordering information.")
add("wilks_distribution_free_tolerance_interval",
    CC + "For flipper_length_mm of each species, find the narrowest symmetric order-statistic tolerance interval "
    "[x_(r), x_(n+1-r)] that covers at least 90% of the population with confidence at least 95% (Wilks): confidence(r) = "
    "P(Binomial(n, 0.9) <= n-2r). Take the largest r >= 1 with confidence >= 0.95. Output rows for Adelie, Chinstrap, "
    "Gentoo: keys species (string), n (integer), r (integer), lower (number), upper (number), confidence (number).",
    "Nonparametric tolerance region from the beta distribution of coverage.")
add("clayton_copula_pseudo_likelihood",
    CC + "Fit a Clayton copula to (flipper_length_mm, body_mass_g) by canonical maximum pseudo-likelihood: u = average "
    "rank/(n+1) for each variable, density c(u,v) = (1+t)(uv)^(-1-t) (u^-t + v^-t - 1)^(-2-1/t), t>0. Maximize the sum "
    "of natural-log densities to full convergence. Output one row: theta (number), log_likelihood (number), "
    "lower_tail_dependence (number, 2^(-1/theta)).",
    "Semiparametric dependence estimation with lower-tail clustering.")
add("frank_copula_kendall_inversion",
    CC + "Estimate a Frank copula for (bill_length_mm, flipper_length_mm) by inverting Kendall's tau-a = (concordant - "
    "discordant)/(n(n-1)/2), tied pairs counting zero. Solve tau = 1 - (4/t)(1 - D1(t)) for t>0, where D1(t) = (1/t) "
    "integral_0^t s/(exp(s)-1) ds. Output one row: tau (number), theta (number).",
    "Moment-type copula calibration through the Debye function.")
add("genest_remillard_independence_cvm",
    CC + "Compute the Cramer-von Mises independence statistic based on the empirical copula for (bill_depth_mm, "
    "flipper_length_mm): U_i = (number of values <= x_i)/n, V_i likewise, C_n(u,v) = (1/n) #{U_i<=u, V_i<=v}, and B = n "
    "times the exact integral over the unit square of (C_n(u,v) - uv)^2 du dv. Output one row: n (integer), statistic "
    "(number).",
    "Omnibus rank test of independence from the empirical copula process.")
add("schweizer_wolff_sigma_dependence",
    CC + "Compute the Schweizer-Wolff sigma for (bill_depth_mm, body_mass_g). With R_k = number of x values <= x_k and "
    "S_k likewise for y, C(i,j) = #{k: R_k<=i, S_k<=j}/n. sigma = 12/(n^2-1) * sum_{i=1}^n sum_{j=1}^n |C(i,j) - ij/n^2|; "
    "also report the signed version rho with the absolute value removed. Output one row: sigma (number), rho (number).",
    "L1 distance from independence detecting non-monotone dependence.")
add("lovell_proportionality_phi",
    CC + "Treat each row's (bill_length_mm, bill_depth_mm, flipper_length_mm, c = cube root of body_mass_g) as a "
    "composition, apply the centred log-ratio transform (natural log), and compute Lovell's proportionality "
    "phi(i,j) = var(clr_i - clr_j)/var(clr_i) with sample variances. Output the six pairs i<j in the listed component "
    "order, with names bill_length, bill_depth, flipper, mass_root: keys first (string), second (string), phi (number).",
    "Association measure valid for relative (compositional) data.")
add("titterington_multiplicative_d_optimal_design",
    CC + "Candidate points are the distinct flipper_length_mm values sorted ascending, rescaled x = 2(v-min)/(max-min) - "
    "1. Seek a D-optimal approximate design for the quadratic model f(x) = (1, x, x^2) by the Titterington multiplicative "
    "algorithm: start with uniform weights and apply exactly 200 updates w_i <- w_i d_i/3, d_i = f_i' M(w)^-1 f_i, M = "
    "sum w_i f_i f_i'. After the last update recompute M and d. Output one row: candidates (integer), log_det (number, "
    "natural log det M), max_variance (number, max d_i), weight_min_point (number, weight at x=-1), weight_max_point "
    "(number, weight at x=1).",
    "Optimal experimental design weights via a monotone multiplicative algorithm.")
add("kennard_stone_calibration_selection",
    CC + "Standardize the four measurements (mean 0, sample sd with n-1). Select 8 representative rows with the "
    "Kennard-Stone algorithm using Euclidean distance: start with the farthest pair, then repeatedly add the unselected "
    "row whose minimum distance to the selected rows is largest. Ties go to the smallest position (for the initial pair, "
    "lexicographically smallest positions); the pair is listed with the smaller position first. Output 8 rows in "
    "selection order: keys order (integer, 1..8), position (integer, 1-based among used rows), distance (number: for "
    "orders 1 and 2 the pair distance, otherwise the max-min distance at selection).",
    "Space-filling maximin subset selection for calibration design.")
add("rao_canonical_discriminant_roots",
    CC + "Perform canonical (multiple-group Fisher) discriminant analysis of species on the four measurements. W is the "
    "pooled within-species sum of squares and cross-products, B the between-species one (weighted by species counts). "
    "Find the two nonzero eigenvalues of W^-1 B. Output two rows in decreasing eigenvalue order: keys root (integer), "
    "eigenvalue (number), canonical_correlation (number, sqrt(l/(1+l))), proportion (number, l/sum).",
    "Dimension reduction maximizing between-to-within group separation.")
add("anderson_bahadur_minimax_discriminant",
    CC + "Compute the Anderson-Bahadur minimax linear discriminant between Adelie (group 1) and Chinstrap (group 2) on "
    "the four measurements with unequal sample covariances S1, S2 (n-1). For t in (0,1), w = (t S1 + (1-t) S2)^-1 "
    "(m2 - m1); choose t such that t sqrt(w'S1 w) = (1-t) sqrt(w'S2 w). Classify as Chinstrap when w'x > c, c = w'm1 + "
    "t w'S1 w. Output one row: t (number), z (number, t sqrt(w'S1 w), the common standardized distance), threshold "
    "(number, c), w_bill_length, w_bill_depth, w_flipper, w_mass (numbers).",
    "Optimal linear classification under heteroscedastic Gaussian classes.")
add("takeuchi_information_criterion",
    CC + "Compare Gaussian linear models (with intercept) for body_mass_g by the Takeuchi information criterion, with "
    "predictors: A = flipper_length_mm; B = flipper_length_mm and bill_length_mm; C = flipper_length_mm, bill_length_mm "
    "and bill_depth_mm. Fit by maximum likelihood (variance = RSS/n). TIC = -2 logL + 2 tr(J^-1 K), where the parameters "
    "are (coefficients, variance), J is the negative Hessian of logL summed over observations and K the sum of outer "
    "products of per-observation scores, both at the MLE. Output rows A, B, C: keys model (string), log_likelihood "
    "(number), penalty_trace (number), tic (number).",
    "Misspecification-robust generalization of AIC.")
add("normalized_maximum_likelihood_stochastic_complexity",
    "Use all rows. Compare two MDL codes for the species sequence (3 categories) using normalized maximum likelihood "
    "(natural log): SC = -maximized log likelihood + ln C(3,n), where C(3,n) is the exact multinomial parametric "
    "complexity (sum over all count vectors of the multinomial coefficient times the maximized probability). Model "
    "'pooled' codes all rows as one multinomial; model 'by_island' codes each island's rows separately and adds the "
    "results (island labels treated as known). Output rows pooled then by_island: keys model (string), "
    "negative_log_likelihood (number), log_complexity (number), stochastic_complexity (number).",
    "Minimum description length model selection with exact minimax regret.")
add("taylor_power_law_variance_mean",
    CC + "Groups are the observed (species, island, year) combinations. For each compute the mean m and sample variance "
    "v (n-1) of body_mass_g, then fit Taylor's power law ln v = ln a + b ln m by unweighted least squares. Output one "
    "row: groups (integer), exponent (number, b), log_a (number), r_squared (number).",
    "Ecological scaling law linking variability to abundance or size.")


def mean(x):
    return fsum(x) / len(x)


def var(x):
    m = mean(x)
    return fsum((a - m) ** 2 for a in x) / (len(x) - 1)


def solve(a, b):
    n = len(a)
    m = [list(a[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def inv(a):
    n = len(a)
    cols = [solve(a, [float(i == j) for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def dot(a, b):
    return fsum(x * y for x, y in zip(a, b))


def mv(a, v):
    return [dot(r, v) for r in a]


def scatter(x):
    mu = [mean(c) for c in zip(*x)]
    d = [[a - m for a, m in zip(r, mu)] for r in x]
    p = len(mu)
    return mu, [[fsum(r[i] * r[j] for r in d) for j in range(p)] for i in range(p)]


def cov(x):
    mu, s = scatter(x)
    return mu, [[v / (len(x) - 1) for v in r] for r in s]


def corr(x):
    s = scatter(x)[1]
    return [[s[i][j] / sqrt(s[i][i] * s[j][j]) for j in range(len(s))] for i in range(len(s))]


def bisect(f, lo, hi):
    flo = f(lo)
    for _ in range(100):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


def avg_rank(x):
    s = sorted(x)
    pos = {}
    for i, v in enumerate(s):
        pos.setdefault(v, []).append(i + 1)
    return [mean(pos[v]) for v in x]


def max_rank(x):
    pos = {v: i + 1 for i, v in enumerate(sorted(x))}
    return [pos[v] for v in x]


def t_cdf_pos(t, df):
    # Simpson integration of the Student density from 0 to t.
    c = exp(lgamma((df + 1) / 2) - lgamma(df / 2)) / sqrt(df * 3.141592653589793)
    n = 2000
    h = t / n
    s = fsum((1 if i in (0, n) else 4 if i % 2 else 2) * (1 + (i * h) ** 2 / df) ** (-(df + 1) / 2)
             for i in range(n + 1))
    return 0.5 + c * s * h / 3


def reference(method, rows):
    cc = [r for r in rows if all(r[k] != "NA" for k in M)]
    x = [[float(r[k]) for k in M] for r in cc]
    n = len(x)
    cols = [list(c) for c in zip(*x)]
    bl, bd, fl, bm = cols
    of = lambda s: [x[i] for i in range(n) if cc[i]["species"] == s]
    if method in ("kaiser_meyer_olkin_adequacy", "principal_axis_one_factor_communalities"):
        R = corr(of("Adelie") if method.startswith("principal") else x)
        Q = inv(R)
    if method == "kaiser_meyer_olkin_adequacy":
        out, A, B = [], [], []
        for i in range(4):
            a = [R[i][j] ** 2 for j in range(4) if j != i]
            b = [Q[i][j] ** 2 / (Q[i][i] * Q[j][j]) for j in range(4) if j != i]
            A += a
            B += b
            out.append({"variable": M[i], "msa": fsum(a) / (fsum(a) + fsum(b))})
        return out + [{"variable": "overall", "msa": fsum(A) / (fsum(A) + fsum(B))}]
    if method in ("mokken_loevinger_scalability", "rasch_conditional_maximum_likelihood"):
        med = [mean(c) for c in cols]
        it = [[int(r[j] < med[j]) if j == 1 else int(r[j] > med[j]) for j in range(4)] for r in x]
    if method == "mokken_loevinger_scalability":
        p = [mean([r[j] for r in it]) for j in range(4)]
        c, cm = {}, {}
        for i in range(4):
            for j in range(4):
                if i != j:
                    c[i, j] = mean([r[i] * r[j] for r in it]) - p[i] * p[j]
                    cm[i, j] = min(p[i], p[j]) - p[i] * p[j]
        out = [{"item": M[i], "h": fsum(c[i, j] for j in range(4) if j != i) /
                fsum(cm[i, j] for j in range(4) if j != i)} for i in range(4)]
        return out + [{"item": "scale", "h": fsum(c.values()) / fsum(cm.values())}]
    if method == "rasch_conditional_maximum_likelihood":
        use = [r for r in it if 0 < sum(r) < 4]
        s = [sum(r[j] for r in use) for j in range(4)]
        nr = [sum(sum(r) == k for r in use) for k in range(5)]

        def esf(v):
            g = [1.0]
            for e in v:
                g = [(g[k] if k < len(g) else 0) + (e * g[k - 1] if k else 0) for k in range(len(g) + 1)]
            return g
        e = [1.0] * 4
        for _ in range(20000):
            g = esf(e)
            new = []
            for i in range(4):
                gi = esf(e[:i] + e[i + 1:])
                new.append(s[i] / fsum(nr[r] * gi[r - 1] / g[r] for r in (1, 2, 3)))
            gm = exp(mean([log(v) for v in new]))
            new = [v / gm for v in new]
            done = max(abs(a - b) / b for a, b in zip(new, e)) < 1e-14
            e = new
            if done:
                break
        return [{"item": M[i], "difficulty": -log(e[i]), "solved": s[i]} for i in range(4)]
    if method == "principal_axis_one_factor_communalities":
        h = [1 - 1 / Q[i][i] for i in range(4)]
        v = [1.0] * 4
        for _ in range(5000):
            A = [[h[i] if i == j else R[i][j] for j in range(4)] for i in range(4)]
            S = [[A[i][j] + (2 if i == j else 0) for j in range(4)] for i in range(4)]
            v = [R[2][j] for j in range(4)]
            for _ in range(200):
                w = mv(S, v)
                nw = sqrt(dot(w, w))
                w = [a / nw for a in w]
                d = max(abs(a - b) for a, b in zip(w, v))
                v = w
                if d < 1e-15:
                    break
            lam = dot(v, mv(A, v))
            a = [sqrt(lam) * c * (1 if v[2] > 0 else -1) for c in v]
            new = [c * c for c in a]
            d = max(abs(p - q) for p, q in zip(new, h))
            h = new
            if d < 1e-13:
                break
        return [{"variable": M[i], "loading": a[i], "uniqueness": 1 - h[i]} for i in range(4)]
    if method == "sullivan_woodall_successive_difference_t2":
        y = of("Adelie")
        m = len(y)
        d = [[b - a for a, b in zip(y[t], y[t + 1])] for t in range(m - 1)]
        S = [[fsum(r[i] * r[j] for r in d) / (2 * (m - 1)) for j in range(4)] for i in range(4)]
        mu = [mean(c) for c in zip(*y)]
        Si = inv(S)
        T = []
        for r in y:
            e = [a - b for a, b in zip(r, mu)]
            T.append(dot(e, mv(Si, e)))
        return [{"n": m, "max_t2": max(T), "argmax_position": T.index(max(T)) + 1, "mean_t2": mean(T),
                 "signals": sum(t > 14.86 for t in T)}]
    if method == "lowry_multivariate_ewma_chart":
        mu, S = cov(x[:100])
        Si = inv(S)
        z = [0.0] * 4
        Qs = []
        for t, r in enumerate(x, 1):
            z = [0.2 * (a - m) + 0.8 * q for a, m, q in zip(r, mu, z)]
            Qs.append(dot(z, mv(Si, z)) / (0.2 / 1.8 * (1 - 0.8 ** (2 * t))))
        sig = [i + 1 for i, q in enumerate(Qs) if q > 14.0]
        return [{"first_signal": sig[0] if sig else 0, "signals": len(sig), "max_q": max(Qs), "final_q": Qs[-1]}]
    if method == "western_electric_zone_rules":
        y = bd
        c = mean(y)
        s = mean([abs(b - a) for a, b in zip(y, y[1:])]) / 1.128
        z = [(a - c) / s for a in y]
        out = []
        for rule, w, k, lim in ((1, 1, 1, 3), (2, 3, 2, 2), (3, 5, 4, 1), (4, 8, 8, 0)):
            if rule == 1:
                hit = [t + 1 for t in range(len(z)) if abs(z[t]) > 3]
            else:
                hit = [t + 1 for t in range(w - 1, len(z))
                       if sum(v > lim for v in z[t - w + 1:t + 1]) >= k
                       or sum(v < -lim for v in z[t - w + 1:t + 1]) >= k]
            out.append({"rule": rule, "signals": len(hit), "first_position": hit[0] if hit else 0})
        return out
    if method == "laney_p_prime_overdispersion_chart":
        g = {}
        for r in rows:
            if r["sex"] in ("male", "female"):
                g.setdefault((int(r["year"]), r["species"], r["island"]), []).append(r["sex"] == "male")
        keys = sorted(g)
        pb = sum(sum(v) for v in g.values()) / sum(len(v) for v in g.values())
        s = [sqrt(pb * (1 - pb) / len(g[k])) for k in keys]
        z = [(sum(g[k]) / len(g[k]) - pb) / a for k, a in zip(keys, s)]
        sz = mean([abs(b - a) for a, b in zip(z, z[1:])]) / 1.128
        return [{"year": k[0], "species": k[1], "island": k[2], "z_prime": v / sz, "upper": pb + 3 * a * sz,
                 "lower": pb - 3 * a * sz} for k, v, a in zip(keys, z, s)]
    if method == "foster_stuart_record_test":
        out = []
        for sp in SP:
            y = [r[3] for r in of(sp)]
            m = len(y)
            U = sum(y[t] > max(y[:t]) for t in range(1, m))
            L = sum(y[t] < min(y[:t]) for t in range(1, m))
            E = 2 * fsum(1 / t for t in range(2, m + 1))
            V = E - 4 * fsum(1 / t ** 2 for t in range(2, m + 1))
            out.append({"species": sp, "upper": U, "lower": L, "z_trend": (U - L) / sqrt(E),
                        "z_dispersion": (U + L - E) / sqrt(V)})
        return out
    if method == "rosner_generalized_esd":
        y = [r[0] for r in of("Chinstrap")]
        m = len(y)
        out = []
        for i in range(1, 6):
            mu, s = mean(y), sqrt(var(y))
            d = [abs(a - mu) for a in y]
            k = d.index(max(d))
            R = d[k] / s
            df = m - i - 1
            p = 1 - 0.05 / (2 * (m - i + 1))
            t = bisect(lambda q: t_cdf_pos(q, df) - p, 0.5, 8.0)
            lam = (m - i) * t / sqrt((df + t * t) * (m - i + 1))
            out.append({"step": i, "removed": y.pop(k), "r_stat": R, "critical": lam})
        k = max([o["step"] for o in out if o["r_stat"] > o["critical"]], default=0)
        for o in out:
            o["outliers"] = k
        return out
    if method == "mcintyre_ranked_set_sampling":
        m = n // 9
        got = [[], [], []]
        for c in range(m):
            for h in range(3):
                s = x[c * 9 + 3 * h:c * 9 + 3 * h + 3]
                got[h].append(sorted(s, key=lambda r: r[2])[h][3])
        est = mean([mean(g) for g in got])
        v = fsum(var(g) for g in got) / (9 * m)
        srs = var(bm[:9 * m]) / (3 * m)
        return [{"cycles": m, "estimate": est, "variance": v, "srs_variance": srs, "relative_precision": srs / v}]
    if method == "wilks_distribution_free_tolerance_interval":
        out = []
        for sp in SP:
            y = sorted(r[2] for r in of(sp))
            m = len(y)
            pmf = [comb(m, k) * 0.9 ** k * 0.1 ** (m - k) for k in range(m + 1)]
            conf = lambda r: fsum(pmf[:m - 2 * r + 1])
            r = max(r for r in range(1, m // 2 + 1) if conf(r) >= 0.95)
            out.append({"species": sp, "n": m, "r": r, "lower": y[r - 1], "upper": y[m - r], "confidence": conf(r)})
        return out
    if method == "clayton_copula_pseudo_likelihood":
        u = [a / (n + 1) for a in avg_rank(fl)]
        v = [a / (n + 1) for a in avg_rank(bm)]

        def score(t):
            tot = []
            for a, b in zip(u, v):
                A, B = a ** -t, b ** -t
                S = A + B - 1
                tot.append(1 / (1 + t) - log(a) - log(b) + log(S) / t ** 2 +
                           (2 + 1 / t) * (A * log(a) + B * log(b)) / S)
            return fsum(tot)
        t = bisect(score, 0.05, 30.0)
        ll = fsum(log(1 + t) - (1 + t) * log(a * b) - (2 + 1 / t) * log(a ** -t + b ** -t - 1) for a, b in zip(u, v))
        return [{"theta": t, "log_likelihood": ll, "lower_tail_dependence": 2 ** (-1 / t)}]
    if method == "frank_copula_kendall_inversion":
        s = 0
        for i in range(n):
            for j in range(i + 1, n):
                p = (bl[i] - bl[j]) * (fl[i] - fl[j])
                s += (p > 0) - (p < 0)
        tau = s / (n * (n - 1) / 2)

        def D1(t):
            m = 600
            h = t / m
            f = lambda q: q / (exp(q) - 1) if q else 1.0
            return fsum((1 if i in (0, m) else 4 if i % 2 else 2) * f(i * h) for i in range(m + 1)) * h / 3 / t
        th = bisect(lambda t: 1 - 4 / t * (1 - D1(t)) - tau, 0.1, 40.0)
        return [{"tau": tau, "theta": th}]
    if method == "genest_remillard_independence_cvm":
        U = [a / n for a in max_rank(bd)]
        V = [a / n for a in max_rank(fl)]
        a = fsum((1 - max(U[i], U[k])) * (1 - max(V[i], V[k])) for i in range(n) for k in range(n)) / n ** 2
        b = fsum((1 - p * p) * (1 - q * q) for p, q in zip(U, V)) / 4 * 2 / n
        return [{"n": n, "statistic": n * (a - b + 1 / 9)}]
    if method == "schweizer_wolff_sigma_dependence":
        R, S = max_rank(bd), max_rank(bm)
        g = [[0] * (n + 1) for _ in range(n + 1)]
        for a, b in zip(R, S):
            g[a][b] += 1
        prev = [0] * (n + 1)
        A = B = 0
        for i in range(1, n + 1):
            run = 0
            for j in range(1, n + 1):
                run += g[i][j]
                prev[j] += run
                d = prev[j] * n - i * j
                A += abs(d)
                B += d
        k = 12 / (n * n - 1) / (n * n)
        return [{"sigma": A * k, "rho": B * k}]
    if method == "lovell_proportionality_phi":
        z = []
        for r in x:
            v = [log(r[0]), log(r[1]), log(r[2]), log(r[3]) / 3]
            m = mean(v)
            z.append([a - m for a in v])
        c = [list(a) for a in zip(*z)]
        names = ["bill_length", "bill_depth", "flipper", "mass_root"]
        return [{"first": names[i], "second": names[j], "phi": var([a - b for a, b in zip(c[i], c[j])]) / var(c[i])}
                for i in range(4) for j in range(i + 1, 4)]
    if method == "titterington_multiplicative_d_optimal_design":
        v = sorted(set(fl))
        f = [[1.0, q, q * q] for q in (2 * (a - v[0]) / (v[-1] - v[0]) - 1 for a in v)]
        w = [1 / len(v)] * len(v)

        def info():
            return [[fsum(a * r[i] * r[j] for a, r in zip(w, f)) for j in range(3)] for i in range(3)]
        for it in range(201):
            M3 = info()
            Mi = inv(M3)
            d = [dot(r, mv(Mi, r)) for r in f]
            if it < 200:
                w = [a * b / 3 for a, b in zip(w, d)]
        a, b, c = M3
        det = (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
               + a[2] * (b[0] * c[1] - b[1] * c[0]))
        return [{"candidates": len(v), "log_det": log(det), "max_variance": max(d), "weight_min_point": w[0],
                 "weight_max_point": w[-1]}]
    if method == "kennard_stone_calibration_selection":
        st = [(mean(c), sqrt(var(c))) for c in cols]
        z = [[(a - m) / s for a, (m, s) in zip(r, st)] for r in x]
        d2 = lambda i, j: fsum((a - b) ** 2 for a, b in zip(z[i], z[j]))
        D = [[d2(i, j) for j in range(n)] for i in range(n)]
        best, pair = -1, None
        for i in range(n):
            for j in range(i + 1, n):
                if D[i][j] > best + 1e-10:
                    best, pair = D[i][j], (i, j)
        sel = list(pair)
        dist = [sqrt(best)] * 2
        mn = [min(D[i][sel[0]], D[i][sel[1]]) for i in range(n)]
        while len(sel) < 8:
            top, k = -1, None
            for i in range(n):
                if i not in sel and mn[i] > top + 1e-10:
                    top, k = mn[i], i
            sel.append(k)
            dist.append(sqrt(top))
            mn = [min(mn[i], D[i][k]) for i in range(n)]
        return [{"order": o + 1, "position": i + 1, "distance": d} for o, (i, d) in enumerate(zip(sel, dist))]
    if method == "rao_canonical_discriminant_roots":
        mu = [mean(c) for c in cols]
        W = [[0.0] * 4 for _ in range(4)]
        B = [[0.0] * 4 for _ in range(4)]
        for sp in SP:
            y = of(sp)
            m, s = scatter(y)
            for i in range(4):
                for j in range(4):
                    W[i][j] += s[i][j]
                    B[i][j] += len(y) * (m[i] - mu[i]) * (m[j] - mu[j])
        Wi = inv(W)
        A = [[fsum(Wi[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
        t = fsum(A[i][i] for i in range(4))
        t2 = fsum(A[i][j] * A[j][i] for i in range(4) for j in range(4))
        det = (t * t - t2) / 2
        l1 = (t + sqrt(t * t - 4 * det)) / 2
        ls = [l1, det / l1]
        return [{"root": i + 1, "eigenvalue": v, "canonical_correlation": sqrt(v / (1 + v)), "proportion": v / t}
                for i, v in enumerate(ls)]
    if method == "anderson_bahadur_minimax_discriminant":
        m1, S1 = cov(of("Adelie"))
        m2, S2 = cov(of("Chinstrap"))
        dm = [b - a for a, b in zip(m1, m2)]

        def w_of(t):
            return solve([[t * a + (1 - t) * b for a, b in zip(r, s)] for r, s in zip(S1, S2)], dm)

        def gap(t):
            w = w_of(t)
            return t * sqrt(dot(w, mv(S1, w))) - (1 - t) * sqrt(dot(w, mv(S2, w)))
        t = bisect(gap, 1e-6, 1 - 1e-6)
        w = w_of(t)
        q = dot(w, mv(S1, w))
        return [{"t": t, "z": t * sqrt(q), "threshold": dot(w, m1) + t * q, "w_bill_length": w[0],
                 "w_bill_depth": w[1], "w_flipper": w[2], "w_mass": w[3]}]
    if method == "takeuchi_information_criterion":
        out = []
        for name, idx in (("A", [2]), ("B", [2, 0]), ("C", [2, 0, 1])):
            mu = [mean(cols[j]) for j in idx]
            X = [[1.0] + [r[j] - m for j, m in zip(idx, mu)] for r in x]
            p = len(X[0])
            G = [[fsum(r[i] * r[j] for r in X) for j in range(p)] for i in range(p)]
            b = solve(G, [fsum(r[i] * y for r, y in zip(X, bm)) for i in range(p)])
            e = [y - dot(r, b) for r, y in zip(X, bm)]
            s = fsum(a * a for a in e) / n
            Gi = inv(G)
            tr = fsum(a * a * dot(r, mv(Gi, r)) for a, r in zip(e, X)) / s
            tr += fsum((-0.5 / s + a * a / (2 * s * s)) ** 2 for a in e) / (n / (2 * s * s))
            ll = -n / 2 * (log(2 * 3.141592653589793 * s) + 1)
            out.append({"model": name, "log_likelihood": ll, "penalty_trace": tr, "tic": -2 * ll + 2 * tr})
        return out
    if method == "normalized_maximum_likelihood_stochastic_complexity":
        def part(rs):
            m = len(rs)
            nll = -fsum(c * log(c / m) for c in (sum(r["species"] == s for r in rs) for s in SP) if c)
            c2 = fsum(comb(m, h) * ((h / m) ** h) * (((m - h) / m) ** (m - h)) for h in range(m + 1))
            return nll, log(c2 + m)
        out = []
        for name, groups in (("pooled", [rows]), ("by_island", [[r for r in rows if r["island"] == i]
                                                               for i in sorted({r["island"] for r in rows})])):
            p = [part(g) for g in groups]
            a, b = fsum(v[0] for v in p), fsum(v[1] for v in p)
            out.append({"model": name, "negative_log_likelihood": a, "log_complexity": b,
                        "stochastic_complexity": a + b})
        return out
    if method == "taylor_power_law_variance_mean":
        g = {}
        for r in cc:
            g.setdefault((r["species"], r["island"], r["year"]), []).append(float(r["body_mass_g"]))
        a = [log(mean(v)) for v in g.values()]
        b = [log(var(v)) for v in g.values()]
        ma, mb = mean(a), mean(b)
        sxy = fsum((p - ma) * (q - mb) for p, q in zip(a, b))
        sxx = fsum((p - ma) ** 2 for p in a)
        syy = fsum((q - mb) ** 2 for q in b)
        return [{"groups": len(g), "exponent": sxy / sxx, "log_a": mb - sxy / sxx * ma,
                 "r_squared": sxy ** 2 / sxx / syy}]
    raise KeyError(method)
