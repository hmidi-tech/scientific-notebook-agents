"""Build checked comparison tasks from pinned Dataverse execution archives."""

import argparse
import csv
import io
import json
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

from scripts.build_zenodo_task_handoff import (
    FACTORY, ROOT, check_bytes, check_task, encoded, pack, sha, stage_task, write_file,
)

ARCHIVE = ROOT / "deliverables/zenodo-notebooks-complete.zip"
DATA_PATH = "benchmark/datasets/runs.csv"
PATH = "inputs/dataverse/analysis/data/"
ENVIRONMENTS = ("configured", "default")
VERSIONS = ("r32", "r36", "r40")
OUTCOMES = ("failure", "success")
COLUMNS = ("doi", "file", "year", *ENVIRONMENTS,
           *(f"{env}_{field}" for env in ENVIRONMENTS for field in ("present", "error", *VERSIONS)))
RECIPES = {
    "coverage": (7903, (1, 4), "Audit which script keys are present in each archive. Count rows by the "
                 "concatenated configured_present and default_present flags. Return presence and scripts "
                 "for 01, 10, and 11 in that order, including zeros."),
    "paired_success": (7903, (3, 6), "Use scripts with a known aggregate outcome in both environments. "
                       "Return the two-by-two outcome table with configured, default, and scripts. "
                       "Order by configured then default, listing failure before success and including zeros."),
    "dataset_reach": (7903, (11, 23), "For each DOI, record whether at least one script succeeds in "
                       "each environment. Count DOIs in each of the four possible combinations. "
                       "Return Boolean configured and default flags and integer datasets. Order by "
                       "configured then default with false before true. Include zero groups."),
    "annual_matched_gain": (7912, (2, 3, 7), "For each known publication year, compare the paired "
                            "aggregate outcomes of scripts whose outcomes are known in both environments. "
                            "Return year (string), pairs, rescued (default failure to configured success), "
                            "lost (the opposite transition), and net_gain=(rescued-lost)/pairs. "
                            "Sort by year and omit years with no eligible pairs."),
    "annual_coverage_gap": (7912, (2, 7), "Use known publication years to audit the overlap of the "
                            "two input archives. For each year, return year (string), configured_only, "
                            "default_only, and both using the presence flags; include zero counts. "
                            "Sort by year."),
    "failure_transition": (7910, (3, 8, 11), "Restrict to scripts with failures in both environments. "
                           "Build a contingency table of the provided default_error and configured_error "
                           "categories. Return default_error, configured_error, and scripts in lexicographic "
                           "order by the categories listed. Include only observed combinations."),
    "dependency_recovery": (7910, (8, 11, 25), "For every script with a recorded aggregate dependency "
                            "error in the default environment, check its configured aggregate outcome. "
                            "Return configured and scripts in order failure, missing, success. "
                            "Include zero counts."),
    "version_discordance": (7910, (3, 11), "For each environment, restrict to scripts with known outcomes "
                            "in both r32 and r40. Return a two-by-two table with environment, r32, r40, "
                            "and scripts, including zeros. Order by environment then by the r32 and r40 "
                            "outcomes, putting failure before success."),
    "version_coverage": (7910, (3,), "For each environment and R version, consider only scripts present "
                         "in that environment. Return environment, version, recorded, and missing. "
                         "Count either success or failure as recorded. Order by environment and version."),
    "matched_version_rates": (7910, (3, 25), "For each R version, retain scripts with a known outcome "
                               "in both environments for that version. Return each environment's "
                               "environment, version, pairs, successes, and rate (or null if no pairs). "
                               "Order by environment and version."),
}


def index_csv(content, keys):
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    index = {}
    for row in reader:
        key = tuple(row[name] for name in keys)
        if not all(key) or key in index:
            raise ValueError("Run archives must have unique, complete keys")
        index[key] = row
    return index


def code_error(text, success):
    if success != "failure":
        return ""
    text = text.casefold()
    if "there is no package called" in text or "could not find function" in text:
        return "dependency"
    if "time limit" in text or "timeout" in text:
        return "timeout"
    if "cannot open the connection" in text:
        return "file_access"
    return "other"


