"""Reference methods for inference and calibration on published tables."""

import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean, median, pvariance


def iris_groups(rows, feature):
    return {species: [float(r[feature]) for r in rows if r["species"] == species]
            for species in sorted({r["species"] for r in rows})}


def hotelling(rows):
    points = {species: list(zip(x, iris_groups(rows, "petal_width")[species]))
              for species,x in iris_groups(rows,"petal_length").items()}
    a, b = points["versicolor"], points["virginica"]
    mean_a, mean_b = [tuple(map(mean,zip(*group))) for group in (a,b)]
    scatter = [(x-m[0],y-m[1]) for group,m in ((a,mean_a),(b,mean_b)) for x,y in group]
    df = len(a)+len(b)-2
    xx, xy, yy = [math.fsum(v)/df for v in zip(*((x*x,x*y,y*y) for x,y in scatter))]
    dx, dy = (u-v for u,v in zip(mean_a,mean_b))
    return [{"t_squared": (len(a)*len(b)/(len(a)+len(b))) *
             (yy*dx**2-2*xy*dx*dy+xx*dy**2)/(xx*yy-xy**2)}]


def stump(rows):
    measurements = [(float(row["petal_length"]),row["species"]) for row in rows]
    values = sorted({x for x, _ in measurements})
    total = len(measurements)

    def entropy(items):
        frequencies = Counter(items)
        size = sum(frequencies.values())
        return -math.fsum((count/size)*math.log2(count/size) for count in frequencies.values())

    info = entropy(s for _,s in measurements)
    candidates = []
    for a,b in zip(values,values[1:]):
        split = (a+b)/2
        left = [s for x,s in measurements if x <= split]
        right = [s for x,s in measurements if x > split]
        gain = info-(len(left)*entropy(left)+len(right)*entropy(right))/total
        candidates.append((gain,split))
    gain, split = min(candidates,key=lambda item: (-round(item[0],12),item[1]))
    return [{"split_cm": split, "information_gain_bits": gain}]


def loo_bayes(rows):
    fields = ("sepal_length","sepal_width","petal_length","petal_width")
    points = [(row["species"],tuple(float(row[f]) for f in fields)) for row in rows]
    classes = sorted({label for label,_ in points})
    confusion = Counter()
    for i,(actual,test) in enumerate(points):
        candidates = []
        for label in classes:
            train = [point for j,(species,point) in enumerate(points) if i != j and species == label]
            score = math.log(len(train)/(len(rows)-1))
            for x,seq in zip(test,zip(*train)):
                variance = pvariance(seq)
                score -= .5*(math.log(variance)+(x-mean(seq))**2/variance)
            candidates.append((score,label))
        _, prediction = min(candidates,key=lambda item: (-item[0],item[1]))
        confusion[actual,prediction] += 1
    return [{"actual": a,"predicted": b,"flowers": confusion[a,b]} for a in classes for b in classes]


def jackknife(rows):
    output = []
    for species,values in iris_groups(rows,"sepal_width").items():
        estimates = [median(values[:i]+values[i+1:]) for i in range(len(values))]
        average = mean(estimates)
        size = len(values)
        output.append({"species": species,"bias_estimate": (size-1)*(average-median(values)),
                       "standard_error": math.sqrt((size-1)*pvariance(estimates))})
    return output


def fit_isotonic(rows):
    by_x = {}
    for x,y in rows:
        by_x.setdefault(x,[]).append(y)
    blocks = []
    for x, ys in sorted(by_x.items()):
        blocks.append(([x],sum(ys),len(ys)))
        while len(blocks) > 1 and blocks[-2][1]/blocks[-2][2] > blocks[-1][1]/blocks[-1][2]:
            xs, s, n = blocks.pop()
            old, subtotal, count = blocks.pop()
            blocks.append((old+xs,subtotal+s,count+n))
    return [(x,s/n) for xs,s,n in blocks for x in xs]


def isotonic(groups):
    return [{"dataset": name,"x": x,"fitted": y}
            for name,points in groups.items() for x,y in fit_isotonic(points)]


def lack_of_fit(groups):
    result = []
    for name,points in groups.items():
        observed = {}
        for x,y in points:
            observed.setdefault(x,[]).append(y)
        xs, ys = zip(*points)
        mx,my = mean(xs),mean(ys)
        slope = math.fsum((x-mx)*(y-my) for x,y in points)/math.fsum((x-mx)**2 for x in xs)
        line_intercept = my-slope*mx
        pure = 0.0
        lack = 0.0
        for x,values in observed.items():
            center = mean(values)
            pure += math.fsum((y-center)**2 for y in values)
            lack += len(values)*(center-(line_intercept+slope*x))**2
        result.append({"dataset": name,"pure_error_sse": pure,"lack_of_fit_sse": lack,
                       "pure_error_df": len(points)-len(observed),"lack_of_fit_df": len(observed)-2})
    return result


def tukey_bisquare(groups):
    results = []
    for name,points in groups.items():
        observed = [y for _,y in points]
        center = median(observed)
        mad = median(abs(y-center) for y in observed)
        u = [(y-center)/(3*mad) for y in observed]
        weights = [(1-z*z)**2 if abs(z)<1 else 0 for z in u]
        results.append({"dataset": name,"robust_location":
                        math.fsum(w*y for w,y in zip(weights,observed))/math.fsum(weights),
                        "zero_weight": weights.count(0)})
    return results


IRIS = {"pooled_hotelling_t_squared": hotelling, "entropy_optimal_decision_stump": stump,
        "gaussian_naive_bayes_loo": loo_bayes, "jackknife_median_sampling_error": jackknife}
QUARTET = {"isotonic_least_squares_fit": isotonic, "replicated_design_lack_of_fit": lack_of_fit,
           "tukey_biweight_location_update": tukey_bisquare}


def main():
    config = json.loads(Path("computation.json").read_text())
    method = config["method"]
    with Path("benchmark/datasets/inference.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if method in IRIS:
        results = IRIS[method](rows)
    else:
        groups = {name: [(float(r["x"]),float(r["y"])) for r in rows if r["dataset"] == name]
                  for name in sorted({r["dataset"] for r in rows})}
        results = QUARTET[method](groups)
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, allow_nan=False))


if __name__ == "__main__":
    main()
