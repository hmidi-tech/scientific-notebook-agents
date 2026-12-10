"""Validate distinct stochastic and signal models on archived price observations."""

import argparse
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT


RECIPES = {
    "ljung_box_autocorrelation_omnibus": (
        1000, 0, "Test joint serial dependence in returns with the Ljung–Box Q statistic "
        "through lag 10. Use full sample mean and biased autocovariances with the common "
        "return sum of squared deviations as the normalization for each lag. Return ticker and q10."),
    "ar2_yule_walker_system": (
        1000, 0, "Fit an AR(2) to demeaned returns by the Yule–Walker equations, using "
        "biased autocovariances with denominator n at lags 0, 1 and 2. Return ticker, phi1, "
        "phi2 and innovation_variance (lag-zero autocovariance minus the scalar product "
        "of the fitted coefficients and the lag-one and lag-two autocovariances)."),
    "scalar_kalman_conditioning": (
        20475, 3, "Filter log adjusted prices with a scalar Gaussian random walk "
        "and independent Gaussian observation noise. Initialize the posterior mean to "
        "the first observed log price and its variance to .01. Starting at the second "
        "observation, add process variance .0001 to predict, then condition with observation "
        "variance .001. Return ticker, filtered_last, variance_last and "
        "innovation_log_likelihood (sum of Gaussian predictive log densities after initialization)."),
    "hodrick_prescott_penalized_trend": (
        20446, 3, "Apply the Hodrick–Prescott filter to log adjusted closing prices "
        "with smoothness penalty 1600, minimizing squared residuals plus this penalty "
        "times squared second differences. Return ticker, trend_last and "
        "cycle_std_population as the population standard deviation of observations minus trend."),
    "engle_arch_auxiliary_regression": (
        1000, 0, "Take the squared deviations of returns from their sample mean. "
        "Regress each value with five predecessors on those five lagged values and "
        "an intercept. Return ticker and arch_lm as the auxiliary regression sample size "
        "times its coefficient of determination."),
    "hill_extreme_loss_tail_index": (
        998, 0, "Keep strictly negative log returns and sort their positive loss magnitudes "
        "descending. Let k be the floor of the square root of the number of losses. "
        "Use the (k+1)st loss as the threshold. Return ticker, tail_points (k), loss_threshold "
        "and power_law_exponent as the reciprocal of the average log ratio of the largest "
        "k losses to the threshold."),
    "pettitt_rank_changepoint": (
        20475, 3, "Rank returns with average ranks on ties. To determine exact ties, round "
        "returns to 12 decimal places before ranking. For each split after t returns, "
        "U_t = 2 times their cumulative rank sum minus t*(n+1). Among t=1 to n-1 select "
        "the earliest maximum absolute U_t. Return ticker, split_index (the count t) and "
        "pettitt_u (the signed statistic at that split)."),
    "localized_haar_detail_energy": (
        999, 0, "Divide returns into nonoverlapping 16-session blocks, dropping any "
        "incomplete block. In each block compute the normalized Haar detail coefficient "
        "as (sum of first eight minus sum of last eight)/4. Return ticker, block_start "
        "(zero-based return index of the largest absolute coefficient, earliest on ties), "
        "haar_coefficient (signed) and haar_energy (sum of squares of all block coefficients)."),
    "two_regime_gaussian_forward_filter": (
        20475, 3, "Given a two-state hidden Markov model, use zero-mean Gaussian return "
        "observations with standard deviations .01 in the low state and .035 in the high "
        "state. Low-to-high transition probability is .02, high-to-low .08. Initialize "
        "state probabilities to one half each before the first transition. Apply a transition "
        "before each observation update, including the first. Return ticker, "
        "last_high_regime_probability and log_likelihood (log probability density of the full sequence)."),
    "rolling_forecast_loss_hac": (
        997, 0, "Compare one-session log return forecasts of zero versus the mean of "
        "the previous 30 returns. Use every forecast with a complete preceding window. "
        "Form each squared-loss difference d as zero-forecast loss minus rolling-mean "
        "forecast loss. Return ticker, loss_difference (mean of d) and hac_z (that mean "
        "divided by its standard error). Use Bartlett HAC long-run variance with lags "
        "1 through 5, weights 1-lag/6, centered d and common divisor n at every lag. "
        "The standard error is sqrt(long-run variance/n)."),
    "welch_cross_spectral_coherence": (
        20475, 3, "Order the dates shared by AAPL and MSFT and compute their log returns "
        "between consecutive shared dates. Segment both into the same nonoverlapping groups "
        "of 64 consecutive returns, dropping remainders. In each segment remove the segment "
        "mean then apply the periodic Hann window and take the discrete Fourier transform. "
        "For bins 4, 8 and 16 return frequency_bin and magnitude_squared_coherence of the two "
        "series (squared absolute summed cross spectrum divided by the product of summed "
        "autospectra), in bin order."),
    "residual_cointegration_unit_root": (
        20475, 3, "Use only dates shared by AAPL and MSFT. Fit an intercept-inclusive OLS "
        "regression of log AAPL price on log MSFT price. On the residual series, regress "
        "first differences on the one-session lagged level without an intercept or other lags. "
        "Return one row with first_stage_slope and residual_unit_root_t (second-stage coefficient "
        "divided by its conventional OLS standard error using residual degrees of freedom)."),
}


