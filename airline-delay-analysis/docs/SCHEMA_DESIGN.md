# Data Warehouse & Star-Schema Design

## 1. Architecture Overview

The warehouse follows a **Kimball Star Schema** tailored for Oracle Database (`19c+` / `21c` / `23ai`) and direct import into Power BI (`Import` mode or `DirectQuery`):

- **Fact Table:** `FACT_FLIGHTS` — grain is **one scheduled flight leg** (`FLIGHT_ID` surrogate key + natural business key: `FLIGHT_DATE`, `AIRLINE_CODE`, `FLIGHT_NUMBER`, `ORIGIN_AIRPORT_CODE`, `DEST_AIRPORT_CODE`, `SCHEDULED_DEP_MIN`).
- **Dimension Tables:**
  - `DIM_AIRLINE` — US carrier lookup (`AIRLINE_CODE` PK, `AIRLINE_NAME`, `CARRIER_GROUP`).
  - `DIM_AIRPORT` — US airport metadata (`AIRPORT_CODE` PK, `AIRPORT_NAME`, `CITY`, `STATE`, `COUNTRY`, `LATITUDE`, `LONGITUDE`, `TIMEZONE_OFFSET`), joined via **role-playing foreign keys** (`ORIGIN_AIRPORT_CODE` and `DEST_AIRPORT_CODE`).
  - `DIM_DATE` — calendar dimension (`DATE_KEY` `YYYYMMDD` PK, `FULL_DATE`, `YEAR`, `QUARTER`, `MONTH_NUM`, `MONTH_NAME`, `DAY_OF_MONTH`, `DAY_OF_WEEK`, `DAY_NAME`, `IS_WEEKEND`).
  - `DIM_CANCELLATION_REASON` — FAA cancellation lookup (`REASON_CODE` PK: `A`, `B`, `C`, `D`, `NONE`; `REASON_DESC`).

---

## 2. Star-Schema ER Diagram

```mermaid
erDiagram
    DIM_AIRLINE ||--o{ FACT_FLIGHTS : "operates (AIRLINE_CODE)"
    DIM_AIRPORT ||--o{ FACT_FLIGHTS : "originates (ORIGIN_AIRPORT_CODE)"
    DIM_AIRPORT ||--o{ FACT_FLIGHTS : "terminates (DEST_AIRPORT_CODE)"
    DIM_DATE ||--o{ FACT_FLIGHTS : "scheduled on (DATE_KEY)"
    DIM_CANCELLATION_REASON ||--o{ FACT_FLIGHTS : "explains (CANCELLATION_REASON)"

    DIM_AIRLINE {
        VARCHAR2(10) AIRLINE_CODE PK
        VARCHAR2(100) AIRLINE_NAME
        VARCHAR2(30) CARRIER_TIER
    }

    DIM_AIRPORT {
        VARCHAR2(10) AIRPORT_CODE PK
        VARCHAR2(150) AIRPORT_NAME
        VARCHAR2(80) CITY
        VARCHAR2(10) STATE
        VARCHAR2(50) COUNTRY
        NUMBER(9,6) LATITUDE
        NUMBER(9,6) LONGITUDE
    }

    DIM_DATE {
        NUMBER(8) DATE_KEY PK
        DATE FULL_DATE
        NUMBER(4) YEAR
        NUMBER(1) QUARTER
        NUMBER(2) MONTH_NUM
        VARCHAR2(15) MONTH_NAME
        NUMBER(2) DAY_OF_MONTH
        NUMBER(1) DAY_OF_WEEK
        VARCHAR2(12) DAY_NAME
        NUMBER(1) IS_WEEKEND
    }

    DIM_CANCELLATION_REASON {
        VARCHAR2(5) REASON_CODE PK
        VARCHAR2(50) REASON_DESC
    }

    FACT_FLIGHTS {
        NUMBER(12) FLIGHT_ID PK
        NUMBER(8) DATE_KEY FK
        VARCHAR2(10) AIRLINE_CODE FK
        VARCHAR2(10) ORIGIN_AIRPORT_CODE FK
        VARCHAR2(10) DEST_AIRPORT_CODE FK
        VARCHAR2(5) CANCELLATION_REASON FK
        VARCHAR2(20) ROUTE_CODE
        NUMBER(6) FLIGHT_NUMBER
        VARCHAR2(12) TAIL_NUMBER
        VARCHAR2(5) SCHEDULED_DEP_HHMM
        VARCHAR2(5) ACTUAL_DEP_HHMM
        VARCHAR2(5) SCHEDULED_ARR_HHMM
        VARCHAR2(5) ACTUAL_ARR_HHMM
        TIMESTAMP SCHEDULED_DEP_TS
        TIMESTAMP ACTUAL_DEP_TS
        TIMESTAMP SCHEDULED_ARR_TS
        TIMESTAMP ACTUAL_ARR_TS
        NUMBER(6,2) DEPARTURE_DELAY
        NUMBER(6,2) ARRIVAL_DELAY
        NUMBER(6,2) SCHEDULED_TIME
        NUMBER(6,2) ELAPSED_TIME
        NUMBER(6,2) AIR_TIME
        NUMBER(6,2) TAXI_OUT
        NUMBER(6,2) TAXI_IN
        NUMBER(8,2) DISTANCE_MILES
        NUMBER(1) CANCELLED
        NUMBER(1) DIVERTED
        NUMBER(1) IS_OPERATED
        NUMBER(1) IS_OVERNIGHT
        NUMBER(1) IS_EARLY_DEPARTURE
        NUMBER(1) IS_EARLY_ARRIVAL
        NUMBER(1) IS_ONTIME_ARRIVAL_15
        NUMBER(6,2) AIR_SYSTEM_DELAY
        NUMBER(6,2) SECURITY_DELAY
        NUMBER(6,2) AIRLINE_DELAY
        NUMBER(6,2) LATE_AIRCRAFT_DELAY
        NUMBER(6,2) WEATHER_DELAY
        VARCHAR2(20) DELAY_SEVERITY_BUCKET
    }
```

---

## 3. Data Dictionary Notes

- **Midnight-Rollover Timestamps:** `SCHEDULED_DEP_TS`, `ACTUAL_DEP_TS`, `SCHEDULED_ARR_TS`, and `ACTUAL_ARR_TS` store full `YYYY-MM-DD HH24:MI:SS` timestamps derived in Python so overnight legs (e.g., departing `23:45` on Day `D` and arriving `06:15` on Day `D+1`, or delayed from `23:50` Day `D` to `00:25` Day `D+1`) preserve exact chronological ordering.
- **Cancelled Flights:** When `CANCELLED = 1`, `IS_OPERATED = 0`, and all actual flight times (`ACTUAL_DEP_HHMM`, `ACTUAL_ARR_HHMM`, `ACTUAL_DEP_TS`, `ACTUAL_ARR_TS`, `DEPARTURE_DELAY`, `ARRIVAL_DELAY`, `ELAPSED_TIME`, `AIR_TIME`, `TAXI_OUT`, `TAXI_IN`) are stored as `NULL` so SQL `AVG()` and Power BI `AVERAGE()` automatically ignore unoperated flights without inflating or deflating delay averages.
- **Role-Playing Airport Dimension in Power BI:** In Power BI, `DIM_AIRPORT` connects actively on `ORIGIN_AIRPORT_CODE` and inactively on `DEST_AIRPORT_CODE` (or via a dedicated `DIM_DEST_AIRPORT` view/table in Power BI for simultaneous Origin & Destination slicing without `USERELATIONSHIP` ambiguity). Both patterns are supported in our SQL views and Power BI guide.
