"""Bind reviewed source modules to independently licensed local public datasets."""

import csv
import io
import json
from pathlib import Path
from zipfile import ZipFile

from scripts import audit_diversified_continuation as pipeline
from scripts.build_zenodo_task_handoff import FACTORY, ROOT, encoded, sha

BIKE = ROOT / ".local/diversified-bike-input-01"
ALIBI_NOTEBOOK = ROOT / ".local/diversified-production-acquisition-01/6317.ipynb"
BIKE_SHA = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
NOTEBOOK_SHA = "41d40d0e00305bbafc9ba89baa6dfeaa8ebf54503cba1ee897763974133feb24"
NOTICE_SHA = "5fcfee3efb73ab11097bbbf67cacde0ecb1d9084edba9ebbfd1afa1593fbe240"
REVISION = "c7f2c051cce74f074291efaca1c540024ef38338"
SOURCE_PATH = "doc/source/examples/pdp_regression_bike.ipynb"
SOURCE_URL = f"https://raw.githubusercontent.com/SeldonIO/alibi/{REVISION}/{SOURCE_PATH}"
LICENSE_URL = f"https://raw.githubusercontent.com/SeldonIO/alibi/{REVISION}/LICENSE"
DATA_TERMS = "https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset"


def pinned(path, digest):
    blob = path.read_bytes()
    if sha(blob) != digest:
        raise ValueError(f"Pinned source digest differs: {path.name}")
    return blob


def bike_source():
    notebook = json.loads(pinned(ALIBI_NOTEBOOK, NOTEBOOK_SHA))
    source_cell = "".join(notebook["cells"][16]["source"])
    if "PartialDependence" not in source_cell:
        raise ValueError("The source notebook estimator cell differs")
    notice = pinned(BIKE / "alibi.LICENSE", NOTICE_SHA)
    return note_fields(source_cell, notice)


def note_fields(source_cell, notice):
    provenance = {
        "source_notebook_id": "6317",
        "notebook_sha256": NOTEBOOK_SHA,
        "source_url": SOURCE_URL,
        "source_path": SOURCE_PATH,
        "source_revision": REVISION,
        "source_cell_sha256": {"16": sha(source_cell.encode())},
        "source_code_license": {"spdx": "Apache-2.0", "sha256": NOTICE_SHA, "url": LICENSE_URL},
        "source_code_notices": {"LICENSE.source": notice.decode()},
        "analysis_origin": "NEW_ANALYSIS_OF_PUBLISHED_DATA",
        "source_relationship": "The notebook uses Bike Sharing for model interpretation. "
        "These analyses use the corresponding official UCI daily table.",
    }
    return provenance, notice


def prepare_uci_bike(module):
    candidates, exclusions = [], []
    try:
        provenance, notice = bike_source()
        publisher_archive = pinned(BIKE / "uci-bike.zip", BIKE_SHA)
        with ZipFile(io.BytesIO(publisher_archive)) as archive:
            data_files = {name: archive.read(name) for name in ("day.csv", "hour.csv")}
    except (OSError, ValueError, KeyError) as error:
        return [], [
            {
                "task_id": f"task_zenodo_6317_{method}",
                "source_notebook_id": "6317",
                "status": "SOURCE_CHECK_FAILED",
                "reason": str(error),
                "validation": "NOT_RUN",
            }
            for method in module.CASES
        ]
    for method, (_, member, question, oracle_basis) in module.CASES.items():
        name = Path(member).name
        if name not in data_files or member != f"benchmark/datasets/{name}":
            exclusions.append(
                {
                    "task_id": f"task_zenodo_6317_{method}",
                    "status": "SOURCE_MEMBER_NOT_REVIEWED",
                    "validation": "NOT_RUN",
                }
            )
            continue
        data = data_files[name]
        headers = next(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        dataset = {
            "license": "CC-BY-4.0",
            "terms_url": DATA_TERMS,
            "url": "https://archive.ics.uci.edu/static/public/275/bike%2Bsharing%2Bdataset.zip",
            "doi": "10.24432/C5W894",
            "attribution": "Hadi Fanaee-T, Bike Sharing (2013), UCI.",
            "sha256": sha(data),
            "publisher_archive_sha256": BIKE_SHA,
            "publisher_member": name,
            "projection": "Original publisher CSV bytes.",
        }
        method_config = {"method": method}
        fingerprint = sha(encoded({"computation": method_config, "input_sha256": sha(data)}))
        row = {
            "task_id": f"task_zenodo_6317_{method}",
            "source_notebook_id": "6317",
            "notebook_sha256": NOTEBOOK_SHA,
            "source_revision": REVISION,
            "source_cell_sha256": provenance["source_cell_sha256"],
            "zenodo_record_ids": [],
            "source_code_license": provenance["source_code_license"],
            "dataset": dataset,
            "evidence_type": "REAL",
            "task_fingerprint": fingerprint,
            "normalized_scientific_method": method_config,
            "analysis_origin": provenance["analysis_origin"],
            "upstream_workflow": "NOT_RUN",
            "independent_model_solver": "NOT_RUN",
        }
        task_provenance = {**provenance, "input": dataset, "task_fingerprint": fingerprint}
        ending = (
            ""
            if "pred_results/result.json" in question
            else (
                f" Read {name} and write exactly the requested keys as a JSON array to "
                "pred_results/result.json."
            )
        )
        files = {
            member: data,
            "task_instruction.txt": (question + ending + "\n").encode(),
            "input_preview.txt": ("CSV columns: " + ", ".join(headers) + "\n").encode(),
            "LICENSE.source": notice,
            "computation.json": encoded(method_config),
            "provenance.json": encoded(task_provenance),
            "gold_program.py": pipeline.source_reference(module, member, method),
            "eval_script.py": (FACTORY / "evaluator.py").read_bytes(),
        }
        candidates.append(
            (row, files, member, method, Path(module.__file__).read_text(), oracle_basis)
        )
    return candidates, exclusions
