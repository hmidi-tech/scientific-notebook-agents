"""Diagnostics for an archived air-temperature grid and a coastal sensor."""
import csv
import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from pathlib import Path
from statistics import mean, median, variance


def one(out_field, value):
    return [{out_field: value}]


def field(data):
    return [round(sum(row)*100)/400 for row in data]


def harmonic(data):
    """Least-squares first daily harmonic on a complete 6-hour grid."""
    hours = [mean(mean(row) for row in data[i::4]) for i in range(4)]
    cosine = (hours[0] - hours[2]) / 2
    sine = (hours[1] - hours[3]) / 2
    return [{"amplitude_c": math.hypot(sine, cosine),
             "fitted_peak_utc_h": math.atan2(sine, cosine) % math.tau * 24 / math.tau}]


def correl(a, b):
    am, bm = mean(a), mean(b)
    ac, bc = [x-am for x in a], [y-bm for y in b]
    return math.fsum(x*y for x,y in zip(ac,bc)) / math.sqrt(
        math.fsum(x*x for x in ac)*math.fsum(y*y for y in bc))


def lead_lag(data):
    north, south = ([mean(row[i:i+2]) for row in data] for i in (0,2))
    dn = [b-a for a,b in zip(north,north[1:])]
    ds = [b-a for a,b in zip(south,south[1:])]
    result = []
    for lag in range(-4,5):
        start_n, start_s = max(0,-lag), max(0,lag)
        count = len(dn)-abs(lag)
        result.append({"lag_6h":lag, "correlation": correl(
            dn[start_n:start_n+count], ds[start_s:start_s+count])})
    return result


def hysteresis(data):
    signed = []
    for i in range(0,len(data),4):
        points = [(mean(r[:2]), mean(r[2:])) for r in data[i:i+4]]
        cycle = points[1:]+points[:1]
        signed.append(math.fsum(x*v-y*u for (x,y),(u,v) in zip(points,cycle))/2)
    return [{"signed_area_c2": mean(signed), "absolute_area_c2": mean(map(abs,signed))}]


def freeze_thaw(data):
    output = []
    for i, corner in enumerate(zip(*data,strict=True)):
        up = sum(a<0<=b for a,b in zip(corner,corner[1:]))
        down = sum(a>=0>b for a,b in zip(corner,corner[1:]))
        output.append({"corner":i,"freeze":down,"thaw":up})
    return output


def reference_dispersion(data):
    pairs = list(combinations(range(4),2))
    return [{"first":i,"second":j,"semivariance_c2":
             math.fsum((row[i]-row[j])**2 for row in data)/(2*len(data))}
            for i,j in pairs]


def allan(data):
    values = field(data)
    output = []
    for width in (1,4,28):
        blocks = [mean(values[i:i+width]) for i in range(0,len(values)-width+1,width)]
        output.append({"width_6h":width,"allan_c2":
                       mean((b-a)**2 for a,b in zip(blocks,blocks[1:]))/2})
    return output


def common_signal(data):
    site = [mean(column) for column in zip(*data,strict=True)]
    grand = mean(site)
    signals = [mean(row) for row in data]
    site_ss = len(data)*math.fsum((x-grand)**2 for x in site)
    time_ss = 4*math.fsum((x-grand)**2 for x in signals)
    error = math.fsum((x-signals[i]-site[j]+grand)**2
                      for i,row in enumerate(data) for j,x in enumerate(row))
    return [{"component":kind, "fraction": value/(site_ss+time_ss+error)}
            for kind,value in (("site",site_ss),("time",time_ss),("interaction",error))]


def temperature_wasserstein(data):
    x, y = sorted(field(data[::4])), sorted(field(data[2::4]))
    return one("earth_mover_c",mean(abs(a-b) for a,b in zip(x,y,strict=True)))


def temperature_lmoments(data):
    ordered = sorted(field(data))
    count = len(ordered)
    pwm = [math.fsum(math.comb(i,r)*x for i,x in enumerate(ordered)) /
           (count*math.comb(count-1,r)) for r in range(4)]
    b0,b1,b2,b3 = pwm
    l2 = 2*b1-b0
    return [{"l_scale_c":l2, "l_skew":(6*b2-6*b1+b0)/l2,
             "l_kurtosis":(20*b3-30*b2+12*b1-b0)/l2}]


