# CommerceIQ – Implementation Plan

**Developer:** Pallavi B R (`https://github.com/pallavi-lab88`)
**Target Roles:** Data Analyst, Business Intelligence Analyst, Product Analyst, Analytics Engineer (2027 Graduates)
**Target Environment:** Windows 11 laptop, Intel i5 processor, 8 GB RAM, free & open-source stack only
**Dataset:** [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/olistbr/brazilian-ecommerce) (~100,000 historical orders across 9 CSV tables)

> **Integrity Rule:** Never fabricate or replace real dataset records. Synthetic data is strictly restricted to clearly labeled unit tests (`tests/`) and an optional, explicitly badged UI demo mode. Exact row counts, date ranges, and KPI metrics will be populated only after profiling the real downloaded CSV files.

---

## Business Problem Coverage Matrix

| # | Business Problem | Primary Analytical Output | Planned Phase |
|---|---|---|---|
| 1 | Sales performance | Revenue, GMV, AOV, MoM/YoY growth, category & state revenue mix | Phases 3–5 |
| 2 | Customer behavior | RFM segmentation, purchase frequency, order-value distribution, payment method mix | Phases 3–5 |
| 3 | Customer retention | Repeat purchase rate, monthly cohort retention heatmap, churn-risk proxy | Phases 3–5 |
| 4 | Seller performance | Revenue, order volume, fulfillment lead time, late-dispatch rate, review score ranking | Phases 3–5 |
| 5 | Delivery performance | Actual vs. estimated delivery delta, carrier/transit time, late delivery rate by state | Phases 3–5 |
| 6 | Order cancellations | Cancellation & unavailability rates by category, seller, state, and month | Phases 3–5 |
| 7 | Sales forecasting | Weekly/daily revenue forecasting with time-series CV & baseline comparison | Phase 4 |
| 8 | Product performance | Top/bottom categories, Pareto (80/20) revenue share, freight-to-price ratio | Phases 3–5 |
| 9 | Customer satisfaction | Review score distribution, delay-vs-review correlation, low-score root drivers | Phases 3–5 |
| 10 | Data quality | Schema checks, null/duplicate rates, referential integrity, outlier flags & audit table | Phase 2 |

---

## Phased Delivery Roadmap

### Phase 0: Foundation & Architecture (`Completed`)
- Inspect workspace and local toolchain.
- Establish repository directory structure matching project layout.
- Add root configuration files (`.gitignore`, `.env.example`, `requirements.txt`, `pyproject.toml`, `docker-compose.yml`, `LICENSE`).
- Write architecture documentation (`docs/ARCHITECTURE.md`), implementation plan (`docs/IMPLEMENTATION_PLAN.md`), dataset guide (`data/README.md`), and root `README.md`.
- Add foundational Python config & logging modules (`src/config.py`, `src/logging_config.py`) and smoke tests (`tests/test_config.py`).
- Configure GitHub Actions CI workflow (`.github/workflows/ci.yml`).

### Phase 1: Real Data Acquisition & Profiling (`Planned`)
- Download all 9 Olist CSV files locally into `data/raw/` (git-ignored).
- Build `src/ingestion/loader.py` with chunked reading and explicit dtype specifications.
- Create `notebooks/01_eda_data_profiling.ipynb` to profile actual row counts, date spans, nulls, duplicates, and orphan foreign keys.
- Publish `docs/DATA_DICTIONARY.md` verified directly against the downloaded CSV headers and types.
- **Exit Criteria:** All 9 files verified locally; actual schema and profiling summary documented without fabrication.

### Phase 2: Data Validation & ETL Pipeline (`Code Complete – Real-Data Execution Pending`)
- Implemented `src/ingestion/schemas.py`, `src/ingestion/download_dataset.py`, `src/ingestion/loader.py`, `src/ingestion/demo_data.py`, `src/ingestion/load_db.py`, and `src/ingestion/pipeline.py`.
- Implemented `src/preprocessing/cleaners.py` with full cleaning audit summaries and grain-safe `fact_orders` builder (`customer_unique_id` repeat-order tracking).
- Implemented `src/validation/checks.py` and `src/validation/report.py` generating JSON + Markdown Data Quality & Reconciliation reports.
- Added `database/connection.py`, `sql/01_schema_postgres.sql`, `sql/02_analytical_views_postgres.sql`, and lightweight SQLite demo mode.
- Added `docs/ER_DIAGRAM.md`, `docs/DATA_DICTIONARY.md`, and `docs/DATABASE_CONFIG.md`.
- **Pending Exit Criteria:** Install Python 3.11 locally, run `pytest`, download the 9 real Olist CSVs into `data/raw/`, execute the pipeline against real data, and verify reconciliation.

### Phase 3: SQL Analytics Layer & Python KPI Modules (`Code Complete – Real-Data Execution Pending`)
- Implemented all 7 Python analytics modules in `src/analytics/` (`data_loader.py`, `sales.py`, `customers.py`, `rfm.py`, `cohorts.py`, `sellers.py`, `logistics.py`, `products.py`).
- Authored 34 documented PostgreSQL business queries (`Q01`–`Q34`) in `sql/03_business_queries_postgres.sql`.
- Implemented deterministic rule-based insights engine (`src/insights/generator.py`) and KPI specification (`docs/KPI_DEFINITIONS.md`).
- Added `notebooks/01_eda_data_profiling.ipynb`, `notebooks/02_business_analytics_deep_dive.ipynb`, and `tests/test_analytics.py`.
- **Pending Exit Criteria:** Run `pytest`, execute queries against PostgreSQL with the real Olist dataset, and generate verified `reports/executive_insights_report.md`.

