# Demo Video Storyboard & Narration Script (3 Minutes)

**Target Audience:** Hiring Managers, Data Engineering / BI Reviewers, Stakeholders  
**Flow:** Problem & Architecture -> Python Edge-Case Cleaning -> Oracle SQL Verification -> Power BI Dashboard Walkthrough

---

### Segment 1: Problem Statement & Star Schema (0:00 – 0:40)
- **On Screen:** Open `README.md` and `docs/SCHEMA_DESIGN.md` (Mermaid Star Schema).
- **Talking Points:**
  - Introduce the project: *Airline Delay and Cancellation Analysis* across the Travel, Transport & Food domain.
  - Explain why raw flight logs break naive analytics: cancelled flights with missing times, negative (early) delays vs sensor corruption, and overnight red-eyes crossing midnight.
  - Show the Kimball Star Schema (`FACT_FLIGHTS` + `DIM_AIRLINE`, `DIM_AIRPORT`, `DIM_DATE`, `DIM_CANCELLATION_REASON`).

### Segment 2: Python Cleaning & Automated Test Cases (0:40 – 1:30)
- **On Screen:** Show `src/cleaning.py`, `reports/DATA_QUALITY_REPORT.md`, and run `pytest -v` in terminal.
- **Talking Points:**
  - Walk through `parse_hhmm_to_minutes` (handling `2400`) and timestamp rollover arithmetic for overnight flights.
  - Show how cancelled flights strictly enforce `NULL` actual times/delays (never zero-filled) while preserving valid negative delays.
  - Point out passing `pytest` suite verifying all 3 edge cases and Python-vs-SQL parity across `AA`, `DL`, and `UA`.

### Segment 3: Oracle SQL Warehouse & Aggregations (1:30 – 2:10)
- **On Screen:** Show `sql/01_ddl_star_schema.sql`, `sql/03_analytical_queries.sql`, and `sql/04_views.sql`.
- **Talking Points:**
  - Highlight check constraints (`CHK_FACT_CANCEL_NULLS`), role-playing origin/destination joins on `DIM_AIRPORT`, window functions (`DENSE_RANK()`, 3-month rolling average, `RATIO_TO_REPORT()`), and `FETCH FIRST 5 ROWS ONLY` for Top 5 Worst Routes.

### Segment 4: Power BI Dashboard & Business Insights (2:10 – 3:00)
- **On Screen:** Open `powerbi/airline_delay_dashboard.pbix` (built from `powerbi/POWERBI_DASHBOARD_GUIDE.md`) and `reports/INSIGHTS_SUMMARY.md`.
- **Talking Points:**
  - Slice by Airline (`AA`, `DL`, `UA`), Origin Airport, and Month; drill down from `Year -> Quarter -> Month` and `State -> Airport -> Route`.
  - Highlight Top 5 Worst Routes, peak summer/winter delay months, and how Late Aircraft/Carrier delays drive airport catering and meal-voucher planning.
