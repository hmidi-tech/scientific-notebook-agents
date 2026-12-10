"""Verify geographic network and population analyses using independent numerical oracles."""

import argparse
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, maximum_flow, shortest_path
from scipy.spatial import ConvexHull
from scipy.spatial.distance import jensenshannon
from scipy.special import rel_entr

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT

ROUTES = {
    "directed_strong_components": (20483, 3, "For each carrier build its directed airport graph. "
                                   "Count strongly connected components, including singletons, "
                                   "and find the largest component size. Return carrier, components, "
                                   "and largest in carrier order."),
    "directed_edge_disjoint_paths": (20483, 3, "Merge carriers and keep distinct directed edges. "
                                    "For ATL to DFW, JFK to LAX, and ORD to SEA, find the maximum "
                                    "number of directed paths that share no directed edge. Vertices "
                                    "may be shared. Return source, target, edge_disjoint_paths "
                                    "in the order listed."),
    "cyclic_and_feedforward_triads": (20488, 3, "For each carrier count distinct directed "
                                     "three-vertex cycles, up to cyclic shifts but not reversal. "
                                     "Also count ordered distinct triples (a,b,c) with a->b, "
                                     "b->c and a->c. Ignore any other edges among those vertices. "
                                     "Return carrier, oriented_cycles, ordered_feed_forward."),
    "hits_hub_authority_scores": (20483, 3, "Merge carriers to form one directed adjacency matrix "
                                  "A (row origin, column destination). Compute the leading "
                                  "nonnegative left and right singular vectors, each normalized to "
                                  "Euclidean length one. Return airport, hub (left entry), and "
                                  "authority (right entry) for every incident airport in code order."),
    "airport_planar_hull_extent": (20492, 3, "Use all unique airport positions with latitude "
                                   "24 to 50 degrees and longitude -125 to -66 degrees, "
                                   "inclusive. In the longitude-latitude coordinate plane, find "
                                   "their convex hull, ignoring collinear interior edge points. "
                                   "Return one row with hull_vertices and area_square_degrees "
                                   "(planar, not a geodesic area)."),
    "circular_departure_bearings": (20492, 3, "For each origin JFK, LAX and ORD, retain one "
                                    "edge to each distinct direct destination except coincident "
                                    "locations. Compute each initial great-circle bearing, then "
                                    "find its circular mean and the length of the mean unit "
                                    "bearing vector. Return airport, mean_bearing_deg in "
                                    "[0,360), and resultant_length in airport order."),
    "jensen_shannon_departure_profiles": (20488, 3, "For each carrier normalize outgoing route "
                                         "counts by total route count to form a probability "
                                         "distribution across origin airports. Missing origins "
                                         "have probability zero. For each distinct unordered "
                                         "carrier pair compute Jensen-Shannon divergence in "
                                         "bits, not its square root. Return carrier_a, carrier_b, "
                                         "divergence_bits, sorted by carrier pair."),
    "pareto_departure_degree_fit": (20488, 3, "For each carrier keep origin airports with at "
                                    "least two distinct outgoing edges. Model those outdegrees "
                                    "as continuous Pareto draws with fixed location zero and "
                                    "fixed scale two. Fit the shape by maximum likelihood. "
                                    "Return carrier, fitted_origins, and shape."),
    "eulerian_route_trail_feasibility": (20483, 3, "For each carrier test whether one directed "
                                        "trail can traverse every distinct directed edge "
                                        "exactly once. The start may equal the end. Return carrier, "
                                        "imbalanced (number of unequal in/out-degree airports), "
                                        "and eulerian_trail (Boolean)."),
    "maximum_coverage_two_hubs": (20488, 3, "For each carrier choose exactly two distinct existing "
                                  "origin airports so that the union of their sets of direct "
                                  "destinations is as large as possible. Sort each pair by code "
                                  "and break exact ties by lexicographic pair order. Return "
                                  "carrier, first, second, covered_destinations."),
    "discrete_geographic_facility_median": (20492, 3, "For each carrier keep routes with both "
                                            "endpoints in the inclusive latitude interval [24,50] "
                                            "and longitude interval [-125,-66]. Among their distinct "
                                            "origins, locate a facility that minimizes the sum of "
                                            "great-circle distances to all distinct destinations. "
                                            "Use a sphere of radius 6371 km. Break ties after "
                                            "rounding total distance to 7 decimal places by airport "
                                            "code. Return carrier, airport, total_distance_km "
                                            "(unrounded distance)."),
    "brandes_directed_transfer_betweenness": (20483, 3, "Use the AS carrier network only. For every "
                                              "ordered reachable pair of distinct endpoints, "
                                              "give each intermediate airport a contribution "
                                              "equal to the fraction of minimum-hop directed paths "
                                              "through it. Sum these contributions without "
                                              "normalization and report airport and betweenness "
                                              "in airport order."),
}

