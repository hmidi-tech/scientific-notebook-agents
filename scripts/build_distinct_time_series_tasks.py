"""Validate independent temporal estimators on the archived price sample."""

import argparse
import math
from itertools import combinations
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT

METHODS = {
    "adjusted_price_drawdown": (20446,3,"For each ticker compute the maximum decline relative to a "
                                "previous running high of adjusted close. Return ticker, peak_date, "
                                "trough_date, and loss_fraction. Use the earliest peak for tied highs "
                                "and earliest trough for equal losses."),
    "session_log_decomposition": (997,2,"For each ticker, on every row except the first sum the "
                                   "log(open/previous close) and log(close/open) separately. Return "
                                   "ticker, overnight_log, intraday_log, and their sum combined_log."),
    "annual_realized_quadratic_variation": (20432,3,"Compute natural-log adjusted-close returns "
                                            "between consecutive observations of each ticker. For "
                                            "each calendar year of the return's end date, return "
                                            "ticker, year (string), returns, and realized_variance "
                                            "as the sum of squared returns without demeaning."),
    "realized_lower_tail_mean": (998,2,"For each ticker compute adjusted-close log returns between "
                                 "consecutive observations. Take the smallest ceil(0.05*n) returns. "
                                 "Return ticker, tail_count, and tail_average."),
    "rolling_robust_anomaly_rate": (20518,18,"For each ticker compute adjusted-close log returns. For "
                                    "each return after the first 20, find the median and median absolute "
                                    "deviation (MAD) of the previous 20 returns. Ignore windows with "
                                    "zero MAD. Flag returns more than five MADs from their window median. "
                                    "Return ticker, eligible, and flagged."),
    "ewma_return_variance": (20518,8,"For each ticker initialize a variance estimate to zero. "
                            "For each chronological adjusted-close log return, multiply the previous "
                            "variance by 0.94 and add 0.06 times the squared return. Return ticker and final_variance."),
    "parkinson_range_variance": (999,2,"Use the unadjusted daily highs and lows. For each ticker return "
                                 "ticker, sessions, and daily_variance as mean(log(high/low)^2)/(4*log(2))."),
    "largest_adjustment_factor_jump": (20518,3,"For each ticker form the ratio adjusted_close/close "
                                       "on each date. Find the largest absolute natural-log change "
                                       "of this ratio between consecutive observations. Treat changes "
                                       "within 1e-12 of the maximum as ties and choose the earliest end date. "
                                       "Return ticker, date, factor_ratio (current factor divided by previous), "
                                       "and absolute_log_change (the maximum)."),
    "synchronized_return_covariance": (20432,3,"For each ticker compute adjusted-close log returns. "
                                       "Match intervals across each ticker pair using both start and end dates. "
                                       "Return first, second, sessions, and sample covariance with denominator "
                                       "n-1, in lexicographic pair order."),
    "weekly_ohlcv": (20446,3,"Using AAPL records whose date is in calendar year 2012, aggregate by ISO "
                     "week. Return iso_year, iso_week, open from the first session, close from the last "
                     "session, high as the maximum, low as the minimum, and total volume. Sort by ISO year and week."),
}


