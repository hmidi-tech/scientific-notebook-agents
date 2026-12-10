"""Validate new inference methods on the pinned Iris, MPG and Anscombe tables."""

import argparse
from itertools import combinations
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT


FIELDS = ("sepal_length", "sepal_width", "petal_length", "petal_width")
TERMS = ("intercept", "weight", "hp")
IRIS = {
    "anderson_darling_fitted_normal": (
        20436, 5, "For each species and measurement, fit a normal CDF F with the sample mean and "
        "sample standard deviation, then compute the unadjusted Anderson–Darling statistic "
        "-n - sum_i (2i-1)[log F(x_i) + log(1-F(x_(n+1-i)))]/n using ascending observations "
        "and one-based i. Return species, feature and a_squared."),
    "double_centered_distance_dependence": (
        20435, 3, "For each species and pair of measurement columns, form their all-pairs absolute "
        "distance matrices. Double-center each matrix by subtracting row and column means then "
        "adding the grand mean. Return species, first, second and distance_correlation_squared "
        "as the Frobenius inner product of the centered matrices divided by their two Frobenius norms."),
    "oracle_approximating_covariance_shrinkage": (
        20435, 3, "Pool all flowers and estimate the four-measurement covariance using the OAS "
        "estimator with denominator n for the sample covariance S. Set p=4, mu=trace(S)/p, "
        "alpha=mean of all p*p squared entries of S and shrinkage=min(1,(alpha+mu^2)/"
        "((n+1)*(alpha-mu^2/p))). Return first, second, shrinkage and covariance for the "
        "upper triangle including its diagonal of (1-shrinkage)*S + shrinkage*mu*I."),
    "multivariate_pillai_trace": (
        20467, 3, "Compare the three species jointly using all four measurements in a one-way "
        "MANOVA. Compute unnormalized total scatter T about the grand centroid and between-species "
        "scatter H by summing n_g*(mean_g-grand_mean)*(mean_g-grand_mean)^T. Return one row with "
        "pillai_trace equal to trace(H * inverse(T))."),
    "full_covariance_quadratic_discriminant": (
        956, 5, "Train on the first, third, and other odd-numbered observations within each "
        "species in file order. Estimate each species' four-dimensional mean and full unbiased "
        "sample covariance S. Test on the remaining observations, selecting the class that "
        "minimizes log(det S) plus squared Mahalanobis distance to its mean, with equal prior "
        "probabilities and alphabetic tie-break. Return the complete 3-by-3 confusion matrix "
        "as actual, predicted and flowers in alphabetical pair order, including zero cells."),
    "paired_wilcoxon_signed_ranks": (
        20467, 3, "For each species take the paired differences sepal_length minus sepal_width. "
        "Subtract the input measurements in integer tenths of a centimeter, discard zero "
        "differences, rank remaining absolute differences with average ranks for ties, and "
        "sum ranks separately by sign. Return species, nonzero_pairs and smaller_rank_sum."),
    "median_centered_kernel_skewness": (
        20436, 5, "For each measurement within each species, form all pairs a,b with a at or "
        "below the sample median m and b at or above m, counting multiplicities. Evaluate the "
        "bounded median-centered skew kernel (a+b-2m)/(b-a), assigning zero if both equal m. "
        "Return species, feature and median_centered_kernel_skew (median across the kernels)."),
    "mardia_multivariate_kurtosis": (
        957, 0, "For each species compute the mean vector and the maximum-likelihood covariance "
        "with denominator n over all four features. Return species and kurtosis, the mean of "
        "the squared squared-Mahalanobis distances to that species' own mean."),
    "covariance_homogeneity_box_m": (
        957, 0, "Form the unbiased four-dimensional sample covariance S_g in each species. "
        "Let S_p be their pooled covariance weighted by n_g-1. Return one row with "
        "uncorrected_box_m = sum_g(n_g-1)*log(det S_p) - sum_g[(n_g-1)*log(det S_g)]."),
    "one_factor_correlation_tetrads": (
        20452, 3, "For each species compute the four-feature Pearson correlation matrix R. "
        "In the stated measurement-column order using one-based indices, form a=r12*r34, "
        "b=r13*r24 and c=r14*r23. Return species, first_minus_second=a-b and first_minus_third=a-c. "
        "These tetrad residuals test constraints of a single common factor with independent errors."),
}

