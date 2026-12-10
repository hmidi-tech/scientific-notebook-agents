"""Reference calculations for numerical calibration and experiment design."""

import json
import math
from itertools import combinations
from pathlib import Path


def inverse_transform(data):
    results = []
    for index, value in enumerate(data["observations"]):
        result = math.atanh(math.log(value))
        results.append({"index": index, "latent": result,
                        "sensitivity": 1 / (value * (1 - math.log(value)**2))})
    return results


def affine_covariance(data):
    angle = math.radians(data["angle_deg"])
    rotation = ((math.cos(angle), -math.sin(angle)), (math.sin(angle), math.cos(angle)))
    covariance = data["covariance"]
    return [{"row": i, "column": j, "covariance": math.fsum(
        rotation[i][k]*covariance[k][m]*rotation[j][m] for k in range(2) for m in range(2))}
        for i in range(2) for j in range(2)]


def minimum_norm(data):
    rows = data["rows"]
    a, b = rows
    aa = math.fsum(x*x for x in a)
    ab = math.fsum(x*y for x, y in zip(a, b))
    bb = math.fsum(y*y for y in b)
    u, v = data["observations"]
    determinant = aa*bb-ab*ab
    l1, l2 = (bb*u-ab*v)/determinant, (aa*v-ab*u)/determinant
    return [{"index": i, "coefficient": l1*x+l2*y} for i, (x,y) in enumerate(zip(a,b))]


def multiple_rotation(data):
    angle_a, angle_b = map(math.radians, data["angles_deg"])
    ca, sa = math.cos(angle_a), math.sin(angle_a)
    cb, sb = math.cos(angle_b), math.sin(angle_b)
    x, y, z = data["vector"]
    xy = (cb*x+sb*(sa*y+ca*z), ca*y-sa*z, -sb*x+cb*(sa*y+ca*z))
    yx = (cb*x+sb*z, ca*y-sa*(-sb*x+cb*z), sa*y+ca*(-sb*x+cb*z))
    return [{"order": name, "x": u, "y": v, "z": w} for name,(u,v,w) in (("XY",xy),("YX",yx))]


def pendulum_energy(data):
    m, n = data["masses"]
    a, b = data["lengths"]
    g = data["gravity"]
    result = []
    for index, (theta, phi, omega, rate) in enumerate(data["states"]):
        kinetic = ((m+n)*(a*omega)**2+n*(b*rate)**2)/2
        kinetic += n*a*b*omega*rate*math.cos(theta-phi)
        potential = -g*((m+n)*a*math.cos(theta)+n*b*math.cos(phi))
        result.append({"index": index, "kinetic": kinetic, "potential": potential})
    return result


def richardson_gradient(data):
    results = []
    for index, (p, m, q, n) in enumerate(data["probes"]):
        step = data["step"]
        coarse, fine = (p-m)/(2*step), (q-n)/step
        results.append({"coordinate": index, "gradient": (4*fine-coarse)/3,
                        "correction": (fine-coarse)/3})
    return results


def design_coherence(data):
    columns = list(zip(*data["matrix"]))
    unit = [[value/math.hypot(*column) for value in column] for column in columns]
    i, j = max(combinations(range(len(unit)), 2), key=lambda pair: abs(
        math.fsum(x*y for x,y in zip(unit[pair[0]], unit[pair[1]]))))
    return [{"first": i, "second": j,
             "coherence": abs(math.fsum(x*y for x,y in zip(unit[i],unit[j])))}]


def design_determinant(data):
    output = []
    for name, rows in sorted(data["designs"].items()):
        trace_a = math.fsum(a*a for a,b in rows)
        trace_b = math.fsum(b*b for a,b in rows)
        cross = math.fsum(a*b for a,b in rows)
        output.append({"design": name, "information_determinant": trace_a*trace_b-cross*cross})
    return output


