"""Reference hydrology and renewable-energy calculations on synthetic inputs."""
import json
import math
from pathlib import Path


def rows(values, field, index="step"):
    return [{index: i, field: value} for i, value in enumerate(values)]


def muskingum(data):
    k, x, dt = data["travel_h"], data["weight"], data["step_h"]
    denominator = k * (1 - x) + dt / 2
    current = (dt / 2 - k * x) / denominator
    previous = (dt / 2 + k * x) / denominator
    memory = (k * (1 - x) - dt / 2) / denominator
    output = [data["outflow_initial"]]
    for old, new in zip(data["inflow"], data["inflow"][1:]):
        output.append(current * new + previous * old + memory * output[-1])
    return rows(output, "outflow")


def antecedent_curve_number(data):
    output = []
    for event in data["events"]:
        rainfall, cn = event
        capacity = 25400 / cn - 254
        excess = max(0.0, rainfall - 0.2 * capacity)
        output.append(excess**2 / (excess + capacity))
    return rows(output, "runoff_mm", "event")


def horton_capacity(data):
    result = []
    for start, stop in zip(data["hours"], data["hours"][1:]):
        stable, initial, decay = data["stable"], data["initial"], data["decay"]
        area = stable * (stop - start) + (initial - stable) * (
            math.exp(-decay * start) - math.exp(-decay * stop)
        ) / decay
        result.append(area)
    return rows(result, "potential_infiltration_mm")


def green_ampt(data):
    absorption = data["suction_mm"] * data["water_deficit"]
    output = []
    for time in data["hours"]:
        target = data["conductivity_mm_h"] * time
        lo, hi = 0.0, max(1.0, target + absorption)
        while hi - absorption * math.log1p(hi / absorption) < target:
            hi *= 2
        for _ in range(80):
            mid = (lo + hi) / 2
            if mid - absorption * math.log1p(mid / absorption) < target:
                lo = mid
            else:
                hi = mid
        output.append((lo + hi) / 2)
    return rows(output, "infiltration_mm")


def quickflow(data):
    previous = 0.0
    stream = data["stream"]
    beta = data["beta"]
    result = [0.0]
    for old, current in zip(stream, stream[1:]):
        previous = min(current, max(0, beta * previous + (1 + beta) * (current - old) / 2))
        result.append(previous)
    return rows(result, "quickflow")


def gamma_retention_median(data):
    result = []
    for mean in data["mean_days"]:
        scale = mean / 2
        lo, hi = 0.0, mean * 4
        for _ in range(70):
            mid = (lo + hi) / 2
            scaled = mid / scale
            if math.exp(-scaled) * (1 + scaled) > 0.5:
                lo = mid
            else:
                hi = mid
        result.append((lo + hi) / 2)
    return rows(result, "median_days", "case")


def innovation_whitening(data):
    z = []
    for start, stop, a, b in zip(data["day"], data["day"][1:],
                                 data["residual"], data["residual"][1:]):
        delay = (stop - start) / data["range_days"]
        z.append((b - math.exp(-delay) * a) / math.sqrt(-math.expm1(-2 * delay)))
    return rows(z, "innovation", "interval")


def irregular_process_covariance(data):
    return [{"first": i, "second": j, "covariance": data["variance"] * math.exp(
        -abs(a - b) / data["range_days"])}
        for i, a in enumerate(data["days"]) for j, b in enumerate(data["days"]) if i <= j]


def arma_impulse_variance(data):
    phi = data["ar"]
    psi = [1]
    for lag in range(1, data["horizon"]):
        ar = sum(weight * psi[lag - order] for order, weight in enumerate(phi, 1) if order <= lag)
        ma = data["ma"][lag - 1] if lag <= len(data["ma"]) else 0
        psi.append(ar + ma)
    accum = 0.0
    result = []
    for lag, weight in enumerate(psi):
        accum += data["white_noise_variance"] * weight**2
        result.append({"horizon": lag + 1, "forecast_error_variance": accum})
    return result


def probability_plot(data):
    flows = sorted(data["peaks"], reverse=True)
    n = len(flows)
    return [{"rank": i, "peak": value, "exceedance_probability": (i - 0.44) / (n + 0.12),
             "return_years": (n + 0.12) / (i - 0.44)}
            for i, value in enumerate(flows, 1)]


def transmissivity_drawdown(data):
    result = []
    for t in data["days"]:
        diffusivity_ratio = data["radius_m"]**2 * data["storativity"] / (
            4 * data["transmissivity"] * t)
        # Cooper–Jacob approximation: well function -EulerGamma - ln(u).
        drawdown = data["pumping_m3_day"] * (-data["euler_gamma"] - math.log(diffusivity_ratio)) / (
            4 * math.pi * data["transmissivity"])
        result.append(drawdown)
    return rows(result, "drawdown_m")


def leontief_inventory(data):
    (a, b), (c, d) = data["requirements"]
    f, g = data["demand"]
    denominator = (1 - a) * (1 - d) - b * c
    outputs = ((1 - d) * f + b * g) / denominator, (c * f + (1 - a) * g) / denominator
    return [{"production_0": outputs[0], "production_1": outputs[1],
             "energy_kwh": math.fsum(i * j for i, j in zip(outputs, data["energy_per_unit"]))}]


def pv_curtailment(data):
    harvest = [irr * data["area"] * data["efficiency"] for irr in data["irradiance_kw_m2"]]
    dc = math.fsum(harvest) * data["hours"]
    ac = math.fsum(min(x * data["inverter_efficiency"], data["ac_limit_kw"]) for x in harvest) * data["hours"]
    lost = dc * data["inverter_efficiency"] - ac
    return [{"dc_kwh": dc, "ac_kwh": ac, "clipped_kwh": lost}]


