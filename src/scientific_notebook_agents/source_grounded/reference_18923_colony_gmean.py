"""Source-derived reference: notebook 18923 (carboxecoli anaerobic heatmap).

Extracted from the original notebook cell 2 at commit
93c206d735ded50c5afe362109c50dd72986c301 (flamholz/carboxecoli, MIT).

Original pandas/scipy code (verbatim scientific content preserved)::

    from scipy.stats.mstats import gmean
    cts_df = pd.read_excel('data/sup_figs/031819_CCMB1_anaerobic_colony_counts.xlsx')
    mean_cts = cts_df.groupby(['cond', 'short_name']).CFU_od_ml.apply(gmean)
    square_cts = mean_cts.unstack(level=1)
    square_cts[square_cts == 0] = np.NaN

Scientific seed reproduced here, standard library only:

* Joint grouping by ``(cond, short_name)`` (condition and strain together) of
  the CFU-per-OD-per-mL measurement ``CFU_od_ml``.
* Geometric mean of each joint group, reproducing ``scipy.stats.mstats.gmean``
  on the positive measurements. A group that contains a zero collapses to a
  geometric mean of ``0.0`` (the product contains a zero factor), exactly as
  scipy returns before the notebook maps those zeros to NaN for display. This
  reference preserves the source's zero behavior and does **not** impute or drop
  missing values: rows with a blank ``cond``, ``short_name`` or ``CFU_od_ml``
  are excluded from the grouping, matching pandas dropping NaN group keys and
  NaN aggregands.

Reading the ``.xlsx`` uses only :mod:`zipfile` and :mod:`xml.etree` because the
pinned Docker reference image carries no openpyxl. The reference emits one
output row per joint group, sorted lexicographically by ``[cond, short_name]``,
with a single value ``[geometric_mean_cfu_od_ml]``.
"""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

INPUT_NAME = "anaerobic_colony_counts.xlsx"


def _column_index(cell_ref: str) -> int:
    letters = "".join(ch for ch in cell_ref if ch.isalpha())
    index = 0
    for ch in letters:
        index = index * 26 + (ord(ch) - ord("A") + 1)
    return index - 1


def _read_xlsx(path: Path) -> list[dict[str, object]]:
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall(f"{ns}si"):
                shared.append("".join(node.text or "" for node in item.iter(f"{ns}t")))
        root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        raw_rows: list[dict[int, object]] = []
        for row in root.iter(f"{ns}row"):
            cells: dict[int, object] = {}
            for cell in row.findall(f"{ns}c"):
                index = _column_index(cell.get("r"))
                kind = cell.get("t")
                value_node = cell.find(f"{ns}v")
                if value_node is None or value_node.text is None:
                    value: object = None
                elif kind == "s":
                    value = shared[int(value_node.text)]
                else:
                    value = value_node.text
                cells[index] = value
            raw_rows.append(cells)
    if not raw_rows:
        raise ValueError("Empty spreadsheet")
    width = max((max(cells) + 1) if cells else 0 for cells in raw_rows)
    header = [raw_rows[0].get(i) for i in range(width)]
    records = []
    for cells in raw_rows[1:]:
        records.append({header[i]: cells.get(i) for i in range(width)})
    return records


def _gmean(values: list[float]) -> float:
    """Reproduce scipy.stats.mstats.gmean: a zero factor yields 0.0."""
    if any(value < 0 for value in values):
        raise ValueError("Geometric mean of negative measurement")
    if any(value == 0 for value in values):
        return 0.0
    return math.exp(sum(math.log(value) for value in values) / len(values))


def compute(base: Path) -> list[tuple[list[str], list[float]]]:
    records = _read_xlsx(base / "anaerobic_colony_counts.xlsx")
    for required in ("cond", "short_name", "CFU_od_ml"):
        if required not in records[0]:
            raise ValueError(f"Spreadsheet missing required column {required!r}")
    groups: dict[tuple[str, str], list[float]] = {}
    for record in records:
        cond = record.get("cond")
        strain = record.get("short_name")
        cfu = record.get("CFU_od_ml")
        if cond in (None, "") or strain in (None, "") or cfu in (None, ""):
            continue
        value = float(cfu)
        if not math.isfinite(value):
            raise ValueError("Non-finite CFU measurement")
        groups.setdefault((str(cond), str(strain)), []).append(value)
    result = []
    for key in sorted(groups):
        mean = _gmean(groups[key])
        if not math.isfinite(mean):
            raise ValueError("Non-finite geometric mean")
        result.append(([key[0], key[1]], [mean]))
    return result


OUTPUT_NAME = "source_18923_colony_gmean.json"


def main(base: Path) -> None:
    rows = compute(base)
    destination = Path("pred_results") / OUTPUT_NAME
    destination.parent.mkdir(exist_ok=True)
    payload = [{"key": key, "values": values} for key, values in rows]
    destination.write_text(json.dumps(payload, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path("benchmark/datasets"))
