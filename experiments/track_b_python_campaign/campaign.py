"""Screen the Zenodo Python cohorts and replay reviewed sources offline."""

import argparse
import ast
import base64
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PILOT = HERE.parent / "track_b_python_recovery"
sys.path[:0] = [str(PILOT), str(HERE.parent / "track_b_recovery_estimate")]
from cohort import COHORT, PROTOCOL  # noqa: E402
from replay import docker, isolated_run  # noqa: E402

RAW = ROOT / "data/raw/track-b-python-campaign"
PILOT_RAW = ROOT / "data/raw/track-b-python-20261203"
IMAGE = "sna-track-b-python-recovery:compat-20261203"
EXTENDED_IMAGE = "sna-track-b-python-recovery:campaign-20261203"
SCIENTIFIC_IMAGE = "sna-track-b-python-recovery:scientific-20261203"
IMAGES = {
    IMAGE: "sha256:1d6ee8820b5c473da505b7d376347b6e2e03654a234a99adb4ab217bf83e7d86",
    EXTENDED_IMAGE: "sha256:4d98846c5872ad4c04d54b9798d0d0d406c2b6db2015778d77f2b0650c264655",
    SCIENTIFIC_IMAGE: "sha256:9963420192d9ff219290bfeacb6176df2b28138990b2dcbe4d9a63361b4a4d7f",
}
SCOPE = {
    "pyviz/holoviews": ("examples/reference/", "examples/gallery/", "examples/user_guide/",
                        "examples/getting_started/", "doc/Homepage.ipynb"),
    "holoviz/panel": ("examples/reference/", "examples/gallery/", "examples/user_guide/"),
    "jupyter-widgets/ipywidgets": ("docs/source/examples/",),
    "mwaskom/seaborn": ("doc/_docstrings/", "doc/_tutorial/"),
    "voila-dashboards/voila": ("notebooks/",),
    "udacity/deep-learning": ("linear-regression/", "gradient-descent/"),
    "konstantinweise/pygpc": ("doc/auto_", "doc/_build/"),
    "ctn-waterloo/nengo": ("docs/examples/",),
    "twosigma/beakerx": ("doc/python/",),
    "SeldonIO/alibi": ("doc/source/examples/",),
    "zkbt/chromatic": ("docs/",),
    "martibosch/pylandstats-notebooks": ("notebooks/",),
    "jupyter/notebook": ("docs/source/examples/", "binder/example.ipynb"),
    "ray-project/ray": ("doc/source/",),
    "quantumlib/OpenFermion": ("docs/tutorials/", "docs/fqe/"),
    "quantumlib/Cirq": ("examples/", "cirq-web/circuit_example.ipynb"),
    "google/jax": ("docs/notebooks/", "docs/autodidax.ipynb"),
    "flaport/fdtd": ("examples/",),
    "deepcharles/ruptures": ("docs/examples/", "docs/getting-started/"),
    "ContinuumIO/Bokeh": ("examples/models/", "examples/output/"),
    "jupyter/docker-stacks": ("tests/minimal-notebook/",),
    "robertmartin8/PyPortfolioOpt": ("cookbook/",),
    "spacetelescope/jwst": ("jwst/associations/", "jwst/pipeline/"),
    "interpretml/interpret": ("docs/interpret_docs/", "examples/python/"),
    "pastas/pastas": ("doc/examples/", "doc/userguide/"),
    "RobertRosenbaum/PredictiveCodingVsBackProp": ("SimpleExample.ipynb",),
    "google-research/google-research": (
        "action_angle_networks/", "adaptive_prediction/rigid_body_adaptive_prediction.ipynb",
        "blur/colab/", "correlated_compression/", "dimensions_of_motion/",
        "gumbel_max_causal_gadgets/", "offline_online_bandits/MAB/", "robust_loss/",
        "sobolev/examples/", "sparse_soft_topk/examples/", "understanding_convolutions_on_graphs/",
    ),
    "deepmind/deepmind-research": ("causal_reasoning/",),
}
BLOCKED_PATH = re.compile(
    r"(?i)(?:upload|camera|webcam|viewer|credentials|chat|query.string|terminal|"
    r"pyodide|developer|sanitizer|javascript|live|streamz|download|proxy|auth)"
)
BASE_MODULES = frozenset("""
    abc array ast asyncio base64 bokeh collections colorcet colorsys copy dataclasses datetime
    decimal
    enum functools fractions glob hashlib heapq holoviews html inspect io IPython itertools
    ipywidgets json logging math matplotlib mpl_toolkits networkx numbers numpy operator pandas
    panel
    param pathlib PIL pprint random re scipy sklearn statistics string sympy textwrap time
    tornado tqdm traitlets typing unicodedata warnings weakref yaml
""".split())
EXTENDED_MODULES = BASE_MODULES | {
    "bokeh_sampledata", "hvplot", "jupyter_bokeh", "plotly", "seaborn", "xarray",
}
SCIENTIFIC_MODULES = EXTENDED_MODULES | {
    "altair", "bqplot", "fdtd", "interpret", "numba", "pastas", "ruptures", "vega_datasets",
}
VARIANTS = {
    "base": IMAGE, "extended": EXTENDED_IMAGE, "offline-inputs": EXTENDED_IMAGE,
    "compatibility": EXTENDED_IMAGE, "scientific": SCIENTIFIC_IMAGE,
    "repaired-inputs": SCIENTIFIC_IMAGE,
    "timeout-retry": SCIENTIFIC_IMAGE,
    "partial": SCIENTIFIC_IMAGE,
    "panel-api": SCIENTIFIC_IMAGE,
}
DATA_VARIANTS = {"offline-inputs", "compatibility", "scientific", "repaired-inputs",
                 "timeout-retry", "partial"}
