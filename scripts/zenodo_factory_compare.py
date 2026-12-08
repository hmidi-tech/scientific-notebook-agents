"""Replay a registered full-notebook and dependency-slice comparison offline."""

import argparse
import json
import math
import re
import subprocess
import time
from collections import defaultdict
from pathlib import Path

from scripts import zenodo_factory_analysis as analysis
from scripts import zenodo_task_factory as factory

RUNNER = """
import contextlib, io, json, os, shutil
from pathlib import Path
spec = json.loads(Path('/task/experiment.json').read_text())
shutil.copytree('/task/inputs', '/tmp/work')
cwd = Path('/tmp/work') / spec['directory']
cwd.mkdir(parents=True, exist_ok=True)
os.chdir(cwd)
scope = {'__name__': '__main__'}
result = {'status': 'PASS', 'executed_code_units': 0}
for cell, code in spec['code']:
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            exec(compile(code, f'<notebook cell {cell}>', 'exec'), scope)
        result['executed_code_units'] += 1
    except Exception as error:
        result.update(status='FAILED', failed_cell=cell, error=type(error).__name__)
        if isinstance(error, ModuleNotFoundError):
            result['missing_module'] = error.name
        break
if result['status'] == 'PASS':
    try:
        outcome = scope[spec['probe']]
        reduce = spec.get('reduce')
        if spec['probe'] == 'm_ef':
            result['values'] = outcome[:, 2:].ravel().tolist()
        elif reduce and reduce.get('kind') == 'ravel_rows':
            result['values'] = outcome[: reduce['rows']].ravel().tolist()
        else:
            result['values'] = outcome.sort_values('uniqueID')[
                ['cropland', 'CDL', 'GCVI_constant']
            ].to_numpy().ravel().tolist()
    except Exception as error:
        result.update(status='FAILED', error=type(error).__name__)
print(json.dumps(result, allow_nan=False))
"""


def cells_for(notebook, selectors=None):
    if selectors is not None:
        grouped = defaultdict(list)
        for index, first, last in selectors:
            grouped[index].extend(notebook.cells[index].source.splitlines()[first - 1 : last])
        return [(index, "\n".join(lines)) for index, lines in grouped.items()], []
    code, omitted = [], []
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != "code":
            continue
        lines = cell.source.splitlines()
        if any(line.lstrip().startswith(("%", "!", "?")) for line in lines):
            omitted.append(index)
        if any(line.lstrip().startswith("%%") for line in lines):
            continue
        filtered = "\n".join(
            "" if line.lstrip().startswith(("%", "!", "?")) else line for line in lines
        )
        if filtered.strip():
            code.append((index, filtered))
    return code, omitted


def docker_replay(image, directory, seconds):
    cmd = factory.batch.docker_command(directory, "unused", execution_seconds=seconds)
    container_args = cmd[2 : cmd.index("--entrypoint=python")]
    container_args[container_args.index("--memory=128m")] = "--memory=256m"
    command = [
        "docker",
        "run",
        *container_args[:-2],
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        "--env",
        "MPLBACKEND=Agg",
        "--env",
        "OPENBLAS_NUM_THREADS=1",
        "--env",
        "MPLCONFIGDIR=/tmp/matplotlib",
        "--entrypoint=python",
        image,
        "-I",
        "-c",
        RUNNER,
    ]
    started = time.monotonic()
    try:
        result = subprocess.run(command, timeout=seconds, capture_output=True, check=False)
        detail = (
            json.loads(result.stdout)
            if result.returncode == 0
            else {"status": "FAILED", "error": "DOCKER_EXIT", "exit_code": result.returncode}
        )
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        detail = {"status": "FAILED", "error": type(error).__name__}
    detail["elapsed_seconds"] = round(time.monotonic() - started, 6)
    return detail


def compare_case(case, state, folder, seconds, image):
    source = factory.read(state / "sources" / f"{case['id']}.json")
    payload = state / "notebooks" / f"{source['sha256']}.ipynb"
    raw = payload.read_bytes()
    if factory.batch.sha(raw) != source["sha256"]:
        raise ValueError("Paired source hash mismatch")
    notebook = analysis.notebook_document(raw)
    chosen = analysis.statement_slice(raw, case["final_cell"], [case["probe"]])
    expected = case["expected_values"]
    record = {
        "notebook_id": case["id"],
        "sha256": source["sha256"],
        "image": image,
        "statement_slice": chosen,
        "oracle_source": case["oracle_source"],
        "oracle_sha256": factory.recipe_key(expected),
    }
    for arm, selection in (("full", None), ("slice", chosen)):
        code, omitted = cells_for(notebook, selection)
        target = folder / str(case["id"]) / arm
        target.mkdir(parents=True)
        (target / "inputs").mkdir()
        (target / "pred_results").mkdir()
        for key, digest in case["inputs"].items():
            name = factory.repository_path("root.ipynb", key)
            content = (state / "inputs" / digest).read_bytes()
            if factory.batch.sha(content) != digest:
                raise ValueError("Paired input hash mismatch")
            factory.save_blob(target / "inputs" / name, content)
        factory.atomic_json(
            target / "experiment.json",
            {
                "code": code,
                "directory": Path(source["path"]).parent.as_posix(),
                "probe": case["probe"],
                "reduce": case.get("reduce"),
            },
        )
        outcome = docker_replay(image, target, seconds)
        values = outcome.pop("values", [])
        if outcome["status"] == "PASS":
            outcome["output_sha256"] = factory.recipe_key(values)
            outcome["oracle_pass"] = len(values) == len(expected) and all(
                math.isclose(a, b, rel_tol=factory.batch.RTOL, abs_tol=factory.batch.ATOL)
                for a, b in zip(values, expected, strict=True)
            )
            outcome["compared_values"] = len(values)
        record[arm] = {
            **outcome,
            "planned_code_units": len(code),
            "shell_or_magic_omissions": omitted,
        }
    record["comparable_outputs"] = all(record[arm]["status"] == "PASS" for arm in ("full", "slice"))
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--seconds", type=int, choices=range(1, 31), default=15)
    args = parser.parse_args()
    protocol = factory.read(args.protocol)
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", protocol["image"]):
        raise ValueError("The paired comparison requires a cached content-pinned image")
    state = factory.private_root(args.state)
    folder = factory.batch.new_run(args.run)
    receipt = {
        "evidence_type": "TESTED_REAL",
        "protocol_sha256": factory.batch.sha(args.protocol.read_bytes()),
        "cases": [
            compare_case(case, state, folder, args.seconds, protocol["image"])
            for case in protocol["cases"]
        ],
    }
    factory.atomic_json(folder / "paired-receipt.json", receipt)
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
