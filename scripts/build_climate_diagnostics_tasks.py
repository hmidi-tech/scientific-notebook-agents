"""Validate additional methods on reviewed regional and gridded temperatures."""

import argparse
import csv
import io
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

from scripts.build_network_tasks import build_family
from scripts.build_noaa_handoff import ARCHIVE_HASHES, DATA_SOURCES, RAW, check_batch
from scripts.build_zenodo_task_handoff import FACTORY, ROOT, check_bytes, encoded, pack, sha, stage_task, write_file


AIR = {
    "diurnal_first_harmonic_phase": (20524, 38, "Fit the first 24-hour harmonic with an intercept to the "
                                    "tile means at UTC hours 0, 6, 12, and 18. Return amplitude_c and "
                                    "fitted_peak_utc_h in [0,24)."),
    "north_south_change_cross_correlogram": (20524, 38, "Average the two north corners and the two south corners "
                                            "separately. First-difference each series. Calculate Pearson "
                                            "correlation of north change at i and south change at i+lag "
                                            "over all valid pairs for lags -4 through +4. Return lag_6h "
                                            "and correlation in increasing lag order."),
    "thermal_spatial_hysteresis_polygon": (20524, 38, "For each UTC day, trace in sample order a closed plane "
                                          "polygon with north-corner mean as x and south-corner mean as y. "
                                          "Use the signed shoelace area, positive for counterclockwise "
                                          "rotation. Return one row with signed_area_c2 (mean signed area "
                                          "across days) and absolute_area_c2 (mean absolute area)."),
    "bidirectional_freeze_thaw_crossings": (20524, 38, "In each corner's chronological record, count intervals "
                                           "that cross from nonnegative to negative (freeze) or negative to "
                                           "nonnegative (thaw). Return corner (0-based NW,NE,SW,SE), freeze, "
                                           "and thaw, including zero counts."),
    "grid_point_empirical_semivariance": (20524, 38, "Estimate each distinct corner pair's empirical "
                                          "semivariance by averaging squared instantaneous temperature "
                                          "differences and dividing by two. Return first, second, "
                                          "semivariance_c2 for 0-based unordered corner pairs, with NW, NE, "
                                          "SW, SE indexed in that order."),
    "nonoverlapping_allan_temperature_variance": (20517, 12, "For widths 1, 4 and 28 samples, form "
                                                   "nonoverlapping consecutive tile-mean block averages, "
                                                   "discarding a final incomplete block. Return width_6h "
                                                   "and allan_c2, half the mean squared change between "
                                                   "successive block averages, in increasing width order."),
    "two_way_spatiotemporal_variance_decomposition": (20517, 12, "Use balanced two-way additive sums-of-squares "
                                                       "decomposition with corner and timestamp effects. "
                                                       "Split variance into spatial means, temporal means, "
                                                       "and the remainder. Return component and fraction "
                                                       "of total sum of squares in this order: site, time, "
                                                       "interaction."),
    "diurnal_distribution_wasserstein": (20517, 12, "Calculate one-dimensional Wasserstein-1 distance (earth "
                                         "mover distance) between the empirical distributions of tile means "
                                         "at 00:00 UTC and 12:00 UTC. Return one row with earth_mover_c."),
    "temperature_probability_weighted_lmoments": (20517, 12, "Use unbiased sample L-moments of the chronological "
                                                   "tile means. Estimate probability-weighted moment b_r as "
                                                   "the mean of ordered values x_i times choose(i,r)/"
                                                   "choose(n-1,r) for zero-based ranks. Return l_scale_c=L2, "
                                                   "l_skew=L3/L2, and l_kurtosis=L4/L2 in one row."),
    "temperature_detrended_fluctuation": (20517, 12, "Demean tile means then cumulatively sum them. For window "
                                          "sizes 8, 32 and 128, break this profile into complete "
                                          "nonoverlapping windows and remove a separate least-squares "
                                          "line per window. Return window_6h and fluctuation_c, root "
                                          "mean square of all retained profile residuals, in window order."),
    "temperature_sign_transition_information": (20517, 12, "Encode strictly positive tile-mean changes as 1 "
                                            "and other changes as 0. Estimate plug-in mutual information "
                                            "in bits between successive signs, using the corresponding "
                                            "pair marginals. Treat changes of exactly zero on the integer "
                                            "corner-sum scale as nonpositive. Return one row with "
                                            "adjacent_sign_information_bits."),
    "granger_increment_predictability": (20517, 12, "First-difference the north-pair and south-pair averages. "
                                          "Compare OLS predicting each south increment from intercept and "
                                          "its own last two increments versus adding the two north lags. "
                                          "Use the same aligned sample of n rows. Return one row with "
                                          "granger_f_statistic=((restricted SSE-full SSE)/2)/(full SSE/(n-5))."),
    "temperature_ordinal_pattern_entropy": (20517, 12, "Count ordinal permutations in every overlapping "
                                             "three-value window of chronological tile means, ranking "
                                             "ties by earlier position. Return observed_patterns and "
                                             "normalized_permutation_entropy (Shannon entropy normalized "
                                             "by log of 3 factorial). Compare ties using integer corner sums."),
    "spatial_eof_rank_one_reconstruction": (20517, 12, "Demean each corner independently. Find the leading "
                                             "unit eigenvector of spatial covariance with positive "
                                             "sum of components. Orthogonally reconstruct each centered "
                                             "temperature row using that vector. Return corner (0-based "
                                             "NW,NE,SW,SE), loading and unexplained_fraction (global "
                                             "residual energy divided by centered energy, repeated)."),
    "empirical_spatial_tail_dependence": (20517, 12, "Use each corner's linearly interpolated sample 95th "
                                           "percentile at zero-based rank .95*(n-1). For each unordered "
                                           "corner pair, count strict joint exceedances and divide by "
                                           "strict exceedances of the first corner alone. Return "
                                           "conditioning_corner, other_corner, conditional_exceedance "
                                           "in lexicographic pair order, indexing NW,NE,SW,SE from zero."),
}
SST = {
    "taylor_thermal_fluctuation_scaling": (986, 0, "Use only readings at exact hours, retaining days "
                                           "with 24 readings. Fit an intercept and slope to log sample "
                                           "variance versus log mean temperature over complete days "
                                           "with strictly positive mean and variance. Return "
                                           "complete_positive_days and fluctuation_scaling_exponent."),
    "irregular_sampling_temperature_weight_bias": (986, 0, "Retain adjacent observations no more than "
                                                    "three hours apart. Estimate the time-weighted "
                                                    "mean assuming linear interpolation in each interval. "
                                                    "Group whole intervals by start month, and subtract "
                                                    "the equal-weight mean of interval starting values. "
                                                    "Return month and time_minus_unweighted_c."),
    "coastal_median_filter_residual_power": (986, 2, "Only retain triples of consecutive readings "
                                             "spaced by exactly 30 minutes. Compare the middle temperature "
                                             "with the triple's median. Group residuals by the middle date's "
                                             "month and return month and residual_rms_c."),
    "held_out_local_linear_interpolation": (986, 2, "Hold out observations at integer UTC hours divisible "
                                             "by four. For each such observation with adjacent readings "
                                             "at most an hour away on both sides, reconstruct temperature "
                                             "by time-linear interpolation between neighbors. Group by "
                                             "held-out month and return month, held_out and rmse_c."),
}


