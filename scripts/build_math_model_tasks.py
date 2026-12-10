"""Validate numerical model adaptations of reviewed mathematical notebooks."""

import argparse
import cmath
import json
import math
import tempfile
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

from scripts.build_zenodo_task_handoff import ARCHIVE, FACTORY, ROOT, check_bytes, check_task, encoded, pack, sha, stage_task, write_file

PATH = "benchmark/datasets/model.json"
ROSEN = {"points": [[0, 0], [-1, 1], [1, 1], [2, 3]]}
SIGNAL = [0, 1, 0, 9, 10, 9, -4, -4, -3, 2, 3, 2]
RECIPES = {
    "beta_moments": (21928, 3, "pygpc.Beta", {"distributions": [[5, 5, 0, 1], [5, 2, 1, 3], [2, 5, -2, 2]]},
                     "For each [alpha,beta,low,high], linearly scale a standard Beta(alpha,beta) "
                     "variable onto [low,high]. Return index, mean and variance in input order."),
    "gamma_moments": (21928, 7, "pygpc.Gamma", {"distributions": [[1, 1, 0], [5, 5, 0], [5, 2, 1.5]]},
                      "For each [shape,rate,shift], compute moments of a gamma variable using the rate "
                      "parameterization and the given additive shift. Return index, mean, variance, and skewness."),
    "rosenbrock_gradient": (21934, 2, "RosenbrockFunction", ROSEN,
                            "Differentiate the Rosenbrock objective (1-x)^2 + 100(y-x^2)^2 at each "
                            "point. Return index, dx, and dy."),
    "rosenbrock_hessian": (21937, 2, "RosenbrockFunction", ROSEN,
                           "Evaluate the symmetric Hessian of (1-x)^2 + 100(y-x^2)^2 at each "
                           "point. Return index, xx, xy, and yy."),
    "lorenz_field": (21909, 4, "Lorenz_System",
                     {"sigma": 10, "rho": 28, "beta": 8/3, "points": [[1, 1, 1], [2, 3, 4], [0, 1, 0]]},
                     "Evaluate the classical Lorenz vector field sigma(y-x), x(rho-z)-y, and "
                     "xy-beta*z. Return index, dx, dy, dz at each point."),
    "lorenz_equilibria": (21909, 4, "Lorenz_System", {"sigma": 10, "rho": 28, "beta": 8/3},
                          "Find the three equilibria of the classical Lorenz equations "
                          "xdot=sigma(y-x), ydot=x(rho-z)-y, zdot=xy-beta*z. Return x,y,z sorted by x."),
    "oscillatory_expectation": (21921, 4, "GenzOscillatory",
                                {"coefficients": [1.2, 2.4, -0.5], "phase": 0.6},
                                "Compute the exact mean of cos(phase + sum(coefficients[i]*X[i])) "
                                "for mutually independent X[i] uniform on [0,1]. Return one row with mean."),
    "ishigami_variance_parts": (21923, 4, "Ishigami", {"a": 7, "b": 0.1},
                                "For f=sin(X1)+a*sin(X2)^2+b*X3^4*sin(X1), with independent "
                                "uniform [-pi,pi] inputs, return mean, total_variance, first_variance "
                                "(X1 only), second_variance (X2 only), and interaction_variance (X1 with X3)."),
    "score_agreement": (4864, 14, "minmax_scale", {"scores": [[2, 8, 4, 3], [6, 3, 0, 2]]},
                        "Normalize each detector's score series by its own minimum and maximum to "
                        "[0,1]. Return the pointwise min (intersection) and max (union) as index, "
                        "intersection, and union in sample order."),
    "hausdorff_breakpoints": (4865, 7, "hausdorff", {"a": [2, 6, 10], "b": [3, 7, 12, 15]},
                               "Compute the two directed Hausdorff distances between the breakpoint "
                               "sets a and b in sample units. Return a_to_b, b_to_a, and hausdorff."),
    "fixed_segmentation": (4866, 9, 'model="l2"', {"signal": SIGNAL, "min_size": 2, "segments": 4},
                            "Partition the signal into exactly segments contiguous segments of at "
                            "least min_size samples, minimizing summed squared deviation from "
                            "each segment mean."),
    "penalized_segmentation": (4865, 9, "penalty_value", {"signal": SIGNAL, "min_size": 2, "penalty": 60},
                                "Partition the signal into contiguous segments of at least min_size "
                                "samples. Minimize summed squared deviation from each segment "
                                "mean plus penalty times the number of interior splits."),
    "latin_hypercube_audit": (21934, 2, "RosenbrockFunction",
                              {"points": [[0.1,0.15],[0.35,0.3],[0.6,0.4],[0.9,0.85]]},
                              "For each coordinate of these unit-square study points, split [0,1) "
                              "into as many equal half-open bins as points. Return dimension, "
                              "occupied_bins, and largest_bin_count in dimension order."),
}
SEGMENT_INSTRUCTION = (
    " Break objective ties by the lexicographically smallest list of end indices. "
    "Return one row for each segment, with segment (one-based), end_exclusive "
    "(zero-based exclusive end), and total_objective (the full objective repeated)."
)