def voronoi_experiment(data):
    sites = data["sites"]
    wins = [0]*len(sites)
    maximum = [0.0]*len(sites)
    for x, y in data["validation"]:
        distances = [(x-u)**2+(y-v)**2 for u,v in sites]
        index = min(range(len(sites)), key=distances.__getitem__)
        wins[index] += 1
        maximum[index] = max(maximum[index], math.sqrt(distances[index]))
    return [{"site": i, "count": count, "largest_distance": maximum[i] if count else None}
            for i,count in enumerate(wins)]


def global_to_local(data):
    gains = []
    for index, (global_a, global_b, local_a, local_b) in enumerate(data["predictions"]):
        truth = data["truth"][index]
        normalized = data["partitions"][index]
        gains.append((normalized, (global_a-truth)**2 if normalized == 0 else (global_b-truth)**2,
                      (local_a-truth)**2 if normalized == 0 else (local_b-truth)**2))
    return [{"region": region,
             "sse_improvement": math.fsum(g-l for r,g,l in gains if r == region)}
            for region in sorted(set(data["partitions"]))]


def scale_error(data):
    residuals = [y-x for x,y in zip(data["observed"], data["predicted"])]
    rmse = math.sqrt(math.fsum(error**2 for error in residuals)/len(residuals))
    return [{"bias": math.fsum(residuals)/len(residuals),
             "range_normalized_rmse": rmse/(max(data["observed"])-min(data["observed"]))}]


def active_projection(data):
    gradients = data["gradients"]
    a = math.fsum(x*x for x,y in gradients)
    b = math.fsum(x*y for x,y in gradients)
    c = math.fsum(y*y for x,y in gradients)
    angle = math.atan2(2*b,a-c)/2
    return [{"x": x,"y": y,"active_coordinate": x*math.cos(angle)+y*math.sin(angle)}
            for x,y in data["points"]]


def lasso_update(data):
    coefficient = data["initial"].copy()
    rows, targets = data["matrix"], data["targets"]
    for j in range(len(coefficient)):
        partial_residual = [target-math.fsum(value*beta for k,(value,beta) in
                            enumerate(zip(row,coefficient)) if j != k)
                            for row,target in zip(rows,targets)]
        products = [row[j] for row in rows]
        score = math.fsum(x*y for x,y in zip(products,partial_residual))
        coefficient[j] = math.copysign(max(0,abs(score)-data["penalty"]),score)/math.fsum(
            x*x for x in products)
    return [{"column": j, "coefficient": beta} for j,beta in enumerate(coefficient)]


def taylor_linearization(data):
    w, b = data["weights"], data["bias"]
    rows = []
    for index, (point, vector) in enumerate(zip(data["points"], data["directions"])):
        value = math.tanh(math.fsum(a*x for a,x in zip(w,point))+b)
        rows.append({"index": index, "value": value, "directional_derivative":
                     (1-value*value)*math.fsum(a*v for a,v in zip(w,vector))})
    return rows


METHODS = {
    "inverse_tanh_exponential_sensitivity": inverse_transform,
    "rotated_coordinate_covariance": affine_covariance,
    "underdetermined_minimum_norm_calibration": minimum_norm,
    "fixed_axis_rotation_commutator": multiple_rotation,
    "coupled_pendulum_energy": pendulum_energy,
    "richardson_gradient_extrapolation": richardson_gradient,
    "design_matrix_mutual_coherence": design_coherence,
    "d_optimal_information_determinant": design_determinant,
    "sample_grid_voronoi_coverage": voronoi_experiment,
    "piecewise_surrogate_heldout_gain": global_to_local,
    "validation_range_normalized_rmse": scale_error,
    "gradient_active_subspace_projection": active_projection,
    "lasso_coordinate_descent_sweep": lasso_update,
    "tanh_directional_linearization": taylor_linearization,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    data = json.loads(Path("benchmark/datasets/model.json").read_text())
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(METHODS[method](data), allow_nan=False))


if __name__ == "__main__":
    main()
