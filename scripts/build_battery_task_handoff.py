"""Compile the joint capacity task from verified battery-formation notebooks."""

import argparse
import csv
import gzip
import io
import json
import re
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, localcontext
from pathlib import Path

from scripts.build_zenodo_task_handoff import (
    FACTORY,
    IMAGE_ID,
    IMAGE_TAG,
    ROOT,
    check_task,
    docker,
    encoded,
    pack,
    sha,
    stage_task,
    write_file,
)

DATA = ROOT / "data/raw/track-b-battery-8276087"
DATA_PATH = "benchmark/datasets/input.csv.gz"
URL = "https://doi.org/10.5281/zenodo.8276087"
REQUIRED_EXPRESSIONS = (
    "C=np.trapz(x=charge_time, y=charge_current)",
    "D=np.trapz(x=discharge_time, y=discharge_current)",
    "C=C*1000/3600",
    "D=D*1000/3600",
)
STEP_CONFIGURATIONS = {
    "ifstep[i]==1orstep[i]==2:": ((1, 2), (3,), "elifstep[i]==3:"),
    "ifstep[i]==1orstep[i]==2orstep[i]==3orstep[i]==4:": (
        (1, 2, 3, 4), (7, 8), "elifstep[i]==7orstep[i]==8:",
    ),
}


def verified_file(name, receipt):
    if Path(name).name != name:
        raise ValueError("Invalid Zenodo file name")
    data = (DATA / name).read_bytes()
    if sha(data) != receipt["sha256"] or len(data) != receipt["bytes"]:
        raise ValueError(f"Source file hash mismatch: {name}")
    return data


def project_capacity_data(data, charge_steps, discharge_steps):
    src = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    projection = io.StringIO(newline="")
    writer = csv.writer(projection, lineterminator="\n")
    writer.writerow(["step", "time_s", "current_a"])
    first, previous = {}, {}
    totals = {True: Decimal(0), False: Decimal(0)}
    with localcontext(prec=50):
        for record in src:
            step = int(record["Step_Index"])
            if step not in (*charge_steps, *discharge_steps):
                continue
            time, current = (record[field] for field in ("Test_Time(s)", "Current(A)"))
            phase = step in charge_steps
            x, y = Decimal(time), Decimal(current)
            if phase in previous:
                old_x, old_y = previous[phase]
                if x < old_x:
                    raise ValueError("Times must be nondecreasing within each phase")
                totals[phase] += (x - old_x) * (old_y + y)
            else:
                first[phase] = x
            previous[phase] = x, y
            writer.writerow((step, time, current))
        oracle = {"charge_mah": float(totals[True] * 5 / 36),
                  "signed_discharge_mah": float(totals[False] * 5 / 36)}
    if set(first) != {True, False}:
        raise ValueError("The archived program requires both charge and discharge samples")
    for phase, start in first.items():
        if previous[phase][0] <= start:
            raise ValueError("Times must be nondecreasing with positive span within each phase")
    if oracle["charge_mah"] <= 0 or oracle["signed_discharge_mah"] >= 0:
        raise ValueError("Unexpected sign for an archived measured capacity")
    return projection.getvalue(), [oracle]


