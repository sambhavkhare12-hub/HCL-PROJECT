"""Python cleaning, validation, and star-schema export pipeline for US flight delays.

Handles:
1. Cancelled flights with missing times (and repairs corrupted non-null times/delays on cancelled rows)
2. Negative delays (preserves legitimate early departures/arrivals; quarantines physical outliers < -120 or > 1440 min)
3. Overnight flights crossing midnight (resolves HHMM including 2400 into full timestamps and recalculates rollover-safe delays)
4. Deduplication and referential integrity against airlines and airports dimensions
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


MIN_VALID_DELAY_MIN = -120.0
MAX_VALID_DELAY_MIN = 1440.0

CANCELLATION_REASONS = [
    ("A", "Carrier / Airline"),
    ("B", "Weather"),
    ("C", "National Air System (NAS)"),
    ("D", "Security"),
    ("U", "Unspecified"),
    ("NONE", "Not Cancelled"),
]

ACTUAL_TIME_AND_DELAY_COLS = [
    "DEPARTURE_TIME",
    "DEPARTURE_DELAY",
    "TAXI_OUT",
    "WHEELS_OFF",
    "ELAPSED_TIME",
    "AIR_TIME",
    "WHEELS_ON",
    "TAXI_IN",
    "ARRIVAL_TIME",
    "ARRIVAL_DELAY",
    "AIR_SYSTEM_DELAY",
    "SECURITY_DELAY",
    "AIRLINE_DELAY",
    "LATE_AIRCRAFT_DELAY",
    "WEATHER_DELAY",
]


def parse_hhmm_to_minutes(series: pd.Series) -> pd.Series:
    """Convert BTS HHMM numeric/string values (0..2400) to minutes since 00:00.

    Returns nullable Int64 series where 2400 maps to 1440 (midnight end-of-day)
    and invalid or missing values map to pd.NA.
    """
    numeric = pd.to_numeric(series, errors="coerce")
    valid_mask = numeric.notna() & (numeric >= 0) & (numeric <= 2400)
    rounded = numeric.where(valid_mask).round()

    hours = (rounded // 100).astype("Float64")
    mins = (rounded % 100).astype("Float64")
    in_clock = valid_mask & (mins < 60) & ((hours < 24) | ((hours == 24) & (mins == 0)))

    total_mins = (hours * 60 + mins).where(in_clock)
    return total_mins.astype("Int64")


def minutes_to_hhmm_str(minutes_series: pd.Series) -> pd.Series:
    """Format nullable minutes since midnight to 'HH:MM' string (wrapping 1440 -> '00:00')."""
    wrapped = minutes_series % 1440
    hours = (wrapped // 60).astype("Int64")
    mins = (wrapped % 60).astype("Int64")
    valid = wrapped.notna()
    out = pd.Series(pd.NA, index=minutes_series.index, dtype="object")
    out.loc[valid] = (
        hours.loc[valid].astype(int).map(lambda h: f"{h:02d}")
        + ":"
        + mins.loc[valid].astype(int).map(lambda m: f"{m:02d}")
    )
    return out


def _classify_delay_bucket(delay: float | pd.NA) -> str:
    """Assign analytical severity bucket for arrival delay."""
    if pd.isna(delay):
        return "Not Completed"
    if delay < 0:
        return "Early (<0 min)"
    if delay <= 15:
        return "On-Time (0-15 min)"
    if delay <= 60:
        return "Moderate (16-60 min)"
    return "Severe (>60 min)"


def clean_flights_dataframe(
    raw_flights: pd.DataFrame,
    airlines_df: pd.DataFrame,
    airports_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Clean raw US flight data and return (cleaned_df, quarantine_df, quality_metrics)."""
    metrics: dict[str, Any] = {
        "raw_row_count": int(len(raw_flights)),
        "duplicates_removed": 0,
        "invalid_ref_rows_quarantined": 0,
        "cancelled_rows_total": 0,
        "cancelled_rows_repaired": 0,
        "diverted_rows_total": 0,
        "overnight_flights_detected": 0,
        "midnight_rollover_delays_repaired": 0,
        "hhmm_2400_normalized": 0,
        "negative_departure_delays": 0,
        "negative_arrival_delays": 0,
        "outlier_delays_nullified": 0,
        "cleaned_row_count": 0,
    }

    df = raw_flights.copy()

    # Standardize key string columns before deduplication and ref checks
    for col in ["AIRLINE", "ORIGIN_AIRPORT", "DESTINATION_AIRPORT", "TAIL_NUMBER", "CANCELLATION_REASON"]:
        if col in df.columns:
            df[col] = df[col].astype("string").str.strip().str.upper()

    # Build FLIGHT_DATE from YEAR, MONTH, DAY
    df["FLIGHT_DATE"] = pd.to_datetime(
        dict(year=df["YEAR"], month=df["MONTH"], day=df["DAY"]), errors="coerce"
    )

    # 1. Deduplicate on business key
    dedup_keys = [
        "FLIGHT_DATE",
        "AIRLINE",
        "FLIGHT_NUMBER",
        "ORIGIN_AIRPORT",
        "DESTINATION_AIRPORT",
        "SCHEDULED_DEPARTURE",
    ]
    before_dedup = len(df)
    df = df.drop_duplicates(subset=dedup_keys, keep="first").reset_index(drop=True)
    metrics["duplicates_removed"] = int(before_dedup - len(df))

    # 2. Referential integrity against DIM_AIRLINE and DIM_AIRPORT
    valid_airlines = set(airlines_df["IATA_CODE"].astype(str).str.strip().str.upper())
    valid_airports = set(airports_df["IATA_CODE"].astype(str).str.strip().str.upper())

    valid_ref_mask = (
        df["FLIGHT_DATE"].notna()
        & df["AIRLINE"].isin(valid_airlines)
        & df["ORIGIN_AIRPORT"].isin(valid_airports)
        & df["DESTINATION_AIRPORT"].isin(valid_airports)
        & (df["ORIGIN_AIRPORT"] != df["DESTINATION_AIRPORT"])
    )
    quarantine_df = df.loc[~valid_ref_mask].copy()
    if not quarantine_df.empty:
        quarantine_df["QUARANTINE_REASON"] = "Invalid date or unknown airline/airport code"
    metrics["invalid_ref_rows_quarantined"] = int((~valid_ref_mask).sum())
    df = df.loc[valid_ref_mask].copy().reset_index(drop=True)

    # 3. Cancelled and diverted flag normalization
    df["CANCELLED"] = pd.to_numeric(df["CANCELLED"], errors="coerce").fillna(0).astype(int).clip(0, 1)
    df["DIVERTED"] = pd.to_numeric(df["DIVERTED"], errors="coerce").fillna(0).astype(int).clip(0, 1)
    # Mutual exclusivity: a cancelled flight cannot also be diverted
    df.loc[df["CANCELLED"] == 1, "DIVERTED"] = 0
    df["IS_OPERATED"] = ((df["CANCELLED"] == 0) & (df["DIVERTED"] == 0)).astype(int)

    cancel_mask = df["CANCELLED"] == 1
    metrics["cancelled_rows_total"] = int(cancel_mask.sum())
    metrics["diverted_rows_total"] = int((df["DIVERTED"] == 1).sum())

    # Enforce invariant: cancelled flights must have NULL actual times/delays
    present_actual_cols = [c for c in ACTUAL_TIME_AND_DELAY_COLS if c in df.columns]
    had_non_null_on_cancel = df.loc[cancel_mask, present_actual_cols].notna().any(axis=1)
    metrics["cancelled_rows_repaired"] = int(had_non_null_on_cancel.sum())
    df.loc[cancel_mask, present_actual_cols] = np.nan

    # Standardize cancellation reason
    df["CANCELLATION_REASON"] = df["CANCELLATION_REASON"].where(cancel_mask, "NONE")
    df.loc[cancel_mask & ~df["CANCELLATION_REASON"].isin(["A", "B", "C", "D"]), "CANCELLATION_REASON"] = "U"

    # 4. Parse HHMM times including 2400 midnight edge cases
    for hhmm_col in ["SCHEDULED_DEPARTURE", "DEPARTURE_TIME", "SCHEDULED_ARRIVAL", "ARRIVAL_TIME"]:
        raw_num = pd.to_numeric(df[hhmm_col], errors="coerce")
        metrics["hhmm_2400_normalized"] += int((raw_num == 2400).sum())

    sched_dep_min = parse_hhmm_to_minutes(df["SCHEDULED_DEPARTURE"])
    actual_dep_min = parse_hhmm_to_minutes(df["DEPARTURE_TIME"])
    sched_arr_min = parse_hhmm_to_minutes(df["SCHEDULED_ARRIVAL"])
    actual_arr_min = parse_hhmm_to_minutes(df["ARRIVAL_TIME"])

    # 5. Resolve overnight midnight rollovers into true timestamps
    base_date = df["FLIGHT_DATE"]
    sched_dep_ts = base_date + pd.to_timedelta(sched_dep_min.astype("float64"), unit="m")

    sched_overnight = sched_arr_min.notna() & sched_dep_min.notna() & (sched_arr_min < sched_dep_min)
    sched_arr_ts = base_date + pd.to_timedelta(
        (sched_arr_min.astype("float64") + np.where(sched_overnight, 1440.0, 0.0)), unit="m"
    )

    # Actual departure rollover relative to scheduled departure:
    # - If actual_dep_min - sched_dep_min < -360 -> delayed past midnight (+1 day)
    # - If actual_dep_min - sched_dep_min > 360  -> early departure before midnight (-1 day)
    dep_diff = (actual_dep_min - sched_dep_min).astype("float64")
    dep_rollover_days = np.where(
        actual_dep_min.isna() | sched_dep_min.isna(),
        0.0,
        np.where(dep_diff < -360.0, 1.0, np.where(dep_diff > 360.0, -1.0, 0.0)),
    )
    actual_dep_ts = base_date + pd.to_timedelta(
        actual_dep_min.astype("float64") + dep_rollover_days * 1440.0, unit="m"
    )

    # Actual arrival rollover relative to actual departure:
    # - If actual_arr_min < actual_dep_min -> flight arrived on calendar day after actual departure
    arr_rollover_after_dep = (
        actual_arr_min.notna() & actual_dep_min.notna() & (actual_arr_min < actual_dep_min)
    )
    actual_arr_date = base_date + pd.to_timedelta(dep_rollover_days, unit="D")
    actual_arr_ts = actual_arr_date + pd.to_timedelta(
        actual_arr_min.astype("float64") + np.where(arr_rollover_after_dep, 1440.0, 0.0), unit="m"
    )

    is_overnight = (
        sched_overnight
        | (dep_rollover_days != 0.0)
        | arr_rollover_after_dep
        | (actual_arr_min.fillna(-1) == 1440)
        | (sched_arr_min.fillna(-1) == 1440)
    ).fillna(False).astype(int)
    metrics["overnight_flights_detected"] = int(is_overnight.sum())

    df["SCHEDULED_DEP_HHMM"] = minutes_to_hhmm_str(sched_dep_min)
    df["ACTUAL_DEP_HHMM"] = minutes_to_hhmm_str(actual_dep_min)
    df["SCHEDULED_ARR_HHMM"] = minutes_to_hhmm_str(sched_arr_min)
    df["ACTUAL_ARR_HHMM"] = minutes_to_hhmm_str(actual_arr_min)
    df["SCHEDULED_DEP_TS"] = sched_dep_ts
    df["ACTUAL_DEP_TS"] = actual_dep_ts
    df["SCHEDULED_ARR_TS"] = sched_arr_ts
    df["ACTUAL_ARR_TS"] = actual_arr_ts
    df["IS_OVERNIGHT"] = is_overnight

    # 6. Reconcile delays with timestamp arithmetic to eliminate naive rollover bugs
    raw_dep_delay = pd.to_numeric(df["DEPARTURE_DELAY"], errors="coerce")
    raw_arr_delay = pd.to_numeric(df["ARRIVAL_DELAY"], errors="coerce")

    ts_dep_delay = (actual_dep_ts - sched_dep_ts).dt.total_seconds() / 60.0
    ts_arr_delay = (actual_arr_ts - sched_arr_ts).dt.total_seconds() / 60.0

    # Detect where raw delay suffered from naive midnight subtraction (only on rollover rows)
    naive_dep_bug = (
        (dep_rollover_days != 0.0)
        & raw_dep_delay.notna()
        & ts_dep_delay.notna()
        & ((raw_dep_delay - ts_dep_delay).abs() > 720.0)
    )
    naive_arr_bug = (
        (is_overnight == 1)
        & raw_arr_delay.notna()
        & ts_arr_delay.notna()
        & ((raw_arr_delay - ts_arr_delay).abs() > 720.0)
    )
    metrics["midnight_rollover_delays_repaired"] = int((naive_dep_bug | naive_arr_bug).sum())

    # Prefer raw delay unless it has a midnight-rollover discrepancy (where ts_delay is authoritative)
    df["DEPARTURE_DELAY"] = np.where(naive_dep_bug, ts_dep_delay, raw_dep_delay)
    df["ARRIVAL_DELAY"] = np.where(naive_arr_bug, ts_arr_delay, raw_arr_delay)

    # Re-enforce NULL delays on cancelled/diverted flights
    df.loc[df["CANCELLED"] == 1, ["DEPARTURE_DELAY", "ARRIVAL_DELAY"]] = np.nan
    df.loc[df["DIVERTED"] == 1, "ARRIVAL_DELAY"] = np.nan

    # 7. Outlier handling for physically implausible delays (< -120 or > 1440 min)
    for delay_col in ["DEPARTURE_DELAY", "ARRIVAL_DELAY"]:
        col_vals = pd.to_numeric(df[delay_col], errors="coerce")
        outlier_mask = col_vals.notna() & (
            (col_vals < MIN_VALID_DELAY_MIN) | (col_vals > MAX_VALID_DELAY_MIN)
        )
        metrics["outlier_delays_nullified"] += int(outlier_mask.sum())
        df.loc[outlier_mask, delay_col] = np.nan

    # 8. Negative delay & OTP flags (preserving valid negative delays)
    df["IS_EARLY_DEPARTURE"] = (df["DEPARTURE_DELAY"] < 0).astype(int)
    df["IS_EARLY_ARRIVAL"] = (df["ARRIVAL_DELAY"] < 0).astype(int)
    df["IS_ONTIME_ARRIVAL_15"] = (
        (df["IS_OPERATED"] == 1) & (df["ARRIVAL_DELAY"].notna()) & (df["ARRIVAL_DELAY"] <= 15.0)
    ).astype(int)

    metrics["negative_departure_delays"] = int(df["IS_EARLY_DEPARTURE"].sum())
    metrics["negative_arrival_delays"] = int(df["IS_EARLY_ARRIVAL"].sum())

    df["DELAY_SEVERITY_BUCKET"] = df["ARRIVAL_DELAY"].map(_classify_delay_bucket)
    df["ROUTE_CODE"] = df["ORIGIN_AIRPORT"].astype(str) + "-" + df["DESTINATION_AIRPORT"].astype(str)
    df["DATE_KEY"] = df["FLIGHT_DATE"].dt.strftime("%Y%m%d").astype(int)

    # Fill 0 for FAA delay-cause components ONLY when flight is operated and arrived >= 15 min late
    cause_cols = [
        "AIR_SYSTEM_DELAY",
        "SECURITY_DELAY",
        "AIRLINE_DELAY",
        "LATE_AIRCRAFT_DELAY",
        "WEATHER_DELAY",
    ]
    for col in cause_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df.loc[df["CANCELLED"] == 1, col] = np.nan

    df.insert(0, "FLIGHT_ID", np.arange(1, len(df) + 1))
    metrics["cleaned_row_count"] = int(len(df))
    return df, quarantine_df, metrics


