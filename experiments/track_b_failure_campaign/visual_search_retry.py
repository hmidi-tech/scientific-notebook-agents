"""Replay archived visual-search figures using the published result tables."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

from recover import RAW, environment_receipt, replay

REVISION = "8143582a94e262a5471ebcdf2b0ea2e1d4f1dd33"
VSD_ROOT = "results/VSD/source_data"
SEARCH_ROOT = "results/searchstims/source_data"
STRATEGIES = {
    5694: "8-bins-quantile",
    5699: "4-bins-quantile",
    5702: "8-bins-uniform",
    5705: "12-bins-quantile",
}
SET_SIZE_DESIGNS = (
    ("3stims", "transfer"),
    ("3stims_CelebASpoof", "transfer"),
    ("3stims_nih_chest_xray", "transfer"),
    ("3stims", "initialize"),
    ("10stims", "initialize"),
    ("3stims_big_set_size", "initialize"),
)
FIT_TABLES = {
    5676: ("source_fits", "fits", "slopes", "slopes_agg"),
    5679: ("source_fits",),
    5684: ("source_fits", "fits"),
}
BOOTSTRAP = """\
from pathlib import Path as RecoveryPath
import os as recovery_os
recovery_root = RecoveryPath("/tmp/data/visual-search")
(recovery_root / ".here").touch()
for recovery_directory in (
    "docs/paper/figures/experiment-1/discriminability",
    "docs/paper/figures/experiment-2/acc-VSD-corr",
):
    (recovery_root / recovery_directory).mkdir(parents=True, exist_ok=True)
recovery_os.chdir(recovery_root)
"""


def inputs_for(notebook_id):
    if notebook_id in STRATEGIES:
        strategy = STRATEGIES[notebook_id]
        return [f"{VSD_ROOT}/{strategy}-strategy/{name}.csv" for name in ("acc", "rm_corr")]
    if notebook_id == 5701:
        return [f"{VSD_ROOT}/acc_v_r_coeff.csv"]
    if notebook_id == 5678:
        return [f"{SEARCH_ROOT}/{folder}/{method}-set-size-1-error-plus-effect.csv"
                for folder, method in SET_SIZE_DESIGNS]
    return [f"{SEARCH_ROOT}/discriminability/{name}_{design}.csv"
            for name in FIT_TABLES[notebook_id] for design in ("rvg", "tvt")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--figure-path-retry", action="store_true")
    args = parser.parse_args()
    environment = environment_receipt("spatial-analysis")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected visual-search runtime")
    cache = RAW / "visual-search-inputs"
    receipts = json.loads((cache / "inputs.json").read_text())
    rows = json.loads((RAW / "screen.json").read_text())
    ids = {5701} if args.figure_path_retry else STRATEGIES.keys() | FIT_TABLES.keys() | {5678, 5701}
    output = RAW / ("visual-search-figure-paths" if args.figure_path_retry else "visual-search")
    bootstrap = BOOTSTRAP
    if args.figure_path_retry:
        bootstrap = bootstrap.replace(
            '    "docs/paper/figures/experiment-2/acc-VSD-corr",\n',
            '    "docs/paper/figures/experiment-2/acc-VSD-corr",\n'
            '    "docs/paper/figures/experiment-2/test-acc-v-r-coeff",\n',
        )

    def retry(row):
        names = inputs_for(row["id"])
        missing = sorted(set(names) - receipts.keys())
        if missing:
            print(f"{row['id']} NOT_RUN missing published inputs: {missing}", flush=True)
            return
        files = {}
        for name in names:
            data = (cache / name).read_bytes()
            expected = receipts[name]
            if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
                raise ValueError(f"Unexpected published table: {name}")
            files[f"data/visual-search/{name}"] = data
        first, *rest = row["cells"]
        cells = [{**first, "source": bootstrap + "\n" + first["source"]}, *rest]
        changes = [{"project_layout": "Reconstruct the archived paths using published result tables",
                    "cell": first["index"],
                    "input_tables": {name: receipts[name] for name in names},
                    "publication": "https://pmc.ncbi.nlm.nih.gov/articles/PMC9187944/"}]
        replay.attempt(row, cells, image, "scientific", output_root=output,
                       local_data=files, reviewed_changes=changes, cell_seconds=45,
                       container_seconds=105)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(retry, [row for row in rows if row["id"] in ids
                            and row["revision"] == REVISION and row["screen"] == "QUEUED"]))


if __name__ == "__main__":
    main()
