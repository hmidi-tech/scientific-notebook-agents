"""Reference signal and stochastic-model analyses of observed price series."""

import cmath
import csv
import json
import math
from pathlib import Path
from statistics import mean


def dot(a, b):
    return math.fsum(x*y for x, y in zip(a, b, strict=True))


def solve(a, b):
    matrix = [list(row)+[rhs] for row, rhs in zip(a, b, strict=True)]
    for i in range(len(b)):
        pivot = max(range(i,len(b)),key=lambda index: abs(matrix[index][i]))
        matrix[i],matrix[pivot] = matrix[pivot],matrix[i]
        row = matrix[i]
        denominator = row[i]
        matrix[i] = [x/denominator for x in row]
        for j, other in enumerate(matrix):
            if j != i:
                matrix[j] = [x-other[i]*y for x,y in zip(other,matrix[i],strict=True)]
    return [row[-1] for row in matrix]


def regression(rows, response):
    columns = list(zip(*rows,strict=True))
    return solve([[dot(a,b) for b in columns] for a in columns], [dot(x,response) for x in columns])


def ljung_box(log_prices, returns):
    count = len(returns)
    center = mean(returns)
    r = [value-center for value in returns]
    denom = dot(r,r)
    autocorrelations = [dot(r[lag:],r[:-lag])/denom for lag in range(1,11)]
    return {"q10": count*(count+2)*math.fsum(rho*rho/(count-lag)
                                             for lag,rho in enumerate(autocorrelations,1))}


def yule_walker(log_prices, returns):
    mu = mean(returns)
    r = [value-mu for value in returns]
    g0 = dot(r,r)/len(r)
    g1 = dot(r[1:],r[:-1])/len(r)
    g2 = dot(r[2:],r[:-2])/len(r)
    phi = solve([[g0,g1],[g1,g0]],[g1,g2])
    return {"phi1": phi[0],"phi2":phi[1],"innovation_variance":g0-dot(phi,[g1,g2])}


def kalman(log_prices, returns):
    # Update scalar precision by conditioning independent Gaussian variables.
    m, v, likelihood = log_prices[0], .01, 0.0
    for observation in log_prices[1:]:
        prior_variance = v + .0001
        innovation_variance = prior_variance + .001
        likelihood -= .5*(math.log(2*math.pi*innovation_variance) + (observation-m)**2/innovation_variance)
        v = 1/(1/prior_variance+1/.001)
        m = v*(m/prior_variance + observation/.001)
    return {"filtered_last":m,"variance_last":v,"innovation_log_likelihood":likelihood}


def hp_filter(log_prices, returns):
    # Add second-difference contributions to a positive definite banded normal matrix.
    n = len(log_prices)
    diagonal = [1.]*n
    sub1, sub2 = [0.]*n,[0.]*n
    for i in range(n-2):
        diagonal[i] += 1600
        diagonal[i+1] += 6400
        diagonal[i+2] += 1600
        sub1[i+1] -= 3200
        sub1[i+2] -= 3200
        sub2[i+2] += 1600
    d, l1, l2, y = [0.]*n,[0.]*n,[0.]*n,[0.]*n
    for i in range(n):
        if i >= 2:
            l2[i] = sub2[i]/d[i-2]
        if i >= 1:
            l1[i] = (sub1[i] - l2[i]*l1[i-1])/d[i-1]
        d[i] = math.sqrt(diagonal[i]-l1[i]**2-l2[i]**2)
        y[i] = (log_prices[i]-l1[i]*y[i-1]-l2[i]*y[i-2])/d[i]
    fitted = [0.]*n
    for i in range(n-1,-1,-1):
        next1 = l1[i+1]*fitted[i+1] if i+1<n else 0
        next2 = l2[i+2]*fitted[i+2] if i+2<n else 0
        fitted[i] = (y[i]-next1-next2)/d[i]
    return {"trend_last":fitted[-1],"cycle_std_population":math.sqrt(mean(
        (a-b)**2 for a,b in zip(log_prices,fitted,strict=True)))}


def arch_lm(log_prices, returns):
    center = mean(returns)
    squared = [(x-center)**2 for x in returns]
    predictors = [(1,squared[i-1],squared[i-2],squared[i-3],squared[i-4],squared[i-5])
                  for i in range(5,len(squared))]
    response = squared[5:]
    fit = regression(predictors,response)
    sse = math.fsum((a-dot(x,fit))**2 for a,x in zip(response,predictors,strict=True))
    center = mean(response)
    sst = math.fsum((x-center)**2 for x in response)
    return {"arch_lm":len(response)*(1-sse/sst)}


def tail_index(log_prices, returns):
    losses = sorted((-x for x in returns if x<0),reverse=True)
    k = math.isqrt(len(losses))
    threshold = losses[k]
    hill = mean(math.log(loss/threshold) for loss in losses[:k])
    return {"tail_points":k,"loss_threshold":threshold,"power_law_exponent":1/hill}


def rank_change(log_prices, returns):
    ordered = sorted(enumerate(round(x,12) for x in returns),key=lambda item:item[1])
    ranks = [0.]*len(returns)
    i = 0
    while i<len(ordered):
        j = i+1
        while j<len(ordered) and ordered[j][1]==ordered[i][1]:
            j += 1
        rank = (i+1+j)/2
        for k,_ in ordered[i:j]:
            ranks[k] = rank
        i = j
    running = score = 0.
    split = 1
    n = len(returns)
    for t, value in enumerate(ranks[:-1],1):
        running += value
        u = 2*running-t*(n+1)
        if abs(u)>abs(score):
            score,split = u,t
    return {"split_index":split,"pettitt_u":score}


