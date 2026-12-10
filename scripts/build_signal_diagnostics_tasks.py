"""Validate distinct diagnostics for the archived trading-session price data."""

import argparse
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT


RECIPES = {
    "biased_lag_one_return_autocorrelation": (997,2,"Demean all daily returns. Divide the sum of "
                                               "successive centered-return products by the sum "
                                               "of all squared centered returns. Return ticker "
                                               "and lag_one_autocorrelation."),
    "amihud_dollar_volume_illiquidity": (998,2,"For each session with a daily return and positive "
                                          "volume, divide the absolute daily return by unadjusted "
                                          "close times volume for the same session. Take the "
                                          "mean and multiply by one million. Return ticker, "
                                          "sessions and amihud_per_million."),
    "overlapping_return_variance_ratio": (999,2,"Compute all overlapping five-session return sums. "
                                            "Divide their sample variance by five times the "
                                            "sample variance of daily returns, using n-1 each time. "
                                            "Return ticker and five_session_variance_ratio."),
    "wald_wolfowitz_return_sign_runs": (20432,3,"Discard zero returns. Count positive, negative "
                                           "and runs of constant sign. Return ticker, positive, "
                                           "negative, runs, and runs_z using the Wald–Wolfowitz "
                                           "normal statistic without continuity correction. Treat "
                                           "returns between exactly equal prices as zero."),
    "bipower_jump_variation_decomposition": (20518,8,"Let r be daily returns and n their count. "
                                                "Compute bipower variation as (pi/2)*n/(n-1) "
                                                "times the sum of products of adjacent absolute "
                                                "returns. Return ticker, bipower_variation and "
                                                "nonnegative_jump_fraction, the positive part of "
                                                "one minus bipower divided by the sum of r squared."),
    "return_periodogram_band_energy": (20518,3,"Demean daily returns and use an unwindowed discrete "
                                           "Fourier transform. Return ticker and band_power_fraction, "
                                           "the power in absolute frequencies from 0.1 inclusive to "
                                           "0.2 exclusive cycles per observed session, divided by all "
                                           "non-DC Fourier power. Include both signs of frequency."),
    "stochastic_high_low_oscillator": (20446,3,"Use raw session prices. For each complete trailing "
                                          "14-session window, K is final close minus minimum low, "
                                          "divided by maximum high minus minimum low. Return ticker, "
                                          "last_fast_k and last_slow_d (mean of last three K values), "
                                          "using fractions without multiplying by 100."),
}


def oracle(rows):
    import numpy as np
    import pandas as pd
    from scipy.signal import periodogram

    frame = pd.DataFrame(rows).sort_values("date")
    fields = ["adjusted_close","close","low","high","volume"]
    frame[fields] = frame[fields].astype(float)
    result = {key: [] for key in RECIPES}
    for name,g in frame.groupby("ticker",sort=True):
        prices = g.adjusted_close.to_numpy()
        returns = np.diff(np.log(prices))
        c = returns-returns.mean()
        autocorrelation = np.correlate(c,c,mode="full")
        one = float(autocorrelation[len(c)]/autocorrelation[len(c)-1])
        dollar = (g.close*g.volume).to_numpy()[1:]
        eligible = dollar > 0
        traded = float(np.mean(np.abs(returns[eligible])/dollar[eligible])*1e6)
        rolling = g.adjusted_close.transform(np.log).diff(5).dropna().to_numpy()
        ratio = float(np.var(rolling,ddof=1)/(5*np.var(returns,ddof=1)))
        signs = np.sign(np.diff(prices))
        signs = signs[signs != 0]
        p,m = int((signs>0).sum()),int((signs<0).sum())
        runs = int(np.count_nonzero(np.diff(signs))+1)
        n = p+m
        expected = 1+2*p*m/n
        sd = np.sqrt((expected-1)*(expected-2)/(n-1))
        absolute = np.abs(returns)
        bipower = float((np.pi/2)*len(absolute)*np.mean(absolute[1:]*absolute[:-1]))
        jump = max(0.,float(1-bipower/(returns @ returns)))
        freq,power = periodogram(returns,detrend="constant",scaling="spectrum")
        band = float(power[(freq >= .1)&(freq < .2)].sum()/power[1:].sum())
        low = g.low.rolling(14).min()
        k = (g.close-low)/(g.high.rolling(14).max()-low)
        values = ({"lag_one_autocorrelation":one},
                  {"sessions":int(eligible.sum()),"amihud_per_million":traded},
                  {"five_session_variance_ratio":ratio},
                  {"positive":p,"negative":m,"runs":runs,"runs_z":float((runs-expected)/sd)},
                  {"bipower_variation":bipower,"nonnegative_jump_fraction":jump},
                  {"band_power_fraction":band},
                  {"last_fast_k":float(k.iloc[-1]),"last_slow_d":float(k.iloc[-3:].mean())})
        for key, value in zip(RECIPES,values,strict=True):
            result[key].append({"ticker":name, **value})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    build_batches(args.archive, output, (("stocks","stocks.csv",RECIPES,oracle,
                                          "Group by ticker and order by increasing date. Daily "
                                          "returns are log changes in adjusted close between "
                                          "observed sessions. Sort results by ticker. "),),
                  "signal_diagnostics_reference.py", "prices.csv")