def oracle(rows):
    import numpy as np
    from scipy import signal, special, sparse, stats
    from scipy.linalg import solve_toeplitz
    from scipy.sparse.linalg import spsolve

    groups = {}
    for row in rows:
        groups.setdefault(row["ticker"],{})[row["date"]] = float(row["adjusted_close"])
    output = {label: [] for label in RECIPES}
    for ticker, group in sorted(groups.items()):
        prices = np.log([group[key] for key in sorted(group)])
        returns = np.diff(prices)
        n = returns.size
        centered = returns-returns.mean()
        g = signal.fftconvolve(centered,centered[::-1],mode="full")[n-1:n+10]/n
        output["ljung_box_autocorrelation_omnibus"].append(
            {"ticker":ticker,"q10":float(n*(n+2)*np.sum((g[1:]/g[0])**2/(n-np.arange(1,11))))})
        phi = solve_toeplitz(g[:2],g[1:3])
        output["ar2_yule_walker_system"].append(
            {"ticker":ticker,"phi1":float(phi[0]),"phi2":float(phi[1]),
             "innovation_variance":float(g[0]-phi @ g[1:3])})
        m,v,likelihood = prices[0],.01,0.
        for obs in prices[1:]:
            forecast = v+.0001
            scale = forecast+.001
            innovation = obs-m
            gain = forecast/scale
            likelihood += stats.norm.logpdf(innovation,scale=np.sqrt(scale))
            m += gain*innovation
            v = forecast-gain*forecast
        output["scalar_kalman_conditioning"].append(
            {"ticker":ticker,"filtered_last":float(m),"variance_last":float(v),
             "innovation_log_likelihood":float(likelihood)})
        size = prices.size
        delta = sparse.diags([1,-2,1],[0,1,2],shape=(size-2,size),format="csc",dtype=float)
        trend = spsolve(sparse.eye(size,format="csc")+1600*(delta.T @ delta),prices)
        output["hodrick_prescott_penalized_trend"].append(
            {"ticker":ticker,"trend_last":float(trend[-1]),"cycle_std_population":float((prices-trend).std())})
        square = centered**2
        windows = np.lib.stride_tricks.sliding_window_view(square,6)
        x = np.column_stack([np.ones(len(windows)),windows[:,:5]])
        y = windows[:,-1]
        residual = np.linalg.lstsq(x,y,rcond=None)[1][0]
        output["engle_arch_auxiliary_regression"].append(
            {"ticker":ticker,"arch_lm":float(len(y)-residual/y.var())})
        losses = -returns[returns<0]
        k = int(np.sqrt(len(losses)))
        ordered = -np.partition(-losses,k)
        output["hill_extreme_loss_tail_index"].append(
            {"ticker":ticker,"tail_points":k,"loss_threshold":float(ordered[k]),
             "power_law_exponent":float(1/(np.log(ordered[:k]).mean()-np.log(ordered[k])))})
        ranks = stats.rankdata(returns.round(12))
        contrast = np.cumsum(2*ranks-n-1)[:-1]
        split = int(np.argmax(np.abs(contrast)))
        output["pettitt_rank_changepoint"].append(
            {"ticker":ticker,"split_index":split+1,"pettitt_u":float(contrast[split])})
        haar = np.r_[np.full(8,.25),np.full(8,-.25)]
        coefficients = signal.correlate(returns,haar,mode="valid",method="direct")[::16]
        loc = int(np.argmax(np.abs(coefficients)))
        output["localized_haar_detail_energy"].append(
            {"ticker":ticker,"block_start":16*loc,"haar_coefficient":float(coefficients[loc]),
             "haar_energy":float(coefficients@coefficients)})
        scales = [.01,.035]
        marker = np.log([[.98,.02],[.08,.92]])
        densities = stats.norm.logpdf(returns[:,None],scale=scales)
        lprobs = np.log([.5,.5])
        log_evidence = 0.
        for measure in densities:
            unnormalized = measure+special.logsumexp(lprobs[:,None]+marker,axis=0)
            denom = special.logsumexp(unnormalized)
            log_evidence += denom
            lprobs = unnormalized-denom
        output["two_regime_gaussian_forward_filter"].append(
            {"ticker":ticker,"last_high_regime_probability":float(np.exp(lprobs[-1])),
             "log_likelihood":float(log_evidence)})
        drift = np.convolve(returns,np.ones(30)/30,mode="valid")[:-1]
        differentials = 2*returns[30:]*drift-drift**2
        u = differentials-differentials.mean()
        autocorrelation = np.correlate(u,u,mode="full")[len(u)-1:len(u)+5]
        standard_error = np.sqrt(np.r_[1,2*(1-np.arange(1,6)/6)] @ autocorrelation)/len(u)
        output["rolling_forecast_loss_hac"].append(
            {"ticker":ticker,"loss_difference":float(differentials.mean()),
             "hac_z":float(differentials.mean()/standard_error)})
    dates = sorted(set(groups["AAPL"]) & set(groups["MSFT"]))
    a,b = np.log([[groups[name][date] for date in dates] for name in ("AAPL","MSFT")])
    _, coherence = signal.coherence(np.diff(a),np.diff(b),window="hann",
                                    nperseg=64,noverlap=0)
    output["welch_cross_spectral_coherence"] = [
        {"frequency_bin":k,"magnitude_squared_coherence":float(coherence[k])} for k in (4,8,16)]
    fit = stats.linregress(b,a)
    residual = a-fit.intercept-fit.slope*b
    level = residual[:-1,None]
    coefficient, sse = np.linalg.lstsq(level,np.diff(residual),rcond=None)[:2]
    output["residual_cointegration_unit_root"] = [
        {"first_stage_slope":float(fit.slope),"residual_unit_root_t":float(
            coefficient[0]*np.sqrt((len(residual)-2)*np.sum(level**2)/sse[0]))}]
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    families = (("stocks","stocks.csv",RECIPES,oracle,
                 "Unless the task specifies a joint series, process each ticker separately in "
                 "increasing date order and return rows ordered by ticker. Daily returns are "
                 "differences of consecutive natural log adjusted closing prices."),)
    build_batches(args.archive,output,families,"temporal_models_reference.py","temporal_models.csv")


if __name__ == "__main__":
    main()
