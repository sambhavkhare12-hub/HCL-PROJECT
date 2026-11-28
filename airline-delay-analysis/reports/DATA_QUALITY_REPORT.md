# Data Quality Report — Airline Delay and Cancellation Analysis

## 1. Ingestion & Cleansing Summary

| Check / Transformation | Count | Resolution Applied |
| :--- | ---: | :--- |
| Raw Flight Records Ingested | 12,025 | Loaded from raw CSV |
| Exact / Business-Key Duplicates Removed | 25 | Retained first occurrence on `(FLIGHT_DATE, AIRLINE, FLIGHT_NUMBER, ORIGIN, DEST, SCHED_DEP)` |
| Invalid Reference / Corrupt Airport Rows Quarantined | 4 | Quarantined to `data/processed/quarantine_flights.csv` |
| Final Clean Fact Records | 11,996 | Exported to Star Schema |

---

## 2. Key Edge-Case Validations

| Edge Case | Observed / Repaired Count | Rule Enforced |
| :--- | ---: | :--- |
| Cancelled Flights (`CANCELLED = 1`) | 378 | `IS_OPERATED = 0`; actual time & delay columns strictly set to `NULL` |
| Cancelled Flights Repaired (had stray `0`/non-null values) | 5 | Stripped erroneous values so SQL/Power BI `AVG()` ignores cancelled legs |
| Diverted Flights (`DIVERTED = 1`) | 44 | `ARRIVAL_DELAY` and `ELAPSED_TIME` set to `NULL`; excluded from completion OTP |
| Overnight / Midnight-Crossing Flights | 2,521 | Full `DATE + HHMM` timestamps reconstructed with `+1/-1` day rollover |
| Midnight-Rollover Delay Bugs Repaired (`~1440` min error) | 4 | Recalculated delay from rollover-safe timestamps |
| `2400` HHMM Values Normalized | 3 | Mapped `2400` to `1440` minutes (`00:00` next calendar day) |
| Valid Negative Departure Delays (Early) | 1,677 | Preserved in signed averages; flagged via `IS_EARLY_DEPARTURE = 1` |
| Valid Negative Arrival Delays (Early) | 2,454 | Preserved in signed averages; flagged via `IS_EARLY_ARRIVAL = 1` |
| Implausible Outlier Delays Nullified (`< -120` or `> 1440` min) | 6 | Set to `NULL` to prevent sensor corruption from skewing means |
