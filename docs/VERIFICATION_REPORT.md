# CommerceIQ – Phase 7 Verification & Audit Report

**Developer:** Pallavi B R (`https://github.com/pallavi-lab88`)
**Date Generated:** 2027-01-01
**Environment Audited:** Windows 11 sandbox (`CommerceIQ-Business-Analytics`)
**GitHub Upload Status:** Nothing uploaded or pushed. Local `.git` not initialized yet.

> **Strict Integrity Statement:** Zero test outputs, row counts, model metrics, or dashboard screenshots were fabricated. Every verification item below reflects the **actual observed state** in this environment.

---

## 1. Environment & Blocker Audit

| Check | Observed Status | Evidence |
|---|---|---|
| Python 3.11 on `PATH` | **BLOCKED (Not Installed)** | `python.exe`/`python3.exe` point to WindowsApps stub; `py -0` returned `No installed Pythons found!` |
| Local `.venv` | **Not Created** | `.venv\Scripts\python.exe` does not exist |
| Real Olist CSVs (`data/raw/`) | **PENDING (0 of 9 files)** | Only `.gitkeep` exists in `data/raw/` |
| Processed outputs / DBs | **PENDING** | `data/processed/`, `data/sample/`, `reports/` contain only `.gitkeep` |
| `.env` local file | **Not Created** | `.env.example` exists; user must copy to `.env` and set `DB_PASSWORD` |
| PostgreSQL CLI (`psql`) / Docker | **Not Installed on `PATH`** | Neither command found |
| Power BI Desktop (`PBIDesktop.exe`) | **PENDING (Not Detected)** | Absent from standard Program Files paths |
| Local Git Repository | **Not Initialized** | No `.git` folder inside project root (parent `C:\Users\npall\.git` exists — do not touch) |

Because Python 3.11, the Olist dataset, PostgreSQL, and Power BI Desktop are unavailable in this sandbox, **live execution of `pytest`, `ruff`, ETL, ML training, Streamlit browser rendering, and screenshot capture are PENDING local setup**.

---

## 2. 12-Point Verification Matrix

| # | Area | Static / Structural Audit | Runtime Execution |
|---|---|---|---|
| 1 | Real Olist dataset availability | Schema contract covers all 9 CSVs (`src/ingestion/schemas.py`) | **PENDING** (`data/raw/` has 0 CSVs) |
| 2 | Ingestion & ETL pipeline | Modular chunked loader, cleaners, FK checks, reconciliation, Parquet & CSV exporters, zero `TODO`/`FIXME` stubs | **PENDING** (requires Python + dataset) |
| 3 | PostgreSQL & SQLite/CSV fallback | `DB_*` env vars, 13 DDL tables, 9 views, safe `<65,535`-param chunking, SQLite demo mode, CSV export | **PENDING** (verified in CI `postgres-integration` job) |
| 4 | Advanced SQL queries | **PASS (static):** 34 queries (`Q01`–`Q34`), all required SQL features present, all 8 referenced views exist | **PENDING** (CI executes all queries on PostgreSQL 16) |
| 5 | Business KPI calculations | Item GMV, Freight, Gross Value, and Payments separated; GMV != profit disclaimer enforced | **PENDING** (`pytest` not runnable here) |
| 6 | RFM & Cohort retention | Strictly `customer_unique_id`; deterministic F thresholds; `NaN` for unobservable future cohort months | **PENDING** (`pytest` not runnable here) |
| 7 | ML forecasting & evaluation | Leak-free lags/rolls, chronological 70/15/15 + `TimeSeriesSplit`, baseline eligible, silhouette sample cap, strict `order_approved_at` delay allowlist | **PENDING** (requires Python + dataset) |
| 8 | Streamlit dashboard (8 pages) | All 8 page modules exist, synchronized global filters, Reset Filters, caching, CSV export, explicit Demo Mode banner | **PENDING** (requires Streamlit runtime + real screenshots) |
| 9 | Data quality validation | JSON + Markdown report generators, PK/FK/numeric/timeline checks, reconciliation invariant | **PENDING** (requires pipeline execution) |
| 10 | Security & secret management | **PASS (static):** 0 hardcoded secrets found outside `tests/`; `.gitignore` protects `.env`, `kaggle.json`, `data/raw/*.csv`, `data/processed/*.parquet`, `*.joblib` | **PASS** |
| 11 | Pytest test cases | **5 test files / 26 unit tests** covering config, ETL, SQLite idempotency, analytics, SQL features, ML anti-leakage, insights, and app filters | **PENDING** (`pytest` not installed here) |
| 12 | GitHub Actions CI workflow | **HARDENED:** least-privilege `permissions`, `concurrency` cancellation, `ruff`, `pytest --cov=src`, demo pipeline smoke tests, **PostgreSQL 16 service job running `Q01`–`Q34`** | **Ready** (runs on push to GitHub `main`) |

---

## 3. Static Audit Checks Actually Executed

