"""Independent graph and SQL checks for notebook-derived network tasks."""

import math
import sqlite3
from collections import Counter
from fractions import Fraction
from itertools import combinations, groupby


def encounter_oracle(rows):
    weights = {tuple(sorted((row["source"], row["target"]))): int(row["weight"]) for row in rows}
    nodes = sorted({node for pair in weights for node in pair})
    edges = set(weights)
    n = len(nodes)
    distance = [[0 if left == right else 1 if tuple(sorted((left, right))) in edges else n
                 for right in nodes] for left in nodes]
    direct = [row.copy() for row in distance]
    for k, mid in enumerate(distance):
        for row in distance:
            for j in range(n):
                row[j] = min(row[j], row[k] + mid[j])
    if any(n in row for row in distance):
        raise ValueError("The audited encounter graph is expected to be connected")
    distribution = Counter(distance[i][j] for i, j in combinations(range(n), 2))
    triples = [triple for triple in combinations(range(n), 3)
               if all(direct[i][j] == 1 for i, j in combinations(triple, 2))]
    triangle_counts = Counter(i for triple in triples for i in triple)
    degrees = [row.count(1) for row in direct]
    unseen = set(edges)
    # Find graph bridges and articulation effects with DFS low-link discovery times.
    discovered, low = {}, {}
    bridges, candidates = [], set()
    index = {node: i for i, node in enumerate(nodes)}

    def visit(node, parent=None):
        discovered[node] = low[node] = len(discovered)
        for next_node in nodes:
            if direct[index[node]][index[next_node]] != 1 or next_node == parent:
                continue
            edge = tuple(sorted((node, next_node)))
            unseen.discard(edge)
            if next_node in discovered:
                low[node] = min(low[node], discovered[next_node])
                continue
            visit(next_node, node)
            low[node] = min(low[node], low[next_node])
            if low[next_node] > discovered[node]:
                bridges.append(edge)
            if low[next_node] >= discovered[node] and parent is not None:
                candidates.add(node)

    visit(nodes[0])
    if unseen:
        raise ValueError("Not every edge was traversed")
    # When the original DFS root itself is removed, use the component of the next node.
    # That next node is always in the first DFS child because neighbors are visited in lexical order
    # only if that child reaches it. Determine its component directly by edge-set expansion.
    def connected_after_removal(removed):
        root = next(v for v in nodes if v != removed)
        reachable = {root}
        filtered = {(a, b) for a, b in edges if removed not in (a, b)}
        while True:
            expanded = reachable | {b for a, b in filtered if a in reachable} | {a for a, b in filtered if b in reachable}
            if expanded == reachable:
                return len(reachable)
            reachable = expanded

    articulation = []
    for node in nodes:
        if node == nodes[0] or node in candidates:
            lost = n - 1 - connected_after_removal(node)
            if lost:
                articulation.append({"character": node, "detached": lost})
    # Sequential degree peeling is independent of the reference's simultaneous set filtering.
    core = dict(zip(nodes, degrees, strict=True))
    for _ in range(n):
        removed = next((u for u, degree in core.items() if degree < 3), None)
        if removed is None:
            break
        del core[removed]
        for u in core:
            core[u] -= direct[index[u]][index[removed]] == 1
    return {
        "character_strength": [{"character": u, "neighbors": degrees[i],
                                "strength": sum(w for pair, w in weights.items() if u in pair)}
                               for i, u in enumerate(nodes)],
        "character_clustering": [{"character": u, "connected_neighbor_pairs": triangle_counts[i],
                                  "clustering": float(Fraction(triangle_counts[i], math.comb(degrees[i], 2)))
                                  if degrees[i] >= 2 else None} for i, u in enumerate(nodes)],
        "character_bridge_edges": [{"source": a, "target": b, "weight": weights[a, b]} for a, b in sorted(bridges)],
        "character_articulation": articulation,
        "character_path_distribution": [{"hops": k, "pairs": v} for k, v in sorted(distribution.items())],
        "character_three_core": [{"character": u, "core_neighbors": value} for u, value in sorted(core.items())],
        "character_strongest_dyads": [{"source": a, "target": b, "weight": weights[a, b]}
                                     for a, b in sorted(edges, key=lambda p: (-weights[p], p))[:12]],
    }