MPG = {
    "pearson_contingency_independence": (
        20461, 3, "Build the full origin by cylinder-count table. Compute the uncorrected Pearson "
        "independence statistic by comparing each cell with its expected count from the margins. "
        "Return one row with chi_square and df."),
    "ridge_fuel_economy_calibration": (
        938, 0, "Predict MPG with weight, displ and accel. Standardize each predictor using its "
        "sample mean and sample standard deviation. Fit a new linear calibration minimizing squared "
        "prediction error summed over cars plus 12 times the sum of squared slopes, with an unpenalized "
        "intercept. Return term and coefficient in order intercept, weight, displ, accel."),
    "continuous_hinge_with_covariate": (
        938, 0, "For rows with known horsepower fit a continuous segmented OLS calibration "
        "of MPG against weight in thousands of pounds, horsepower in hundreds, and the hinge "
        "max(0, weight in thousands of pounds minus 3). Include an intercept. Return one row "
        "with slope_light and slope_heavy (the two weight slopes) and hp_coefficient."),
    "hc3_regression_sandwich": (
        936, 0, "Fit ordinary least squares MPG on an intercept and weight in thousands of pounds. "
        "Using residual e_i and diagonal hat leverage h_i, estimate HC3 covariance "
        "(X'X)^-1 X' diag((e_i/(1-h_i))^2) X (X'X)^-1. Return term, coefficient and hc3_se "
        "(square root of covariance diagonal) in intercept, weight order."),
    "gaussian_model_small_sample_aicc": (
        936, 0, "Using exactly the complete horsepower rows, compare four least-squares MPG "
        "models with intercepts: horsepower only, weight only, the two additive predictors, "
        "and the additive predictors plus their product. For each compute n log(SSE/n) + "
        "2k + 2k(k+1)/(n-k-1), counting residual variance among the k parameters. Return model "
        "and aicc_without_common_constant, with model keys horsepower, weight, weight_and_horsepower, "
        "weight_horsepower_interaction in that order."),
    "partial_correlation_residualization": (
        957, 0, "Calculate the partial Pearson correlation of weight and MPG controlling "
        "linearly for model year yr. Fit separate intercept-inclusive OLS regressions of "
        "weight and MPG on year then correlate the residuals. Return one row with partial_correlation."),
    "penalized_logistic_likelihood": (
        20461, 3, "Keep 4-cylinder and 8-cylinder cars with known horsepower. Fit a logistic "
        "model for 8 cylinders using an intercept, weight in thousands of pounds and horsepower "
        "in hundreds. Minimize the sum of Bernoulli negative log likelihoods plus half the sum "
        "of squared slopes, without penalizing the intercept. Return term and coefficient in "
        "order intercept, weight, hp."),
    "least_absolute_deviations_line": (
        20445, 3, "For 6-cylinder cars, fit the least-absolute-deviations model for MPG against "
        "weight in thousands of pounds with an intercept. Return one row with intercept, slope "
        "and sum_absolute_errors, the minimized sum of absolute residuals."),
    "weighted_least_squares_precision_model": (
        20461, 3, "Within each origin code fit a separate weighted least-squares MPG line with "
        "an intercept and weight in thousands of pounds. Use inverse squared weight per car "
        "as its observation weight, corresponding to a residual variance proportional to squared "
        "vehicle weight. Return origin (string), intercept and slope in origin-code order."),
    "stratified_mantel_haenszel_common_odds": (
        988, 0, "Stratify by model year and estimate the common Mantel–Haenszel odds ratio for MPG "
        "at least 24 comparing origin code 1 with other origins. In each stratum let a,b be high,low "
        "outcomes for origin 1 and c,d high,low for other origins. Return one row with "
        "common_mantel_haenszel_odds_ratio equal to sum(a*d/n)/sum(b*c/n) with n=a+b+c+d."),
    "white_auxiliary_lagrange_multiplier": (
        938, 0, "Use a primary OLS MPG fit with intercept and weight. Regress its squared "
        "residuals against an intercept, weight and weight squared. Return lm as sample size times "
        "the auxiliary R-squared and df as the number of non-intercept auxiliary predictors."),
}

