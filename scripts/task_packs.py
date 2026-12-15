"""Task packs: instruction and reference by one author, oracle by another.

A pack directory holds `tasks.py` (CASES, optional INPUTS, reference) and
`oracle.py` (oracle), written from the exported specification without access to
the reference. Published inputs reuse rights-reviewed bytes; authored inputs are
labelled SYNTHETIC. Every case is tied to a real code cell of a licensed notebook.

Commands: prepare-data, spec <pack>, selftest <pack>, check <pack>, queue <pack>.
"""

import argparse
import csv
import importlib.util
import io
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import audit_diversified_continuation as pipeline  # noqa: E402
from scripts.build_zenodo_task_handoff import FACTORY, ROOT, encoded, sha  # noqa: E402

PACKS = ROOT / "experiments/zenodo_task_handoff/packs"
DATA = ROOT / ".local/packs/data"
INPUTS_DIR = ROOT / ".local/packs/inputs"
PRODUCTION = ROOT / "deliverables/diversified-production"
ACQUIRED = ROOT / ".local/diversified-production-acquisition-01"
ACQUIRED_LICENSES = ROOT / ".local/packs/acquired-licenses"
PENGUINS_SHA = "f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93"
PENGUINS_LICENSE_SHA = "8e2c443dd9aea6fcd6c293dbf66935bd5ef502fc0ca9b466c773cf9316d5e04c"

# key -> (file name, anchor task holding the reviewed bytes, loader pattern in notebooks)
PUBLISHED = {
    "iris": (
        "observations.csv",
        "task_zenodo_3431_petal_width_gaussian_kde",
        r"sampledata\.iris|load_iris|load_dataset\(['\"]iris",
    ),
    "autompg": (
        "multivariate.csv",
        "task_zenodo_20445_least_absolute_deviations_line",
        r"sampledata\.autompg|autompg",
    ),
    "stocks": ("series.csv", "task_zenodo_999_parkinson_range_variance", r"sampledata\.stocks"),
    "airports": (
        "geographic.csv",
        "task_zenodo_20488_cyclic_and_feedforward_triads",
        r"sampledata\.airport|airport_routes|us_airports",
    ),
    "unemployment": (
        "panel.csv",
        "task_zenodo_20431_texas_jobless_concentration",
        r"sampledata\.unemployment",
    ),
    "les_mis": (
        "encounters.csv",
        "task_zenodo_20337_greedy_independent_representative_set",
        r"sampledata\.les_mis",
    ),
    "sst": ("panel.csv", "task_zenodo_986_thermal_exposure", r"sampledata\.sea_surface"),
    "penguins": ("penguins.csv", None, r"penguins"),
}


def latest():
    state = json.loads((PRODUCTION / "state.json").read_bytes())
    path = ROOT / state["latest_report"]
    report = json.loads(path.read_bytes())
    return path.parent / report["archive"]["union_zip"], report


def published_input(key, archive):
    """Return the bytes and rights record of a published dataset."""
    name, anchor, _ = PUBLISHED[key]
    if key == "penguins":
        data = (INPUTS_DIR / "penguins.csv").read_bytes()
        notice = (INPUTS_DIR / "penguins.LICENSE.md").read_bytes()
        if sha(data) != PENGUINS_SHA or sha(notice) != PENGUINS_LICENSE_SHA:
            raise ValueError("Pinned penguins bytes differ")
        base = "https://raw.githubusercontent.com/allisonhorst/palmerpenguins/v0.1.0/"
        return data, {
            "license": "CC0-1.0",
            "url": base + "inst/extdata/penguins.csv",
            "terms_url": base + "LICENSE.md",
            "license_receipt": {"sha256": PENGUINS_LICENSE_SHA},
            "attribution": "Horst, Hill and Gorman (2020), palmerpenguins. Missing values are NA.",
            "sha256": sha(data),
        }
    prior = json.loads(archive.read(f"matched_tasks/{anchor}/provenance.json"))
    data = archive.read(f"matched_tasks/{anchor}/benchmark/datasets/{name}")
    basis = prior["input"]
    if basis["license"] not in pipeline.DATA_TERMS or basis["sha256"] != sha(data):
        raise ValueError(f"Dataset rights record differs: {key}")
    return data, {**basis, "license_review": pipeline.DATA_TERMS[basis["license"]]}


