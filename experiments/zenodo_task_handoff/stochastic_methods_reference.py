"""Reference methods for stochastic simulation and uncertainty diagnostics."""
import bisect
import itertools
import json
import math
from pathlib import Path
from statistics import mean, median, variance


def discrete_importance(data):
    pairs = data["weighted_values"]
    w = [a for a,b in pairs]
    total = math.fsum(w)
    return [{"estimate":math.fsum(a*b for a,b in pairs)/total,
             "effective_samples":total**2/math.fsum(a*a for a in w)}]


def control_variates(data):
    x,y = zip(*data["observations"])
    mx,my = mean(x),mean(y)
    coeff = math.fsum((a-mx)*(b-my) for a,b in zip(x,y))/math.fsum((a-mx)**2 for a in x)
    return [{"coefficient":coeff,"adjusted_estimate":my-coeff*(mx-data["known_mean"])}]


def stratified_estimator(data):
    total = sum(row["size"] for row in data["strata"])
    estimate, estimator_variance = 0.0,0.0
    for row in data["strata"]:
        weight = row["size"]/total
        samples = row["sample"]
        estimate += weight*mean(samples)
        estimator_variance += weight**2*(1-len(samples)/row["size"])*variance(samples)/len(samples)
    return [{"stratified_mean":estimate,"standard_error":math.sqrt(estimator_variance)}]


def systematic_resampling(data):
    cumulative = list(itertools.accumulate(data["weights"]))
    thresholds = [(k+data["uniform"])*cumulative[-1]/data["count"] for k in range(data["count"])]
    return [{"sample":k,"ancestor":bisect.bisect_right(cumulative,t)} for k,t in enumerate(thresholds)]


def inversion_sampling(data):
    return [{"sample":i,"draw":-data["scale"]*math.log1p(-u)}
            for i,u in enumerate(data["uniforms"])]


def box_muller(data):
    output = []
    for i,(a,b) in enumerate(data["uniform_pairs"]):
        radius = math.sqrt(-2*math.log(a))
        angle = math.tau*b
        output.append({"pair":i,"normal_0":radius*math.cos(angle),"normal_1":radius*math.sin(angle)})
    return output


def metropolis(data):
    current = data["initial_index"]
    density = data["unnormalized"]
    output = []
    for i,(candidate,u) in enumerate(zip(data["proposals"],data["uniforms"])):
        accepted = u*density[current]<density[candidate]
        if accepted:
            current = candidate
        output.append({"step":i,"state":current,"accepted":accepted})
    return output


def gelman_rubin(data):
    chains = data["chains"]
    n = len(chains[0])
    between = n*variance(map(mean,chains))
    within = mean(map(variance,chains))
    return [{"r_hat":math.sqrt(((n-1)*within+between)/(n*within))}]


def beta_binomial_prediction(data):
    alpha = data["alpha"]+data["successes"]
    beta = data["beta"]+data["failures"]
    n = data["future_trials"]

    def rising(x,k):
        return math.prod(x+i for i in range(k))

    return [{"future_successes":k,"probability":math.comb(n,k)*rising(alpha,k)*rising(beta,n-k)/
             rising(alpha+beta,n)} for k in range(n+1)]


def sample_allocation(data):
    scores = [a*b/math.sqrt(c) for a,b,c in data["stratum"]]
    total = math.fsum(cost*x for x,(_,_,cost) in zip(scores,data["stratum"]))
    return [{"stratum":i,"allocation": data["budget"]*s/total} for i,s in enumerate(scores)]


def exact_bootstrap(data):
    values = data["sample"]
    bootstrap = [median(resample) for resample in itertools.product(values,repeat=len(values))]
    center = mean(bootstrap)
    return [{"mean_bootstrap_median":center,"standard_error":
             math.sqrt(mean((x-center)**2 for x in bootstrap))}]


def radical_inverse(number,base):
    value, factor = 0.0,1/base
    while number:
        number,remainder = divmod(number,base)
        value += factor*remainder
        factor /= base
    return value


def halton_cubature(data):
    count = data["n"]
    sum_monomial = 0.0
    for i in range(1,count+1):
        x,y = [radical_inverse(i,b) for b in data["bases"]]
        sum_monomial += x*y
    approximation = sum_monomial/count
    return [{"estimate":approximation,"signed_error":approximation-.25}]


def bayesian_one_change(data):
    sequence = data["binary"]

    def integrated_likelihood(start,stop):
        n = stop-start
        successes = sum(sequence[start:stop])
        return 1/((n+1)*math.comb(n,successes))

    weights = [integrated_likelihood(0,i)*integrated_likelihood(i,len(sequence))
               for i in range(1,len(sequence))]
    total = math.fsum(weights)
    return [{"split":i,"posterior_probability":w/total} for i,w in enumerate(weights,1)]


def expected_improvement(data):
    output = []
    for i,(center,sigma) in enumerate(data["predictive_normal"]):
        gap = center-data["incumbent"]
        if sigma==0:
            expected = max(0,gap)
        else:
            z = gap/sigma
            expected = gap*(1+math.erf(z/math.sqrt(2)))/2 + sigma*math.exp(-z*z/2)/math.sqrt(math.tau)
        output.append({"candidate":i,"expected_improvement":expected})
    return output


def maximin_design(data):
    score = [(name,min(math.dist(a,b) for a,b in itertools.combinations(points,2)))
             for name,points in data["designs"].items()]
    name,distance = min(score,key=lambda item:(-item[1],item[0]))
    return [{"design": name, "minimum_pair_distance":distance}]


def split_conformal(data):
    calibration = sorted(abs(y-p) for y,p in data["calibration_truth_prediction"])
    rank = math.ceil((len(calibration)+1)*(1-data["alpha"]))
    radius = calibration[rank-1]
    return [{"case":i,"lower":pred-radius,"upper":pred+radius}
            for i,pred in enumerate(data["future_prediction"])]


METHODS = {
    "self_normalized_importance_sampling": discrete_importance,
    "control_variate_mean_adjustment": control_variates,
    "stratified_mean_finite_population_variance": stratified_estimator,
    "systematic_particle_resampling": systematic_resampling,
    "inverse_cdf_exponential_sampling": inversion_sampling,
    "box_muller_antialigned_normals": box_muller,
    "finite_state_metropolis_acceptance": metropolis,
    "gelman_rubin_potential_scale_reduction": gelman_rubin,
    "beta_binomial_posterior_predictive": beta_binomial_prediction,
    "neyman_cost_adjusted_stratum_allocation": sample_allocation,
    "exact_empirical_bootstrap_median": exact_bootstrap,
    "halton_radical_inverse_cubature": halton_cubature,
    "integrated_single_changepoint_posterior": bayesian_one_change,
    "normal_posterior_expected_improvement": expected_improvement,
    "maximin_pair_distance_design": maximin_design,
    "split_conformal_absolute_residual_intervals": split_conformal,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    inputs = json.loads(Path("benchmark/datasets/model.json").read_text())
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(METHODS[method](inputs), allow_nan=False))


if __name__ == "__main__":
    main()