QUARTET = {
    "deming_equal_error_calibration": (
        3373, 2, "For each Anscombe series fit a Deming calibration line (orthogonal regression "
        "with equal error variance on x and y). Return series, intercept and slope."),
    "local_tricube_regression": (
        3373, 2, "For every observed distinct x in each series fit a local linear model "
        "centered at that x. The distance to the seventh-nearest row is radius r. At distance "
        "d<r assign weight (1-(d/r)^3)^3; assign zero otherwise. At zero radius give weight one "
        "only to rows at x. When positively weighted rows have just one distinct x, return their "
        "weighted y mean. Return series, x and fitted ordered by series then numeric x."),
    "maximum_consensus_pairwise_lines": (
        3447, 14, "For each series examine lines through every pair of rows with differing x. "
        "Measure vertical errors. Treat absolute errors no larger than 0.35 (allow 1e-12 boundary "
        "tolerance) as inliers. Pick maximum inlier count, then smallest inlier SSE rounded to "
        "ten decimals, then lexicographically earliest pair. Return series, first_observation, "
        "second_observation, inliers and slope, with observations numbered one-based within each series."),
}


def terms(labels, values):
    return [{"term": name, "coefficient": float(value)} for name, value in zip(labels, values, strict=True)]


def iris_oracle(rows):
    import numpy as np
    from scipy import stats
    from scipy.spatial.distance import cdist
    from scipy.special import log_ndtr

    groups = {label: np.array([[float(row[field]) for field in FIELDS] for row in rows
                               if row["species"] == label])
              for label in sorted({row["species"] for row in rows})}
    labels = tuple(groups)
    n = sum(len(g) for g in groups.values())
    stacked = np.vstack(list(groups.values()))
    covariance = np.cov(stacked, rowvar=False, ddof=0)
    p = covariance.shape[0]
    trace = float(np.trace(covariance)) / p
    alpha = float(np.square(covariance).sum()) / p**2
    shrink = min(1., (alpha+trace**2)/((n+1)*(alpha-trace**2/p)))
    shrunk = (1-shrink)*covariance + shrink*trace*np.eye(p)
    stats_out = {name: [] for name in IRIS}
    stats_out["oracle_approximating_covariance_shrinkage"] = [
        {"first": FIELDS[i], "second": FIELDS[j], "shrinkage": shrink, "covariance": float(shrunk[i,j])}
        for i, j in zip(*np.triu_indices(p), strict=True)]
    fitted = {key: stats.multivariate_normal(vals[::2].mean(axis=0), np.cov(vals[::2], rowvar=False))
              for key, vals in groups.items()}
    total_scatter = np.cov(stacked, rowvar=False) * (n-1)
    within_scatter = np.zeros((p,p))
    class_log_determinants = 0.0
    for label, values in groups.items():
        m = len(values)
        adjusted_z = np.sort(stats.zscore(values, axis=0, ddof=1), axis=0)
        weights = (2*np.arange(m)+1)[:,None]
        ad = -m - np.sum(weights*(log_ndtr(adjusted_z)+log_ndtr(-adjusted_z[::-1])), axis=0)/m
        stats_out["anderson_darling_fitted_normal"].extend(
            {"species": label, "feature": f, "a_squared": float(v)} for f, v in zip(FIELDS, ad, strict=True))
        centering = np.eye(m) - np.ones((m,m))/m
        matrices = [centering @ cdist(col[:,None], col[:,None]) @ centering for col in values.T]
        stats_out["double_centered_distance_dependence"].extend(
            {"species": label, "first": FIELDS[i], "second": FIELDS[j],
             "distance_correlation_squared": float(np.vdot(matrices[i],matrices[j]) /
                                                   (np.linalg.norm(matrices[i])*np.linalg.norm(matrices[j])))}
            for i, j in combinations(range(p),2))
        scores = np.array([fitted[c].logpdf(values[1::2]) for c in labels])
        counts = np.bincount(scores.argmax(axis=0), minlength=len(labels))
        stats_out["full_covariance_quadratic_discriminant"].extend(
            {"actual": label, "predicted": c, "flowers": int(v)} for c, v in zip(labels,counts,strict=True))
        d = np.rint(values[:,0]*10).astype(int) - np.rint(values[:,1]*10).astype(int)
        stats_out["paired_wilcoxon_signed_ranks"].append(
            {"species": label, "nonzero_pairs": int(np.count_nonzero(d)),
             "smaller_rank_sum": float(stats.wilcoxon(d, method="asymptotic").statistic)})
        for field, raw_column in zip(FIELDS, values.T, strict=True):
            column = np.rint(raw_column*10)
            median_col = np.median(column)
            a,b = column[column<=median_col][:,None], column[column>=median_col][None,:]
            skew = np.divide((a+b)-2*median_col,b-a,out=np.zeros((len(a),b.shape[1])),where=b!=a)
            stats_out["median_centered_kernel_skewness"].append(
                {"species":label,"feature":field,"median_centered_kernel_skew":float(np.median(skew))})
        z = values - values.mean(axis=0)
        sample_cov = np.cov(values, rowvar=False, ddof=1)
        # SVD whitening yields the same Mahalanobis distances without forming an inverse.
        left, _, _ = np.linalg.svd(z, full_matrices=False)
        squared_distances = m*np.square(left).sum(axis=1)
        stats_out["mardia_multivariate_kurtosis"].append(
            {"species":label, "kurtosis": float(np.square(squared_distances).mean())})
        within_scatter += (m-1)*sample_cov
        class_log_determinants += (m-1)*np.linalg.slogdet(sample_cov)[1]
        corr = np.corrcoef(values, rowvar=False)
        a,b,c = corr[0,1]*corr[2,3], corr[0,2]*corr[1,3], corr[0,3]*corr[1,2]
        stats_out["one_factor_correlation_tetrads"].append(
            {"species":label, "first_minus_second":float(a-b), "first_minus_third":float(a-c)})
    stats_out["multivariate_pillai_trace"] = [
        {"pillai_trace":float(p - np.trace(np.linalg.solve(total_scatter, within_scatter)))}]
    df = n-len(groups)
    stats_out["covariance_homogeneity_box_m"] = [
        {"uncorrected_box_m":float(df*np.linalg.slogdet(within_scatter/df)[1]-class_log_determinants)}]
    return stats_out


