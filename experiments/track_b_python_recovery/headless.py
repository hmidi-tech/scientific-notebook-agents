"""Measure reviewed whole-notebook runs in the fresh offline kernel."""

import os
import re


def recover(inputs):
    import nbformat
    from nbclient import NotebookClient

    os.environ["MPLBACKEND"] = "Agg"
    cells = [nbformat.v4.new_code_cell(cell["source"]) for cell in inputs["cells"]]
    document = nbformat.v4.new_notebook(cells=cells)
    status = "EXECUTED"
    detail = None
    try:
        NotebookClient(
            document, kernel_name="python3", timeout=inputs.get("cell_seconds", 12),
            startup_timeout=12,
            allow_errors=inputs.get("allow_errors", False),
            store_widget_state=True,
        ).execute()
    except Exception as error:
        status = type(error).__name__
        if isinstance(error, KeyError):
            detail = str(error)[:80]
    passed = []
    errors = []
    for metadata, cell in zip(inputs["cells"], document.cells):
        failed = [o for o in cell.get("outputs", []) if o.get("output_type") == "error"]
        if failed:
            error = {"cell": metadata["index"], "type": failed[0]["ename"]}
            match = re.fullmatch(r"No module named '([a-zA-Z0-9_.]+)'", failed[0]["evalue"])
            if match:
                error["module"] = match[1]
            if error["type"] == "TypeError":
                error["detail"] = failed[0]["evalue"][:180]
            if error["type"] == "FileNotFoundError" and (path := re.search(
                r"No such file or directory: ['\"]([A-Za-z0-9/_.-]{1,180})['\"]",
                failed[0]["evalue"],
            )):
                error["missing_path"] = path.group(1)
            errors.append(error)
        elif cell.execution_count is not None:
            passed.append(metadata["index"])
    result = {"status": status, "executed_cells": passed, "errors": errors}
    return result if detail is None else {**result, "detail": detail}