COUNTIES = {
    "wilson_pooled_binomial_interval": (20474, 3, "For each state or territory use summed unemployed "
                                        "and civilian labor force as successes and trials in a "
                                        "hypothetical binomial model. Compute the two-sided Wilson "
                                        "score interval using z=1.96. Return state, lower_percent, "
                                        "and upper_percent. Interpret this as a model calculation, "
                                        "not a sampling interval from the BLS."),
    "mantel_haenszel_labor_odds": (24599, 16, "Use each state or territory with at least two "
                                   "counties as a stratum. Order counties by labor force then FIPS. "
                                   "The first floor(count/2) are small and the others large. "
                                   "From unemployed and non-unemployed labor force counts compute "
                                   "the Mantel-Haenszel common odds ratio for large versus small "
                                   "counties. Return pooled_odds_ratio and strata."),
    "theil_between_within_decomposition": (20474, 3, "Using unemployment per labor-force member "
                                            "as a rate, compute the labor-force-weighted Theil T "
                                            "across counties. Decompose it into between-state "
                                            "and within-state components using the state groups "
                                            "as listed, including territories. Use natural logs "
                                            "and zero contribution for zero unemployment. Return "
                                            "total_theil, between_states, within_states."),
    "beta_binomial_county_shrinkage": (20474, 3, "Within each state or territory use a beta prior "
                                       "whose mean is the pooled unemployment rate and whose "
                                       "shape parameters sum to 1000. Treat the county counts as "
                                       "binomial trials and successes. Find the county with the "
                                       "largest posterior mean. Break ties after rounding the "
                                       "posterior mean to 12 decimals using the smallest FIPS. "
                                       "Return state, county (FIPS), and posterior_rate "
                                       "(unrounded fraction)."),
    "hamilton_labor_apportionment": (24599, 16, "Allocate 1000 hypothetical survey slots across "
                                     "the states and territories by the Hamilton largest-remainder "
                                     "method using pooled civilian labor force as weights. Break "
                                     "equal fractional remainders by state code. Return state "
                                     "and allocated."),
    "binomial_homogeneity_deviance": (20474, 3, "For each state or territory compare a model with "
                                      "one common county unemployment probability to the saturated "
                                      "binomial model with each county's empirical probability. "
                                      "Use the pooled maximum-likelihood estimate in the common "
                                      "model. Return state, deviance (twice maximized log-likelihood "
                                      "difference), and df (number of counties minus one)."),
}

GAP = {
    "symmetric_life_expectancy_decomposition": (20448, 2, "For each region retain countries with "
                                                "population and life expectancy in both 1964 and "
                                                "2013. Decompose the change in regional "
                                                "population-weighted life expectancy using the "
                                                "symmetric two-period Kitagawa decomposition. "
                                                "Multiply country life-expectancy changes by "
                                                "mean endpoint population shares for the level "
                                                "effect. Multiply share changes by mean endpoint "
                                                "life expectancies for the composition effect. "
                                                "Return region, level_effect, composition_effect."),
    "population_weighted_lorenz_gini": (20448, 2, "For each region compute the 2013 Gini coefficient "
                                        "of countries' life expectancies with population as "
                                        "frequency weights. Only use observations with both "
                                        "variables recorded. Return region and gini."),
    "two_way_panel_fixed_effects": (20448, 0, "Retain countries with both fertility and life "
                                    "expectancy in every calendar year covered by the data. "
                                    "Fit least squares for life expectancy on fertility with "
                                    "a separate fixed effect for every country and every year. "
                                    "Return one row with countries, years, and "
                                    "fertility_coefficient."),
}