def mpg_oracle(rows):
    import numpy as np
    from scipy import optimize, stats
    from scipy.special import expit

    origin = np.array([row["origin"] for row in rows])
    cyl = np.array([int(row["cyl"]) for row in rows])
    year = np.array([int(row["yr"]) for row in rows])
    mpg = np.array([float(row["mpg"]) for row in rows])
    weight = np.array([float(row["weight"]) / 1000 for row in rows])
    hp = np.array([float(row["hp"]) / 100 if row["hp"] else np.nan for row in rows])
    model_data = np.array([[float(row[k]) for k in ("weight", "displ", "accel")] for row in rows])
    ones = np.ones(len(rows))
    by_code = sorted(set(origin))
    table = [[int(np.count_nonzero((origin==code)&(cyl==k))) for k in sorted(set(cyl))] for code in by_code]
    chi = stats.chi2_contingency(table, correction=False)
    result = {"pearson_contingency_independence": [{"chi_square":float(chi.statistic),"df":int(chi.dof)}]}
    ridge_design = np.column_stack((ones, stats.zscore(model_data, axis=0, ddof=1)))
    penalty_rows = np.pad(np.eye(3)*np.sqrt(12), ((0,0),(1,0)))
    regularized = np.linalg.lstsq(np.vstack([ridge_design,penalty_rows]),np.r_[mpg,0.,0.,0.],rcond=None)[0]
    result["ridge_fuel_economy_calibration"] = terms(("intercept","weight","displ","accel"), regularized)
    finite = np.isfinite(hp)
    o,w,h,y = ones[finite], weight[finite], hp[finite], mpg[finite]
    d = np.column_stack((o,w,h,np.maximum(0,w-3)))
    _, first, power, change = np.linalg.lstsq(d,y,rcond=None)[0]
    result["continuous_hinge_with_covariate"] = [
        {"slope_light":float(first),"slope_heavy":float(first+change),"hp_coefficient":float(power)}]
    design = np.column_stack((ones, weight))
    q,r = np.linalg.qr(design)
    fit = np.linalg.solve(r, q.T @ mpg)
    row_projection = np.einsum("ij,ij->i",q,q)
    influence = np.linalg.solve(r, q.T) * ((mpg-design @ fit)/(1-row_projection))
    se = np.sqrt((influence*influence).sum(axis=1))
    result["hc3_regression_sandwich"] = [
        {"term":term,"coefficient":float(b),"hc3_se":float(s)}
        for term,b,s in zip(("intercept","weight"),fit,se,strict=True)]
    candidates = {
        "horsepower": (o,h), "weight": (o,w), "weight_and_horsepower": (o,w,h),
        "weight_horsepower_interaction": (o,w,h,w*h),
    }
    result["gaussian_model_small_sample_aicc"] = []
    n = len(y)
    for name, cols in candidates.items():
        d = np.column_stack(cols)
        residual = np.linalg.lstsq(d,y,rcond=None)[1][0]
        k = d.shape[1]+1
        result["gaussian_model_small_sample_aicc"].append(
            {"model":name,"aicc_without_common_constant":float(n*np.log(residual/n)+2*k*n/(n-k-1))})
    precision = np.linalg.inv(np.corrcoef([weight,mpg,year]))
    partial = -precision[0,1]/np.sqrt(precision[0,0]*precision[1,1])
    result["partial_correlation_residualization"] = [{"partial_correlation":float(partial)}]
    keep = finite & np.isin(cyl,(4,8))
    target = (cyl[keep]==8).astype(float)
    d = np.column_stack((ones[keep],weight[keep], hp[keep]))
    mask = np.array([0,1,1])

    def objective(beta):
        linear = d@beta
        return (np.logaddexp(0,linear)-target*linear).sum()+.5*beta@(mask*beta)

    def derivative(beta):
        return d.T@(expit(d@beta)-target)+mask*beta

    def hessian(beta):
        p = expit(d@beta)
        return d.T@(d*(p*(1-p))[:,None])+np.diag(mask)

    fit_logistic = optimize.minimize(objective,np.zeros(3),jac=derivative,hess=hessian,method="trust-exact",
                                     options={"gtol":1e-11})
    if np.linalg.norm(derivative(fit_logistic.x),ord=np.inf)>1e-7:
        raise ValueError("Logistic oracle failed numerical convergence")
    result["penalized_logistic_likelihood"] = terms(TERMS,fit_logistic.x)
    selected = cyl==6
    a = np.column_stack([ones[selected], weight[selected]])
    identity = np.eye(a.shape[0])
    loss = optimize.linprog(np.r_[0.,0.,np.ones(a.shape[0])],
                            A_ub=np.vstack([np.column_stack([a,-identity]),np.column_stack([-a,-identity])]),
                            b_ub=np.r_[mpg[selected],-mpg[selected]],
                            bounds=[(None,None)]*2+[(0,None)]*a.shape[0],method="highs")
    if not loss.success:
        raise ValueError("Quantile regression oracle failed")
    result["least_absolute_deviations_line"] = [
        {"intercept":float(loss.x[0]),"slope":float(loss.x[1]),"sum_absolute_errors":float(loss.fun)}]
    windows = []
    for c in by_code:
        subset = origin==c
        b = np.polynomial.polynomial.polyfit(weight[subset],mpg[subset],1,w=1/weight[subset])
        windows.append({"origin":str(c),"intercept":float(b[0]),"slope":float(b[1])})
    result["weighted_least_squares_precision_model"] = windows
    binary = (2*(origin!="1") + (mpg<24)).astype(int)
    strata = np.array([np.bincount(binary[year==y],minlength=4) for y in sorted(set(year))])
    a,b,c,d = strata.T
    denominator = strata.sum(axis=1)
    result["stratified_mantel_haenszel_common_odds"] = [
        {"common_mantel_haenszel_odds_ratio":float(np.sum(a*d/denominator)/np.sum(b*c/denominator))}]
    residuals2 = np.square(mpg - q@(q.T@mpg))
    auxiliary = np.column_stack((weight,weight**2))
    adjustment = np.linalg.qr(auxiliary-auxiliary.mean(axis=0))[0].T@(residuals2-residuals2.mean())
    result["white_auxiliary_lagrange_multiplier"] = [
        {"lm":float(adjustment@adjustment / residuals2.var()),"df":2}]
    return result


