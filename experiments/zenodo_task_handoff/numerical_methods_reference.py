"""Solve independent synthetic numerical cases adapted from research notebooks."""

import json
import math
from collections import Counter
from itertools import combinations, product
from pathlib import Path


def cluster_dbscan(p):
    points = p["points"]
    neighborhoods = [{j for j, b in enumerate(points) if abs(a-b) <= p["eps"]} for a in points]
    core = {i for i, neighbors in enumerate(neighborhoods) if len(neighbors) >= p["min_samples"]}
    labels = [-1] * len(points)
    cluster = 0
    for first in sorted(core):
        if labels[first] != -1:
            continue
        open_cores = [first]
        labels[first] = cluster
        while open_cores:
            for i in neighborhoods[open_cores.pop()]:
                if labels[i] == -1:
                    labels[i] = cluster
                    if i in core:
                        open_cores.append(i)
        cluster += 1
    return [{"point": i, "cluster": label, "core": i in core} for i,label in enumerate(labels)]


def reachability_tree(p):
    points = p["points"]
    k = p["neighbor_rank"]
    core = [sorted(abs(a-b) for j,b in enumerate(points) if i!=j)[k-1] for i,a in enumerate(points)]
    candidates = sorted((max(core[i],core[j],abs(points[i]-points[j])),i,j)
                        for i,j in combinations(range(len(points)),2))
    component = list(range(len(points)))
    output = []
    for weight,i,j in candidates:
        if component[i] != component[j]:
            source, target = component[i], component[j]
            component = [source if v==target else v for v in component]
            output.append({"first": i, "second": j, "distance": weight})
    return output


def ward_merge(p):
    clusters = {i: (1,x) for i,x in enumerate(p["points"])}
    output = []
    while len(clusters)>1:
        score,i,j = min((2*clusters[i][0]*clusters[j][0] / (clusters[i][0]+clusters[j][0])
                         *(clusters[i][1]-clusters[j][1])**2,i,j)
                        for i,j in combinations(sorted(clusters),2))
        n,a = clusters.pop(i)
        m,b = clusters.pop(j)
        output.append({"first": i, "second": j, "height": math.sqrt(score), "size": n+m})
        clusters[len(p["points"])+len(output)-1] = n+m,(n*a+m*b)/(n+m)
    return output


def log_joint(p):
    result = []
    for i, beta in enumerate(p["coefficients"]):
        prior = -sum(v*v+math.log(2*math.pi) for v in beta)/2
        likelihood = 0.0
        for x,y in zip(p["features"],p["labels"],strict=True):
            margin = (2*y-1)*math.fsum(a*b for a,b in zip(x,beta,strict=True))
            likelihood -= max(0,-margin)+math.log1p(math.exp(-abs(margin)))
        result.append({"case": i, "prior": prior, "log_likelihood": likelihood, "log_joint": prior+likelihood})
    return result