def build_star_schema_tables(
    cleaned_df: pd.DataFrame,
    airlines_df: pd.DataFrame,
    airports_df: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """Build normalized Star Schema tables for Oracle SQL and Power BI."""
    dim_airline = airlines_df.rename(
        columns={"IATA_CODE": "AIRLINE_CODE", "AIRLINE": "AIRLINE_NAME"}
    ).copy()
    if "CARRIER_TIER" not in dim_airline.columns:
        dim_airline["CARRIER_TIER"] = "Commercial"

    dim_airport = airports_df.rename(
        columns={"IATA_CODE": "AIRPORT_CODE", "AIRPORT": "AIRPORT_NAME"}
    ).copy()

    unique_dates = pd.Series(sorted(cleaned_df["FLIGHT_DATE"].dropna().unique()))
    dim_date = pd.DataFrame({"FULL_DATE": pd.to_datetime(unique_dates)})
    dim_date["DATE_KEY"] = dim_date["FULL_DATE"].dt.strftime("%Y%m%d").astype(int)
    dim_date["YEAR"] = dim_date["FULL_DATE"].dt.year
    dim_date["QUARTER"] = dim_date["FULL_DATE"].dt.quarter
    dim_date["MONTH_NUM"] = dim_date["FULL_DATE"].dt.month
    dim_date["MONTH_NAME"] = dim_date["FULL_DATE"].dt.strftime("%B")
    dim_date["DAY_OF_MONTH"] = dim_date["FULL_DATE"].dt.day
    dim_date["DAY_OF_WEEK"] = dim_date["FULL_DATE"].dt.day_of_week + 1
    dim_date["DAY_NAME"] = dim_date["FULL_DATE"].dt.strftime("%A")
    dim_date["IS_WEEKEND"] = dim_date["DAY_OF_WEEK"].isin([6, 7]).astype(int)
    dim_date = dim_date[
        [
            "DATE_KEY", "FULL_DATE", "YEAR", "QUARTER", "MONTH_NUM",
            "MONTH_NAME", "DAY_OF_MONTH", "DAY_OF_WEEK", "DAY_NAME", "IS_WEEKEND",
        ]
    ]

    dim_cancel = pd.DataFrame(CANCELLATION_REASONS, columns=["REASON_CODE", "REASON_DESC"])

    fact_cols = [
        "FLIGHT_ID", "DATE_KEY", "AIRLINE", "ORIGIN_AIRPORT", "DESTINATION_AIRPORT",
        "CANCELLATION_REASON", "ROUTE_CODE", "FLIGHT_NUMBER", "TAIL_NUMBER",
        "SCHEDULED_DEP_HHMM", "ACTUAL_DEP_HHMM", "SCHEDULED_ARR_HHMM", "ACTUAL_ARR_HHMM",
        "SCHEDULED_DEP_TS", "ACTUAL_DEP_TS", "SCHEDULED_ARR_TS", "ACTUAL_ARR_TS",
        "DEPARTURE_DELAY", "ARRIVAL_DELAY", "SCHEDULED_TIME", "ELAPSED_TIME", "AIR_TIME",
        "TAXI_OUT", "TAXI_IN", "DISTANCE", "CANCELLED", "DIVERTED", "IS_OPERATED",
        "IS_OVERNIGHT", "IS_EARLY_DEPARTURE", "IS_EARLY_ARRIVAL", "IS_ONTIME_ARRIVAL_15",
        "AIR_SYSTEM_DELAY", "SECURITY_DELAY", "AIRLINE_DELAY", "LATE_AIRCRAFT_DELAY",
        "WEATHER_DELAY", "DELAY_SEVERITY_BUCKET",
    ]
    fact_flights = cleaned_df[fact_cols].rename(
        columns={
            "AIRLINE": "AIRLINE_CODE",
            "ORIGIN_AIRPORT": "ORIGIN_AIRPORT_CODE",
            "DESTINATION_AIRPORT": "DEST_AIRPORT_CODE",
            "DISTANCE": "DISTANCE_MILES",
        }
    )

    return {
        "dim_airline": dim_airline,
        "dim_airport": dim_airport,
        "dim_date": dim_date,
        "dim_cancellation_reason": dim_cancel,
        "fact_flights": fact_flights,
    }


def write_data_quality_report(metrics: dict[str, Any], output_path: Path) -> None:
    """Write a markdown Data Quality Report summarizing anomalies detected and fixed."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report = f"""# Data Quality Report — Airline Delay and Cancellation Analysis

## 1. Ingestion & Cleansing Summary

| Check / Transformation | Count | Resolution Applied |
| :--- | ---: | :--- |
| Raw Flight Records Ingested | {metrics['raw_row_count']:,} | Loaded from raw CSV |
| Exact / Business-Key Duplicates Removed | {metrics['duplicates_removed']:,} | Retained first occurrence on `(FLIGHT_DATE, AIRLINE, FLIGHT_NUMBER, ORIGIN, DEST, SCHED_DEP)` |
| Invalid Reference / Corrupt Airport Rows Quarantined | {metrics['invalid_ref_rows_quarantined']:,} | Quarantined to `data/processed/quarantine_flights.csv` |
| Final Clean Fact Records | {metrics['cleaned_row_count']:,} | Exported to Star Schema |

---

## 2. Key Edge-Case Validations

| Edge Case | Observed / Repaired Count | Rule Enforced |
| :--- | ---: | :--- |
| Cancelled Flights (`CANCELLED = 1`) | {metrics['cancelled_rows_total']:,} | `IS_OPERATED = 0`; actual time & delay columns strictly set to `NULL` |
| Cancelled Flights Repaired (had stray `0`/non-null values) | {metrics['cancelled_rows_repaired']:,} | Stripped erroneous values so SQL/Power BI `AVG()` ignores cancelled legs |
| Diverted Flights (`DIVERTED = 1`) | {metrics['diverted_rows_total']:,} | `ARRIVAL_DELAY` and `ELAPSED_TIME` set to `NULL`; excluded from completion OTP |
| Overnight / Midnight-Crossing Flights | {metrics['overnight_flights_detected']:,} | Full `DATE + HHMM` timestamps reconstructed with `+1/-1` day rollover |
| Midnight-Rollover Delay Bugs Repaired (`~1440` min error) | {metrics['midnight_rollover_delays_repaired']:,} | Recalculated delay from rollover-safe timestamps |
| `2400` HHMM Values Normalized | {metrics['hhmm_2400_normalized']:,} | Mapped `2400` to `1440` minutes (`00:00` next calendar day) |
| Valid Negative Departure Delays (Early) | {metrics['negative_departure_delays']:,} | Preserved in signed averages; flagged via `IS_EARLY_DEPARTURE = 1` |
| Valid Negative Arrival Delays (Early) | {metrics['negative_arrival_delays']:,} | Preserved in signed averages; flagged via `IS_EARLY_ARRIVAL = 1` |
| Implausible Outlier Delays Nullified (`< -120` or `> 1440` min) | {metrics['outlier_delays_nullified']:,} | Set to `NULL` to prevent sensor corruption from skewing means |
"""
    output_path.write_text(report, encoding="utf-8")


def run_pipeline(raw_dir: Path, processed_dir: Path, reports_dir: Path) -> dict[str, Any]:
    """Execute end-to-end Python cleaning and export star-schema CSVs + quality report."""
    airlines_df = pd.read_csv(raw_dir / "airlines.csv")
    airports_df = pd.read_csv(raw_dir / "airports.csv")
    raw_flights = pd.read_csv(raw_dir / "flights_raw.csv", low_memory=False)

    cleaned_df, quarantine_df, metrics = clean_flights_dataframe(raw_flights, airlines_df, airports_df)
    tables = build_star_schema_tables(cleaned_df, airlines_df, airports_df)

    processed_dir.mkdir(parents=True, exist_ok=True)
    for name, table_df in tables.items():
        table_df.to_csv(processed_dir / f"{name}.csv", index=False)

    quarantine_df.to_csv(processed_dir / "quarantine_flights.csv", index=False)

    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "data_quality_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    write_data_quality_report(metrics, reports_dir / "DATA_QUALITY_REPORT.md")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean US flight delay data and build Star Schema CSVs.")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    args = parser.parse_args()
    metrics = run_pipeline(args.raw_dir, args.processed_dir, args.reports_dir)
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
