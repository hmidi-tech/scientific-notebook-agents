"""Analyze instrument samples from measured battery formation logs."""

import csv
import gzip
import json
import math
from bisect import bisect_left
from itertools import pairwise
from pathlib import Path


def phase(rows, step):
    return [row for row in rows if row["step"] == step]


def current_squared_exposure(rows):
    result = []
    for step in sorted({row["step"] for row in rows}):
        increments = [
            (b["time_s"]-a["time_s"])*(a["current_a"]**2+b["current_a"]**2)*5e5
            for a,b in pairwise(rows) if a["step"]==b["step"]==step
        ]
        result.append({"step": step,"a2_seconds_in_micro_units":math.fsum(increments)})
    return result


def cycle_counter_efficiency(rows):
    c = max(row["charge_ah"] for row in rows)
    d = max(row["discharge_ah"] for row in rows)
    e = max(row["charge_wh"] for row in rows)
    f = max(row["discharge_wh"] for row in rows)
    return [{"charge_efficiency":d/c,"energy_efficiency":f/e,"voltage_efficiency":(f/d)/(e/c)}]


def terminal_transition_resistance(rows):
    result = []
    for a,b in pairwise(rows):
        if a["step"]!=2 or b["step"]!=3:
            continue
        voltage = b["voltage_v"]-a["voltage_v"]
        current = b["current_a"]-a["current_a"]
        result.append({"time_s": b["time_s"],"delta_current_a":current,
                       "delta_voltage_v":voltage,"apparent_resistance_ohm":voltage/current})
    return result


def first_upward_crossings(rows, levels, output):
    result = {}
    for level in levels:
        for a,b in pairwise(rows):
            low,high = a["voltage_v"],b["voltage_v"]
            if low<level<=high:
                fraction = (level-low)/(high-low)
                result[level] = a[output]+fraction*(b[output]-a[output])
                break
    return result


def incremental_capacity_curve(rows):
    grid = [2.6,2.8,3.0,3.2,3.4]
    charge = first_upward_crossings(phase(rows,1),grid,"charge_ah")
    return [{"voltage_v":center,"dq_dv_mah_per_v":1000*(charge[high]-charge[low])/(high-low)}
            for low,center,high in zip(grid,grid[1:],grid[2:])]


def charge_voltage_crossing_times(rows):
    targets = [2.5,3,3.5]
    first = phase(rows,1)
    times = first_upward_crossings(first,targets,"time_s")
    return [{"threshold_v":v,"time_since_first_s":times[v]-first[0]["time_s"]} for v in targets]


def constant_voltage_decay(rows):
    selected = [row for row in phase(rows,2) if row["current_a"]>0]
    origin = selected[0]["time_s"]
    x = [row["time_s"]-origin for row in selected]
    y = [math.log(row["current_a"]) for row in selected]
    average_x = math.fsum(x)/len(x)
    average_y = math.fsum(y)/len(y)
    slope = math.fsum((a-average_x)*(b-average_y) for a,b in zip(x,y,strict=True))/math.fsum(
        (a-average_x)**2 for a in x)
    return [{"samples":len(x),"initial_fit_a":math.exp(average_y-slope*average_x),"decay_time_s":-1/slope}]


def matched_capacity_voltage_gap(rows):
    def curve(step, key):
        unique = {row[key]:row["voltage_v"] for row in phase(rows,step)}
        coordinates = sorted(unique)
        lo,hi = coordinates[0],coordinates[-1]
        return [(x-lo)/(hi-lo) for x in coordinates], [unique[x] for x in coordinates]

    def interpolate(xs,ys,target):
        i = bisect_left(xs,target)
        if i==0 or xs[i]==target:
            return ys[i]
        return ys[i-1]+(ys[i]-ys[i-1])*(target-xs[i-1])/(xs[i]-xs[i-1])

    charge_x,charge_y = curve(1,"charge_ah")
    discharge_x,discharge_y = curve(3,"discharge_ah")
    x = sorted(set(charge_x)|{1-v for v in discharge_x})
    gap = [interpolate(charge_x,charge_y,v)-interpolate(discharge_x,discharge_y,1-v) for v in x]
    integrated = math.fsum((b-a)*(u+v)/2 for (a,u),(b,v) in pairwise(zip(x,gap,strict=True)))
    return [{"integrated_voltage_gap_v":integrated}]


def instrument_voltage_derivative_audit(rows):
    result = []
    for step in sorted({row["step"] for row in rows}):
        errors = []
        for a,b in pairwise(rows):
            if a["step"]==b["step"]==step and b["rate_v_s"] is not None and b["time_s"]>a["time_s"]:
                errors.append(abs(b["rate_v_s"]-(b["voltage_v"]-a["voltage_v"])/(b["time_s"]-a["time_s"])))
        if errors:
            result.append({"step":step,"intervals":len(errors),
                           "mean_absolute_error_v_s":math.fsum(errors)/len(errors)})
    return result


METHODS = {method.__name__: method for method in (
    current_squared_exposure, cycle_counter_efficiency, terminal_transition_resistance,
    incremental_capacity_curve, charge_voltage_crossing_times, constant_voltage_decay,
    matched_capacity_voltage_gap, instrument_voltage_derivative_audit,
)}


def main():
    config = json.loads(Path("computation.json").read_text())
    input_path = Path("benchmark/datasets/input.csv.gz")
    with gzip.open(input_path, mode="rt", newline="") as stream:
        sample = [{key: int(value) if key=="step" else float(value) if value else None
                   for key,value in row.items()} for row in csv.DictReader(stream)]
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(METHODS[config["method"]](sample), allow_nan=False))


if __name__ == "__main__":
    main()
