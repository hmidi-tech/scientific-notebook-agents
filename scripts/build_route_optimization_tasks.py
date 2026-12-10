"""Verify route optimization tasks with independent graph and optimization oracles."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import pinvh
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order, dijkstra

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT

RECIPES = {
    "lexicographic_carrier_switch_route": (20442, 3, "For each ordered pair ADK–GNV, BLI–EYW, "
                                          "and SCC–MIA, find a directed route that first minimizes "
                                          "the number of carrier changes and then minimizes the "
                                          "number of legs. Initial boarding is free and rerouting "
                                          "may only follow input edges. Return source, target, "
                                          "carrier_changes, legs (null for both numbers "
                                          "if unreachable), in the pair order listed."),
    "absorbing_route_walk_first_passage": (20442, 3, "Use AS routes. At each airport other than "
                                           "ANC, choose uniformly among distinct outgoing "
                                           "destinations. Stop on first arrival at ANC. Compute "
                                           "expected legs from origins ADK, FAI, JNU, and SEA. "
                                           "Return origin and expected_legs in that order."),
    "airport_network_effective_resistance": (20453, 3, "Use AS routes merged into an undirected "
                                             "graph with one 1-ohm resistor per airport pair "
                                             "(two opposing input edges still give one resistor). "
                                             "Calculate the effective resistance to ANC for "
                                             "ADK, LAX, PDX, and SFO. Return airport and "
                                             "effective_resistance in that order."),
    "maximum_weight_carrier_airport_assignment": (20449, 3, "Assign each listed carrier to a "
                                                  "different airport from ATL, BOS, CLT, DEN, "
                                                  "DFW, DTW, JFK, LAS, LAX, ORD, PHX, SEA. "
                                                  "The assignment weight is the number of distinct "
                                                  "routes of that carrier originating at that airport, "
                                                  "including zero. Maximize total weight. Break ties "
                                                  "by lexicographically smallest assigned-airport "
                                                  "tuple in carrier order. Return carrier, airport, "
                                                  "and listed_departures in carrier order."),
    "independent_route_reliability_union": (20492, 3, "Deduplicate routes across carriers. Each "
                                            "distinct directed edge is independently available "
                                            "with probability 0.7. For ordered pairs ASE–HNL, "
                                            "DFW–MIA and SEA–DCA, compute the probability "
                                            "that at least one route of at most two legs is "
                                            "available. Return source, target, and "
                                            "reachable_probability in that order."),
    "minimum_bottleneck_geographic_route": (20492, 3, "Ignore carrier and deduplicate directed "
                                            "edges. For ADK–GNV, BLI–EYW and SCC–MIA, find "
                                            "a route minimizing its longest individual leg. "
                                            "Measure each edge by great-circle distance with "
                                            "radius 6371 km. Return source, target, and "
                                            "longest_leg_km in the pair order listed (null "
                                            "if no route exists)."),
}


def oracles(rows):
    frame = pd.DataFrame(rows).query("origin != destination")
    carriers = sorted(frame.carrier.unique())
    node_keys = sorted(set(frame.origin) | set(frame.destination))
    node_index = {key: idx for idx, key in enumerate(node_keys)}
    carrier_index = {key: idx for idx, key in enumerate(carriers)}
    node_rows, node_cols, arcs = [], [], []
    positions = {}
    for r in frame.itertuples():
        orig, dest, c = node_index[r.origin], node_index[r.destination], carrier_index[r.carrier]
        arcs.append((orig, dest, c))
        node_rows.append(orig)
        node_cols.append(dest)
        positions[orig] = (float(r.origin_lat), float(r.origin_lon))
        positions[dest] = (float(r.destination_lat), float(r.destination_lon))
    source_pairs = [("ADK", "GNV"), ("BLI", "EYW"), ("SCC", "MIA")]
    airport_count, carrier_count = len(node_keys), len(carriers)
    layers = airport_count*carrier_count
    rr, cc, weights = [], [], []
    switch_penalty = layers + 1
    for orig, dest, c in arcs:
        rr.append(orig*carrier_count+c)
        cc.append(dest*carrier_count+c)
        weights.append(1)
    for orig in range(airport_count):
        for i in range(carrier_count):
            for j in range(carrier_count):
                if i != j:
                    rr.append(orig*carrier_count+i)
                    cc.append(orig*carrier_count+j)
                    weights.append(switch_penalty)
    multiplex = csr_matrix((np.asarray(weights, dtype=float), (rr, cc)), shape=(layers, layers))
    switches = []
    for a, b in source_pairs:
        start = node_index[a]*carrier_count + np.arange(carrier_count)
        end = node_index[b]*carrier_count + np.arange(carrier_count)
        paths = dijkstra(multiplex, indices=start, directed=True)[:, end]
        optimum = np.min(paths)
        changes, legs = divmod(int(optimum), switch_penalty) if np.isfinite(optimum) else (None, None)
        switches.append(dict(source=a, target=b, carrier_changes=changes, legs=legs))

    as_rows = frame[frame.carrier == "AS"]
    keys = sorted(set(as_rows.origin) | set(as_rows.destination))
    as_adj = pd.crosstab(as_rows.origin, as_rows.destination).reindex(
        index=keys, columns=keys, fill_value=0
    ).to_numpy() > 0
    anc = keys.index("ANC")
    others = np.delete(np.arange(len(keys)), anc)
    transition = as_adj / as_adj.sum(axis=1)[:, None]
    fundamental = np.linalg.inv(np.eye(len(others))-transition[np.ix_(others, others)])
    expected = np.sum(fundamental, axis=1)
    hitting = [dict(origin=k, expected_legs=float(expected[np.where(others == keys.index(k))[0][0]]))
               for k in ("ADK", "FAI", "JNU", "SEA")]
    symmetric = (as_adj | as_adj.T).astype(float)
    laplacian = np.diag(symmetric.sum(axis=1)) - symmetric
    pseudoinverse = pinvh(laplacian)
    resistance = []
    for k in ("ADK", "LAX", "PDX", "SFO"):
        i = keys.index(k)
        energy = pseudoinverse[i, i] + pseudoinverse[anc, anc] - 2*pseudoinverse[i, anc]
        resistance.append(dict(airport=k, effective_resistance=float(energy)))

    hubs = ["ATL", "BOS", "CLT", "DEN", "DFW", "DTW", "JFK", "LAS", "LAX", "ORD", "PHX", "SEA"]
    counts = pd.crosstab(frame.carrier, frame.origin).loc[carriers, hubs].to_numpy()

    def best(matrix):
        i, j = linear_sum_assignment(matrix, maximize=True)
        return matrix[i, j].sum()

    available = list(range(len(hubs)))
    assignment = []
    for i, carrier in enumerate(carriers):
        optimum = best(counts[i:, available])
        for j in available:
            reduced = [c for c in available if c != j]
            if counts[i, j] + best(counts[i+1:, reduced]) == optimum:
                assignment.append(dict(carrier=carrier, airport=hubs[j], listed_departures=int(counts[i, j])))
                available = reduced
                break

    binary = np.zeros((airport_count, airport_count), dtype=int)
    binary[node_rows, node_cols] = 1
    two_steps = binary @ binary
    probabilities = []
    for a, b in (("ASE", "HNL"), ("DFW", "MIA"), ("SEA", "DCA")):
        orig, dest = node_index[a], node_index[b]
        failed = 0.3**binary[orig, dest] * 0.51**two_steps[orig, dest]
        probabilities.append(dict(source=a, target=b, reachable_probability=float(1-failed)))

    latitude, longitude = np.radians([positions[i] for i in range(airport_count)]).T
    half = np.sin((latitude[:, None]-latitude)/2)**2 + np.cos(latitude[:, None]) * np.cos(latitude) * (
        np.sin((longitude[:, None]-longitude)/2)**2
    )
    lengths = 12742 * np.arcsin(np.sqrt(np.clip(half, 0, 1)))
    candidates = np.unique(lengths[binary != 0])
    bottleneck = []
    for a, b in source_pairs:
        orig, dest = node_index[a], node_index[b]
        lo, hi = 0, len(candidates)
        while lo < hi:
            mid = (lo+hi)//2
            accepted = binary & (lengths <= candidates[mid])
            visited = breadth_first_order(csr_matrix(accepted), orig, return_predecessors=False)
            if dest in visited:
                hi = mid
            else:
                lo = mid+1
        distance = float(candidates[lo]) if lo < len(candidates) else None
        bottleneck.append(dict(source=a, target=b, longest_leg_km=distance))
    return dict(zip(RECIPES, (switches, hitting, resistance, assignment, probabilities, bottleneck), strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    families = (("routes", "routes.csv", RECIPES, oracles,
                 "Rows are distinct listed services in the archived reporting-carrier route "
                 "snapshot. Ignore self-loops. "),)
    build_batches(args.archive, output, families, "route_optimization_reference.py", "optimization.csv")


if __name__ == "__main__":
    main()
