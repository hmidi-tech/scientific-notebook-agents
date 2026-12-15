"""Small synthetic controls for computations and the Simo export allowlist."""

import csv

import pytest

from scripts import noaa_precipitation_oracle
from scripts.build_battery_log_handoff import INPUT_COLUMNS, THRESHOLDS, exact_units, prepare_log
from scripts.build_zenodo_task_handoff import independent_oracle, project_csv
from scripts.extend_handoff import split_public


def private_template(name):
    """Curator templates are kept out of Git; skip when they were not restored."""
    return pytest.importorskip(
        f"experiments.zenodo_task_handoff.{name}",
        reason=f"private curator template {name}.py is not restored",
    )


def test_synthetic_ecdf_with_ties():
    result = independent_oracle(
        "group,value\na,2\na,1\na,1\na,\n",
        {"group": ["group"], "statistics": {}, "ecdf": "value"},
    )
    assert result == [
        {"group": "a", "value": 1.0, "cumulative_fraction": 2 / 3},
        {"group": "a", "value": 2.0, "cumulative_fraction": 1.0},
    ]


def test_synthetic_readability_counts_files_once():
    result = independent_oracle(
        "vars\na;b;abc\nr;R;long\nxy;valid\n",
        {"group": [], "statistics": {"vars": ["files_with_short_names"]}},
    )
    assert result == [{"vars_files_with_short_names": 2}]


def test_synthetic_join_filters_unmatched_and_old_rows():
    contents, malformed, out_of_scope = project_csv(
        b"doi,files\nx,4\ny,8\nz,9\n",
        {"join": {"key": "doi", "column": "year", "first_year": 2015}},
        ["year", "files"],
        right=b"doi,year\nx,2016\ny,2014\n",
    )
    assert (contents, malformed, out_of_scope) == ("year,files\n2016,4\n", 0, 2)


def test_synthetic_blinded_merge_rejects_curator_code():
    members = {
        "matched_tasks/task_synthetic/task_instruction.txt": b"Return an aggregate.",
        "matched_tasks/task_synthetic/datasets/input.csv": b"x\n1\n",
    }
    assert "benchmark/datasets/input.csv" in split_public(members, local=True)["task_synthetic"]
    members["matched_tasks/task_synthetic/gold_program.py"] = b"pass"
    with pytest.raises(ValueError, match="Unexpected solver file"):
        split_public(members, local=True)


def test_synthetic_battery_log_signs_boundaries_and_clocks():
    battery_log_reference = private_template("battery_log_reference")
    rows = [",".join(INPUT_COLUMNS)]
    for index in range(20):
        clock = 22 if index == 19 else index
        power = 1 if index % 2 else -1
        rows.append(
            f"1,1,{index / 1000:.3f},{clock / 1000:.3f},2.50000,{power},"
            f"{index / 100000:.5f},{index / 50000:.5f}"
        )
    projected, oracle, samples = prepare_log(("\n".join(rows) + "\n").encode())
    assert samples == 20
    assert oracle["energy_flow"] == [
        {"absorbed_wh": 19 / 7_200_000, "delivered_wh": 19 / 7_200_000}
    ]
    assert oracle["voltage_exposure"][1] == {"band": 1, "duration_ms": 19}
    assert oracle["capacity_by_voltage"][1] == {
        "band": 1,
        "charge_ah": 0.00019,
        "discharge_ah": 0.00038,
    }
    assert oracle["clock_consistency"] == [
        {
            "step": 1,
            "intervals": 19,
            "median_ms": 1.0,
            "p95_ms": 1,
            "maximum_ms": 1,
            "clock_disagreements": 1,
        }
    ]
    functions = {
        "energy_flow": battery_log_reference.energy,
        "voltage_exposure": battery_log_reference.exposure,
        "capacity_by_voltage": battery_log_reference.capacity,
        "clock_consistency": battery_log_reference.timing,
    }
    for family, function in functions.items():
        projected[family].seek(0)
        reader = csv.reader(projected[family])
        next(reader)
        actual = function((tuple(map(int, row)) for row in reader), THRESHOLDS)
        for measured, expected in zip(actual, oracle[family], strict=True):
            assert measured == pytest.approx(expected)


def test_synthetic_measurement_unit_conversion_is_exact():
    assert exact_units("-0.00001", 5) == -1
    assert exact_units("1.23E-3", 5) == 123
    with pytest.raises(ValueError, match="cannot be represented"):
        exact_units("0.000001", 5)


def test_synthetic_precipitation_totals_include_leap_day_and_keep_first_tie():
    noaa_precipitation_reference = private_template("noaa_precipitation_reference")
    rows = [
        (f"{year}-{month:02d}", (1250, 1250, 1250, 1250))
        for year in range(1981, 2025)
        for month in range(1, 13)
    ]
    reference_rows = [(int(date[:4]), int(date[5:7]), sum(corners)) for date, corners in rows]
    for family, function in noaa_precipitation_reference.METHODS.items():
        expected = noaa_precipitation_oracle.evaluate(family, rows)
        for actual, gold in zip(function(reference_rows), expected, strict=True):
            assert actual == pytest.approx(gold)
    (trend,) = noaa_precipitation_oracle.evaluate("precip_annual_trend", rows)
    assert trend["median_annual_mm"] == 365 * 1.25
    assert trend["wettest_year"] == 1984
    (dry,) = noaa_precipitation_oracle.evaluate("precip_dry_episodes", rows)
    assert dry == {"episodes": 0, "longest_episode_months": 0, "largest_deficit_mm": 0}
