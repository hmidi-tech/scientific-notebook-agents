"""Replay photovoltaic analyses with archived baseline inputs and local paths."""

import argparse
import ast
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from urllib.error import HTTPError
from zipfile import is_zipfile

from recover import HERE, RAW, environment_receipt, fetch, replay

REVISION = "e1883e8a0238e8b0fe8121570d7c4e16a25ec2fe"
BASE_URL = f"https://raw.githubusercontent.com/NREL/PV_ICE/{REVISION}/PV_ICE/baselines/"
SUPPORTING = {
    "energy-input-copper-mining.csv", "energy-input-module_mfg.csv",
    "PVInstalls_World_AllSources.csv", "PVInstalls_USA_AllSources.csv",
    "output_si_g_per_cell.csv", "kerf_loss_microns.csv", "utilization_g_perwafer.csv",
    "Wafer_thickness.csv", "wafering_marketshare.csv",
    "MarketShare_global_c-SiVSthinfilm.csv", "MarketShare_US_siliconVSthinfilm.csv",
    "output_scaledmrktshr_mcSi_mono.csv", "energy-input-copper-CED.csv",
    "energy-input-copper-wireDraw.csv", "energy-input-copper-recycle.csv",
    "energy-input-silicon-reduceSilicaSi.csv",
    "energy-input-silicon-marketshareMGSiProdRegion.csv",
    "energy-input-silicon-refineMGtoSo.csv", "energy-input-silicon-ingotgrowing.csv",
    "energy-input-silicon-wafering.csv", "energy-input-silicon-cellProcess.csv",
    "InternationalAluminumInst-1995-2021-PrimaryAluminaRefineEnergy-MJpTonne.csv",
    "InternationalAluminumInst-1995-2021-PrimaryAlSmeltEnergy-kWhpTonne.csv",
    "energy-input-aluminum-mining.csv", "energy-input-aluminum-refinesmelt.csv",
    "energy-input-aluminum-formanodize.csv", "energy-input-aluminum-CED.csv",
    "energy-input-aluminum-recycle.csv",
    "output_USA_allPV_installs.csv", "output_USA_SiPV_installs.csv",
    "output_USA_Si_marketshare.csv",
}
WORKBOOKS = {
    "Calculations-Installs-Subset-CommUtility.xlsx": 60_119,
    "RELOG_PV_ICE.xlsx": 3_134_469,
    "HistoricalCapacityWorld-QueryResult-PVCumCap.xlsx": 74_403,
    "energy-inputs-copper-maths.xlsx": 54_186,
    "3_3_Solar_Y2021.xlsx": 1_130_964,
    "InternationalAluminumInst-2019-LCI-energyGLO.xlsx": 12_677,
    "lbnl_thinfilm.xlsx": 10_000,
    "SF_reeds_alternates.xlsx": 19_029,
}
FOLDERS = {
    "testfolder": "/tmp/plots",
    "baselinesfolder": "/tmp/data/pv_ice",
    "baselinesFolder": "/tmp/data/pv_ice",
    "supportMatfolder": "/tmp/data/pv_ice/SupportingMaterial",
}
BASELINE = re.compile(r"baseline_[\w.-]+\.csv", re.ASCII)


def acquire(name):
    workbook = name in WORKBOOKS
    path = f"SupportingMaterial/{name}" if name in SUPPORTING or workbook else name
    url = BASE_URL + path
    try:
        data = fetch(url, WORKBOOKS.get(name, 80_000))
    except HTTPError as error:
        if error.code == 404:
            return name, None
        raise
    if workbook:
        if not is_zipfile(BytesIO(data)):
            raise ValueError(f"Unexpected PV-ICE workbook: {name}")
    elif b"\x00" in data or b"," not in data.splitlines()[0]:
        raise ValueError(f"Unexpected PV-ICE CSV: {name}")
    cache = RAW / "solar" / "inputs" / path
    cache.parent.mkdir(parents=True, exist_ok=True)
    if cache.exists() and cache.read_bytes() != data:
        raise ValueError(f"Pinned PV-ICE CSV changed: {name}")
    if not cache.exists():
        cache.write_bytes(data)
    return name, (f"data/pv_ice/{path}", data, {
        "url": url, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        "data_availability": "https://pmc.ncbi.nlm.nih.gov/articles/PMC8683597/",
    })