def build_one(name, receipts, catalog):
    match = re.fullmatch(r"Cell([0-9]+)_formation\.ipynb", name)
    cell_number = int(match[1])
    notebook = json.loads(verified_file(name, receipts[name]))
    cells = [(index, "".join(row["source"])) for index, row in enumerate(notebook["cells"])
             if row["cell_type"] == "code"]
    code = "\n".join(source for _, source in cells)
    lines = {line.replace(" ", "") for line in code.splitlines()}
    for expression in REQUIRED_EXPRESSIONS:
        if not any(expression.replace(" ", "") in text.replace(" ", "") for _, text in cells):
            raise ValueError(f"Unreviewed capacity convention: {expression}")
    settings = [
        (charge, discharge) for condition, (charge, discharge, branch) in STEP_CONFIGURATIONS.items()
        if condition in lines and branch in lines
    ]
    if len(settings) != 1:
        raise ValueError("Unreviewed or contradictory phase selection")
    charge_steps, discharge_steps = settings[0]
    source = catalog[name]
    if source["notebook_sha256"] != receipts[name]["sha256"]:
        raise ValueError("Published notebook differs from the team's archived source")
    filenames = set(re.findall(r"read_csv\(['\"]([^'\"]+\.csv)['\"]", code, flags=re.I))
    if len(filenames) != 1:
        raise ValueError("Notebook must name one explicit input file")
    original_name = next(iter(filenames))
    actual_name, = (key for key in receipts if key.casefold() == original_name.casefold())
    dataset = receipts[actual_name]
    raw = verified_file(actual_name, dataset)
    csv_text, oracle = project_capacity_data(raw, charge_steps, discharge_steps)
    recorded_output = "\n".join(
        "".join(output.get("text", [])) for row in notebook["cells"]
        for output in row.get("outputs", []) if output.get("output_type") == "stream"
    )
    archived_numbers = {}
    for label, key in (("Charge", "charge_mah"), ("Discharge", "signed_discharge_mah")):
        values = re.findall(rf"^{label} capacity: (-?\d+(?:\.\d+)?) mAh\.", recorded_output, re.M)
        if len(values) == 1:
            archived_numbers[key] = float(values[0])
            if round(oracle[0][key], 2) != archived_numbers[key]:
                raise ValueError(f"{label} calculation differs from the archived output")
    table = csv_text.encode()
    compressed = gzip.compress(table, compresslevel=4, mtime=0)
    if len(compressed) > 9_990_000:
        raise ValueError("Compressed input exceeds the solver export budget")
    configuration = {"charge_steps": charge_steps, "discharge_steps": discharge_steps}
    fingerprint = sha(b"battery-capacity-v1\0" + table)
    return {
        "id": f"task_zenodo_8276087_cell{cell_number}_signed_capacities",
        "instruction": (
            f"Recompute charge and signed discharge capacities for measured battery cell {cell_number}.\n\n"
            "Read the gzip-compressed input.csv.gz from the supplied dataset directory. "
            f"Use step values {', '.join(map(str, charge_steps))} for charge and "
            f"{', '.join(map(str, discharge_steps))} for discharge. "
            "In each phase, preserve measurement order and "
            "use all selected rows, regardless of the recorded cycle. "
            "compute the trapezoidal integral of current_a over time_s. Divide each signed "
            "integral by 3.6 to obtain mAh. Preserve the discharge sign and do not round the values.\n\n"
            "Write pred_results/result.json as a one-element array containing an object with "
            "exactly two numeric keys, charge_mah and signed_discharge_mah.\n"
        ),
        "preview": "Measured sample columns: step, time_s, current_a.\n",
        "data_path": DATA_PATH,
        "files": {
            DATA_PATH: compressed,
            "gold_program.py": (FACTORY / "battery_reference.py").read_text(),
            "eval_script.py": (FACTORY / "evaluator.py").read_text(),
            "computation.json": encoded(configuration).decode(),
            "gold_results/result.json": encoded(oracle).decode(),
        },
        "oracle": oracle,
        "provenance": {
            "source_notebook_id": source["notebook_id"],
            "archived_rounded_output_mah": archived_numbers,
            "source_path": name, "source_url": URL,
            "notebook_sha256": receipts[name]["sha256"], "source_code_terms": "CC-BY-4.0",
            "source_cell_sha256": {str(index): sha(text.encode()) for index, text in cells
                                   if "read_csv" in text or "charge_current.append" in text
                                   or "np.trapz" in text},
            "input": {**dataset, "license": "CC-BY-4.0", "terms_url": URL,
                      "projected_columns": ["step", "time_s", "current_a"],
                      "projection_sha256": sha(table), "archive_sha256": sha(compressed)},
            "task_fingerprint": fingerprint,
        },
    }


PULSE_PHASES = {
    "charge": (1, 2, 1, [0, 2, 5, 10, 20, 50, 70, 90, 95]),
    "discharge": (7, 8, 2, [5, 10, 20, 50, 70, 90, 95, 98]),
}


