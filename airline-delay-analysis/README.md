# Airline Delay and Cancellation Analysis

**Domain:** Travel, Transport & Food  
**Core Stack:** Python (`pandas`, `numpy`, `pytest`) · Oracle SQL (Star Schema DDL, SQL*Loader, Window Aggregations, Views) · Power BI (DAX, Power Query M, Interactive Executive Dashboard)

---

## Project Overview

An end-to-end, industry-grade analytics pipeline that cleans raw US flight-operations logs, enforces operational data-quality invariants, models a **Kimball Star Schema** in **Oracle Database**, verifies delay and cancellation aggregations across Python and SQL, and delivers a ready-to-connect **Power BI** analytical layer.

### Key Edge Cases Addressed
1. **Cancelled Flights with Missing Times:** Enforces `IS_OPERATED = 0` and strict `NULL` actual flight times/delays (repairing any stray `0`-filled records) so averages never get artificially deflated.
2. **Negative Delays (Early Departures/Arrivals):** Preserves legitimate early operations (`-120 <= delay < 0` min) with explicit `IS_EARLY_DEPARTURE` / `IS_EARLY_ARRIVAL` flags while nullifying physically implausible sensor outliers (`< -120` or `> 1440` min).
3. **Overnight / Red-Eye Flights:** Resolves `HHMM` clock times (including `2400`) across midnight into full `DATE + TIME` timestamps and corrects naive `-1400`-minute rollover subtraction errors.

---

## Repository Structure

```text
airline-delay-analysis/
├── data/
│   ├── raw/                        # Raw BTS-schema CSVs (generated or Kaggle US Flight Delays)
│   └── processed/                  # Cleaned Star Schema CSVs + quarantine_flights.csv
├── docs/
│   ├── PROBLEM_STATEMENT_AND_KPIS.md
│   ├── SCHEMA_DESIGN.md            # Mermaid ER / Star-Schema Diagram & Data Dictionary
│   └── DEMO_SCRIPT.md              # 3-minute walkthrough storyboard
├── notebooks/
│   └── 01_airline_delay_cleaning_and_eda.ipynb
├── powerbi/
│   ├── POWERBI_DASHBOARD_GUIDE.md  # Step-by-step .pbix assembly & visual layout
│   ├── measures.dax                # Complete DAX KPI & route-ranking measure library
│   ├── power_query_m.pq            # Parameterized Power Query M ingestion scripts
│   └── theme.json                  # Executive aviation color theme
├── reports/
│   ├── DATA_QUALITY_REPORT.md      # Generated audit of anomalies detected & repaired
│   ├── INSIGHTS_SUMMARY.md         # Generated executive KPIs, 3-airline check & Top 5 routes
│   └── data_quality_metrics.json
├── sql/
│   ├── 01_ddl_star_schema.sql      # Oracle DDL, constraints & performance indexes
│   ├── 02_load_data.sql            # Seed merge + post-load integrity checks
│   ├── 03_analytical_queries.sql   # Airline, airport, monthly, cause & Top 5 route queries
│   ├── 04_views.sql                # Reporting views for Power BI consumption
│   └── sqlldr/                     # SQL*Loader .ctl control files
├── src/
│   ├── generate_sample_data.py     # Deterministic BTS-schema US flight dataset generator
│   ├── cleaning.py                 # Cleaning, rollover resolution & star-schema exporter
│   └── analytics.py                # Aggregations & INSIGHTS_SUMMARY.md generator
├── tests/
│   └── test_pipeline.py            # Edge-case unit tests + Python-vs-SQL parity suite
├── pyproject.toml
└── requirements.txt
```

---

## Quick Start

### 1. Environment Setup
```powershell
uv venv .venv --python 3.15
.venv\Scripts\activate
uv pip install -r requirements.txt
```

### 2. Generate Data, Clean & Generate Reports
```powershell
python src/generate_sample_data.py --rows 12000 --seed 42
python src/cleaning.py
python src/analytics.py
```
> **Using Kaggle / BTS Full CSVs:** Place `flights.csv` (renamed or symlinked to `flights_raw.csv`), `airlines.csv`, and `airports.csv` in `data/raw/` and run `python src/cleaning.py`.

### 3. Run Automated Verification Tests
```powershell
pytest -v
```

### 4. Load into Oracle Database
1. Run [`sql/01_ddl_star_schema.sql`](sql/01_ddl_star_schema.sql) in SQL*Plus / SQL Developer.
2. Load CSVs via SQL*Loader using `sql/sqlldr/*.ctl`, then run [`sql/02_load_data.sql`](sql/02_load_data.sql) for integrity verification.
3. Execute [`sql/04_views.sql`](sql/04_views.sql) and [`sql/03_analytical_queries.sql`](sql/03_analytical_queries.sql).

### 5. Build Power BI Dashboard (`.pbix`)
Follow [`powerbi/POWERBI_DASHBOARD_GUIDE.md`](powerbi/POWERBI_DASHBOARD_GUIDE.md) using the cleaned CSVs in `data/processed/`, `powerbi/measures.dax`, `powerbi/power_query_m.pq`, and `powerbi/theme.json`.

---

## Deliverables Checklist

- [x] Problem Statement & KPI Definitions ([`docs/PROBLEM_STATEMENT_AND_KPIS.md`](docs/PROBLEM_STATEMENT_AND_KPIS.md))
- [x] Star-Schema ER Diagram ([`docs/SCHEMA_DESIGN.md`](docs/SCHEMA_DESIGN.md))
- [x] Python Cleaning Script & Jupyter Notebook ([`src/cleaning.py`](src/cleaning.py), [`notebooks/01_airline_delay_cleaning_and_eda.ipynb`](notebooks/01_airline_delay_cleaning_and_eda.ipynb))
- [x] Oracle SQL Scripts — DDL, Load, Queries, Views ([`sql/`](sql/))
- [x] Data-Quality Report & Insights Summary ([`reports/DATA_QUALITY_REPORT.md`](reports/DATA_QUALITY_REPORT.md), [`reports/INSIGHTS_SUMMARY.md`](reports/INSIGHTS_SUMMARY.md))
- [x] Power BI Data Model, DAX, Power Query M, Theme & Build Guide ([`powerbi/`](powerbi/))
- [x] Automated Test Suite ([`tests/test_pipeline.py`](tests/test_pipeline.py))
- [x] Demo Video Script ([`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md))
