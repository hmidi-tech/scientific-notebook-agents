"""Verify rank tests, classification diagnostics and model comparisons."""

import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT

FEATURES = ("sepal_length", "sepal_width", "petal_length", "petal_width")
IRIS = {
    "classical_anova": (20435, 3, "For each feature, test equality of species means by one-way "
                       "classical ANOVA. Return feature and the F statistic as statistic."),
    "median_levene": (20467, 5, "For each feature, apply median-centered Levene's test: transform "
                      "each observation to its absolute deviation from its species median, then run "
                      "a one-way ANOVA on those deviations. Return feature and statistic."),
    "kruskal_tie_corrected": (20435, 3, "For each feature, compare species by the Kruskal-Wallis "
                               "H statistic. Use average ranks and correct for ties. Return feature and statistic."),
    "species_spearman_ranks": (20452, 3, "Compute Spearman's correlation between petal length and "
                                "petal width within each species, using mean ranks for ties. "
                                "Return species and rho in name order."),
    "species_kendall_taub": (20467, 5, "Compute Kendall's tau-b between sepal length and sepal width "
                             "within each species, including tie corrections. Return species and tau in name order."),
    "class_pair_ks": (20436, 5, "For each pair of distinct species, compute the two-sample KS statistic "
                      "for petal width as the largest absolute difference of their empirical CDFs. "
                      "Return first, second, and distance in lexicographic pair order."),
    "centroid_loo_confusion": (956, 5, "Classify each flower against class centroids estimated after "
                                "holding out that flower. Use Euclidean distance in the four raw "
                                "features and break centroid-distance ties alphabetically. Return the "
                                "complete confusion matrix as actual, predicted, flowers in class name order, including zeros."),
    "five_neighbor_loo_confusion": (956, 5, "Classify each held-out flower by unweighted majority "
                                     "among its five nearest other flowers, using all four raw features. "
                                     "Break exact distance ties by input order and voting ties by species name. "
                                     "Return actual, predicted, flowers in class name order for all nine cells."),
    "petal_principal_variances": (3413, 10, "For the two petal measurements compute the unbiased "
                                   "sample covariance matrix and its eigenvalues. Return one object "
                                   "with largest, smallest, and first_explained_fraction."),
    "species_silhouette": (20452, 3, "Treat species as given groups. For each flower, let a be its "
                           "average Euclidean distance to other members of its species and b the "
                           "smallest average distance to any other species, using all four features. "
                           "Average (b-a)/max(a,b) by species. Return species and mean_silhouette."),
    "petal_width_gaussian_kde": (3431, 6, "Estimate the pooled Gaussian kernel density for petal width "
                                  "at 0.5, 1.0, 1.5 and 2.0 cm, in that order, using bandwidth 0.2 cm "
                                  "and equal observation weights. Return position and density."),
}
QUARTET = {
    "theil_sen_line": (3447, 14, "Fit a Theil-Sen line per dataset. Exclude equal-x pairs, take the "
                       "median pairwise slope, and compute intercept as median(y)-slope*median(x). "
                       "Return dataset, slope and intercept."),
    "ols_press": (3447, 14, "For each series, compute the predicted residual sum of squares from "
                   "leave-one-out ordinary least squares with an intercept. Skip a fold if the "
                   "remaining x values are all identical. Return dataset, valid_folds and press."),
    "ols_most_influential": (3373, 2, "For each series, fit ordinary least squares with an intercept. "
                             "Compute Cook's distance e_i^2*h_i/(2*MSE*(1-h_i)^2), using residual "
                             "MSE with n-2 degrees of freedom. Exclude h_i=1. Return dataset, "
                             "one-based observation, and cooks_distance for the largest value; "
                             "break ties by smallest observation index."),
    "quadratic_residual_gain": (3447, 14, "Measure how much adding a quadratic term reduces residual "
                                "sum of squares compared with the intercept-plus-linear model. "
                                "Return dataset and sse_reduction, using null when fewer than three "
                                "distinct x values make the quadratic model rank deficient."),
}


