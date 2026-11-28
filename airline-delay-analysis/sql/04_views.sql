-- =============================================================================
-- 04_views.sql
-- Oracle Reporting Views for Power BI & Executive BI Consumption
-- =============================================================================

CREATE OR REPLACE VIEW VW_AIRLINE_KPI_SUMMARY AS
SELECT
    a.AIRLINE_CODE,
    a.AIRLINE_NAME,
    a.CARRIER_TIER,
    COUNT(*)                                                          AS TOTAL_FLIGHTS,
    SUM(f.IS_OPERATED)                                                AS COMPLETED_FLIGHTS,
    SUM(f.CANCELLED)                                                  AS CANCELLED_FLIGHTS,
    SUM(f.DIVERTED)                                                   AS DIVERTED_FLIGHTS,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT,
    ROUND(SUM(f.IS_ONTIME_ARRIVAL_15) * 100.0
          / NULLIF(SUM(f.IS_OPERATED), 0), 2)                         AS OTP_15_PCT
FROM FACT_FLIGHTS f
JOIN DIM_AIRLINE a ON f.AIRLINE_CODE = a.AIRLINE_CODE
GROUP BY a.AIRLINE_CODE, a.AIRLINE_NAME, a.CARRIER_TIER;

CREATE OR REPLACE VIEW VW_AIRPORT_DELAY_SUMMARY AS
SELECT
    ap.AIRPORT_CODE,
    ap.AIRPORT_NAME,
    ap.CITY,
    ap.STATE,
    ap.LATITUDE,
    ap.LONGITUDE,
    COUNT(*)                                                          AS TOTAL_DEPARTURES,
    SUM(f.CANCELLED)                                                  AS CANCELLED_DEPARTURES,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT
FROM FACT_FLIGHTS f
JOIN DIM_AIRPORT ap ON f.ORIGIN_AIRPORT_CODE = ap.AIRPORT_CODE
GROUP BY ap.AIRPORT_CODE, ap.AIRPORT_NAME, ap.CITY, ap.STATE, ap.LATITUDE, ap.LONGITUDE;

CREATE OR REPLACE VIEW VW_MONTHLY_TRENDS AS
SELECT
    d.YEAR,
    d.QUARTER,
    d.MONTH_NUM,
    d.MONTH_NAME,
    COUNT(*)                                                          AS TOTAL_FLIGHTS,
    SUM(f.IS_OPERATED)                                                AS COMPLETED_FLIGHTS,
    SUM(f.CANCELLED)                                                  AS CANCELLED_FLIGHTS,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT,
    ROUND(SUM(f.IS_ONTIME_ARRIVAL_15) * 100.0
          / NULLIF(SUM(f.IS_OPERATED), 0), 2)                         AS OTP_15_PCT
FROM FACT_FLIGHTS f
JOIN DIM_DATE d ON f.DATE_KEY = d.DATE_KEY
GROUP BY d.YEAR, d.QUARTER, d.MONTH_NUM, d.MONTH_NAME;

CREATE OR REPLACE VIEW VW_TOP_5_WORST_ROUTES AS
SELECT
    f.ROUTE_CODE,
    f.ORIGIN_AIRPORT_CODE,
    orig.CITY || ', ' || orig.STATE                                   AS ORIGIN_CITY,
    f.DEST_AIRPORT_CODE,
    dest.CITY || ', ' || dest.STATE                                   AS DEST_CITY,
    COUNT(*)                                                          AS TOTAL_FLIGHTS,
    SUM(f.CANCELLED)                                                  AS CANCELLED_FLIGHTS,
    ROUND(AVG(f.DEPARTURE_DELAY), 2)                                  AS AVG_DEPARTURE_DELAY_MIN,
    ROUND(AVG(f.ARRIVAL_DELAY), 2)                                    AS AVG_ARRIVAL_DELAY_MIN,
    ROUND(SUM(f.CANCELLED) * 100.0 / NULLIF(COUNT(*), 0), 2)          AS CANCELLATION_RATE_PCT
FROM FACT_FLIGHTS f
JOIN DIM_AIRPORT orig ON f.ORIGIN_AIRPORT_CODE = orig.AIRPORT_CODE
JOIN DIM_AIRPORT dest ON f.DEST_AIRPORT_CODE   = dest.AIRPORT_CODE
GROUP BY f.ROUTE_CODE, f.ORIGIN_AIRPORT_CODE, orig.CITY, orig.STATE,
         f.DEST_AIRPORT_CODE, dest.CITY, dest.STATE
HAVING COUNT(*) >= 20
ORDER BY AVG_ARRIVAL_DELAY_MIN DESC, CANCELLATION_RATE_PCT DESC
FETCH FIRST 5 ROWS ONLY;

CREATE OR REPLACE VIEW VW_POWERBI_FLIGHTS_OBT AS
SELECT
    f.FLIGHT_ID,
    d.FULL_DATE,
    d.YEAR,
    d.QUARTER,
    d.MONTH_NUM,
    d.MONTH_NAME,
    d.DAY_NAME,
    d.IS_WEEKEND,
    a.AIRLINE_CODE,
    a.AIRLINE_NAME,
    a.CARRIER_TIER,
    f.ORIGIN_AIRPORT_CODE,
    orig.CITY    AS ORIGIN_CITY,
    orig.STATE   AS ORIGIN_STATE,
    f.DEST_AIRPORT_CODE,
    dest.CITY    AS DEST_CITY,
    dest.STATE   AS DEST_STATE,
    f.ROUTE_CODE,
    f.FLIGHT_NUMBER,
    f.DEPARTURE_DELAY,
    f.ARRIVAL_DELAY,
    f.ELAPSED_TIME,
    f.DISTANCE_MILES,
    f.CANCELLED,
    cr.REASON_DESC AS CANCELLATION_REASON_DESC,
    f.DIVERTED,
    f.IS_OPERATED,
    f.IS_OVERNIGHT,
    f.IS_EARLY_DEPARTURE,
    f.IS_EARLY_ARRIVAL,
    f.IS_ONTIME_ARRIVAL_15,
    f.DELAY_SEVERITY_BUCKET,
    f.AIR_SYSTEM_DELAY,
    f.SECURITY_DELAY,
    f.AIRLINE_DELAY,
    f.LATE_AIRCRAFT_DELAY,
    f.WEATHER_DELAY
FROM FACT_FLIGHTS f
JOIN DIM_DATE d                  ON f.DATE_KEY            = d.DATE_KEY
JOIN DIM_AIRLINE a               ON f.AIRLINE_CODE        = a.AIRLINE_CODE
JOIN DIM_AIRPORT orig            ON f.ORIGIN_AIRPORT_CODE = orig.AIRPORT_CODE
JOIN DIM_AIRPORT dest            ON f.DEST_AIRPORT_CODE   = dest.AIRPORT_CODE
JOIN DIM_CANCELLATION_REASON cr  ON f.CANCELLATION_REASON = cr.REASON_CODE;