def prepare(archive, catalog):
    keys = (PATH + "aggregate_results_env.csv", PATH + "aggregate_results_no_env.csv", PATH + "metadata_merged.csv")
    receipts = [catalog[key] for key in keys]
    if any(row["license"] != "CC0-1.0" or not row["terms_url"] for row in receipts):
        raise ValueError("Unreviewed execution archive terms")
    data = [check_bytes(archive, key, receipt["sha256"]) for key, receipt in zip(keys, receipts, strict=True)]
    runs = {env: index_csv(content, ("doi", "file")) for env, content in zip(ENVIRONMENTS, data[:2], strict=True)}
    metadata = index_csv(data[2], ("doi",))
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, COLUMNS, lineterminator="\n")
    writer.writeheader()
    rows = []
    for doi, file in sorted(set(runs["configured"]) | set(runs["default"])):
        row = {"doi": doi, "file": file, "year": metadata.get((doi,), {}).get("publicationDate", "")}
        for env in ENVIRONMENTS:
            values = runs[env].get((doi, file), {})
            row[f"{env}_present"] = str(int(bool(values)))
            row[env] = {"0.0": "failure", "1.0": "success", "": "missing"}[values.get("success", "")]
            row[f"{env}_error"] = code_error(values.get("result", ""), row[env])
            for version in VERSIONS:
                value = values.get(version, "").strip()
                row[f"{env}_{version}"] = "success" if value == "success" else ("failure" if value else "missing")
        writer.writerow(row)
        rows.append(tuple(row[name] for name in COLUMNS))
    return stream.getvalue(), rows, receipts


def sql_oracles(rows):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE runs (" + ",".join(f'"{name}" TEXT' for name in COLUMNS) + ")")
        db.executemany("INSERT INTO runs VALUES (" + ",".join("?" for _ in COLUMNS) + ")", rows)
        db.row_factory = sqlite3.Row

        def query(sql, *parameters):
            return [dict(row) for row in db.execute(sql, parameters)]

        def count(where, *parameters):
            return db.execute(f"SELECT COUNT(*) FROM runs WHERE {where}", parameters).fetchone()[0]

        expected = {
            "coverage": [{"presence": value, "scripts": count("configured_present || default_present = ?", value)}
                         for value in ("01", "10", "11")],
            "paired_success": [
                {"configured": a, "default": b, "scripts": count('configured=? AND "default"=?', a, b)}
                for a in OUTCOMES for b in OUTCOMES
            ],
            "dataset_reach": [],
            "annual_matched_gain": query('''
                SELECT year, count(*) AS pairs,
                       sum(configured='success' AND "default"='failure') AS rescued,
                       sum(configured='failure' AND "default"='success') AS lost,
                       avg((configured='success') - ("default"='success')) AS net_gain
                FROM runs WHERE year<>'' AND configured<>'missing' AND "default"<>'missing'
                GROUP BY year ORDER BY year
            '''),
            "annual_coverage_gap": query('''
                SELECT year, sum(configured_present || default_present='10') AS configured_only,
                       sum(configured_present || default_present='01') AS default_only,
                       sum(configured_present || default_present='11') AS both
                FROM runs WHERE year<>'' GROUP BY year ORDER BY year
            '''),
            "failure_transition": query('''
                SELECT default_error, configured_error, count(*) AS scripts
                FROM runs WHERE configured='failure' AND "default"='failure'
                GROUP BY default_error, configured_error ORDER BY default_error, configured_error
            '''),
            "dependency_recovery": [
                {"configured": label, "scripts": count("default_error='dependency' AND configured=?", label)}
                for label in ("failure", "missing", "success")
            ],
            "version_discordance": [], "version_coverage": [], "matched_version_rates": [],
        }
        for a in (False, True):
            for b in (False, True):
                row = query('''
                    SELECT count(*) AS datasets FROM (
                        SELECT doi FROM runs GROUP BY doi
                        HAVING max(configured='success')=? AND max("default"='success')=?
                    )
                ''', a, b)[0]
                expected["dataset_reach"].append({"configured": a, "default": b, **row})
        for env in ENVIRONMENTS:
            for a in OUTCOMES:
                for b in OUTCOMES:
                    expected["version_discordance"].append({
                        "environment": env, "r32": a, "r40": b,
                        "scripts": count(f"{env}_r32=? AND {env}_r40=?", a, b),
                    })
            for version in VERSIONS:
                context = {"environment": env, "version": version}
                expected["version_coverage"].append({**context, **query(f'''
                    SELECT sum({env}_{version}<>'missing') AS recorded, sum({env}_{version}='missing') AS missing
                    FROM runs WHERE {env}_present='1'
                ''')[0]})
                expected["matched_version_rates"].append({**context, **query(f'''
                    SELECT count(*) AS pairs, coalesce(sum({env}_{version}='success'),0) AS successes,
                           avg({env}_{version}='success') AS rate
                    FROM runs WHERE configured_{version}<>'missing' AND default_{version}<>'missing'
                ''')[0]})
        return expected


