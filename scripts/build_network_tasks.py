"""Build verified geographic and literary network tasks from archived notebooks."""

import argparse
import csv
import io
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

from scripts.build_zenodo_task_handoff import (
    FACTORY, ROOT, check_bytes, check_task, encoded, pack, sha, stage_task, write_file,
)
from scripts.network_task_oracles import encounter_oracle, flight_oracle
from scripts.prepare_sampledata_task_inputs import FOLDER

CHARACTERS = {
    "character_strength": (20337, 1, "For each character, count distinct neighbors and add incident "
                           "encounter weights. Return character, neighbors, and strength in name order."),
    "character_clustering": (20465, 3, "For each character, count unordered pairs of its neighbors "
                             "that also have an edge. Divide this by the total number of unordered "
                             "neighbor pairs, or use null for fewer than two neighbors. Return "
                             "character, connected_neighbor_pairs, and clustering in name order."),
    "character_bridge_edges": (20465, 3, "Identify bridges: edges whose removal increases the number "
                               "of connected components. Return source, target, and weight. "
                               "Order endpoints within each edge by name, then sort rows by endpoint pair."),
    "character_articulation": (20465, 3, "Remove one character at a time. Use the alphabetically first "
                               "remaining character as the root and count other remaining characters "
                               "that become unreachable. Return character and detached, omitting "
                               "zero-count removals and sorting by character name."),
    "character_path_distribution": (20465, 3, "Find shortest path lengths ignoring weights for all "
                                    "unordered pairs of distinct characters. Return hops and pairs "
                                    "for each observed path length, sorted numerically."),
    "character_three_core": (20465, 3, "Repeatedly remove any remaining character with fewer than "
                             "three remaining neighbors until stable. Return character and "
                             "core_neighbors in name order for the surviving three-core."),
    "character_strongest_dyads": (20337, 1, "Find the twelve character pairs with greatest encounter "
                                 "weight. Sort the endpoints within each pair by name, rank weight "
                                 "descending and break ties by the endpoint names. Return source, target, and weight."),
}
FLIGHTS = {
    "carrier_reciprocity": (20442, 3, "A directional route is reciprocal if the same carrier offers "
                            "the reverse route in the snapshot. Return carrier, routes, and "
                            "reciprocal_routes for each carrier, sorted by carrier."),
    "alaska_components": (20442, 3, "Filter to carrier AS and ignore edge direction. Include every "
                          "airport incident to one of its routes. For each connected component return "
                          "first_airport (lexicographically first code) and airports (node count). "
                          "Sort by first_airport."),
    "airports_distinct_destinations": (20449, 3, "Rank the 20 origins with the most distinct "
                                       "direct destinations across all carriers. Return airport "
                                       "and destinations, ordered by count descending then code ascending."),
    "competitive_route_histogram": (20449, 3, "For every distinct directional pair, count its "
                                    "distinct carriers. Return carriers and directional_routes "
                                    "as a histogram of those counts in ascending carrier-count order."),
    "carrier_hub_concentration": (20449, 3, "For each carrier, divide each origin's route count by "
                                  "that carrier's total directional route count. Add the squared "
                                  "origin shares to measure network concentration. Return carrier, "
                                  "active_origins, and hhi in carrier order. The shares are fractions."),
    "nyc_two_leg_reach": (20453, 3, "Ignore carriers and retain the direction of edges. For JFK and "
                          "LGA, count distinct airports reachable directly and airports whose shortest "
                          "path requires exactly two legs. Exclude the origin itself. Return airport, "
                          "direct, and one_connection_only, ordered by airport."),
    "nyc_destination_overlap": (20453, 3, "Compare the two sets of distinct direct destinations from "
                                 "JFK and LGA, ignoring carriers. Return one row with jfk_only, "
                                 "lga_only, shared, and jaccard equal to intersection size over union size."),
    "nyc_great_circle_lengths": (20453, 3, "For JFK and LGA, compute spherical great-circle distances "
                                  "to each distinct direct destination, using radius 6371 km. "
                                  "Return airport, destinations, mean_km (equal destination weights), "
                                  "and longest_km in airport order."),
}


