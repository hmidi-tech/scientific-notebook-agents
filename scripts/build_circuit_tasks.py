"""Build independent electrical-circuit tasks from archived Lcapy examples."""

import argparse
import json
import math
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from scripts.build_zenodo_task_handoff import (
    FACTORY, ROOT, check_bytes, check_task, encoded, pack, sha, stage_task, write_file,
)

ARCHIVE = ROOT / "deliverables/zenodo-notebooks-complete.zip"
DATA_PATH = "benchmark/datasets/circuit.json"
FREQUENCIES = [10, 100, 1000, 10000]
FREQUENCY_INSTRUCTION = (
    "An ideal unit voltage source drives the listed series element into a shunt network. "
    "All shunt elements are in parallel from the output node to ground. Element values are "
    "ohms for R, henries for L, and farads for C. Multiply the shunt node voltage by gain "
    "to get the reported output. For each supplied angular frequency, use phasors with the "
    "exp(j omega t) convention and return omega, real, imaginary, gain (magnitude), and phase_deg. "
    "Keep the input frequency order."
)
STEP_INSTRUCTION = (
    "The circuit quantity follows a first-order step response with time constant tau_s. "
    "It starts at initial and approaches final. Return time_s and state at the listed times, "
    "in input order."
)
TIMES = [0, 0.1, 0.2, 0.5, 1, 2]
RECIPES = []


def add(source, cell, anchor, slug, kind, parameters, instruction, expected=None):
    RECIPES.append((source, cell, anchor, slug, kind, parameters, instruction, expected))


def frequency(source, cell, anchor, slug, series, shunt, gain, dc, tau, *, highpass=False):
    add(source, cell, anchor, slug, "frequency",
        {"series": series, "shunt": shunt, "gain": gain, "omega": FREQUENCIES},
        FREQUENCY_INSTRUCTION, (dc, tau, highpass))


def step(source, cell, anchor, slug, initial, final, tau, quantity):
    add(source, cell, anchor, slug, "step",
        {"initial": initial, "final": final, "tau_s": tau, "times": TIMES},
        quantity + " " + STEP_INSTRUCTION)


add(8027, 1, "R2 2 3 6", "divider_load_power", "divider",
    {"source": 1, "r1": 4, "r2": 6},
    "Analyze a series DC divider and take the output across r2. Return one row with output_v, "
    "source_current_a delivered to the divider, and load_power_w dissipated by r2.",
    [{"output_v": 0.6, "source_current_a": 0.1, "load_power_w": 0.06}])
frequency(8028, 0, "P1 2_2 0_2", "loaded_rc_response", ["R", 1000],
          [["C", 0.000001], ["R", 2000]], 1, 2/3, 1/1500)
add(8028, 0, "Rs 1 2", "loaded_rc_settling", "settling",
    {"tau_s": 1/1500, "fraction_remaining": 0.01},
    "Return one row with time_s when the loaded RC filter's step-output error reaches the specified fraction.")
add(8029, 0, "E1 2 0_2 x 0 4", "dependent_source_node_balance", "controlled",
    {"source": 8, "r1": 3, "r2": 1, "gain": 4},
    "The source fixes the left terminal at source volts. Resistor r1 connects it to the sense node. "
    "Resistor r2 connects the sense node to an ideal controlled output voltage equal to gain "
    "times the sense voltage. Return one row with sense_v, output_v, and r1_current_a (left to sense).",
    [{"sense_v": -1.0, "output_v": -4.0, "r1_current_a": 3.0}])
step(8030, 1, "L1 2 3 0.5", "rl_inductor_step_current", 0, 0.25, 0.125,
     "Evaluate the inductor current in amperes after the one-volt series RL step.")
add(8030, 1, "R1 1 2 4", "rl_current_rise_time", "settling",
    {"tau_s": 0.125, "fraction_remaining": 0.1},
    "Return one row with time_s at which the series RL current is within 10 percent of its final value.")
frequency(8031, 0, "L 1 2", "rl_resistor_response", ["L", 0.2], [["R", 40]], 1, 1, 0.005)
frequency(8032, 0, "E1 3 0_3 2 0 A", "buffered_loaded_rc_response", ["R", 1000],
          [["C", 0.000001], ["R", 3000]], 4/3, 1, 0.00075)
