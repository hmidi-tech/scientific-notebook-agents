"""Verify circuit-design diagnostics anchored to Lcapy notebooks."""

import argparse
from pathlib import Path

from scripts.build_distinct_mechanics_tasks import validate_models
from scripts.build_zenodo_task_handoff import ROOT


RECIPES = {
    "thevenin_maximum_power_match": (
        8027,1,"R2 2 3 6",{"source":16,"resistors":[12,4]},
        "A DC source drives a series divider with upper and lower resistors. Attach an "
        "adjustable load from the midpoint to ground in parallel with the lower resistor. "
        "Find load resistance maximizing its dissipated power and that power. Return one "
        "row with load_ohm and peak_load_w.",
        [{"load_ohm":3.0,"peak_load_w":4/3}],
    ),
    "wheatstone_bridge_null_calibration": (
        8038,0,"R1 1 x",{"source":20,"arms":[2,3,4,5]},
        "A DC source powers two separate series branches in parallel. Arms [a,b,c,d] "
        "list left upper, left lower, right upper, right lower resistances. Return "
        "open_bridge_v (left midpoint minus right) and balancing_arm_ohm "
        "(new right lower resistance that nulls the bridge).",
        [{"open_bridge_v":8/9,"balancing_arm_ohm":6.0}],
    ),
    "analog_lowpass_group_delay": (
        8044,2,"cct.C.V",{"resistance":8,"capacitance":.25,"omega":[0,.5,1.5]},
        "For the series RC low-pass with capacitor output, evaluate group delay "
        "minus d phase/d angular frequency under the exp(j omega t) convention. "
        "Return omega and delay_s in input order.",
        [{"omega":0,"delay_s":2.0},{"omega":.5,"delay_s":1.0},{"omega":1.5,"delay_s":.2}],
    ),
    "abcd_two_port_cascade": (
        8032,0,"Rout",{"elements":[["series",2],["shunt",3],["series",1]]},
        "Build the ABCD matrix for a cascade of two-port elements, ordered left to right. "
        "The convention is [V_in,I_in] = ABCD*[V_out,I_out], where I_out points toward "
        "the load. Each series value is a resistance and each shunt value is a "
        "conductance. Return one row with a,b,c,d, in row-major matrix order.",
        [{"a":7,"b":9,"c":3,"d":4}],
    ),
    "bilinear_filter_discrete_response": (
        8046,2,"cct[2]",{"tau_s":1,"sample_s":1,"samples":[1,1,0,-1]},
        "Use the bilinear substitution s=(2/sample_s)*(1-z^-1)/(1+z^-1) to "
        "discretize H(s)=1/(1+tau_s*s). Assume initial rest and process samples in "
        "order. Return zero-based sample and output for each value.",
        [{"sample":0,"output":1/3},{"sample":1,"output":7/9},{"sample":2,"output":16/27},
         {"sample":3,"output":-11/81}],
    ),
    "johnson_noise_equivalent_bandwidth": (
        8026,0,"C1 1 2",{"resistance":2,"capacitance":.5,"kelvin":300,"boltzmann":1.380649e-23},
        "A resistor produces one-sided Johnson voltage-noise density 4*k*T*R in "
        "V^2/Hz at the input of an ideal first-order RC low-pass with the given R and C. "
        "Integrate the filtered density over all nonnegative frequencies. Return one "
        "row with variance_v2 expressed in units of 10^-21 V^2.",
        [{"variance_v2":8.283894}],
    ),
    "kalman_state_controllability": (
        8034,11,"ss.state_equations",{"systems":[[0,1,0,0,0,1],[1,0,0,2,1,0],[1,1,1,-1,2,1]]},
        "For each two-state linear system, the six values are the entries of A in "
        "row-major order then the entries of its single-input column B. Form the "
        "controllability matrix [B, A B]. Return zero-based system, determinant "
        "of that matrix, and controllable (Boolean).",
        [{"system":0,"determinant":-1,"controllable":True},
         {"system":1,"determinant":0,"controllable":False},
         {"system":2,"determinant":-1,"controllable":True}],
    ),
    "series_resonance_half_power_bandwidth": (
        8037,2,"partfrac",{"R":3,"L":1,"C":.25},
        "For a series RLC driven by constant AC voltage, find the frequencies "
        "on both sides of resonance where resistor power is half its peak value. "
        "Return one row with lower_omega, upper_omega, and quality_factor "
        "defined as the resonant frequency over the half-power bandwidth.",
        [{"lower_omega":1.0,"upper_omega":4.0,"quality_factor":2/3}],
    ),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    validate_models(output, "circuit_diagnostics_reference.py", RECIPES)