### Phase 4: Forecasting, ML & Automated Business Insights (`Code Complete – Real-Data Training Pending`)
- Implemented `src/forecasting/sales_forecasting.py` (naive, seasonal naive, Random Forest, HistGradientBoosting, chronological 70/15/15 split + `TimeSeriesSplit` CV, MAE/RMSE/WAPE/R², recursive forecast + uncertainty intervals).
- Implemented `src/forecasting/customer_segmentation.py` (log1p + `StandardScaler` + K-Means evaluated via memory-safe silhouette score, ARI vs. rule-based RFM).
- Implemented `src/forecasting/delivery_delay.py` (strict `order_approved_at` prediction time, leak-free allowlist assertion, feasibility gate, majority baseline vs. Logistic Regression vs. HistGradientBoosting, precision/recall/F1/ROC-AUC/PR-AUC).
- Upgraded `src/insights/generator.py` to emit 5-field deterministic non-causal insights (`metric`, `time_period`, `supporting_value`, `comparison_or_evidence`, `suggested_business_action`).
- Added `src/forecasting/pipeline.py`, `docs/MODEL_CARDS.md`, and `tests/test_ml_and_insights.py`.
- **Pending Exit Criteria:** Run `pytest` and `python -m src.forecasting.pipeline --source postgres` on the real Olist dataset and inspect real metrics & charts.

### Phase 5: Interactive Streamlit Application (`Code Complete – Live Browser Run Pending`)
- Built enterprise Navy/White/Indigo/Teal theme in `.streamlit/config.toml` and `app/ui_theme.py`.
- Built cached data & synchronized filter service in `app/data_service.py` with CSV export and empty-state helpers.
- Built all 8 pages in `app/pages_views/` wired through `app/streamlit_app.py` with global Date/Category/State filters, Reset Filters, explicit dataset period badge, and prominent synthetic Demo Mode banner.
- Added `tests/test_app_logic.py` and real-capture guide in `screenshots/README.md`.
- **Pending Exit Criteria:** Install Python 3.11 + `requirements.txt`, launch `streamlit run app/streamlit_app.py` against real Olist data, verify every page interactively, and save real screenshots to `screenshots/`.

### Phase 6: Power BI Layer (`Implementation Package Complete – Manual Desktop Build Pending`)
- Created `powerbi/dax_measures.dax` (15 required + reusable companion measures with SQL parity notes).
- Created 11 parameterized Power Query M scripts in `powerbi/power_query/` supporting both PostgreSQL and CSV fallback with zero hardcoded passwords.
- Created `powerbi/theme.json`, `powerbi/model_diagram.md`, `powerbi/dashboard_layout.md` (6 pages), and `powerbi/POWER_BI_SETUP.md` (PBIP guide + SQL reconciliation checklist).
- **Pending Exit Criteria:** Build `powerbi/CommerceIQ.pbip` locally in free Power BI Desktop, verify all 15+ KPIs against PostgreSQL `Q01`–`Q33`, and save real screenshots to `screenshots/`.

### Phase 7: Testing, CI Hardening & Portfolio Polish (`Audit Complete – Local Runtime Pending`)
- Completed static security/secret scan, SQL feature & view-reference audit (`Q01`–`Q34`), JSON/notebook validation, stub scan, and non-causal wording check.
- Fixed 3 missing `is_delivered AND` guards in `sql/02_analytical_views_postgres.sql` and `sum(min_count=1)` missing-dimension handling in `src/forecasting/delivery_delay.py`.
- Hardened `.github/workflows/ci.yml` with least-privilege permissions, concurrency cancellation, coverage reporting, demo pipeline smoke checks, and a PostgreSQL 16 integration job.
- Published honest audit summary in `docs/VERIFICATION_REPORT.md`.
- **Pending Exit Criteria:** Install Python 3.11 + real Olist CSVs locally, execute `pytest`, ETL, ML, Streamlit, capture real screenshots, and build `powerbi/CommerceIQ.pbip`.

---

## Key Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Limited RAM (8 GB) with ~1M geolocation rows | OOM or sluggish ETL/UI | Chunked CSV reading, dtype downcasting, Parquet intermediates, ZIP-prefix deduplication, PostgreSQL pre-aggregates |
| Olist partial edge months (sparse early/late dates) | Skewed forecasting/trends | Explicitly profile date coverage in Phase 1 and document complete vs. partial months before modeling |
| `customer_id` vs. `customer_unique_id` confusion | Incorrect retention/repeat-rate KPIs | Enforce `customer_unique_id` for retention/RFM in SQL and tests; document in `DATA_DICTIONARY.md` |
| Order-level vs. item-level double counting | Inflated revenue when joining payments/items | Aggregate items and payments to `order_id` grain before joining to `fact_orders` |
| Missing local Python/Docker on Windows | Setup friction | Provide native PostgreSQL option plus optional Docker Compose and step-by-step Windows Python 3.11 setup instructions |
