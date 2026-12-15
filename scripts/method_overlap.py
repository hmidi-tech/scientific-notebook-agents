"""Fail-closed scientific overlap gate for new task methods.

Name or byte equality cannot detect that two tasks ask for the same estimator.
A new method is rejected when a curator recorded an equivalence. A method that
falls in a family already covered by the union needs a recorded relation review
naming what differs; without one it is held back.
"""

import re

FAMILIES = {
    "long_run_variance": r"(^|_)hac(_|$)|newey|long_run|block_bootstrap|bartlett",
    "scaling_exponent": r"detrended|fluctuation|hurst|variance_ratio",
    "power_variation": r"bipower|tripower|jump|quadratic_variation|realized_vari",
    "change_detection": r"changepoint|segmentation|(^|_)break(_|$)|pettitt|cusum",
    "feature_effects": r"partial_dependence|accumulated_local|shap|interaction_strength",
    "conditional_volatility": r"ewma|garch|arch_|volatility",
    "tail_risk": r"tail|copula|(^|_)hill_|gpd|expected_shortfall|filtered_historical",
    "serial_error_regression": r"prais|cochrane|serial_error|autoregressive_error",
    "forecast_reconciliation": r"reconciliation",
}

# method -> (existing task it duplicates, scientific reason)
EQUIVALENT = {
    "monthly_bipower_tripower_jump_diagnostic": (
        "task_zenodo_20518_bipower_jump_variation_decomposition",
        "Same bipower jump decomposition; monthly windows and tripower studentization only "
        "rescale it.",
    ),
    "absolute_return_detrended_fluctuation_exponent": (
        "task_zenodo_20518_detrended_fluctuation_scaling",
        "Same detrended fluctuation analysis and scales, applied to absolute returns.",
    ),
    "circular_block_bootstrap_exact_mean_uncertainty": (
        "task_zenodo_997_rolling_forecast_loss_hac",
        "The exact circular block bootstrap variance of a mean is a Bartlett-kernel long-run "
        "variance estimator.",
    ),
}

# method -> (nearest existing tasks, what is scientifically different)
REVIEWED_RELATIONS = {
    "empirical_two_sided_tail_copula": (
        ["task_zenodo_998_hill_extreme_loss_tail_index"],
        "Estimates joint tail dependence of asset pairs; neighbors are univariate tail estimates.",
    ),
    "ewma_filtered_historical_quantile_forecasts": (
        [
            "task_zenodo_20518_ewma_return_variance",
            "task_zenodo_998_realized_lower_tail_mean",
        ],
        "Out-of-sample quantile and tail-mean forecasting from standardized residuals with a "
        "breach and pinball-loss backtest. It composes two ingredients of the neighbors.",
    ),
    "multivariate_gaussian_covariance_break_profile": (
        [
            "task_zenodo_957_covariance_homogeneity_box_m",
            "task_zenodo_20475_pettitt_rank_changepoint",
        ],
        "Locates an unknown joint mean-and-covariance break; Box M compares known groups and "
        "Pettitt is a univariate rank statistic.",
    ),
    "fitted_partial_dependence_interaction_strength": (
        [
            "task_zenodo_3737_shap_interaction_matrix",
            "task_zenodo_6317_first_order_temperature_accumulated_local_effect",
        ],
        "Friedman H variance share from partial dependence functions; neighbors are Shapley "
        "interaction values and a first-order accumulated effect.",
    ),
    "prais_winsten_serial_error_regression": (
        ["task_zenodo_1000_ar2_yule_walker_system"],
        "Iterated feasible GLS for a regression with AR(1) errors.",
    ),
    "minimum_trace_coherent_forecast_reconciliation": (
        [],
        "Projects forecasts of an additive hierarchy with an error-covariance metric.",
    ),
    "local_outlier_factor_density_ratio": (
        ["task_zenodo_1619_dbscan_density_reachability"],
        "Scores each point by relative local density; DBSCAN assigns density-connected clusters.",
    ),
    "two_component_gaussian_mixture_em": (
        ["task_zenodo_7821_irregular_arrival_hidden_markov_emission_expectation_update"],
        "Iterated EM for a static mixture; the neighbor is one hidden Markov emission update.",
    ),
    "marchenko_pastur_eigenvalue_clipping": (
        ["task_zenodo_20435_oracle_approximating_covariance_shrinkage"],
        "Spectrum clipping from random-matrix bounds instead of linear shrinkage.",
    ),
    "corwin_schultz_high_low_spread": (
        ["task_zenodo_999_parkinson_range_variance"],
        "Uses ranges to separate a bid-ask spread; the neighbor estimates variance.",
    ),
    "runs_declustered_extremal_index": (
        ["task_zenodo_998_hill_extreme_loss_tail_index"],
        "Measures temporal clustering of exceedances, not tail heaviness.",
    ),
    "singular_spectrum_rank_two_reconstruction": (
        [
            "task_zenodo_999_localized_haar_detail_energy",
            "task_zenodo_20446_hodrick_prescott_penalized_trend",
        ],
        "Data-adaptive subspace decomposition of the trajectory matrix.",
    ),
    "matrix_profile_motif_and_discord": (
        ["task_zenodo_20475_dynamic_time_warping_return_alignment"],
        "All-window nearest-neighbor search within one series.",
    ),
    "recurrence_quantification_determinism": (
        ["task_zenodo_20518_ordinal_pattern_entropy"],
        "Line structure of phase-space recurrences rather than pattern frequencies.",
    ),
    "route_dominator_bottleneck_airports": (
        ["task_zenodo_20465_character_articulation"],
        "Directed, source-rooted mandatory passage; articulation points are undirected.",
    ),
    "clark_evans_spherical_nearest_neighbor_ratio": (
        ["task_zenodo_20492_moran_airport_elevation_autocorrelation"],
        "Tests the point locations, not an attribute autocorrelation.",
    ),
    "mapper_graph_of_flower_shape": (
        [],
        "Regex false positive ('shape' matched SHAP). Cover-and-cluster topological graph.",
    ),
    "shapiro_francia_royston_normality": (
        ["task_zenodo_anderson_darling_fitted_normal"],
        "Order-statistic correlation test, not an EDF distance. Regex false positive.",
    ),
    "jost_hill_beta_diversity": (
        [],
        "Hill-number diversity partition; 'Hill' is unrelated to the Hill tail index.",
    ),
    "ecod_tail_probability_outliers": (
        ["task_zenodo_local_outlier_factor_density_ratio"],
        "Per-feature empirical CDF tail scores rather than local density ratios.",
    ),
    "beta_equal_tailed_credible_interval": (
        [],
        "Regex false positive ('tailed'). Posterior interval for a binomial proportion.",
    ),
}


def families(name):
    return {family for family, pattern in FAMILIES.items() if re.search(pattern, name)}


def assess(method, existing_methods):
    """Return (status, detail). Status None means the candidate may proceed."""
    if method in EQUIVALENT:
        matched, reason = EQUIVALENT[method]
        return "SEMANTIC_DUPLICATE", {"matched_task": matched, "reason": reason}
    if method in REVIEWED_RELATIONS:
        neighbors, difference = REVIEWED_RELATIONS[method]
        return None, {"nearest_tasks": neighbors, "difference": difference}
    shared = {
        family
        for family in families(method)
        if any(family in families(other) for other in existing_methods if other)
    }
    if shared:
        return "NEEDS_SEMANTIC_REVIEW", {
            "reason": "Method family already covered: " + ", ".join(sorted(shared))
        }
    return None, {}
