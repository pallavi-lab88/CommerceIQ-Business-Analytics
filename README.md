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

## 12. Actual Model Evaluation Results (Real Olist Dataset)

### A. Sales Forecasting (Weekly `W-MON` Item GMV · `2016-10-03` to `2018-08-20` · Train `63` / Val `14` / Test `14`)

| Model | Val MAE (R$) | Val RMSE (R$) | Val WAPE | Test MAE (R$) | Test RMSE (R$) | Test WAPE | Test R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`naive_baseline`** *(selected)* | **19,832.79** | 25,034.37 | 8.50% | 39,009.80 | 54,181.40 | 19.44% | -0.3711 |
| `hist_gradient_boosting` | 26,053.84 | 32,885.67 | 11.16% | **33,341.48** | **42,276.09** | **16.61%** | **0.1653** |
| `random_forest` | 32,097.23 | 38,357.20 | 13.75% | 34,953.20 | 43,637.93 | 17.42% | 0.1106 |
| `seasonal_naive_baseline` | 149,474.94 | 150,758.40 | 64.04% | 89,914.11 | 99,594.42 | 44.80% | -3.6327 |

*Selected strictly by lowest validation MAE (`naive_baseline`). Strong YoY marketplace growth caused the 52-week seasonal naive baseline to underperform severely; `hist_gradient_boosting` achieved the lowest held-out test error (`WAPE 16.61%`).*

### B. K-Means RFM Customer Segmentation (`94,990` Non-Canceled Unique Customers)

- **Optimal `k = 2`** (**silhouette score = `0.701`**, vs. `k=3: 0.358`, `k=4: 0.362`, `k=5: 0.344`, `k=6: 0.343`).
- **Cluster 0** (`92,102` customers, `96.96%`): Single-purchase buyers (median freq `1.0`, median GMV `R$ 87.00`, `94.44%` of GMV).
- **Cluster 1** (`2,888` customers, `3.04%`): Repeat buyers (median freq `2.0`, median GMV `R$ 181.94`, `5.56%` of GMV).
- **ARI vs. 6-segment rule-based RFM:** `0.012` — K-Means cleanly splits repeat vs. one-time behavior; rule-based RFM remains more granular for recency/spend campaigns.

### C. Leak-Free Delivery Delay Prediction (`order_approved_at` · `96,456` Eligible Orders · Train `67,519` / Val `14,468` / Test `14,469`)

| Model | Val F1 | Val ROC-AUC | Test Precision | Test Recall | Test F1 | Test ROC-AUC | Test PR-AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| `majority_class_baseline` | 0.0000 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.5000 | 0.0661 |
| **`logistic_regression`** *(selected)* | **0.1960** | **0.7692** | 0.0999 | **0.8568** | 0.1790 | 0.6779 | 0.1162 |
| `hist_gradient_boosting` | 0.1703 | 0.6883 | **0.1561** | 0.2717 | **0.1982** | **0.7023** | **0.1247** |

*Both classifiers beat the majority baseline on validation & test F1 (`6.61%` late rate on test). Full JSON artifacts saved locally in `reports/ml/` (git-ignored binaries).*

---

## 13. Dashboard Screenshots

> **Pending Real Captures:** No synthetic or fake mockups are included. After running `streamlit run app/streamlit_app.py` against real Olist data, save the 8 genuine captures following [screenshots/README.md](screenshots/README.md) and embed them here.

---

## 14. Actual Business Insights (Verified Real Olist Dataset · `2016-09-04` to `2018-10-17`)

- **Data Quality & Reconciliation (`Run 688039e3e33c`):** **`25 PASS · 4 WARN · 0 FAIL | RECONCILED`**. Compressed `1,000,163` geolocation rows → `19,010` ZIP-prefix medians; `0` hard orphan foreign keys. See [reports/DATA_QUALITY_REPORT.md](reports/DATA_QUALITY_REPORT.md).
- **Sales & Payments (Zero Fan-Out, Penny-Exact):** `99,441` orders (`96,478` delivered; `1,234` canceled/unavailable = `1.24%`). **Item GMV:** `R$ 13,591,643.70` · **Freight:** `R$ 2,251,909.54` (`14.21%` of gross) · **Gross Order Value:** `R$ 15,843,553.24` · **Customer Payments:** `R$ 16,008,872.12` (AOV: `R$ 137.75` Item GMV / `R$ 160.58` Gross). Top 3 states: **SP** (`41,746` orders, `R$ 5.20M`), **RJ** (`12,852`, `R$ 1.82M`), **MG** (`11,635`, `R$ 1.59M`).
- **Retention & RFM (`customer_unique_id`):** `96,096` unique customers; `2,997` repeat buyers (**`3.12%` repeat purchase rate**); average observable Month-1 cohort retention **`4.57%`**. `At Risk` + `Hibernating` represent `59.90%` of buyers (`59.01%` of Item GMV).
- **Delivery SLA vs. Reviews (`96,470` Eligible Delivered Orders):** On-time **`91.89%`** (`88,644`, avg review **`4.29`**, low 1–2★ `9.22%`) vs. late **`8.11%`** (`7,826`, avg review **`2.57`**, low 1–2★ **`54.07%`**). Avg/median duration: `12.56` / `10.22` days; avg delay (late only): `9.55` days. Highest state delay rate: **AL (`23.93%` late)**.
- **Products & Sellers:** `18` of `74` categories drive ~80% of Item GMV (`health_beauty` leads at `R$ 1,258,681.34`, `9.26%`); `home_comfort_2` carries the highest freight-to-GMV ratio (`53.97%`). Top 10 of `3,095` sellers account for `13.15%` of Item GMV.

Full structured 5-field report: [reports/executive_insights_report.md](reports/executive_insights_report.md). *(Reminder: GMV is NOT profit or net revenue.)*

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
| Code, SQL (`Q01`–`Q34`), ML, Streamlit (`8` pages), CI (`34/34` tests + Postgres 16) | **Complete & CI Green** ([Run #53167246296](https://github.com/pallavi-lab88/CommerceIQ-Business-Analytics/actions/runs/53167246296)) |
| Real Olist ETL, Validation, Reconciliation, Insights & ML Metrics | **Complete & Verified** (`DATA_QUALITY_REPORT.md`, `executive_insights_report.md`, `reports/ml/`) |
| Live Hosted Demo (Streamlit Community Cloud · Synthetic Demo Mode) | **Deployed** *(paste your exact `*.streamlit.app` URL into this row once ready)* |
| Real Dashboard Screenshots (`screenshots/`) | **Pending user captures** *(see [screenshots/README.md](screenshots/README.md))* |
| Power BI Desktop `.pbip` Assembly & Visual Reconciliation | **Pending manual desktop build** *(CSVs exported to `data/processed/csv/`)* |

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
