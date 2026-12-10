"""Replay the archived grapevine leaf analyses with the published input tables."""

import argparse
import ast
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

from recover import HERE, RAW, replay

REPOSITORY = "DanChitwood/grapevine_shoots"
REVISION = "c7d8dd71fdbfd31c07fd0591ff9ba977edc26d61"
YEAR_CLASSIFICATION = {18430, 18436, 18443, 18451}
MISSING_PREDICTIONS = {18437, 18448}


class InputPaths(ast.NodeTransformer):
    def __init__(self, sources, *, compress_tiffs=False):
        self.sources = sources
        self.compress_tiffs = compress_tiffs
        self.changes = []

    def visit_Call(self, node):
        if (
            isinstance(node.func, ast.Attribute) and node.func.attr == "read_csv"
            and node.args and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            archived = node.args[0].value
            file = self.sources.get(PurePosixPath(archived).name.lower())
            if file:
                replacement, receipt = file
                node.args[0] = ast.Constant(replacement)
                self.changes.append({"archived": archived, "replacement": replacement,
                                     "input": receipt})
        if (
            self.compress_tiffs and isinstance(node.func, ast.Attribute)
            and node.func.attr == "savefig" and node.args
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
            and node.args[0].value.lower().endswith((".tif", ".tiff"))
            and not any(keyword.arg in {None, "pil_kwargs"} for keyword in node.keywords)
        ):
            node.keywords.append(ast.keyword(arg="pil_kwargs", value=ast.Dict(
                keys=[ast.Constant("compression")], values=[ast.Constant("tiff_lzw")],
            )))
            self.changes.append({"figure": node.args[0].value, "compression": "TIFF LZW (lossless)"})
        return self.generic_visit(node)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--compatibility", action="store_true")
    modes.add_argument("--full-validation", action="store_true")
    parser.add_argument("--compress-tiffs", action="store_true")
    parser.add_argument("--id", type=int)
    args = parser.parse_args()
    compatibility = args.compatibility or args.full_validation
    environment = json.loads((HERE / "morphometry-receipt.json").read_text())
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected morphometry image")
    candidates = [
        row for row in json.loads((RAW / "screen.json").read_text())
        if row["repository"] == REPOSITORY and row["revision"] == REVISION
        and row["screen"] == "QUEUED"
        and (args.id is None or row["id"] == args.id)
    ]
    if args.full_validation and (not args.id or len(candidates) != 1):
        parser.error("Select one reviewed notebook for the longer validation run")

    def run(row):
        receipt = RAW / "morphometry/attempts/scientific" / f"{row['id']}.json"
        if compatibility and (
            not receipt.is_file() or json.loads(receipt.read_text())["status"] == "PASSED_HEADLESS_TWICE"
        ):
            return
        folder = "REVISED_Datasets" if row["path"].startswith("REVISED_Code/") else "Datasets"
        sources = {
            PurePosixPath(path).name.lower(): (f"/opt/recovery-inputs/morphometry/{path}", receipt)
            for path, receipt in environment["files"].items() if path.startswith(folder + "/")
        }
        transformer = InputPaths(sources, compress_tiffs=args.compress_tiffs)
        cells = []
        repairs = {}
        if compatibility and row["id"] in YEAR_CLASSIFICATION:
            repairs["LinearDiscriminantAnalysis(n_components=4)"] = "LinearDiscriminantAnalysis()"
        if compatibility and row["id"] in MISSING_PREDICTIONS:
            repairs["pred_admix = df_spp['vine']"] = (
                "pred_admix = df_spp['vine']\n"
                "predict_admix = pd.DataFrame({'Vine': pred_admix, 'Prediction': y_pred_spp})"
            )
        if args.full_validation:
            repairs["precision_recall_fscore_support(y_test, y_pred, labels=classes)"] = (
                "precision_recall_fscore_support(y_test, y_pred, labels=classes, zero_division=0)"
            )
            repairs["precision_recall_fscore_support(y_test,y_pred, labels = classes)"] = (
                "precision_recall_fscore_support(y_test, y_pred, labels=classes, zero_division=0)"
            )
        for cell in row["cells"]:
            prior = len(transformer.changes)
            tree = transformer.visit(ast.parse(cell["source"]))
            source = ast.unparse(tree) if len(transformer.changes) > prior else cell["source"]
            for old, new in repairs.items():
                if old in source:
                    source = source.replace(old, new)
                    transformer.changes.append(
                        {"archived": old, "replacement": new, "cell": cell["index"]}
                    )
            cells.append({**cell, "source": source})
        if transformer.changes:
            limits = {"tmpfs_mib": 192, "memory_mib": 1024} if compatibility else None
            if args.full_validation:
                limits["memory_mib"] = 1536
            variant = (
                "morphometry-compressed" if args.compress_tiffs
                else "morphometry-validation" if args.full_validation
                else "morphometry-compat" if compatibility else "morphometry"
            )
            replay.attempt(
                row, cells, image, "scientific",
                output_root=RAW / variant, reviewed_changes=transformer.changes,
                cell_seconds=195 if args.full_validation else 55 if compatibility else 24,
                container_seconds=235 if args.full_validation else 100 if compatibility else None,
                runtime_limits=limits,
            )

    workers = 4 if compatibility else 6
    deadline = time.monotonic() + 325
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for start in range(0, len(candidates), workers):
            if time.monotonic() >= deadline:
                break
            list(pool.map(run, candidates[start:start + workers]))


if __name__ == "__main__":
    main()