def prepare_data():
    union, _ = latest()
    DATA.mkdir(parents=True, exist_ok=True)
    with ZipFile(union) as archive:
        for key in PUBLISHED:
            data, _ = published_input(key, archive)
            (DATA / f"{key}.csv").write_bytes(data)
            print(key, data.decode("utf-8-sig").splitlines()[0], len(data.splitlines()) - 1)


class Notebooks:
    def __init__(self):
        self.archive = ZipFile(pipeline.NOTEBOOKS)
        self.manifest = {str(x["id"]): x for x in json.loads(self.archive.read("manifest.json"))}
        receipt = ACQUIRED / "acquisition-receipt.json"
        for row in json.loads(receipt.read_bytes()) if receipt.exists() else []:
            notebook_id = str(row["notebook_id"])
            folder = ACQUIRED_LICENSES / row["repository"] / row["source_commit"]
            if notebook_id in self.manifest or not folder.is_dir() or not row.get("sha256"):
                continue  # Acquired notebooks need a licence file at the pinned commit.
            if (ACQUIRED / f"{notebook_id}.ipynb").is_file():
                self.manifest[notebook_id] = {
                    "repository": row["repository"],
                    "revision": row["source_commit"],
                    "acquired_sha256": row["sha256"],
                }

    def load(self, notebook_id):
        source = self.manifest[notebook_id]
        if "acquired_sha256" in source:
            blob = (ACQUIRED / f"{notebook_id}.ipynb").read_bytes()
            if sha(blob) != source["acquired_sha256"]:
                raise ValueError(f"Acquired notebook {notebook_id} differs from its receipt")
            folder = ACQUIRED_LICENSES / source["repository"] / source["revision"]
            notices = {f.name: f.read_text(errors="replace") for f in sorted(folder.iterdir())}
        else:
            blob = self.archive.read(f"notebooks/{notebook_id}.ipynb")
            root = f"code-licenses/{source['repository']}/{source['revision']}/"
            notices = {
                Path(n).name: self.archive.read(n).decode(errors="replace")
                for n in self.archive.namelist()
                if n.startswith(root) and not n.endswith("/")
            }
        if not notices:
            raise ValueError(f"Notebook {notebook_id} has no code licence notice")
        parsed = json.loads(blob)["cells"]
        cells = ["".join(c["source"]) for c in parsed if c["cell_type"] == "code"]
        return source, blob, notices, cells

    def users_of(self, key):
        pattern = re.compile(PUBLISHED[key][2])
        found = []
        for notebook_id in sorted(self.manifest, key=int):
            try:
                *_, cells = self.load(notebook_id)
            except (KeyError, ValueError):
                continue
            for index, cell in enumerate(cells):
                if pattern.search(cell):
                    found.append((notebook_id, index))
                    break
        return found