def project_pulse_data(raw, off_step, on_step, minimum, percentages):
    columns = ["step", "current_a", "previous_current_a", "voltage_v"]
    projection = io.StringIO(newline="")
    writer = csv.writer(projection, lineterminator="\n")
    writer.writerow(columns)
    voltage, boundaries = [], {off_step: [], on_step: []}
    previous = ""
    start = 0
    source = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    for record in source:
        step, current = int(record["Step_Index"]), record["Current(A)"]
        if step in (off_step, on_step):
            end = len(voltage)
            if previous and float(previous) != float(current):
                if minimum == 1 and end == start:
                    raise ValueError("Archived charge calculation would record an empty segment")
                if end - start >= minimum:
                    boundaries[step].append((start, end - 1))
                    start = end
            voltage.append(record["Voltage(V)"])
            writer.writerow((step, current, previous, voltage[-1]))
        previous = current
    on, off = boundaries[on_step], boundaries[off_step]
    if not on or len(off) < len(on):
        raise ValueError("Archived pulse calculation has unmatched segments")
    results = []
    for percent in percentages:
        index = round(len(on) * percent / 100)
        if index >= len(on):
            raise ValueError("Too few pulses for the specified cycle checkpoints")
        start_off, end_off = off[index]
        end_on = Decimal(voltage[on[index][1]])
        results.append({"percent": percent, "cycle_index": index,
                        "ir_drop_v": float(end_on - Decimal(voltage[start_off])),
                        "pseudo_ir_drop_v": float(end_on - Decimal(voltage[end_off]))})
    return projection.getvalue().encode(), results


