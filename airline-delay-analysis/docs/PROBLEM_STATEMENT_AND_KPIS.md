# Problem Statement & KPI Definitions

**Project Title:** Airline Delay and Cancellation Analysis  
**Domain:** Travel, Transport & Food (Aviation Operations, Passenger Logistics & In-Flight/Terminal Catering Impact)  
**Tech Stack:** Python (Data Cleaning & Quality Validation) · Oracle SQL (Warehouse Modeling & Aggregation) · Power BI (Interactive Executive Dashboard)

---

## 1. Business Problem Statement

Flight delays and cancellations disrupt millions of passengers annually, trigger cascading crew and aircraft misconnections, inflate airline operating costs (fuel burn, overtime, compensation), and strain airport terminal services—including ground handling, gate allocation, and in-flight/concourse food & beverage supply chains.

Raw US Department of Transportation (BTS) / Kaggle flight-operations logs contain systematic data-quality hazards that skew naive analytics:
1. **Cancelled flights with missing timestamps:** Actual departure, wheels-off, wheels-on, arrival, and elapsed times are `NULL`, which breaks naive date/time arithmetic or distorts delay averages if coerced to `0`.
2. **Negative delays (early departures/arrivals):** Flights departing or arriving ahead of schedule carry negative delay values (e.g., `-8` minutes). Treating them carelessly—either failing to distinguish early-but-valid flights from sensor corruption (`< -120` min) or letting early arrivals mask severe late-arrival pockets—misleads operational teams.
3. **Overnight (red-eye) flights crossing midnight:** Times encoded as `HHMM` integers (e.g., scheduled departure `2345`, actual departure `0015`, or `2230` to `0615`) wrap past `2400`/`0000`, causing naive `actual - scheduled` subtraction to produce massive false negative delays (e.g., `-1395` minutes) unless midnight rollover is explicitly handled.

**Objective:** Build a reproducible, auditable analytical pipeline that:
- Cleans and validates raw US flight records in Python with explicit handling for cancelled flights, negative delays, and overnight midnight rollovers.
- Loads a normalized **Star Schema** into **Oracle SQL** to aggregate delay and cancellation KPIs by airline, airport, month, and route.
- Delivers an interactive **Power BI** dashboard specification (and pre-modeled star-schema tables + DAX measures) with slicers and drill-down capabilities, verified against cross-system ground truth checks across three benchmark airlines.

---

## 2. Core KPI Definitions

| KPI Name | Business Definition | Exact Formula / Rule | Edge-Case Handling |
| :--- | :--- | :--- | :--- |
| **Total Scheduled Flights** | Total flight legs scheduled in the period | `COUNT(*)` | Includes completed, diverted, and cancelled flights |
| **Completed Flights** | Flights that departed and arrived at destination | `SUM(CASE WHEN CANCELLED = 0 AND DIVERTED = 0 THEN 1 ELSE 0 END)` | Excludes cancelled and diverted legs |
| **Cancelled Flights** | Flights cancelled prior to or at departure | `SUM(CANCELLED)` | Must have `CANCELLED = 1` and null actual flight times |
| **Cancellation Rate (%)** | Share of scheduled flights cancelled | `(Cancelled Flights / Total Scheduled Flights) * 100` | Returns `0.00` if denominator is `0` |
| **Diversion Rate (%)** | Share of scheduled flights diverted | `(SUM(DIVERTED) / Total Scheduled Flights) * 100` | Diverted flights have `CANCELLED = 0` |
| **Avg Departure Delay (min)** | Mean signed departure delay across operated flights | `AVG(DEPARTURE_DELAY)` where `CANCELLED = 0` | Preserves negative (early) values; excludes cancelled flights (`NULL`) |
| **Avg Arrival Delay (min)** | Mean signed arrival delay across completed flights | `AVG(ARRIVAL_DELAY)` where `CANCELLED = 0 AND DIVERTED = 0` | Preserves negative (early) values; excludes cancelled/diverted |
| **Avg Positive Arrival Delay (min)** | Mean delay magnitude among *late* arrivals only | `AVG(CASE WHEN ARRIVAL_DELAY > 0 THEN ARRIVAL_DELAY END)` | Measures severity when a flight is actually late |
| **On-Time Arrival Rate (OTP-15 %)** | Industry-standard FAA/BTS on-time metric (<= 15 min) | `(COUNT(ARRIVAL_DELAY <= 15) / Completed Flights) * 100` | Early/negative delays count as On-Time |
| **Severe Delay Rate (> 60 min %)** | Share of completed flights delayed over 1 hour | `(COUNT(ARRIVAL_DELAY > 60) / Completed Flights) * 100` | Key trigger for passenger rebooking & meal vouchers |
| **Early Arrival Share (%)** | Share of completed flights arriving before schedule | `(COUNT(ARRIVAL_DELAY < 0) / Completed Flights) * 100` | Tracks schedule padding / negative-delay prevalence |
| **Overnight Flight Share (%)** | Share of flights crossing midnight (scheduled or actual) | `(SUM(IS_OVERNIGHT) / Total Scheduled Flights) * 100` | Flagged during Python rollover parsing |
| **Delay Cause Share (%)** | Attribution of delay minutes across 5 FAA categories | `SUM(cause_delay) / SUM(total_attributed_delay) * 100` | Categories: Airline, Weather, Air System (NAS), Security, Late Aircraft |
| **Worst Routes (Top 5)** | Origin -> Destination pairs with highest operational disruption | Ranked by `Avg Arrival Delay (min)` desc (tie-break: `Cancellation Rate %` desc), filtered to routes with `>= 20` scheduled flights | Prevents 1-flight statistical outliers from dominating rankings |

---

## 3. Acceptance Criteria Mapping

1. **Key Test Cases Covered:**
   - Cancelled flights with missing `DEPARTURE_TIME`, `ARRIVAL_TIME`, `ELAPSED_TIME`, `AIR_TIME` are retained with `CANCELLED = 1`, `IS_OPERATED = 0`, and `NULL` delay/time fields (never zero-filled).
   - Negative delays (early departures/arrivals within `[-90, -1]` min) are preserved for signed averages and flagged via `IS_EARLY_DEPARTURE` / `IS_EARLY_ARRIVAL`, while physically implausible outliers (`< -120` min) are quarantined/logged in the data-quality report.
   - Overnight flights (`SCHEDULED_ARRIVAL < SCHEDULED_DEPARTURE` or actual departure/arrival rolling past `00:00` / `24:00`) compute rollover-safe timestamps (`SCHEDULED_DEPARTURE_TS`, `ACTUAL_ARRIVAL_TS`) and accurate `ELAPSED_TIME` / `DEPARTURE_DELAY` / `ARRIVAL_DELAY`.
2. **Cross-System Verification:**
   - Python and SQL aggregations are verified to match (within floating-point rounding `<= 0.01` min) for average delay across **3 benchmark airlines** (e.g., `AA`, `DL`, `UA`), and across **all airlines, airports, and months**.
3. **Top 5 Worst Routes:**
   - Surfaced consistently in Python insights, Oracle SQL analytical views, and the Power BI dashboard specification.
