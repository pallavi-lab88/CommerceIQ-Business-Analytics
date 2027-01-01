# CommerceIQ – QA & Security Test Report

**Audit Date:** 2027-01-01
**Environment:** Windows 11 sandbox (`CommerceIQ-Business-Analytics`)
**Python Runtime Available:** **No** (`py -0` reported `No installed Pythons found!`; `python.exe` points to WindowsApps stub; `.venv` not created)

> **Honest Test Accounting:** Because Python 3.11 and `pytest` are **not installed** in this environment, **automated Pytest execution could NOT run here**. All Pytest test cases are reported honestly as **SKIPPED (runtime unavailable)** — zero executions are invented or hidden.

---

## 1. Execution Summary

| Category | Executed | Passed | Failed | Skipped (Blocked) |
|---|---:|---:|---:|---:|
| Static Security / Secret / PII Checks | 6 | 6 | 0 | 0 |
| Static Code / SQL / JSON / Clean-Install Checks | 6 | 6 | 0 | 0 |
| Automated Pytest Suite (`6` files, `33` tests) | 0 | 0 | 0 | 33 *(Python 3.11 not installed)* |
| Live PostgreSQL Integration (`Q01`–`Q34` + idempotent reload) | 0 | 0 | 0 | 1 *(no Python/Postgres here; automated in CI)* |
| Clean-Install Streamlit App Startup & Page Walkthrough | 0 | 0 | 0 | 8 pages *(requires Python 3.11 + deps)* |

---

## 2. Static & Security Audit Results (Actually Executed)

| Check | Result | Details |
|---|---|---|
| Hardcoded credentials / API keys scan | **PASS** | 0 matches across `src/`, `app/`, `database/`, `sql/`, `powerbi/`, `.github/` |
| `.env` committed check | **PASS** | Only `.env.example` exists; `.env` absent & git-ignored |
| `kaggle.json` committed check | **PASS** | 0 `kaggle.json` files inside repository |
| `.gitignore` protection rules | **PASS** | Covers `.env`, `kaggle.json`, `data/raw/*.csv`, `data/processed/*.parquet`, `*.joblib`, logs |
| Unnecessary PII audit | **PASS** | Olist uses anonymized hashed IDs (`customer_id`, `customer_unique_id`, `seller_id`); no names, emails, phones, or street addresses stored |
| Fake `.pbix` / fake screenshots check | **PASS** | 0 fake `.pbix` binaries; 0 fabricated screenshots |
| Stub / placeholder scan | **PASS** | 0 `TODO`, `FIXME`, `XXX`, or `NotImplementedError` stubs in Python source |
| SQL query & view reference audit | **PASS** | 34 numbered queries (`Q01`–`Q34`), 13 tables, 9 views; all 8 referenced views exist |
| Non-causal insight language check | **PASS** | 0 causal claim phrases in `src/insights/generator.py` |
| JSON & Notebook syntax | **PASS** | `powerbi/theme.json` and both `.ipynb` notebooks parsed cleanly |
| Power Query M script inventory | **PASS** | 11 `.pq` scripts present with zero hardcoded passwords |
| Clean-install file manifest | **PASS** | `requirements.txt`, `pyproject.toml`, `.env.example`, `.gitignore`, `LICENSE`, `README.md`, `.github/workflows/ci.yml`, SQL scripts, `app/streamlit_app.py` all present |

---

## 3. Automated Pytest Inventory (Ready for Local & CI Execution)