def load_pack(name):
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise ValueError("Invalid pack name")
    path = PACKS / name / "tasks.py"
    spec = importlib.util.spec_from_file_location(f"pack_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, path


def gold_source(path, member, method):
    source = path.read_text()
    return (
        source
        + f"""

if __name__ == "__main__":
    import csv
    import json
    from pathlib import Path

    with Path({member!r}).open(encoding="utf-8-sig", newline="") as stream:
        answer = reference({method!r}, list(csv.DictReader(stream)))
    output = Path("pred_results/result.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(answer, allow_nan=False) + "\\n", encoding="utf-8")
"""
    ).encode()


def candidates(name, baseline):
    """Build pipeline candidates for a pack, assigning notebooks under the 10-task cap."""
    module, path = load_pack(name)
    oracle_code = (PACKS / name / "oracle.py").read_text()
    notebooks = Notebooks()
    used_id = Counter(str(r["source_notebook_id"]) for r in baseline)
    used_hash = Counter(r.get("notebook_sha256") for r in baseline)
    users, generated, excluded = {}, [], []
    union, _ = latest()
    with ZipFile(union) as archive:
        for method, case in module.CASES.items():
            try:
                key = case["data"]
                if key == "synthetic":
                    notebook_id, cell = str(case["notebook"]), int(case["cell"])
                else:
                    if key not in users:
                        users[key] = notebooks.users_of(key)
                    free = [
                        (used_id[i], i, c)
                        for i, c in users[key]
                        if max(used_id[i], used_hash[sha(notebooks.load(i)[1])]) < 10
                    ]
                    if not free:
                        raise ValueError(f"No notebook slot left for dataset {key}")
                    _, notebook_id, cell = min(free)
                source, blob, notices, cells = notebooks.load(notebook_id)
                digest = sha(blob)
                if max(used_id[notebook_id], used_hash[digest]) >= 10:
                    raise ValueError("Notebook cap reached")
                if key == "synthetic":
                    filename = "input.csv"
                    data = module.INPUTS[case["input"]].encode()
                    dataset = {
                        "license": "SYNTHETIC",
                        "attribution": "Synthetic input authored for this task.",
                        "sha256": sha(data),
                    }
                    evidence, origin = "SYNTHETIC", "NEW_SYNTHETIC_ANALYSIS_OF_NOTEBOOK_TOPIC"
                else:
                    filename = PUBLISHED[key][0]
                    data, dataset = published_input(key, archive)
                    evidence, origin = "REAL", "NEW_ANALYSIS_OF_PUBLISHED_DATA"
                member = f"benchmark/datasets/{filename}"
                computation = {"method": method}
                fingerprint = sha(encoded({"computation": computation, "input_sha256": sha(data)}))
                cell_hash = {f"code-{cell}": sha(cells[cell].encode())}
                provenance = {
                    "source_notebook_id": notebook_id,
                    "source_revision": source["revision"],
                    "source_repository": source["repository"],
                    "notebook_sha256": digest,
                    "source_cell_sha256": cell_hash,
                    "source_code_notices": notices,
                    "input": dataset,
                    "analysis_origin": origin,
                    "task_fingerprint": fingerprint,
                    "oracle_authorship": "SEPARATE_AGENT_FROM_SPECIFICATION_ONLY",
                }
                question = case["question"].strip()
                header = data.decode("utf-8-sig").splitlines()[0]
                files = {
                    member: data,
                    "task_instruction.txt": (
                        f"{question} Read {filename} and write a JSON array of objects with "
                        "exactly the requested keys to pred_results/result.json.\n"
                    ).encode(),
                    "input_preview.txt": f"CSV columns: {header}\n".encode(),
                    "computation.json": encoded(computation),
                    "provenance.json": encoded(provenance),
                    "gold_program.py": gold_source(path, member, method),
                    "eval_script.py": (FACTORY / "evaluator.py").read_bytes(),
                }
                row = {
                    "task_id": f"task_zenodo_{notebook_id}_{method}",
                    "source_notebook_id": notebook_id,
                    "notebook_sha256": digest,
                    "source_revision": source["revision"],
                    "source_cell_sha256": cell_hash,
                    "zenodo_record_ids": [],
                    "dataset": dataset,
                    "evidence_type": evidence,
                    "task_fingerprint": fingerprint,
                    "normalized_scientific_method": computation,
                    "analysis_origin": origin,
                    "upstream_workflow": "NOT_RUN",
                    "independent_model_solver": "NOT_RUN",
                }
                used_id[notebook_id] += 1
                used_hash[digest] += 1
                basis = "Written by a separate agent from the instruction, without the reference."
                generated.append((row, files, member, method, oracle_code, basis))
            except (KeyError, ValueError, IndexError, TypeError) as error:
                excluded.append(
                    {
                        "task_id": f"task_pack_{name}_{method}",
                        "status": "SOURCE_CHECK_FAILED",
                        "reason": f"{type(error).__name__}: {error}",
                        "validation": "NOT_RUN",
                    }
                )
    return generated, excluded


def specification(name):
    module, _ = load_pack(name)
    folder = PACKS / name
    out = {}
    for method, case in module.CASES.items():
        out[method] = {"data": case["data"], "question": case["question"]}
        if case["data"] == "synthetic":
            out[method]["input_csv"] = module.INPUTS[case["input"]]
        else:
            out[method]["input_file"] = f".local/packs/data/{case['data']}.csv"
    (folder / "spec.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"{name}: {len(out)} specifications")


def selftest(name):
    """Run each reference on its data in this interpreter and validate the output shape."""
    module, _ = load_pack(name)
    failures = 0
    for method, case in module.CASES.items():
        try:
            if case["data"] == "synthetic":
                text = module.INPUTS[case["input"]]
            else:
                text = (DATA / f"{case['data']}.csv").read_text(encoding="utf-8-sig")
            answer = module.reference(method, list(csv.DictReader(io.StringIO(text))))
            json.dumps(answer, allow_nan=False)
            if not answer or not all(isinstance(row, dict) and row for row in answer):
                raise ValueError("Output must be a non-empty list of non-empty objects")
        except Exception as error:  # report every case
            failures += 1
            print("FAIL", method, type(error).__name__, error)
    print(f"{name}: {len(module.CASES)} cases, {failures} failures")


def check(name, workers=6):
    """Dry-run the Docker validation without changing production state."""
    _, report = latest()
    generated, excluded = candidates(name, report["tasks"])
    results = {item["task_id"]: item["status"] + " " + item["reason"] for item in excluded}
    with ThreadPoolExecutor(workers) as pool:
        for case, (accepted, rejected) in zip(
            generated, pool.map(pipeline.validate, generated), strict=True
        ):
            if accepted:
                results[case[3]] = "OK"
                continue
            run = rejected["validation_receipt"]["runs"][0]
            bad = [k for k, v in run.get("controls", {}).items() if not v]
            results[case[3]] = f"{run.get('status')} {bad} {str(run.get('reason', ''))[-300:]}"
    (PACKS / name / "check.json").write_text(json.dumps(results, indent=1) + "\n")
    for method, outcome in results.items():
        if outcome != "OK":
            print("FAIL", method, outcome)
    print(f"{name}: {sum(v == 'OK' for v in results.values())}/{len(results)} OK")


def enqueue(name):
    """Write the reviewed wave module and append it to the production queue."""
    if (PACKS / name / "NOT_VALIDATED.md").exists():
        raise ValueError(f"{name} is marked NOT_VALIDATED and cannot be queued")
    module, _ = load_pack(name)
    outcomes = json.loads((PACKS / name / "check.json").read_bytes())
    rejected_file = PACKS / name / "rejected.json"
    rejected = json.loads(rejected_file.read_bytes()) if rejected_file.exists() else {}
    kept = [m for m in module.CASES if outcomes.get(m) == "OK" and m not in rejected]
    if not kept:
        print(f"{name}: nothing to queue")
        return
    diversity = {m: module.CASES[m].get("why", "Reviewed distinct method.") for m in kept}
    wave = ROOT / f"experiments/zenodo_task_handoff/continuation_pack_{name}.py"
    wave.write_text(
        f'"""Reviewed cases of task pack {name}."""\n\n'
        f'INPUT_SOURCE = "pack"\nPACK = {name!r}\n'
        f"KEPT = {kept!r}\nDIVERSITY = {diversity!r}\n"
        "CASES = dict.fromkeys(KEPT)\n"
    )
    queue = PRODUCTION / "queue.json"
    data = json.loads(queue.read_bytes())
    wave_id = f"pack-{name.replace('_', '-')}"
    if all(item["id"] != wave_id for item in data["waves"]):
        data["waves"].append({"id": wave_id, "modules": [f"continuation_pack_{name}"]})
        queue.write_text(json.dumps(data, indent=2) + "\n")
    print(f"{name}: queued {len(kept)} cases, {len(module.CASES) - len(kept)} left out")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare-data", "spec", "selftest", "check", "queue"])
    parser.add_argument("packs", nargs="*")
    args = parser.parse_args()
    if args.command == "prepare-data":
        prepare_data()
        return
    action = {"spec": specification, "selftest": selftest, "check": check, "queue": enqueue}
    for name in args.packs:
        action[args.command](name)


if __name__ == "__main__":
    main()
