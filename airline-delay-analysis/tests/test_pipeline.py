"""Automated test suite covering key edge cases and Python-vs-SQL acceptance criteria."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from analytics import (
    BENCHMARK_AIRLINES,
    MIN_ROUTE_FLIGHTS,
    compute_airline_kpis,
    compute_airport_kpis,
    compute_monthly_kpis,
    compute_top_worst_routes,
)
from cleaning import (
    build_star_schema_tables,
    clean_flights_dataframe,
    minutes_to_hhmm_str,
    parse_hhmm_to_minutes,
)
from generate_sample_data import generate_dataset


@pytest.fixture()
def reference_dims() -> tuple[pd.DataFrame, pd.DataFrame]:
    airlines = pd.DataFrame(
        [
            ("AA", "American Airlines Inc.", "Legacy"),
            ("DL", "Delta Air Lines Inc.", "Legacy"),
            ("UA", "United Air Lines Inc.", "Legacy"),
        ],
        columns=["IATA_CODE", "AIRLINE", "CARRIER_TIER"],
    )
    airports = pd.DataFrame(
        [
            ("EWR", "Newark", "Newark", "NJ", "USA", 40.69, -74.17),
            ("ORD", "O'Hare", "Chicago", "IL", "USA", 41.97, -87.90),
            ("SFO", "San Francisco", "San Francisco", "CA", "USA", 37.62, -122.38),
        ],
        columns=["IATA_CODE", "AIRPORT", "CITY", "STATE", "COUNTRY", "LATITUDE", "LONGITUDE"],
    )
    return airlines, airports


def _base_row(**overrides) -> dict:
    row = {
        "YEAR": 2024,
        "MONTH": 6,
        "DAY": 15,
        "DAY_OF_WEEK": 6,
        "AIRLINE": "AA",
        "FLIGHT_NUMBER": 101,
        "TAIL_NUMBER": "N101AA",
        "ORIGIN_AIRPORT": "EWR",
        "DESTINATION_AIRPORT": "ORD",
        "SCHEDULED_DEPARTURE": 1000,
        "DEPARTURE_TIME": 1010.0,
        "DEPARTURE_DELAY": 10.0,
        "TAXI_OUT": 15.0,
        "WHEELS_OFF": 1025.0,
        "SCHEDULED_TIME": 140.0,
        "ELAPSED_TIME": 145.0,
        "AIR_TIME": 120.0,
        "DISTANCE": 719,
        "WHEELS_ON": 1225.0,
        "TAXI_IN": 10.0,
        "SCHEDULED_ARRIVAL": 1220,
        "ARRIVAL_TIME": 1235.0,
        "ARRIVAL_DELAY": 15.0,
        "DIVERTED": 0,
        "CANCELLED": 0,
        "CANCELLATION_REASON": np.nan,
        "AIR_SYSTEM_DELAY": np.nan,
        "SECURITY_DELAY": np.nan,
        "AIRLINE_DELAY": np.nan,
        "LATE_AIRCRAFT_DELAY": np.nan,
        "WEATHER_DELAY": np.nan,
    }
    row.update(overrides)
    return row


def test_cancelled_flights_with_no_times_and_corrupt_zeros(reference_dims) -> None:
    """Cancelled flights must retain NULL actual times/delays and repair stray 0s."""
    airlines, airports = reference_dims
    raw = pd.DataFrame(
        [
            # Normal cancelled flight with NaN times
            _base_row(
                FLIGHT_NUMBER=201,
                DEPARTURE_TIME=np.nan,
                DEPARTURE_DELAY=np.nan,
                TAXI_OUT=np.nan,
                WHEELS_OFF=np.nan,
                ELAPSED_TIME=np.nan,
                AIR_TIME=np.nan,
                WHEELS_ON=np.nan,
                TAXI_IN=np.nan,
                ARRIVAL_TIME=np.nan,
                ARRIVAL_DELAY=np.nan,
                CANCELLED=1,
                CANCELLATION_REASON="B",
            ),
            # Corrupt cancelled flight with erroneous 0.0 delays
            _base_row(
                FLIGHT_NUMBER=202,
                DEPARTURE_TIME=1000.0,
                DEPARTURE_DELAY=0.0,
                ARRIVAL_TIME=1220.0,
                ARRIVAL_DELAY=0.0,
                ELAPSED_TIME=140.0,
                CANCELLED=1,
                CANCELLATION_REASON=np.nan,
            ),
            # Operated flight for average verification
            _base_row(FLIGHT_NUMBER=203, DEPARTURE_DELAY=20.0, ARRIVAL_DELAY=30.0),
        ]
    )

    cleaned, _, metrics = clean_flights_dataframe(raw, airlines, airports)
    cancelled = cleaned[cleaned["CANCELLED"] == 1]

    assert len(cancelled) == 2
    assert metrics["cancelled_rows_repaired"] == 1
    assert (cancelled["IS_OPERATED"] == 0).all()
    assert cancelled["DEPARTURE_DELAY"].isna().all()
    assert cancelled["ARRIVAL_DELAY"].isna().all()
    assert cancelled["ACTUAL_DEP_TS"].isna().all()
    assert cancelled["ACTUAL_ARR_TS"].isna().all()
    assert list(cancelled["CANCELLATION_REASON"]) == ["B", "U"]
    # Average arrival delay must reflect ONLY the operated flight (30.0), not 30/3 = 10.0
    assert pytest.approx(cleaned["ARRIVAL_DELAY"].mean(), abs=1e-6) == 30.0


def test_negative_delays_preserved_and_outliers_nullified(reference_dims) -> None:
    """Valid early departures/arrivals stay negative; extreme glitches (< -120) are nullified."""
    airlines, airports = reference_dims
    raw = pd.DataFrame(
        [
            _base_row(
                FLIGHT_NUMBER=301,
                DEPARTURE_TIME=952.0,
                DEPARTURE_DELAY=-8.0,
                ARRIVAL_TIME=1205.0,
                ARRIVAL_DELAY=-15.0,
            ),
            _base_row(
                FLIGHT_NUMBER=302,
                DEPARTURE_DELAY=-250.0,
                ARRIVAL_DELAY=-999.0,
            ),
        ]
    )

    cleaned, _, metrics = clean_flights_dataframe(raw, airlines, airports)

    early = cleaned.loc[cleaned["FLIGHT_NUMBER"] == 301].iloc[0]
    assert early["DEPARTURE_DELAY"] == -8.0
    assert early["ARRIVAL_DELAY"] == -15.0
    assert early["IS_EARLY_DEPARTURE"] == 1
    assert early["IS_EARLY_ARRIVAL"] == 1
    assert early["IS_ONTIME_ARRIVAL_15"] == 1
    assert early["DELAY_SEVERITY_BUCKET"] == "Early (<0 min)"

    corrupt = cleaned.loc[cleaned["FLIGHT_NUMBER"] == 302].iloc[0]
    assert pd.isna(corrupt["DEPARTURE_DELAY"])
    assert pd.isna(corrupt["ARRIVAL_DELAY"])
    assert metrics["outlier_delays_nullified"] == 2


def test_overnight_flights_midnight_rollover_and_2400(reference_dims) -> None:
    """Overnight red-eyes and delayed post-midnight departures resolve exact timestamps."""
    airlines, airports = reference_dims
    raw = pd.DataFrame(
        [
            # Case A: Scheduled red-eye 23:45 -> 06:15 next day, arrives 5 min early at 06:10
            _base_row(
                FLIGHT_NUMBER=401,
                ORIGIN_AIRPORT="SFO",
                DESTINATION_AIRPORT="EWR",
                SCHEDULED_DEPARTURE=2345,
                DEPARTURE_TIME=2350.0,
                DEPARTURE_DELAY=5.0,
                SCHEDULED_ARRIVAL=615,
                ARRIVAL_TIME=610.0,
                ARRIVAL_DELAY=-5.0,
            ),
            # Case B: Delayed past midnight (sched 23:50, actual 00:20) with naive -2330 raw bug
            _base_row(
                FLIGHT_NUMBER=402,
                SCHEDULED_DEPARTURE=2350,
                DEPARTURE_TIME=20.0,
                DEPARTURE_DELAY=-2330.0,
                SCHEDULED_ARRIVAL=130,
                ARRIVAL_TIME=205.0,
                ARRIVAL_DELAY=75.0,
            ),
            # Case C: 2400 HHMM arrival time representation
            _base_row(
                FLIGHT_NUMBER=403,
                SCHEDULED_DEPARTURE=2130,
                DEPARTURE_TIME=2130.0,
                DEPARTURE_DELAY=0.0,
                SCHEDULED_ARRIVAL=2355,
                ARRIVAL_TIME=2400.0,
                ARRIVAL_DELAY=5.0,
            ),
        ]
    )

    cleaned, _, metrics = clean_flights_dataframe(raw, airlines, airports)
    assert metrics["overnight_flights_detected"] == 3
    assert metrics["midnight_rollover_delays_repaired"] >= 1
    assert metrics["hhmm_2400_normalized"] == 1

    r1 = cleaned.loc[cleaned["FLIGHT_NUMBER"] == 401].iloc[0]
    assert r1["IS_OVERNIGHT"] == 1
    assert r1["SCHEDULED_ARR_TS"] == pd.Timestamp("2024-06-16 06:15:00")
    assert r1["ACTUAL_ARR_TS"] == pd.Timestamp("2024-06-16 06:10:00")
    assert r1["ARRIVAL_DELAY"] == -5.0

    r2 = cleaned.loc[cleaned["FLIGHT_NUMBER"] == 402].iloc[0]
    assert r2["ACTUAL_DEP_TS"] == pd.Timestamp("2024-06-16 00:20:00")
    assert r2["DEPARTURE_DELAY"] == 30.0
    assert r2["ACTUAL_ARR_TS"] > r2["ACTUAL_DEP_TS"]

    # Verify HHMM helpers directly
    parsed = parse_hhmm_to_minutes(pd.Series([0, 5, 2359, 2400, np.nan]))
    assert list(parsed.dropna()) == [0, 5, 1439, 1440]
    assert minutes_to_hhmm_str(parsed).iloc[3] == "00:00"


def test_end_to_end_python_vs_sql_parity(tmp_path: Path) -> None:
    """Verify Python and SQL aggregations match for 3 airlines, airport, month, and Top 5 routes."""
    raw_dir = tmp_path / "raw"
    generate_dataset(raw_dir, n_flights=2500, seed=7)

    airlines_df = pd.read_csv(raw_dir / "airlines.csv")
    airports_df = pd.read_csv(raw_dir / "airports.csv")
    raw_flights = pd.read_csv(raw_dir / "flights_raw.csv", low_memory=False)

    cleaned_df, quarantine_df, metrics = clean_flights_dataframe(raw_flights, airlines_df, airports_df)
    tables = build_star_schema_tables(cleaned_df, airlines_df, airports_df)

    assert metrics["duplicates_removed"] > 0
    assert metrics["cancelled_rows_total"] > 0
    assert metrics["overnight_flights_detected"] > 0
    assert len(quarantine_df) >= 1

    fact = tables["fact_flights"]
    py_airlines = compute_airline_kpis(fact, tables["dim_airline"])
    py_airports = compute_airport_kpis(fact, tables["dim_airport"])
    py_monthly = compute_monthly_kpis(fact, tables["dim_date"])
    py_top5 = compute_top_worst_routes(fact, top_n=5, min_flights=MIN_ROUTE_FLIGHTS)

    # Load into SQLite Star Schema and execute SQL aggregations mirroring Oracle queries
    conn = sqlite3.connect(":memory:")
    for name, df in tables.items():
        df.to_sql(name.upper(), conn, index=False, if_exists="replace")

    sql_bench = pd.read_sql_query(
        """
        SELECT
            a.AIRLINE_CODE,
            COUNT(*) AS TOTAL_FLIGHTS,
            ROUND(AVG(f.DEPARTURE_DELAY), 2) AS AVG_DEPARTURE_DELAY,
            ROUND(AVG(f.ARRIVAL_DELAY), 2) AS AVG_ARRIVAL_DELAY,
            ROUND(SUM(f.CANCELLED) * 100.0 / COUNT(*), 2) AS CANCELLATION_RATE_PCT
        FROM FACT_FLIGHTS f
        JOIN DIM_AIRLINE a ON f.AIRLINE_CODE = a.AIRLINE_CODE
        WHERE a.AIRLINE_CODE IN ('AA', 'DL', 'UA')
        GROUP BY a.AIRLINE_CODE
        ORDER BY a.AIRLINE_CODE
        """,
        conn,
    )
    py_bench = (
        py_airlines[py_airlines["AIRLINE_CODE"].isin(BENCHMARK_AIRLINES)]
        .sort_values("AIRLINE_CODE")
        .reset_index(drop=True)
    )
    assert list(sql_bench["AIRLINE_CODE"]) == ["AA", "DL", "UA"]
    for col in ["TOTAL_FLIGHTS", "AVG_DEPARTURE_DELAY", "AVG_ARRIVAL_DELAY", "CANCELLATION_RATE_PCT"]:
        assert np.allclose(sql_bench[col].to_numpy(), py_bench[col].to_numpy(), atol=0.01)

    sql_monthly = pd.read_sql_query(
        """
        SELECT
            d.MONTH_NUM,
            ROUND(AVG(f.ARRIVAL_DELAY), 2) AS AVG_ARRIVAL_DELAY,
            ROUND(SUM(f.CANCELLED) * 100.0 / COUNT(*), 2) AS CANCELLATION_RATE_PCT
        FROM FACT_FLIGHTS f
        JOIN DIM_DATE d ON f.DATE_KEY = d.DATE_KEY
        GROUP BY d.MONTH_NUM
        ORDER BY d.MONTH_NUM
        """,
        conn,
    )
    assert len(sql_monthly) == len(py_monthly) == 12
    assert np.allclose(sql_monthly["AVG_ARRIVAL_DELAY"], py_monthly["AVG_ARRIVAL_DELAY"], atol=0.01)
    assert np.allclose(sql_monthly["CANCELLATION_RATE_PCT"], py_monthly["CANCELLATION_RATE_PCT"], atol=0.01)

    sql_airports = pd.read_sql_query(
        """
        SELECT
            ORIGIN_AIRPORT_CODE,
            ROUND(AVG(DEPARTURE_DELAY), 2) AS AVG_DEPARTURE_DELAY,
            ROUND(SUM(CANCELLED) * 100.0 / COUNT(*), 2) AS CANCELLATION_RATE_PCT
        FROM FACT_FLIGHTS
        GROUP BY ORIGIN_AIRPORT_CODE
        ORDER BY AVG_DEPARTURE_DELAY DESC, ORIGIN_AIRPORT_CODE ASC
        """,
        conn,
    )
    assert len(sql_airports) == len(py_airports)

    sql_top5 = pd.read_sql_query(
        f"""
        SELECT
            ROUTE_CODE,
            COUNT(*) AS TOTAL_FLIGHTS,
            ROUND(AVG(ARRIVAL_DELAY), 2) AS AVG_ARRIVAL_DELAY,
            ROUND(SUM(CANCELLED) * 100.0 / COUNT(*), 2) AS CANCELLATION_RATE_PCT
        FROM FACT_FLIGHTS
        GROUP BY ROUTE_CODE
        HAVING COUNT(*) >= {MIN_ROUTE_FLIGHTS}
        ORDER BY AVG_ARRIVAL_DELAY DESC, CANCELLATION_RATE_PCT DESC
        LIMIT 5
        """,
        conn,
    )
    assert len(sql_top5) == len(py_top5) == 5
    assert list(sql_top5["ROUTE_CODE"]) == list(py_top5["ROUTE_CODE"])
    conn.close()
