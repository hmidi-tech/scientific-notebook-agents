"""Recover scan extraction and momentum transfer from notebook 6959."""

import math


def recover(inputs):
    columns = None
    active = False
    rows = []
    for line in inputs["example.spec"].splitlines():
        if line.startswith("#S "):
            if active:
                break
            active = line.split()[1] == "1046"
        elif active and line.startswith("#L "):
            columns = line.split()[1:]
        elif active and columns and line.strip() and not line.startswith(("#", "@")):
            parts = line.split()
            if len(parts) != len(columns):
                raise ValueError("Unexpected number of scan columns")
            rows.append(dict(zip(columns, parts)))
    if len(rows) < 4:
        raise ValueError("Expected scan 1046 with more than three points")
    values = []
    for row in rows[3:]:
        theta = math.radians(float(row["tt"]) / 2)
        q = 4 * math.pi / 0.6889 * math.sin(theta)
        values.append({
            "key": [int(row["Pt_No"])],
            "values": [q, float(row["p100k_roi2"]), float(row["atten_position"])],
        })
    return {"status": "EXECUTED", "rows": values}
