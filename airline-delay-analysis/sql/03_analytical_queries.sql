-- =============================================================================
-- 03_analytical_queries.sql
-- Core Oracle SQL Aggregations & Acceptance-Criteria Verification Queries
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Query 1: Three-Airline Benchmark Verification (AA, DL, UA)
-- Purpose: Cross-verify Oracle SQL average delays & cancellation rates vs Python
-- -----------------------------------------------------------------------------
SELECT
    a.AIRLINE_CODE,
    a.AIRLINE_NAME,
    COUNT(*)                                                          AS TOTAL_FLIGHTS,
    SUM(f.IS_OPERATED)                                                AS COMPLETED_FLIGHTS,
    SUM(f.CANCELLED)                                                  AS CANCELLED_FLIGHTS,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT,
    ROUND(SUM(f.IS_ONTIME_ARRIVAL_15) * 100.0
          / NULLIF(SUM(f.IS_OPERATED), 0), 2)                         AS OTP_15_PCT
FROM FACT_FLIGHTS f
JOIN DIM_AIRLINE a ON f.AIRLINE_CODE = a.AIRLINE_CODE
WHERE a.AIRLINE_CODE IN ('AA', 'DL', 'UA')
GROUP BY a.AIRLINE_CODE, a.AIRLINE_NAME
ORDER BY a.AIRLINE_CODE;

-- -----------------------------------------------------------------------------
-- Query 2: Full Airline Performance Ranking
-- -----------------------------------------------------------------------------
SELECT
    DENSE_RANK() OVER (ORDER BY AVG(f.ARRIVAL_DELAY) DESC)            AS DELAY_WORST_RANK,
    a.AIRLINE_CODE,
    a.AIRLINE_NAME,
    a.CARRIER_TIER,
    COUNT(*)                                                          AS TOTAL_FLIGHTS,
    SUM(f.CANCELLED)                                                  AS CANCELLED_FLIGHTS,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT,
    ROUND(SUM(f.IS_ONTIME_ARRIVAL_15) * 100.0
          / NULLIF(SUM(f.IS_OPERATED), 0), 2)                         AS OTP_15_PCT
FROM FACT_FLIGHTS f
JOIN DIM_AIRLINE a ON f.AIRLINE_CODE = a.AIRLINE_CODE
GROUP BY a.AIRLINE_CODE, a.AIRLINE_NAME, a.CARRIER_TIER
ORDER BY AVG_ARRIVAL_DELAY_MIN DESC;

-- -----------------------------------------------------------------------------
-- Query 3: Origin Airport Delay & Cancellation Aggregation
-- -----------------------------------------------------------------------------
SELECT
    ap.AIRPORT_CODE                                                   AS ORIGIN_AIRPORT_CODE,
    ap.AIRPORT_NAME,
    ap.CITY,
    ap.STATE,
    COUNT(*)                                                          AS TOTAL_DEPARTURES,
    SUM(f.CANCELLED)                                                  AS CANCELLED_DEPARTURES,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT
FROM FACT_FLIGHTS f
JOIN DIM_AIRPORT ap ON f.ORIGIN_AIRPORT_CODE = ap.AIRPORT_CODE
GROUP BY ap.AIRPORT_CODE, ap.AIRPORT_NAME, ap.CITY, ap.STATE
ORDER BY AVG_DEPARTURE_DELAY_MIN DESC;

