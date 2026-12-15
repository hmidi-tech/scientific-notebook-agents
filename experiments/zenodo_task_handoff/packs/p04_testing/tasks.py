"""Inference on samples and groups for the Auto MPG data."""
from math import comb, erfc, exp, fsum, lgamma, log, sqrt
from statistics import NormalDist, median

CASES = {}
INPUTS = {}
_F = {}

PRE = ("Use all rows of the data. Origin codes: 1 = USA, 2 = Europe, 3 = Japan; yr is the model year; "
       "cyl is the cylinder count. ")
MID = "Ranks are ascending from 1 and tied values receive the average (mid) rank. "


def case(name, question, why):
    CASES[name] = {"data": "autompg", "question": PRE + question, "why": why}


def col(rows, c, **f):
    return [float(r[c]) for r in rows if all(int(r[k]) == v for k, v in f.items())]


def mean(x):
    return fsum(x) / len(x)


def ss(x):
    m = mean(x)
    return fsum((v - m) ** 2 for v in x)


def var(x):
    return ss(x) / (len(x) - 1)


def ranks(v):
    s = sorted(v)
    first, last = {}, {}
    for i, a in enumerate(s, 1):
        first.setdefault(a, i)
        last[a] = i
    return [(first[a] + last[a]) / 2 for a in v]


def ties(v):
    c = {}
    for a in v:
        c[a] = c.get(a, 0) + 1
    return list(c.values())


def betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 / (1 - qab * x / qap)
    h = d
    for m in range(1, 1000):
        for aa in (m * (b - m) * x / ((qam + 2 * m) * (a + 2 * m)),
                   -(a + m) * (qab + m) * x / ((a + 2 * m) * (qap + 2 * m))):
            d = 1 / (1 + aa * d)
            c = 1 + aa / c
            h *= d * c
        if abs(d * c - 1) < 1e-16:
            break
    return h