def native(rows):
    """Convert Pandas and NumPy values into plain JSON numbers and Booleans."""
    return [{key: value.item() if isinstance(value, np.generic) else value
             for key, value in row.items()} for row in rows]


def matrix(frame, nodes):
    index = {code: offset for offset, code in enumerate(nodes)}
    result = np.zeros((len(nodes), len(nodes)), dtype=np.int64)
    for a, b in frame[["origin", "destination"]].drop_duplicates().itertuples(index=False, name=None):
        if a != b:
            result[index[a], index[b]] = 1
    return result


def route_oracle(rows):
    frame = pd.DataFrame(rows)
    points = pd.concat(
        [frame[[f"{s}_{k}" for k in ["lat", "lon"]]].set_axis(["lat", "lon"], axis=1)
         .assign(airport=frame[s]) for s in ("origin", "destination")], ignore_index=True
    ).drop_duplicates().set_index("airport").sort_index().astype(float)
    nodes = points.index.tolist()
    graph = matrix(frame, nodes)
    cut = []
    for start, end in (("ATL", "DFW"), ("JFK", "LAX"), ("ORD", "SEA")):
        value = maximum_flow(csr_matrix(graph), nodes.index(start), nodes.index(end)).flow_value
        cut.append({"source": start, "target": end, "edge_disjoint_paths": value})
    hub, _, authority = np.linalg.svd(graph, full_matrices=False)
    scores = [{"airport": k, "hub": abs(a), "authority": abs(b)}
              for k, a, b in zip(nodes, hub[:, 0], authority[0], strict=True)]
    subregion = points[points.lat.between(24, 50) & points.lon.between(-125, -66)]
    hull = ConvexHull(subregion[["lon", "lat"]])
    radians = np.radians(points[["lat", "lon"]].to_numpy())
    lat, lon = radians.T
    bearings = []
    for k in ("JFK", "LAX", "ORD"):
        i = nodes.index(k)
        keep = (graph[i] == 1) & np.any(radians != radians[i], axis=1)
        azimuth = np.arctan2(np.sin(lon[keep]-lon[i]),
                             np.cos(lat[i])*np.tan(lat[keep])
                             - np.sin(lat[i])*np.cos(lon[keep]-lon[i]))
        bearings.append({"airport": k, "mean_bearing_deg":
                         np.degrees(stats.circmean(azimuth, high=2*np.pi)),
                         "resultant_length": np.exp(-stats.circstd(azimuth, high=2*np.pi)**2/2)})
    in_region = (points.index.isin(subregion.index))
    haversine = np.sin((lat[:, None]-lat)/2)**2 + (
        np.cos(lat[:, None])*np.cos(lat)*np.sin((lon[:, None]-lon)/2)**2
    )
    distance = 12742 * np.arcsin(np.sqrt(np.clip(haversine, 0, 1)))
    strong, triads, pmedian, coverage, tail, euler = [], [], [], [], [], []
    distribution = {}
    for carrier, group in frame.groupby("carrier"):
        active = sorted(set(group.origin) | set(group.destination))
        a = matrix(group, active)
        integer = csr_matrix(a)
        components, labels = connected_components(integer, directed=True, connection="strong")
        strong.append({"carrier": carrier, "components": components,
                       "largest": np.bincount(labels).max()})
        a2 = a @ a
        triads.append({"carrier": carrier, "oriented_cycles": np.sum(a2.T*a)//3,
                       "ordered_feed_forward": np.sum(a2*a)})
        out_degree = a.sum(axis=1)
        supported = out_degree >= 2
        shape = stats.pareto.fit(out_degree[supported], floc=0, fscale=2)[0]
        tail.append({"carrier": carrier, "fitted_origins": supported.sum(), "shape": shape})
        imbalance = out_degree - a.sum(axis=0)
        weak = connected_components(integer, directed=True, connection="weak")[0]
        magnitude = np.linalg.norm(imbalance, ord=1)
        euler.append({"carrier": carrier, "imbalanced": np.count_nonzero(imbalance),
                      "eulerian_trail": weak == 1 and magnitude in (0, 2)})
        intersect = a @ a.T
        sizes = out_degree[:, None] + out_degree - intersect
        valid_pair = np.triu(np.outer(out_degree > 0, out_degree > 0), k=1)
        sizes[~valid_pair] = -1
        i, j = np.unravel_index(np.argmax(sizes), sizes.shape)
        coverage.append({"carrier": carrier, "first": active[i], "second": active[j],
                         "covered_destinations": sizes[i, j]})
        g = matrix(group, nodes)
        distribution[carrier] = g.sum(axis=1)
        region = g * np.outer(in_region, in_region)
        candidates = region.any(axis=1)
        costs = distance[:, region.any(axis=0)].sum(axis=1)
        best = np.argmin(np.where(candidates, costs.round(7), np.inf))
        pmedian.append({"carrier": carrier, "airport": nodes[best],
                        "total_distance_km": costs[best]})
    divergence = [{"carrier_a": a, "carrier_b": b,
                   "divergence_bits": jensenshannon(distribution[a], distribution[b], base=2)**2}
                  for a, b in combinations(sorted(distribution), 2)]
    as_frame = frame[frame.carrier == "AS"]
    alaska = sorted(set(as_frame.origin) | set(as_frame.destination))
    a = matrix(as_frame, alaska)
    hops = shortest_path(csr_matrix(a), directed=True, unweighted=True)
    counts = np.eye(len(alaska))
    for source in range(len(alaska)):
        for depth in range(1, int(np.max(hops[source, np.isfinite(hops[source])])) + 1):
            last, next_ = hops[source] == depth-1, hops[source] == depth
            counts[source, next_] = counts[source, last] @ a[np.ix_(last, next_)]
    score = []
    for via, code in enumerate(alaska):
        eligible = np.isfinite(hops) & np.equal(hops, hops[:, via, None] + hops[via, None, :])
        eligible[via, :] = False
        eligible[:, via] = False
        through = counts[:, via, None]*counts[via, None, :]
        score.append({"airport": code, "betweenness": np.sum(through[eligible]/counts[eligible])})
    return {key: native(value) for key, value in zip(ROUTES, (
        strong, cut, triads, scores, [{"hull_vertices": len(hull.vertices),
                                      "area_square_degrees": hull.volume}],
        bearings, divergence, tail, euler, coverage, pmedian, score), strict=True)}