BLOCKED_NAMES = frozenset("""
    __builtins__ __import__ breakpoint compile connect eval exec gethostbyname
    javascriptdisplay load_extension open_connection popen run_cell_magic run_cell
    run_code run_line_magic run_module run_path set_trace shell socket system urlopen
    urlretrieve
""".split())
ALLOWED_DUNDERS = {"__all__", "__doc__", "__init__", "__name__", "__version__"}
ALLOWED_MAGICS = {
    ("matplotlib", "inline"), ("matplotlib", "notebook"), ("matplotlib", "widget"),
    ("load_ext", "holoviews.ipython"),
}
SEABORN_DATASET = re.compile(r"""\bload_dataset\(\s*['"]([a-z_]+)['"]""")
SEABORN_CSV_URL = re.compile(
    r"https://raw\.githubusercontent\.com/mwaskom/seaborn-data/master/([a-z_]+)\.csv"
)
PANEL_COMPATIBILITY = {
    867: ("pn.widgets.Ace(", "pn.widgets.CodeEditor("),
    917: ("background='WhiteSmoke'", "styles={'background': 'WhiteSmoke'}"),
    925: ("title='Price', data=data", "name='Price', data=data"),
}
PANEL_STYLES = {
    917: (("background='WhiteSmoke'", "styles={'background': 'WhiteSmoke'}"),
          ("background='lightgray'", "styles={'background': 'lightgray'}")),
    963: tuple((f'{{"background": "{color}"}}', f'{{"styles": {{"background": "{color}"}}}}')
               for color in ("#fac400", "#07d900", "#00c0d9")),
}


def verified_inputs(cells):
    receipt = HERE / "local-inputs.json"
    if not receipt.exists():
        return {}, {}
    records = json.loads(receipt.read_text())
    requested = {
        name for cell in cells for expression in (SEABORN_DATASET, SEABORN_CSV_URL)
        for name in expression.findall(cell["source"])
    }
    files, inputs = {}, {}
    for name in sorted(requested & records.keys()):
        entry = records[name]
        content = (RAW / "inputs" / "seaborn" / f"{name}.csv").read_bytes()
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("Example input differs from the recorded file")
        files[f"{name}.csv"] = base64.b64encode(content).decode("ascii")
        inputs[name] = entry["sha256"]
    return files, inputs


