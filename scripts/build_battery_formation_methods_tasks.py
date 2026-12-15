"""Build battery formation methods with independently verified measured inputs."""

import argparse
import csv
import gzip
import io
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from scripts.build_battery_log_handoff import source_pairs
from scripts.build_battery_task_handoff import DATA, DATA_PATH, URL, verified_file
from scripts.build_zenodo_task_handoff import (
    FACTORY, ROOT, check_task, encoded, pack, sha, stage_task, write_file,
)


RECIPES = {
    "current_squared_exposure": (237, ("step","time_s","current_a"),
        "Estimate the relative resistive heating exposure without assuming an internal "
        "resistance. Integrate the squared current by the trapezoidal rule over consecutive "
        "measurement pairs of the same step, summing separately for each step. Report step "
        "and a2_seconds_in_micro_units, defined as the integral in A^2*s multiplied by 1e6, "
        "ordered by integer step."),
    "cycle_counter_efficiency": (230, ("charge_ah","discharge_ah","charge_wh","discharge_wh"),
        "The file contains one formation cycle with cumulative, nonnegative instrument "
        "counters. Use the maximum counter readings as complete totals. Return "
        "charge_efficiency (discharge/charge ampere-hours), energy_efficiency "
        "(discharge/charge watt-hours), and voltage_efficiency (the ratio of output "
        "to input mean voltage, each mean energy divided by its respective capacity)."),
    "terminal_transition_resistance": (229, ("step","time_s","current_a","voltage_v"),
        "For each adjacent instrument transition from step 2 to step 3, return the "
        "new sample's time_s, delta_current_a and delta_voltage_v (new minus old), "
        "and apparent_resistance_ohm computed as the ratio of voltage change over "
        "current change. Preserve input order. This is an apparent switching ratio "
        "for the recorded interval, which includes slower polarization."),
    "incremental_capacity_curve": (229, ("step","voltage_v","charge_ah"),
        "Estimate the incremental capacity curve in charge step 1. For each voltage "
        "2.6, 2.8, 3.0, 3.2, and 3.4 V, locate the first upward crossing from below "
        "to at or above that voltage and linearly interpolate the cumulative charge "
        "counter. At each of the three interior grid voltages, use the neighboring "
        "grid points for a centered derivative. Return voltage_v and dq_dv_mah_per_v, "
        "converted to milliampere-hour per volt, in voltage order."),
    "charge_voltage_crossing_times": (237, ("step","time_s","voltage_v"),
        "Use only step 1. For each voltage target 2.5, 3.0, 3.5 V, find the first "
        "adjacent upward crossing from below to at or above the target. Linearly "
        "interpolate the timestamp, subtract the first timestamp in step 1, and "
        "return threshold_v and time_since_first_s in the given target order."),
    "constant_voltage_decay": (223, ("step","time_s","current_a"),
        "Fit a descriptive exponential decay of positive current in step 2 by "
        "unweighted least squares on log(current_a) against elapsed time. Set "
        "elapsed time zero at the first eligible sample. Report samples, "
        "initial_fit_a (the exponentiated intercept), and decay_time_s "
        "(negative reciprocal of the fitted slope)."),
    "matched_capacity_voltage_gap": (230, ("step","voltage_v","charge_ah","discharge_ah"),
        "Compare branch voltages at matched fractional charge. In step 1, use "
        "charge_ah and in step 3 use discharge_ah. Within each step keep the final "
        "voltage for repeated capacity readings. Independently normalize each step's "
        "unique capacity values by subtracting its minimum and dividing by its range; "
        "reverse the resulting fraction for the discharge branch. Interpolate each "
        "voltage curve linearly in its fraction and integrate charge minus discharge "
        "voltage over [0,1], using the union of both knots. Return integrated_voltage_gap_v."),
    "instrument_voltage_derivative_audit": (114, ("step","time_s","voltage_v","rate_v_s"),
        "Within each step, compare the logged voltage derivative at each later "
        "sample with the backward secant voltage slope from the preceding sample. "
        "Use only adjacent pairs in that step with positive time separation and a "
        "present derivative on the later sample. Return step, intervals and "
        "mean_absolute_error_v_s, excluding any step without eligible pairs and "
        "sorting by step."),
}