def ibeta(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    f = exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return f * betacf(a, b, x) / a
    return 1 - f * betacf(b, a, 1 - x) / b


def bisect(fn, lo, hi):
    flo = fn(lo)
    for _ in range(100):
        m = (lo + hi) / 2
        if (fn(m) > 0) == (flo > 0):
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def tq(p, df):
    return bisect(lambda t: 1 - 0.5 * ibeta(df / 2, 0.5, df / (df + t * t)) - p, 0.0, 100.0)


def chi2sf(x, k):
    a, z = k / 2, x / 2
    term = total = 1 / a
    for n in range(1, 2000):
        term *= z / (a + n)
        total += term
    return 1 - total * exp(-z + a * log(z) - lgamma(a))


def two_p(z):
    return erfc(abs(z) / sqrt(2))


def reference(method, rows):
    return _F[method](rows)


def brunner_munzel(rows):
    x, y = col(rows, "accel", origin=2), col(rows, "accel", origin=3)
    n, m = len(x), len(y)
    r = ranks(x + y)
    rx, ry, ix, iy = r[:n], r[n:], ranks(x), ranks(y)
    mx, my = mean(rx), mean(ry)
    sx = fsum((a - b - mx + (n + 1) / 2) ** 2 for a, b in zip(rx, ix)) / (n - 1)
    sy = fsum((a - b - my + (m + 1) / 2) ** 2 for a, b in zip(ry, iy)) / (m - 1)
    p = (my - (m + 1) / 2) / n
    N = n + m
    w = n * m * (my - mx) / (N * sqrt(n * sx + m * sy))
    df = (n * sx + m * sy) ** 2 / ((n * sx) ** 2 / (n - 1) + (m * sy) ** 2 / (m - 1))
    se = sqrt(sx / (n * m * m) + sy / (m * n * n))
    q = tq(0.975, df)
    return [{"relative_effect": p, "statistic": w, "df": df, "ci_low": p - q * se, "ci_high": p + q * se}]


case("brunner_munzel_relative_effect",
     "Brunner-Munzel analysis of accel: sample X = Europe (n values), sample Y = Japan (m values). " + MID +
     "Let R be ranks in the pooled sample, I ranks within each sample, Rx_bar and Ry_bar the mean pooled ranks. "
     "S_X^2 = sum over X of (R - I - Rx_bar + (n+1)/2)^2 / (n-1), and S_Y^2 likewise with m. "
     "relative_effect = P(X<Y)+0.5P(X=Y) = (Ry_bar - (m+1)/2)/n. statistic = n*m*(Ry_bar - Rx_bar)/((n+m)*sqrt(n*S_X^2 + m*S_Y^2)). "
     "df = (n S_X^2 + m S_Y^2)^2 / ((n S_X^2)^2/(n-1) + (m S_Y^2)^2/(m-1)). 95% interval: relative_effect -/+ t_{0.975,df}*"
     "sqrt(S_X^2/(n*m^2) + S_Y^2/(m*n^2)), not truncated. Output one row with numbers relative_effect, statistic, df, ci_low, ci_high.",
     "Rank-based comparison valid under unequal variances (nonparametric Behrens-Fisher problem).")
_F["brunner_munzel_relative_effect"] = brunner_munzel


def jt(rows):
    g = [col(rows, "accel", origin=o) for o in (1, 2, 3)]
    J = 0.0
    for i in range(3):
        for j in range(i + 1, 3):
            J += fsum(1.0 if b > a else 0.5 if b == a else 0.0 for a in g[i] for b in g[j])
    allv = sum(g, [])
    N, n, t = len(allv), [len(a) for a in g], ties(allv)
    E = (N * N - sum(a * a for a in n)) / 4

    def f(a):
        return a * (a - 1) * (2 * a + 5)

    def h(a):
        return a * (a - 1) * (a - 2)

    def d(a):
        return a * (a - 1)

    V = ((f(N) - sum(map(f, n)) - sum(map(f, t))) / 72
         + sum(map(h, n)) * sum(map(h, t)) / (36 * h(N))
         + sum(map(d, n)) * sum(map(d, t)) / (8 * d(N)))
    return [{"j_statistic": J, "null_mean": E, "null_variance": V, "z": (J - E) / sqrt(V)}]


case("jonckheere_terpstra_ordered_alternative",
     "Jonckheere-Terpstra test of accel for the ordered alternative origin 1 <= 2 <= 3. J = sum over group pairs i<j of "
     "the number of pairs (a in group i, b in group j) with b>a, counting ties as 0.5. null_mean = (N^2 - sum n_i^2)/4. "
     "Use the tie-corrected null variance (Hollander-Wolfe): [f(N)-sum f(n_i)-sum f(t_j)]/72 + [sum h(n_i)][sum h(t_j)]/(36 h(N)) "
     "+ [sum d(n_i)][sum d(t_j)]/(8 d(N)), where f(a)=a(a-1)(2a+5), h(a)=a(a-1)(a-2), d(a)=a(a-1), t_j are pooled tie-group sizes. "
     "z = (J - mean)/sqrt(variance), no continuity correction. One row with numbers j_statistic, null_mean, null_variance, z.",
     "Tests a monotone ordering of several independent groups.")
_F["jonckheere_terpstra_ordered_alternative"] = jt


def mack_wolfe(rows):
    years = list(range(70, 83))
    g = [col(rows, "mpg", yr=y) for y in years]
    p = years.index(80)

    def U(a, b):
        return fsum(1.0 if y > x else 0.5 if y == x else 0.0 for x in a for y in b)

    A = fsum(U(g[i], g[j]) for i in range(p + 1) for j in range(i + 1, p + 1))
    A += fsum(U(g[j], g[i]) for i in range(p, len(g)) for j in range(i + 1, len(g)))
    n = [len(a) for a in g]
    N1, N2, N, np_ = sum(n[:p + 1]), sum(n[p:]), sum(n), n[p]
    E = (N1 ** 2 + N2 ** 2 - sum(a * a for a in n) - np_ ** 2) / 4
    V = (2 * (N1 ** 3 + N2 ** 3) + 3 * (N1 ** 2 + N2 ** 2) - sum(a * a * (2 * a + 3) for a in n)
         - np_ ** 2 * (2 * np_ + 3) + 12 * np_ * N1 * N2 - 12 * np_ ** 2 * N) / 72
    return [{"a_p": A, "null_mean": E, "null_variance": V, "z": (A - E) / sqrt(V)}]


case("mack_wolfe_known_peak_umbrella",
     "Mack-Wolfe umbrella test of mpg across the 13 model years 70..82 with known peak at year 80. Let U(a,b) = number of "
     "pairs with the observation from year b larger than that from year a (ties 0.5). A_p = sum over years i<j<=80 of U(i,j) "
     "plus sum over years 80<=i<j of U(j,i). With N1 = number of cars in years 70..80, N2 = in years 80..82 (peak counted in both), "
     "np = cars in year 80, N all cars: null_mean = (N1^2+N2^2-sum n_i^2-np^2)/4; null_variance = [2(N1^3+N2^3)+3(N1^2+N2^2)"
     "-sum n_i^2(2n_i+3)-np^2(2np+3)+12 np N1 N2-12 np^2 N]/72 (no tie correction). z=(A_p-mean)/sqrt(variance). "
     "One row with numbers a_p, null_mean, null_variance, z.",
     "Tests an umbrella-shaped (rise then fall) ordered alternative.")
_F["mack_wolfe_known_peak_umbrella"] = mack_wolfe


def ab_scores(v):
    N = len(v)
    return [min(r, N + 1 - r) for r in range(1, N + 1)]


def tied_scores(v, base):
    order = sorted(range(len(v)), key=lambda i: v[i])
    sc = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j < len(v) and v[order[j]] == v[order[i]]:
            j += 1
        a = fsum(base[i:j]) / (j - i)
        for k in range(i, j):
            sc[order[k]] = a
        i = j
    return sc


def linear_rank(v, n, base):
    sc = tied_scores(v, base)
    N = len(v)
    T = fsum(sc[:n])
    E = n * mean(sc)
    V = n * (N - n) / (N * (N - 1)) * ss(sc)
    return T, E, V


def ansari(rows):
    x, y = col(rows, "accel", origin=2), col(rows, "accel", origin=3)
    mx, my = median(x), median(y)
    v = [round(a - mx, 6) for a in x] + [round(a - my, 6) for a in y]
    T, E, V = linear_rank(v, len(x), ab_scores(v))
    return [{"ab_statistic": T, "null_mean": E, "null_variance": V, "z": (T - E) / sqrt(V)}]


case("ansari_bradley_dispersion",
     "Ansari-Bradley test of equal scale for accel, Europe versus Japan. First subtract each group's own median and round the "
     "deviations to 6 decimals. Sort the pooled N deviations; position r gets score min(r, N+1-r); tied deviations share the "
     "average score of their positions. ab_statistic = sum of Europe scores. Use the exact conditional permutation moments: "
     "null_mean = n*mean(all scores), null_variance = n(N-n)/(N(N-1))*sum (score - mean)^2, n = Europe count. "
     "z = (statistic-mean)/sqrt(variance). One row with numbers ab_statistic, null_mean, null_variance, z.",
     "Rank test of scale using end-inward scores.")
_F["ansari_bradley_dispersion"] = ansari


def fligner(rows):
    g = [col(rows, "accel", origin=o) for o in (1, 2, 3)]
    z, sizes = [], []
    for a in g:
        m = median(a)
        z += [round(abs(v - m), 6) for v in a]
        sizes.append(len(a))
    N = len(z)
    s = [NormalDist().inv_cdf(0.5 + r / (2 * (N + 1))) for r in ranks(z)]
    am = mean(s)
    i, num, out = 0, [], []
    for o, n in zip((1, 2, 3), sizes):
        mj = mean(s[i:i + n])
        i += n
        num.append(n * (mj - am) ** 2)
        out.append(mj)
    X = fsum(num) / var(s)
    return [{"origin": o, "mean_score": m, "chi_square": X, "p_value": chi2sf(X, 2)} for o, m in zip((1, 2, 3), out)]


case("fligner_killeen_median_normal_scores",
     "Fligner-Killeen (median-centred) test of homogeneity of accel variance across the three origins. z = |accel - origin median| "
     "rounded to 6 decimals; rank all N values of z together. " + MID + "Normal score a = Phi^-1(0.5 + rank/(2(N+1))). "
     "chi_square = sum_j n_j (mean_j - overall mean)^2 / s^2, s^2 the sample variance (N-1) of all scores; p from chi-square with "
     "2 df. Three rows ordered by origin with integer origin and numbers mean_score, chi_square, p_value (last two repeated).",
     "Robust normal-score test of equal dispersion.")
_F["fligner_killeen_median_normal_scores"] = fligner


def conover(rows):
    g = [col(rows, "mpg", origin=o) for o in (1, 2, 3)]
    z, sizes = [], []
    for a in g:
        m = mean(a)
        z += [round(abs(v - m), 6) for v in a]
        sizes.append(len(a))
    N = len(z)
    s = [r * r for r in ranks(z)]
    Sbar = mean(s)
    D2 = (fsum(v * v for v in s) - N * Sbar ** 2) / (N - 1)
    i, S = 0, []
    for n in sizes:
        S.append(fsum(s[i:i + n]))
        i += n
    T = (fsum(a * a / n for a, n in zip(S, sizes)) - N * Sbar ** 2) / D2
    return [{"origin": o, "squared_rank_sum": a, "t_statistic": T} for o, a in zip((1, 2, 3), S)]


case("conover_squared_ranks_variance",
     "Conover squared-ranks test of equal variances of mpg across the three origins. U = |mpg - origin mean| rounded to 6 decimals; rank all U together. "
     + MID + "S_j = sum of squared ranks in origin j, Sbar = mean of all squared ranks, D^2 = (sum rank^4 - N Sbar^2)/(N-1), "
     "T = (sum S_j^2/n_j - N Sbar^2)/D^2. Three rows ordered by origin: integer origin, numbers squared_rank_sum, t_statistic "
     "(same T in each row).",
     "Distribution-free variance test on squared ranks of absolute deviations.")
_F["conover_squared_ranks_variance"] = conover


def lepage(rows):
    x, y = col(rows, "weight", origin=2), col(rows, "weight", origin=3)
    v, n = x + y, len(x)
    N = len(v)
    a = linear_rank(v, n, list(range(1, N + 1)))
    b = linear_rank(v, n, ab_scores(v))
    zw, za = (a[0] - a[1]) / sqrt(a[2]), (b[0] - b[1]) / sqrt(b[2])
    D = zw * zw + za * za
    return [{"z_wilcoxon": zw, "z_ansari": za, "lepage_d": D, "p_value": exp(-D / 2)}]


case("lepage_location_scale",
     "Lepage joint location-scale test on weight, Europe (first sample, size n) versus Japan, without any centring. For the sorted "
     "pooled N values, position r has Wilcoxon score r and Ansari-Bradley score min(r,N+1-r); tied values share the average "
     "score of their positions (separately for each score type). For each score type, z = (Europe score sum - n*mean score)/"
     "sqrt(n(N-n)/(N(N-1))*sum(score-mean)^2). lepage_d = z_wilcoxon^2 + z_ansari^2, p = chi-square(2) upper tail. One row with "
     "numbers z_wilcoxon, z_ansari, lepage_d, p_value.",
     "Combines location and scale rank statistics into one omnibus test.")
_F["lepage_location_scale"] = lepage


def bws(rows):
    x, y = col(rows, "hp", origin=2), col(rows, "hp", origin=3)
    n, m = len(x), len(y)
    r = ranks(x + y)
    def B(R, a, b):
        R = sorted(R)
        return fsum((v - (a + b) / a * i) ** 2 / (i / (a + 1) * (1 - i / (a + 1)) * b * (a + b) / a)
                    for i, v in enumerate(R, 1)) / a
    bx, by = B(r[:n], n, m), B(r[n:], m, n)
    return [{"b_europe": bx, "b_japan": by, "bws_statistic": (bx + by) / 2}]


case("baumgartner_weiss_schindler",
     "Baumgartner-Weiss-Schindler two-sample statistic for hp, Europe (n) versus Japan (m). " + MID + "Let R_(1)<=...<=R_(n) be "
     "the sorted pooled ranks of Europe. B_X = (1/n) sum_i (R_(i) - (n+m)/n * i)^2 / [ (i/(n+1)) (1 - i/(n+1)) m(n+m)/n ]. "
     "B_Y is the same for Japan with n and m exchanged. bws_statistic = (B_X+B_Y)/2. One row with numbers b_europe, b_japan, "
     "bws_statistic.",
     "Variance-weighted rank EDF statistic emphasising the tails.")
_F["baumgartner_weiss_schindler"] = bws


def adk(rows):
    g = [col(rows, "accel", origin=o) for o in (1, 2, 3)]
    allv = sorted(sum(g, []))
    N = len(allv)
    zs = sorted(set(allv))
    out = []
    for a in g:
        n = len(a)
        t = []
        for z in zs:
            lj = allv.count(z)
            B = sum(v < z for v in allv) + lj / 2
            M = sum(v < z for v in a) + a.count(z) / 2
            t.append(lj / N * (N * M - n * B) ** 2 / (B * (N - B) - N * lj / 4))
        out.append(fsum(t) / n)
    A = (N - 1) / N * fsum(out)
    return [{"origin": o, "group_component": c, "a2_akn": A} for o, c in zip((1, 2, 3), out)]


case("anderson_darling_k_sample_midrank",
     "Scholz-Stephens k-sample Anderson-Darling statistic (midrank version A2akN) comparing accel across the three origins. For each "
     "distinct pooled value z_j: l_j = pooled multiplicity, B_j = number of pooled values < z_j plus l_j/2, M_ij = number in group i "
     "< z_j plus half the number equal to z_j. group_component_i = (1/n_i) sum_j (l_j/N)(N M_ij - n_i B_j)^2/(B_j(N-B_j) - N l_j/4). "
     "a2_akn = (N-1)/N * sum_i group_component_i. Three rows ordered by origin: integer origin, numbers group_component, a2_akn "
     "(repeated).",
     "Omnibus EDF test that several samples share one distribution.")
_F["anderson_darling_k_sample_midrank"] = adk


def cliff(rows):
    x, y = col(rows, "accel", origin=2), col(rows, "accel", origin=1)
    n, m = len(x), len(y)
    D = [[(a > b) - (a < b) for b in y] for a in x]
    d = fsum(sum(r) for r in D) / (n * m)
    di = [sum(r) / m for r in D]
    dj = [sum(D[i][j] for i in range(n)) / n for j in range(m)]
    v = (m * m * fsum((a - d) ** 2 for a in di) + n * n * fsum((a - d) ** 2 for a in dj)
         - fsum((a - d) ** 2 for r in D for a in r)) / (n * m * (n - 1) * (m - 1))
    z = NormalDist().inv_cdf(0.975)
    root = z * sqrt(v) * sqrt((1 - d * d) ** 2 + z * z * v)
    den = 1 - d * d + z * z * v
    return [{"delta": d, "variance": v, "ci_low": (d - d ** 3 - root) / den, "ci_high": (d - d ** 3 + root) / den}]


case("cliff_delta_asymmetric_interval",
     "Cliff's delta for accel, Europe (x, n) versus USA (y, m), with Cliff's asymmetric 95% interval. d_ij = sign(x_i - y_j), "
     "delta = mean of d_ij. Unbiased variance estimate: [m^2 sum_i (d_i. - delta)^2 + n^2 sum_j (d_.j - delta)^2 - sum_ij "
     "(d_ij - delta)^2] / [n m (n-1)(m-1)], where d_i. and d_.j are row and column means. With z = Phi^-1(0.975), v = variance: "
     "limits = [delta - delta^3 -/+ z sqrt(v) sqrt((1-delta^2)^2 + z^2 v)] / (1 - delta^2 + z^2 v). One row with numbers delta, "
     "variance, ci_low, ci_high.",
     "Ordinal effect size with a boundary-respecting interval.")
_F["cliff_delta_asymmetric_interval"] = cliff


def ncf(rows):
    g = [col(rows, "accel", origin=o) for o in (1, 2, 3)]
    N, k = sum(map(len, g)), 3
    gm = mean(sum(g, []))
    ssb = fsum(len(a) * (mean(a) - gm) ** 2 for a in g)
    ssw = fsum(ss(a) for a in g)
    d1, d2 = k - 1, N - k
    F = ssb / d1 / (ssw / d2)
    x = d1 * F / (d1 * F + d2)
    vals = [ibeta(d1 / 2 + j, d2 / 2, x) for j in range(200)]

    def cdf(lam):
        h = lam / 2
        if h == 0:
            return vals[0]
        return fsum(exp(-h + j * log(h) - lgamma(j + 1)) * v for j, v in enumerate(vals))
    lo = bisect(lambda l: cdf(l) - 0.975, 0.0, 200.0)
    hi = bisect(lambda l: cdf(l) - 0.025, 0.0, 200.0)
    return [{"f_statistic": F, "eta_squared": ssb / (ssb + ssw), "lambda_low": lo, "lambda_high": hi,
             "eta_low": lo / (lo + N), "eta_high": hi / (hi + N)}]


case("noncentral_f_eta_squared_interval",
     "One-way ANOVA effect size of accel across the three origins with a 95% confidence interval by inverting the noncentral F "
     "distribution (df1=2, df2=N-3). eta_squared = SS_between/SS_total. lambda_low solves P(F'(df1,df2,lambda) <= F_obs) = 0.975 and "
     "lambda_high solves it = 0.025 (solve to full precision). Convert eta = lambda/(lambda+N). One row with numbers f_statistic, "
     "eta_squared, lambda_low, lambda_high, eta_low, eta_high.",
     "Exact noncentrality-inversion interval for a variance-explained effect size.")
_F["noncentral_f_eta_squared_interval"] = ncf


def yuen(rows):
    def stats(a):
        a = sorted(a)
        n = len(a)
        g = int(0.2 * n)
        h = n - 2 * g
        w = [min(max(v, a[g]), a[n - g - 1]) for v in a]
        return mean(a[g:n - g]), ss(w) / (h * (h - 1)), h
    a, b = stats(col(rows, "accel", origin=2)), stats(col(rows, "accel", origin=3))
    se2 = a[1] + b[1]
    df = se2 ** 2 / (a[1] ** 2 / (a[2] - 1) + b[1] ** 2 / (b[2] - 1))
    diff = a[0] - b[0]
    q = tq(0.975, df)
    return [{"trimmed_difference": diff, "t_statistic": diff / sqrt(se2), "df": df,
             "ci_low": diff - q * sqrt(se2), "ci_high": diff + q * sqrt(se2)}]


case("yuen_trimmed_mean_welch",
     "Yuen's test for accel, Europe minus Japan, with 20% trimming: g = floor(0.2 n) values removed from each tail, h = n-2g. "
     "Winsorize by clamping to the (g+1)th smallest and (g+1)th largest values; d = sum of squared deviations of winsorized values "
     "from their mean / (h(h-1)). t = difference of trimmed means / sqrt(d1+d2); df = (d1+d2)^2/(d1^2/(h1-1)+d2^2/(h2-1)); "
     "95% interval difference -/+ t_{0.975,df} sqrt(d1+d2). One row with numbers trimmed_difference, t_statistic, df, ci_low, ci_high.",
     "Robust heteroscedastic comparison of trimmed means.")
_F["yuen_trimmed_mean_welch"] = yuen


def ag(rows):
    g = [col(rows, "accel", origin=o) for o in (1, 2, 3)]
    se2 = [var(a) / len(a) for a in g]
    w = [1 / s for s in se2]
    w = [a / fsum(w) for a in w]
    mu = fsum(a * mean(b) for a, b in zip(w, g))
    out = []
    for o, a, s in zip((1, 2, 3), g, se2):
        v = len(a) - 1
        t = (mean(a) - mu) / sqrt(s)
        A = v - 0.5
        b = 48 * A * A
        c = sqrt(A * log(1 + t * t / v))
        z = c + (c ** 3 + 3 * c) / b - (4 * c ** 7 + 33 * c ** 5 + 240 * c ** 3 + 855 * c) / (10 * b * b + 8 * b * c ** 4 + 1000 * b)
        out.append((o, t, z if t >= 0 else -z))
    A = fsum(z * z for _, _, z in out)
    return [{"origin": o, "t": t, "z": z, "statistic": A} for o, t, z in out]


case("alexander_govern_heteroscedastic_anova",
     "Alexander-Govern test of equal mean accel across origins. s_j = sd/sqrt(n_j) (sd with n-1); weights proportional to 1/s_j^2, "
     "summing to 1; mu = weighted mean of group means; t_j = (mean_j - mu)/s_j; v=n_j-1, a=v-0.5, b=48a^2, c=sqrt(a ln(1+t_j^2/v)); "
     "z = c + (c^3+3c)/b - (4c^7+33c^5+240c^3+855c)/(10b^2+8bc^4+1000b), then give z the sign of t_j. statistic = sum z^2. "
     " Three rows ordered by origin: integer origin, numbers t, z, statistic.",
     "Normalising-transformation ANOVA for unequal variances.")
_F["alexander_govern_heteroscedastic_anova"] = ag


def dunn(rows):
    g = [col(rows, "accel", origin=o) for o in (1, 2, 3)]
    allv = sum(g, [])
    N = len(allv)
    r = ranks(allv)
    i, mr = 0, []
    for a in g:
        mr.append(mean(r[i:i + len(a)]))
        i += len(a)
    base = N * (N + 1) / 12 - sum(t ** 3 - t for t in ties(allv)) / (12 * (N - 1))
    res = []
    for a, b in ((0, 1), (0, 2), (1, 2)):
        z = (mr[a] - mr[b]) / sqrt(base * (1 / len(g[a]) + 1 / len(g[b])))
        res.append({"origin_a": a + 1, "origin_b": b + 1, "z": z, "p_raw": two_p(z)})
    order = sorted(range(3), key=lambda k: res[k]["p_raw"])
    run = 0.0
    for pos, k in enumerate(order):
        run = max(run, min(1.0, (3 - pos) * res[k]["p_raw"]))
        res[k]["p_holm"] = run
    return res


case("dunn_rank_pairwise_holm",
     "Dunn's post-hoc comparisons of accel between origins after pooled ranking. " + MID + "z = (mean rank a - mean rank b)/"
     "sqrt([N(N+1)/12 - sum(t^3-t)/(12(N-1))](1/n_a+1/n_b)); two-sided normal p_raw; Holm step-down adjustment over the three pairs "
     "(monotone, capped at 1) gives p_holm. Rows ordered (1,2),(1,3),(2,3): integers origin_a, origin_b; numbers z, p_raw, p_holm.",
     "Rank-based multiple comparisons using the Kruskal-Wallis ranking.")
_F["dunn_rank_pairwise_holm"] = dunn


def blocks(rows):
    return [[round(median(col(rows, "accel", yr=y, origin=o)), 6) for o in (1, 2, 3)] for y in range(70, 83)]


def quade(rows):
    B = blocks(rows)
    b, k = len(B), 3
    Q = ranks([round(max(r) - min(r), 6) for r in B])
    S = [[q * (v - (k + 1) / 2) for v in ranks(r)] for q, r in zip(Q, B)]
    Sj = [fsum(r[j] for r in S) for j in range(k)]
    A = fsum(v * v for r in S for v in r)
    Bs = fsum(v * v for v in Sj) / b
    T = (b - 1) * Bs / (A - Bs)
    d1, d2 = k - 1, (b - 1) * (k - 1)
    p = ibeta(d2 / 2, d1 / 2, d2 / (d2 + d1 * T))
    return [{"origin": j + 1, "weighted_rank_sum": Sj[j], "f_statistic": T, "p_value": p} for j in range(k)]


case("quade_weighted_block_ranks",
     "Quade test with model years 70..82 as blocks and the three origins as treatments; each cell value is the median accel for that "
     "year and origin (rounded to 6 decimals). Rank the block ranges (max-min of the three cells, rounded to 6 decimals) giving Q_i; rank cells within each "
     "block r_ij (average ranks for ties in both). S_ij = Q_i (r_ij - 2); S_j = sum_i S_ij; A = sum S_ij^2; B = sum_j S_j^2 / b; "
     "F = (b-1)B/(A-B), p from F(2, 2(b-1)). Three rows ordered by origin: integer origin, numbers weighted_rank_sum, f_statistic, "
     "p_value.",
     "Randomized-block rank test weighting blocks by their spread.")
_F["quade_weighted_block_ranks"] = quade


def hommel(rows):
    ps = []
    for y in range(70, 82):
        a, b = col(rows, "accel", yr=y), col(rows, "accel", yr=y + 1)
        T, E, V = linear_rank(a + b, len(a), list(range(1, len(a) + len(b) + 1)))
        ps.append((y, two_p((T - E) / sqrt(V))))
    p = [v for _, v in ps]
    n = len(p)
    order = sorted(range(n), key=lambda i: p[i])
    s = [p[i] for i in order]
    q = [min(n * s[i] / (i + 1) for i in range(n))] * n
    pa = q[:]
    for m in range(n - 1, 1, -1):
        low = n - m + 1
        q1 = min(m * s[n - m + 1 + j] / (j + 2) for j in range(m - 1))
        for i in range(low):
            q[i] = min(m * s[i], q1)
        for i in range(low, n):
            q[i] = q[low - 1]
        pa = [max(a, b) for a, b in zip(pa, q)]
    adj = [0.0] * n
    for k, i in enumerate(order):
        adj[i] = min(1.0, max(pa[k], s[k]))
    return [{"year_from": y, "p_raw": v, "p_hommel": a} for (y, v), a in zip(ps, adj)]


case("hommel_closed_testing_adjustment",
     "For each pair of consecutive model years (y, y+1), y=70..81, compute a two-sided Wilcoxon rank-sum normal-approximation p-value "
     "for accel (pooled midranks; z = (W - n*mean rank)/sqrt(n(N-n)/(N(N-1))*sum(rank-mean rank)^2), W = rank sum of year y; no "
     "continuity correction). Adjust the 12 p-values with Hommel's (1988) closed-testing procedure based on Simes tests (as R "
     "p.adjust method 'hommel'). 12 rows ordered by year: integer year_from, numbers p_raw, p_hommel.",
     "Familywise control via closed Simes tests, more powerful than Hochberg.")
_F["hommel_closed_testing_adjustment"] = hommel


def pitman(rows):
    x, y = col(rows, "mpg", cyl=3), col(rows, "mpg", cyl=5)
    ints = [round(v * 10) for v in x + y]
    n, N, tot = len(x), len(ints), sum(ints)
    layers = [[] for _ in range(n + 1)]
    layers[0] = [0]
    for v in ints:
        for k in range(n, 0, -1):
            layers[k] += [s + v for s in layers[k - 1]]
    sums = layers[n]
    obs = abs(N * sum(ints[:n]) - n * tot)
    ext = sum(abs(N * s - n * tot) >= obs for s in sums)
    return [{"mean_difference": mean(x) - mean(y), "n_assignments": comb(N, n), "n_extreme": ext,
             "p_value": ext / comb(N, n)}]


case("fisher_pitman_exact_permutation",
     "Exact Fisher-Pitman permutation test of mpg: 3-cylinder cars versus 5-cylinder cars. Enumerate every assignment of the pooled "
     "values to a group of the 3-cylinder size (positions distinct even if values repeat). Two-sided: an assignment is extreme if "
     "|difference of means| >= observed |difference| (equality counts; compare exactly, mpg has one decimal). One row: number "
     "mean_difference (3-cyl minus 5-cyl), integers n_assignments, n_extreme, number p_value.",
     "Exact randomization inference on raw values.")
_F["fisher_pitman_exact_permutation"] = pitman


def sf(rows):
    out = []
    for o in (1, 2, 3):
        x = sorted(col(rows, "accel", origin=o))
        n = len(x)
        m = [NormalDist().inv_cdf((i - 0.375) / (n + 0.25)) for i in range(1, n + 1)]
        mx, mm = mean(x), mean(m)
        W = fsum((a - mx) * (b - mm) for a, b in zip(x, m)) ** 2 / (ss(x) * ss(m))
        u = log(n)
        v = log(u)
        mu = -1.2725 + 1.0521 * (v - u)
        sg = 1.0308 - 0.26758 * (v + 2 / u)
        z = (log(1 - W) - mu) / sg
        out.append({"origin": o, "w_prime": W, "z": z, "p_value": 0.5 * erfc(z / sqrt(2))})
    return out


case("shapiro_francia_royston_normality",
     "Shapiro-Francia normality test of accel within each origin. m_i = Phi^-1((i-0.375)/(n+0.25)); W' = squared Pearson correlation "
     "between sorted data and m. Royston (1993): u=ln n, v=ln u, mu=-1.2725+1.0521(v-u), sigma=1.0308-0.26758(v+2/u), "
     "z=(ln(1-W')-mu)/sigma, p = upper normal tail. Three rows ordered by origin: integer origin, numbers w_prime, z, p_value.",
     "Correlation-type normality test based on Blom scores.")
_F["shapiro_francia_royston_normality"] = sf


def k2(rows):
    x = col(rows, "accel")
    n = len(x)
    m = mean(x)
    m2, m3, m4 = (fsum((v - m) ** p for v in x) / n for p in (2, 3, 4))
    b1, b2 = m3 / m2 ** 1.5, m4 / m2 ** 2
    y = b1 * sqrt((n + 1) * (n + 3) / (6 * (n - 2)))
    beta = 3 * (n * n + 27 * n - 70) * (n + 1) * (n + 3) / ((n - 2) * (n + 5) * (n + 7) * (n + 9))
    W2 = -1 + sqrt(2 * (beta - 1))
    d = 1 / sqrt(log(sqrt(W2)))
    a = sqrt(2 / (W2 - 1))
    z1 = d * log(y / a + sqrt((y / a) ** 2 + 1))
    E = 3 * (n - 1) / (n + 1)
    V = 24 * n * (n - 2) * (n - 3) / ((n + 1) ** 2 * (n + 3) * (n + 5))
    s = (b2 - E) / sqrt(V)
    sb = 6 * (n * n - 5 * n + 2) / ((n + 7) * (n + 9)) * sqrt(6 * (n + 3) * (n + 5) / (n * (n - 2) * (n - 3)))
    A = 6 + 8 / sb * (2 / sb + sqrt(1 + 4 / sb ** 2))
    t = (1 - 2 / A) / (1 + s * sqrt(2 / (A - 4)))
    z2 = (1 - 2 / (9 * A) - t ** (1 / 3)) / sqrt(2 / (9 * A))
    K = z1 ** 2 + z2 ** 2
    return [{"skewness": b1, "kurtosis": b2, "z_skew": z1, "z_kurtosis": z2, "k_squared": K, "p_value": exp(-K / 2)}]


case("dagostino_pearson_omnibus_normality",
     "D'Agostino-Pearson K^2 omnibus normality test on accel (all cars). skewness = m3/m2^1.5 and kurtosis = m4/m2^2 (central "
     "moments with divisor n; kurtosis not excess). z_skew by D'Agostino's (1970) Johnson SU transformation; z_kurtosis by the "
     "Anscombe-Glynn (1983) cube-root transformation (as in the standard skewtest/kurtosistest). k_squared = z_skew^2+z_kurtosis^2, "
     "p from chi-square(2). One row with numbers skewness, kurtosis, z_skew, z_kurtosis, k_squared, p_value.",
     "Combines transformed third and fourth moments.")
_F["dagostino_pearson_omnibus_normality"] = k2


def pwm(x):
    x = sorted(x)
    n = len(x)
    return [fsum(comb(i, r) / comb(n - 1, r) * v for i, v in enumerate(x)) / n for r in range(4)]


def gev(rows):
    b = pwm(col(rows, "accel"))
    l1, l2 = b[0], 2 * b[1] - b[0]
    t3 = (6 * b[2] - 6 * b[1] + b[0]) / l2
    k = bisect(lambda k: 2 * (1 - 3 ** -k) / (1 - 2 ** -k) - 3 - t3, 1e-6, 1.0) if t3 < 2 * log(3) / log(2) - 3 else \
        bisect(lambda k: 2 * (1 - 3 ** -k) / (1 - 2 ** -k) - 3 - t3, -0.9, -1e-6)
    G = exp(lgamma(1 + k))
    a = l2 * k / ((1 - 2 ** -k) * G)
    xi = l1 - a * (1 - G) / k
    q = xi + a / k * (1 - (-log(0.99)) ** k)
    return [{"l1": l1, "l2": l2, "t3": t3, "shape_k": k, "scale": a, "location": xi, "quantile_99": q}]


case("gev_l_moment_fit",
     "Fit a generalized extreme value distribution to accel (all cars) by the method of L-moments (Hosking), with CDF "
     "F(x)=exp(-(1-k(x-xi)/alpha)^(1/k)). Use unbiased probability weighted moments b_r = (1/n) sum_i C(i-1,r)/C(n-1,r) x_(i); "
     "l1=b0, l2=2b1-b0, l3=6b2-6b1+b0, t3=l3/l2. Solve 2(1-3^-k)/(1-2^-k) - 3 = t3 exactly (root find, not the polynomial "
     "approximation). alpha = l2 k/((1-2^-k) Gamma(1+k)), xi = l1 - alpha(1-Gamma(1+k))/k; quantile_99 = xi + alpha/k (1-(-ln 0.99)^k). "
     "One row with numbers l1, l2, t3, shape_k, scale, location, quantile_99.",
     "L-moment estimation of an extreme value distribution.")
_F["gev_l_moment_fit"] = gev


def tl(rows):
    x = sorted(col(rows, "hp"))
    n = len(x)

    def E(j, r):
        return fsum(comb(i, j - 1) * comb(n - 1 - i, r - j) / comb(n, r) * v for i, v in enumerate(x))
    l1 = E(2, 3)
    l2 = (E(3, 4) - E(2, 4)) / 2
    l3 = (E(4, 5) - 2 * E(3, 5) + E(2, 5)) / 3
    l4 = (E(5, 6) - 3 * E(4, 6) + 3 * E(3, 6) - E(2, 6)) / 4
    return [{"tl1": l1, "tl2": l2, "tl_skewness": l3 / l2, "tl_kurtosis": l4 / l2}]


case("trimmed_l_moments_tl11",
     "Elamir-Seheult trimmed L-moments TL(1,1) of hp (all cars), unbiased sample version. Let E(j,r) = sum_i C(i-1,j-1) C(n-i,r-j) "
     "x_(i) / C(n,r) (estimate of the expected j-th order statistic in samples of size r). tl1 = E(2,3); tl2 = (E(3,4)-E(2,4))/2; "
     "l3 = (E(4,5)-2E(3,5)+E(2,5))/3; l4 = (E(5,6)-3E(4,6)+3E(3,6)-E(2,6))/4. tl_skewness = l3/tl2, tl_kurtosis = l4/tl2. One row "
     "with numbers tl1, tl2, tl_skewness, tl_kurtosis.",
     "Outlier-resistant generalisation of L-moments.")
_F["trimmed_l_moments_tl11"] = tl


def pm(rows):
    g = [col(rows, "accel", yr=y) for y in range(70, 83)]
    y = [mean(a) for a in g]
    v = [var(a) / len(a) for a in g]
    k = len(g)

    def mu(t):
        w = [1 / (a + t) for a in v]
        return fsum(a * b for a, b in zip(w, y)) / fsum(w), w

    def Q(t):
        m, w = mu(t)
        return fsum(a * (b - m) ** 2 for a, b in zip(w, y)) - (k - 1)
    t = bisect(Q, 0.0, 100.0) if Q(0) > 0 else 0.0
    m, w = mu(t)
    return [{"tau_squared": t, "pooled_mean": m, "standard_error": sqrt(1 / fsum(w))}]


case("paule_mandel_between_year_variance",
     "Random-effects pooling of the 13 model-year mean accel values with within-year variances v_i = s_i^2/n_i. Paule-Mandel "
     "estimator: tau_squared >= 0 solves sum w_i (y_i - mu)^2 = k-1 with w_i = 1/(v_i+tau^2), mu = weighted mean (set 0 if the left "
     "side at 0 is <= k-1); solve to full precision. One row with numbers tau_squared, pooled_mean, standard_error = 1/sqrt(sum w_i).",
     "Moment-based empirical-Bayes heterogeneity estimator solved iteratively.")
_F["paule_mandel_between_year_variance"] = pm


def js(rows):
    g = {}
    for r in rows:
        g.setdefault(r["name"].split()[0], []).append(float(r["mpg"]))
    keys = sorted(k for k in g if len(g[k]) >= 15)
    y = [mean(g[k]) for k in keys]
    n = [len(g[k]) for k in keys]
    sp = fsum(ss(g[k]) for k in keys) / (sum(n) - len(keys))
    zb = fsum(a * b for a, b in zip(y, n)) / sum(n)
    S = fsum(b * (a - zb) ** 2 for a, b in zip(y, n)) / sp
    c = max(0.0, 1 - (len(keys) - 3) / S)
    return [{"make": k, "raw_mean": a, "shrunk_mean": zb + c * (a - zb), "shrinkage_factor": c} for k, a in zip(keys, y)]


case("james_stein_make_mean_shrinkage",
     "Positive-part James-Stein (Efron-Morris) shrinkage of mean mpg by make. make = first whitespace-separated token of name, "
     "exactly as written (no spelling corrections); keep makes with at least 15 cars (k makes). sigma^2 = pooled within-make "
     "variance of the kept makes (divisor total n - k). mu = precision-weighted grand mean sum n_i ybar_i / sum n_i. "
     "S = sum n_i (ybar_i - mu)^2 / sigma^2. c = max(0, 1 - (k-3)/S). shrunk_mean = mu + c (ybar_i - mu). Rows ordered by make "
     "alphabetically: string make, numbers raw_mean, shrunk_mean, shrinkage_factor.",
     "Empirical-Bayes shrinkage that dominates raw means in squared-error risk.")
_F["james_stein_make_mean_shrinkage"] = js


def hd(rows):
    out = []
    for q in (0.1, 0.5, 0.9):
        x = sorted(col(rows, "weight", origin=3))
        n = len(x)
        a, b = (n + 1) * q, (n + 1) * (1 - q)
        c = [ibeta(a, b, i / n) for i in range(n + 1)]
        out.append({"probability": q, "estimate": fsum((c[i + 1] - c[i]) * v for i, v in enumerate(x))})
    return out


case("harrell_davis_quantiles",
     "Harrell-Davis quantile estimates of weight for Japanese cars at p = 0.1, 0.5, 0.9: estimate = sum_i W_i x_(i), "
     "W_i = I_{i/n}(a,b) - I_{(i-1)/n}(a,b), I the regularized incomplete beta, a=(n+1)p, b=(n+1)(1-p). Three rows in increasing p: "
     "numbers probability, estimate.",
     "Smooth L-estimator of quantiles using all order statistics.")
_F["harrell_davis_quantiles"] = hd


def hs(rows):
    out = []
    for o in (1, 2, 3):
        x = sorted(col(rows, "mpg", origin=o))
        n = len(x)

        def cover(d):
            return 1 - 2 * sum(comb(n, i) for i in range(d)) / 2 ** n
        d = 1
        while cover(d + 1) >= 0.95:
            d += 1
        g0, g1 = cover(d), cover(d + 1)
        I = (g0 - 0.95) / (g0 - g1)
        lam = (n - d) * I / (d + (n - 2 * d) * I)
        out.append({"origin": o, "depth": d, "lambda": lam,
                    "ci_low": (1 - lam) * x[d - 1] + lam * x[d],
                    "ci_high": (1 - lam) * x[n - d] + lam * x[n - d - 1]})
    return out


case("hettmansperger_sheather_median_interval",
     "95% confidence interval for the median mpg of each origin by Hettmansperger-Sheather interpolation. The interval "
     "[x_(d), x_(n-d+1)] has coverage g_d = 1 - 2 P(Bin(n,0.5) <= d-1); take the largest d with g_d >= 0.95. "
     "I = (g_d - 0.95)/(g_d - g_{d+1}), lambda = (n-d)I/(d+(n-2d)I). ci_low = (1-lambda)x_(d)+lambda x_(d+1); "
     "ci_high = (1-lambda)x_(n-d+1)+lambda x_(n-d). Three rows ordered by origin: integers origin, depth (=d); numbers lambda, "
     "ci_low, ci_high.",
     "Nonlinear interpolation between exact binomial order-statistic intervals.")
_F["hettmansperger_sheather_median_interval"] = hs