def input_repair_candidate(cells):
    repaired = {"flights", "anscombe", "geyser"}
    return any(
        SEABORN_CSV_URL.search(cell["source"])
        or repaired.intersection(SEABORN_DATASET.findall(cell["source"]))
        for cell in cells
    )


def replace_local_paths(cells, inputs):
    def local_path(match):
        name = match[1]
        return f"/tmp/seaborn-data/{name}.csv" if name in inputs else match[0]

    return [{**cell, "source": SEABORN_CSV_URL.sub(local_path, cell["source"])} for cell in cells]


def dump(path, content, *, compact=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(content, stream, ensure_ascii=False, indent=None if compact else 2,
                  separators=(",", ":") if compact else None, allow_nan=False)
        stream.write("\n")
    temporary.replace(path)


def previous_outcomes():
    evidence = defaultdict(list)
    for filename, status in (
        ("whole-results.json", "PASSED_HEADLESS_TWICE"),
        ("results.json", "VALIDATED_CALCULATION"),
    ):
        for row in json.loads((PILOT / filename).read_text())["cases"]:
            if row["status"] == status:
                evidence[row["id"]].append(status)
    return evidence


def reviewed_licenses():
    paths = (
        (PILOT / "acquisition.json", PILOT_RAW),
        (PILOT / "visual-acquisition.json", PILOT_RAW),
        (HERE / "source-licenses.json", RAW / "sources"),
    )
    verified = {}
    for path, directory in paths:
        if not path.exists():
            continue
        for receipt in json.loads(path.read_text()):
            repository, revision = receipt["repository"], receipt["revision"]
            if repository not in SCOPE:
                continue
            for entry in receipt["files"]:
                if entry["path"] != receipt["license_path"] or entry["status"] != "PINNED_VERIFIED":
                    continue
                source = directory / repository / revision / entry["path"]
                if not source.is_file():
                    continue
                digest = hashlib.sha256(source.read_bytes()).hexdigest()
                if digest == entry["sha256"]:
                    verified[repository, revision] = {
                        "path": entry["path"], "sha256": entry["sha256"], "url": entry["url"],
                    }
    return verified


def magic(node):
    if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
        return None
    call = node.value
    method = call.func
    if not (
        isinstance(method, ast.Attribute) and method.attr == "run_line_magic"
        and isinstance(method.value, ast.Call) and isinstance(method.value.func, ast.Name)
        and method.value.func.id == "get_ipython"
        and not method.value.args and not method.value.keywords and not call.keywords
        and len(call.args) == 2 and all(isinstance(arg, ast.Constant) for arg in call.args)
        and all(isinstance(arg.value, str) for arg in call.args)
    ):
        return None
    return tuple(arg.value for arg in call.args)


def review_cells(
    rows, allowed, *, approved_magics=ALLOWED_MAGICS, max_cells=75, max_source_bytes=128_000,
):
    cells, omitted, modules, changed = [], [], set(), []
    if len(rows) > max_cells or sum(len(source or "") for _, source in rows) > max_source_bytes:
        return {"screen": "NOT_RUN_SOURCE_BUDGET"}
    for index, archived_source in rows:
        source = archived_source or ""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return {"screen": "NOT_RUN_UNSUPPORTED_SYNTAX", "blocked_cell": index}
        if not tree.body:
            continue
        if all((command := magic(node)) and command[0] == "pip"
               and re.fullmatch(r"install [-.a-zA-Z0-9 _=<>]+", command[1]) for node in tree.body):
            omitted.append(index)
            continue
        approved = {id(node.value) for node in tree.body if magic(node) in approved_magics}
        display_magics = [statement for statement in tree.body
                          if magic(statement) in {("matplotlib", "notebook"),
                                                  ("matplotlib", "widget")}]
        guarded_nodes = ast.Module(body=[node for node in tree.body
                                         if not isinstance(node, ast.Expr)
                                         or id(node.value) not in approved], type_ignores=[])
        for node in ast.walk(guarded_nodes):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.add((node.module or "").split(".")[0] if not node.level else "<relative>")
            elif isinstance(node, ast.Name) and node.id == "get_ipython":
                return {"screen": "NOT_RUN_UNSUPPORTED_MAGIC", "blocked_cell": index}
            elif isinstance(node, (ast.Name, ast.Attribute)):
                name = node.id if isinstance(node, ast.Name) else node.attr
                if name.lower() in BLOCKED_NAMES or (
                    name.startswith("__") and name not in ALLOWED_DUNDERS
                ):
                    return {"screen": "NOT_RUN_SOURCE_REVIEW", "blocked_cell": index}
        if display_magics:
            for statement in display_magics:
                statement.value.args[1].value = "inline"
            source = ast.unparse(tree)
            changed.append(index)
        cells.append({"index": index, "source": source})
    if not cells:
        return {"screen": "NOT_RUN_NO_EXECUTABLE_CODE"}
    missing = sorted(modules - allowed)
    return {
        "screen": "NOT_RUN_DEPENDENCY" if missing else "QUEUED",
        "missing_modules": missing, "modules": sorted(modules),
        "omitted_install_cells": omitted, "display_mode_cells": changed, "cells": cells,
    }


def screen():
    database = ROOT / "data/raw/db.sqlite"
    if any(database.with_name(database.name + ext).exists() for ext in ("-journal", "-wal")):
        raise ValueError("Expected an immutable corpus export")
    with database.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != PROTOCOL["database_sha256"]:
            raise ValueError("Unexpected corpus SHA-256")
    licenses = reviewed_licenses()
    previous = previous_outcomes()
    source_rows = defaultdict(list)
    with sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True) as database:
        database.row_factory = sqlite3.Row
        rows = database.execute(COHORT + """
            SELECT id, path, repository, revision, cohort, code_cells,
                   sha1_source, language_version
            FROM source WHERE cohort IS NOT NULL ORDER BY id
        """).fetchall()
        totals = Counter(row["cohort"] for row in rows)
        if totals != {"missing_cell_numbers": 3516, "version_filter": 1008} or len(
            {row["id"] for row in rows}
        ) != 4524:
            raise ValueError("Unexpected Zenodo cohort population")
        selected = {
            row["id"] for row in rows if row["code_cells"] and
            (row["repository"], row["revision"]) in licenses
            and row["path"].startswith(SCOPE[row["repository"]])
            and not BLOCKED_PATH.search(row["path"])
        }
        placeholders = ",".join("?" for _ in selected)
        for notebook, index, source in database.execute(f"""
            SELECT notebook_id, "index", source FROM cells
            WHERE notebook_id IN ({placeholders}) AND cell_type = 'code'
            ORDER BY notebook_id, "index"
        """, sorted(selected)):
            source_rows[notebook].append((index, source))
    registry, queue = [], {}
    for row in rows:
        record = dict(row)
        notebook = record["id"]
        if notebook in previous:
            record["prior_recovery"] = previous[notebook]
        if record["code_cells"] == 0:
            record["screen"] = "NOT_RUN_NO_CODE_CELLS"
        elif notebook not in selected:
            record["screen"] = "NOT_RUN_SOURCE_OR_LICENSE_REVIEW"
        elif len(source_rows[notebook]) != record["code_cells"]:
            record["screen"] = "NOT_RUN_INCOMPLETE_ARCHIVED_SOURCE"
        else:
            record["code_license"] = licenses[record["repository"], record["revision"]]
            review = review_cells(source_rows[notebook], SCIENTIFIC_MODULES)
            cells = review.pop("cells", [])
            record.update(review)
            if cells:
                record["archive_code_sha256"] = hashlib.sha256(
                    json.dumps(source_rows[notebook], ensure_ascii=False).encode()
                ).hexdigest()
                record["selected_code_cells"] = len(cells)
            if record["screen"] == "QUEUED":
                imports = set(review["modules"])
                if imports - EXTENDED_MODULES:
                    record["minimum_environment"] = "scientific"
                elif imports - BASE_MODULES:
                    record["minimum_environment"] = "extended"
                else:
                    record["minimum_environment"] = "base"
                queue[str(notebook)] = cells
        registry.append(record)
    # Every run has a previously screened source and a recorded license receipt.
    dump(RAW / "queue.json", queue, compact=True)
    dump(HERE / "registry.json", {
        "database_sha256": PROTOCOL["database_sha256"],
        "evidence_type": "ARCHIVED_CELL_RECONSTRUCTION",
        "cohorts": totals,
        "screening": Counter(row["screen"] for row in registry),
        "cases": registry,
    }, compact=True)
    print(Counter(row["screen"] for row in registry))
    print(Counter((row["repository"], row["minimum_environment"]) for row in registry
                  if row["screen"] == "QUEUED"))


