"""Build additional weighted and time-dependent sample-data analyses."""

import argparse
import sqlite3
from pathlib import Path

from scripts.build_network_tasks import build_batches
from scripts.build_zenodo_task_handoff import ROOT

DEMO = {
    "population_weighted_longevity": (20448, 2, "For each region and year, compute mean life expectancy "
                                      "weighted by country population, using only complete population and "
                                      "life expectancy pairs. Return region, year (string), population "
                                      "and life_years in region-year order."),
    "paired_growth": (20448, 2, "For each region retain countries with known population and life expectancy "
                      "in both 1964 and 2013. Compute life expectancy changes for that fixed cohort, "
                      "each country equally weighted. Return region, countries, improving (strictly "
                      "positive change), and mean_gain_years sorted by region."),
    "population_standardized_gain": (20448, 2, "Retain countries with known population and life expectancy in "
                                    "both 1964 and 2013. Estimate the mean 1964-to-2013 life expectancy "
                                    "change while holding country weights fixed at their 1964 populations. "
                                    "Return region, countries, baseline_population, and fixed_weight_gain_years."),
    "converging_longevity": (20448, 2, "Retain countries with known population and life expectancy in both years. "
                             "For each region return region, countries, span_1964_years, span_2013_years, "
                             "and change_in_span_years as the final minus initial max-minus-min span. "
                             "Sort by region."),
}
SST = {
    "daily_peak_hour": (986, 2, "Keep complete UTC days with all 48 readings. Identify the hour of "
                        "each day's highest temperature, breaking ties by earlier timestamp. "
                        "Return year_month, utc_hour (integer), and days for observed combinations "
                        "in increasing month-hour order."),
    "half_hour_gaps": (986, 2, "For each adjacent observation pair, count missing half-hours strictly "
                       "between its timestamps. Assign gaps to the month of the earlier observation. "
                       "Return year_month and missing_half_hours, including zero months with pairs."),
    "cold_run": (986, 2, "For each year-month find the longest consecutive run of half-hour "
                 "observations strictly below 5 degrees Celsius. Gaps and changes of month break "
                 "runs. Report year_month and longest_samples_below_5c, using zero for months with no run."),
    "thermal_exposure": (986, 2, "Use only adjacent observations exactly half an hour apart. "
                         "Assign each interval to its start month and hold the earlier temperature over it. "
                         "Above 10 degrees Celsius, accumulate the temperature excess times half an hour. "
                         "Return year_month, intervals (all eligible), and degree_hours by month."),
    "sharp_temperature_changes": (986, 2, "For successive observations spaced by exactly 30 minutes, "
                                  "measure signed temperature change. Assign each to the start month. "
                                  "Return year_month, intervals, biggest_rise_c, and biggest_drop_c, "
                                  "using positive magnitudes and zero if no change of that sign."),
}
COUNTY = {
    "state_weighted_rate": (20441, 3, "For each state or territory compute 100 times summed "
                            "unemployment divided by the summed civilian labor force. Compare it to "
                            "the mean reported rate weighting counties equally. Return state "
                            "(string), labor_force_rate, equal_county_rate, and weighted_minus_equal_pp."),
    "accounting_balance": (20441, 3, "Audit the identity civilian labor force equals employed plus "
                           "unemployed. For each state or territory return state (string), counties, "
                           "inconsistent (nonzero residual count), and signed_residual (sum of "
                           "labor force minus employed minus unemployed)."),
    "state_largest_labor_market": (20441, 3, "Find the county with the largest civilian labor force "
                                   "in each state or territory. Select the smallest FIPS in a tie. "
                                   "Return state and fips as strings plus share of the state's total "
                                   "civilian labor force represented by that county."),
    "texas_jobless_concentration": (20431, 3, "For Texas (state 48), identify the ten counties with "
                                    "largest unemployed populations. Sort by that count descending, "
                                    "then by FIPS. Return fips (string), unemployed, and state_share "
                                    "computed using all Texas counties as the denominator."),
}


def grouped_sql(rows, statements, views=()):
    fields = list(rows[0])
    with sqlite3.connect(":memory:") as database:
        database.execute("CREATE TABLE obs (" + ",".join(f'"{c}" TEXT' for c in fields) + ")")
        database.executemany("INSERT INTO obs VALUES (" + ",".join("?" for _ in fields) + ")",
                             (tuple(row[c] for c in fields) for row in rows))
        for view in views:
            database.execute(view)
        database.row_factory = sqlite3.Row
        return {method: [dict(r) for r in database.execute(sql)] for method, sql in statements.items()}


def demo_oracle(rows):
    return grouped_sql(rows, {
        "population_weighted_longevity": """
            SELECT region, year, sum(population) AS population,
                   sum(population*life_expectancy)/sum(population) AS life_years
            FROM filtered GROUP BY region,year ORDER BY region,year
        """,
        "paired_growth": """
            SELECT region, count(*) AS countries, sum(final>initial) AS improving,
                   avg(final-initial) AS mean_gain_years FROM endpoints GROUP BY region ORDER BY region
        """,
        "population_standardized_gain": """
            SELECT region, count(*) AS countries, sum(n) AS baseline_population,
                   sum(n*(final-initial))/sum(n) AS fixed_weight_gain_years
            FROM endpoints GROUP BY region ORDER BY region
        """,
        "converging_longevity": """
            SELECT region, count(*) AS countries,
                   max(initial)-min(initial) AS span_1964_years,
                   max(final)-min(final) AS span_2013_years,
                   (max(final)-min(final))-(max(initial)-min(initial)) AS change_in_span_years
            FROM endpoints GROUP BY region ORDER BY region
        """,
    }, ("""
        CREATE VIEW filtered AS
            SELECT country, year, region, cast(population AS INTEGER) AS population,
                   cast(life_expectancy AS REAL) AS life_expectancy
            FROM obs WHERE region IN ('East Asia & Pacific','South Asia')
                AND population<>'' AND life_expectancy<>''
    """, """
        CREATE VIEW endpoints AS
            SELECT a.region, a.population AS n, a.life_expectancy AS initial,
                   b.life_expectancy AS final
            FROM filtered a JOIN filtered b USING(country,region)
            WHERE a.year='1964' AND b.year='2013'
    """))


