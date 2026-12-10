"""Export verified new successes and their notebook source reconstructions."""

import hashlib
import json
import sqlite3
import zipfile
from collections import Counter

from recover import RAW, replay


def load(path):
    return json.loads(path.read_text())


def main():
    cases = {row["id"]: row for row in load(RAW / "screen.json")}
    previous = load(replay.ROOT / "reports/recovered-notebooks.json")
    previous_ids = {row["notebook_id"] for row in previous["notebooks"]}
    with sqlite3.connect((replay.ROOT / "data/raw/db.sqlite").as_uri()
                         + "?mode=ro&immutable=1", uri=True) as db:
        clean = {row[0] for row in db.execute("""
            SELECT DISTINCT notebook_id FROM executions WHERE skip=0 AND (processed & 44)=32
        """)}
        matching = {row[0] for row in db.execute("""
            SELECT DISTINCT notebook_id FROM executions
            WHERE skip=0 AND (processed & 44)=32 AND (processed & 16)=16
        """)}
    assert len(clean) == 1203 and len(matching) == 879 and not matching & previous_ids
    attempted, passed = set(), {}
    for folder in (RAW, RAW / "extended", RAW / "data-retry", RAW / "data-compatibility",
                   RAW / "data-paths", RAW / "geospatial", RAW / "curriculum",
                   RAW / "statistics", RAW / "weather", RAW / "polynomial",
                   RAW / "polynomial-compat", RAW / "polynomial-data", RAW / "polynomial-ui", RAW / "solar",
                   RAW / "solar-supporting", RAW / "clustering", RAW / "clustering-data",
                   RAW / "clustering-compat", RAW / "clustering-compat-2", RAW / "sentiment",
                   RAW / "sentiment-assets",
                   RAW / "sentiment-long", RAW / "sentiment-compat", RAW / "solar-spreadsheets",
                   RAW / "morphometry", RAW / "solar-workbook-support", RAW / "morphometry-compat",
                   RAW / "solar-final-workbooks", RAW / "scipy-rotation",
                   RAW / "morphometry-validation", RAW / "weather-rasm",
                   RAW / "morphometry-compressed", RAW / "climate", RAW / "lcapy-tex",
                   RAW / "spatial-analysis", RAW / "shap-inputs-replay", RAW / "folium-inputs-replay",
                   RAW / "shap-compatibility", RAW / "shap-plot-compatibility", RAW / "folium-tiles",
                   RAW / "folium-jenks", RAW / "shap-bar-compatibility",
                   RAW / "visual-search", RAW / "visual-search-figure-paths",
                   RAW / "expansion-compatibility", RAW / "expansion-followup",
                   RAW / "expansion-response-cutoff"):
        for path in sorted((folder / "attempts/scientific").glob("*.json")):
            receipt = load(path)
            notebook = receipt["id"]
            attempted.add(notebook)
            if receipt["status"] == "PASSED_HEADLESS_TWICE":
                passed[notebook] = (folder, receipt)
    assert not attempted.intersection(clean | previous_ids)
    archive = RAW / "new-recovered-notebooks.zip"
    temporary = archive.with_suffix(".tmp")
    notebooks = []
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as output:
        licenses = set()
        for notebook, (folder, receipt) in sorted(passed.items()):
            case = cases[notebook]
            cells = load(folder / "recovered-code/scientific" / f"{notebook}.json")
            assert case["archive_code_sha256"] == receipt["archive_code_sha256"]
            assert len(receipt["runs"]) == 2 and all(
                replay.complete(run, cells) for run in receipt["runs"]
            )
            metadata = {
                "id": notebook, "repository": case["repository"], "revision": case["revision"],
                "path": case["path"], "cohort": case["cohort"], "image": receipt["image"],
                "license": receipt["code_license"], "dataset_sha256": receipt["dataset_sha256"],
            }
            document = {
                "nbformat": 4, "nbformat_minor": 5,
                "metadata": {"zenodo_recovery": metadata,
                             "kernelspec": {"name": "python3", "display_name": "Python 3",
                                            "language": "python"}},
                "cells": [
                    {"id": f"archived-{cell['index']}", "cell_type": "code", "metadata": {},
                     "execution_count": None, "outputs": [], "source": cell["source"]}
                    for cell in cells
                ],
            }
            path = f"notebooks/{notebook}.ipynb"
            content = json.dumps(document, ensure_ascii=False).encode()
            output.writestr(path, content)
            notice = receipt["code_license"]
            source_path = f"{case['repository']}/{case['revision']}/{notice['path']}"
            if source_path not in licenses:
                options = (RAW / "licenses", replay.PILOT_RAW, replay.RAW / "sources")
                source = next((root / source_path for root in options
                               if (root / source_path).is_file()), None)
                if source is None or hashlib.sha256(source.read_bytes()).hexdigest() != notice["sha256"]:
                    raise ValueError(f"Missing verified license for {case['repository']}")
                output.write(source, f"code-licenses/{source_path}")
                licenses.add(source_path)
            notebooks.append({**metadata, "archive_path": path,
                              "file_sha256": hashlib.sha256(content).hexdigest(),
                              "omitted_install_cells": case.get("omitted_install_cells", []),
                              "display_mode_cells": case.get("display_mode_cells", []),
                              "execution_receipt": receipt})
        output.writestr("manifest.json", json.dumps(notebooks, ensure_ascii=False))
        output.write(replay.HERE / "local-inputs.json", "seaborn-input-provenance.json")
        external = replay.ROOT / "experiments/track_b_failure_campaign/dataverse-inputs.json"
        if external.is_file():
            output.write(external, "dataverse-input-provenance.json")
        curriculum = external.with_name("curriculum-inputs.json")
        if curriculum.is_file():
            output.write(curriculum, "curriculum-input-provenance.json")
        solar = external.with_name("solar-inputs.json")
        if solar.is_file():
            output.write(solar, "solar-input-provenance.json")
        solar_workbooks = external.with_name("solar-workbook-inputs.json")
        if solar_workbooks.is_file():
            output.write(solar_workbooks, "solar-workbook-input-provenance.json")
        support = external.with_name("solar-supporting-inputs.json")
        if support.is_file():
            output.write(support, "solar-supporting-input-provenance.json")
        final_workbooks = external.with_name("solar-final-workbook-inputs.json")
        if final_workbooks.is_file():
            output.write(final_workbooks, "solar-final-workbook-input-provenance.json")
    with zipfile.ZipFile(temporary) as candidate:
        assert sum(name.endswith(".ipynb") for name in candidate.namelist()) == len(notebooks)
        assert candidate.testzip() is None
    temporary.replace(archive)
    total = len(matching | previous_ids | set(passed))
    initial_cases = load(replay.HERE / "results.json")["cases"]
    initial_ids = {row["id"] for row in initial_cases}
    initial_trial_ids = previous_ids | {row["id"] for row in initial_cases if row["trials"]}
    initial_replayed = initial_ids & (initial_trial_ids | attempted)
    report = {
        "baseline_notebooks": len(matching | previous_ids),
        "historical_clean_output_mismatches_excluded": len(clean - matching),
        "attempted": len(attempted),
        "new_recoveries": len(notebooks),
        "new_recoveries_by_cohort": Counter(row["cohort"] for row in notebooks),
        "unresolved_attempts": len(attempted - passed.keys()),
        "eligible_cases_pending_replay": sum(
            case["screen"] == "QUEUED" and notebook not in attempted
            for notebook, case in cases.items()
        ),
        "screening_by_status": Counter(case["screen"] for case in cases.values()),
        "total_notebooks": total,
        "remaining_to_3000": max(0, 3000 - total),
        "initial_4524_cohort": {
            "total": len(initial_ids),
            "with_recorded_notebook_trial": len(initial_replayed),
            "without_recorded_notebook_trial": len(initial_ids - initial_replayed),
            "complete_local_recoveries": len(initial_ids & (previous_ids | set(passed))),
        },
    }
    replay.dump(replay.ROOT / "reports/track-b-failure-recoveries.json", {
        "evidence_type": "LOCAL_EXECUTION",
        "source_database_sha256": previous["source_database_sha256"],
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "counts": report,
        "notebook_ids_by_evidence": {
            "archived_clean_matching_outputs": sorted(matching),
            "prior_complete_local_recoveries": sorted(previous_ids),
            "new_complete_local_recoveries": sorted(passed),
        },
        "notebooks": notebooks,
    })
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
