"""Flatten the reviewed curator batches into a D3-Gym creation intake ZIP."""

import argparse
import ast
import io
import json
import re
import stat
import tarfile
import tempfile
import zipfile
from collections import defaultdict
from itertools import chain
from pathlib import Path, PurePosixPath

from scripts.extend_simo_handoff import LEDGER_SHA256, ROOT, TEAM_CURATOR, checksum, tar_files

BASE_FILES = {"task_instruction.txt", "gold_program.py"}
SUPPORT_FILES = {"computation.json", "provenance.json"}
README = """# D3-Gym creation intake

Each matched_tasks/task_* directory contains the task instruction, the reference
implementation (gold_program.py), and the original task inputs under
benchmark/datasets/. Data files keep the format and names that the task and
reference program expect. Keep computation.json alongside the reference when
present. Dataset attribution and per-task provenance record source information.

Use the matched_tasks directory with the D3-Gym creation workflow. This archive
contains reference implementations and is for curator use. Use the separate
solver-input archive for blinded benchmark-solving sessions.

The local reference and evaluator receipts are in the companion curator
archive. This repackaging has not rerun the D3-Gym creation workflow. Tasks
from the team ledger retain their pending training-eligibility review.
"""


def inventory(names):
    tasks = defaultdict(set)
    seen = set()
    for name in names:
        if name in seen:
            raise ValueError(f"Duplicate archive member: {name}")
        seen.add(name)
        parts = PurePosixPath(name).parts
        if parts[:1] != ("matched_tasks",):
            continue
        if (
            len(parts) < 3
            or not re.fullmatch(r"task_[A-Za-z0-9_-]+", parts[1])
            or str(PurePosixPath(name)) != name
            or ".." in parts
            or "\\" in name
        ):
            raise ValueError(f"Invalid task path: {name}")
        tasks[parts[1]].add("/".join(parts[2:]))
    return tasks


def dataset_file(name):
    return name.startswith("benchmark/datasets/") and name.count("/") >= 2


def local_batches(curator):
    paths = sorted(
        (
            name
            for name in curator.namelist()
            if re.fullmatch(r"local-batch-\d+/curator-tasks.zip", name)
        ),
        key=lambda name: int(name.split("/", 1)[0].split("-")[-1]),
    )
    for path in paths:
        with zipfile.ZipFile(io.BytesIO(curator.read(path))) as archive:
            files = inventory(info.filename for info in archive.infolist() if not info.is_dir())
            if any(stat.S_ISLNK(info.external_attr >> 16) for info in archive.infolist()):
                raise ValueError("Curator batch contains a link")
            yield files, archive.read


def team_batch(curator, expected):
    with tarfile.open(
        fileobj=io.BytesIO(curator.read("original-team-package.tar.gz")), mode="r:gz"
    ) as archive:
        member = archive.getmember(TEAM_CURATOR)
        if not member.isfile():
            raise ValueError("Missing original team curator archive")
        with tarfile.open(fileobj=archive.extractfile(member), mode="r:gz") as team:
            records = tar_files(team)
    ledger = records["acceptance-ledger.json"]
    if checksum(ledger) != LEDGER_SHA256:
        raise ValueError("Original acceptance ledger has changed")
    selected = {
        row["task_id"]
        for row in json.loads(ledger)["tasks"]
        if row["status"] == "FINAL_ACCEPTED"
        and row["training_permission_status"] == "ELIGIBLE_PENDING_REVIEW"
    }
    if not selected <= expected.keys():
        raise ValueError("An eligible team task is missing from the solver archive")
    grouped = inventory(records)
    return {task: grouped[task] for task in sorted(selected)}, records.__getitem__


def write_task(output, solver, task_id, public, private, read_private):
    prefix = f"matched_tasks/{task_id}/"
    if any(
        name != "task_instruction.txt"
        and not ("/" not in name and name.endswith("_preview.txt"))
        and not dataset_file(name)
        for name in public
    ):
        raise ValueError(f"Unexpected solver input for {task_id}")
    source_datasets = {name for name in public if dataset_file(name)}
    curator_datasets = {name for name in private if dataset_file(name)}
    if not source_datasets or source_datasets != curator_datasets or not BASE_FILES <= private:
        raise ValueError(f"Creation input mismatch for {task_id}")
    reference = read_private(prefix + "gold_program.py")
    if not reference.strip():
        raise ValueError(f"Empty reference for {task_id}")
    ast.parse(reference, filename=prefix + "gold_program.py")
    config = read_private(prefix + "computation.json") if "computation.json" in private else None
    if config is not None:
        json.loads(config)
    if b"computation.json" in reference and config is None:
        raise ValueError(f"Reference configuration is missing for {task_id}")
    for name in sorted(public):
        data = solver.read(prefix + name)
        if (name == "task_instruction.txt" or dataset_file(name)) and (
            not data.strip() or data != read_private(prefix + name)
        ):
            raise ValueError(f"Public and curator input differ for {task_id}/{name}")
        compression = zipfile.ZIP_STORED if name.endswith(".gz") else zipfile.ZIP_DEFLATED
        output.writestr(prefix + name, data, compress_type=compression)
    output.writestr(prefix + "gold_program.py", reference)
    if config is not None:
        output.writestr(prefix + "computation.json", config)
    extras = {
        name
        for name in private
        if name == "provenance.json"
        or ("/" not in name and name.upper().startswith(("LICENSE", "COPYING", "NOTICE")))
    }
    for name in sorted(extras):
        output.writestr(prefix + name, read_private(prefix + name))


def package(solver_path, curator_path, output_path):
    if output_path.exists() or ROOT not in output_path.parents:
        raise ValueError("Use a new output path inside the project")
    with tempfile.TemporaryDirectory(prefix=".d3-creation-", dir=output_path.parent) as temporary:
        candidate = Path(temporary) / "creation.zip"
        with zipfile.ZipFile(solver_path) as solver, zipfile.ZipFile(curator_path) as curator:
            wanted = inventory(solver.namelist())
            written = set()
            team, read_team = team_batch(curator, wanted)
            with zipfile.ZipFile(candidate, "w", zipfile.ZIP_DEFLATED) as output:
                output.writestr("README.md", README)
                output.writestr("ATTRIBUTION.json", solver.read("ATTRIBUTION.json"))
                for group, read in chain(((team, read_team),), local_batches(curator)):
                    for task, private in sorted(group.items()):
                        if task in written or task not in wanted:
                            raise ValueError(f"Unexpected reference for {task}")
                        write_task(output, solver, task, wanted[task], private, read)
                        written.add(task)
        if written != wanted.keys():
            raise ValueError(f"Missing references: {sorted(wanted.keys() - written)}")
        with zipfile.ZipFile(candidate) as archive:
            actual = inventory(archive.namelist())
            if actual.keys() != wanted.keys() or archive.testzip() is not None:
                raise ValueError("Creation archive failed ZIP read-back")
            for task, files in actual.items():
                if not BASE_FILES <= files or not wanted[task] <= files:
                    raise ValueError(f"Incomplete creation directory: {task}")
        candidate.rename(output_path)
    return len(written), len(team)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver-zip", type=Path, required=True)
    parser.add_argument("--curator-zip", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    total, team = package(args.solver_zip, args.curator_zip, args.output.resolve())
    print(
        f"{total} complete creation tasks; {team} team references; {total - team} local references."
    )


if __name__ == "__main__":
    main()