def county_oracle(rows):
    from fractions import Fraction
    from scipy.optimize import brentq

    data = pd.DataFrame(rows).rename(columns={"civilian_labor_force": "n", "unemployed": "k"})
    data[["n", "k"]] = data[["n", "k"]].astype(int)
    totals = data.groupby("state")[["n", "k"]].sum()
    pn = data.n.to_numpy()
    pk = data.k.to_numpy()
    weights = pn/pn.sum()
    case_shares = pk/pk.sum()
    location = rel_entr(case_shares, weights).sum()
    parent_location = rel_entr(totals.k/totals.k.sum(), totals.n/totals.n.sum()).sum()
    counts = [dict(total_theil=location, between_states=parent_location,
                   within_states=location-parent_location)]
    brackets, posterior, likelihoods = [], [], []
    odds_numerator, odds_denominator = [], []
    for state, g in data.groupby("state"):
        n, k = totals.loc[state, ["n", "k"]]
        p = k/n

        def boundary(rate):
            return (p-rate)**2 - 1.96**2*rate*(1-rate)/n

        brackets.append(dict(state=state, lower_percent=100*brentq(boundary, 0, p),
                             upper_percent=100*brentq(boundary, p, 1)))
        ordered = g.sort_values(["n", "fips"])
        medium = len(ordered)//2
        if medium:
            small, large = (value[["k", "n"]].sum() for value in
                            (ordered.iloc[:medium], ordered.iloc[medium:]))
            odds_numerator.append(large.k*(small.n-small.k)/n)
            odds_denominator.append((large.n-large.k)*small.k/n)
        values = stats.beta.mean(g.k+1000*p, g.n-g.k+1000*(1-p))
        best = np.lexsort((g.fips, -values.round(12)))[0]
        posterior.append(dict(state=state, county=g.iloc[best].fips, posterior_rate=values[best]))
        success = g.k.to_numpy()
        trials = g.n.to_numpy()
        null = stats.binom.logpmf(success, trials, p)
        fitted = stats.binom.logpmf(success, trials, success/trials)
        likelihoods.append(dict(state=state, deviance=2*np.sum(fitted-null), df=len(g)-1))
    odds = [dict(pooled_odds_ratio=np.sum(odds_numerator)/np.sum(odds_denominator),
                 strata=len(odds_numerator))]
    quotas = {state: Fraction(int(value)*1000, int(totals.n.sum()))
              for state, value in totals.n.items()}
    floor = {state: int(value) for state, value in quotas.items()}
    order = sorted(quotas, key=lambda state: (floor[state]-quotas[state], state))
    for state in order[:1000-sum(floor.values())]:
        floor[state] += 1
    apportion = [dict(state=state, allocated=value) for state, value in sorted(floor.items())]
    return {key: native(value) for key, value in zip(COUNTIES,
                (brackets, odds, counts, posterior, apportion, likelihoods), strict=True)}


