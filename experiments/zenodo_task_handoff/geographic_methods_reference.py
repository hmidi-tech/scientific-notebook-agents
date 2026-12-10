"""Reference for route networks, local labor markets, and country panels."""

import csv
import json
import math
from collections import Counter, defaultdict, deque
from itertools import combinations
from pathlib import Path
from statistics import mean


def split(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    return sorted(groups.items())


def edges(rows):
    return {(row["origin"], row["destination"]) for row in rows
            if row["origin"] != row["destination"]}


def airports(rows):
    coordinates = {}
    for row in rows:
        for side in ("origin", "destination"):
            coordinates[row[side]] = (float(row[side + "_lat"]), float(row[side + "_lon"]))
    return coordinates


def adjacency(arcs):
    following = defaultdict(set)
    for a, b in sorted(arcs):
        following[a].add(b)
    return following


def reach(start, graph):
    seen = {start}
    work = [start]
    while work:
        additions = graph.get(work.pop(), set()) - seen
        seen.update(additions)
        work.extend(additions)
    return seen


def strong_components(rows):
    result = []
    for carrier, group in split(rows, "carrier"):
        arcs = edges(group)
        graph = adjacency(arcs)
        backward = adjacency({(b, a) for a, b in arcs})
        remaining = set(graph) | set(backward)
        sizes = []
        while remaining:
            anchor = min(remaining)
            component = reach(anchor, graph) & reach(anchor, backward)
            remaining.difference_update(component)
            sizes.append(len(component))
        result.append({"carrier": carrier, "components": len(sizes), "largest": max(sizes)})
    return result


def edge_disjoint(rows):
    arcs = edges(rows)
    result = []
    for start, end in (("ATL", "DFW"), ("JFK", "LAX"), ("ORD", "SEA")):
        graph = defaultdict(dict)
        for a, b in sorted(arcs):
            graph[a][b] = 1
            graph[b].setdefault(a, 0)
        value = 0
        while True:
            parent = {start: None}
            queue = deque([start])
            while queue and end not in parent:
                a = queue.popleft()
                for b, remaining in graph[a].items():
                    if remaining and b not in parent:
                        parent[b] = a
                        queue.append(b)
            if end not in parent:
                break
            value += 1
            b = end
            while parent[b] is not None:
                a = parent[b]
                graph[a][b] -= 1
                graph[b][a] += 1
                b = a
        result.append({"source": start, "target": end, "edge_disjoint_paths": value})
    return result


def directed_triads(rows):
    result = []
    for carrier, group in split(rows, "carrier"):
        graph = adjacency(edges(group))
        closed = shortcut = 0
        for a, targets in list(graph.items()):
            for b in targets:
                for c in graph.get(b, set()) - {a}:
                    closed += a in graph.get(c, set())
                    shortcut += c in targets
        result.append({"carrier": carrier, "oriented_cycles": closed // 3,
                       "ordered_feed_forward": shortcut})
    return result


def hubs_authorities(rows):
    arcs = sorted(edges(rows))
    nodes = sorted({node for arc in arcs for node in arc})
    hubs = dict.fromkeys(nodes, 1.0)
    for _ in range(500):
        authorities = dict.fromkeys(nodes, 0.0)
        for a, b in arcs:
            authorities[b] += hubs[a]
        scale = math.sqrt(sum(value**2 for value in authorities.values()))
        authorities = {key: value / scale for key, value in authorities.items()}
        hubs = dict.fromkeys(nodes, 0.0)
        for a, b in arcs:
            hubs[a] += authorities[b]
        scale = math.sqrt(sum(value**2 for value in hubs.values()))
        hubs = {key: value / scale for key, value in hubs.items()}
    return [{"airport": k, "hub": hubs[k], "authority": authorities[k]} for k in nodes]


def planar_hull(rows):
    def cross(a, b, c):
        return (b[0]-a[0]) * (c[1]-a[1]) - (b[1]-a[1]) * (c[0]-a[0])

    points = sorted({(lon, lat) for lat, lon in airports(rows).values()
                     if 24 <= lat <= 50 and -125 <= lon <= -66})
    chains = []
    for order in (points, points[::-1]):
        chain = []
        for point in order:
            while len(chain) >= 2 and cross(*chain[-2:], point) <= 0:
                chain.pop()
            chain.append(point)
        chains.extend(chain[:-1])
    shifted = chains[1:] + chains[:1]
    area = abs(math.fsum(x*w-y*z for (x, y), (z, w) in zip(chains, shifted, strict=True))) / 2
    return [{"hull_vertices": len(chains), "area_square_degrees": area}]


def circular_routes(rows):
    points = airports(rows)
    output = []
    for origin in ("JFK", "LAX", "ORD"):
        latitude, longitude = map(math.radians, points[origin])
        vectors = []
        for a, b in sorted(edges(rows)):
            if a != origin or points[b] == points[origin]:
                continue
            lat, lon = map(math.radians, points[b])
            delta = lon - longitude
            y = math.sin(delta) * math.cos(lat)
            x = math.cos(latitude) * math.sin(lat) - math.sin(latitude) * math.cos(lat) * math.cos(delta)
            norm = math.hypot(x, y)
            vectors.append((x/norm, y/norm))
        cosine, sine = map(mean, zip(*vectors))
        output.append({"airport": origin,
                       "mean_bearing_deg": math.degrees(math.atan2(sine, cosine)) % 360,
                       "resultant_length": math.hypot(cosine, sine)})
    return output


def profile_divergence(rows):
    densities = {}
    for name, group in split(rows, "carrier"):
        counts = Counter(a for a, _ in edges(group))
        n = counts.total()
        densities[name] = {key: value / n for key, value in counts.items()}
    output = []
    for a, b in combinations(sorted(densities), 2):
        p, q = densities[a], densities[b]
        terms = []
        for key in sorted(p.keys() | q.keys()):
            x, y = p.get(key, 0), q.get(key, 0)
            center = (x+y)/2
            terms.extend(value * math.log2(value/center) for value in (x, y) if value)
        output.append({"carrier_a": a, "carrier_b": b, "divergence_bits": math.fsum(terms) / 2})
    return output


def departure_tail(rows):
    output = []
    for carrier, group in split(rows, "carrier"):
        levels = [count for count in Counter(a for a, _ in edges(group)).values() if count >= 2]
        output.append({"carrier": carrier, "fitted_origins": len(levels),
                       "shape": len(levels) / math.fsum(math.log(x / 2) for x in levels)})
    return output


def euler_routes(rows):
    result = []
    for carrier, group in split(rows, "carrier"):
        graph = edges(group)
        out_degree = Counter(a for a, _ in graph)
        in_degree = Counter(b for _, b in graph)
        nodes = out_degree.keys() | in_degree.keys()
        differences = Counter(out_degree[k] - in_degree[k] for k in nodes)
        undirected = adjacency(graph | {(b, a) for a, b in graph})
        connected = len(reach(min(nodes), undirected)) == len(nodes)
        result.append({"carrier": carrier, "imbalanced": len(nodes) - differences[0],
                       "eulerian_trail": connected and (
                           differences[0] == len(nodes)
                           or differences[1] == differences[-1] == 1
                           and differences[0] == len(nodes) - 2)})
    return result


def pair_facility_coverage(rows):
    result = []
    for carrier, group in split(rows, "carrier"):
        direct = adjacency(edges(group))
        first, second = min(combinations(sorted(direct), 2),
                            key=lambda pair: (-len(direct[pair[0]] | direct[pair[1]]), pair))
        result.append({"carrier": carrier, "first": first, "second": second,
                       "covered_destinations": len(direct[first] | direct[second])})
    return result


def facility_p_median(rows):
    points = {}
    for airport, (latitude, longitude) in airports(rows).items():
        if 24 <= latitude <= 50 and -125 <= longitude <= -66:
            lat, lon = map(math.radians, (latitude, longitude))
            points[airport] = (math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat))
    result = []
    for carrier, group in split(rows, "carrier"):
        selected = {(a, b) for a, b in edges(group) if a in points and b in points}
        destinations = sorted({b for _, b in selected})
        options = sorted({a for a, _ in selected})
        scores = {}
        for a in options:
            scores[a] = math.fsum(
                6371 * math.acos(max(-1, min(1, sum(x*y for x, y in zip(points[a], points[b])))))
                for b in destinations if a != b)
        best = min(options, key=lambda code: (round(scores[code], 7), code))
        result.append({"carrier": carrier, "airport": best, "total_distance_km": scores[best]})
    return result