def segmentation_oracle(p, penalized):
    signal = p["signal"]
    n = len(signal)

    def cost(boundaries):
        v = Fraction(0)
        for a, b in zip((0, *boundaries), boundaries, strict=False):
            values = signal[a:b]
            v += sum(x*x for x in values) - Fraction(sum(values)**2, len(values))
        return v

    counts = range(1, n//p["min_size"]+1) if penalized else [p["segments"]]
    choices = []
    for segments in counts:
        for split in combinations(range(p["min_size"], n-p["min_size"]+1), segments-1):
            bounds = (*split, n)
            if any(b-a < p["min_size"] for a,b in zip((0,*split), bounds, strict=True)):
                continue
            choices.append((cost(bounds) + (segments-1)*p.get("penalty",0), bounds))
    value, ends = min(choices)
    return [{"segment": i, "end_exclusive": end, "total_objective": float(value)}
            for i, end in enumerate(ends, 1)]


def oracle(method, p):
    if method == "beta_moments":
        output = []
        for i, (a,b,lo,hi) in enumerate(p["distributions"]):
            raw_mean = Fraction(a, a+b)
            raw_second = Fraction(a*(a+1), (a+b)*(a+b+1))
            output.append({"index": i, "mean": float(lo+(hi-lo)*raw_mean),
                           "variance": float((hi-lo)**2*(raw_second-raw_mean**2))})
        return output
    if method == "gamma_moments":
        output = []
        for i, (k,r,shift) in enumerate(p["distributions"]):
            m, second, third = (Fraction(math.prod(range(k, k+order)), r**order) for order in (1,2,3))
            var = second-m*m
            output.append({"index": i, "mean": float(m+shift), "variance": float(var),
                           "skewness": float(third-3*m*second+2*m**3)/float(var)**1.5})
        return output
    if method == "oscillatory_expectation":
        result = cmath.exp(1j*p["phase"])
        for a in p["coefficients"]:
            if a:
                result *= (cmath.exp(1j*a)-1)/(1j*a)
        return [{"mean": result.real}]
    if method == "ishigami_variance_parts":
        a,b = p["a"],p["b"]
        total = 0.5 + a*a/8 + b*math.pi**4/5 + b*b*math.pi**8/18
        first = 0.5 + b*math.pi**4/5 + b*b*math.pi**8/50
        return [{"mean": a/2,"total_variance": total,"first_variance": first,"second_variance": a*a/8,
                 "interaction_variance": total-first-a*a/8}]
    if method.endswith("_segmentation"):
        return segmentation_oracle(p, method == "penalized_segmentation")
    values = {
        "rosenbrock_gradient": (("dx","dy"), [(-2,0),(-4,0),(0,0),(802,-200)]),
        "rosenbrock_hessian": (("xx","xy","yy"), [(2,0,200),(802,400,200),(802,-400,200),(3602,-800,200)]),
        "lorenz_field": (("dx","dy","dz"), [(0,26,-5/3),(10,45,-14/3),(10,-1,0)]),
        "score_agreement": (("intersection","union"), [(0,1),(.5,1),(0,1/3),(1/6,1/3)]),
    }
    if method in values:
        fields, cases = values[method]
        return [{"index": i, **dict(zip(fields,map(float, case),strict=True))} for i,case in enumerate(cases)]
    if method == "lorenz_equilibria":
        return [{"x": x, "y": x, "z": z} for x,z in [(-6*math.sqrt(2),27.0),(0.0,0.0),(6*math.sqrt(2),27.0)]]
    if method == "hausdorff_breakpoints":
        return [{"a_to_b": 2, "b_to_a": 5, "hausdorff": 5}]
    if method == "latin_hypercube_audit":
        return [{"dimension": 0, "occupied_bins": 4, "largest_bin_count": 1},
                {"dimension": 1, "occupied_bins": 3, "largest_bin_count": 2}]
    raise ValueError(f"Missing independent oracle for {method}")


def make_tasks(archive, reference, evaluator):
    sources = {row["notebook_id"]: row for row in json.loads(archive.read("manifest.json"))["notebooks"]}
    for method, (source_id, cell_number, anchor, params, question) in RECIPES.items():
        source = sources[source_id]
        notebook = json.loads(check_bytes(archive, source["path"], source["sha256"]))
        cell = next(c["source"] for c in notebook["cells"] if c["id"] == f"archived-{cell_number}")
        if anchor not in cell:
            raise ValueError(f"Notebook evidence mismatch for {method}")
        repo, revision = source["source_repository"], source["source_revision"]
        origin = f"https://github.com/{repo}/blob/{revision}/"
        notice = archive.read(f"code-licenses/{repo}/{revision}/LICENSE").decode()
        content = encoded(params)
        expected = oracle(method, params)
        if method.endswith("_segmentation"):
            question += SEGMENT_INSTRUCTION
        else:
            question += " Use zero-based index fields where requested and return rows in input order unless specified."
        yield {
            "id": f"task_zenodo_{source_id}_{method}", "data_path": PATH, "oracle": expected,
            "instruction": question + "\n\nRead model.json and write exactly the requested keys "
            "as a JSON array to pred_results/result.json.\n",
            "preview": "model.json contains the stated model inputs and numerical cases.\n",
            "files": {PATH: content, "computation.json": encoded({"method": method}),
                      "gold_program.py": reference, "eval_script.py": evaluator,
                      "gold_results/result.json": encoded(expected)},
            "provenance": {
                "source_notebook_id": source_id, "source_path": source["source_path"],
                "source_url": origin+source["source_path"], "notebook_sha256": source["sha256"],
                "source_cell_sha256": {str(cell_number): sha(cell.encode())},
                "source_code_notices": {"LICENSE": notice},
                "input": {"license": "SYNTHETIC", "sha256": sha(content),
                          "terms_url": origin+"LICENSE", "evidence_type": "SYNTHETIC_MODEL_CASE"},
                "task_fingerprint": sha(encoded({"method": method, "data": sha(content)})),
            },
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    reference = (FACTORY/"models_reference.py").read_text()
    evaluator = (FACTORY/"evaluator.py").read_text()
    worker = (FACTORY/"verification_worker.py").read_text()
    with ZipFile(ARCHIVE) as archive:
        tasks = list(make_tasks(archive, reference, evaluator))
    with tempfile.TemporaryDirectory(dir=output.parent) as temp, ThreadPoolExecutor(max_workers=5) as pool:
        work = Path(temp)
        accepted, rejected = [], []
        for task, evidence in zip(tasks, pool.map(lambda task: check_task(task, worker), tasks), strict=True):
            print(task["id"], evidence["status"], flush=True)
            if evidence["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                accepted.append(stage_task(task, work, evidence))
            else:
                rejected.append({"task_id": task["id"], **evidence})
        delivery = work/"delivery"
        delivery.mkdir()
        pack(work/"curator", delivery/"curator-tasks.zip", accepted)
        write_file(delivery, "verification-report.json", encoded({
            "verified_tasks": len(accepted), "tasks": accepted, "unresolved": rejected,
        }))
        delivery.rename(output)


if __name__ == "__main__":
    main()
