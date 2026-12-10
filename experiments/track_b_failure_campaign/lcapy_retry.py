"""Generate archived Lcapy schematics as Circuitikz source in offline replays."""

import ast
import json
from concurrent.futures import ThreadPoolExecutor

from recover import RAW, environment_receipt, replay

SCHEMATIC_RECEIVERS = {"cct", "cct2", "cct3", "scct", "cct.s_model()"}
RENDERING_SOURCE = "https://lcapy.readthedocs.io/en/latest/schematics.html#file-formats"


def prepare(row):
    cells = []
    changes = []
    for cell in row["cells"]:
        tree = ast.parse(cell["source"])
        paths = []
        for call in ast.walk(tree):
            if (
                not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute)
                or call.func.attr != "draw" or call.args
                or ast.unparse(call.func.value) not in SCHEMATIC_RECEIVERS
                or any(kw.arg in {"filename", None} for kw in call.keywords)
            ):
                continue
            original = ast.unparse(call)
            path = f"/tmp/schematic-{cell['index']}-{len(paths)}.tex"
            call.keywords = [kw for kw in call.keywords if kw.arg != "svg"]
            call.keywords.append(ast.keyword(arg="filename", value=ast.Constant(path)))
            paths.append(path)
            changes.append({
                "cell": cell["index"], "archived": original, "replacement": ast.unparse(call),
                "format": "Standalone Circuitikz source", "documentation": RENDERING_SOURCE,
            })
        source = cell["source"]
        if paths:
            source = ast.unparse(tree) + "\nfrom pathlib import Path as SchematicPath\n"
            for path in paths:
                source += f"assert 'circuitikz' in SchematicPath({path!r}).read_text()\n"
        cells.append({**cell, "source": source})
    return cells, changes


def main():
    environment = environment_receipt("climate")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected Lcapy image")
    rows = [
        row for row in json.loads((RAW / "screen.json").read_text())
        if row["repository"] == "mph-/lcapy" and row["screen"] == "QUEUED"
    ]

    def attempt(row):
        cells, changes = prepare(row)
        if changes:
            replay.attempt(
                row, cells, image, "scientific", output_root=RAW / "lcapy-tex",
                reviewed_changes=changes,
            )

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(attempt, rows))


if __name__ == "__main__":
    main()
