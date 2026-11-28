# Power BI Dashboard Build Guide (`.pbix`)

This guide walks through creating `powerbi/airline_delay_dashboard.pbix` in **Power BI Desktop** using the pre-cleaned Star Schema tables in `data/processed/` (or directly against Oracle views in `sql/04_views.sql`).

> **Note:** `.pbix` is Power BI Desktop's proprietary binary format. All data tables, Power Query M scripts (`power_query_m.pq`), DAX measures (`measures.dax`), and visual theme (`theme.json`) are provided so the `.pbix` can be assembled cleanly in ~15 minutes.

---

## 1. Data Model & Relationships

1. Open **Power BI Desktop** -> **Get Data** -> **Text/CSV** (or **Oracle Database** pointing to `FACT_FLIGHTS` + `DIM_*`).
2. Load the 5 Star Schema CSVs from `data/processed/` (or paste queries from `powerbi/power_query_m.pq`):
   - `FACT_FLIGHTS`
   - `DIM_AIRLINE`
   - `DIM_AIRPORT`
   - `DIM_DATE`
   - `DIM_CANCELLATION_REASON`
3. Configure **1-to-Many Single-Direction** relationships in **Model View**:
   - `DIM_AIRLINE[AIRLINE_CODE]` -> `FACT_FLIGHTS[AIRLINE_CODE]` (Active)
   - `DIM_DATE[DATE_KEY]` -> `FACT_FLIGHTS[DATE_KEY]` (Active)
   - `DIM_AIRPORT[AIRPORT_CODE]` -> `FACT_FLIGHTS[ORIGIN_AIRPORT_CODE]` (Active)
   - `DIM_AIRPORT[AIRPORT_CODE]` -> `FACT_FLIGHTS[DEST_AIRPORT_CODE]` (Inactive)
   - `DIM_CANCELLATION_REASON[REASON_CODE]` -> `FACT_FLIGHTS[CANCELLATION_REASON]` (Active)
4. Sort `DIM_DATE[MONTH_NAME]` by `DIM_DATE[MONTH_NUM]` and `DIM_DATE[DAY_NAME]` by `DIM_DATE[DAY_OF_WEEK]`.
5. Import `powerbi/theme.json` via **View -> Themes -> Browse for themes**.
6. Create a dedicated `_Measures` table and add all DAX measures from `powerbi/measures.dax`.

---

## 2. Slicers & Drill-Down Hierarchies

### Global Slicer Panel (synced across all 3 pages)
- **Year / Quarter / Month** (`DIM_DATE`)
- **Airline** (`DIM_AIRLINE[AIRLINE_NAME]`)
- **Carrier Tier** (`DIM_AIRLINE[CARRIER_TIER]`)
- **Origin State / Airport** (`DIM_AIRPORT[STATE]`, `DIM_AIRPORT[AIRPORT_CODE]`)
- **Flight Window** (`FACT_FLIGHTS[IS_OVERNIGHT]` — Daytime vs. Overnight)

### Drill-Down Hierarchies
1. **Calendar Hierarchy:** `YEAR` -> `QUARTER` -> `MONTH_NAME` -> `DAY_OF_MONTH` (enabled on Monthly Trend Line/Combo Chart).
2. **Geography Hierarchy:** `STATE` -> `CITY` -> `AIRPORT_CODE` -> `ROUTE_CODE` (enabled on Airport Delay Bar Chart & Map).

---

## 3. Report Pages & Visual Layout

### Page 1: Executive Delay & Cancellation Overview
- **Top KPI Cards (5):** `Total Scheduled Flights`, `Avg Departure Delay (min)`, `Avg Arrival Delay (min)`, `Cancellation Rate (%)`, `On-Time Arrival Rate (OTP-15 %)`.
- **Visual 1 (Clustered Bar + Line Combo):** Average Arrival Delay & Cancellation Rate by **Airline** (`DIM_AIRLINE[AIRLINE_NAME]`), with benchmark focus on `AA`, `DL`, `UA`.
- **Visual 2 (Line & Clustered Column Chart with Drill-Down):** Monthly Scheduled Flights vs. `Avg Arrival Delay (min)` and `Cancellation Rate (%)` using Calendar Hierarchy.
- **Visual 3 (Donut Chart):** Flight Outcome & Severity Breakdown (`FACT_FLIGHTS[DELAY_SEVERITY_BUCKET]`).

### Page 2: Airport Bottlenecks & Top 5 Worst Routes
- **Visual 1 (Filled / Bubble Map):** US Airports sized by `Total Scheduled Flights` and colored by `Avg Departure Delay (min)` (`LATITUDE`, `LONGITUDE`).
- **Visual 2 (Horizontal Bar Chart with Drill-Down):** Origin Airports ranked by `Avg Departure Delay (min)` (`STATE -> CITY -> AIRPORT_CODE -> ROUTE_CODE`).
- **Visual 3 (Table / Card Matrix — Top 5 Worst Routes):** `ROUTE_CODE`, `Total Scheduled Flights`, `Avg Departure Delay (min)`, `Avg Arrival Delay (min)`, `Cancellation Rate (%)`, filtered via Visual-Level Filter `Route Delay Rank <= 5`.

### Page 3: Delay Causes, Cancellations & Edge-Case Audit
- **Visual 1 (100% Stacked / Clustered Bar):** Delay Cause Attribution (`Total Late Aircraft Delay`, `Total Airline Delay`, `Total NAS Delay`, `Total Weather Delay`, `Total Security Delay`).
- **Visual 2 (Treemap / Bar):** Cancelled Flights by `DIM_CANCELLATION_REASON[REASON_DESC]` (Carrier, Weather, NAS, Security).
- **Visual 3 (Comparison Matrix):** Daytime vs. Overnight (`IS_OVERNIGHT`) Delay, Early Arrival Rate (`%`), and Severe Delay Rate (`>60m %`) — highlighting catering/meal-voucher operational triggers.