SOURCE_COLUMNS = {
    "step":"Step_Index","time_s":"Test_Time(s)","current_a":"Current(A)","voltage_v":"Voltage(V)",
    "charge_ah":"Charge_Capacity(Ah)","discharge_ah":"Discharge_Capacity(Ah)",
    "charge_wh":"Charge_Energy(Wh)","discharge_wh":"Discharge_Energy(Wh)","rate_v_s":"dV/dt(V/s)",
}


def oracle(method, projection):
    table = np.genfromtxt(io.StringIO(projection), names=True, delimiter=",")
    if method == "current_squared_exposure":
        results = []
        for step in np.unique(table["step"]):
            matching = (table["step"][:-1]==step)&(table["step"][1:]==step)
            sums = np.diff(table["time_s"])*((table["current_a"][:-1]*1e3)**2+(table["current_a"][1:]*1e3)**2)/2
            results.append({"step":int(step),"a2_seconds_in_micro_units":float(sums[matching].sum())})
        return results
    if method == "cycle_counter_efficiency":
        values = [table[column].max() for column in ("charge_ah","discharge_ah","charge_wh","discharge_wh")]
        charge,discharge,spent,gained = values
        ah,wh = discharge/charge,gained/spent
        return [{"charge_efficiency":float(ah),"energy_efficiency":float(wh),"voltage_efficiency":float(wh/ah)}]
    if method == "terminal_transition_resistance":
        matching = (table["step"][:-1]==2)&(table["step"][1:]==3)
        return [{"time_s":float(t),"delta_current_a":float(i),"delta_voltage_v":float(v),
                 "apparent_resistance_ohm":float(v/i)}
                for t,i,v in zip(table["time_s"][1:][matching],np.diff(table["current_a"])[matching],
                                 np.diff(table["voltage_v"])[matching],strict=True)]
    if method in {"incremental_capacity_curve","charge_voltage_crossing_times"}:
        key = "charge_ah" if method=="incremental_capacity_curve" else "time_s"
        selected = table[table["step"]==1]
        voltage = selected["voltage_v"]
        rising = voltage>np.maximum.accumulate(np.r_[-np.inf,voltage[:-1]])
        grid = [2.6,2.8,3.0,3.2,3.4] if key=="charge_ah" else [2.5,3.0,3.5]
        crossing = []
        for target in grid:
            # The first new historical maximum at or above the target defines the bracket.
            above = np.nonzero(rising&(voltage>=target))[0][0]
            crossing.append(np.interp(target,voltage[above-1:above+1],selected[key][above-1:above+1]))
        if key == "charge_ah":
            return [{"voltage_v":grid[i],"dq_dv_mah_per_v":float(1000*(crossing[i+1]-crossing[i-1])/
                                                                 (grid[i+1]-grid[i-1]))}
                    for i in range(1,len(grid)-1)]
        return [{"threshold_v":v,"time_since_first_s":float(t-selected[key][0])}
                for v,t in zip(grid,crossing,strict=True)]
    if method == "constant_voltage_decay":
        sample = table[(table["step"]==2)&(table["current_a"]>0)]
        x = sample["time_s"]-sample["time_s"][0]
        slope,intercept = np.linalg.lstsq(np.stack((x,np.ones_like(x)),axis=1),np.log(sample["current_a"]),rcond=None)[0]
        return [{"samples":len(sample),"initial_fit_a":float(np.exp(intercept)),"decay_time_s":float(-1/slope)}]
    if method == "matched_capacity_voltage_gap":
        def integration(step, column):
            sample = table[table["step"]==step]
            ordered, backward = np.unique(sample[column][::-1],return_index=True)
            x = (ordered-ordered[0])/(ordered[-1]-ordered[0])
            y = sample["voltage_v"][::-1][backward]
            return float(np.trapezoid(y,x))
        return [{"integrated_voltage_gap_v":integration(1,"charge_ah")-integration(3,"discharge_ah")}]
    if method == "instrument_voltage_derivative_audit":
        steps = table["step"]
        dt = np.diff(table["time_s"])
        rates = table["rate_v_s"][1:]
        result = []
        for step in np.unique(steps):
            mask = (steps[1:]==step)&(steps[:-1]==step)&(dt>0)&np.isfinite(rates)
            errors = rates[mask]-np.diff(table["voltage_v"])[mask]/dt[mask]
            if len(errors):
                result.append({"step":int(step),"intervals":len(errors),
                               "mean_absolute_error_v_s":float(np.abs(errors).mean())})
        return result
    raise ValueError("Unknown battery method")


