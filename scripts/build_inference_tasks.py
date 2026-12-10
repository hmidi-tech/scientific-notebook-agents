"""Verify inference tasks against independent numerical implementations."""

import argparse
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT


IRIS = {
    "pooled_hotelling_t_squared": (20435, 3, "Compare versicolor and virginica using petal length "
                                   "and width. Compute pooled-covariance two-sample Hotelling "
                                   "T-squared, using unbiased pooled within-class covariance and "
                                   "multiplying the squared Mahalanobis separation by "
                                   "n1*n2/(n1+n2). Return one row with t_squared."),
    "entropy_optimal_decision_stump": (20452, 3, "Split flowers into left (petal_length <= split) "
                                      "and right. Consider midpoint thresholds between distinct "
                                      "observed lengths, maximizing base-2 species entropy "
                                      "reduction with child entropy weighted by sample fraction. "
                                      "Break ties at 12 decimal places of information gain by "
                                      "smaller threshold. Return one row with split_cm "
                                      "and information_gain_bits."),
    "gaussian_naive_bayes_loo": (956, 5, "Predict species once for each held-out flower using "
                                 "four independent Gaussian feature likelihoods per species. Fit "
                                 "means, population variances, and class frequencies using the "
                                 "other flowers. Work in log space and break ties alphabetically. "
                                 "Return actual, predicted and flowers for all nine confusion "
                                 "cells in lexicographic pair order."),
    "jackknife_median_sampling_error": (20467, 5, "For each species compute delete-one jackknife "
                                        "bias and standard error of the sepal-width sample "
                                        "median. Bias is (n-1) times the mean leave-one-out "
                                        "median minus the full median, with subtraction inside "
                                        "the multiplication. Standard error is sqrt((n-1) "
                                        "times population variance of the leave-one-out medians). "
                                        "Return species, bias_estimate and standard_error."),
}
QUARTET = {
    "isotonic_least_squares_fit": (3447, 14, "Within each dataset fit y by nondecreasing least "
                                   "squares as a function of x. Rows tied on x must share "
                                   "a fit and each observation has equal weight. Return "
                                   "dataset, x, fitted in lexicographic dataset then numeric x order."),
    "replicated_design_lack_of_fit": (3447, 14, "For each dataset decompose residual SSE of the "
                                      "ordinary least-squares line into pure error within "
                                      "replicate x levels and linear lack of fit across "
                                      "level means. Return dataset, pure_error_sse, "
                                      "lack_of_fit_sse, pure_error_df (n minus distinct x), "
                                      "and lack_of_fit_df (distinct x minus two)."),
    "tukey_biweight_location_update": (3373, 2, "Use each dataset's median y as starting location "
                                       "and unscaled median absolute deviation as scale. "
                                       "With u=(y-median)/(3*MAD), assign weight (1-u^2)^2 "
                                       "inside |u|<1 and zero otherwise. Return dataset, "
                                       "robust_location (weighted mean y), and zero_weight "
                                       "(count of zero weights), in dataset name order."),
}


def iris_oracle(rows):
    import numpy as np
    from scipy.special import xlogy
    from scipy.stats import norm

    features = np.array([[float(r[name]) for name in
                          ("sepal_length","sepal_width","petal_length","petal_width")] for r in rows])
    labels = np.array([r["species"] for r in rows])
    classes = np.unique(labels)
    a,b = features[labels=="versicolor",2:],features[labels=="virginica",2:]
    pooled = (np.cov(a.T)*(len(a)-1)+np.cov(b.T)*(len(b)-1))/(len(a)+len(b)-2)
    contrast = a.mean(axis=0)-b.mean(axis=0)
    statistic = float(contrast @ np.linalg.solve(pooled,contrast)/(1/len(a)+1/len(b)))

    def entropy(mask):
        frequencies = np.array([(mask & (labels==name)).sum() for name in classes])/mask.sum()
        return float(-xlogy(frequencies,frequencies).sum()/np.log(2))

    values = np.unique(features[:,2])
    parent = entropy(np.ones(len(rows),dtype=bool))
    best = (float("-inf"),0.0)
    for cut in (values[:-1]+values[1:])/2:
        left = features[:,2] <= cut
        right = ~left
        gain = parent-(entropy(left)*left.sum()+entropy(right)*right.sum())/len(rows)
        if round(gain,12)>round(best[0],12):
            best = float(gain),float(cut)

    confusion = np.zeros((len(classes),len(classes)),dtype=int)
    for i, observation in enumerate(features):
        mask = np.arange(len(rows)) != i
        probabilities = []
        for name in classes:
            sample = features[mask & (labels==name)]
            probabilities.append(float(norm.logpdf(observation,sample.mean(axis=0),
                                                   sample.std(axis=0)).sum()+np.log(len(sample))))
        confusion[np.searchsorted(classes,labels[i]),np.argmax(probabilities)] += 1
    jackknife = []
    for name in classes:
        values = features[labels==name,1]
        bootstrap_mask = ~np.eye(len(values),dtype=bool)
        estimates = np.median(np.tile(values,(len(values),1))[bootstrap_mask].reshape(len(values),-1), axis=1)
        jackknife.append({"species": str(name),
                          "bias_estimate": float((len(values)-1)*(estimates.mean()-np.median(values))),
                          "standard_error": float(np.sqrt((len(values)-1)*estimates.var()))})
    return {
        "pooled_hotelling_t_squared": [{"t_squared": statistic}],
        "entropy_optimal_decision_stump": [{"split_cm": best[1], "information_gain_bits": best[0]}],
        "gaussian_naive_bayes_loo": [{"actual":str(a),"predicted":str(b),"flowers":int(confusion[i,j])}
                                    for i,a in enumerate(classes) for j,b in enumerate(classes)],
        "jackknife_median_sampling_error": jackknife,
    }


def quartet_oracle(rows):
    import numpy as np
    from scipy.optimize import isotonic_regression

    result = {method: [] for method in QUARTET}
    for name in sorted({r["dataset"] for r in rows}):
        x,y = np.transpose([(float(r["x"]),float(r["y"])) for r in rows if r["dataset"]==name])
        levels = np.unique(x)
        counts = np.array([(x==level).sum() for level in levels])
        centers = np.array([y[x==level].mean() for level in levels])
        fitted = isotonic_regression(centers,weights=counts).x
        result["isotonic_least_squares_fit"].extend(
            {"dataset":name,"x":float(level),"fitted":float(value)}
            for level,value in zip(levels,fitted,strict=True))
        line = np.linalg.lstsq(np.column_stack((np.ones(len(x)),x)),y,rcond=None)[0]
        residual = y-line[0]-line[1]*x
        center_residual = y-centers[np.searchsorted(levels,x)]
        pure = center_residual @ center_residual
        result["replicated_design_lack_of_fit"].append(
            {"dataset": name,"pure_error_sse":float(pure),"lack_of_fit_sse":float(residual @ residual-pure),
             "pure_error_df":len(x)-len(levels),"lack_of_fit_df":len(levels)-2})
        center = np.median(y)
        z2 = ((y-center)/(3*np.median(np.abs(y-center))))**2
        weights = np.maximum(1-z2,0)**2
        result["tukey_biweight_location_update"].append(
            {"dataset":name,"robust_location":float(np.average(y,weights=weights)),
             "zero_weight":int(np.count_nonzero(weights==0))})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    families = (("iris","bokeh_iris.csv",IRIS,iris_oracle,"Measurements are in centimeters. "),
                ("quartet","anscombe.csv",QUARTET,quartet_oracle,"Analyze each dataset independently. "))
    build_batches(args.archive, output, families, "inference_reference.py", "inference.csv")