-- -----------------------------------------------------------------------------
-- Query 4: Monthly Seasonality & 3-Month Rolling Avg Arrival Delay
-- -----------------------------------------------------------------------------
WITH monthly_agg AS (
    SELECT
        d.YEAR,
        d.MONTH_NUM,
        d.MONTH_NAME,
        COUNT(*)                                                      AS TOTAL_FLIGHTS,
        SUM(f.CANCELLED)                                              AS CANCELLED_FLIGHTS,
        ROUND(AVG(f.DEPARTURE_DELAY), 2)                              AS AVG_DEPARTURE_DELAY_MIN,
        ROUND(AVG(f.ARRIVAL_DELAY), 2)                                AS AVG_ARRIVAL_DELAY_MIN,
        ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)      AS CANCELLATION_RATE_PCT,
        ROUND(SUM(f.IS_ONTIME_ARRIVAL_15) * 100.0
              / NULLIF(SUM(f.IS_OPERATED), 0), 2)                     AS OTP_15_PCT
    FROM FACT_FLIGHTS f
    JOIN DIM_DATE d ON f.DATE_KEY = d.DATE_KEY
    GROUP BY d.YEAR, d.MONTH_NUM, d.MONTH_NAME
)
SELECT
    YEAR,
    MONTH_NUM,
    MONTH_NAME,
    TOTAL_FLIGHTS,
    CANCELLED_FLIGHTS,
    AVG_DEPARTURE_DELAY_MIN,
    AVG_ARRIVAL_DELAY_MIN,
    ROUND(AVG(AVG_ARRIVAL_DELAY_MIN) OVER (
        ORDER BY YEAR, MONTH_NUM
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2)                                                             AS ROLLING_3M_AVG_ARR_DELAY,
    CANCELLATION_RATE_PCT,
    OTP_15_PCT
FROM monthly_agg
ORDER BY YEAR, MONTH_NUM;

-- -----------------------------------------------------------------------------
-- Query 5: Top 5 Worst Routes (Minimum 20 Scheduled Flights)
-- -----------------------------------------------------------------------------
SELECT
    f.ROUTE_CODE,
    orig.CITY || ', ' || orig.STATE                                   AS ORIGIN_CITY,
    dest.CITY || ', ' || dest.STATE                                   AS DEST_CITY,
    COUNT(*)                                                          AS TOTAL_FLIGHTS,
    SUM(f.CANCELLED)                                                  AS CANCELLED_FLIGHTS,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT
FROM FACT_FLIGHTS f
JOIN DIM_AIRPORT orig ON f.ORIGIN_AIRPORT_CODE = orig.AIRPORT_CODE
JOIN DIM_AIRPORT dest ON f.DEST_AIRPORT_CODE   = dest.AIRPORT_CODE
GROUP BY f.ROUTE_CODE, orig.CITY, orig.STATE, dest.CITY, dest.STATE
HAVING COUNT(*) >= 20
ORDER BY AVG_ARRIVAL_DELAY_MIN DESC, CANCELLATION_RATE_PCT DESC
FETCH FIRST 5 ROWS ONLY;

-- -----------------------------------------------------------------------------
-- Query 6: Overnight & Early (Negative Delay) Operational Breakdown
-- -----------------------------------------------------------------------------
SELECT
    CASE WHEN f.IS_OVERNIGHT = 1 THEN 'Overnight / Red-Eye' ELSE 'Daytime' END AS FLIGHT_WINDOW,
    COUNT(*)                                                                   AS TOTAL_FLIGHTS,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                           AS AVG_DEP_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                             AS AVG_ARR_DELAY_MIN,
    ROUND(SUM(f.IS_EARLY_ARRIVAL) * 100.0 / NULLIF(SUM(f.IS_OPERATED), 0), 2)  AS EARLY_ARRIVAL_PCT,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)                   AS CANCELLATION_RATE_PCT
FROM FACT_FLIGHTS f
GROUP BY f.IS_OVERNIGHT
ORDER BY f.IS_OVERNIGHT DESC;

-- -----------------------------------------------------------------------------
-- Query 7: FAA Delay Cause Share (Carrier, Late Aircraft, NAS, Weather, Security)
-- -----------------------------------------------------------------------------
WITH cause_totals AS (
    SELECT 'Late Aircraft'     AS DELAY_CAUSE, NVL(SUM(LATE_AIRCRAFT_DELAY), 0) AS TOTAL_MIN FROM FACT_FLIGHTS UNION ALL
    SELECT 'Carrier / Airline' AS DELAY_CAUSE, NVL(SUM(AIRLINE_DELAY), 0)       AS TOTAL_MIN FROM FACT_FLIGHTS UNION ALL
    SELECT 'Air System (NAS)'  AS DELAY_CAUSE, NVL(SUM(AIR_SYSTEM_DELAY), 0)    AS TOTAL_MIN FROM FACT_FLIGHTS UNION ALL
    SELECT 'Weather'           AS DELAY_CAUSE, NVL(SUM(WEATHER_DELAY), 0)       AS TOTAL_MIN FROM FACT_FLIGHTS UNION ALL
    SELECT 'Security'          AS DELAY_CAUSE, NVL(SUM(SECURITY_DELAY), 0)      AS TOTAL_MIN FROM FACT_FLIGHTS
)
SELECT
    DELAY_CAUSE,
    ROUND(TOTAL_MIN, 1)                                               AS TOTAL_DELAY_MINUTES,
    ROUND(RATIO_TO_REPORT(TOTAL_MIN) OVER () * 100.0, 2)              AS SHARE_PCT
FROM cause_totals
ORDER BY TOTAL_DELAY_MINUTES DESC;