add(8034, 1, "C 3_a 0_4", "rlc_state_matrix", "state_matrix",
    {"r1": 3, "r2": 5, "L": 2, "C": 0.5},
    "The source drives series r1 and L, then parallel r2 and C. Derive the two-state model with "
    "state (inductor current, capacitor voltage), input source voltage and convention xdot=A x+B u. "
    "Return one object with a11, a12, a21, a22, b1, and b2 in that state order.",
    [{"a11": -1.5, "a12": -0.5, "a21": 2.0, "a22": -0.4, "b1": 0.5, "b2": 0.0}])
frequency(8035, 0, "C 1 2", "rc_highpass_phasors", ["C", 0.000001], [["R", 2000]],
          1, 1, 0.002, highpass=True)
add(8037, 0, "L1 3 0_1 8e-3", "ignition_natural_modes", "poles",
    {"r": 2, "C": 0.000001, "L": 0.008},
    "Find the two natural modes of the given series RLC circuit. Return real_per_s and imaginary_per_s "
    "for each pole. Sort the complex-conjugate modes by their imaginary part.",
    [{"real_per_s": -125.0, "imaginary_per_s": -math.sqrt(125000000 - 15625)},
     {"real_per_s": -125.0, "imaginary_per_s": math.sqrt(125000000 - 15625)}])
add(8039, 0, "R2 2 3_1 900", "noninverting_finite_gain", "opamp",
    {"input": 0.1, "r1": 100, "r2": 900, "load": 1000, "gain": 90},
    "For the noninverting amplifier with finite open-loop gain, use an ideal zero-current input "
    "and zero output resistance. The inverting input is the midpoint of the r2/r1 feedback ladder. "
    "Return output_v, differential_v (noninverting minus inverting), and load_current_a.",
    [{"output_v": 0.9, "differential_v": 0.01, "load_current_a": 0.0009}])
add(8040, 0, "V2 2 0_2 4", "source_contribution_balance", "superposition",
    {"source1": 8, "source2": 4, "r1": 3, "r2": 1},
    "Two grounded ideal voltage sources connect through r1 and r2 respectively to the same node. "
    "Use superposition and return one row with from_source1_v, from_source2_v, and node_v.",
    [{"from_source1_v": 2.0, "from_source2_v": 3.0, "node_v": 5.0}])
frequency(8041, 0, "L 2 0", "rl_inductor_phasors", ["R", 50], [["L", 0.3]],
          1, 1, 0.006, highpass=True)
step(8043, 0, "C1 1 2 1 2", "precharged_rc_capacitor_voltage", 2, 12, 2,
     "Compute capacitor voltage in the precharged RC circuit.")
add(8043, 0, "C1 1 2 1 2", "precharged_capacitor_energy", "capacitor_energy",
    {"initial": 2, "final": 12, "tau_s": 2, "times": TIMES, "C": 1},
    "The precharged capacitor voltage starts at initial and approaches final with time constant tau_s. "
    "Return time_s and energy_j stored in the capacitor at each listed time, in input order.")
frequency(8044, 0, "C 2 0", "unloaded_rc_frequency_response", ["R", 1000], [["C", 0.000001]], 1, 1, 0.001)
step(8046, 1, "C1 2 3 0.1", "rc_step_voltage", 0, 1, 0.4,
     "Evaluate capacitor voltage after the one-volt series RC step.")