def temperature_dfa(data):
    values = field(data)
    average = mean(values)
    accum = 0.0
    signal = []
    for value in values:
        accum += value-average
        signal.append(accum)
    result = []
    for width in (8,32,128):
        coordinates = [x-(width-1)/2 for x in range(width)]
        sxx = math.fsum(x*x for x in coordinates)
        sse = []
        for i in range(0,len(signal)-width+1,width):
            segment = signal[i:i+width]
            center = mean(segment)
            slope = math.fsum(x*y for x,y in zip(coordinates,segment))/sxx
            sse.extend((y-center-slope*x)**2 for x,y in zip(coordinates,segment))
        result.append({"window_6h":width,"fluctuation_c":math.sqrt(mean(sse))})
    return result


def sign_transport(data):
    values = field(data)
    symbols = [int(b>a) for a,b in zip(values,values[1:])]
    # Plug-in mutual information, conditioning on adjacent states of the sign process.
    joint = Counter(zip(symbols,symbols[1:]))
    first = Counter(symbols[:-1])
    second = Counter(symbols[1:])
    n = len(symbols)-1
    return one("adjacent_sign_information_bits", math.fsum(
        c/n * math.log2(c*n/(first[a]*second[b])) for (a,b),c in joint.items()))


def resolve(matrix, target):
    """Pivoted Gaussian elimination for a small dense system."""
    augmented = [list(row)+[value] for row,value in zip(matrix,target,strict=True)]
    for i in range(len(matrix)):
        pivot = max(range(i,len(matrix)),key=lambda j: abs(augmented[j][i]))
        augmented[pivot],augmented[i] = augmented[i],augmented[pivot]
        diagonal = augmented[i][i]
        augmented[i] = [x/diagonal for x in augmented[i]]
        for j,row in enumerate(augmented):
            if i != j:
                factor = row[i]
                augmented[j] = [x-factor*y for x,y in zip(row,augmented[i])]
    return [row[-1] for row in augmented]


def linear_sse(design, target):
    cols = list(zip(*design))
    gram = [[math.fsum(x*y for x,y in zip(a,b)) for b in cols] for a in cols]
    right = [math.fsum(x*y for x,y in zip(col,target)) for col in cols]
    coef = resolve(gram,right)
    return math.fsum((y-math.fsum(a*b for a,b in zip(row,coef)))**2
                     for row,y in zip(design,target))


def conditional_predictability(data):
    north, south = ([mean(row[i:i+2]) for row in data] for i in (0,2))
    dn = [b-a for a,b in zip(north,north[1:])]
    ds = [b-a for a,b in zip(south,south[1:])]
    restricted = [(1,a,b) for a,b in zip(ds[1:-1],ds[:-2],strict=True)]
    unrestricted = [(*base,u,v) for base,u,v in zip(restricted,dn[1:-1],dn[:-2],strict=True)]
    target = ds[2:]
    old = linear_sse(restricted,target)
    new = linear_sse(unrestricted,target)
    return one("granger_f_statistic", ((old-new)/2)/(new/(len(target)-5)))


def permutation_patterns(data):
    values = field(data)
    patterns = Counter()
    for triple in zip(values,values[1:],values[2:]):
        patterns[tuple(sorted(range(3),key=lambda i: (triple[i],i)))] += 1
    count = len(values)-2
    entropy = -math.fsum((n/count)*math.log2(n/count) for n in patterns.values())
    return [{"observed_patterns":len(patterns),"normalized_permutation_entropy":entropy/math.log2(6)}]


def covariance_mode(data):
    # Power iteration extracts the leading spatial EOF and its reconstruction loss.
    cols = list(zip(*data))
    centered = [[x-center for x in col] for col,center in zip(cols,map(mean,cols))]
    n = len(data)
    cov = [[math.fsum(a*b for a,b in zip(x,y))/n for y in centered] for x in centered]
    vec = [.5]*4
    for _ in range(40):
        update = [math.fsum(a*b for a,b in zip(row,vec)) for row in cov]
        norm = math.hypot(*update)
        vec = [value/norm for value in update]
    scores = [math.fsum(a*b for a,b in zip(vec,row)) for row in zip(*centered)]
    error = math.fsum((x-vec[j]*scores[i])**2 for j,col in enumerate(centered) for i,x in enumerate(col))
    total = math.fsum(x*x for col in centered for x in col)
    return [{"corner": j, "loading": x, "unexplained_fraction":error/total} for j,x in enumerate(vec)]


def interpolate_quantile(ordered, p):
    position = p*(len(ordered)-1)
    i = int(position)
    frac = position-i
    return ordered[i]+frac*(ordered[min(i+1,len(ordered)-1)]-ordered[i])


