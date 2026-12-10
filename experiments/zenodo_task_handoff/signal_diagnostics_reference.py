"""Reference temporal dependence and trading-session diagnostics."""

import cmath
import csv
import json
import math
from pathlib import Path
from statistics import mean, variance


def return_autocorrelation(records, returns):
    mean_return = mean(returns)
    centered = [r-mean_return for r in returns]
    return {"lag_one_autocorrelation": math.fsum(a*b for a,b in zip(centered,centered[1:])) /
            math.fsum(x*x for x in centered)}


def relative_amihud(records, returns):
    contributions = [abs(log_return)/(float(row["close"])*int(row["volume"]))
                     for log_return,row in zip(returns,records[1:]) if int(row["volume"])>0]
    return {"sessions": len(contributions), "amihud_per_million": 1e6*mean(contributions)}


def overlapping_variance_ratio(records, returns):
    daily_variance = variance(returns)
    windows = [math.fsum(returns[i:i+5]) for i in range(len(returns)-4)]
    return {"five_session_variance_ratio": variance(windows)/(5*daily_variance)}


def signed_runs_test(records, returns):
    signs = [x>0 for x in returns if x != 0]
    count = len(signs)
    positives = sum(signs)
    negatives = count-positives
    runs = 1+sum(x!=y for x,y in zip(signs,signs[1:]))
    product = 2*positives*negatives
    expected = 1+product/count
    variance_runs = product*(product-count)/(count**2*(count-1))
    return {"positive":positives, "negative":negatives, "runs":runs,
            "runs_z":(runs-expected)/math.sqrt(variance_runs)}


def realized_bipower(records, returns):
    absolute = list(map(abs,returns))
    variation = math.fsum(x*x for x in returns)
    bipower = math.pi/2*len(absolute)/(len(absolute)-1)*math.fsum(
        a*b for a,b in zip(absolute,absolute[1:]))
    return {"bipower_variation": bipower, "nonnegative_jump_fraction":
            max(0,variation-bipower)/variation}


def return_band_power(records, returns):
    avg = mean(returns)
    centered = [r-avg for r in returns]
    n = len(centered)
    total = n*math.fsum(r*r for r in centered)
    band = 0.0
    for k in range(1,n//2+1):
        if .1 <= k/n < .2:
            basis = cmath.exp(-2j*math.pi*k/n)
            coefficient = sum(value*basis**i for i, value in enumerate(centered))
            band += 2*abs(coefficient)**2
    return {"band_power_fraction": band/total}


def stochastic_oscillator(records, returns):
    values = []
    for i in range(13,len(records)):
        window = records[i-13:i+1]
        high = max(float(row["high"]) for row in window)
        low = min(float(row["low"]) for row in window)
        values.append((float(records[i]["close"])-low)/(high-low))
    return {"last_fast_k":values[-1], "last_slow_d":mean(values[-3:])}


METHODS = {
    "biased_lag_one_return_autocorrelation": return_autocorrelation,
    "amihud_dollar_volume_illiquidity": relative_amihud,
    "overlapping_return_variance_ratio": overlapping_variance_ratio,
    "wald_wolfowitz_return_sign_runs": signed_runs_test,
    "bipower_jump_variation_decomposition": realized_bipower,
    "return_periodogram_band_energy": return_band_power,
    "stochastic_high_low_oscillator": stochastic_oscillator,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    with Path("benchmark/datasets/prices.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    output = []
    for ticker in sorted({row["ticker"] for row in rows}):
        records = sorted((row for row in rows if row["ticker"]==ticker),key=lambda row: row["date"])
        logs = [math.log(float(row["adjusted_close"])) for row in records]
        returns = [b-a for a,b in zip(logs,logs[1:])]
        output.append({"ticker":ticker, **METHODS[method](records,returns)})
    destination = Path("pred_results/result.json")
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    main()