def build_pulse(name, receipts, catalog, phase):
    source = catalog[name]
    notebook = json.loads(verified_file(name, receipts[name]))
    if source["notebook_sha256"] != receipts[name]["sha256"]:
        raise ValueError("Published notebook differs from the team's archived source")
    cells = [(index, "".join(row["source"])) for index, row in enumerate(notebook["cells"])
             if row["cell_type"] == "code"]
    code = "\n".join(text for _, text in cells)
    off, on, minimum, percentages = PULSE_PHASES[phase]
    group = f"CC_{phase}_potential"
    compact = re.sub(r"[ \t]", "", code)
    threshold = "" if minimum == 1 else "andlen(tempcurr)>1andlen(tempvolt)>1"
    required = (
        f"ifstep[i]=={off}orstep[i]=={on}:",
        f"ifcurrent[i]!=current[i-1]andstep[i]=={off}andi>0{threshold}:",
        f"elifcurrent[i]!=current[i-1]andstep[i]=={on}andi>0{threshold}:",
        f"{group}_off.append(tempvolt)",
        f"{group}_on.append(tempvolt)",
        f"{group}_on[i][-1]-{group}_off[i][0]",
        f"{group}_on[i][-1]-{group}_off[i][-1]",
    )
    if not all(expression in compact for expression in required):
        raise ValueError("No matching reviewed archived pulse calculation")
    csv_name, = set(re.findall(r"read_csv\(['\"]([^'\"]+\.csv)['\"]", code, flags=re.I))
    actual_name, = (key for key in receipts if key.casefold() == csv_name.casefold())
    dataset = receipts[actual_name]
    data, oracle = project_pulse_data(
        verified_file(actual_name, dataset), off, on, minimum, percentages,
    )
    compressed = gzip.compress(data, compresslevel=4, mtime=0)
    if len(compressed) > 9_990_000:
        raise ValueError("Compressed input exceeds the solver export budget")
    cell = re.fullmatch(r"Cell([0-9]+)_formation\.ipynb", name)[1]
    configuration = {"on_step": on, "minimum": minimum, "percentages": percentages}
    columns = ["step", "current_a", "previous_current_a", "voltage_v"]
    return {
        "id": f"task_zenodo_8276087_cell{cell}_{phase}_voltage_drops",
        "instruction": (
            f"Recompute the {phase} pulse voltage drops for measured battery cell {cell}.\n\n"
            "Read the gzip-compressed input.csv.gz in measurement order. Only the phase's "
            "rows are included; previous_current_a is the current of the previous raw row "
            "and is empty if there is no previous raw row. Keep a buffer of phase voltages. "
            f"When current_a differs numerically from a nonempty previous_current_a and the "
            f"buffer contains at least {minimum} measurement(s), save the buffer before adding "
            f"the current voltage. A row with step {on} saves an on segment; a row with step "
            f"{off} saves an off segment. Clear the buffer after saving. At end of file, "
            "discard the remaining buffer. Pair on and off segments by their order within "
            "each list, starting at index zero. For each of "
            f"{', '.join(map(str, percentages))}% (read these as separate percentages), take "
            "round(number of on segments * percent / 100), with ties to even. At that index "
            "compute ir_drop_v as last on voltage minus first off voltage and pseudo_ir_drop_v "
            "as last on voltage minus last off voltage.\n\n"
            "Write pred_results/result.json as an array of objects in percentage order. Each "
            "object must contain integer percent and cycle_index, and numeric ir_drop_v and "
            "pseudo_ir_drop_v in volts.\n"
        ),
        "preview": "Measured sample columns: " + ", ".join(columns) + ".\n",
        "data_path": DATA_PATH,
        "files": {
            DATA_PATH: compressed,
            "gold_program.py": (FACTORY / "battery_pulse_reference.py").read_text(),
            "eval_script.py": (FACTORY / "evaluator.py").read_text(),
            "computation.json": encoded(configuration).decode(),
            "gold_results/result.json": encoded(oracle).decode(),
        },
        "oracle": oracle,
        "provenance": {
            "source_notebook_id": source["notebook_id"], "source_path": name, "source_url": URL,
            "notebook_sha256": receipts[name]["sha256"], "source_code_terms": "CC-BY-4.0",
            "source_cell_sha256": {str(index): sha(text.encode()) for index, text in cells
                                   if "read_csv" in text or group in text},
            "input": {**dataset, "license": "CC-BY-4.0", "terms_url": URL,
                      "projected_columns": columns, "projection_sha256": sha(data),
                      "archive_sha256": sha(compressed)},
            "task_fingerprint": sha(f"battery-{phase}-drops-v1\0".encode() + data),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--family", choices=("capacity", *PULSE_PHASES), default="capacity")
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new output directory within the project")
    if docker("image", "inspect", "--format", "{{.Id}}", IMAGE_TAG).strip() != IMAGE_ID:
        raise ValueError("Recorded Docker image unavailable")
    receipts = json.loads((DATA / "inputs.json").read_text())
    with tarfile.open(args.team, "r:gz") as archive:
        member = archive.getmember("candidate-specifications/candidates-1020.json")
        if not member.isfile() or member.size > 3_000_000:
            raise ValueError("Unexpected team candidate catalog")
        specs = json.load(archive.extractfile(member))
    catalog = {Path(row["source_path"]).name: row for row in specs
               if row["repository"] == "zenodo/8276087" and row["method"] == "trapz"}
    tests = (FACTORY / "verification_worker.py").read_text()
    names = sorted(name for name in receipts if re.fullmatch(r"Cell[0-9]+_formation\.ipynb", name))
    accepted, failures = [], []

    def validate(name):
        try:
            if args.family == "capacity":
                task = build_one(name, receipts, catalog)
            else:
                task = build_pulse(name, receipts, catalog, args.family)
            return task, check_task(task, tests)
        except (KeyError, ValueError, OSError, ArithmeticError) as error:
            return None, {"source": name, "reason": str(error)}

    with tempfile.TemporaryDirectory(prefix=".battery-handoff-", dir=out.parent) as temp:
        work = Path(temp)
        (work / "solver").mkdir()
        (work / "curator").mkdir()
        deliver = work / "delivery"
        deliver.mkdir()
        with ThreadPoolExecutor(max_workers=4) as pool:
            for task, evidence in pool.map(validate, names):
                if task is None:
                    failures.append(evidence)
                elif evidence["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                    accepted.append(stage_task(task, work, evidence))
                    print(task["id"], evidence["status"], flush=True)
                else:
                    failures.append({"id": task["id"], **evidence})
        report = {"verified_tasks": len(accepted), "tasks": accepted, "unresolved": failures}
        write_file(deliver, "verification-report.json", encoded(report))
        write_file(work / "solver", "README.md", "# Battery task inputs\n")
        write_file(work / "solver", "ATTRIBUTION.json",
                   encoded({row["task_id"]: row["dataset"] for row in accepted}))
        pack(work / "solver", deliver / "sio-solver-inputs.zip", accepted, blinded=True)
        pack(work / "curator", deliver / "curator-tasks.zip", accepted)
        deliver.rename(out)
    print(len(accepted), "verified battery task instances", flush=True)


if __name__ == "__main__":
    main()