def complete(result, cells):
    return result["status"] == "EXECUTED" and not result["errors"] and (
        result["executed_cells"] == [cell["index"] for cell in cells]
    )


def majority(executed, cells):
    return len(executed) >= 2 and len(executed) * 2 > len(cells)


def attempt(
    row, cells, image, label, *, output_root=RAW, reviewed_changes=(), local_data=None,
    cell_seconds=None, container_seconds=None, runtime_limits=None,
):
    notebook = row["id"]
    destination = output_root / "attempts" / label / f"{notebook}.json"
    if destination.exists():
        return
    changes = list(reviewed_changes)
    replacements = {
        "compatibility": (PANEL_COMPATIBILITY.get(notebook),),
        "panel-api": PANEL_STYLES.get(notebook, ()),
    }
    for old, new in replacements.get(label, ()):
        if not any(old in cell["source"] for cell in cells):
            raise ValueError("Expected the reviewed compatibility change")
        changes.append({"archived": old, "replacement": new})
        cells = [{**cell, "source": cell["source"].replace(old, new)} for cell in cells]
    files, input_hashes = verified_inputs(cells) if label in DATA_VARIANTS else ({}, {})
    if label in {"scientific", "repaired-inputs", "timeout-retry", "partial"}:
        updated = replace_local_paths(cells, input_hashes)
        if updated != cells:
            changes.append({"input_route": "Pinned CSV from local cache"})
            cells = updated
    worker = (PILOT / "headless.py").read_text()
    if files:
        worker += (HERE / "offline_inputs.py").read_text()
    extra_files = {}
    if local_data:
        worker += (HERE / "local_data.py").read_text()
        for name, content in local_data.items():
            extra_files[name] = base64.b64encode(content).decode("ascii")
            input_hashes[name] = hashlib.sha256(content).hexdigest()
    seconds = cell_seconds if cell_seconds is not None else (24 if label == "timeout-retry" else 12)
    payload = {
        "mode": "repair",
        "inputs": {"cells": cells, "files": files, "local_data": extra_files, "cell_seconds": seconds,
                   "allow_errors": label == "partial"},
        "source": worker,
    }
    limits = dict(runtime_limits or {})
    if container_seconds is not None:
        limits["container_seconds"] = container_seconds
    first = isolated_run(image, payload, **limits)
    runs = [first]
    if complete(first, cells) or (
        label == "partial" and first["status"] == "EXECUTED"
        and majority(first["executed_cells"], cells)
    ):
        runs.append(isolated_run(image, payload, **limits))
    passed = len(runs) == 2 and all(complete(run, cells) for run in runs)
    shared_cells = set.intersection(*(set(run.get("executed_cells", [])) for run in runs))
    partial = label == "partial" and len(runs) == 2 and (
        all(run["status"] == "EXECUTED" for run in runs) and majority(shared_cells, cells)
    )
    status = "UNRESOLVED_HEADLESS"
    if passed:
        status = "PASSED_HEADLESS_TWICE"
    elif partial:
        status = "PARTIAL_HEADLESS_TWICE"
    output = {
        "id": notebook, "image": image, "evidence_type": "ARCHIVED_CELL_RECONSTRUCTION",
        "archive_code_sha256": row["archive_code_sha256"], "code_license": row["code_license"],
        "execution_input_sha256": hashlib.sha256(json.dumps(cells).encode()).hexdigest(),
        "dataset_sha256": input_hashes,
        "compatibility_changes": changes,
        "cell_seconds": seconds,
        **limits,
        "status": status,
        "selected_code_cells": len(cells),
        "passed_in_all_attempts": sorted(shared_cells),
        "runs": runs,
    }
    if passed:
        dump(output_root / "recovered-code" / label / f"{notebook}.json", cells, compact=True)
    dump(destination, output, compact=True)
    messages = [run.get("errors") or run["status"] for run in runs]
    print(notebook, status, messages, flush=True)


