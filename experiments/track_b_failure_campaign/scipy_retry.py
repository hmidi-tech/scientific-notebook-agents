"""Replay the diffraction notebook with the current SciPy rotation API."""

import json

from recover import RAW, environment_receipt, replay


def main():
    environment = environment_receipt("statistics")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected scientific image")
    row = next(
        case for case in json.loads((RAW / "screen.json").read_text())
        if case["id"] == 154 and case["repository"] == "FABLE-3DXRD/ImageD11"
        and case["screen"] == "QUEUED"
    )
    replacements = ((".as_dcm(", ".as_matrix("), (".from_dcm(", ".from_matrix("))
    cells = []
    changes = []
    for cell in row["cells"]:
        source = cell["source"]
        for old, new in replacements:
            if old in source:
                source = source.replace(old, new)
                changes.append({"archived": old, "replacement": new, "cell": cell["index"]})
        cells.append({**cell, "source": source})
    if not changes:
        raise ValueError("Missing reviewed SciPy calls")
    replay.attempt(
        row, cells, image, "scientific", output_root=RAW / "scipy-rotation",
        reviewed_changes=changes,
    )


if __name__ == "__main__":
    main()
