"""Run a reviewed notebook coverage diagnostic inside a disposable container."""

import json
import os
import re
import signal
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def analytical_runs(payload, working_directory):
    import nbformat
    from nbclient import NotebookClient

    cells = []
    for index, text in enumerate(payload["cells"]):
        cell = nbformat.v4.new_code_cell(text)
        cell.metadata["original_index"] = index
        cells.append(cell)
    notebook = nbformat.v4.new_notebook(cells=cells)
    client = NotebookClient(
        notebook,
        kernel_name="python3",
        timeout=payload["cell_seconds"],
        startup_timeout=payload["cell_seconds"],
        store_widget_state=False,
        allow_errors=True,
        resources={"metadata": {"path": str(working_directory)}},
    )

    def executed(cell, cell_index, execute_reply=None):
        status = (execute_reply or {}).get("content", {}).get("status", "unknown")
        if status != "ok":
            return
        successes.append(cell_index)

    successes = []
    client.on_cell_executed = executed
    status = "DIAGNOSTIC_COMPLETE"
    try:
        client.execute()
    except Exception as error:
        status = type(error).__name__

    errors = {}
    for index, cell in enumerate(cells):
        for output in cell.get("outputs", []):
            if output["output_type"] != "error":
                continue
            message = output["evalue"]
            error = {"type": output["ename"]}
            if error["type"] == "ModuleNotFoundError":
                module = re.fullmatch(r"No module named '([a-zA-Z0-9_.]+)'", message)
                if module and module[1].split(".")[0] in payload["allowed_modules"]:
                    error["module"] = module[1]
            errors[str(index)] = error
    return {"status": status, "passed_cells": successes, "errors": errors}


def main():
    signal.alarm(41)
    payload = json.load(sys.stdin)
    with TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp)
        for name, data in payload["inputs"].items():
            path = (root / name).resolve()
            if root not in path.parents:
                raise ValueError("An input path escaped the working directory")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data, encoding="utf-8")
        os.environ["MPLBACKEND"] = "Agg"
        result = analytical_runs(payload, root)
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