def transfer_betweenness(rows):
    arcs = edges([row for row in rows if row["carrier"] == "AS"])
    graph = adjacency(arcs)
    nodes = sorted({node for arc in arcs for node in arc})
    score = dict.fromkeys(nodes, 0.0)
    for start in nodes:
        distance = {start: 0}
        paths = defaultdict(int, {start: 1})
        previous = defaultdict(list)
        queue = deque([start])
        order = []
        while queue:
            a = queue.popleft()
            order.append(a)
            for b in sorted(graph.get(a, set())):
                if b not in distance:
                    distance[b] = distance[a] + 1
                    queue.append(b)
                if distance[b] == distance[a] + 1:
                    paths[b] += paths[a]
                    previous[b].append(a)
        dependency = defaultdict(float)
        for b in reversed(order):
            for a in previous[b]:
                dependency[a] += paths[a] / paths[b] * (1 + dependency[b])
            if b != start:
                score[b] += dependency[b]
    return [{"airport": a, "betweenness": score[a]} for a in nodes]


def employment_groups(rows):
    return [(state, [(row["fips"], int(row["civilian_labor_force"]), int(row["unemployed"]))
                     for row in group]) for state, group in split(rows, "state")]


def wilson_rates(rows):
    result = []
    for state, group in employment_groups(rows):
        n = sum(x[1] for x in group)
        p = sum(x[2] for x in group) / n
        z = 1.96
        denominator = 1 + z*z/n
        center = (p + z*z/(2*n)) / denominator
        shift = z*math.sqrt(p*(1-p)/n + (z/(2*n))**2) / denominator
        result.append({"state": state, "lower_percent": 100*(center-shift),
                       "upper_percent": 100*(center+shift)})
    return result