def run(args):
    variant = args.variant
    tag = VARIANTS[variant]
    image = docker("image", "inspect", "--format", "{{.Id}}", tag).strip()
    if image != IMAGES[tag]:
        raise ValueError(f"Unexpected local image ID for {tag}: {image}")
    rows = json.loads((HERE / "registry.json").read_text())["cases"]
    queue = json.loads((RAW / "queue.json").read_text())
    selected = []
    for row in rows:
        notebook = row["id"]
        if str(notebook) not in queue or "PASSED_HEADLESS_TWICE" in row.get("prior_recovery", []):
            continue
        if variant == "compatibility" and notebook not in PANEL_COMPATIBILITY:
            continue
        if variant == "panel-api" and notebook not in PANEL_STYLES:
            continue
        if variant == "repaired-inputs" and not input_repair_candidate(queue[str(notebook)]):
            continue
        if row["minimum_environment"] == "extended" and variant == "base":
            continue
        if row["minimum_environment"] == "scientific" and tag != SCIENTIFIC_IMAGE:
            continue
        if args.repository and row["repository"] not in args.repository:
            continue
        if args.minimum_environment and row["minimum_environment"] != args.minimum_environment:
            continue
        if (RAW / "attempts" / variant / f"{notebook}.json").exists():
            continue
        previous_files = (RAW / "attempts" / label / f"{notebook}.json" for label in VARIANTS)
        previous = [json.loads(file.read_text()) for file in previous_files if file.exists()]
        if args.pending_only and previous:
            continue
        if variant == "partial" and not previous:
            continue
        if any(trial["status"] == "PASSED_HEADLESS_TWICE" for trial in previous):
            continue
        if variant == "timeout-retry" and not any(
            run["status"] in {"CellTimeoutError", "CONTAINER_TIMEOUT"}
            for trial in previous for run in trial["runs"]
        ):
            continue
        selected.append(row)
    deadline = time.monotonic() + 360
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for offset in range(0, min(len(selected), args.limit), args.jobs):
            if time.monotonic() > deadline:
                print("Batch paused at the checkpoint deadline.", flush=True)
                break
            batch = selected[offset:min(offset + args.jobs, args.limit)]
            jobs = [pool.submit(attempt, row, queue[str(row["id"])], image, variant)
                    for row in batch]
            for job in jobs:
                job.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("screen")
    runner = commands.add_parser("run")
    runner.add_argument("--variant", default="base", choices=VARIANTS)
    runner.add_argument("--repository", action="append")
    runner.add_argument("--minimum-environment", choices=("base", "extended", "scientific"))
    runner.add_argument("--pending-only", action="store_true")
    runner.add_argument("--limit", type=int, default=36)
    runner.add_argument("--jobs", type=int, choices=range(1, 9), default=6)
    args = parser.parse_args()
    if args.command == "screen":
        screen()
    else:
        run(args)


if __name__ == "__main__":
    main()
