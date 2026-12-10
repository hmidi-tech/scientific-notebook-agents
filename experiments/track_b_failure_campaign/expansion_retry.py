"""Replay scoped failures with archived assets and targeted compatibility changes."""

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor

from recover import HERE, RAW, environment_receipt, replay

GRID_SEARCH = (
    ("from sklearn.grid_search import GridSearchCV",
     "from functools import partial\nfrom sklearn.model_selection import GridSearchCV\n"
     "GridSearchCV = partial(GridSearchCV, cv=3)"),
    ("grid.grid_scores_", "[(params, None, np.array(fold_scores)) for params, *fold_scores in "
     "zip(grid.cv_results_['params'], *(grid.cv_results_[f'split{i}_test_score'] "
     "for i in range(grid.n_splits_)))]"),
)
EDITS = {
    6802: (("x = [0, 1.1, 2]", "x = np.array([0, 1.1, 2])"),),
    16634: (("jax.experimental.optimizers", "jax.example_libraries.optimizers"),),
    21210: GRID_SEARCH,
    22637: (
        ("('$y_1,\\,y_4′,′y_2,\\,y_3$')", "('$y_1$', '$y_4$', '$y_2$', '$y_3$')"),
        ("hax.grid(xdata=(0,1), ydata=(0,1))", "hax.grid(True)"),
    ),
    22851: (
        ('v1 = (\n    v.iloc[: -7 * 365]\n    .asfreq("30D")\n'
         '    .append(v.iloc[-7 * 365 : -4 * 365].asfreq("14D"))\n    .append(v.iloc[-4 * 365 :])\n)',
         'v1 = pd.concat([v.iloc[: -7 * 365].asfreq("30D"), '
         'v.iloc[-7 * 365 : -4 * 365].asfreq("14D"), v.iloc[-4 * 365 :]])'),
        ('v2 = (\n    v.iloc[: -7 * 365]\n    .asfreq("30D")\n'
         '    .append(v.iloc[-7 * 365 : -4 * 365].asfreq("14D"))\n    .append(v.iloc[-3 * 365 :])\n)',
         'v2 = pd.concat([v.iloc[: -7 * 365].asfreq("30D"), '
         'v.iloc[-7 * 365 : -4 * 365].asfreq("14D"), v.iloc[-3 * 365 :]])'),
    ),
    22852: (("rain[i] * step", "rain.iloc[i] * step"),),
    22855: (("rain[i] * step", "rain.iloc[i] * step"),),
}
MAP_IDS = {26330, 26331}
PASTAS_IDS = {22852, 22853, 22854, 22855}
INPUTS = {
    4415: {"WidgetArch.png": "widgets/WidgetArch.png"},
    14928: {"demo.csv": "ga/demo.csv"},
    22615: {"../data/3dPendulum.txt": "bmc/3dPendulum.txt",
            "../data/postureData.txt": "bmc/postureData.txt"},
    22851: {"../examples/data/test_index.csv": "pastas/test_index.csv"},
    22853: {"../examples/data/rain_260.csv": "pastas/rain_260.csv"},
}
for notebook_id in (22852, 22855):
    INPUTS[notebook_id] = {**INPUTS[22851], **INPUTS[22853]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--followup", action="store_true")
    modes.add_argument("--response-cutoff", action="store_true")
    args = parser.parse_args()
    if args.response_cutoff:
        ids = {22855}
        output = "expansion-response-cutoff"
    elif args.followup:
        ids = PASTAS_IDS | MAP_IDS | {14928}
        output = "expansion-followup"
    else:
        ids = (EDITS.keys() | INPUTS.keys() | MAP_IDS) - {14928}
        output = "expansion-compatibility"
    environment = environment_receipt("spatial-analysis")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected campaign image")
    cache = RAW / "expansion-inputs"
    receipts = json.loads((HERE / "expansion-inputs.json").read_text())
    rows = json.loads((RAW / "screen.json").read_text())

    def retry(row):
        notebook_id = row["id"]
        changes = list(row.get("reviewed_magic_changes", []))
        cells = row["cells"]
        files = {}
        for original, name in INPUTS.get(notebook_id, {}).items():
            if name not in receipts:
                print(f"{notebook_id} NOT_RUN missing archived data: {name}", flush=True)
                return
            receipt = receipts[name]
            content = (cache / name).read_bytes()
            if len(content) != receipt["bytes"] or hashlib.sha256(content).hexdigest() != receipt["sha256"]:
                raise ValueError(f"Unexpected archived input: {name}")
            local = f"data/{name}"
            files[local] = content
            cells = [{**cell, "source": cell["source"].replace(original, f"/tmp/{local}")} for cell in cells]
            changes.append({"archived": original, "replacement": f"/tmp/{local}", "input": receipt})
        for old, new in EDITS.get(notebook_id, ()):
            if not any(old in cell["source"] for cell in cells):
                raise ValueError(f"Expected archived expression in {notebook_id}: {old}")
            cells = [{**cell, "source": cell["source"].replace(old, new)} for cell in cells]
            changes.append({"archived": old, "replacement": new})
        if notebook_id in MAP_IDS:
            cells = [{**cell, "source": re.sub(r"map\((lambda .*?, pix)\)", r"list(map(\1))", cell["source"])}
                     for cell in cells]
            changes.append({"compatibility": "Materialize the Python 2 map results before array assignment"})
        if args.followup and notebook_id in MAP_IDS:
            cells = [
                {**cell, "source": re.sub(
                    r"open\('\.\./([a-z0-9_]+\.csv)', 'w'\)", r"open('/tmp/\1', 'w')",
                    cell["source"].replace("from scipy import *", "from numpy import exp"),
                )}
                for cell in cells
            ]
            changes.append({"compatibility": "Import the same exponential from NumPy and write CSVs in /tmp"})
        if (args.followup or args.response_cutoff) and notebook_id in PASTAS_IDS:
            revised = []
            for cell in cells:
                source = cell["source"]
                if notebook_id == 22854:
                    source = source.replace("._update_rfunc_settings(up=-1)", ".update_rfunc_settings(up=False)")
                else:
                    source = source.replace("ps.NoiseModel()", "ps.ArNoiseModel()")
                    if notebook_id == 22852 and cell["index"] == 14:
                        source = source.replace("ml.solve(", "ml.add_noisemodel(ps.ArNoiseModel())\nml.solve(")
                    for model in ("ml2", "ml3"):
                        source = source.replace(
                            f"{model}.solve(noise=True)",
                            f"{model}.add_noisemodel(ps.ArNoiseModel())\n{model}.solve()",
                        )
                    source = source.replace("noise=True, ", "").replace("noise=False, ", "")
                    if args.response_cutoff:
                        source = source.replace(
                            'ps.Gamma(), name="recharge", settings="prec", cutoff=0.99',
                            'ps.Gamma(cutoff=0.99), name="recharge", settings="prec"',
                        )
                revised.append({**cell, "source": source})
            cells = revised
            changes.append({
                "compatibility": "Use the current Pastas API and explicitly retain the archived noise models",
                "runtime": "Pastas 1.8.1",
            })
            if args.response_cutoff:
                changes.append({"compatibility": "Set cutoff=0.99 on the unchanged Gamma response function"})
        replay.attempt(row, cells, image, "scientific", output_root=RAW / output,
                       local_data=files, reviewed_changes=changes, cell_seconds=45,
                       container_seconds=110)

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(retry, [row for row in rows if row["screen"] == "QUEUED"
                            and row["id"] in ids]))


if __name__ == "__main__":
    main()