def conditional_tail(data):
    values = list(zip(*data))
    thresholds = [interpolate_quantile(sorted(col),.95) for col in values]
    output = []
    for i,j in combinations(range(4),2):
        n = sum(row[i]>thresholds[i] for row in data)
        both = sum(row[i]>thresholds[i] and row[j]>thresholds[j] for row in data)
        output.append({"conditioning_corner":i,"other_corner":j,"conditional_exceedance":both/n})
    return output


def prepare_sst(input_rows):
    return [(datetime.fromisoformat(r["time"].replace("Z","+00:00")),
             float(r["temperature_c"])) for r in input_rows]


def sst_allometric_variance(data):
    buckets = defaultdict(list)
    for t,x in data:
        if t.minute == 0:
            buckets[t.date()].append(x)
    records = [(mean(x),variance(x)) for x in buckets.values() if len(x)==24]
    lx = [math.log(x) for x,y in records if x>0 and y>0]
    ly = [math.log(y) for x,y in records if x>0 and y>0]
    mx,my = mean(lx),mean(ly)
    slope = math.fsum((x-mx)*(y-my) for x,y in zip(lx,ly))/math.fsum((x-mx)**2 for x in lx)
    return [{"complete_positive_days":len(lx),"fluctuation_scaling_exponent":slope}]


def sst_sampling_bias(data):
    intervals = [(t,u,a,b) for (t,a),(u,b) in zip(data,data[1:]) if 0<(u-t).total_seconds()<=10800]
    terms = defaultdict(list)
    for t,u,a,b in intervals:
        terms[t.strftime("%Y-%m")].append(((u-t).total_seconds(),a,b))
    return [{"month": key, "time_minus_unweighted_c": 
             math.fsum(dt*(a+b)/2 for dt,a,b in records)/math.fsum(dt for dt,a,b in records) -
             mean(a for dt,a,b in records)} for key,records in sorted(terms.items())]


def sst_median_filter(data):
    output = defaultdict(list)
    for (t,a),(u,b),(v,c) in zip(data,data[1:],data[2:]):
        if (u-t).total_seconds()==(v-u).total_seconds()==1800:
            output[u.strftime("%Y-%m")].append(b-median([a,b,c]))
    return [{"month": month, "residual_rms_c":math.sqrt(mean(x*x for x in values))}
            for month,values in sorted(output.items())]


def sst_linear_reconstruction(data):
    errors = defaultdict(list)
    for (t,a),(u,b),(v,c) in zip(data,data[1:],data[2:]):
        step, next_step = (u-t).total_seconds(), (v-u).total_seconds()
        if u.hour % 4 == 0 and u.minute == 0 and 0<step<=3600 and 0<next_step<=3600:
            estimate = a+(c-a)*step/(step+next_step)
            errors[u.strftime("%Y-%m")].append(estimate-b)
    return [{"month": month, "held_out": len(values), "rmse_c":math.sqrt(mean(x*x for x in values))}
            for month,values in sorted(errors.items())]


AIR = {
    "diurnal_first_harmonic_phase": harmonic,
    "north_south_change_cross_correlogram": lead_lag,
    "thermal_spatial_hysteresis_polygon": hysteresis,
    "bidirectional_freeze_thaw_crossings": freeze_thaw,
    "grid_point_empirical_semivariance": reference_dispersion,
    "nonoverlapping_allan_temperature_variance": allan,
    "two_way_spatiotemporal_variance_decomposition": common_signal,
    "diurnal_distribution_wasserstein": temperature_wasserstein,
    "temperature_probability_weighted_lmoments": temperature_lmoments,
    "temperature_detrended_fluctuation": temperature_dfa,
    "temperature_sign_transition_information": sign_transport,
    "granger_increment_predictability": conditional_predictability,
    "temperature_ordinal_pattern_entropy": permutation_patterns,
    "spatial_eof_rank_one_reconstruction": covariance_mode,
    "empirical_spatial_tail_dependence": conditional_tail,
}
SST = {
    "taylor_thermal_fluctuation_scaling": sst_allometric_variance,
    "irregular_sampling_temperature_weight_bias": sst_sampling_bias,
    "coastal_median_filter_residual_power": sst_median_filter,
    "held_out_local_linear_interpolation": sst_linear_reconstruction,
}


def main():
    config = json.loads(Path("computation.json").read_text())
    method = config["method"]
    with Path("benchmark/datasets/climate.csv").open(newline="") as stream:
        records = list(csv.DictReader(stream))
    if method in AIR:
        data = [tuple(int(row[name])/config["scale"] for name in ("nw","ne","sw","se")) for row in records]
        result = AIR[method](data)
    else:
        result = SST[method](prepare_sst(records))
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
