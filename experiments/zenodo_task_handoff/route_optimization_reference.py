"""Reference for route optimization, reliability, and random-walk diagnostics."""

import csv
import heapq
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

SWITCH_PAIRS = [("ADK", "GNV"), ("BLI", "EYW"), ("SCC", "MIA")]
DIRECT_PAIRS = [("ASE", "HNL"), ("DFW", "MIA"), ("SEA", "DCA")]
AIRPORTS_FOR_MATCH = ["ATL", "BOS", "CLT", "DEN", "DFW", "DTW", "JFK", "LAS", "LAX", "ORD", "PHX", "SEA"]


def routes(rows):
    return {(r["origin"], r["destination"]) for r in rows if r["origin"] != r["destination"]}


def outgoing(arcs):
    graph = defaultdict(set)
    for a, b in arcs:
        graph[a].add(b)
    return graph


def switching_paths(rows):
    graph = defaultdict(set)
    for r in rows:
        if r["origin"] != r["destination"]:
            graph[r["origin"]].add((r["destination"], r["carrier"]))
    result = []
    for source, target in SWITCH_PAIRS:
        start = (source, "")
        costs = {start: (0, 0)}
        queue = [(0, 0, *start)]
        while queue:
            switches, legs, code, carrier = heapq.heappop(queue)
            if (switches, legs) != costs[code, carrier]:
                continue
            if code == target:
                result.append({"source": source, "target": target,
                               "carrier_changes": switches, "legs": legs})
                break
            for dest, next_carrier in graph[code]:
                candidate = (switches + bool(carrier and carrier != next_carrier), legs+1)
                if candidate < costs.get((dest, next_carrier), (math.inf, math.inf)):
                    costs[dest, next_carrier] = candidate
                    heapq.heappush(queue, (*candidate, dest, next_carrier))
        else:
            result.append({"source": source, "target": target, "carrier_changes": None, "legs": None})
    return result


def linear_solve(matrix, rhs):
    augmented = [[*row, y] for row, y in zip(matrix, rhs, strict=True)]
    size = len(rhs)
    for col in range(size):
        pivot = max(range(col, size), key=lambda row: abs(augmented[row][col]))
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        head = augmented[col]
        for row in augmented[col+1:]:
            scale = row[col] / head[col]
            if scale:
                for idx in range(col+1, size+1):
                    row[idx] -= scale * head[idx]
    solution = [0.0] * size
    for col in reversed(range(size)):
        head = augmented[col]
        solution[col] = (head[-1] - math.fsum(head[j]*solution[j] for j in range(col+1, size))) / head[col]
    return solution


def random_walk_absorption(rows):
    graph = outgoing(routes([row for row in rows if row["carrier"] == "AS"]))
    target = "ANC"
    nodes = sorted((set(graph) | {dest for end in graph.values() for dest in end}) - {target})
    matrix = [[(a == b) - (b in graph[a])/len(graph[a]) for b in nodes] for a in nodes]
    values = linear_solve(matrix, [1.0]*len(nodes))
    expected = dict(zip(nodes, values, strict=True))
    return [{"origin": a, "expected_legs": expected[a]} for a in ("ADK", "FAI", "JNU", "SEA")]


def route_resistance(rows):
    arcs = routes([row for row in rows if row["carrier"] == "AS"])
    graph = outgoing(arcs | {(b, a) for a, b in arcs})
    grounded = "ANC"
    nodes = sorted(set(graph) - {grounded})
    matrix = [[len(graph[a])*(a == b) - (b in graph[a]) for b in nodes] for a in nodes]
    output = []
    for airport in ("ADK", "LAX", "PDX", "SFO"):
        boundary = [float(a == airport) for a in nodes]
        voltages = linear_solve(matrix, boundary)
        output.append({"airport": airport, "effective_resistance": voltages[nodes.index(airport)]})
    return output


def maximum_weight_assignment(rows):
    counts = Counter((r["carrier"], r["origin"]) for r in rows if r["origin"] != r["destination"])
    carriers = sorted({r["carrier"] for r in rows})
    size = len(AIRPORTS_FOR_MATCH)
    solutions = {0: (0, ())}
    for carrier in carriers:
        advanced = {}
        for used, (total, airports) in solutions.items():
            for i, origin in enumerate(AIRPORTS_FOR_MATCH):
                bit = 1 << i
                if used & bit:
                    continue
                score = (total-counts[carrier, origin], (*airports, origin))
                new_used = used | bit
                if new_used not in advanced or score < advanced[new_used]:
                    advanced[new_used] = score
        solutions = advanced
    _, origins = solutions[(1 << size)-1]
    return [{"carrier": c, "airport": a, "listed_departures": counts[c, a]}
            for c, a in zip(carriers, origins, strict=True)]


def reliability(rows):
    graph = outgoing(routes(rows))
    output = []
    for a, b in DIRECT_PAIRS:
        direct = b in graph[a]
        two_leg = sum(b in graph[c] for c in graph[a] - {a, b})
        probability = -math.expm1(direct * math.log1p(-0.7) + two_leg * math.log1p(-0.7**2))
        output.append({"source": a, "target": b, "reachable_probability": probability})
    return output


def route_bottleneck(rows):
    locations = {}
    for r in rows:
        for side in ("origin", "destination"):
            lat, lon = map(math.radians, (float(r[f"{side}_lat"]), float(r[f"{side}_lon"])))
            locations[r[side]] = (math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat))
    graph = defaultdict(dict)
    for a, b in routes(rows):
        dot = math.fsum(x*y for x, y in zip(locations[a], locations[b]))
        graph[a][b] = 6371*math.acos(max(-1, min(1, dot)))
    result = []
    for a, b in SWITCH_PAIRS:
        frontier = [(0.0, a)]
        best = {a: 0.0}
        while frontier:
            cost, city = heapq.heappop(frontier)
            if cost != best[city]:
                continue
            if city == b:
                result.append({"source": a, "target": b, "longest_leg_km": cost})
                break
            for next_city, length in graph[city].items():
                candidate = max(cost, length)
                if candidate < best.get(next_city, math.inf):
                    best[next_city] = candidate
                    heapq.heappush(frontier, (candidate, next_city))
        else:
            result.append({"source": a, "target": b, "longest_leg_km": None})
    return result


METHODS = {
    "lexicographic_carrier_switch_route": switching_paths,
    "absorbing_route_walk_first_passage": random_walk_absorption,
    "airport_network_effective_resistance": route_resistance,
    "maximum_weight_carrier_airport_assignment": maximum_weight_assignment,
    "independent_route_reliability_union": reliability,
    "minimum_bottleneck_geographic_route": route_bottleneck,
}


def main():
    config = json.loads(Path("computation.json").read_text())
    with Path("benchmark/datasets/optimization.csv").open(newline="") as stream:
        output = METHODS[config["method"]](list(csv.DictReader(stream)))
    path = Path("pred_results/result.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    main()
