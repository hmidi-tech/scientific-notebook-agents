import csv


def rows(path, delimiter=","):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def width_tradeoffs(folder):
    widths = (2, 4, 6, 8)
    metrics = {width: rows(folder / f"width_{width}.csv")[0] for width in widths}
    initial = float(metrics[2]["test_mse"])
    out = []
    for width in widths:
        row = metrics[width]
        train, val, test = (float(row[field]) for field in ("train_mse", "val_mse", "test_mse"))
        out.append(
            ([str(width)], [test, test - train, test - val, 100 * (initial - test) / initial])
        )
    return out


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = width_tradeoffs(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'width_tradeoffs.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