def air_oracle(data):
    import numpy as np
    from scipy import linalg, stats
    from scipy.spatial.distance import pdist

    x = np.array(data, dtype=np.int64)
    temperature = x/100
    y = x.sum(axis=1)/400
    harmonics = np.fft.rfft(y.reshape(-1,4).mean(axis=0))
    d1 = np.diff(temperature[:,:2].mean(axis=1))
    d2 = np.diff(temperature[:,2:].mean(axis=1))
    n = len(d2)
    lagged = [{"lag_6h": lag, "correlation":float(np.corrcoef(d1[max(0,-lag):n-max(lag,0)],
                                                        d2[max(0,lag):n-max(-lag,0)])[0,1])}
              for lag in range(-4,5)]
    loop = temperature.reshape(-1,4,4).reshape(-1,4,2,2).mean(axis=3)
    determinants = np.linalg.det(np.stack((loop,np.roll(loop,-1,axis=1)),axis=2))
    signed = determinants.sum(axis=1)/2
    crossing = np.diff((x>=0).astype(int),axis=0)
    orthogonal_projection = temperature.mean(axis=0)+temperature.mean(axis=1)[:,None]-temperature.mean()
    common = {
        "site": x.shape[0]*np.sum((temperature.mean(axis=0)-temperature.mean())**2),
        "time": 4*np.sum((temperature.mean(axis=1)-temperature.mean())**2),
        "interaction": np.sum((temperature-orthogonal_projection)**2),
    }
    lm = stats.lmoment(y,order=[2,3,4],standardize=True)
    dfa = []
    for width in (8,32,128):
        profile = np.cumsum(y-y.mean())[:(len(y)//width)*width].reshape(-1,width)
        design = np.column_stack((np.ones(width),np.arange(width)))
        error = profile-(design @ np.linalg.lstsq(design,profile.T,rcond=None)[0]).T
        dfa.append({"window_6h":width,"fluctuation_c":float(np.sqrt(np.mean(error**2)))})
    signs = (np.diff(x.sum(axis=1))>0).astype(int)
    table = np.bincount(2*signs[:-1]+signs[1:],minlength=4).reshape(2,2)
    frequency = table/table.sum()
    odds = frequency/np.outer(frequency.sum(axis=1),frequency.sum(axis=0))
    mi = (frequency*np.log2(odds)).sum()
    restricted = np.column_stack((np.ones(n-2),d2[1:-1],d2[:-2]))
    full = np.column_stack((restricted,d1[1:-1],d1[:-2]))
    _, ssr0, _, _ = linalg.lstsq(restricted,d2[2:])
    _, ssr1, _, _ = linalg.lstsq(full,d2[2:])
    triples = np.lib.stride_tricks.sliding_window_view(x.sum(axis=1),3)
    _, counts = np.unique(np.argsort(triples,axis=1,kind="stable"),axis=0,return_counts=True)
    _, sv, directions = np.linalg.svd(temperature-temperature.mean(axis=0),full_matrices=False)
    v = directions[0]*np.sign(directions[0].sum())
    masks = x > np.quantile(x,.95,axis=0)
    pairs = [(a,b) for a in range(4) for b in range(a+1,4)]
    semivariance = pdist(temperature.T,"sqeuclidean")/(2*len(x))
    allan = []
    for width in (1,4,28):
        blocks = y[:len(y)//width*width].reshape(-1,width).mean(axis=1)
        allan.append({"width_6h":width,"allan_c2":float(np.diff(blocks) @ np.diff(blocks)/(2*(len(blocks)-1)))})
    return {
        "diurnal_first_harmonic_phase": [{"amplitude_c":float(abs(harmonics[1])/2),
                                         "fitted_peak_utc_h":float(-np.angle(harmonics[1]) % (2*np.pi)*12/np.pi)}],
        "north_south_change_cross_correlogram": lagged,
        "thermal_spatial_hysteresis_polygon": [{"signed_area_c2":float(signed.mean()),
                                                "absolute_area_c2":float(np.abs(signed).mean())}],
        "bidirectional_freeze_thaw_crossings": [{"corner": i, "freeze":int((crossing[:,i]==-1).sum()),
                                                  "thaw": int((crossing[:,i]==1).sum())} for i in range(4)],
        "grid_point_empirical_semivariance": [{"first":i,"second":j,"semivariance_c2":float(z)}
                                               for (i,j),z in zip(pairs,semivariance,strict=True)],
        "nonoverlapping_allan_temperature_variance": allan,
        "two_way_spatiotemporal_variance_decomposition": [{"component":kind,"fraction":float(value/sum(common.values()))}
                                                          for kind,value in common.items()],
        "diurnal_distribution_wasserstein": [{"earth_mover_c":float(stats.wasserstein_distance(y[::4],y[2::4]))}],
        "temperature_probability_weighted_lmoments": [{"l_scale_c":float(lm[0]),"l_skew":float(lm[1]),
                                                        "l_kurtosis":float(lm[2])}],
        "temperature_detrended_fluctuation": dfa,
        "temperature_sign_transition_information": [{"adjacent_sign_information_bits":float(mi)}],
        "granger_increment_predictability": [{"granger_f_statistic":float((ssr0/ssr1-1)*(n-7)/2)}],
        "temperature_ordinal_pattern_entropy": [{"observed_patterns":len(counts),
                                                  "normalized_permutation_entropy":float(stats.entropy(counts)/np.log(6))}],
        "spatial_eof_rank_one_reconstruction": [{"corner":i,"loading":float(value),
                                                 "unexplained_fraction":float(np.sum(sv[1:]**2)/np.sum(sv**2))}
                                                 for i,value in enumerate(v)],
        "empirical_spatial_tail_dependence": [{"conditioning_corner":i,"other_corner":j,
                                                "conditional_exceedance":float((masks[:,i]&masks[:,j]).sum()/masks[:,i].sum())}
                                                for i,j in pairs],
    }


def sst_oracle(rows):
    import numpy as np
    import pandas as pd
    from scipy import stats

    series = pd.Series([float(r["temperature_c"]) for r in rows],
                       index=pd.DatetimeIndex([r["time"] for r in rows]))
    hourly = series[series.index.minute==0]
    daily = hourly.groupby(hourly.index.normalize()).agg(["count","mean","var"]).query(
        "count == 24 and mean > 0 and var > 0")
    fit = stats.linregress(np.log(daily["mean"]),np.log(daily["var"]))
    groups = series.index.strftime("%Y-%m")
    value = series.to_numpy()
    # Normalize using Timedelta rather than relying on pandas' internal unit.
    dur = (series.index[1:]-series.index[:-1]).total_seconds().to_numpy()
    result = {key:[] for key in SST}
    result["taylor_thermal_fluctuation_scaling"] = [{"complete_positive_days":len(daily),
                                                     "fluctuation_scaling_exponent":float(fit.slope)}]
    adjacent = (dur>0)&(dur<=10800)
    middle_group = groups[1:-1]
    residual = value[1:-1]-np.median(np.stack((value[:-2],value[1:-1],value[2:])),axis=0)
    valid_filter = (dur[:-1]==1800)&(dur[1:]==1800)
    sampled = (series.index.hour[1:-1]%4==0)&(series.index.minute[1:-1]==0)
    valid_points = sampled & (dur[:-1]<=3600)&(dur[1:]<=3600) & (dur[:-1]>0)&(dur[1:]>0)
    estimates = (value[:-2]*dur[1:]+value[2:]*dur[:-1])/(dur[1:]+dur[:-1])
    for month in sorted(set(groups)):
        pair = adjacent & (groups[:-1]==month)
        middle = valid_filter & (middle_group==month)
        held = valid_points & (middle_group==month)
        if pair.any():
            weighted = np.average((value[:-1][pair]+value[1:][pair])/2, weights=dur[pair])
            result["irregular_sampling_temperature_weight_bias"].append(
                {"month":month,"time_minus_unweighted_c":float(weighted-np.mean(value[:-1][pair]))})
        if middle.any():
            result["coastal_median_filter_residual_power"].append(
                {"month":month,"residual_rms_c":float(np.linalg.norm(residual[middle])/np.sqrt(middle.sum()))})
        if held.any():
            result["held_out_local_linear_interpolation"].append(
                {"month":month,"held_out":int(held.sum()),
                 "rmse_c":float(np.sqrt(np.mean((estimates[held]-value[1:-1][held])**2)))})
    return result


def make_air_tasks(archive, sources, reference, evaluator):
    tile_path = RAW / "air-tiles.zip"
    if sha(tile_path.read_bytes()) != ARCHIVE_HASHES["air"]:
        raise ValueError("Air tile archive hash mismatch")
    with ZipFile(tile_path) as tiles:
        index = json.loads(tiles.read("tiles.json"))
        tile = next(row for row in index["tiles"] if row["latitudes"] == [40.0,37.5]
                    and row["longitudes"] == [280.0,282.5])
        csv_text = tiles.read(tile["key"]+".csv").decode()
    matrix = [tuple(int(r[k]) for k in ("nw","ne","sw","se"))
              for r in csv.DictReader(io.StringIO(csv_text))]
    expected = air_oracle(matrix)
    data_path = "benchmark/datasets/climate.csv"
    for method,(source_id,cell,instruction) in AIR.items():
        row = sources[source_id]
        key = f"task_zenodo_{source_id}_{method}"
        notebook = json.loads(check_bytes(archive,row["path"],row["sha256"]))
        source_cell = next(c["source"] for c in notebook["cells"] if c["id"]==f"archived-{cell}")
        prefix = f"code-licenses/{row['source_repository']}/{row['source_revision']}/"
        notices = {Path(n).name: archive.read(n).decode() for n in archive.namelist() if n.startswith(prefix)}
        if not notices or "air_temperature.nc" not in source_cell:
            raise ValueError("NOAA source anchor or code license missing")
        citation = {**DATA_SOURCES["air"], "source_notebook_id":source_id, "grid_tile":tile,
                    "sample_rows":len(matrix), "coverage":index["source_period"],
                    "projection_sha256":sha(csv_text.encode()), "tiles_archive_sha256":ARCHIVE_HASHES["air"]}
        yield {
            "id": key, "data_path": data_path, "oracle": expected[method],
            "instruction": instruction + "\n\nRead climate.csv. The time column is UTC and the "
            "four corners store integer hundredths of degrees Celsius. Tile means use equal "
            "weights. Write the requested rows to pred_results/result.json.\n",
            "preview":"CSV columns: time,nw,ne,sw,se. 2013–2014, samples every six hours.\n",
            "files":{data_path:csv_text,"gold_program.py":reference,"eval_script.py":evaluator,
                     "computation.json":encoded({"method":method,"scale":index["units_per_celsius"]}).decode(),
                     "gold_results/result.json":encoded(expected[method]).decode()},
            "provenance":{"source_notebook_id":source_id,"source_path":row["source_path"],
                          "source_url":f"https://github.com/{row['source_repository']}/blob/{row['source_revision']}/{row['source_path']}",
                          "notebook_sha256":row["sha256"], "source_cell_sha256":{str(cell):sha(source_cell.encode())},
                          "source_code_notices":notices, "analysis_origin":"NEW_ANALYSIS_OF_PUBLISHED_DATA",
                          "input":citation, "task_fingerprint":sha(encoded([method,citation["projection_sha256"]]))},
        }


def load_candidates(archive_path):
    reference = (FACTORY/"climate_diagnostics_reference.py").read_text()
    evaluator = (FACTORY/"evaluator.py").read_text()
    with ZipFile(archive_path) as archive:
        sources = {r["notebook_id"]:r for r in json.loads(archive.read("manifest.json"))["notebooks"]}
        catalog = json.loads(archive.read("inputs/index.json"))
        bounded = list(make_air_tasks(archive,sources,reference,evaluator))
        bounded.extend(build_family(archive,catalog,sources,"sst","sst.csv",SST,sst_oracle,
                                    reference,evaluator,input_name="climate.csv",
                                    context="Use UTC and sort rows by month. "))
    return bounded


def main():
    from concurrent.futures import ThreadPoolExecutor

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    tasks = load_candidates(args.archive)
    groups = [tasks[i:i+4] for i in range(0,len(tasks),4)]
    worker = (FACTORY/"verification_worker.py").read_text()
    with tempfile.TemporaryDirectory(dir=output.parent) as temp, ThreadPoolExecutor(max_workers=3) as pool:
        work = Path(temp)
        accepted, unresolved = [], []
        # Projected data are UTF-8 CSV and the shared batch checker accepts text.
        for group in groups:
            for task in group:
                for name,data in task["files"].items():
                    if isinstance(data,bytes):
                        task["files"][name] = data.decode()
        for group, checks in zip(groups,pool.map(lambda run: check_batch(run,worker),groups),strict=True):
            for task in group:
                receipt = checks[task["id"]]
                print(task["id"],receipt["status"],flush=True)
                if receipt["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                    accepted.append(stage_task(task,work,receipt))
                else:
                    unresolved.append({"task_id":task["id"],**receipt})
        stage = work/"delivery"
        stage.mkdir()
        pack(work/"curator",stage/"curator-tasks.zip",accepted)
        write_file(stage,"verification-report.json",encoded(
            {"tasks":accepted,"unresolved":unresolved,"verified_tasks":len(accepted)}))
        stage.rename(output)


if __name__ == "__main__":
    main()
