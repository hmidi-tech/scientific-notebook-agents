"""Analyze scientific network inputs with explicit direction and weights."""

import csv
import json
import math
from collections import Counter, defaultdict, deque
from itertools import combinations
from pathlib import Path


def adjacency(edges, *, directed=False):
    neighbors = defaultdict(set)
    for a, b in edges:
        neighbors[a].add(b)
        if not directed:
            neighbors[b].add(a)
    return neighbors


def distances(neighbors, origin, omit=None):
    found = {origin: 0}
    pending = deque([origin])
    while pending:
        current = pending.popleft()
        for following in neighbors.get(current, set()):
            if following not in found and following != omit:
                found[following] = found[current] + 1
                pending.append(following)
    return found


def character_network(rows, method):
    weights = {tuple(sorted((r["source"], r["target"]))): int(r["weight"]) for r in rows}
    neighbors = adjacency(weights)
    nodes = sorted(neighbors)
    if method == "character_strength":
        strength = Counter()
        for (u, v), weight in weights.items():
            strength[u] += weight
            strength[v] += weight
        return [{"character": u, "neighbors": len(neighbors[u]), "strength": strength[u]} for u in nodes]
    if method == "character_clustering":
        result = []
        for u in nodes:
            pairs = list(combinations(sorted(neighbors[u]), 2))
            linked = sum(tuple(sorted(pair)) in weights for pair in pairs)
            result.append({"character": u, "connected_neighbor_pairs": linked,
                           "clustering": linked / len(pairs) if pairs else None})
        return result
    if method == "character_bridge_edges":
        output = []
        for u, v in sorted(weights):
            neighbors[u].remove(v)
            neighbors[v].remove(u)
            if v not in distances(neighbors, u):
                output.append({"source": u, "target": v, "weight": weights[u, v]})
            neighbors[u].add(v)
            neighbors[v].add(u)
        return output
    if method == "character_articulation":
        output = []
        for u in nodes:
            remaining_root = nodes[1] if u == nodes[0] else nodes[0]
            detached = len(nodes) - 1 - len(distances(neighbors, remaining_root, omit=u))
            if detached:
                output.append({"character": u, "detached": detached})
        return output
    if method == "character_path_distribution":
        counts = Counter()
        for u in nodes:
            hops = distances(neighbors, u)
            counts.update(hops[v] for v in nodes if u < v and v in hops)
        return [{"hops": k, "pairs": n} for k, n in sorted(counts.items())]
    if method == "character_three_core":
        remaining = set(nodes)
        while removed := {u for u in remaining if len(neighbors[u] & remaining) < 3}:
            remaining.difference_update(removed)
        return [{"character": u, "core_neighbors": len(neighbors[u] & remaining)} for u in sorted(remaining)]
    if method == "character_strongest_dyads":
        links = sorted(weights.items(), key=lambda pair: (-pair[1], pair[0]))[:12]
        return [{"source": a, "target": b, "weight": w} for (a, b), w in links]
    raise ValueError(f"Unknown encounter analysis: {method}")


def distance_km(row):
    lat1, lon1, lat2, lon2 = (math.radians(float(row[k])) for k in (
        "origin_lat", "origin_lon", "destination_lat", "destination_lon",
    ))
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 2 * 6371 * math.asin(math.sqrt(min(1, h)))


def flight_network(rows, method):
    networks = defaultdict(set)
    for r in rows:
        networks[r["carrier"]].add((r["origin"], r["destination"]))
    all_services = set().union(*networks.values())
    if method == "carrier_reciprocity":
        return [{"carrier": c, "routes": len(routes), "reciprocal_routes": sum(
            (v, u) in routes for u, v in routes
        )} for c, routes in sorted(networks.items())]
    if method == "alaska_components":
        neighbors = adjacency(networks["AS"])
        remaining = set(neighbors)
        output = []
        while remaining:
            root = min(remaining)
            connected = distances(neighbors, root)
            output.append({"first_airport": root, "airports": len(connected)})
            remaining.difference_update(connected)
        return output
    if method == "airports_distinct_destinations":
        outgoing = adjacency(all_services, directed=True)
        return [{"airport": a, "destinations": len(b)} for a, b in
                sorted(outgoing.items(), key=lambda item: (-len(item[1]), item[0]))[:20]]
    if method == "competitive_route_histogram":
        competition = Counter(edge for edges in networks.values() for edge in edges)
        return [{"carriers": k, "directional_routes": n} for k, n in sorted(Counter(competition.values()).items())]
    if method == "carrier_hub_concentration":
        output = []
        for carrier, edges in sorted(networks.items()):
            counts = Counter(a for a, _ in edges)
            output.append({"carrier": carrier, "active_origins": len(counts),
                           "hhi": math.fsum((count / len(edges))**2 for count in counts.values())})
        return output
    if method == "nyc_two_leg_reach":
        outgoing = adjacency(all_services, directed=True)
        output = []
        for start in ("JFK", "LGA"):
            result = distances(outgoing, start)
            output.append({"airport": start, "direct": sum(n == 1 for n in result.values()),
                           "one_connection_only": sum(n == 2 for n in result.values())})
        return output
    if method == "nyc_destination_overlap":
        outgoing = adjacency(all_services, directed=True)
        a, b = outgoing["JFK"], outgoing["LGA"]
        return [{"jfk_only": len(a-b), "lga_only": len(b-a), "shared": len(a&b),
                 "jaccard": len(a&b)/len(a|b)}]
    if method == "nyc_great_circle_lengths":
        distances_by_origin = defaultdict(dict)
        for row in rows:
            a, b = row["origin"], row["destination"]
            if a in ("JFK", "LGA"):
                distances_by_origin[a][b] = distance_km(row)
        return [{"airport": a, "destinations": len(distances_km),
                 "mean_km": math.fsum(distances_km.values()) / len(distances_km),
                 "longest_km": max(distances_km.values())}
                for a, distances_km in sorted(distances_by_origin.items())]
    raise ValueError(f"Unknown aviation analysis: {method}")


def main():
    root = Path(__file__).resolve().parent
    config = json.loads((root / "computation.json").read_text())
    with (root / "benchmark/datasets/network.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    analyze = character_network if config["dataset"] == "characters" else flight_network
    result = analyze(rows, config["method"])
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