def independent_oracle(kind, p, expected):
    if kind == "frequency":
        gain, tau, highpass = expected
        result = []
        for omega in p["omega"]:
            x = omega * tau
            denominator = 1 + x*x
            real, imaginary = (gain*x*x/denominator, gain*x/denominator) if highpass else (
                gain/denominator, -gain*x/denominator,
            )
            result.append({"omega": omega, "real": real, "imaginary": imaginary,
                           "gain": math.hypot(real, imaginary),
                           "phase_deg": math.degrees(math.atan2(imaginary, real))})
        return result
    if kind in {"step", "capacitor_energy"}:
        final = Decimal(str(p["final"]))
        initial = Decimal(str(p["initial"]))
        tau = Decimal(str(p["tau_s"]))
        result = []
        for time in p["times"]:
            value = final + (initial-final) * (-Decimal(str(time))/tau).exp()
            if kind == "capacitor_energy":
                result.append({"time_s": time, "energy_j": float(Decimal(str(p["C"])) * value**2 / 2)})
            else:
                result.append({"time_s": time, "state": float(value)})
        return result
    if kind == "settling":
        return [{"time_s": float(-Decimal(str(p["tau_s"])) * Decimal(str(p["fraction_remaining"])).ln())}]
    return expected


def tasks_from_archive(archive, reference, evaluator):
    sources = {row["notebook_id"]: row for row in json.loads(archive.read("manifest.json"))["notebooks"]}
    tasks = []
    for source_id, index, anchor, slug, kind, parameters, question, expected in RECIPES:
        source = sources[source_id]
        data = check_bytes(archive, source["path"], source["sha256"])
        cells = {row["id"]: row["source"] for row in json.loads(data)["cells"]}
        cell = cells[f"archived-{index}"]
        if anchor not in cell:
            raise ValueError(f"Circuit differs from the reviewed cell: {source_id}")
        repo, revision = source["source_repository"], source["source_revision"]
        terms = f"https://github.com/{repo}/blob/{revision}/LICENCE"
        notice = archive.read(f"code-licenses/{repo}/{revision}/LICENCE").decode()
        answer = independent_oracle(kind, parameters, expected)
        content = encoded(parameters)
        tasks.append({
            "id": f"task_zenodo_{source_id}_{slug}", "data_path": DATA_PATH, "oracle": answer,
            "instruction": question + "\n\nRead circuit.json. Write exactly the requested keys "
            "in a JSON array to pred_results/result.json. The input contains circuit parameters in SI units.\n",
            "preview": "circuit.json holds the numerical circuit parameters and any observation points.\n",
            "files": {DATA_PATH: content, "computation.json": encoded({"kind": kind}),
                      "gold_program.py": reference, "eval_script.py": evaluator,
                      "gold_results/result.json": encoded(answer)},
            "provenance": {
                "source_notebook_id": source_id, "source_path": source["source_path"],
                "source_url": f"https://github.com/{repo}/blob/{revision}/{source['source_path']}",
                "notebook_sha256": source["sha256"], "source_cell": index,
                "source_cell_sha256": sha(cell.encode()), "source_code_terms_url": terms,
                "source_code_notices": {"LICENCE": notice},
                "analysis_origin": "ANALYTICAL_EXAMPLE_FROM_ARCHIVED_CIRCUIT_TOPOLOGY",
                "input": {"license": "SYNTHETIC", "sha256": sha(content),
                          "terms_url": terms, "evidence_type": "SYNTHETIC_CIRCUIT_PARAMETERS"},
                "task_fingerprint": sha(encoded({"analysis": kind, "data": sha(content)})),
            },
        })
    return tasks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    reference = (FACTORY / "circuits_reference.py").read_text()
    evaluator = (FACTORY / "evaluator.py").read_text()
    worker = (FACTORY / "verification_worker.py").read_text()
    with ZipFile(ARCHIVE) as archive:
        tasks = tasks_from_archive(archive, reference, evaluator)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp, ThreadPoolExecutor(max_workers=5) as pool:
        work = Path(temp)
        accepted, rejected = [], []
        for task, evidence in zip(tasks, pool.map(lambda task: check_task(task, worker), tasks), strict=True):
            print(task["id"], evidence["status"], flush=True)
            if evidence["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                accepted.append(stage_task(task, work, evidence))
            else:
                rejected.append({"task_id": task["id"], **evidence})
        delivery = work / "delivery"
        delivery.mkdir()
        pack(work / "curator", delivery / "curator-tasks.zip", accepted)
        write_file(delivery, "verification-report.json", encoded({
            "verified_tasks": len(accepted), "tasks": accepted, "unresolved": rejected,
        }))
        delivery.rename(output)


if __name__ == "__main__":
    main()
