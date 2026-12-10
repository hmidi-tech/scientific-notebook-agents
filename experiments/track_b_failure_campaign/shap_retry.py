"""Replay archived SHAP examples with the exact public Adult dataset."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from recover import HERE, RAW, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--compatibility", action="store_true")
    mode.add_argument("--plot-compatibility", action="store_true")
    mode.add_argument("--bar-compatibility", action="store_true")
    args = parser.parse_args()
    environment = json.loads((HERE / "shap-inputs-receipt.json").read_text())
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected SHAP runtime")
    candidates = []
    for row in json.loads((RAW / "screen.json").read_text()):
        if row["repository"] != "slundberg/shap" or row["screen"] != "QUEUED":
            continue
        if args.compatibility and row["id"] not in {3727, 3733, 3745, 3767, 3772, 3774, 3776}:
            continue
        if args.plot_compatibility and row["id"] != 3733:
            continue
        if args.bar_compatibility and row["id"] != 3767:
            continue
        if any("shap.datasets.adult(" in cell["source"] for cell in row["cells"]):
            candidates.append(row)

    def retry(row):
        baseline = RAW / "extended/attempts/scientific" / f"{row['id']}.json"
        if baseline.is_file() and json.loads(baseline.read_text())["status"] == "PASSED_HEADLESS_TWICE":
            return
        changes = [{"offline_dataset_cache": environment["input"]}]
        cells = row["cells"]
        substitution = None
        if args.compatibility and row["id"] == 3745:
            substitution = ('feature_dependence="independent", model_output="logloss"',
                            'feature_perturbation="interventional", model_output="log_loss"')
        if args.plot_compatibility:
            substitution = ("cb.draw_all()", "cb.ax.figure.draw_without_rendering()")
        if args.bar_compatibility:
            substitution = ("cluster_threshold=", "clustering_cutoff=")
        if substitution:
            before, after = substitution
            assert any(before in cell["source"] for cell in cells)
            cells = [{**cell, "source": cell["source"].replace(before, after)} for cell in cells]
            changes.append({"archived": before, "replacement": after})
        long_run = args.compatibility or args.plot_compatibility or args.bar_compatibility
        output = "shap-inputs-replay"
        if args.compatibility:
            output = "shap-compatibility"
        if args.plot_compatibility:
            output = "shap-plot-compatibility"
        if args.bar_compatibility:
            output = "shap-bar-compatibility"
        replay.attempt(
            row, cells, image, "scientific",
            output_root=RAW / output, reviewed_changes=changes,
            cell_seconds=105 if long_run else 25, container_seconds=150 if long_run else None,
        )

    with ThreadPoolExecutor(max_workers=7 if args.compatibility else 6) as pool:
        list(pool.map(retry, candidates))


if __name__ == "__main__":
    main()