- **Hardcoded Secret Scan:** `PASS` — 0 hardcoded password/API-key/token matches outside `tests/` and `.env.example`.
- **SQL Query Audit:** `PASS` — `34` numbered queries (`Q01`–`Q34`); `13` warehouse tables; `9` analytical views; all `8` referenced views match defined views; all required SQL features verified (`INNER JOIN`, `LEFT JOIN`, `WITH `, `ROW_NUMBER()`, `RANK()`, `DENSE_RANK()`, `LAG()`, `LEAD()`, `OVER (`, `CASE WHEN`, `FILTER (WHERE`, `DATE_TRUNC(`, `EXTRACT(`, `analytics.vw_`, `SUM(`, `EXISTS (`, `NTILE(`).
- **JSON & Notebook Syntax:** `PASS` — `powerbi/theme.json`, `notebooks/01_eda_data_profiling.ipynb`, and `notebooks/02_business_analytics_deep_dive.ipynb` all parsed cleanly as valid JSON.
- **Stub / Placeholder Scan:** `PASS` — 0 `TODO`, `FIXME`, `XXX`, or `NotImplementedError` stubs in `src/`, `app/`, `database/`, or `tests/`.
- **Non-Causal Insights Check:** `PASS` — 0 matches for causal claim phrases (`causes`, `caused by`, `drives lower`, `proves that`) in `src/insights/generator.py`.
- **Integrity Check:** `0` fake `.pbix` files and `0` fake screenshots in `screenshots/`.

---

## 4. Errors Found & Fixed During Phase 7 Audit

1. **`sql/02_analytical_views_postgres.sql` (`vw_seller_performance`):** Added missing `f.is_delivered AND` guard to `late_delivery_pct` numerator/denominator and `FILTER (WHERE f.is_delivered)` on `avg_delivery_days` so non-delivered orders can never enter seller SLA metrics.
2. **`sql/02_analytical_views_postgres.sql` (`vw_delivery_performance`):** Added missing `is_delivered AND` guard to `late_orders` and `late_delivery_pct`.
3. **`sql/02_analytical_views_postgres.sql` (`vw_customer_satisfaction`):** Added missing `is_delivered AND` guard to `'Delivered Late'` and `'Delivered On Time'` `CASE WHEN` branches.
4. **`src/forecasting/delivery_delay.py`:** Fixed `total_weight_g` and `total_volume_cm3` aggregations to use `sum(min_count=1)` so orders with all-missing product dimensions remain `NaN` (imputed cleanly by `SimpleImputer(strategy="median")`) instead of falsely becoming `0.0`.
5. **`.github/workflows/ci.yml`:** Hardened CI with least-privilege `permissions: contents: read`, `concurrency` cancellation, coverage reporting (`--cov=src`), demo pipeline smoke tests, and a **PostgreSQL 16 integration job** executing idempotent loads twice + all 34 SQL queries (`ON_ERROR_STOP=1`).

---

## 5. Actual Model Performance Metrics & Dataset Statistics

- **Real Olist Dataset Statistics:** *Pending — `data/raw/` currently contains 0 of 9 CSV files.*
- **Actual Model Performance Metrics (Sales Forecasting, K-Means Silhouette, Delivery Delay Prediction):** *Pending — Python 3.11 and real dataset not yet available locally.*
- **Actual `pytest` Pass/Fail Output:** *Pending — Python 3.11 / `pytest` not installed in this environment.*
- **Dashboard Screenshots (`screenshots/`):** *Pending — 0 images captured; must be captured from the live running Streamlit app on real data.*
- **Power BI Desktop Report (`.pbip` / `.pbix`):** *Pending — implementation package complete (`powerbi/`); desktop build must be completed manually on Windows Power BI Desktop.*

---

## 6. Known Limitations

- **No Profit / Margin Data:** Olist lacks COGS, commissions, refunds, marketing spend, and operating costs; GMV is strictly gross item price, not profit or net revenue.
- **Python Environment Required:** Local verification requires installing Python 3.11 (checking *"Add python.exe to PATH"*).
- **OneDrive Sync Caution:** Downloading ~100+ MB of Olist CSVs, creating `.venv`, or writing Parquet/SQLite DBs inside `OneDrive\Desktop` can cause slow I/O or file-locking; consider pausing OneDrive sync for `data/` and `.venv/`.
- **Power BI Desktop Manual Step:** The `.pbip` project must be assembled and visually reconciled inside Windows Power BI Desktop using `powerbi/POWER_BI_SETUP.md`.
- **Parent Git Repo Warning:** `C:\Users\npall\.git` exists above this folder. Run `git init -b main` inside `CommerceIQ-Business-Analytics` before committing locally.

---

## 7. Exact Commands Required to Run Locally (Windows 11 PowerShell)

```powershell
# 1. Navigate & initialize local git repository (isolates from C:\Users\npall\.git)
cd "C:\Users\npall\OneDrive\Desktop\CommerceIQ-Business-Analytics"
git init -b main

# 2. Install Python 3.11 from python.org (check "Add python.exe to PATH"), then:
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Configure local environment (never commit .env)
Copy-Item .env.example .env
# Edit .env to set DB_PASSWORD (and DB_HOST/DB_PORT/DB_NAME/DB_USER if customized)

# 4. Run linter & full automated test suite
ruff check src database app tests
pytest --cov=src --cov-report=term-missing

# 5. Quick end-to-end verification in clearly labeled Synthetic Demo Mode (no Postgres needed)
python -m src.ingestion.pipeline --demo --export-csv
python -m src.insights.generator --source demo
python -m src.forecasting.pipeline --source demo

# 6. Real Olist dataset workflow (after extracting all 9 CSVs into data/raw/)
docker compose up -d                                # optional PostgreSQL 16 container
python -m src.ingestion.pipeline --export-csv       # ETL + Parquet + CSV + Postgres + DQ report
python -m src.insights.generator --source postgres  # Real Executive Business Insights Report
python -m src.forecasting.pipeline --source postgres # Real ML evaluation, models & charts

# 7. Launch the 8-page Streamlit web app & capture real screenshots into screenshots/
streamlit run app/streamlit_app.py
```