def make_task(method, pair, receipts, template):
    cell, notebook_name, dataset_name, notebook = pair
    _, columns, instruction = RECIPES[method]
    dataset = receipts[dataset_name]
    raw = verified_file(dataset_name,dataset).decode("utf-8-sig")
    source = csv.DictReader(io.StringIO(raw,newline=""))
    projected = io.StringIO(newline="")
    writer = csv.writer(projected,lineterminator="\n")
    writer.writerow(columns)
    for record in source:
        if record["Cycle_Index"]!="1":
            raise ValueError("Expected a one-cycle log")
        writer.writerow([record[SOURCE_COLUMNS[key]] for key in columns])
    data = projected.getvalue().encode()
    solution = oracle(method,projected.getvalue())
    notebook_data = json.loads(verified_file(notebook_name,receipts[notebook_name]))
    anchor = notebook["anchor_cell"]
    anchor_source = "".join(notebook_data["cells"][anchor]["source"])
    task_id = f"task_zenodo_8276087_cell{cell}_{method}"
    compressed = gzip.compress(data,compresslevel=3,mtime=0)
    return {
        "id":task_id, "instruction":(
            f"Analyze the published measurements for battery cell {cell}. Read the supplied "
            f"gzip-compressed CSV input.csv.gz preserving row order. {instruction}\n\n"
            "Write pred_results/result.json as an array using exactly the specified keys.\n"
        ), "data_path":DATA_PATH,"preview":"CSV columns: " + ", ".join(columns) + "\n",
        "oracle":solution,
        "files":{
            DATA_PATH:compressed,"gold_program.py":template["reference"],
            "eval_script.py":template["evaluator"],"computation.json":encoded({"method":method}),
            "gold_results/result.json":encoded(solution),
        },
        "provenance":{
            "source_notebook_id":notebook["notebook_id"],"source_path":notebook_name,
            "source_url":URL,"source_notebook_receipt":receipts[notebook_name],
            "source_code_terms":"CC-BY-4.0","source_cell_sha256":{str(anchor):sha(anchor_source.encode())},
            "notebook_sha256":receipts[notebook_name]["sha256"],
            "analysis_origin":"NEW_ANALYSIS_OF_PUBLISHED_MEASUREMENTS",
            "input":{**dataset,"license":"CC-BY-4.0","terms_url":URL,
                     "projected_columns":columns,"projection_sha256":sha(data),"archive_sha256":sha(compressed)},
            "task_fingerprint":sha(method.encode()+b"\0"+data),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new output directory inside the project")
    receipts = json.loads((DATA/"inputs.json").read_text())
    pairs = {pair[0]:pair for pair in source_pairs(args.team,receipts)[0]}
    template = {key:(FACTORY/f).read_text() for key,f in {
        "reference":"battery_formation_reference.py","evaluator":"evaluator.py","worker":"verification_worker.py",
    }.items()}
    candidates = [make_task(method,pairs[cell],receipts,template) for method,(cell,_,_) in RECIPES.items()]
    accepted, rejected = [], []
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary, ThreadPoolExecutor(max_workers=4) as executor:
        work = Path(temporary)
        for candidate,evidence in zip(candidates,executor.map(
                lambda task:check_task(task,template["worker"]),candidates),strict=True):
            print(candidate["id"],evidence["status"],flush=True)
            if evidence["status"]=="REFERENCE_AND_EVALUATOR_VALIDATED":
                accepted.append(stage_task(candidate,work,evidence))
            else:
                rejected.append({"task_id":candidate["id"],**evidence})
        delivery = work/"delivery"
        delivery.mkdir()
        pack(work/"curator",delivery/"curator-tasks.zip",accepted)
        write_file(delivery,"verification-report.json",encoded({
            "verified_tasks":len(accepted),"tasks":accepted,"unresolved":rejected,
        }))
        delivery.rename(out)


if __name__=="__main__":
    main()
