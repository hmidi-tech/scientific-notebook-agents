"""Execute one reviewed notebook case inside the disposable container."""

import json
import signal
import sys


def execute_notebook(document, probe_indices):
    import nbformat
    from nbclient import NotebookClient
    from nbclient.exceptions import CellExecutionError

    notebook = nbformat.reads(json.dumps(document), as_version=4)
    notebook.metadata.pop("widgets", None)
    for cell in notebook.cells:
        if cell.cell_type == "code":
            cell.outputs = []
            cell.execution_count = None

    probe = """frames = list(ani.new_frame_seq())
assert frames and frames == list(range(len(t))), (len(frames), len(t))
run(frames[0])
run(frames[-1])
print(f"FRAME_CHECK {len(frames)} {frames[0]} {frames[-1]}")
"""
    for index in sorted(probe_indices, reverse=True):
        notebook.cells.insert(
            index + 1, nbformat.v4.new_code_cell(probe, metadata={"probe_for": index})
        )

    status = "EXECUTED"
    try:
        NotebookClient(
            notebook,
            kernel_name="python3",
            timeout=25,
            startup_timeout=25,
            store_widget_state=False,
        ).execute()
    except CellExecutionError:
        status = "EXECUTION_FAILED"

    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    return {
        "status": status,
        "original_code_cells_executed": sum(
            cell.execution_count is not None
            for cell in code_cells
            if "probe_for" not in cell.metadata
        ),
        "errors": [
            {"error_type": output.ename, "message": output.evalue}
            for cell in code_cells
            for output in cell.outputs
            if output.output_type == "error"
        ],
        "frame_checks": [
            {"code_cell_index": cell.metadata["probe_for"], "result": line}
            for cell in code_cells
            if "probe_for" in cell.metadata
            for output in cell.outputs
            if output.output_type == "stream"
            for line in output.text.splitlines()
            if line.startswith("FRAME_CHECK ")
        ],
    }


def main():
    signal.alarm(90)
    payload = json.load(sys.stdin)
    if payload["mode"] == "numeric":
        scope = {}
        exec(compile(payload["source"], "<numeric-slice-22652>", "exec"), scope)
        result = {
            "status": "EXECUTED",
            "values": [scope["recover_frame"](frame) for frame in payload["frames"]],
        }
    else:
        result = execute_notebook(payload["notebook"], payload["probe_indices"])
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