def build_task(archive, sources, method, content, expected, receipts, reference, evaluator,
               *, recipes=RECIPES):
    source_id, reviewed, question = recipes[method]
    source = sources[source_id]
    raw = check_bytes(archive, source["path"], source["sha256"])
    cells = {c["id"]: c["source"] for c in json.loads(raw)["cells"]}
    repository, revision = source["source_repository"], source["source_revision"]
    prefix = f"code-licenses/{repository}/{revision}/"
    notices = {Path(name).name: archive.read(name).decode() for name in archive.namelist()
               if name.startswith(prefix)}
    if not notices:
        raise ValueError("Missing pinned source-license notice")
    return {
        "id": f"task_zenodo_{source_id}_{method}", "data_path": DATA_PATH, "oracle": expected,
        "instruction": question + "\n\nRead runs.csv. Each row is a unique DOI and script filename. "
        "The configured and default columns encode aggregate outcomes, with missing meaning an unknown "
        "outcome; the corresponding present flags encode file-key presence independently. Version fields "
        "use the same outcome codes. Write exactly the requested keys to pred_results/result.json as an array.\n",
        "preview": "CSV columns: " + ", ".join(COLUMNS) + "\n",
        "files": {DATA_PATH: content, "computation.json": encoded({"method": method}),
                  "gold_program.py": reference, "eval_script.py": evaluator,
                  "gold_results/result.json": encoded(expected)},
        "provenance": {
            "source_notebook_id": source_id, "source_path": source["source_path"],
            "source_url": f"https://github.com/{repository}/blob/{revision}/{source['source_path']}",
            "notebook_sha256": source["sha256"], "source_code_notices": notices,
            "source_cell_sha256": {str(i): sha(cells[f"archived-{i}"].encode()) for i in reviewed},
            "input": {**receipts[0], "source_inputs": receipts, "sha256": sha(content.encode()),
                      "join": "Full outer join on DOI and script filename; metadata left join on DOI",
                      "projection": "Normalized outcomes, error categories, coverage flags and publication years"},
            "task_fingerprint": sha(encoded({"analysis": method, "data": sha(content.encode())})),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    reference = (FACTORY / "paired_runs_reference.py").read_text()
    evaluator = (FACTORY / "evaluator.py").read_text()
    worker = (FACTORY / "verification_worker.py").read_text()
    with ZipFile(ARCHIVE) as archive:
        manifest = {row["notebook_id"]: row for row in json.loads(archive.read("manifest.json"))["notebooks"]}
        content, rows, receipts = prepare(archive, json.loads(archive.read("inputs/index.json")))
        expected = sql_oracles(rows)
        tasks = [build_task(archive, manifest, method, content, expected[method], receipts, reference, evaluator)
                 for method in RECIPES]
    with tempfile.TemporaryDirectory(dir=output.parent) as temp, ThreadPoolExecutor(max_workers=4) as pool:
        work = Path(temp)
        accepted, rejected = [], []
        for task, evidence in zip(tasks, pool.map(lambda task: check_task(task, worker), tasks), strict=True):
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


if __name__ == "__main__":
    main()