def haar_location(log_prices, returns):
    w = 16
    detail = []
    for idx in range(0,len(returns)-w+1,w):
        l = math.fsum(returns[idx:idx+8])
        r = math.fsum(returns[idx+8:idx+16])
        detail.append((l-r)/4)
    offset = max(range(len(detail)),key=lambda i: (abs(detail[i]),-i))
    return {"block_start":16*offset,"haar_coefficient":detail[offset],
            "haar_energy":dot(detail,detail)}


def regime(log_prices, returns):
    prob_low = .5
    likelihood = 0.
    for observation in returns:
        pred = .98*prob_low + .08*(1-prob_low)
        s1 = -.5*(observation/.01)**2-math.log(.01*math.sqrt(2*math.pi))
        s2 = -.5*(observation/.035)**2-math.log(.035*math.sqrt(2*math.pi))
        first,second = math.log(pred)+s1,math.log1p(-pred)+s2
        maximum = max(first,second)
        normalizer = maximum + math.log(math.exp(first-maximum)+math.exp(second-maximum))
        likelihood += normalizer
        prob_low = math.exp(first-normalizer)
    return {"last_high_regime_probability":1-prob_low,"log_likelihood":likelihood}


def cross_coherence(prices):
    first,second = aligned(prices, "AAPL","MSFT")
    x = [b-a for a,b in zip(first,first[1:])]
    y = [b-a for a,b in zip(second,second[1:])]
    n = 64
    cosine = [.5-.5*math.cos(2*math.pi*j/n) for j in range(n)]
    def spectral(w, k):
        m = mean(w)
        return sum((value-m)*weight*cmath.exp(-2j*math.pi*k*i/n)
                   for i,(value,weight) in enumerate(zip(w,cosine,strict=True)))

    results = []
    for k in (4,8,16):
        a,b = [list(spectral(seq[start:start+n],k) for start in range(0,len(seq)-n+1,n))
               for seq in (x,y)]
        cross = sum(u.conjugate()*v for u,v in zip(a,b,strict=True))
        pxx = math.fsum(abs(u)**2 for u in a)
        pyy = math.fsum(abs(v)**2 for v in b)
        results.append({"frequency_bin":k,"magnitude_squared_coherence":abs(cross)**2/(pxx*pyy)})
    return results


def aligned(prices, first, second):
    a,b = prices[first],prices[second]
    dates = sorted(set(a)&set(b))
    return [a[day] for day in dates],[b[day] for day in dates]


def cointegration(prices):
    first,second = aligned(prices,"AAPL","MSFT")
    regressors = [(1,z) for z in second]
    fit = regression(regressors,first)
    residual = [a-dot(x,fit) for a,x in zip(first,regressors,strict=True)]
    previous = residual[:-1]
    delta = [b-a for a,b in zip(residual,residual[1:])]
    cross = dot(previous,previous)
    beta = dot(previous,delta)/cross
    sq_error = math.fsum((a-beta*b)**2 for a,b in zip(delta,previous,strict=True))
    return [{"first_stage_slope":fit[1],"residual_unit_root_t":beta/math.sqrt(
        sq_error/(len(delta)-1)/cross)}]


def rolling_forecast_accuracy(log_prices, returns):
    errors = []
    for j in range(30,len(returns)):
        actual = returns[j]
        drift = mean(returns[j-30:j])
        errors.append(actual**2-(actual-drift)**2)
    avg = mean(errors)
    centered = [x-avg for x in errors]
    n = len(errors)
    long_run_variance = (dot(centered,centered)+2*math.fsum(
        (1-lag/6)*dot(centered[lag:],centered[:-lag]) for lag in range(1,6)))/n
    return {"loss_difference":avg,"hac_z":avg/math.sqrt(long_run_variance/n)}


SINGLE = {
    "ljung_box_autocorrelation_omnibus":ljung_box,
    "ar2_yule_walker_system":yule_walker,
    "scalar_kalman_conditioning":kalman,
    "hodrick_prescott_penalized_trend":hp_filter,
    "engle_arch_auxiliary_regression":arch_lm,
    "hill_extreme_loss_tail_index":tail_index,
    "pettitt_rank_changepoint":rank_change,
    "localized_haar_detail_energy":haar_location,
    "two_regime_gaussian_forward_filter":regime,
    "rolling_forecast_loss_hac":rolling_forecast_accuracy,
}
PAIR = {
    "welch_cross_spectral_coherence":cross_coherence,
    "residual_cointegration_unit_root":cointegration,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    prices = {}
    with Path("benchmark/datasets/temporal_models.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            prices.setdefault(row["ticker"],{})[row["date"]] = math.log(float(row["adjusted_close"]))
    if method in PAIR:
        result = PAIR[method](prices)
    else:
        result = []
        for ticker,timeseries in sorted(prices.items()):
            values = [timeseries[day] for day in sorted(timeseries)]
            changes = [b-a for a,b in zip(values,values[1:])]
            result.append({"ticker":ticker,**SINGLE[method](values,changes)})
    target = Path("pred_results/result.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(result,allow_nan=False))


if __name__ == "__main__":
    main()
