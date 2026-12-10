"""Reconstruct statistical diagnostics from historical trading observations."""

import csv
import json
import math
import statistics
from collections import defaultdict
from datetime import date
from itertools import combinations, pairwise
from pathlib import Path


def groups_by_ticker(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["ticker"]].append(row)
    return {ticker: sorted(series,key=lambda r:r["date"]) for ticker,series in sorted(grouped.items())}


def returns(series):
    return [(p["date"],r["date"],math.log(float(r["adjusted_close"])/float(p["adjusted_close"])))
            for p,r in pairwise(series)]


def series_analysis(data, method):
    groups = groups_by_ticker(data)
    if method == "synchronized_return_covariance":
        output = []
        indexed = {k:{(before,after):v for before,after,v in returns(r)} for k,r in groups.items()}
        for a,b in combinations(groups,2):
            keys = sorted(indexed[a].keys() & indexed[b].keys())
            covariance = statistics.covariance([indexed[a][k] for k in keys],[indexed[b][k] for k in keys])
            output.append({"first":a,"second":b,"sessions":len(keys),"covariance":covariance})
        return output
    if method == "weekly_ohlcv":
        series = [r for r in groups["AAPL"] if r["year"]=="2012"]
        grouped = defaultdict(list)
        for r in series:
            cal = date.fromisoformat(r["date"]).isocalendar()
            grouped[cal.year,cal.week].append(r)
        return [{"iso_year":y,"iso_week":w,"open":float(r[0]["open"]),"close":float(r[-1]["close"]),
                 "high":max(float(v["high"]) for v in r),"low":min(float(v["low"]) for v in r),
                 "volume":sum(int(v["volume"]) for v in r)}
                for (y,w),r in sorted(grouped.items())]
    output = []
    for ticker,series in groups.items():
        if method == "adjusted_price_drawdown":
            peak = series[0]
            answer = {"ticker":ticker,"peak_date":peak["date"],"trough_date":peak["date"],"loss_fraction":0.0}
            for row in series:
                value = float(row["adjusted_close"])
                if value > float(peak["adjusted_close"]):
                    peak = row
                loss = 1-value/float(peak["adjusted_close"])
                if loss>answer["loss_fraction"]:
                    answer.update(peak_date=peak["date"],trough_date=row["date"],loss_fraction=loss)
        elif method == "session_log_decomposition":
            overnight = math.fsum(math.log(float(b["open"])/float(a["close"])) for a,b in pairwise(series))
            intraday = math.fsum(math.log(float(r["close"])/float(r["open"])) for r in series[1:])
            answer = {"ticker":ticker,"overnight_log":overnight,"intraday_log":intraday,"combined_log":overnight+intraday}
        elif method == "annual_realized_quadratic_variation":
            annual = defaultdict(list)
            for _,day,value in returns(series):
                annual[day[:4]].append(value*value)
            output.extend({"ticker":ticker,"year":year,"returns":len(values),"realized_variance":math.fsum(values)}
                          for year,values in sorted(annual.items()))
            continue
        elif method == "realized_lower_tail_mean":
            history = sorted(value for _,_,value in returns(series))
            n = (len(history)+19)//20
            answer = {"ticker":ticker,"tail_count":n,"tail_average":statistics.fmean(history[:n])}
        elif method == "rolling_robust_anomaly_rate":
            history = [v for _,_,v in returns(series)]
            scores = []
            for i,value in enumerate(history[20:],20):
                window = history[i-20:i]
                center = statistics.median(window)
                mad = statistics.median(abs(v-center) for v in window)
                if mad:
                    scores.append(abs(value-center)/mad)
            answer = {"ticker":ticker,"eligible":len(scores),"flagged":sum(s>5 for s in scores)}
        elif method == "ewma_return_variance":
            variance = 0.0
            for _,_,value in returns(series):
                variance = .94*variance+.06*value**2
            answer = {"ticker":ticker,"final_variance":variance}
        elif method == "parkinson_range_variance":
            estimate = math.fsum(math.log(float(r["high"])/float(r["low"]))**2 for r in series)
            answer = {"ticker":ticker,"sessions":len(series),
                      "daily_variance":estimate/(4*len(series)*math.log(2))}
        elif method == "largest_adjustment_factor_jump":
            moves = []
            for a,b in pairwise(series):
                before = float(a["adjusted_close"])/float(a["close"])
                after = float(b["adjusted_close"])/float(b["close"])
                ratio = after/before
                moves.append((abs(math.log(ratio)),b["date"],ratio))
            largest = max(t[0] for t in moves)
            _,day,ratio = min((t for t in moves if abs(t[0]-largest)<=1e-12),key=lambda t:t[1])
            answer = {"ticker":ticker,"date":day,"factor_ratio":ratio,"absolute_log_change":largest}
        else:
            raise ValueError(f"Unknown time-series analysis: {method}")
        output.append(answer)
    return output


def main():
    root = Path(__file__).resolve().parent
    method = json.loads((root/"computation.json").read_text())["method"]
    with (root/"benchmark/datasets/series.csv").open(newline="") as stream:
        data = list(csv.DictReader(stream))
    target = Path("pred_results/result.json")
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(series_analysis(data,method),allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
