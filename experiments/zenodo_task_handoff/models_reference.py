"""Evaluate deterministic probability, optimization and signal-processing cases."""

import json
import math
from pathlib import Path


def segmentation(p, *, penalized):
    signal = p["signal"]
    n, minimum = len(signal), p["min_size"]

    def cost(i, j):
        terms = signal[i:j]
        center = math.fsum(terms) / len(terms)
        return math.fsum((value-center)**2 for value in terms)

    if penalized:
        best = {0: (-p["penalty"], ())}
        for j in range(minimum, n+1):
            best[j] = min((score+cost(i,j)+p["penalty"], (*ends,j))
                          for i, (score, ends) in best.items() if j-i >= minimum)
        value, ends = best[n]
    else:
        best = {0: (0.0, ())}
        for _ in range(p["segments"]):
            best = {j: min((score+cost(i,j), (*ends,j)) for i, (score, ends) in best.items()
                           if j-i >= minimum)
                    for j in range(min(best)+minimum, n+1)}
        value, ends = best[n]
    return [{"segment": i, "end_exclusive": end, "total_objective": value}
            for i, end in enumerate(ends, 1)]


def evaluate(method, p):
    if method == "beta_moments":
        result = []
        for i, (a, b, lo, hi) in enumerate(p["distributions"]):
            total = a+b
            result.append({"index": i, "mean": lo+(hi-lo)*a/total,
                           "variance": (hi-lo)**2*a*b/(total**2*(total+1))})
        return result
    if method == "gamma_moments":
        return [{"index": i, "mean": shift+shape/rate, "variance": shape/rate**2,
                 "skewness": 2 / math.sqrt(shape)}
                for i, (shape, rate, shift) in enumerate(p["distributions"])]
    if method == "rosenbrock_gradient":
        return [{"index": i, "dx": 2*(x-1)-400*x*(y-x*x), "dy": 200*(y-x*x)}
                for i, (x, y) in enumerate(p["points"])]
    if method == "rosenbrock_hessian":
        return [{"index": i, "xx": 1200*x*x-400*y+2, "xy": -400*x, "yy": 200.0}
                for i, (x, y) in enumerate(p["points"])]
    if method == "lorenz_field":
        return [{"index": i, "dx": p["sigma"]*(y-x), "dy": x*(p["rho"]-z)-y,
                 "dz": x*y-p["beta"]*z} for i, (x, y, z) in enumerate(p["points"])]
    if method == "lorenz_equilibria":
        z = p["rho"]-1
        a = math.sqrt(p["beta"]*z)
        return [{"x": -a, "y": -a, "z": z}, {"x": 0.0, "y": 0.0, "z": 0.0}, {"x": a, "y": a, "z": z}]
    if method == "oscillatory_expectation":
        amplitude = math.prod(math.sin(c/2)/(c/2) if c else 1.0 for c in p["coefficients"])
        return [{"mean": amplitude*math.cos(p["phase"]+math.fsum(p["coefficients"])/2)}]
    if method == "ishigami_variance_parts":
        a, b = p["a"], p["b"]
        fourth = math.pi**4 / 5
        eighth = math.pi**8 / 9
        v1 = (1+b*fourth)**2 / 2
        v2 = a*a / 8
        v13 = b*b*(eighth-fourth**2) / 2
        return [{"mean": a/2, "total_variance": v1+v2+v13, "first_variance": v1,
                 "second_variance": v2, "interaction_variance": v13}]
    if method == "score_agreement":
        normalized = [[(x-min(values))/(max(values)-min(values)) for x in values] for values in p["scores"]]
        return [{"index": i, "intersection": min(a,b), "union": max(a,b)}
                for i, (a,b) in enumerate(zip(*normalized, strict=True))]
    if method == "hausdorff_breakpoints":
        a, b = p["a"], p["b"]
        forward = max(min(abs(x-y) for y in b) for x in a)
        backward = max(min(abs(x-y) for x in a) for y in b)
        return [{"a_to_b": forward, "b_to_a": backward, "hausdorff": max(forward, backward)}]
    if method in {"fixed_segmentation", "penalized_segmentation"}:
        return segmentation(p, penalized=method=="penalized_segmentation")
    if method == "latin_hypercube_audit":
        n = len(p["points"])
        return [{"dimension": i, "occupied_bins": len({int(x*n) for x in values}),
                 "largest_bin_count": max(sum(int(x*n)==j for x in values) for j in range(n))}
                for i, values in enumerate(zip(*p["points"], strict=True))]
    raise ValueError(f"Unknown analytical model task {method}")


def main():
    root = Path(__file__).resolve().parent
    method = json.loads((root / "computation.json").read_text())["method"]
    parameters = json.loads((root / "benchmark/datasets/model.json").read_text())
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(evaluate(method, parameters), allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