def evaluate(method, p):
    if method == "dbscan_density_reachability":
        return cluster_dbscan(p)
    if method == "mutual_reachability_spanning_tree":
        return reachability_tree(p)
    if method == "ward_minimum_variance_merges":
        return ward_merge(p)
    if method == "lloyd_centroid_update":
        groups = [[] for _ in p["centers"]]
        for x in p["points"]:
            best = min(range(len(groups)),key=lambda i: abs(p["centers"][i]-x))
            groups[best].append(x)
        return [{"cluster": i, "center": sum(g)/len(g), "sse": sum((x-sum(g)/len(g))**2 for x in g)}
                for i,g in enumerate(groups)]
    if method == "gaussian_mean_shift":
        result = []
        for i, seed in enumerate(p["seeds"]):
            weights = [math.exp(-.5*((seed-x)/p["bandwidth"])**2) for x in p["points"]]
            updated = math.fsum(x*w for x,w in zip(p["points"],weights,strict=True))/sum(weights)
            result.append({"seed": i, "updated": updated})
        return result
    if method == "partition_adjusted_rand":
        a,b = p["labels_a"],p["labels_b"]
        left,right,all_pairs = sum(math.comb(n,2) for n in Counter(a).values()),sum(
            math.comb(n,2) for n in Counter(b).values()),math.comb(len(a),2)
        joint = sum(math.comb(n,2) for n in Counter(zip(a,b,strict=True)).values())
        expected = left*right/all_pairs
        return [{"adjusted_rand": (joint-expected)/((left+right)/2-expected)}]
    if method == "cluster_medoids":
        result = []
        for label in sorted(set(p["labels"])):
            members = [i for i, l in enumerate(p["labels"]) if l==label]
            minimum, index = min((math.fsum(abs(p["points"][i]-p["points"][j]) for j in members),i)
                                 for i in members)
            result.append({"cluster": label, "medoid": index, "total_distance": minimum})
        return result
    if method == "inverse_exemplar_memberships":
        rows = []
        for group, exemplars in enumerate(p["exemplars"]):
            distance = min(abs(p["point"]-x) for x in exemplars)
            rows.append((group, 1/distance))
        denominator = math.fsum(value for _,value in rows)
        return [{"cluster": c,"membership": v/denominator} for c,v in rows]
    if method == "gaussian_location_scale_mle":
        n = len(p["samples"])
        mu = math.fsum(p["samples"])/n
        var = math.fsum((x-mu)**2 for x in p["samples"])/n
        return [{"mean": mu,"scale": math.sqrt(var),"minimum_nll": n*(1+math.log(2*math.pi*var))/2}]
    if method == "student_t_latent_precisions":
        nu, center, scale = p["df"],p["location"],p["scale"]
        return [{"index": i,"precision": (nu+1)/(nu+((x-center)/scale)**2)}
                for i,x in enumerate(p["samples"])]
    if method == "bernoulli_gaussian_log_joint":
        return log_joint(p)
    if method == "convolution_adjoint_overlap_add":
        output = [0] * ((len(p["signal"])-1)*p["stride"]+len(p["kernel"]))
        for i, a in enumerate(p["signal"]):
            for j, b in enumerate(p["kernel"]):
                output[i*p["stride"]+j] += a*b
        return [{"index": i,"amplitude": value} for i,value in enumerate(output)]
    if method == "valid_multichannel_cross_correlation":
        values, kernel = p["signal"],p["kernel"]
        return [{"index": i, "response": sum(a*b for j, weights in enumerate(kernel)
                                             for a,b in zip(values[i+j],weights,strict=True))}
                for i in range(len(values)-len(kernel)+1)]
    if method == "linear_batch_gradient_update":
        x,y = p["x"],p["y"]
        residuals = [p["slope"]*a+p["intercept"]-b for a,b in zip(x,y,strict=True)]
        n = len(x)
        slope = p["slope"]-p["rate"]*2*sum(a*r for a,r in zip(x,residuals,strict=True))/n
        intercept = p["intercept"]-p["rate"]*2*sum(residuals)/n
        return [{"slope": slope,"intercept": intercept}]
    if method == "normalized_laplacian_spectrum":
        n = p["vertices"]
        degrees = Counter(i for edge in p["edges"] for i in edge)
        mat = [[float(i==j) for j in range(n)] for i in range(n)]
        for i,j in p["edges"]:
            mat[i][j] = mat[j][i] = -1/math.sqrt(degrees[i]*degrees[j])
        for _ in range(200):
            k,l = max(combinations(range(n),2),key=lambda pair: abs(mat[pair[0]][pair[1]]))
            if abs(mat[k][l]) < 1e-13:
                break
            angle = .5*math.atan2(2*mat[k][l],mat[l][l]-mat[k][k])
            c,s = math.cos(angle),math.sin(angle)
            a,b,d = mat[k][k],mat[k][l],mat[l][l]
            mat[k][k],mat[l][l] = c*c*a-2*c*s*b+s*s*d,s*s*a+2*c*s*b+c*c*d
            mat[k][l] = mat[l][k] = 0.0
            for i in range(n):
                if i not in (k,l):
                    u,v = mat[i][k],mat[i][l]
                    mat[i][k] = mat[k][i] = c*u-s*v
                    mat[i][l] = mat[l][i] = s*u+c*v
        return [{"order": i,"eigenvalue": v} for i,v in enumerate(sorted(mat[j][j] for j in range(n)))]
    if method == "snell_transmission_and_tir":
        rows = []
        for theta in p["angles_deg"]:
            sine = p["incident_n"]*math.sin(math.radians(theta))/p["transmitted_n"]
            rows.append({"incident_deg": theta, "total_internal_reflection": sine>1,
                         "transmitted_deg": None if sine>1 else math.degrees(math.asin(sine))})
        return rows
    if method == "fresnel_normal_power_balance":
        a,b = p["indices"]
        r,t = (a-b)/(a+b), 2*a/(a+b)
        return [{"reflectance": r*r, "transmittance": (b/a)*t*t}]
    if method == "fdtd_courant_stability_limit":
        factor = math.sqrt(sum(1/(delta*delta) for delta in p["spacing_m"]))
        maximum = 1e15/(factor*p["speed_m_per_s"])
        return [{"maximum_dt_fs": maximum, "selected_dt_fs":p["fraction"]*maximum}]
    if method == "yee_periodic_leapfrog":
        e,h = p["e"],p["h"]
        updated_h = [h[i]+p["ch"]*(e[(i+1)%len(e)]-e[i]) for i in range(len(h))]
        updated_e = [e[i]+p["ce"]*(updated_h[i]-updated_h[i-1]) for i in range(len(e))]
        return [{"cell":i,"e":a,"h":b} for i,(a,b) in enumerate(zip(updated_e,updated_h,strict=True))]
    if method == "euler_global_error_scaling":
        rows = []
        a = p["acceleration"]
        for n in p["steps"]:
            h = p["duration"]/n
            x,v = p["position"],p["velocity"]
            for _ in range(n):
                x += h*v
                v += h*a
            exact = p["position"]+p["duration"]*(p["velocity"]+.5*a*p["duration"])
            rows.append({"steps":n,"position":x,"signed_error":x-exact})
        return rows
    if method == "tensor_gauss_polynomial_integration":
        node = 1/math.sqrt(3)
        total = 0.0
        for x,y in product((-node,node),repeat=2):
            total += sum(c*x**a*y**b for c,a,b in p["terms"])
        return [{"integral":total}]
    if method == "total_degree_interaction_basis":
        maxima = p["dimension_maxima"]
        return [{"degree_x":x,"degree_y":y,"degree_z":z} for x,y,z in product(*(range(n+1) for n in maxima))
                if x+y+z<=p["total_degree"] and sum(v!=0 for v in (x,y,z))<=p["interaction_order"]]
    raise ValueError(f"Unknown analysis: {method}")


def main():
    root = Path(__file__).resolve().parent
    method = json.loads((root/"computation.json").read_text())["method"]
    parameters = json.loads((root/"benchmark/datasets/model.json").read_text())
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(evaluate(method,parameters),allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
