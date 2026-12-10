"""Create an audited local source archive from pinned Bokeh dataset extracts."""

import argparse
import csv
import gzip
import io
import json
from decimal import Decimal
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from scripts.build_zenodo_task_handoff import ARCHIVE, ROOT, encoded, sha

RAW = ROOT / "data/raw/task-sampledata-09"
LICENSES = {
    "airport_routes": ("PUBLIC_DOMAIN", "https://docs.bokeh.org/en/3.10.2/docs/reference/sampledata.html#airport-routes"),
    "gapminder": ("CC-BY-2.0", "https://docs.bokeh.org/en/3.10.2/docs/reference/sampledata.html#gapminder"),
    "sea_surface_temperature": ("LicenseRef-NERACOOS", "https://data.neracoos.org/erddap/info/B01_ocean_agg/index.html"),
    "unemployment": ("US_GOVERNMENT_PUBLIC_DOMAIN", "https://www.bls.gov/opub/copyright-information.htm"),
    "les_mis": ("LicenseRef-Stanford-GraphBase AND BSD-3-Clause", "https://www-cs-faculty.stanford.edu/~knuth/sgb.html"),
}
FOLDER = "inputs/bokeh-reviewed/"
STATISTICS_LICENSES = {
    "anscombe": ("PUBLIC_DOMAIN", "https://docs.bokeh.org/en/3.10.2/docs/reference/sampledata.html#anscombe"),
    "stocks": ("PUBLIC_DOMAIN", "https://docs.bokeh.org/en/3.10.2/docs/reference/sampledata.html#stocks"),
    "autompg": ("CC0-1.0", "https://docs.bokeh.org/en/3.10.2/docs/reference/sampledata.html#autompg"),
    "iris": ("CC0-1.0", "https://docs.bokeh.org/en/3.10.2/docs/reference/sampledata.html#iris"),
}
DIAMONDS_HASH = "206d846ce4cbedad7f5c129f62d2cbfa5f705d50056e6cca48eab3de8ca56569"


def csv_records(data, name):
    return list(csv.DictReader(io.StringIO(data[name].decode(), newline="")))


def table(columns, rows):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def project_airports(data):
    airports = {r["AirportID"]: r for r in csv_records(data, "airports.csv")}
    seen = set()
    for row in csv_records(data, "routes.csv.gz"):
        origin, destination = airports[row["SourceID"]], airports[row["DestinationID"]]
        key = row["Airline"], row["Source"], row["Destination"]
        if key in seen or origin["IATA"] != key[1] or destination["IATA"] != key[2]:
            raise ValueError("Airport route data have a duplicate or inconsistent key")
        seen.add(key)
        yield (*key, origin["City"], destination["City"], origin["Latitude"], origin["Longitude"],
               destination["Latitude"], destination["Longitude"], origin["Altitude"], destination["Altitude"])


def build_projections(data):
    regions = {row["Country"]: row["Group"] for row in csv_records(data, "gapminder_regions.csv")}
    population = [
        (row["country"], row["year"], regions[row["country"]], row["fertility"],
         row["life_expectancy"], row["population"])
        for row in csv_records(data, "gapminder.csv.gz") if row["country"] in regions
    ]
    temperature = []
    for row in csv_records(data, "sea_surface_temperature.csv.gz"):
        stamp = row["time (UTC)"]
        temperature.append((stamp, stamp[:10], stamp[:7], stamp[5:7], stamp[11:13],
                            row["temperature (celsius)"]))
    counties = []
    for _, state, county, name, year, labor, employed, unemployed, rate in csv.reader(
        io.StringIO(data["unemployment09.csv.gz"].decode(), newline="")
    ):
        counties.append((state, state+county, name, year, labor.strip().replace(",", ""),
                         employed.strip().replace(",", ""), unemployed.strip().replace(",", ""), rate))
    graph = json.loads(data["les_mis.json"])
    nodes = graph["nodes"]
    links = [(nodes[r["source"]]["name"], nodes[r["target"]]["name"], r["value"]) for r in graph["links"]]
    return {
        "routes.csv": ("airport_routes", table(
            ("carrier", "origin", "destination", "origin_city", "destination_city", "origin_lat",
             "origin_lon", "destination_lat", "destination_lon", "origin_alt_ft", "destination_alt_ft"),
            project_airports(data),
        )),
        "gapminder.csv": ("gapminder", table(
            ("country", "year", "region", "fertility", "life_expectancy", "population"), population,
        )),
        "sst.csv": ("sea_surface_temperature", table(
            ("time", "day", "year_month", "month", "hour", "temperature_c"), temperature,
        )),
        "county_unemployment.csv": ("unemployment", table(
            ("state", "fips", "county", "year", "civilian_labor_force", "employed", "unemployed",
             "unemployment_rate"), counties,
        )),
        "character_encounters.csv": ("les_mis", table(("source", "target", "weight"), links)),
    }


