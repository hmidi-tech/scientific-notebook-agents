"""Bind blocked county methods to a verified notebook with identical sample data."""

from experiments.zenodo_task_handoff import continuation_wave5_graph as COMPUTATION_MODULE

METHODS = (
    "county_three_way_loglinear_ipf",
    "county_kernel_regression_bandwidth_cv",
    "county_leave_state_out_brier_calibration",
)
ANCHOR = "task_zenodo_20474_wilson_pooled_binomial_interval"

CASES = {method: (ANCHOR, *COMPUTATION_MODULE.CASES[method][1:]) for method in METHODS}
DIVERSITY = {method: COMPUTATION_MODULE.DIVERSITY[method] for method in METHODS}