def build_family(archive, catalog, sources, role, filename, recipes, oracle, reference, evaluator, *,
                 input_name, context):
    path = FOLDER + filename
    receipt = catalog[path]
    content = check_bytes(archive, path, receipt["sha256"])
    expected = oracle(list(csv.DictReader(io.StringIO(content.decode(), newline=""))))
    output = []
    for method, (source_id, cell_number, question) in recipes.items():
        source = sources[source_id]
        notebook = json.loads(check_bytes(archive, source["path"], source["sha256"]))
        cells = {row["id"]: row["source"] for row in notebook["cells"]}
        cell = cells[f"archived-{cell_number}"]
        repo, revision = source["source_repository"], source["source_revision"]
        prefix = f"code-licenses/{repo}/{revision}/"
        notices = {Path(name).name: archive.read(name).decode() for name in archive.namelist()
                   if name.startswith(prefix)}
        if not notices:
            raise ValueError("Missing reviewed notebook license")
        data_path = "benchmark/datasets/" + input_name
        output.append({
            "id": f"task_zenodo_{source_id}_{method}", "data_path": data_path, "oracle": expected[method],
            "instruction": question + f"\n\nRead {input_name}. " + context +
            "Write the result as a JSON array with exactly the requested keys to pred_results/result.json.\n",
            "preview": "CSV columns: " + content.splitlines()[0].decode() + "\n",
            "files": {data_path: content, "computation.json": encoded({"dataset": role, "method": method}),
                      "gold_program.py": reference, "eval_script.py": evaluator,
                      "gold_results/result.json": encoded(expected[method])},
            "provenance": {
                "source_notebook_id": source_id, "source_path": source["source_path"],
                "source_url": f"https://github.com/{repo}/blob/{revision}/{source['source_path']}",
                "notebook_sha256": source["sha256"],
                "source_cell_sha256": {str(cell_number): sha(cell.encode())},
                "source_code_notices": notices,
                "analysis_origin": "NEW_ANALYSIS_OF_PUBLISHED_DATA",
                "input": receipt,
                "task_fingerprint": sha(encoded({"method": method, "data_sha256": sha(content)})),
            },
        })
    return output


def build_batches(archive_path, output, families, reference_file, input_name):
    reference = (FACTORY / reference_file).read_text()
    evaluator = (FACTORY / "evaluator.py").read_text()
    worker = (FACTORY / "verification_worker.py").read_text()
    with ZipFile(archive_path) as archive:
        manifest = {row["notebook_id"]: row for row in json.loads(archive.read("manifest.json"))["notebooks"]}
        catalog = json.loads(archive.read("inputs/index.json"))
        tasks = []
        for role, filename, recipes, oracle, context in families:
            tasks.extend(build_family(archive, catalog, manifest, role, filename, recipes, oracle,
                                      reference, evaluator, input_name=input_name, context=context))
    with tempfile.TemporaryDirectory(dir=output.parent) as temp, ThreadPoolExecutor(max_workers=5) as pool:
        work = Path(temp)
        accepted, rejected = [], []
        for task, evidence in zip(tasks, pool.map(lambda item: check_task(item, worker), tasks), strict=True):
            print(task["id"], evidence["status"], flush=True)
            if evidence["status"] == "REFERENCE_AND_EVALUATOR_VALIDATED":
                accepted.append(stage_task(task, work, evidence))
            else:
                rejected.append({"task_id": task["id"], **evidence})
        delivery = work / "delivery"
        delivery.mkdir()
        pack(work / "curator", delivery / "curator-tasks.zip", accepted)
        write_file(delivery, "verification-report.json", encoded({
            "verified_tasks": len(accepted), "tasks": accepted, "unresolved": rejected,
        }))
        delivery.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    families = (
        ("characters", "character_encounters.csv", CHARACTERS, encounter_oracle,
         "An edge is an undirected character encounter and its weight counts encounters. "),
        ("flights", "routes.csv", FLIGHTS, flight_oracle,
         "Rows record distinct carrier and directional airport-pair entries in the July 2026 "
         "reporting-carrier extract. Each row represents a listed service, irrespective of frequency. "),
    )
    build_batches(args.archive, output, families, "network_reference.py", "network.csv")


if __name__ == "__main__":
    main()
