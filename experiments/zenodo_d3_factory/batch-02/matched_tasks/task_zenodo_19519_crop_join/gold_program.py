import csv


def rows(path, delimiter=","):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def crop_join(folder):
    """Recover the original 2018 satellite–weather join and crop label encoding."""
    weather = rows(folder / "weather.csv")
    harmonics = rows(folder / "harmonics.csv")
    keys = ("uniqueID", "lat", "lon", "gridID", "state", "fips5")
    numeric = {"lat", "lon", "gridID", "fips5"}
    weather_fields = [name for name in weather[0] if name.endswith("_2018")]

    def join_key(row):
        return tuple(float(row[k]) if k in numeric else row[k] for k in keys)

    complete = {
        join_key(record) for record in weather if all(record[k] for k in (*keys, *weather_fields))
    }
    out = []
    for row in harmonics:
        if not row["cropland"] or not row["BLUE_constant"] or row["year"] != "2018":
            continue
        code = int(row["cropland"])
        if join_key(row) in complete and (code <= 60 or 66 <= code <= 77 or code >= 196):
            encoded = {1: 1, 5: 5}.get(code, 0)
            out.append(([row["uniqueID"]], [code, encoded, float(row["GCVI_constant"])]))
    return sorted(out)


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = crop_join(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'crop_join.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