def sst_oracle(rows):
    return grouped_sql(rows, {
        "daily_peak_hour": """
            WITH ranked AS (
                SELECT year_month,hour, row_number() OVER (PARTITION BY day ORDER BY c DESC,stamp) AS k,
                       count(*) OVER (PARTITION BY day) AS n FROM valid
            ) SELECT year_month, cast(hour AS INTEGER) AS utc_hour, count(*) AS days
              FROM ranked WHERE k=1 AND n=48 GROUP BY year_month,hour ORDER BY year_month,hour
        """,
        "half_hour_gaps": """
            SELECT year_month, sum(spacing/1800-1) AS missing_half_hours FROM paired
            WHERE spacing IS NOT NULL GROUP BY year_month ORDER BY year_month
        """,
        "cold_run": """
            WITH cold AS (
                SELECT year_month,stamp - 1800*row_number() OVER (PARTITION BY year_month ORDER BY stamp)
                    AS segment FROM valid WHERE c<5
            ), runs AS (SELECT year_month,count(*) AS length FROM cold GROUP BY year_month,segment)
            SELECT valid.year_month, coalesce(max(length),0) AS longest_samples_below_5c
            FROM (SELECT DISTINCT year_month FROM valid) valid LEFT JOIN runs USING(year_month)
            GROUP BY valid.year_month ORDER BY valid.year_month
        """,
        "thermal_exposure": """
            SELECT year_month, count(*) AS intervals, sum(max(c-10,0)*0.5) AS degree_hours
            FROM paired WHERE spacing=1800 GROUP BY year_month ORDER BY year_month
        """,
        "sharp_temperature_changes": """
            SELECT year_month, count(*) AS intervals, max(0.0,max(next_c-c)) AS biggest_rise_c,
                   max(0.0,max(c-next_c)) AS biggest_drop_c FROM paired WHERE spacing=1800
            GROUP BY year_month ORDER BY year_month
        """,
    }, ("""
        CREATE VIEW valid AS SELECT unixepoch(time) AS stamp, day, year_month, hour,
               cast(temperature_c AS REAL) AS c FROM obs
    """, """
        CREATE VIEW paired AS SELECT year_month, c, lead(c) OVER (ORDER BY stamp) AS next_c,
               lead(stamp) OVER (ORDER BY stamp)-stamp AS spacing FROM valid
    """))


def county_oracle(rows):
    return grouped_sql(rows, {
        "state_weighted_rate": """
            SELECT state, 100.0*sum(unemployed)/sum(civilian_labor_force) AS labor_force_rate,
                   avg(unemployment_rate) AS equal_county_rate,
                   100.0*sum(unemployed)/sum(civilian_labor_force)-avg(unemployment_rate) AS weighted_minus_equal_pp
            FROM obs GROUP BY state ORDER BY state
        """,
        "accounting_balance": """
            SELECT state,count(*) AS counties,
                   sum(civilian_labor_force-employed-unemployed<>0) AS inconsistent,
                   sum(civilian_labor_force-employed-unemployed) AS signed_residual
            FROM obs GROUP BY state ORDER BY state
        """,
        "state_largest_labor_market": """
            WITH ranked AS (
                SELECT state, fips,
                       row_number() OVER (PARTITION BY state ORDER BY cast(civilian_labor_force AS INTEGER) DESC,fips) AS k,
                       1.0*civilian_labor_force/sum(civilian_labor_force) OVER (PARTITION BY state) AS share FROM obs
            ) SELECT state,fips,share FROM ranked WHERE k=1 ORDER BY state
        """,
        "texas_jobless_concentration": """
            SELECT fips,cast(unemployed AS INTEGER) AS unemployed,
                   1.0*unemployed/sum(unemployed) OVER () AS state_share
            FROM obs WHERE state='48' ORDER BY cast(unemployed AS INTEGER) DESC,fips LIMIT 10
        """,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT not in output.parents or output.exists():
        parser.error("Use a new output directory inside the project")
    families = (
        ("demographics", "gapminder.csv", DEMO, demo_oracle,
         "Use only the East Asia & Pacific and South Asia regions in this historical dataset. "),
        ("sst", "sst.csv", SST, sst_oracle,
         "Observations are in chronological order, timestamps are UTC, and temperatures are Celsius. "
         "Return month labels as YYYY-MM, sorted chronologically unless specified otherwise. "),
        ("counties", "county_unemployment.csv", COUNTY, county_oracle,
         "These are the counties represented in the historical 2009 extract. "
         "When returning one row per state, use ascending state-code order. "),
    )
    build_batches(args.archive, output, families, "panel_reference.py", "panel.csv")


if __name__ == "__main__":
    main()