def gap_oracle(rows):
    frame = pd.DataFrame(rows)
    columns = ["population", "life_expectancy", "fertility"]
    frame[columns] = frame[columns].apply(pd.to_numeric, errors="coerce")
    symmetric, inequality = [], []
    for region, group in frame.groupby("region"):
        endpoints = group[group.year.isin(["1964", "2013"])].pivot(
            index="country", columns="year", values=columns[:2]).dropna()
        weights = endpoints.population / endpoints.population.sum()
        levels = endpoints.life_expectancy
        # Average the two sequential counterfactual decompositions.
        effect = weights.mul(levels["2013"]-levels["1964"], axis=0).sum(axis=0).mean()
        observed_before = np.dot(weights["1964"], levels["1964"])
        observed_after = np.dot(weights["2013"], levels["2013"])
        symmetric.append(dict(region=region, level_effect=effect,
                              composition_effect=observed_after-observed_before-effect))
        mask = group.year == "2013"
        values = group.loc[mask, columns[:2]].dropna()
        n = values.population.to_numpy()
        distance = np.abs(np.subtract.outer(values.life_expectancy.to_numpy(),
                                             values.life_expectancy.to_numpy()))
        gini = n @ distance @ n / (2*n.sum() * (n @ values.life_expectancy))
        inequality.append(dict(region=region, gini=gini))
    years = frame.year.nunique()
    pair = frame.dropna(subset=columns[1:]).copy()
    balanced = pair.groupby("country").size()
    pair = pair[pair.country.isin(balanced[balanced == years].index)]
    design = np.column_stack((
        pair.fertility, pd.get_dummies(pair.country).to_numpy(),
        pd.get_dummies(pair.year, drop_first=True).to_numpy(),
    ))
    coefficient = np.linalg.lstsq(design, pair.life_expectancy, rcond=None)[0][0]
    model = [dict(countries=pair.country.nunique(), years=years,
                  fertility_coefficient=coefficient)]
    return {key: native(value) for key, value in zip(GAP, (symmetric, inequality, model), strict=True)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    families = (
        ("routes", "routes.csv", ROUTES, route_oracle,
         "Analyze the archived July 2026 reporting-carrier route snapshot. Rows list services "
         "rather than departure frequencies. Ignore self-loops and sort by carrier when returning "
         "carrier-level rows. "),
        ("counties", "county_unemployment.csv", COUNTIES, county_oracle,
         "Use state and FIPS as strings. Sort state-level rows by state code. "),
        ("gap", "gapminder.csv", GAP, gap_oracle,
         "Preserve region labels from the input and sort regional output by region. "),
    )
    build_batches(args.archive, output, families, "geographic_methods_reference.py", "geographic.csv")


if __name__ == "__main__":
    main()