def statistics_projections(data):
    source = csv.reader(io.StringIO(data["anscombe.csv"].decode()))
    next(source)
    anscombe = []
    for i, row in enumerate(source, 1):
        anscombe.extend((label, i, row[2*k].strip(), row[2*k+1].strip())
                        for k, label in enumerate(("I", "II", "III", "IV")))
    stocks = csv_records(data, "stocks.csv.gz")
    return {
        "anscombe.csv": ("anscombe", table(("dataset", "observation", "x", "y"), anscombe)),
        "stocks.csv": ("stocks", table(
            ("ticker", "date", "year", "month", "open", "high", "low", "close", "volume", "adjusted_close"),
            ((r["Ticker"], r["Date"], r["Date"][:4], r["Date"][:7], r["Open"], r["High"], r["Low"],
              r["Close"], r["Volume"], r["Adj Close"]) for r in stocks),
        )),
        "bokeh_autompg.csv": ("autompg", data["auto-mpg.csv"]),
        "bokeh_iris.csv": ("iris", data["iris.csv"]),
    }


def reviewed_diamonds():
    original = (RAW / "diamonds-3522106.csv").read_bytes()
    if sha(original) != DIAMONDS_HASH:
        raise ValueError("Pinned Zenodo diamond dataset hash mismatch")
    seaborn = ROOT / "data/raw/track-b-python-campaign/inputs/seaborn/diamonds.csv"
    columns = ("carat", "cut", "color", "clarity", "depth", "table", "price", "x", "y", "z")
    categories = {"cut", "color", "clarity"}
    def normalized(rows):
        return [tuple(row[key] if key in categories else Decimal(row[key]) for key in columns)
                for row in rows]
    zenodo_rows = list(csv.DictReader(io.StringIO(original.decode()), delimiter="\t"))
    with seaborn.open(newline="") as stream:
        if normalized(zenodo_rows) != normalized(csv.DictReader(stream)):
            raise ValueError("The notebook's cached diamonds table differs from the CC-BY version")
    content = table(columns, (tuple(row[key] for key in columns) for row in zenodo_rows))
    receipt = {
        "license": "CC-BY-4.0", "terms_url": "https://zenodo.org/records/3522106#rights",
        "attribution": "Hadley Wickham, Dataset: Diamonds from Hadley's ggplot2, Zenodo, 2019.",
        "url": "https://zenodo.org/records/3522106/files/diamonds.csv",
        "source_sha256": DIAMONDS_HASH, "sha256": sha(content),
        "projection": "Tab-separated transport converted to CSV; records matched the notebook's cached table.",
    }
    return content, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--statistics", action="store_true")
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists():
        parser.error("Use a new output archive inside the project")
    upstream = json.loads((RAW / "upstream-commit.json").read_text())["sha"]
    sources = json.loads((RAW / "datasets.json").read_text())["datasets"]
    licenses = LICENSES | STATISTICS_LICENSES if args.statistics else LICENSES
    records = {row["module"]: row for row in sources if row["module"] in licenses}
    tree = {Path(row["path"]).name: row["path"]
            for row in json.loads((RAW / "upstream-tree.json").read_text())["tree"]}
    data = {}
    for row in records.values():
        for name, expected in row["sha256"].items():
            contents = (RAW / name).read_bytes()
            if sha(contents) != expected:
                raise ValueError(f"Pinned dataset hash mismatch: {name}")
            data[name] = gzip.decompress(contents) if name.endswith(".gz") else contents
            raw_hash = row.get("uncompressed_sha256", {}).get(name)
            if raw_hash and sha(data[name]) != raw_hash:
                raise ValueError(f"Uncompressed dataset hash mismatch: {name}")
    url = f"https://raw.githubusercontent.com/bokeh/bokeh_sampledata/{upstream}/"
    with ZipFile(ARCHIVE) as source, ZipFile(out, "x", ZIP_DEFLATED) as output:
        previous_catalog = json.loads(source.read("inputs/index.json"))
        for name in source.namelist():
            if name != "inputs/index.json":
                output.writestr(name, source.read(name))
        projections = build_projections(data)
        if args.statistics:
            projections.update(statistics_projections(data))
        for name, (module, content) in projections.items():
            reference = records[module]
            license_id, terms = licenses[module]
            path = FOLDER + name
            files = reference["sha256"]
            previous_catalog[path] = {
                "license": license_id, "terms_url": terms,
                "attribution": reference["attribution"], "sha256": sha(content),
                "url": url + tree[next(iter(files))],
                "pinned_source_files": [{"url": url + tree[filename], "sha256": checksum}
                                        for filename, checksum in files.items()],
                "license_receipt": url + "licenses/datasets.json",
                "projection": "Normalized, column-selected task input from the named archived sample.",
            }
            if reference.get("license_text"):
                previous_catalog[path]["license_text"] = reference["license_text"]
            if module == "les_mis":
                path_notice = RAW / "LicenseRef-Stanford-GraphBase.txt"
                previous_catalog[path]["license_text"] = path_notice.read_text()
            output.writestr(path, content)
        if args.statistics:
            content, receipt = reviewed_diamonds()
            name = FOLDER + "diamonds.csv"
            previous_catalog[name] = receipt
            output.writestr(name, content)
        output.writestr("inputs/index.json", encoded(previous_catalog))
    print(f"Prepared {out.name} with {len(records)} independently attributed datasets.")


if __name__ == "__main__":
    main()
