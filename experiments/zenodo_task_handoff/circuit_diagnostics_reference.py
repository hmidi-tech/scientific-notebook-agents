"""Reference diagnostics for synthetic passive circuits and state models."""

import json
import math
from pathlib import Path


def thevenin_match(data):
    upper, lower = data["resistors"]
    open_voltage = data["source"]*lower/(upper+lower)
    equivalent = upper*lower/(upper+lower)
    return [{"load_ohm": equivalent, "peak_load_w": open_voltage**2/(4*equivalent)}]


def bridge_balance(data):
    a,b,c,d = data["arms"]
    battery = data["source"]
    left_net = battery*b/(a+b)
    right_net = battery*d/(c+d)
    return [{"open_bridge_v": left_net-right_net, "balancing_arm_ohm": b*c/a}]


def group_delay(data):
    points = data["omega"]
    time_constant = data["resistance"]*data["capacitance"]
    return [{"omega": w,"delay_s": time_constant/(1+(w*time_constant)**2)} for w in points]


def compose(first, second):
    return [[sum(a*b for a,b in zip(row,column)) for column in zip(*second)] for row in first]


def two_port(data):
    cascade = [[1,0],[0,1]]
    for kind, value in data["elements"]:
        element = [[1,value],[0,1]] if kind=="series" else [[1,0],[value,1]]
        cascade = compose(cascade,element)
    return [{"a":cascade[0][0],"b":cascade[0][1],"c":cascade[1][0],"d":cascade[1][1]}]


def bilinear(data):
    r = 2*data["tau_s"]/data["sample_s"]
    b = 1/(1+r)
    a = (1-r)/(1+r)
    last_input, last_output = 0,0
    result = []
    for i,x in enumerate(data["samples"]):
        now = b*(x+last_input)-a*last_output
        result.append({"sample":i,"output":now})
        last_input,last_output = x,now
    return result


def thermal_noise(data):
    power_density = 4*data["boltzmann"]*data["kelvin"]*data["resistance"]
    return [{"variance_v2": 1e21*power_density/(4*data["resistance"]*data["capacitance"])}]


def controllability(data):
    result = []
    for matrix in data["systems"]:
        aa, ab, ba, bb, p, q = matrix
        ap, aq = aa*p+ab*q, ba*p+bb*q
        determinant = p*aq-q*ap
        result.append({"system":len(result),"determinant":determinant,"controllable":determinant!=0})
    return result


def resonance_band(data):
    resistance, inductance, capacitance = data["R"],data["L"],data["C"]
    center = 1/math.sqrt(inductance*capacitance)
    half_bandwidth = resistance/(2*inductance)
    midpoint = math.hypot(center,half_bandwidth)
    return [{"lower_omega": midpoint-half_bandwidth, "upper_omega": midpoint+half_bandwidth,
             "quality_factor": center/(2*half_bandwidth)}]


METHODS = {
    "thevenin_maximum_power_match": thevenin_match,
    "wheatstone_bridge_null_calibration": bridge_balance,
    "analog_lowpass_group_delay": group_delay,
    "abcd_two_port_cascade": two_port,
    "bilinear_filter_discrete_response": bilinear,
    "johnson_noise_equivalent_bandwidth": thermal_noise,
    "kalman_state_controllability": controllability,
    "series_resonance_half_power_bandwidth": resonance_band,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    data = json.loads(Path("benchmark/datasets/model.json").read_text())
    destination = Path("pred_results/result.json")
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(METHODS[method](data), allow_nan=False))


if __name__ == "__main__":
    main()
