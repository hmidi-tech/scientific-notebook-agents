import csv


def mass_models(root):
    def masses(name):
        with (root / name).open(newline="") as stream:
            return {r["Segment"]: float(r["Mass"]) for r in csv.DictReader(stream, delimiter="\t")}

    d, f, m = (masses(name) for name in ("dempster.tsv", "female.tsv", "male.tsv"))
    pairs = (
        ("Foot", "Foot"),
        ("Leg", "Shank"),
        ("Thigh", "Thigh"),
        ("Pelvis", "Lower trunk"),
        ("Abdomen", "Middle trunk"),
        ("Thorax", "Upper trunk"),
        ("Trunk", "Trunk"),
        ("Upper arm", "Upper arm"),
        ("Forearm", "Forearm"),
        ("Hand", "Hand"),
        ("Head neck", "Head"),
    )
    return [
        ([new], [round(100 * (f[new] - d[old]) / d[old]), round(100 * (m[new] - d[old]) / d[old])])
        for old, new in pairs
    ]


if __name__ == "__main__":
    import json
    from pathlib import Path
    rows = mass_models(Path("benchmark/datasets"))
    destination = Path("pred_results") / 'mass_models.json'
    destination.parent.mkdir(exist_ok=True)
    values = [dict(key=key, values=metrics) for key, metrics in rows]
    destination.write_text(json.dumps(values, allow_nan=False) + "\n", encoding="utf-8")