def common_odds(rows):
    numerator, denominator = [], []
    for _, group in employment_groups(rows):
        if len(group) < 2:
            continue
        order = sorted(group, key=lambda row: (row[1], row[0]))
        small = order[:len(order)//2]
        large = order[len(order)//2:]
        a, c = sum(k for _, _, k in large), sum(k for _, _, k in small)
        b, d = sum(n-k for _, n, k in large), sum(n-k for _, n, k in small)
        numerator.append(a*d / (a+b+c+d))
        denominator.append(b*c / (a+b+c+d))
    return [{"pooled_odds_ratio": math.fsum(numerator) / math.fsum(denominator),
             "strata": len(numerator)}]


def theil_decomposition(rows):
    groups = employment_groups(rows)
    population = sum(n for _, group in groups for _, n, _ in group)
    cases = sum(k for _, group in groups for _, _, k in group)

    def entropy(n, k):
        return k/cases * math.log((k/cases)/(n/population)) if k else 0.0

    total = math.fsum(entropy(n, k) for _, group in groups for _, n, k in group)
    between = math.fsum(entropy(sum(n for _, n, _ in g), sum(k for _, _, k in g)) for _, g in groups)
    return [{"total_theil": total, "between_states": between, "within_states": total-between}]


def beta_shrinkage(rows):
    result = []
    for state, group in employment_groups(rows):
        p = sum(k for _, _, k in group) / sum(n for _, n, _ in group)

        def adjusted(row):
            return (row[2]+1000*p)/(row[1]+1000)

        selected = min(group, key=lambda row: (-round(adjusted(row), 12), row[0]))
        result.append({"state": state, "county": selected[0], "posterior_rate": adjusted(selected)})
    return result


def state_apportionment(rows):
    groups = [(state, sum(n for _, n, _ in group)) for state, group in employment_groups(rows)]
    total = sum(weight for _, weight in groups)
    quotas = {state: divmod(1000 * weight, total) for state, weight in groups}
    missing = 1000 - sum(floor for floor, _ in quotas.values())
    bonus = set(sorted(quotas, key=lambda state: (-quotas[state][1], state))[:missing])
    return [{"state": state, "allocated": quota + (state in bonus)}
            for state, (quota, _) in sorted(quotas.items())]


def binomial_deviance(rows):
    result = []
    for state, entries in employment_groups(rows):
        total = sum(n for _, n, _ in entries)
        rate = sum(k for _, _, k in entries) / total
        terms = []
        for _, n, k in entries:
            other = n-k
            if k:
                terms.append(k * math.log(k/(n*rate)))
            if other:
                terms.append(other * math.log(other/(n*(1-rate))))
        result.append({"state": state, "deviance": 2 * math.fsum(terms), "df": len(entries) - 1})
    return result


def paired_gap(rows):
    eligible = {(r["country"], r["region"], r["year"]): (float(r["life_expectancy"]), int(r["population"]))
                for r in rows if r["life_expectancy"] and r["population"]}
    groups = defaultdict(list)
    for a, b, year in eligible:
        if year == "1964" and (a, b, "2013") in eligible:
            groups[b].append((eligible[a, b, "1964"], eligible[a, b, "2013"]))
    return sorted(groups.items())


def symmetric_decomposition(rows):
    result = []
    for region, entries in paired_gap(rows):
        population0 = sum(a[1] for a, _ in entries)
        population1 = sum(b[1] for _, b in entries)
        level, composition = [], []
        for (a, m), (b, n) in entries:
            p, q = m/population0, n/population1
            level.append((b-a)*(p+q)/2)
            composition.append((q-p)*(a+b)/2)
        result.append({"region": region, "level_effect": math.fsum(level),
                       "composition_effect": math.fsum(composition)})
    return result


def population_gini(rows):
    result = []
    for region, group in split(rows, "region"):
        points = sorted((float(r["life_expectancy"]), int(r["population"])) for r in group
                        if r["year"] == "2013" and r["life_expectancy"] and r["population"])
        n = sum(weight for _, weight in points)
        total = math.fsum(value*weight for value, weight in points)
        heights = []
        accumulated = 0.0
        for value, weight in points:
            new_y = accumulated + value * weight
            heights.append((new_y + accumulated) * weight)
            accumulated = new_y
        result.append({"region": region, "gini": 1 - math.fsum(heights)/(n*total)})
    return result


def panel_fixed_effects(rows):
    fields = ("country", "year", "fertility", "life_expectancy")
    complete = {tuple(r[k] for k in fields[:2]): tuple(float(r[k]) for k in fields[2:])
                for r in rows if r["fertility"] and r["life_expectancy"]}
    years = sorted({year for _, year in complete})
    countries = sorted({a for a, _ in complete if all((a, year) in complete for year in years)})
    country_means = {a: tuple(map(mean, zip(*(complete[a, y] for y in years)))) for a in countries}
    year_means = {y: tuple(map(mean, zip(*(complete[a, y] for a in countries)))) for y in years}
    whole = tuple(map(mean, zip(*country_means.values())))
    pairs = [tuple(v-u-w+t for v, u, w, t in zip(complete[a, y], country_means[a], year_means[y], whole))
             for a in countries for y in years]
    beta = math.fsum(x*y for x, y in pairs) / math.fsum(x*x for x, _ in pairs)
    return [{"countries": len(countries), "years": len(years), "fertility_coefficient": beta}]


METHODS = {
    "directed_strong_components": strong_components,
    "directed_edge_disjoint_paths": edge_disjoint,
    "cyclic_and_feedforward_triads": directed_triads,
    "hits_hub_authority_scores": hubs_authorities,
    "airport_planar_hull_extent": planar_hull,
    "circular_departure_bearings": circular_routes,
    "jensen_shannon_departure_profiles": profile_divergence,
    "pareto_departure_degree_fit": departure_tail,
    "eulerian_route_trail_feasibility": euler_routes,
    "maximum_coverage_two_hubs": pair_facility_coverage,
    "discrete_geographic_facility_median": facility_p_median,
    "brandes_directed_transfer_betweenness": transfer_betweenness,
    "wilson_pooled_binomial_interval": wilson_rates,
    "mantel_haenszel_labor_odds": common_odds,
    "theil_between_within_decomposition": theil_decomposition,
    "beta_binomial_county_shrinkage": beta_shrinkage,
    "hamilton_labor_apportionment": state_apportionment,
    "binomial_homogeneity_deviance": binomial_deviance,
    "symmetric_life_expectancy_decomposition": symmetric_decomposition,
    "population_weighted_lorenz_gini": population_gini,
    "two_way_panel_fixed_effects": panel_fixed_effects,
}


def main():
    config = json.loads(Path("computation.json").read_text())
    with Path("benchmark/datasets/geographic.csv").open(newline="") as stream:
        output = METHODS[config["method"]](list(csv.DictReader(stream)))
    path = Path("pred_results/result.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    main()
