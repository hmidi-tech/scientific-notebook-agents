"""Reference graph inference on the published character encounter network."""

import csv
import heapq
import json
import math
from fractions import Fraction
from itertools import combinations
from pathlib import Path


def pagerank(graph):
    count = len(graph)
    scores = dict.fromkeys(graph, 1/count)
    strengths = {node: sum(edges.values()) for node, edges in graph.items()}
    for _ in range(100):
        scores = {node: .15/count + .85*math.fsum(
            scores[other]*weight/strengths[other] for other, weight in edges.items())
            for node, edges in graph.items()}
    return [{"character": node, "pagerank": scores[node]} for node in sorted(graph)]


def assortativity(graph):
    counts = [(len(graph[node]), len(graph[other]))
              for node, edges in graph.items() for other in edges]
    average = math.fsum(x for x, _ in counts)/len(counts)
    covariance = math.fsum((x-average)*(y-average) for x,y in counts)
    variance = math.fsum((x-average)**2 for x,_ in counts)
    return [{"degree_assortativity": covariance/variance}]


def sparse_representatives(graph):
    remaining = set(graph)
    chosen = []
    while remaining:
        node = min(remaining, key=lambda name: (len(remaining & graph[name].keys()), name))
        remaining.difference_update(graph[node], [node])
        chosen.append({"selection": len(chosen), "character": node})
    return chosen


def maximal_cliques(graph):
    histogram = {}

    def visit(count, candidates, excluded):
        if not candidates and not excluded:
            histogram[count] = histogram.get(count, 0)+1
            return
        for node in sorted(candidates):
            adjacent = graph[node].keys()
            visit(count+1, candidates & adjacent, excluded & adjacent)
            candidates.remove(node)
            excluded.add(node)

    visit(0, set(graph), set())
    return [{"size": size, "cliques": cliques} for size,cliques in sorted(histogram.items())]


def weighted_distances(graph, origin):
    costs = {origin: Fraction(0)}
    queue = [(Fraction(0),origin)]
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != costs[node]:
            continue
        for other, weight in graph[node].items():
            candidate = cost+Fraction(1,weight)
            if other not in costs or candidate < costs[other]:
                costs[other] = candidate
                heapq.heappush(queue, (candidate,other))
    return costs


def proximity(graph):
    return [{"character": node, "weighted_closeness":
             float((len(graph)-1)/sum(weighted_distances(graph,node).values()))}
            for node in sorted(graph)]


def four_cycles(graph):
    opposite_pairs = sum(math.comb(len(graph[a].keys() & graph[b].keys()),2)
                         for a,b in combinations(graph,2))
    return [{"simple_four_cycles": opposite_pairs//2}]


def anchored_conductance(graph):
    anchor = "Valjean"
    subset = {anchor, *graph[anchor]}
    cut = sum(weight for left in subset for right,weight in graph[left].items() if right not in subset)
    inside = sum(sum(graph[node].values()) for node in subset)
    total = sum(sum(edges.values()) for edges in graph.values())
    return [{"cut_weight": cut, "conductance": cut/min(inside,total-inside)}]


METHODS = {
    "weighted_pagerank": pagerank,
    "degree_mixing_assortativity": assortativity,
    "greedy_independent_representative_set": sparse_representatives,
    "maximal_clique_size_distribution": maximal_cliques,
    "reciprocal_cost_closeness": proximity,
    "network_simple_four_cycles": four_cycles,
    "neighborhood_cut_conductance": anchored_conductance,
}


def main():
    method = json.loads(Path("computation.json").read_text())["method"]
    graph = {}
    with Path("benchmark/datasets/encounters.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            left, right, weight = row["source"],row["target"],int(row["weight"])
            graph.setdefault(left, {})[right] = weight
            graph.setdefault(right, {})[left] = weight
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(METHODS[method](graph), allow_nan=False))


if __name__ == "__main__":
    main()
