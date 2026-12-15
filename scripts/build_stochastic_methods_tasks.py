"""Validate distinct synthetic simulation and uncertainty exercises."""
import argparse
import math
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


RECIPES = {
    "self_normalized_importance_sampling": (
        21935,2,"pygpc",{"weighted_values":[[1,1],[2,4],[3,5],[2,0]]},
        "The rows give unnormalized ratio of target to proposal density and an integrand value. "
        "Estimate the target expectation using self-normalized importance weights. Report estimate "
        "and effective_samples, the reciprocal sum of squares of normalized weights.",
        [{"estimate":3.,"effective_samples":32/9}],
    ),
    "control_variate_mean_adjustment": (
        21932,7,"validate_gpc_mc",{"observations":[[1,1],[2,7],[3,8],[4,10]],"known_mean":2},
        "Rows contain [control, target]. Fit the variance-minimizing control coefficient as "
        "sample covariance divided by sample control variance. Use it to adjust the target sample "
        "mean for the difference between sample and known control mean. Return coefficient "
        "and adjusted_estimate.",
        [{"coefficient":2.8,"adjusted_estimate":5.1}],
    ),
    "stratified_mean_finite_population_variance": (
        21934,2,"RosenbrockFunction",
        {"strata":[{"size":4,"sample":[2,4]},{"size":6,"sample":[3,4,5]}]},
        "These strata were sampled independently without replacement. Estimate the population "
        "mean by stratum population weights and standard error using each sample variance with "
        "n-1 denominator and finite population correction 1-n/N on its variance contribution. "
        "Return stratified_mean and standard_error.",
        [{"stratified_mean":3.6,"standard_error":math.sqrt(.14)}],
    ),
    "systematic_particle_resampling": (
        5071,24,"subkeys",{"weights":[1,3,1,5],"uniform":.25,"count":8},
        "Resample ancestors systematically. For sample k starting at zero, use the quantile "
        "(k+uniform)/count under the normalized particle masses. Return sample and ancestor "
        "index, selecting the first cumulative probability strictly greater than the quantile.",
        [{"sample":i,"ancestor":a} for i,a in enumerate([0,1,1,2,3,3,3,3])],
    ),
    "inverse_cdf_exponential_sampling": (
        5071,12,"random.uniform",{"scale":3,"uniforms":[0,.5,.75,.875]},
        "Use each unit uniform as a quantile of the exponential waiting-time distribution of "
        "mean scale. Return zero-based sample and draw, in input order.",
        [{"sample":i,"draw":v} for i,v in enumerate([0.,3*math.log(2),3*math.log(4),3*math.log(8)])],
    ),
    "box_muller_antialigned_normals": (
        5071,26,"random.normal",{"uniform_pairs":[[math.exp(-.5),0],[math.exp(-2),.25],
                                                  [math.exp(-4.5),.5],[math.exp(-.5),.75]]},
        "Transform each uniform pair to two standard normal samples via the Box–Muller "
        "cosine and sine transform. Return zero-based pair, normal_0 and normal_1.",
        [{"pair":i,"normal_0":x,"normal_1":y} for i,(x,y) in
         enumerate([(1.,0.),(0.,2.),(-3.,0.),(0.,-1.)])],
    ),
    "finite_state_metropolis_acceptance": (
        5067,12,"batched_log_joint",{"initial_index":2,"unnormalized":[1,2,5,4],
                                     "proposals":[0,1,3,2,0],"uniforms":[.1,.9,.99,.999,.25]},
        "Replay Metropolis steps for a symmetric proposal kernel using the given proposals "
        "and uniforms. Accept exactly when the uniform is strictly below min(1,target density "
        "ratio), retaining the state otherwise. Return step (0-based), state after the "
        "proposal, and accepted (Boolean).",
        [{"step":i,"state":s,"accepted":a} for i,(s,a) in
         enumerate([(0,True),(1,True),(3,True),(2,True),(2,False)])],
    ),
    "gelman_rubin_potential_scale_reduction": (
        5071,8,"random.uniform",{"chains":[[1,2,3],[2,3,4],[3,4,5]]},
        "Compute classical unsplit Gelman–Rubin R-hat. Use within-chain sample variances and "
        "sample variance of chain means to form the usual variance estimate. Return one row "
        "with r_hat.",
        [{"r_hat":math.sqrt(5/3)}],
    ),
    "beta_binomial_posterior_predictive": (
        21928,3,"pygpc.Beta",{"alpha":1,"beta":2,"successes":2,"failures":1,"future_trials":3},
        "Update a beta prior with binomial observations. For future_trials new exchangeable "
        "Bernoulli trials, integrate over the updated parameter to compute the probability "
        "of each count. Return future_successes and probability in increasing count order.",
        [{"future_successes":i,"probability":x/28} for i,x in enumerate([5,9,9,5])],
    ),
    "neyman_cost_adjusted_stratum_allocation": (
        21934,2,"RosenbrockFunction",
        {"stratum":[[100,2,1],[100,3,4],[200,1,1]],"budget":100},
        "For independent stratified sampling, each row is [population size, standard deviation, "
        "per-unit cost]. Allocate a continuous sample per stratum to minimize weighted "
        "estimator variance under the total cost budget. Ignore finite-population upper "
        "bounds and rounding. Return zero-based stratum and allocation.",
        [{"stratum":i,"allocation":x} for i,x in enumerate([20.,15.,20.])],
    ),
    "exact_empirical_bootstrap_median": (
        21932,7,"validate_gpc_mc",{"sample":[1,3,8]},
        "Use the exact ordinary bootstrap distribution of the sample median. Enumerate "
        "all ordered same-size resamples with replacement, all equally likely. Return "
        "mean_bootstrap_median and standard_error (population standard deviation).",
        [{"mean_bootstrap_median":102/27,"standard_error":math.sqrt(7*(1+64)/27+13*9/27-(102/27)**2)}],
    ),
    "halton_radical_inverse_cubature": (
        21936,2,"np.linspace",{"bases":[2,3],"n":5},
        "Use first n Halton points starting at index one. Each coordinate is the radical "
        "inverse of the index in its specified base. Estimate the unit-square integral "
        "of x*y by the point mean. Return estimate and signed_error (estimate minus 1/4).",
        [{"estimate":23/120,"signed_error":-7/120}],
    ),
    "integrated_single_changepoint_posterior": (
        4867,3,"pw_constant",{"binary":[0,0,1,1]},
        "Assume one changepoint after any non-final observation with equal prior probability. "
        "Each segment has its own independent uniform [0,1] Bernoulli-rate prior. Integrate out "
        "both rates using the likelihood of the ordered binary sequence. Return split "
        "(number of observations before the split) and posterior_probability in increasing order.",
        [{"split":i,"posterior_probability":v} for i,v in enumerate([3/14,4/7,3/14],1)],
    ),
    "normal_posterior_expected_improvement": (
        21925,14,"validate_gpc_mc",
        {"predictive_normal":[[5,2],[6,0],[4,0],[6,1]],"incumbent":5},
        "For each candidate with normally distributed performance [mean, standard deviation], "
        "evaluate expected improvement over the incumbent for maximization. A zero standard "
        "deviation is a point mass. Return candidate (0-based) and expected_improvement.",
        [{"candidate":i,"expected_improvement":v} for i,v in
         enumerate([math.sqrt(2/math.pi),1.,0.,1.0833154705876864])],
    ),
    "maximin_pair_distance_design": (
        21937,6,"grid_mc_cc",
        {"designs":{"A":[[0,0],[1,0],[0,1]],"B":[[0,0],[2,0],[0,2]],"C":[[0,0],[3,0],[1,1]]}},
        "Choose the design maximizing its shortest within-design Euclidean distance between "
        "two distinct points. Break ties alphabetically by design name, returning design "
        "and minimum_pair_distance.",
        [{"design":"B","minimum_pair_distance":2.}],
    ),
    "split_conformal_absolute_residual_intervals": (
        21932,4,"validate_gpc_plot",
        {"calibration_truth_prediction":[[3,2],[5,2],[4,2],[8,7],[16,11]],"future_prediction":[10,-3],"alpha":.2},
        "Build split-conformal symmetric prediction intervals. Use absolute calibration residuals "
        "and the sorted score at 1-based rank ceil((n+1)*(1-alpha)). Return zero-based case "
        "and lower and upper limits around each future prediction.",
        [{"case":0,"lower":5,"upper":15},{"case":1,"lower":-8,"upper":2}],
    ),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    validate_models(output,"stochastic_methods_reference.py",RECIPES)