def iris_oracles(rows):
    # SciPy and NumPy are only used here as independent validation implementations.
    import numpy as np
    from scipy import stats
    from scipy.spatial.distance import cdist

    data = np.array([[float(r[f]) for f in FEATURES] for r in rows])
    labels = np.array([r["species"] for r in rows])
    classes = sorted(set(labels))
    masks = [labels==name for name in classes]
    output = {}
    for method, fn in (("classical_anova",stats.f_oneway),("median_levene",stats.levene),
                       ("kruskal_tie_corrected",stats.kruskal)):
        output[method] = [{"feature": f, "statistic": float(fn(*(data[m,i] for m in masks)).statistic)}
                          for i,f in enumerate(FEATURES)]
    for method, fn, cols, name in (
        ("species_spearman_ranks",stats.spearmanr,(2,3),"rho"),
        ("species_kendall_taub",stats.kendalltau,(0,1),"tau"),
    ):
        output[method] = [{"species": label, name: float(fn(data[m,cols[0]],data[m,cols[1]]).statistic)}
                          for label,m in zip(classes,masks,strict=True)]
    output["class_pair_ks"] = [
        {"first": classes[a],"second": classes[b],
         "distance": float(stats.ks_2samp(data[masks[a],3],data[masks[b],3]).statistic)}
        for a,b in combinations(range(len(classes)),2)]
    values = np.rint(data*10).astype(int)
    distance_matrix = ((values[:,None]-values[None,:])**2).sum(axis=2)
    np.fill_diagonal(distance_matrix, np.iinfo(int).max)
    local_order = np.argsort(distance_matrix, axis=1, kind="stable")[:,:5]
    totals = np.stack([np.sum(labels[local_order]==label,axis=1) for label in classes],axis=1)
    predictions = np.array(classes)[np.argmax(totals,axis=1)]
    total = Counter(zip(labels,predictions,strict=True))
    output["five_neighbor_loo_confusion"] = [{"actual": a,"predicted": b,"flowers":total[a,b]}
                                            for a in classes for b in classes]
    class_count = np.array([m.sum() for m in masks])
    class_sums = np.stack([data[m].sum(axis=0) for m in masks])
    membership = (labels[:,None]==np.array(classes)[None,:])
    centers = (class_sums[None,:,:]-membership[:,:,None]*data[:,None,:])/(class_count[None,:,None]-membership[:,:,None])
    closest = np.argmin(((centers-data[:,None,:])**2).sum(axis=2),axis=1)
    predictions = np.array(classes)[closest]
    total = Counter(zip(labels,predictions,strict=True))
    output["centroid_loo_confusion"] = [{"actual": a,"predicted": b,"flowers":total[a,b]}
                                       for a in classes for b in classes]
    eigenvalues = np.linalg.eigvalsh(np.cov(data[:,2:].T,ddof=1))
    output["petal_principal_variances"] = [{"largest": float(eigenvalues[1]),"smallest": float(eigenvalues[0]),
                                           "first_explained_fraction": float(eigenvalues[1]/eigenvalues.sum())}]
    distances = cdist(data,data)
    grouped = np.stack([distances[:,m].sum(axis=1) for m in masks], axis=1)
    own = (grouped*membership).sum(axis=1)/((class_count*membership).sum(axis=1)-1)
    alternative = np.where(membership,np.inf,grouped/class_count).min(axis=1)
    silhouette = (alternative-own)/np.maximum(own,alternative)
    output["species_silhouette"] = [{"species": name,"mean_silhouette": float(silhouette[m].mean())}
                                    for name,m in zip(classes,masks,strict=True)]
    output["petal_width_gaussian_kde"] = [
        {"position": p,"density": float(stats.norm.pdf(p,loc=data[:,3],scale=.2).mean())}
        for p in (0.5,1.0,1.5,2.0)]
    return output


def quartet_oracles(rows):
    import numpy as np
    from scipy import stats

    output = {method:[] for method in QUARTET}
    for label in sorted({r["dataset"] for r in rows}):
        x,y = np.array([[float(r["x"]),float(r["y"])] for r in rows if r["dataset"]==label]).T
        fit = stats.theilslopes(y,x)
        output["theil_sen_line"].append({"dataset":label,"slope":float(fit.slope),"intercept":float(fit.intercept)})
        design = np.column_stack((np.ones(len(x)),x))
        beta = np.linalg.lstsq(design,y,rcond=None)[0]
        residual = y-design@beta
        folds, cooks = [], []
        for i in range(len(x)):
            omit = np.arange(len(x))!=i
            beta_alt, _, rank, _ = np.linalg.lstsq(design[omit],y[omit],rcond=None)
            if rank != 2:
                continue
            folds.append(float((y[i]-design[i]@beta_alt)**2))
            delta = design@(beta-beta_alt)
            cooks.append((float(delta@delta/(2*(residual@residual/(len(x)-2)))),i+1))
        output["ols_press"].append({"dataset":label,"valid_folds":len(folds),"press":sum(folds)})
        score = max(value for value,_ in cooks)
        index = min(i for value,i in cooks if abs(score-value)<=1e-12)
        output["ols_most_influential"].append({"dataset":label,"observation":index,"cooks_distance":score})
        expanded = np.column_stack((design,x*x))
        beta2, _, rank, _ = np.linalg.lstsq(expanded,y,rcond=None)
        second = y-expanded@beta2
        output["quadratic_residual_gain"].append({"dataset":label,"sse_reduction":
                                                  float(residual@residual-second@second) if rank==3 else None})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new output directory inside the project")
    families = (
        ("iris","bokeh_iris.csv",IRIS,iris_oracles,
         "For feature-wise results, use sepal_length, sepal_width, petal_length, petal_width order. "),
        ("anscombe","anscombe.csv",QUARTET,quartet_oracles,"Order by dataset label. "),
    )
    build_batches(args.archive,out,families,"advanced_statistics_reference.py","observations.csv")


if __name__ == "__main__":
    main()