class LocalPaths(ast.NodeTransformer):
    def visit_Assign(self, node):
        target = node.targets[0]
        if len(node.targets) == 1 and isinstance(target, ast.Name) and target.id in FOLDERS:
            node.value = ast.Constant(FOLDERS[target.id])
            return node
        return self.generic_visit(node)

    def visit_BinOp(self, node):
        old = node.right
        if (
            isinstance(node.op, ast.Add)
            and isinstance(old, ast.Constant)
            and isinstance(old.value, str)
        ):
            tail = old.value.replace(chr(92), "/")
            if "/PV_ICE/baselines/" in tail:
                path = tail.split("/PV_ICE/baselines/", 1)[1]
                name = path.rsplit("/", 1)[-1]
                if (name in SUPPORTING or name in WORKBOOKS or BASELINE.fullmatch(path)
                        or re.fullmatch(r"SupportingMaterial/output[\w.-]+\.csv", path)):
                    return ast.Constant(f"/tmp/data/pv_ice/{path}")
            if (isinstance(node.left, ast.Name) and node.left.id == "supportMatfolder"
                    and tail.lstrip("/") in SUPPORTING | WORKBOOKS.keys()):
                return ast.Constant(f"/tmp/data/pv_ice/SupportingMaterial/{tail.lstrip('/')}")
        return self.generic_visit(node)

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            path = node.value.replace(chr(92), "/")
            if "/baselines/" in path:
                name = path.split("/baselines/", 1)[1]
                if BASELINE.fullmatch(name):
                    return ast.Constant(f"/tmp/data/pv_ice/{name}")
        return node


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--spreadsheets", action="store_true")
    modes.add_argument("--supporting-tables", action="store_true")
    modes.add_argument("--finish-workbooks", action="store_true")
    args = parser.parse_args()
    supporting = args.supporting_tables or args.finish_workbooks
    spreadsheets = args.spreadsheets or supporting
    environment = environment_receipt("spreadsheet" if spreadsheets else "statistics")
    image = replay.docker("image", "inspect", "--format", "{{.Id}}", environment["tag"]).strip()
    if image != environment["image_id"]:
        raise ValueError("Unexpected PV-ICE image")
    candidates, required = [], set()
    for row in json.loads((RAW / "screen.json").read_text()):
        if (row["repository"] != "NREL/PV_ICE" or row["revision"] != REVISION
                or row["screen"] != "QUEUED"):
            continue
        if args.supporting_tables and row["id"] not in {3808, 3835, 3838, 3840, 3843}:
            continue
        if args.finish_workbooks and row["id"] not in {3838, 3843}:
            continue
        text = "\n".join(cell["source"] for cell in row["cells"])
        baselines = set(re.findall(r"baseline_[\w.-]+\.csv", text, flags=re.ASCII))
        names = baselines | {name for name in SUPPORTING if name in text}
        if spreadsheets:
            names.update(name for name in WORKBOOKS if name in text)
        if args.supporting_tables and row["id"] == 3808:
            names.update(f"baseline_material_mass_{name}.csv" for name in (
                "glass", "aluminium_frames", "silver", "silicon", "copper", "encapsulant",
                "backsheet",
            ))
        if names:
            required.update(names)
            candidates.append((row, names))
    with ThreadPoolExecutor(max_workers=6) as pool:
        acquired = dict(pool.map(acquire, sorted(required)))
    provenance = (
        "solar-final-workbook-inputs.json" if args.finish_workbooks
        else "solar-supporting-inputs.json" if supporting
        else "solar-workbook-inputs.json" if spreadsheets else "solar-inputs.json"
    )
    replay.dump(HERE / provenance, {k: v[2] for k, v in acquired.items() if v})

    def run(item):
        row, names = item
        local = {acquired[name][0]: acquired[name][1] for name in names if acquired[name]}
        if not local:
            return
        cells = []
        changes = [{"input_route": "Pinned PV-ICE inputs in /tmp/data/pv_ice",
                    "simulation_workdir": FOLDERS["testfolder"]}]
        for cell in row["cells"]:
            before = ast.parse(cell["source"])
            source = ast.unparse(before)
            after = ast.unparse(LocalPaths().visit(before))
            normalized = after if source != after else cell["source"]
            replacements = ()
            if supporting and row["id"] == 3843:
                old = ".groupby('Operating Year').sum()"
                new = ".groupby('Operating Year').sum(numeric_only=True)"
                replacements = ((old, new),)
            elif args.finish_workbooks and row["id"] == 3838:
                replacements = (("df_mfg_energies['e_mfg_kWhpkg']", "mfg_energies_sum"),)
            for old, new in replacements:
                if old in normalized:
                    normalized = normalized.replace(old, new)
                    changes.append({"cell": cell["index"], "archived": old, "replacement": new})
            cells.append({**cell, "source": normalized})
        output = (
            "solar-final-workbooks" if args.finish_workbooks
            else "solar-workbook-support" if supporting
            else "solar-spreadsheets" if spreadsheets else "solar-supporting"
        )
        replay.attempt(
            row, cells, image, "scientific", output_root=RAW / output,
            local_data=local, reviewed_changes=changes,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(run, candidates))


if __name__ == "__main__":
    main()
