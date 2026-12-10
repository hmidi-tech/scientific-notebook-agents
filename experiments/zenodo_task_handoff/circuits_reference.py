"""Evaluate the supplied circuit models with SI units."""

import cmath
import json
import math
from pathlib import Path


def frequency_response(p):
    result = []
    for omega in p["omega"]:
        s = 1j * omega
        impedance = {"R": lambda value: value, "L": lambda value: s * value,
                     "C": lambda value: 1 / (s * value)}
        series_kind, series_value = p["series"]
        series = impedance[series_kind](series_value)
        admittance = sum(1 / impedance[kind](value) for kind, value in p["shunt"])
        transfer = p["gain"] / (1 + series * admittance)
        result.append({"omega": omega, "real": transfer.real, "imaginary": transfer.imag,
                       "gain": abs(transfer), "phase_deg": math.degrees(cmath.phase(transfer))})
    return result


def step_response(p):
    delta = p["final"] - p["initial"]
    return [{"time_s": time, "state": p["initial"] - delta * math.expm1(-time / p["tau_s"])}
            for time in p["times"]]


def evaluate(kind, p):
    if kind == "frequency":
        return frequency_response(p)
    if kind == "step":
        return step_response(p)
    if kind == "divider":
        current = p["source"] / (p["r1"] + p["r2"])
        return [{"output_v": p["r2"] * current, "source_current_a": current,
                 "load_power_w": p["r2"] * current**2}]
    if kind == "controlled":
        ratio = p["r1"] / p["r2"]
        sense = p["source"] / (1 + ratio * (1 - p["gain"]))
        return [{"sense_v": sense, "output_v": p["gain"] * sense,
                 "r1_current_a": (p["source"] - sense) / p["r1"]}]
    if kind == "opamp":
        beta = p["r1"] / (p["r1"] + p["r2"])
        output = p["input"] / (beta + 1 / p["gain"])
        return [{"output_v": output, "differential_v": p["input"] - beta * output,
                 "load_current_a": output / p["load"]}]
    if kind == "superposition":
        total = p["r1"] + p["r2"]
        a, b = p["source1"] * p["r2"] / total, p["source2"] * p["r1"] / total
        return [{"from_source1_v": a, "from_source2_v": b, "node_v": a + b}]
    if kind == "state_matrix":
        return [{"a11": -p["r1"] / p["L"], "a12": -1 / p["L"],
                 "a21": 1 / p["C"], "a22": -1 / (p["r2"] * p["C"]),
                 "b1": 1 / p["L"], "b2": 0.0}]
    if kind == "poles":
        linear = p["r"] / p["L"]
        constant = 1 / (p["L"] * p["C"])
        radical = cmath.sqrt(linear * linear - 4 * constant)
        return [{"real_per_s": value.real, "imaginary_per_s": value.imag}
                for value in ((-linear - radical) / 2, (-linear + radical) / 2)]
    if kind == "capacitor_energy":
        return [{"time_s": row["time_s"], "energy_j": p["C"] * row["state"]**2 / 2}
                for row in step_response(p)]
    if kind == "settling":
        return [{"time_s": -p["tau_s"] * math.log(p["fraction_remaining"])}]
    raise ValueError(f"Unsupported circuit analysis: {kind}")


def main():
    root = Path(__file__).resolve().parent
    kind = json.loads((root / "computation.json").read_text())["kind"]
    p = json.loads((root / "benchmark/datasets/circuit.json").read_text())
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(evaluate(kind, p), allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