def quartet_oracle(rows):
    import numpy as np

    evidence = {key: [] for key in QUARTET}
    labels = sorted({row["dataset"] for row in rows})
    for label in labels:
        x,y = np.array([(float(row["x"]),float(row["y"]))
                        for row in rows if row["dataset"]==label]).T
        values = np.column_stack([x,y])
        _, _, right = np.linalg.svd(values-values.mean(axis=0),full_matrices=False)
        slope = right[0,1]/right[0,0]
        evidence["deming_equal_error_calibration"].append(
            {"series":label,"intercept":float(y.mean()-slope*x.mean()),"slope":float(slope)})
        for predictor in np.unique(x):
            d = np.abs(x-predictor)
            radius = np.partition(d,6)[6]
            w = np.cbrt(np.minimum((d/radius)**3,1)) if radius else (d != 0).astype(float)
            w = np.power(1-w**3,1.5)
            x_centered = x-predictor
            prediction = np.linalg.lstsq(np.column_stack([w,w*x_centered]),w*y,rcond=None)[0][0]
            evidence["local_tricube_regression"].append(
                {"series":label,"x":float(predictor),"fitted":float(prediction)})
        i, j = np.triu_indices(len(x),k=1)
        keep = x[i] != x[j]
        i,j = i[keep],j[keep]
        slope_all = (y[j]-y[i])/(x[j]-x[i])
        residual = y - (y[i,None] + slope_all[:,None]*(x-x[i,None]))
        inlier = np.abs(residual)<=.35+1e-12
        counts = inlier.sum(axis=1)
        sse = np.round(np.where(inlier,residual**2,0).sum(axis=1),10)
        best = np.lexsort((j,i,sse,-counts))[0]
        evidence["maximum_consensus_pairwise_lines"].append(
            {"series":label,"first_observation":int(i[best])+1,"second_observation":int(j[best])+1,
             "inliers":int(counts[best]),"slope":float(slope_all[best])})
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    families = (
        ("iris", "bokeh_iris.csv", IRIS, iris_oracle,
         "Unless specified otherwise, order species alphabetically and use the measurement order "
         "sepal_length, sepal_width, petal_length, petal_width for comparisons. Emit measurement pairs in order by first then second column position."),
        ("mpg", "bokeh_autompg.csv", MPG, mpg_oracle,
         "Interpret empty values as missing. Ignore the free-text name column."),
        ("quartet", "anscombe.csv", QUARTET, quartet_oracle,
         "Answer separately for series I, II, III, IV in that order."),
    )
    build_batches(args.archive, output, families, "multivariate_methods_reference.py", "multivariate.csv")


if __name__ == "__main__":
    main()
