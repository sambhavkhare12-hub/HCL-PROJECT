-- =============================================================================
-- 02_load_data.sql
-- Oracle Data Loading Script & Post-Load Integrity Verification
--
-- Option A (Recommended for large CSVs): Run SQL*Loader with sql/sqlldr/*.ctl:
--   sqlldr userid=user/pass@db control=sql/sqlldr/dim_airline.ctl
--   sqlldr userid=user/pass@db control=sql/sqlldr/dim_airport.ctl
--   sqlldr userid=user/pass@db control=sql/sqlldr/dim_date.ctl
--   sqlldr userid=user/pass@db control=sql/sqlldr/dim_cancellation_reason.ctl
--   sqlldr userid=user/pass@db control=sql/sqlldr/fact_flights.ctl
--
-- Option B: Reference seed inserts + Oracle Directory External Table load
-- =============================================================================

-- Seed static cancellation reason dimension directly (small 6-row lookup)
MERGE INTO DIM_CANCELLATION_REASON tgt
USING (
    SELECT 'A'    AS REASON_CODE, 'Carrier / Airline'          AS REASON_DESC FROM DUAL UNION ALL
    SELECT 'B'    AS REASON_CODE, 'Weather'                    AS REASON_DESC FROM DUAL UNION ALL
    SELECT 'C'    AS REASON_CODE, 'National Air System (NAS)'  AS REASON_DESC FROM DUAL UNION ALL
    SELECT 'D'    AS REASON_CODE, 'Security'                   AS REASON_DESC FROM DUAL UNION ALL
    SELECT 'U'    AS REASON_CODE, 'Unspecified'                AS REASON_DESC FROM DUAL UNION ALL
    SELECT 'NONE' AS REASON_CODE, 'Not Cancelled'              AS REASON_DESC FROM DUAL
) src
ON (tgt.REASON_CODE = src.REASON_CODE)
WHEN MATCHED THEN
    UPDATE SET tgt.REASON_DESC = src.REASON_DESC
WHEN NOT MATCHED THEN
    INSERT (REASON_CODE, REASON_DESC) VALUES (src.REASON_CODE, src.REASON_DESC);

COMMIT;

-- -----------------------------------------------------------------------------
-- Post-Load Verification Checks (run after SQL*Loader completes)
-- -----------------------------------------------------------------------------
SELECT 'DIM_AIRLINE'             AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM DIM_AIRLINE UNION ALL
SELECT 'DIM_AIRPORT'             AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM DIM_AIRPORT UNION ALL
SELECT 'DIM_DATE'                AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM DIM_DATE UNION ALL
SELECT 'DIM_CANCELLATION_REASON' AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM DIM_CANCELLATION_REASON UNION ALL
SELECT 'FACT_FLIGHTS'            AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM FACT_FLIGHTS;

-- Verify zero cancelled rows leaked non-null delay values
SELECT COUNT(*) AS INVALID_CANCELLED_ROWS
FROM FACT_FLIGHTS
WHERE CANCELLED = 1
  AND (DEPARTURE_DELAY IS NOT NULL OR ARRIVAL_DELAY IS NOT NULL OR ACTUAL_DEP_TS IS NOT NULL);

-- Verify overnight flights maintain chronological consistency
SELECT COUNT(*) AS INVALID_OVERNIGHT_ROWS
FROM FACT_FLIGHTS
WHERE IS_OVERNIGHT = 1
  AND IS_OPERATED = 1
  AND ACTUAL_ARR_TS <= ACTUAL_DEP_TS;
