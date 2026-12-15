"""Build checked hydrology and renewable-energy modeling tasks."""

import argparse
import math
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


def rows(values, field, index="step"):
    return [{index: i, field: value} for i, value in enumerate(values)]


RECIPES = {
    "muskingum_channel_routing": (
        22853, 8, "lenstep",
        {"travel_h": 2, "weight": .25, "step_h": 2, "inflow": [3, 9, 3, 0], "outflow_initial": 3.0},
        "Route inflow through a Muskingum reach. Use reach storage K[X*inflow+(1-X)*outflow] "
        "and the trapezoidal water balance over each time step, with K=travel_h and X=weight. "
        "Return zero-based step and outflow, including the given initial outflow.",
        rows([3., 4.2, 6.84, 3.168], "outflow"),
    ),
    "scs_curve_number_event_runoff": (
        22852, 8, "recharge", {"events": [[10, 80], [50, 80], [50, 90]]},
        "Compute SCS curve-number runoff for event rows [rainfall_mm, curve_number]. "
        "Storage in mm is 25400/curve_number minus 254. Initial abstraction is one-fifth "
        "of storage. Below initial abstraction give zero. Above it use rainfall excess "
        "squared divided by excess plus storage. Return zero-based event and runoff_mm.",
        rows([0., 37.3**2/100.8, (50-254/45)**2/(50+4*254/45)], "runoff_mm", "event"),
    ),
    "horton_infiltration_capacity_integral": (
        22854, 10, "ps.Exponential", {"stable": 2, "initial": 8, "decay": math.log(2), "hours": [0, 1, 3]},
        "Under continuous ponding, Horton infiltration capacity at hour t is "
        "stable+(initial-stable)*exp(-decay*t). Integrate this capacity for each interval "
        "between the provided boundaries. Return zero-based step and potential_infiltration_mm.",
        rows([2+3/math.log(2), 4+2.25/math.log(2)], "potential_infiltration_mm"),
    ),
    "implicit_green_ampt_wetting_front": (
        22854, 36, "integrand_hantush",
        {"suction_mm": 20, "water_deficit": .25, "conductivity_mm_h": 2,
         "hours": [0, (5-5*math.log(2))/2, (15-5*math.log(4))/2]},
        "For ponded Green–Ampt infiltration, find the nonnegative cumulative depth F "
        "satisfying F - A*log(1+F/A)=conductivity_mm_h*time, with "
        "A=suction_mm*water_deficit. Return zero-based step and infiltration_mm.",
        rows([0., 5., 15.], "infiltration_mm"),
    ),
    "clipped_lyne_hollick_quickflow_filter": (
        22855, 18, "ml.noise()", {"beta": .5, "stream": [2, 6, 8, 4, 5]},
        "Separate stream quickflow with a forward Lyne–Hollick pass. Start quickflow "
        "at zero. Each later estimate is beta times preceding quickflow plus "
        "(1+beta)/2 times the streamflow change, clipped to [0,current streamflow]. "
        "Return zero-based step and quickflow, including the initial row.",
        rows([0., 3., 3., 0., .75], "quickflow"),
    ),
    "erlang_residence_time_quantile": (
        22853, 4, "gammaincinv",
        {"mean_days": [2, 6, 20]},
        "Compute the median residence time for each shape-two Erlang distribution whose "
        "mean is given. Return zero-based case and median_days.",
        rows([1.6783469900166605, 5.0350409700499815, 16.783469900166605], "median_days", "case"),
    ),
    "irregular_ou_innovation_whitening": (
        22855, 15, "head_irregular",
        {"day": [0, 1, 3, 6], "residual": [2, 3, 0, 1], "range_days": 1/math.log(2)},
        "For adjacent irregular residual observations, standardize the innovation "
        "for a stationary unit-variance Ornstein–Uhlenbeck model of range range_days. "
        "Each row represents an interval and must report interval (zero-based) and innovation, "
        "with no initial residual row.",
        rows([4/math.sqrt(3), -3/math.sqrt(15), 8/math.sqrt(63)], "innovation", "interval"),
    ),
    "irregular_process_covariance_kernel": (
        22851, 5, "acf_n_true",
        {"days": [0, 1, 3], "variance": 8, "range_days": 1/math.log(2)},
        "Construct the covariance upper triangle of a stationary exponential noise model at "
        "irregular times, with covariance equal to variance times exp(-absolute lag/range_days). "
        "Return zero-based first, second and covariance, in increasing index-pair order.",
        [{"first": i, "second": j, "covariance": v} for i,j,v in
         [(0,0,8.),(0,1,4.),(0,2,1.),(1,1,8.),(1,2,2.),(2,2,8.)]],
    ),
    "arma_impulse_forecast_error_variance": (
        22852, 5, "statsmodels",
        {"ar": [.5, -.25], "ma": [.25], "white_noise_variance": 2, "horizon": 5},
        "For the provided ARMA process, compute forecast-error variance at each horizon using "
        "the causal impulse response to unit shocks. The autoregressive and moving-average "
        "coefficients have the conventions x_t=sum(ar_i*x_(t-i))+e_t+sum(ma_i*e_(t-i)). "
        "Return horizon (1-based) and forecast_error_variance.",
        [{"horizon": i, "forecast_error_variance": v} for i,v in
         enumerate([2., 3.125, 3.15625, 3.1875, 3.205078125], 1)],
    ),
    "gringorten_flood_frequency_positions": (
        22851, 3, "index_test", {"peaks": [100, 150, 90, 140]},
        "Rank annual peak discharges from largest to smallest. With one-based rank r and "
        "sample size n, use Gringorten plotting probability (r-0.44)/(n+0.12) and "
        "return period equal to its reciprocal. Return rank, peak, exceedance_probability "
        "and return_years.",
        [{"rank": i, "peak": value, "exceedance_probability": n/103, "return_years": 103/n}
         for i,(value,n) in enumerate([(150,14),(140,39),(100,64),(90,89)], 1)],
    ),
    "cooper_jacob_radial_aquifer_drawdown": (
        22854, 36, "integrand_hantush",
        {"days": [1, 2, 8], "radius_m": 20, "storativity": .01,
         "transmissivity": 100, "pumping_m3_day": 400*math.pi, "euler_gamma": .5772156649015329},
        "Use the late-time Cooper–Jacob approximation for a confined aquifer. For each "
        "elapsed day t use u=radius_m^2*storativity/(4*transmissivity*t), approximate the "
        "well function by -euler_gamma-ln(u), and multiply by pumping_m3_day/(4*pi*transmissivity). "
        "Return zero-based step and drawdown_m.",
        rows([4.027954521086559, 4.721101701646503, 6.107396062766395], "drawdown_m"),
    ),
    "leontief_indirect_energy_inventory": (
        3834, 36, "CED_Cu_virgin",
        {"requirements": [[.2, .2], [.1, .3]], "demand": [7, 6], "energy_per_unit": [3, 5]},
        "Compute a two-sector material inventory. Requirements A[i][j] is output of sector i "
        "used per unit of j. Solve x=demand+A*x and multiply sector totals by energy_per_unit, "
        "then sum. Return production_0, production_1 and energy_kwh.",
        [{"production_0": 305/27, "production_1": 275/27, "energy_kwh": 2290/27}],
    ),
    "photovoltaic_inverter_clipped_energy": (
        3839, 13, "mod_eff_history",
        {"irradiance_kw_m2": [.25, 1, .5, 0], "area": 10, "efficiency": .2,
         "inverter_efficiency": .9, "ac_limit_kw": 1.2, "hours": .5},
        "Model solar readings as constant over equal intervals. DC power is irradiance times "
        "area times module efficiency. AC power before clipping is DC power times inverter "
        "efficiency. Clip AC at ac_limit_kw. Return dc_kwh, ac_kwh and clipped_kwh "
        "(energy removed by clipping only).",
        [{"dc_kwh": 1.75, "ac_kwh": 1.275, "clipped_kwh": .3}],
    ),
    "weibull_pv_stock_cohort_survival": (
        3847, 53, "cumPV_2021", {"shape": 2, "scale_years": 2, "new_mw": [10, 20, 0, 5]},
        "Compute active photovoltaic capacity by install cohort. A cohort of age a has "
        "surviving fraction exp(-(a/scale_years)^shape). Current-year additions have age 0. "
        "Return year_index and active_mw for every year.",
        rows([10., 20+10*math.exp(-.25), 20*math.exp(-.25)+10/math.e, 5+20/math.e+10*math.exp(-2.25)], "active_mw", "year_index"),
    ),
    "discounted_levelized_generation_cost": (
        3846, 15, "installs",
        {"discount": .25, "capital": 100, "annual_cost": [10, 20, 15], "annual_energy": [40, 50, 25]},
        "Compute levelized generation cost from capacity investments. Capital is paid at time "
        "zero; discount annual operating costs and annual energy at the end of years 1 onward. "
        "Return present_cost, present_energy and lcoe (their ratio).",
        [{"present_cost": 128.48, "present_energy": 76.8, "lcoe": 128.48/76.8}],
    ),
    "retirement_collection_recovery_balance": (
        3840, 57, "e_recycleAl_raw",
        {"initial_kg": 200, "fraction_retiring": [.5, .2, 0], "collection": .8, "recovery": .75},
        "Track one product cohort with no new stock. Each year the fraction_retiring applies "
        "to stock remaining at the start of that year. A fraction collection of retirement is "
        "collected and fraction recovery of collected mass is recycled. Report year_index, "
        "stock_kg at year end, recovered_kg and discarded_kg.",
        [{"year_index": i, "stock_kg": stock, "recovered_kg": recovered, "discarded_kg": discarded}
         for i,(stock,recovered,discarded) in enumerate([(100.,60.,40.),(80.,12.,8.),(80.,0.,0.)])],
    ),
    "manufacturing_doubling_learning_rate": (
        3838, 42, "np.polyfit",
        {"specific_energy": [20, 12.8], "capacity": [100, 400]},
        "Fit a two-point power-law learning curve, specific energy proportional to "
        "cumulative capacity raised to a constant exponent. Return exponent and the "
        "fractional energy reduction_per_doubling.",
        [{"exponent": -0.3219280948873623, "reduction_per_doubling": .2}],
    ),
    "crossing_embodied_carbon_payback": (
        3838, 111, "mfg_energy_fuels_sum",
        {"embodied_kg": 70, "energy_kwh": [40, 100, 100], "displacement_kg_kwh": [.5, .4, .2]},
        "Estimate carbon payback. In each year avoided carbon is annual electricity "
        "times the grid displacement factor and accrues uniformly. Find first time cumulative "
        "avoided carbon offsets embodied_kg, interpolating inside the crossing year. Return "
        "one row with payback_years or null if the horizon ends before payback.",
        [{"payback_years": 2.5}],
    ),
    "capped_regional_capacity_reconciliation": (
        3843, 94, "Market Share",
        {"targets": [10, 20, 30, 10], "maxima": [12, 35, 40, 30], "total": 105},
        "Reconcile regional capacity to the required total. Scale all active regional targets "
        "by a common factor. Fix any regions exceeding maxima at their maxima, subtract their "
        "mass from the total, and reapply scaling to the remaining regions until no cap is "
        "exceeded. Return zero-based region and estimated_mw in input order.",
        rows([12., 35., 40., 18.], "estimated_mw", "region"),
    ),
    "multiplicative_manufacturing_yield_backcast": (
        3850, 33, "mfg_eff_si",
        {"wafer_kg": 36, "yields": [.75, .8, .6]},
        "Infer required incoming mass for each manufacturing stage from final wafer mass and "
        "stage yields, walking backward through the chain. Return stage (0-based upstream "
        "order), required_kg at its input and waste_kg lost in that stage.",
        [{"stage": 0, "required_kg": 100., "waste_kg": 25.},
         {"stage": 1, "required_kg": 75., "waste_kg": 15.},
         {"stage": 2, "required_kg": 60., "waste_kg": 24.}],
    ),
    "shapley_activity_intensity_decomposition": (
        3834, 23, "pyro_mrktshr_CED",
        {"mass": [10, 15], "intensity": [8, 4]},
        "Decompose the change in total impacts mass*intensity between two states using "
        "symmetric Shapley attribution. For each factor average its marginal contribution "
        "over both replacement orders. Return activity_effect (mass contribution), "
        "intensity_effect and total_difference.",
        [{"activity_effect": 30., "intensity_effect": -50., "total_difference": -20.}],
    ),
    "panel_frame_thermal_mismatch": (
        3840, 45, "e_AlFrames_final",
        {"length": 2, "alpha_frame": 23e-6, "alpha_panel": 8e-6,
         "panel_modulus": 70e9, "reference_temp": 20, "temperatures": [-20, 20, 60]},
        "Model an ideal solar panel constrained to follow the free thermal expansion of its "
        "frame. Find the frame-minus-panel free length mismatch in mm and panel axial "
        "stress in MPa using its modulus and imposed strain. Return index, mismatch_mm "
        "and stress_mpa.",
        [{"index": i, "mismatch_mm": a, "stress_mpa": b}
         for i,(a,b) in enumerate([(-1.2,-42.),(0.,0.),(1.2,42.)])],
    ),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    validate_models(output, "resource_models_reference.py", RECIPES)