def cohort_remaining(data):
    times = range(len(data["new_mw"]))
    shape, scale = data["shape"], data["scale_years"]
    survival = [math.exp(-(age / scale)**shape) for age in times]
    result = [math.fsum(data["new_mw"][t - age] * survival[age] for age in range(t + 1)) for t in times]
    return rows(result, "active_mw", "year_index")


def discounted_generation_cost(data):
    rate = data["discount"]
    present_cost, present_energy = data["capital"], 0.0
    for year, (cost, energy) in enumerate(zip(data["annual_cost"], data["annual_energy"]), 1):
        pv = (1 + rate)**(-year)
        present_cost += pv * cost
        present_energy += pv * energy
    return [{"present_cost": present_cost, "present_energy": present_energy,
             "lcoe": present_cost / present_energy}]


def retired_material_flows(data):
    remaining = data["initial_kg"]
    result = []
    for i, probability in enumerate(data["fraction_retiring"]):
        retired = remaining * probability
        recycled = retired * data["collection"] * data["recovery"]
        remaining -= retired
        result.append({"year_index": i, "stock_kg": remaining, "recovered_kg": recycled,
                       "discarded_kg": retired - recycled})
    return result


def manufacturing_learning_rate(data):
    before, after = data["specific_energy"]
    low, high = data["capacity"]
    exponent = math.log(after / before) / math.log(high / low)
    return [{"exponent": exponent, "reduction_per_doubling": -math.expm1(math.log(2) * exponent)}]


def avoided_carbon_payback(data):
    remaining = data["embodied_kg"]
    for year, (energy, factor) in enumerate(zip(data["energy_kwh"], data["displacement_kg_kwh"])):
        savings = energy * factor
        if remaining <= savings:
            return [{"payback_years": year + remaining / savings}]
        remaining -= savings
    return [{"payback_years": None}]


def proportional_reconciliation(data):
    reconciled = list(data["targets"])
    active = set(range(len(reconciled)))
    available = data["total"]
    while active:
        factor = available / math.fsum(reconciled[i] for i in active)
        capped = {i for i in active if factor * reconciled[i] > data["maxima"][i]}
        if not capped:
            for i in active:
                reconciled[i] *= factor
            break
        for i in capped:
            reconciled[i] = data["maxima"][i]
            available -= reconciled[i]
        active -= capped
    return rows(reconciled, "estimated_mw", "region")


def yield_backcast(data):
    needed = data["wafer_kg"]
    waste = []
    for i in reversed(range(len(data["yields"]))):
        required = needed / data["yields"][i]
        waste.append({"stage": i, "required_kg": required, "waste_kg": required - needed})
        needed = required
    return waste[::-1]


def marginal_shapley_emissions(data):
    mass = data["mass"]
    intensity = data["intensity"]
    change_mass = (mass[1] - mass[0]) * (intensity[0] + intensity[1]) / 2
    change_intensity = (intensity[1] - intensity[0]) * (mass[0] + mass[1]) / 2
    return [{"activity_effect": change_mass, "intensity_effect": change_intensity,
             "total_difference": change_mass + change_intensity}]


def frame_thermal_expansion(data):
    output = []
    for i, temperature in enumerate(data["temperatures"]):
        free_mismatch = data["length"] * (data["alpha_frame"] - data["alpha_panel"]) * (
            temperature - data["reference_temp"])
        stress = data["panel_modulus"] * (free_mismatch / data["length"])
        output.append({"index": i, "mismatch_mm": free_mismatch * 1000, "stress_mpa": stress / 1e6})
    return output


METHODS = {
    "muskingum_channel_routing": muskingum,
    "scs_curve_number_event_runoff": antecedent_curve_number,
    "horton_infiltration_capacity_integral": horton_capacity,
    "implicit_green_ampt_wetting_front": green_ampt,
    "clipped_lyne_hollick_quickflow_filter": quickflow,
    "erlang_residence_time_quantile": gamma_retention_median,
    "irregular_ou_innovation_whitening": innovation_whitening,
    "irregular_process_covariance_kernel": irregular_process_covariance,
    "arma_impulse_forecast_error_variance": arma_impulse_variance,
    "gringorten_flood_frequency_positions": probability_plot,
    "cooper_jacob_radial_aquifer_drawdown": transmissivity_drawdown,
    "leontief_indirect_energy_inventory": leontief_inventory,
    "photovoltaic_inverter_clipped_energy": pv_curtailment,
    "weibull_pv_stock_cohort_survival": cohort_remaining,
    "discounted_levelized_generation_cost": discounted_generation_cost,
    "retirement_collection_recovery_balance": retired_material_flows,
    "manufacturing_doubling_learning_rate": manufacturing_learning_rate,
    "crossing_embodied_carbon_payback": avoided_carbon_payback,
    "capped_regional_capacity_reconciliation": proportional_reconciliation,
    "multiplicative_manufacturing_yield_backcast": yield_backcast,
    "shapley_activity_intensity_decomposition": marginal_shapley_emissions,
    "panel_frame_thermal_mismatch": frame_thermal_expansion,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    data = json.loads(Path("benchmark/datasets/model.json").read_text())
    target = Path("pred_results/result.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(METHODS[method](data), allow_nan=False))


if __name__ == "__main__":
    main()