def flight_oracle(rows):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE routes (carrier TEXT, origin TEXT, destination TEXT, "
                   "PRIMARY KEY (carrier, origin, destination))")
        db.executemany("INSERT INTO routes VALUES (?,?,?)", ((r["carrier"], r["origin"], r["destination"]) for r in rows))
        db.execute("CREATE VIEW pairs AS SELECT DISTINCT origin, destination FROM routes")
        db.row_factory = sqlite3.Row

        def query(sql, *parameters):
            return [dict(r) for r in db.execute(sql, parameters)]

        output = {
            "carrier_reciprocity": query("""
                SELECT a.carrier, count(*) AS routes, count(b.origin) AS reciprocal_routes
                FROM routes a LEFT JOIN routes b ON
                a.carrier=b.carrier AND a.origin=b.destination AND a.destination=b.origin
                GROUP BY a.carrier ORDER BY a.carrier
            """),
            "airports_distinct_destinations": query("""
                SELECT origin AS airport, count(*) AS destinations
                FROM pairs GROUP BY origin ORDER BY destinations DESC, airport LIMIT 20
            """),
            "competitive_route_histogram": query("""
                SELECT carriers, count(*) AS directional_routes FROM (
                    SELECT count(*) AS carriers FROM routes GROUP BY origin, destination
                ) GROUP BY carriers ORDER BY carriers
            """),
            "carrier_hub_concentration": query("""
                SELECT carrier, count(*) AS active_origins,
                       sum(n*n)*1.0/(sum(n)*sum(n)) AS hhi
                FROM (SELECT carrier, origin, count(*) AS n FROM routes GROUP BY carrier, origin)
                GROUP BY carrier ORDER BY carrier
            """),
        }
        output["nyc_two_leg_reach"] = query("""
            WITH nyc(city) AS (VALUES ('JFK'), ('LGA')),
            direct AS (SELECT p.* FROM pairs p JOIN nyc ON p.origin=nyc.city),
            extra AS (
                SELECT DISTINCT a.origin, b.destination
                FROM direct a JOIN pairs b ON a.destination=b.origin
                WHERE a.origin<>b.destination
                EXCEPT SELECT origin, destination FROM direct
            )
            SELECT city AS airport,
                   (SELECT count(*) FROM direct WHERE origin=city) AS direct,
                   (SELECT count(*) FROM extra WHERE origin=city) AS one_connection_only
            FROM nyc ORDER BY city
        """)
        output["nyc_destination_overlap"] = query("""
            WITH overlap AS (
                SELECT destination, sum(origin='JFK') AS jfk, sum(origin='LGA') AS lga
                FROM pairs WHERE origin IN ('JFK','LGA') GROUP BY destination
            )
            SELECT sum(jfk=1 AND lga=0) AS jfk_only, sum(jfk=0 AND lga=1) AS lga_only,
                   sum(jfk=1 AND lga=1) AS shared, avg(jfk=1 AND lga=1) AS jaccard
            FROM overlap
        """)
        alaska = query("SELECT origin,destination FROM routes WHERE carrier='AS'")
    # Union by set merging rather than traversing the graph from a starting vertex.
    groups = [{airport} for airport in {value for row in alaska for value in row.values()}]
    for row in alaska:
        a, b = row["origin"], row["destination"]
        matching = [g for g in groups if a in g or b in g]
        groups = [g for g in groups if g not in matching] + [set().union(*matching)]
    output["alaska_components"] = [{"first_airport": min(group), "airports": len(group)}
                                   for group in sorted(groups, key=min)]
    # Arc length from the angle between unit vectors, independent of haversine arithmetic.
    def unit(lat, lon):
        a, b = math.radians(float(lat)), math.radians(float(lon))
        return math.cos(a)*math.cos(b), math.cos(a)*math.sin(b), math.sin(a)

    output["nyc_great_circle_lengths"] = []
    selected = sorted((r for r in rows if r["origin"] in ("JFK", "LGA")), key=lambda r: r["origin"])
    for origin, group in groupby(selected, key=lambda r: r["origin"]):
        values = {}
        for row in group:
            u = unit(row["origin_lat"], row["origin_lon"])
            v = unit(row["destination_lat"], row["destination_lon"])
            cosine = min(1, max(-1, sum(a*b for a, b in zip(u, v, strict=True))))
            values[row["destination"]] = 6371 * math.acos(cosine)
        output["nyc_great_circle_lengths"].append({
            "airport": origin, "destinations": len(values),
            "mean_km": sum(values.values()) / len(values), "longest_km": max(values.values()),
        })
    return output