| Test File | Tests | Coverage Focus | Status Here |
|---|---:|---|---|
| [test_config.py](../tests/test_config.py) | 5 | `DB_*` env vars, secret masking, missing `DB_PASSWORD`, SQLite path, invalid int env, rotating log file | SKIPPED (no Python) |
| [test_etl_pipeline.py](../tests/test_etl_pipeline.py) | 5 | ZIP leading zeros, missing columns, exact/PK duplicates, negative vs. zero prices/payments, shared `review_id`, Brazil geo filter, anti-fan-out reconciliation, `customer_unique_id`, SQLite rerun idempotency, missing-dataset instructions | SKIPPED (no Python) |
| [test_analytics.py](../tests/test_analytics.py) | 8 | Sales GMV/Freight/Payment separation, YoY/MoM gap handling, `customer_unique_id` repeat rate, RFM segments, `NaN` unobservable cohort months, logistics SLA denominator exclusions, seller/product anti-fan-out & Pareto, insights disclaimer, 34-query SQL feature checklist | SKIPPED (no Python) |
| [test_ml_and_insights.py](../tests/test_ml_and_insights.py) | 5 | Strictly-past lag/rolling features, forecasting baseline eligibility & uncertainty intervals, K-Means silhouette & RFM crosstab, delay prediction anti-leakage & `INFEASIBLE` gate, 5-field non-causal insights | SKIPPED (no Python) |
| [test_app_logic.py](../tests/test_app_logic.py) | 3 | Synchronized global filters, empty date range handling, all 8 Streamlit page importability | SKIPPED (no Python) |
| [test_qa_audit.py](../tests/test_qa_audit.py) | 7 | Empty datasets across all 9 tables, invalid timestamps & numeric types (`0`, `1.5`, `"abc"`, `-1`), unreachable DB failure handling, ML empty-data handling, seed reproducibility, security & memory guardrails, clean-install file check | SKIPPED (no Python) |
| **Total** | **33** | — | **0 executed / 33 skipped** |

---

## 4. Errors Discovered & Fixed During QA Audit

1. **Empty-dataset crash in `_build_fact_orders` ([src/preprocessing/cleaners.py](../src/preprocessing/cleaners.py)):** Added explicit `if orders.empty:` early return with full schema columns so `.dt.strftime` never crashes on empty CSVs.
2. **Invalid non-integer/non-positive sequence keys ([src/preprocessing/cleaners.py](../src/preprocessing/cleaners.py)):** Added `(< 1) | (% 1 != 0)` validation to `order_item_id` and `payment_sequential` so bad values (`0`, `-1`, `1.5`) are excluded before violating PostgreSQL `CHECK (>= 1)` constraints.
3. **Empty-dataset crash in `get_filter_bounds` ([app/data_service.py](../app/data_service.py)):** Guarded against empty `fact_orders` / all-`NaT` timestamps so Streamlit never raises `AttributeError: 'NaTType' object has no attribute 'date'`.
4. **Missing `is_delivered` guards in 3 SQL views ([sql/02_analytical_views_postgres.sql](../sql/02_analytical_views_postgres.sql)):** Fixed `vw_seller_performance`, `vw_delivery_performance`, and `vw_customer_satisfaction` to match Python SLA denominator logic strictly.
5. **All-`NaN` physical dimensions turning into `0.0` ([src/forecasting/delivery_delay.py](../src/forecasting/delivery_delay.py)):** Switched to `sum(min_count=1)` so missing product dimensions stay `NaN` for median imputation.
6. **Test safety order in `test_database_connection_failure_returns_false_cleanly` ([tests/test_qa_audit.py](../tests/test_qa_audit.py)):** Moved `pytest.importorskip("psycopg2")` before `create_engine("postgresql+psycopg2://...")` and removed unused `Path` import.

---

## 5. GitHub Actions CI Coverage

[ci.yml](../.github/workflows/ci.yml) runs automatically on every push/PR to `main` using **only small clearly labeled synthetic fixtures** (no restricted datasets, no private credentials):
- `lint-and-test`: Installs `requirements.txt`, runs `ruff check src database app tests`, runs `pytest --cov=src --cov-report=term-missing`, and smoke-tests `--demo` ETL, insights, and ML pipelines.
- `postgres-integration`: Spins up ephemeral `postgres:16-alpine`, runs idempotent ETL load **twice**, and executes all 34 SQL queries (`psql -v ON_ERROR_STOP=1`).

---

## 6. How to Execute All Tests Locally (Clean Install Verification)

```powershell
cd "C:\Users\npall\OneDrive\Desktop\CommerceIQ-Business-Analytics"
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
ruff check src database app tests
pytest --cov=src --cov-report=term-missing
python -m src.ingestion.pipeline --demo --export-csv
streamlit run app/streamlit_app.py
```
