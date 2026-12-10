"""Validate novel graph algorithms on an archived network dataset."""

import argparse
from collections import Counter
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT


RECIPES = {
    "weighted_pagerank": (20384, 1, "Compute weighted PageRank. Use a damping factor of 0.85, "
                          "uniform restart, uniform initial ranks, and exactly 100 synchronous "
                          "iterations. Divide outgoing weight by total incident weight. Return "
                          "character and pagerank in name order."),
    "degree_mixing_assortativity": (20384, 1, "Treat every undirected edge as two oppositely "
                                     "oriented observations, with equal weight. Compute Pearson "
                                     "correlation of the two endpoints' unweighted degrees. "
                                     "Return one row with degree_assortativity."),
    "greedy_independent_representative_set": (20337, 1, "While the unprocessed induced graph "
                                              "is nonempty, select its minimum-degree character, "
                                              "using name order on ties. Remove that character and "
                                              "its unprocessed neighbors. Return selection "
                                              "(zero-based step) and character in selected order."),
    "maximal_clique_size_distribution": (20465, 3, "Ignoring weights, count all inclusion-maximal "
                                          "cliques by size. A clique is maximal when no additional "
                                          "vertex can be added. Return size and cliques, ordered "
                                          "by increasing size."),
    "reciprocal_cost_closeness": (20465, 3, "Assign traversal cost one divided by encounter weight "
                                  "to each undirected edge. Compute for each character the number "
                                  "of other characters divided by the sum of weighted shortest "
                                  "path costs to them. Return character and weighted_closeness "
                                  "in name order."),
    "network_simple_four_cycles": (20384, 1, "Ignoring weights, count simple four-edge cycles "
                                    "on four distinct characters, counting each once under "
                                    "cyclic shifts and reversal. Chords are allowed. Return one "
                                    "row with simple_four_cycles."),
    "neighborhood_cut_conductance": (20337, 1, "Take Valjean and his immediate neighbors as a "
                                     "subset. Sum all encounter weights crossing between this "
                                     "subset and its complement. For each side, its volume is "
                                     "the total weighted degree in the original graph. Return "
                                     "one row with cut_weight and conductance, the cut weight "
                                     "divided by the smaller side volume."),
}


def oracle(rows):
    import numpy as np
    from scipy.sparse.csgraph import shortest_path

    names = sorted({row[key] for row in rows for key in ("source", "target")})
    indices = {name: i for i,name in enumerate(names)}
    size = len(names)
    weights = np.zeros((size,size), dtype=np.int64)
    for row in rows:
        i, j = indices[row["source"]], indices[row["target"]]
        weights[i,j] = weights[j,i] = int(row["weight"])
    adjacency = weights > 0
    strength = weights.sum(axis=1)
    transition = weights/strength[:,None]
    ranks = np.linalg.solve(np.eye(size)-.85*transition.T, np.full(size,.15/size))
    deg = adjacency.sum(axis=1)
    left,right = np.where(np.triu(adjacency))
    correlation = np.corrcoef(np.r_[deg[left],deg[right]], np.r_[deg[right],deg[left]])[0,1]

    retained = np.ones(size,dtype=bool)
    selected = []
    while retained.any():
        counts = adjacency[:,retained].sum(axis=1)
        counts[~retained] = size+1
        chosen = int(counts.argmin())
        selected.append({"selection": len(selected), "character": names[chosen]})
        retained[chosen] = False
        retained[adjacency[chosen]] = False

    neighbors = {i: set(np.flatnonzero(row)) for i, row in enumerate(adjacency)}
    clique_sizes = Counter()

    def pivot_search(clique, pending, excluded):
        if not pending and not excluded:
            clique_sizes[len(clique)] += 1
            return
        pivot = max(pending | excluded, key=lambda i: len(neighbors[i] & pending))
        for vertex in sorted(pending-neighbors[pivot]):
            pivot_search(clique | {vertex}, pending & neighbors[vertex], excluded & neighbors[vertex])
            pending.remove(vertex)
            excluded.add(vertex)

    pivot_search(set(), set(neighbors), set())
    costs = np.divide(1.0, weights, out=np.zeros_like(weights,dtype=float), where=adjacency)
    distance = shortest_path(costs,directed=False,method="FW")
    degrees = adjacency.astype(int)
    # Trace of A^4 counts all closed walks, so subtract walks visiting fewer than four vertices.
    walks = int(np.trace(np.linalg.matrix_power(degrees,4)))
    cycles = (walks - int(2*sum(deg*(deg-1)) + sum(deg)))//8
    subset = adjacency[indices["Valjean"]].copy()
    subset[indices["Valjean"]] = True
    cut = int(weights[np.ix_(subset,~subset)].sum())
    conductance = cut/min(int(strength[subset].sum()),int(strength[~subset].sum()))
    return {
        "weighted_pagerank": [{"character": name, "pagerank": float(rank)}
                              for name,rank in zip(names,ranks,strict=True)],
        "degree_mixing_assortativity": [{"degree_assortativity": float(correlation)}],
        "greedy_independent_representative_set": selected,
        "maximal_clique_size_distribution": [{"size": n,"cliques": count}
                                             for n,count in sorted(clique_sizes.items())],
        "reciprocal_cost_closeness": [{"character": name, "weighted_closeness": float(near)}
                                     for name,near in zip(names,(size-1)/distance.sum(axis=1),strict=True)],
        "network_simple_four_cycles": [{"simple_four_cycles": cycles}],
        "neighborhood_cut_conductance": [{"cut_weight": cut, "conductance": conductance}],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    build_batches(args.archive, output, (("characters", "character_encounters.csv", RECIPES, oracle,
                                          "Rows are unique undirected encounters. "),),
                  "graph_inference_reference.py", "encounters.csv")
