"""Build the transferable handoff: solver inputs, private curator data, kit, ledgers."""

import argparse
import csv
import glob
import hashlib
import io
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.method_overlap import EQUIVALENT, REVIEWED_RELATIONS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION = ROOT / "deliverables/diversified-production"
OFFICIAL = "deliverables/diversified-continuation-wave4-20261210"
SECRET = re.compile(
    rb"(sk-[A-Za-z0-9_-]{24,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    rb"|hf_[A-Za-z]{30,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}"
    rb"|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[abp]-[0-9A-Za-z-]{20,})"
)
# Generic markers of personal data. Add site-specific ones with SNA_PERSONAL_PATTERN.
PERSONAL = re.compile(
    rb"(/home/(?!jovyan/)[a-z_][a-z0-9_-]*/|/mnt/[a-z]/Users/"
    rb"|[A-Za-z0-9._%+-]+@(?:gmail|outlook|hotmail|yahoo)\.[a-z]{2,})"
    + (
        b"|" + os.environ["SNA_PERSONAL_PATTERN"].encode()
        if os.environ.get("SNA_PERSONAL_PATTERN")
        else b""
    )
)
REQUIREMENTS = """astropy==6.1.7
biopython==1.84
matplotlib==3.9.4
networkx==3.4.2
numpy==2.1.3
pandas==2.2.3
patsy==1.0.3
scikit-image==0.24.0
scikit-learn==1.5.2
scipy==1.14.1
statsmodels==0.14.4
sympy==1.13.3
"""
DOCKERFILE = """FROM python:3.12-slim
COPY requirements-sci.txt /tmp/requirements-sci.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements-sci.txt
ENV MPLBACKEND=Agg
"""


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def dumps(value):
    return (json.dumps(value, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode()


def read_tasks(path):
    tasks = defaultdict(dict)
    with ZipFile(path) as archive:
        for name in archive.namelist():
            parts = name.split("/", 2)
            if parts[0] == "matched_tasks" and len(parts) == 3 and not name.endswith("/"):
                tasks[parts[1]][parts[2]] = archive.read(name)
    return dict(tasks)


def historical_labels():
    """Collect REAL/SYNTHETIC labels that earlier reports recorded per task."""
    found = defaultdict(dict)

    def walk(value, source):
        if isinstance(value, dict):
            task, label = value.get("task_id"), value.get("evidence_type")
            if task and label in ("REAL", "SYNTHETIC"):
                found[task].setdefault(label, source)
            for item in value.values():
                walk(item, source)
        elif isinstance(value, list):
            for item in value:
                walk(item, source)

    for name in sorted(glob.glob(str(ROOT / "deliverables/**/*.json"), recursive=True)):
        path = Path(name)
        if "handoff-antonio" in name or path.stat().st_size > 20_000_000:
            continue
        try:
            walk(json.loads(path.read_bytes()), str(path.relative_to(ROOT)))
        except (ValueError, UnicodeDecodeError):
            continue
    return found


def scan(label, blob, findings):
    if SECRET.search(blob):
        findings["secret"].append(label)
    if PERSONAL.search(blob):
        findings["personal_path"].append(label)
    if label.endswith(".zip"):
        with ZipFile(io.BytesIO(blob)) as archive:
            for member in archive.namelist():
                scan(f"{label}!{member}", archive.read(member), findings)


def family_of(task, files, programs):
    spec = json.loads(files["computation.json"]) if "computation.json" in files else {}
    if "group" in spec and "method" not in spec:
        return "GROUPBY_AGGREGATION"
    if programs[sha(files["gold_program.py"])] >= 10:
        return "NAMED_METHOD_SHARED_DISPATCHER"
    return "NAMED_METHOD"


def build(output, ledger_dirs):
    state = json.loads((PRODUCTION / "state.json").read_bytes())
    report_path = ROOT / state["latest_report"]
    report = json.loads(report_path.read_bytes())
    union_path = report_path.parent / report["archive"]["union_zip"]
    union = union_path.read_bytes()
    if sha(union) != state["latest_union_sha256"]:
        raise ValueError("Latest union differs from the production state")
    tasks = read_tasks(union_path)
    rows = {row["task_id"]: row for row in report["tasks"]}
    if set(rows) != set(tasks) or len(rows) != state["total_after_union"]:
        raise ValueError("Union inventory differs from its report")

    reexecution, gold = {}, {}
    for directory in ledger_dirs:
        ledger = json.loads((directory / "reexecution-ledger.json").read_bytes())
        for row in ledger["rows"]:
            reexecution[row["task_id"]] = {**row, "image": ledger["image"]}
        with ZipFile(directory / "reexecuted-gold-outputs.PRIVATE.zip") as bundle:
            for name in bundle.namelist():
                gold[name] = bundle.read(name)

    output.mkdir(parents=True)
    history = historical_labels()
    programs = Counter(sha(files["gold_program.py"]) for files in tasks.values())
    evaluator = (ROOT / "scripts/tolerant_evaluator.py").read_bytes()
    opaque = {
        task: f"task_{number:04d}"
        for number, task in enumerate(sorted(tasks, key=lambda name: sha(name.encode())), 1)
    }
    attribution = json.loads(ZipFile(union_path).read("ATTRIBUTION.json"))

    solver_path = output / "solver-inputs.zip"
    public_attribution = {}
    with ZipFile(solver_path, "w", ZIP_DEFLATED) as solver:
        for task, files in sorted(tasks.items(), key=lambda item: opaque[item[0]]):
            prefix = f"tasks/{opaque[task]}/"
            solver.writestr(prefix + "task_instruction.txt", files["task_instruction.txt"])
            solver.writestr(prefix + "input_preview.txt", files["input_preview.txt"])
            for name, blob in sorted(files.items()):
                if name.startswith("benchmark/datasets/"):
                    solver.writestr(prefix + "datasets/" + name.split("/", 2)[2], blob)
            entry = attribution.get(task, {})
            entry = entry.get("dataset", entry)
            public_attribution[opaque[task]] = {
                key: entry[key]
                for key in ("license", "attribution", "terms_url", "citation", "acknowledgement")
                if key in entry
            }
        solver.writestr("ATTRIBUTION.json", dumps(public_attribution))

    private_path = output / "curator-PRIVATE.zip"
    with ZipFile(private_path, "w", ZIP_DEFLATED) as private:
        private.writestr(union_path.name, union, compress_type=ZIP_STORED)
        private.writestr("solver-id-map.json", dumps({v: k for k, v in opaque.items()}))
        for name, blob in sorted(gold.items()):
            private.writestr("evaluation/" + name, blob)
        for task in sorted(tasks):
            private.writestr(f"evaluation/matched_tasks/{task}/eval_script.py", evaluator)

    ledger_rows = []
    for task, files in sorted(tasks.items()):
        row, run = rows[task], reexecution.get(task, {})
        labels = history.get(task, {})
        if row.get("evidence_type") in ("REAL", "SYNTHETIC"):
            label, source = row["evidence_type"], "union report"
        elif len(labels) == 1:
            label, source = next(iter(labels.items()))
        else:
            label, source = "UNKNOWN", "conflicting history" if labels else "no record"
        receipt = row.get("validation_receipt")
        backend = receipt.get("execution_backend") if isinstance(receipt, dict) else None
        authorship = json.loads(files["provenance.json"]).get("oracle_authorship")
        if backend == "docker" and authorship:
            oracle = "SEPARATE_AGENT_ORACLE_RECORDED"
        elif backend == "docker":
            oracle = "SAME_AUTHOR_ORACLE_RECORDED"
        elif receipt:
            oracle = "ARCHIVED_RECEIPT_NOT_REVERIFIED"
        else:
            oracle = "UNVERIFIED"
        comparisons = run.get("archived_output_comparison") or {}
        ledger_rows.append(
            {
                "task_id": task,
                "solver_id": opaque[task],
                "evidence_label": label,
                "evidence_label_source": source,
                "diversity_family": family_of(task, files, programs),
                "source_notebook_id": row["source_notebook_id"],
                "reference_program_sha256": sha(files["gold_program.py"]),
                "historical_correctness_evidence": oracle,
                "reexecution": run.get("status", "NOT_RUN"),
                "evaluator_controls": (
                    "PASS" if run.get("evaluator_controls_pass") else "NOT_PASSED_OR_NOT_RUN"
                ),
                "archived_output_match": (
                    "NO_ARCHIVE"
                    if not comparisons
                    else "MATCH"
                    if all(comparisons.values())
                    else "MISMATCH"
                ),
                "dataset_license": public_attribution[opaque[task]].get("license", "UNKNOWN"),
            }
        )

    def tally(key):
        return dict(Counter(row[key] for row in ledger_rows).most_common())

    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(ledger_rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(ledger_rows)
    (output / "evidence-ledger.PRIVATE.csv").write_text(stream.getvalue())

    groupby = [t for t in tasks if family_of(t, tasks[t], programs) == "GROUPBY_AGGREGATION"]
    shapes, operators, inputs = Counter(), Counter(), set()
    for task in groupby:
        spec = json.loads(tasks[task]["computation.json"])
        data = tuple(
            sorted(sha(b) for n, b in tasks[task].items() if n.startswith("benchmark/datasets/"))
        )
        inputs.add(data)
        shapes[(data, tuple(spec["group"]))] += 1
        for values in spec.get("statistics", {}).values():
            operators.update(values)
    summary = {
        "created_at_utc": datetime.now(UTC).isoformat(),
        "tasks": len(tasks),
        "union_zip": union_path.name,
        "union_sha256": sha(union),
        "evidence_label": tally("evidence_label"),
        "diversity_family": tally("diversity_family"),
        "tasks_outside_groupby_family": len(tasks) - len(groupby),
        "groupby_family": {
            "tasks": len(groupby),
            "distinct_inputs": len(inputs),
            "distinct_input_and_grouping_pairs": len(shapes),
            "largest_variant_cluster": max(shapes.values(), default=0),
            "operator_use": dict(operators.most_common()),
        },
        "distinct_reference_programs": len(programs),
        "largest_shared_program": max(programs.values()),
        "distinct_source_notebooks": len({r["source_notebook_id"] for r in ledger_rows}),
        "reexecution": tally("reexecution"),
        "evaluator_controls": tally("evaluator_controls"),
        "archived_output_match": tally("archived_output_match"),
        "historical_correctness_evidence": tally("historical_correctness_evidence"),
        "dataset_license": tally("dataset_license"),
        "upstream_d3_gym_workflow": "NOT_RUN",
        "independent_model_solver": "NOT_RUN",
    }
    (output / "summary.json").write_bytes(dumps(summary))

    reports = output / "reports"
    reports.mkdir()
    for path in sorted(
        [
            *PRODUCTION.glob("0*/verification-report.json"),
            *ROOT.glob("deliverables/diversified-continuation*/verification-report.json"),
        ]
    ):
        name = path.parent.name + ".verification-report.json.zip"
        with ZipFile(reports / name, "w", ZIP_DEFLATED) as bundle:
            bundle.writestr("verification-report.PRIVATE.json", path.read_bytes())

    kit_path = output / "production-kit-PRIVATE.zip"
    tracked = subprocess.run(
        [
            "git",
            "ls-files",
            "-co",
            "--exclude-standard",
            "scripts",
            "src",
            "experiments",
            "tests/test_diversified_production.py",
            "pyproject.toml",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    extra = [
        "deliverables/recovered-notebooks/recovered-notebooks.zip",
        f"{OFFICIAL}/verification-report.json",
        f"{OFFICIAL}/737-task-diversified-union.zip",
        "deliverables/diversified-production/queue.json",
        "deliverables/diversified-production/state.json",
        state["latest_report"],
        str(union_path.relative_to(ROOT)),
        ".local/diversified-bike-input-01/uci-bike.zip",
        ".local/diversified-bike-input-01/alibi.LICENSE",
        ".local/diversified-production-acquisition-01/6317.ipynb",
        ".local/packs/inputs/penguins.csv",
        ".local/packs/inputs/penguins.LICENSE.md",
    ]
    # Acquired notebooks with a licence file at the pinned commit, and those licences.
    receipt = ".local/diversified-production-acquisition-01/acquisition-receipt.json"
    extra.append(receipt)
    for row in json.loads((ROOT / receipt).read_bytes()):
        folder = ROOT / ".local/packs/acquired-licenses" / row["repository"] / row["source_commit"]
        if folder.is_dir():
            extra.append(f".local/diversified-production-acquisition-01/{row['notebook_id']}.ipynb")
            extra += [str(f.relative_to(ROOT)) for f in folder.iterdir()]
    with ZipFile(kit_path, "w", ZIP_DEFLATED) as kit:
        for name in sorted({*tracked, *extra}):
            path = ROOT / name
            if path.is_file() and "__pycache__" not in PurePosixPath(name).parts:
                blob = path.read_bytes()
                if path.suffix == ".py":  # Drop a local account name from path constants.
                    blob = re.sub(rb"/mnt/c/Users/[A-Za-z0-9._-]+", b"/path/to/home", blob)
                kit.writestr(name, blob)
        queue = json.loads((PRODUCTION / "queue.json").read_bytes())
        # Archived-receipt importers read a sibling checkout, so a replay omits them.
        for wave in queue["waves"]:
            wave.pop("importers", None)
        kit.writestr("replay-queue.json", dumps(queue))
        kit.writestr("docker/Dockerfile", DOCKERFILE)
        kit.writestr("docker/requirements-sci.txt", REQUIREMENTS)

    write_documents(output, summary)

    findings = {"secret": [], "personal_path": []}
    for path in sorted(output.rglob("*")):
        if path.is_file():
            scan(str(path.relative_to(output)), path.read_bytes(), findings)
    with ZipFile(solver_path) as solver:
        private_names = [
            n
            for n in solver.namelist()
            if re.search(r"gold|eval_script|computation|provenance|verification", n)
        ]
        gold_hashes = {sha(blob) for blob in gold.values()}
        leaked = [n for n in solver.namelist() if sha(solver.read(n)) in gold_hashes]
    (output / "release-checks.json").write_bytes(
        dumps(
            {
                "secret_pattern_hits": findings["secret"],
                "personal_path_hits": findings["personal_path"],
                "private_member_names_in_solver_zip": private_names,
                "gold_output_bytes_in_solver_zip": leaked,
                "scope": "Pattern scan including nested ZIP members. Not a proof of absence.",
            }
        )
    )
    manifest = "".join(
        f"{sha(path.read_bytes())}  {path.relative_to(output).as_posix()}\n"
        for path in sorted(output.rglob("*"))
        if path.is_file()
    )
    (output / "SHA256SUMS").write_text(manifest)
    print(json.dumps(summary, indent=1))
    print(
        "secret hits",
        len(findings["secret"]),
        "personal hits",
        findings["personal_path"][:12],
        "solver leaks",
        len(private_names),
        len(leaked),
    )


def write_documents(output, summary):
    template = ROOT / "docs/handoff"
    values = {
        "TASKS": summary["tasks"],
        "UNION": summary["union_zip"],
        "SHA": summary["union_sha256"],
        "GROUPBY": summary["groupby_family"]["tasks"],
        "OUTSIDE": summary["tasks_outside_groupby_family"],
        "PROGRAMS": summary["distinct_reference_programs"],
        "LARGEST": summary["largest_shared_program"],
        "INPUTS": summary["groupby_family"]["distinct_inputs"],
        "PAIRS": summary["groupby_family"]["distinct_input_and_grouping_pairs"],
        "CLUSTER": summary["groupby_family"]["largest_variant_cluster"],
        "NOTEBOOKS": summary["distinct_source_notebooks"],
        "LABELS": summary["evidence_label"],
        "FAMILIES": summary["diversity_family"],
        "REEXEC": summary["reexecution"],
        "CONTROLS": summary["evaluator_controls"],
        "ARCHIVE": summary["archived_output_match"],
        "HISTORY": summary["historical_correctness_evidence"],
        "LICENSES": "\n".join(
            f"| {name} | {count} |" for name, count in summary["dataset_license"].items()
        ),
        "REJECTED": "\n".join(
            f"- `{method}` duplicates `{task}`. {why}" for method, (task, why) in EQUIVALENT.items()
        ),
        "ACCEPTED": "\n".join(
            f"- `{method}`: {why}" for method, (_, why) in REVIEWED_RELATIONS.items()
        ),
    }
    for path in sorted(template.glob("*.md")):
        text = path.read_text()
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", str(value))
        if re.search(r"\{\{[A-Z]+\}\}", text):
            raise ValueError(f"Unfilled placeholder in {path.name}")
        (output / path.name).write_text(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, action="append", required=True)
    args = parser.parse_args()
    build(args.output.resolve(), args.ledger)


if __name__ == "__main__":
    main()