def independent_oracles(rows):
    # NumPy/pandas from the existing scientific environment are validation tools only.
    import numpy as np
    import pandas as pd

    frame = pd.DataFrame(rows)
    number_fields = ["open","high","low","close","adjusted_close"]
    frame[number_fields] = frame[number_fields].astype(float)
    frame["volume"] = frame["volume"].astype(int)
    if (frame[number_fields]<=0).any().any() or frame.duplicated(["ticker","date"]).any():
        raise ValueError("Unexpected missing price or repeated session")
    series = frame.sort_values(["ticker","date"])
    indexed = {}
    result = {k:[] for k in METHODS}
    for label, group in series.groupby("ticker",sort=True):
        adjusted = group["adjusted_close"].to_numpy()
        frame_log = np.log(adjusted)
        r = np.diff(frame_log)
        squared = r*r
        dates = group["date"].to_numpy()
        indexed[label] = pd.Series(r,index=pd.MultiIndex.from_arrays((dates[:-1],dates[1:])))
        drops = 1-adjusted/np.maximum.accumulate(adjusted)
        trough = int(np.argmax(drops))
        peak = int(np.argmax(adjusted[:trough+1]))
        result["adjusted_price_drawdown"].append({"ticker":label,"peak_date":dates[peak],
                                                 "trough_date":dates[trough],"loss_fraction":float(drops[trough])})
        opening = np.log(group["open"].to_numpy()[1:])
        closing = np.log(group["close"].to_numpy())
        intraday = float((closing[1:]-opening).sum())
        combined = float(closing[-1]-closing[0])
        result["session_log_decomposition"].append({"ticker":label,"overnight_log":combined-intraday,
                                                     "intraday_log":intraday,"combined_log":combined})
        years = group["year"].to_numpy()[1:]
        for year in sorted(set(years)):
            selection = squared[years==year]
            result["annual_realized_quadratic_variation"].append({"ticker":label,"year":year,
                               "returns":int(selection.size),"realized_variance":float(selection.sum())})
        count = math.ceil(.05*r.size)
        tail = np.partition(r,count-1)[:count]
        result["realized_lower_tail_mean"].append({"ticker":label,"tail_count":count,"tail_average":float(tail.mean())})
        windows = np.lib.stride_tricks.sliding_window_view(r,21)
        centers = np.median(windows[:,:20],axis=1)
        spreads = np.median(np.abs(windows[:,:20]-centers[:,None]),axis=1)
        finite = spreads>0
        result["rolling_robust_anomaly_rate"].append({"ticker":label,"eligible":int(finite.sum()),
                   "flagged":int(np.sum(finite & (np.abs(windows[:,20]-centers)>5*spreads)))})
        weights = .06 * np.power(.94,np.arange(r.size-1,-1,-1))
        result["ewma_return_variance"].append({"ticker":label,"final_variance":float(weights@squared)})
        amplitude = np.log(group["high"].to_numpy())-np.log(group["low"].to_numpy())
        result["parkinson_range_variance"].append({"ticker":label,"sessions":len(group),
                                                   "daily_variance":float(amplitude@amplitude/(4*len(group)*math.log(2)))})
        changes = r-np.diff(closing)
        maximum = float(np.abs(changes).max())
        position = int(np.flatnonzero(np.abs(np.abs(changes)-maximum)<=1e-12)[0])
        result["largest_adjustment_factor_jump"].append({"ticker":label,"date":dates[position+1],
                    "factor_ratio":float(np.exp(changes[position])),"absolute_log_change":maximum})
    for a,b in combinations(sorted(indexed),2):
        paired = pd.concat([indexed[a],indexed[b]],axis=1,join="inner")
        result["synchronized_return_covariance"].append({"first":a,"second":b,
            "sessions":len(paired),"covariance":float(np.cov(paired.to_numpy(),rowvar=False,ddof=1)[0,1])})
    apple = series[(series["ticker"]=="AAPL")&(series["year"]=="2012")].copy()
    wk = pd.to_datetime(apple["date"]).dt.isocalendar()
    apple["iso_year"],apple["iso_week"] = wk["year"],wk["week"]
    result["weekly_ohlcv"] = apple.groupby(["iso_year","iso_week"],as_index=False).agg(
        {"open":"first","close":"last","high":"max","low":"min","volume":"sum"}
    ).to_dict(orient="records")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new directory inside the project")
    families = (("stocks","stocks.csv",METHODS,independent_oracles,
                 "Use the historical sample as supplied. Treat dates as trading observations, "
                 "omit no sessions unless specified, and order ticker groups alphabetically. "),)
    build_batches(args.archive,out,families,"time_series_methods_reference.py","series.csv")


if __name__ == "__main__":
    main()
