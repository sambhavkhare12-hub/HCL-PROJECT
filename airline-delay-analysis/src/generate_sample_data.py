"""Generate a realistic US Flight Delay raw dataset (BTS / Kaggle schema).

Includes intentional data-quality anomalies to exercise the cleaning pipeline:
- Cancelled flights with missing times (plus a few corrupted zero-filled rows)
- Negative delays (both valid early departures/arrivals and extreme outliers)
- Overnight / red-eye flights crossing midnight (including 2400 HHMM formatting)
- Duplicate records and unstandardized / unknown airport codes
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd


AIRLINES = [
    ("AA", "American Airlines Inc.", "Legacy"),
    ("DL", "Delta Air Lines Inc.", "Legacy"),
    ("UA", "United Air Lines Inc.", "Legacy"),
    ("WN", "Southwest Airlines Co.", "Low-Cost"),
    ("B6", "JetBlue Airways", "Low-Cost"),
    ("AS", "Alaska Airlines Inc.", "Regional/Full"),
    ("NK", "Spirit Air Lines", "Ultra Low-Cost"),
    ("F9", "Frontier Airlines Inc.", "Ultra Low-Cost"),
]

AIRPORTS = [
    ("ATL", "Hartsfield-Jackson Atlanta International Airport", "Atlanta", "GA", "USA", 33.6407, -84.4277),
    ("ORD", "Chicago O'Hare International Airport", "Chicago", "IL", "USA", 41.9742, -87.9073),
    ("DFW", "Dallas/Fort Worth International Airport", "Dallas-Fort Worth", "TX", "USA", 32.8998, -97.0403),
    ("DEN", "Denver International Airport", "Denver", "CO", "USA", 39.8561, -104.6737),
    ("LAX", "Los Angeles International Airport", "Los Angeles", "CA", "USA", 33.9416, -118.4085),
    ("JFK", "John F. Kennedy International Airport", "New York", "NY", "USA", 40.6413, -73.7781),
    ("SFO", "San Francisco International Airport", "San Francisco", "CA", "USA", 37.6213, -122.3790),
    ("SEA", "Seattle-Tacoma International Airport", "Seattle", "WA", "USA", 47.4502, -122.3088),
    ("MCO", "Orlando International Airport", "Orlando", "FL", "USA", 28.4312, -81.3081),
    ("LAS", "Harry Reid International Airport", "Las Vegas", "NV", "USA", 36.0840, -115.1537),
    ("CLT", "Charlotte Douglas International Airport", "Charlotte", "NC", "USA", 35.2144, -80.9473),
    ("EWR", "Newark Liberty International Airport", "Newark", "NJ", "USA", 40.6895, -74.1745),
    ("BOS", "Boston Logan International Airport", "Boston", "MA", "USA", 42.3656, -71.0096),
    ("MIA", "Miami International Airport", "Miami", "FL", "USA", 25.7959, -80.2870),
    ("PHX", "Phoenix Sky Harbor International Airport", "Phoenix", "AZ", "USA", 33.4342, -112.0116),
]

# Airline operational profiles: (mean_dep_delay, std_dep_delay, cancel_rate)
AIRLINE_PROFILES = {
    "AA": (11.5, 28.0, 0.022),
    "DL": (6.2, 22.0, 0.011),
    "UA": (10.4, 26.0, 0.019),
    "WN": (12.8, 25.0, 0.024),
    "B6": (16.5, 32.0, 0.031),
    "AS": (4.8, 19.0, 0.010),
    "NK": (17.2, 34.0, 0.035),
    "F9": (18.9, 36.0, 0.038),
}

# Congestion penalties by airport (minutes) and seasonal multiplier by month
AIRPORT_CONGESTION = {
    "EWR": 9.5, "ORD": 7.8, "JFK": 7.2, "SFO": 6.0, "BOS": 4.5,
    "DEN": 4.0, "DFW": 3.5, "MIA": 3.2, "MCO": 2.8, "LAS": 2.5,
    "ATL": 1.8, "CLT": 1.5, "LAX": 1.2, "PHX": 0.5, "SEA": 0.2,
}

MONTH_DELAY_ADD = {
    1: 4.5, 2: 3.0, 3: 1.0, 4: -1.5, 5: 0.5, 6: 6.5,
    7: 7.5, 8: 5.0, 9: -2.5, 10: -2.0, 11: 0.0, 12: 6.0,
}

# High-disruption route pairs so Top 5 worst routes emerge clearly and consistently
TROUBLE_ROUTES = {
    ("EWR", "ORD"): 24.0,
    ("JFK", "SFO"): 21.0,
    ("ORD", "BOS"): 19.5,
    ("EWR", "MCO"): 18.0,
    ("DEN", "JFK"): 17.5,
}


def _minutes_to_hhmm(minutes_from_midnight: int) -> int:
    """Convert integer minutes [0, 1439] (or 1440 -> 2400) to BTS HHMM integer."""
    m = int(minutes_from_midnight) % 1440
    hours, mins = divmod(m, 60)
    return hours * 100 + mins


def generate_dataset(output_dir: Path, n_flights: int = 12000, seed: int = 42) -> dict[str, Path]:
    """Generate airlines.csv, airports.csv, and flights_raw.csv into output_dir."""
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    airlines_df = pd.DataFrame(AIRLINES, columns=["IATA_CODE", "AIRLINE", "CARRIER_TIER"])
    airports_df = pd.DataFrame(
        AIRPORTS,
        columns=["IATA_CODE", "AIRPORT", "CITY", "STATE", "COUNTRY", "LATITUDE", "LONGITUDE"],
    )

    airline_codes = airlines_df["IATA_CODE"].tolist()
    airline_weights = np.array([0.16, 0.17, 0.15, 0.19, 0.09, 0.08, 0.08, 0.08])
    airport_codes = airports_df["IATA_CODE"].tolist()

    # Build weighted route pool ensuring trouble routes have >= 45 flights
    all_routes = [(o, d) for o in airport_codes for d in airport_codes if o != d]
    route_weights = np.array(
        [4.5 if r in TROUBLE_ROUTES else 1.0 for r in all_routes], dtype=float
    )
    route_weights /= route_weights.sum()

    dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")
    chosen_dates = pd.to_datetime(rng.choice(dates, size=n_flights))
    chosen_airlines = rng.choice(airline_codes, size=n_flights, p=airline_weights)
    chosen_route_idx = rng.choice(len(all_routes), size=n_flights, p=route_weights)

    records: list[dict] = []
    for i in range(n_flights):
        dt = pd.Timestamp(chosen_dates[i])
        airline = str(chosen_airlines[i])
        origin, dest = all_routes[int(chosen_route_idx[i])]
        mean_dep, std_dep, base_cancel = AIRLINE_PROFILES[airline]

        month = int(dt.month)
        route_penalty = TROUBLE_ROUTES.get((origin, dest), 0.0)
        congestion = 0.65 * AIRPORT_CONGESTION[origin] + 0.35 * AIRPORT_CONGESTION[dest]
        seasonal = MONTH_DELAY_ADD[month]

        # Force ~8% explicit overnight / red-eye departures (22:15 - 23:55)
        if rng.random() < 0.08:
            sched_dep_min = int(rng.integers(22 * 60 + 15, 23 * 60 + 56))
        else:
            sched_dep_min = int(rng.integers(5 * 60 + 30, 22 * 60 + 15))

        distance = int(rng.integers(260, 2650))
        sched_air_time = int(round(distance / 7.8 + rng.integers(12, 28)))
        sched_taxi_out = int(rng.integers(10, 24))
        sched_taxi_in = int(rng.integers(5, 14))
        sched_elapsed = sched_air_time + sched_taxi_out + sched_taxi_in
        sched_arr_min = (sched_dep_min + sched_elapsed) % 1440

        cancel_prob = base_cancel + (0.015 if month in (1, 6, 7, 12) else 0.0) + (
            0.025 if (origin, dest) in TROUBLE_ROUTES else 0.0
        )
        is_cancelled = int(rng.random() < cancel_prob)
        is_diverted = 0 if is_cancelled else int(rng.random() < 0.004)

        flight_num = int(rng.integers(100, 9999))
        tail_num = f"N{rng.integers(100, 999)}{airline}"

        row = {
            "YEAR": int(dt.year),
            "MONTH": month,
            "DAY": int(dt.day),
            "DAY_OF_WEEK": int(dt.day_of_week) + 1,
            "AIRLINE": airline,
            "FLIGHT_NUMBER": flight_num,
            "TAIL_NUMBER": tail_num,
            "ORIGIN_AIRPORT": origin,
            "DESTINATION_AIRPORT": dest,
            "SCHEDULED_DEPARTURE": _minutes_to_hhmm(sched_dep_min),
            "DEPARTURE_TIME": np.nan,
            "DEPARTURE_DELAY": np.nan,
            "TAXI_OUT": np.nan,
            "WHEELS_OFF": np.nan,
            "SCHEDULED_TIME": sched_elapsed,
            "ELAPSED_TIME": np.nan,
            "AIR_TIME": np.nan,
            "DISTANCE": distance,
            "WHEELS_ON": np.nan,
            "TAXI_IN": np.nan,
            "SCHEDULED_ARRIVAL": _minutes_to_hhmm(sched_arr_min),
            "ARRIVAL_TIME": np.nan,
            "ARRIVAL_DELAY": np.nan,
            "DIVERTED": is_diverted,
            "CANCELLED": is_cancelled,
            "CANCELLATION_REASON": np.nan,
            "AIR_SYSTEM_DELAY": np.nan,
            "SECURITY_DELAY": np.nan,
            "AIRLINE_DELAY": np.nan,
            "LATE_AIRCRAFT_DELAY": np.nan,
            "WEATHER_DELAY": np.nan,
        }

        if is_cancelled:
            row["CANCELLATION_REASON"] = str(rng.choice(["A", "B", "C", "D"], p=[0.38, 0.34, 0.25, 0.03]))
        else:
            # Right-skewed departure delay with genuine negative (early) values
            raw_shift = rng.normal(mean_dep + congestion + seasonal + route_penalty - 4.0, std_dep * 0.55)
            extra_tail = rng.exponential(18.0) if rng.random() < 0.22 else 0.0
            dep_delay = int(round(max(-28.0, raw_shift + extra_tail)))

            # Keep ~20% negative/early departures realistic (-1 to -18 min)
            if dep_delay < 0 and rng.random() < 0.35:
                dep_delay = int(rng.integers(-15, 0))

            actual_dep_min = sched_dep_min + dep_delay
            taxi_out = max(5, sched_taxi_out + int(round(rng.normal(2.0 if dep_delay > 15 else 0.0, 4.0))))
            air_time = max(25, sched_air_time + int(round(rng.normal(-2.5, 7.0))))
            taxi_in = max(3, sched_taxi_in + int(round(rng.normal(0.0, 2.5))))
            elapsed = taxi_out + air_time + taxi_in

            wheels_off_min = actual_dep_min + taxi_out
            wheels_on_min = wheels_off_min + air_time
            actual_arr_min = actual_dep_min + elapsed
            arr_delay = dep_delay + (elapsed - sched_elapsed)

            row["DEPARTURE_TIME"] = _minutes_to_hhmm(actual_dep_min)
            row["DEPARTURE_DELAY"] = float(dep_delay)
            row["TAXI_OUT"] = float(taxi_out)
            row["WHEELS_OFF"] = _minutes_to_hhmm(wheels_off_min)

            if not is_diverted:
                row["ELAPSED_TIME"] = float(elapsed)
                row["AIR_TIME"] = float(air_time)
                row["WHEELS_ON"] = _minutes_to_hhmm(wheels_on_min)
                row["TAXI_IN"] = float(taxi_in)
                row["ARRIVAL_TIME"] = _minutes_to_hhmm(actual_arr_min)
                row["ARRIVAL_DELAY"] = float(arr_delay)

                if arr_delay >= 15:
                    total_cause = int(arr_delay)
                    w_air = int(round(total_cause * 0.32))
                    w_late = int(round(total_cause * 0.36))
                    w_nas = int(round(total_cause * 0.22))
                    w_wx = int(round(total_cause * 0.08))
                    w_sec = max(0, total_cause - (w_air + w_late + w_nas + w_wx))
                    row["AIRLINE_DELAY"] = float(w_air)
                    row["LATE_AIRCRAFT_DELAY"] = float(w_late)
                    row["AIR_SYSTEM_DELAY"] = float(w_nas)
                    row["WEATHER_DELAY"] = float(w_wx)
                    row["SECURITY_DELAY"] = float(w_sec)

        records.append(row)

    flights_df = pd.DataFrame(records)

    # Inject controlled anomalies to validate cleaning & data-quality reporting:
    # 1) Corrupted cancelled rows that erroneously contain 0.0 delay
    cancelled_idx = flights_df.index[flights_df["CANCELLED"] == 1].tolist()
    if len(cancelled_idx) >= 5:
        flights_df.loc[cancelled_idx[:5], "DEPARTURE_DELAY"] = 0.0
        flights_df.loc[cancelled_idx[:5], "ARRIVAL_DELAY"] = 0.0

    # 2) Extreme sensor-glitch negative delays (< -120 min) on non-cancelled rows
    non_cancel_idx = flights_df.index[(flights_df["CANCELLED"] == 0) & (flights_df["DIVERTED"] == 0)].tolist()
    if len(non_cancel_idx) >= 6:
        flights_df.loc[non_cancel_idx[:3], "ARRIVAL_DELAY"] = -999.0
        flights_df.loc[non_cancel_idx[3:6], "DEPARTURE_DELAY"] = -240.0

    # 3) Naive midnight rollover bug where DEPARTURE_TIME is 0015 after 2350 & raw delay was recorded as -1415
    overnight_candidates = flights_df.index[
        (flights_df["CANCELLED"] == 0) & (flights_df["SCHEDULED_DEPARTURE"] >= 2330)
    ].tolist()
    if len(overnight_candidates) >= 4:
        idx_o = overnight_candidates[:4]
        flights_df.loc[idx_o, "DEPARTURE_TIME"] = 15.0
        flights_df.loc[idx_o, "DEPARTURE_DELAY"] = flights_df.loc[idx_o, "DEPARTURE_TIME"] - flights_df.loc[idx_o, "SCHEDULED_DEPARTURE"]

    # 4) 2400 HHMM representation edge cases
    if len(non_cancel_idx) >= 12:
        flights_df.loc[non_cancel_idx[8:11], "ARRIVAL_TIME"] = 2400.0

    # 5) Whitespace / lowercase airport codes & 4 unknown airport codes
    if len(non_cancel_idx) >= 20:
        flights_df.loc[non_cancel_idx[12:16], "ORIGIN_AIRPORT"] = " atl "
        flights_df.loc[non_cancel_idx[16:20], "DESTINATION_AIRPORT"] = "ZZZ"

    # 6) Exact duplicate rows (25 duplicates)
    dups = flights_df.sample(n=min(25, len(flights_df)), random_state=seed)
    flights_df = pd.concat([flights_df, dups], ignore_index=True)

    airlines_path = output_dir / "airlines.csv"
    airports_path = output_dir / "airports.csv"
    flights_path = output_dir / "flights_raw.csv"

    airlines_df.to_csv(airlines_path, index=False)
    airports_df.to_csv(airports_path, index=False)
    flights_df.to_csv(flights_path, index=False)

    return {"airlines": airlines_path, "airports": airports_path, "flights": flights_path}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic US flight delay raw dataset.")
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--rows", type=int, default=12000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    paths = generate_dataset(args.output_dir, n_flights=args.rows, seed=args.seed)
    for name, path in paths.items():
        print(f"Generated {name}: {path}")


if __name__ == "__main__":
    main()
