"""Execute one baseline or numerical case in an offline container."""

import json
import os
import signal
import sys


def baseline(payload):
    import nbformat
    from nbclient import NotebookClient
    from nbclient.exceptions import CellExecutionError, CellTimeoutError

    notebook = nbformat.reads(json.dumps(payload["notebook"]), as_version=4)
    notebook.metadata.pop("widgets", None)
    cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    for cell in cells:
        cell.outputs = []
        cell.execution_count = None
    status = "EXECUTED"
    try:
        NotebookClient(
            notebook,
            kernel_name="python3",
            timeout=payload["cell_seconds"],
            startup_timeout=payload["cell_seconds"],
            store_widget_state=False,
        ).execute()
    except CellExecutionError:
        status = "EXECUTION_FAILED"
    except CellTimeoutError:
        status = "CELL_TIMEOUT"
    failed = [
        {"cell": index, "type": output.ename, "message": output.evalue[:240]}
        for index, cell in enumerate(cells)
        for output in cell.outputs
        if output.output_type == "error"
    ]
    return {
        "status": status,
        "executed_cells": sum(cell.execution_count is not None for cell in cells),
        "code_cells": len(cells),
        "errors": failed,
    }


def main():
    signal.alarm(41)
    os.chdir("/tmp")
    payload = json.load(sys.stdin)
    if payload["mode"] == "baseline":
        result = baseline(payload)
    else:
        scope = {"__name__": "recovery_case"}
        exec(compile(payload["source"], "<recovery-case>", "exec"), scope)
        result = scope["recover"](payload["inputs"])
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
