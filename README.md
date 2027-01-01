# CommerceIQ – AI-Powered E-Commerce Business Intelligence

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-8_Pages-FF4B4B?logo=streamlit&logoColor=white)
![Power BI](https://img.shields.io/badge/Power_BI-PBIP_Package-F2C811?logo=powerbi&logoColor=black)
![CI](https://img.shields.io/badge/GitHub_Actions-CI_Ready-2088FF?logo=githubactions&logoColor=white)

> An end-to-end, open-source e-commerce analytics and business intelligence platform transforming raw transactional CSVs from the real [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/olistbr/brazilian-ecommerce) (~100,000 historical orders) into a validated PostgreSQL star schema, 34 analytical SQL queries, leak-free ML models, deterministic executive insights, an 8-page Streamlit web app, and a Power BI implementation package.
>
> Designed to run reliably on a **Windows 11 laptop (Intel i5, 8 GB RAM)** with **zero paid APIs or cloud services**.

**Author:** Pallavi B R · **GitHub:** [github.com/pallavi-lab88](https://github.com/pallavi-lab88) · **Target Roles:** Data Analyst · BI Analyst · Product Analyst · Analytics Engineer (2027 Graduates)

---

## 1. Business Problem

Marketplace transaction data is fragmented across orders, line items, split payments, reviews, sellers, products, and geolocation coordinates. Naive analysis routinely produces **inflated revenue** (multi-item × split-payment fan-out), **wrong repeat-purchase rates** (grouping per-order `customer_id` instead of person-level `customer_unique_id`), **distorted delivery SLAs** (counting undelivered orders as late), and **misleading profit claims** (treating GMV as net profit).

CommerceIQ solves these problems with strict grain discipline, automated data-quality auditing, leak-free evaluation, and clear stakeholder dashboards. See [docs/BUSINESS_REQUIREMENTS.md](docs/BUSINESS_REQUIREMENTS.md).

---

## 2. Project Objectives

- Build a reproducible, idempotent ETL pipeline turning raw Olist CSVs into an analytics-ready PostgreSQL star schema (with SQLite/CSV fallback).
- Deliver verified KPI analytics across **10 business domains**: sales, customer behavior, retention, sellers, delivery SLA, cancellations, forecasting, products, satisfaction, and data quality.
- Benchmark explainable ML models honestly against simple baselines with zero data leakage.
- Present insights through both **Streamlit + Plotly** and **Power BI** (Power Query + DAX).
- Maintain production engineering standards: automated tests, CI/CD, credential safety, and honest reporting.

---

## 3. Key Features

- **Idempotent ETL & Data Quality Audit:** Chunked loading, ZIP leading-zero preservation, anomaly flagging, FK enforcement, financial reconciliation (`<= 0.01`), JSON/Markdown audit reports.
- **Grain-Safe Warehouse & SQL Library:** `13` PostgreSQL tables, `9` analytical views, and **`34` documented queries (`Q01`–`Q34`)**.
- **7 Modular Python Analytics Domains:** Item GMV vs. Freight vs. Payments separation, exact YoY/MoM rules, `customer_unique_id` RFM & observable-only cohorts, anti-fan-out seller scorecards, eligible-delivered SLA metrics, and Pareto 80/20 product analysis.
- **Explainable ML (CPU-friendly):** Sales forecasting (4 models, baseline-eligible, uncertainty intervals), K-Means RFM clustering (silhouette-evaluated), and pre-dispatch delivery delay risk (`order_approved_at`, feasibility-gated).
- **Zero-Cost Automated Insights:** Deterministic 5-field executive recommendations using strictly non-causal observational phrasing.
- **Dual BI Layer:** **8-page Streamlit app** (global filters, caching, CSV export, explicit Demo Mode banner) + **Power BI package** (`15+` DAX measures, `11` Power Query M scripts, theme, model diagram, 6-page layout spec).

---

## 4. System Architecture

```mermaid
flowchart LR
    A["Raw Olist CSVs\n(data/raw/)"] --> B["Schema & Data Validation\n(src/validation/)"]
    B --> C["Python ETL & Cleaning\n(src/ingestion/, preprocessing/)"]
    C --> D["Compressed Parquet\n(data/processed/)"]
    C --> E["PostgreSQL 16 Warehouse\n(analytics schema)"]
    C -. "Fallback / Demo" .-> S["SQLite / CSV Export"]
    B --> Q["Data Quality Audit\n(reports/ & audit table)"]
    E --> F["SQL (Q01–Q34) & Python\nAnalytics Modules"]
    F --> G["ML Forecasting, K-Means\n& Delay Risk"]
    F --> H["Deterministic 5-Field\nInsights Engine"]
    G --> H
    F --> I["Streamlit + Plotly\n(8-Page Web App)"]
    G --> I
    H --> I
    E --> J["Power BI Desktop\n(Power Query + DAX)"]
```

Detailed diagrams and hardware trade-offs: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/ER_DIAGRAM.md](docs/ER_DIAGRAM.md).

---

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| Data & ETL | Python 3.11, Pandas, NumPy, PyArrow (Parquet), `python-dotenv` |
| Database & SQL | PostgreSQL 16, SQLAlchemy 2.0, `psycopg2-binary`, SQLite (fallback/demo) |
| Machine Learning | Scikit-learn (`RandomForestRegressor`, `HistGradientBoosting`, `LogisticRegression`, `KMeans`), Joblib |
| BI & Visualization | Streamlit, Plotly, Power BI Desktop, DAX, Power Query (M) |
| Quality & DevOps | Pytest, `pytest-cov`, Ruff, GitHub Actions CI, Docker Compose (optional) |

---

## 6. Dataset Source & Attribution

- **Dataset:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/olistbr/brazilian-ecommerce) (Kaggle, ~100,000 historical orders across 9 CSV files).
- **Redistribution:** Raw CSV files are **NOT** committed to this repository (excluded via `.gitignore`). Download them directly from Kaggle into `data/raw/`. See [data/README.md](data/README.md).
- **Data Integrity:** Synthetic data is strictly confined to unit tests (`tests/`) and an opt-in, prominently badged **Demo Mode** (`--demo` / `DEMO_MODE=true`).

---

## 7. Data Pipeline & Validation

```text
Raw CSV (read-only) -> Header & dtype checks -> Trim / normalize / translate categories
    -> Validate PKs, numeric bounds, timestamps & Brazil geo coordinates
    -> Aggregate geolocation to ZIP-prefix median & pre-aggregate order_items/payments/reviews
    -> Enforce hard FKs & reconcile totals (<= 0.01)
    -> Persist Parquet + JSON/MD Data Quality Report + atomic transactional DB reload
```

Every cleaning decision and exclusion reason is documented in [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

---

## 8. Database Schema

Star-schema warehouse inside PostgreSQL `analytics` schema (see [docs/ER_DIAGRAM.md](docs/ER_DIAGRAM.md)):
- **Dimensions:** `dim_date`, `dim_customers` (indexed `customer_unique_id`), `dim_sellers`, `dim_products`, `dim_geolocation`, `dim_category_translation`
- **Normalized Transactional:** `orders`, `order_items`, `order_payments`, `order_reviews`
- **Reporting Fact (1 row / `order_id`):** `fact_orders` (pre-aggregated items, payments, reviews, delivery SLAs, `customer_order_seq`, `cohort_year_month`)
- **Governance:** `etl_runs`, `data_quality_audit`

---

## 9. Advanced SQL Implementation

- [sql/01_schema_postgres.sql](sql/01_schema_postgres.sql) — Idempotent DDL, PKs, FKs, `CHECK` constraints, indexes.
- [sql/02_analytical_views_postgres.sql](sql/02_analytical_views_postgres.sql) — `9` grain-safe analytical views.
- [sql/03_business_queries_postgres.sql](sql/03_business_queries_postgres.sql) — **`34` business queries (`Q01`–`Q34`)** demonstrating `INNER JOIN`, `LEFT JOIN`, CTEs, subqueries (`EXISTS`, scalar), `ROW_NUMBER()`, `RANK()`, `DENSE_RANK()`, `LAG()`, `LEAD()`, `SUM() OVER`, `NTILE(5)`, `CASE WHEN`, conditional aggregation (`FILTER`), `DATE_TRUNC`, `EXTRACT`, and `GENERATE_SERIES`.

---

## 10. Analytical Modules

Full formulas & denominators: [docs/KPI_DEFINITIONS.md](docs/KPI_DEFINITIONS.md).

1. **Sales (`sales.py`):** Item GMV, Freight, Gross Value, Payments, AOV, MoM & exact YoY growth, payment mix, regional sales.
2. **Customers (`customers.py`):** `customer_unique_id` uniqueness, repeat purchase rate, lifetime historical spend, frequency buckets, acquisition trends.
3. **RFM (`rfm.py`):** Deterministic tie-safe frequency thresholds (`1–5+` orders), percentile-rank R/M quintiles, 6 named business segments.
4. **Cohorts (`cohorts.py`):** Monthly acquisition cohorts keeping future unobservable periods as `NaN` (never `0%`).
5. **Sellers (`sellers.py`):** Anti-fan-out `(seller_id, order_id)` rollup, multi-seller tracking, rankings with min-order thresholds.
6. **Logistics (`logistics.py`):** Eligible-delivered SLA denominators (undelivered excluded), delay days, cancellations/unavailability, review outcome association.
7. **Products (`products.py`):** Category & SKU metrics, ASP, freight-to-GMV %, Pareto ABC (`80/95/100`) classification.

---

## 11. Machine Learning Methodology

Detailed model cards: [docs/MODEL_CARDS.md](docs/MODEL_CARDS.md).

- **Sales Forecasting (`sales_forecasting.py`):** Continuous `W-MON` or `D` series, partial edge trimming, strictly-past lags & shifted rolling stats, chronological 70/15/15 split + `TimeSeriesSplit` CV comparing Naive, Seasonal Naive, Random Forest, and HistGradientBoosting (**baseline eligible to win**). Reports MAE, RMSE, WAPE, R² interpretation, and 80%/95% empirical residual intervals.
- **K-Means Segmentation (`customer_segmentation.py`):** `log1p`-scaled RFM features, memory-safe silhouette evaluation (`sample_size=5,000`), comparison vs. rule-based RFM via cross-tab & ARI.
- **Delivery Delay Prediction (`delivery_delay.py`):** Explicit pre-dispatch prediction time (`order_approved_at`), runtime anti-leakage assertion, feasibility gate (`INFEASIBLE` when data/positives insufficient), majority baseline vs. Logistic Regression vs. HistGradientBoosting (precision, recall, F1, ROC-AUC, PR-AUC).

---

## 12. Actual Model Evaluation Results

> **Pending Local Execution:** Real Olist CSVs (`data/raw/`) and Python 3.11 are not yet installed in the audit build environment, so **no metrics are fabricated here**.
>
> Run `python -m src.forecasting.pipeline --source postgres` locally after ETL to generate genuine metrics in `reports/ml/`.

---

## 13. Dashboard Screenshots

> **Pending Real Captures:** No synthetic or fake mockups are included. After running `streamlit run app/streamlit_app.py` against real Olist data, save the 8 genuine captures following [screenshots/README.md](screenshots/README.md) and embed them here.

---

## 14. Actual Business Insights

> **Pending Real Execution:** Run `python -m src.insights.generator --source postgres` against the real Olist warehouse to populate `reports/executive_insights_report.md` with verified 5-field findings (`metric`, `time_period`, `supporting_value`, `comparison_or_evidence`, `suggested_business_action`) using strictly non-causal observational phrasing.

---

## 15. Installation, PostgreSQL & Environment Setup

Full Windows 11 walkthrough: [docs/INSTALLATION.md](docs/INSTALLATION.md) · Database guide: [docs/DATABASE_CONFIG.md](docs/DATABASE_CONFIG.md).

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # Set DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
docker compose up -d          # Optional PostgreSQL 16 Alpine (512 MB cap)
```

---

## 16. Execution: ETL, Streamlit, Power BI & Testing

```powershell
# ETL pipeline (real Olist CSVs in data/raw/ -> PostgreSQL + Parquet + CSV + DQ report)
python -m src.ingestion.pipeline --export-csv

# Quick preview without Kaggle data or PostgreSQL (explicitly labeled synthetic demo)
python -m src.ingestion.pipeline --demo --export-csv

# Insights & ML pipelines
python -m src.insights.generator --source postgres
python -m src.forecasting.pipeline --source postgres

# Launch 8-page Streamlit web app
streamlit run app/streamlit_app.py

# Lint & run automated Pytest suite (6 files, 33 tests)
ruff check src database app tests
pytest --cov=src --cov-report=term-missing
```

**Power BI Desktop:** Microsoft Power BI Desktop is configured via our Git-friendly package in [powerbi/](powerbi/) (`dax_measures.dax`, `11` Power Query M scripts, `theme.json`, `model_diagram.md`, `dashboard_layout.md`, `SQL_RECONCILIATION_QUERY.sql`). Follow [powerbi/POWER_BI_SETUP.md](powerbi/POWER_BI_SETUP.md) to build `powerbi/CommerceIQ.pbip` locally. *(Status: Manual desktop build pending.)*

---

## 17. Project Folder Structure

```text
CommerceIQ-Business-Analytics/
├── app/                     # 8-page Streamlit + Plotly enterprise app
├── src/
│   ├── config.py            # DB_* env config & password masking
│   ├── logging_config.py    # Console + rotating file logging
│   ├── ingestion/           # Schemas, loader, Kaggle helper, DB loader, demo mode, ETL CLI
│   ├── preprocessing/       # Cleaners, validation audits & fact_orders builder
│   ├── validation/          # Automated quality checks & JSON/MD reports
│   ├── analytics/           # 7 KPI modules + backend-agnostic loader
│   ├── forecasting/         # Forecasting, K-Means RFM, leak-free delay risk, ML CLI
│   └── insights/            # 5-field deterministic rule-based insights engine
├── database/                # SQLAlchemy engine factories (PostgreSQL & SQLite)
├── sql/                     # Schema DDL, 9 views, 34 queries (Q01–Q34)
├── powerbi/                 # DAX measures, 11 .pq scripts, theme, model & layout docs
├── notebooks/               # Profiling & analytics deep-dive notebooks
├── tests/                   # 6 Pytest files (33 synthetic unit/QA tests)
├── docs/                    # BRD, architecture, ER, dictionary, KPIs, model cards, interview guide
├── reports/                 # TEST_REPORT.md, DATA_QUALITY_REPORT.md & generated outputs
├── screenshots/             # Real dashboard capture checklist & images
├── data/                    # raw/ (git-ignored), processed/ (git-ignored), sample/
├── .github/workflows/ci.yml # Lint, Pytest coverage, demo smoke & PostgreSQL 16 verification
├── docker-compose.yml       # Optional PostgreSQL 16 Alpine
├── pyproject.toml           # Metadata, Pytest & Ruff config
└── requirements.txt         # Python 3.11 open-source dependencies
```

---

## 18. Current Status, Limitations & Future Improvements

| Component | Status |
|---|---|
| Code, SQL (`Q01`–`Q34`), ML, Streamlit (`8` pages), CI, Power BI package, Docs | **Complete** |
| Local Python 3.11 `pytest` / real Olist ETL / ML metrics / Streamlit screenshots | **Pending** *(see [reports/TEST_REPORT.md](reports/TEST_REPORT.md))* |
| Power BI Desktop `.pbip` assembly & visual KPI reconciliation | **Pending** *(manual desktop step)* |

**Key Limitations:** See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) — notably: GMV is **not** profit/net revenue (no COGS/fees/marketing in Olist); historical Brazilian window (~2016–2018); observational correlations only; univariate forecasting lacks promotional regressors.

**Future Improvements:** Add dbt for SQL transformation lineage, automated SLA anomaly alerting, incremental ingestion simulation, and live deployment of an explicitly licensed sample/synthetic showcase.

---

## 19. Documentation Hub

- [Business Requirements](docs/BUSINESS_REQUIREMENTS.md) · [Architecture](docs/ARCHITECTURE.md) · [ER Diagram](docs/ER_DIAGRAM.md)
- [Data Dictionary](docs/DATA_DICTIONARY.md) · [KPI Definitions](docs/KPI_DEFINITIONS.md) · [Model Cards](docs/MODEL_CARDS.md)
- [Installation Guide](docs/INSTALLATION.md) · [Database Config](docs/DATABASE_CONFIG.md) · [Deployment Guide](docs/DEPLOYMENT.md) · [Power BI Setup](powerbi/POWER_BI_SETUP.md)
- [Test Report](reports/TEST_REPORT.md) · [Data Quality Report](reports/DATA_QUALITY_REPORT.md) · [Known Limitations](docs/KNOWN_LIMITATIONS.md)
- [Contributing](docs/CONTRIBUTING.md) · [Interview Guide](docs/INTERVIEW_GUIDE.md)

---

## 20. License Notice

> **Important:** The repository currently contains an MIT [LICENSE](LICENSE) file created during project scaffolding **pending author confirmation**. Once confirmed (or replaced), the code license applies **exclusively to original CommerceIQ source code and documentation** — it does **NOT** grant any rights over the third-party Olist Brazilian E-Commerce dataset, which remains subject to its original Kaggle source terms.

---

## 21. Author

**Pallavi B R**
- GitHub: [https://github.com/pallavi-lab88](https://github.com/pallavi-lab88)
- Focus: Data Analysis · Business Intelligence · Product Analytics · Analytics Engineering (2027 Graduate)
