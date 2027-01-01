# CommerceIQ – System Architecture

## 1. Architectural Overview

CommerceIQ follows a layered, batch-oriented analytics architecture designed for **reproducibility, modularity, low memory overhead (Windows 11, Intel i5, 8 GB RAM), and zero paid dependencies**.

```mermaid
flowchart LR
    A["Raw Olist CSVs\n(data/raw/)"] --> B["Data Validation\n(src/validation/)"]
    B --> C["Python ETL & Cleaning\n(src/ingestion/, src/preprocessing/)"]
    C --> D["Processed Parquet\n(data/processed/)"]
    C --> E["PostgreSQL Database\n(raw & analytics schemas)"]
    B --> Q["Data Quality Audit\n(reports/ & audit table)"]
    E --> F["SQL & Python Analytics\n(sql/, src/analytics/)"]
    F --> G["ML Forecasting\n(src/forecasting/)"]
    F --> H["Automated Insights\n(src/insights/)"]
    G --> H
    F --> I["Streamlit + Plotly App\n(app/)"]
    G --> I
    H --> I
    E --> J["Power BI Desktop\n(Power Query + DAX)"]
```

---

## 2. Layer Responsibilities

| Layer | Directory | Responsibility |
|---|---|---|
| Configuration & Logging | `src/config.py`, `src/logging_config.py` | Load environment variables via `python-dotenv`, validate paths, construct DB URL safely without leaking secrets, configure console + rotating file logging. |
| Ingestion | `src/ingestion/` | Chunked CSV loading, explicit schema/dtype mapping, idempotent PostgreSQL bulk loading. |
| Validation | `src/validation/` | Schema verification, nulls, duplicates, key integrity, timestamp order checks, numeric range checks, quality audit report generation. |
| Preprocessing | `src/preprocessing/` | Date parsing, Portuguese-to-English category translation, geolocation ZIP-prefix aggregation, Parquet serialization. |
| Storage | `database/`, `sql/` | SQLAlchemy session/engine factory, optional Docker Compose PostgreSQL 16 Alpine, SQL DDL (`raw` & `analytics` schemas), indexes, analytical views. |
| Analytics | `src/analytics/`, `sql/` | Modular KPI & statistical computations across all 10 business domains (sales, behavior, retention, sellers, delivery, cancellations, products, satisfaction, data quality). |
| Forecasting | `src/forecasting/` | Time-series feature engineering, naive/seasonal-naive baselines, lightweight Scikit-learn models (`Ridge`, `HistGradientBoostingRegressor`), chronological cross-validation, model persistence (`joblib`). |
| Automated Insights | `src/insights/` | Deterministic, rule-based executive narrative generation from KPI outputs and forecast trends (no external paid APIs). |
| Presentation (Web) | `app/`, `dashboards/` | Interactive multipage Streamlit + Plotly application with caching and strict DB-backed or clearly labeled Demo Mode separation. |
| Presentation (BI) | `powerbi/` | Power BI Desktop star-schema model, Power Query (M) transformations, and documented DAX measure library. |
| Quality Assurance | `tests/`, `.github/workflows/` | Pytest unit/integration tests using small clearly labeled synthetic fixtures; GitHub Actions CI (`ruff` + `pytest`). |

---

## 3. Planned PostgreSQL Data Model

To prevent fan-out / double-counting bugs common in e-commerce datasets (e.g., orders with multiple items and multiple payment installments), the database separates landing tables (`raw`) from an analytics-ready star schema (`analytics`).

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_ORDERS : "purchase_date_key"
    DIM_CUSTOMERS ||--o{ FACT_ORDERS : "customer_id"
    DIM_GEOGRAPHY ||--o{ DIM_CUSTOMERS : "zip_prefix"
    DIM_GEOGRAPHY ||--o{ DIM_SELLERS : "zip_prefix"
    FACT_ORDERS ||--o{ FACT_ORDER_ITEMS : "order_id"
    DIM_PRODUCTS ||--o{ FACT_ORDER_ITEMS : "product_id"
    DIM_SELLERS ||--o{ FACT_ORDER_ITEMS : "seller_id"
    FACT_ORDERS ||--o{ FACT_PAYMENTS : "order_id"
    FACT_ORDERS ||--o{ FACT_REVIEWS : "order_id"
```

### Critical Modeling Decisions
1. **Customer Identity:** `dim_customers` retains both `customer_id` (per-order identifier) and `customer_unique_id` (person-level identifier). All retention, cohort, and RFM calculations MUST group by `customer_unique_id`.
2. **Grain Discipline:**
   - `fact_orders`: 1 row per `order_id` (enriched with pre-aggregated item value, freight total, payment total, item count, and latest review score to eliminate join fan-out).
   - `fact_order_items`: 1 row per `(order_id, order_item_id)` for product and seller analytics.
   - `fact_payments`: 1 row per `(order_id, payment_sequential)` for payment method & installment analytics.
   - `fact_reviews`: 1 row per `(review_id, order_id)` (deduplicated/flagged if duplicate `review_id` exists in raw CSV).
3. **Geolocation Compression:** Raw geolocation data contains duplicate coordinates per ZIP prefix. It is aggregated to one median `(lat, lng)` row per `geolocation_zip_code_prefix` during preprocessing to minimize storage and avoid many-to-many joins.
4. **Data Quality Audit Table:** Validation runs record table name, check name, status (`PASS`/`WARN`/`FAIL`), failing row count, and timestamp in `analytics.data_quality_audit`.

---

## 4. Hardware & Memory Optimization Strategy (Intel i5 / 8 GB RAM)

- **No heavy deep-learning or CmdStan stacks:** Scikit-learn (`HistGradientBoostingRegressor`, `Ridge`) replaces Prophet/PyTorch/TensorFlow so installs are fast binary wheels and training completes in seconds on CPU.
- **Chunked I/O:** Large CSV reads and PostgreSQL writes use configurable `CSV_CHUNK_SIZE` (default `50,000`) and `DB_INSERT_CHUNK_SIZE` (default `10,000`) from `.env`.
- **Parquet Intermediates:** Cleaned tables are stored as compressed Parquet files via `pyarrow`, drastically lowering disk and memory footprint compared to CSV.
- **Pre-aggregation in SQL:** Streamlit and Power BI consume summary views from PostgreSQL `analytics` rather than pulling raw line items into memory.
- **Bounded Docker Memory:** Optional `docker-compose.yml` caps PostgreSQL at `512m` RAM using the lightweight `postgres:16-alpine` image.
- **Streamlit Caching:** `@st.cache_data` caches read-only analytical frames with explicit TTLs to avoid repeated database queries on widget interactions.

---

## 5. Security, Secrets & Privacy

- All credentials live exclusively in a git-ignored `.env` file copied from `.env.example`.
- Zero hardcoded passwords, tokens, or API keys in source code or documentation.
- `src/config.py` masks passwords in string representations and logs (`mask_url()`).
- Raw Olist CSVs and local database files are excluded via `.gitignore`.
- No paid APIs, external telemetry, or cloud credentials are required to run the platform locally.

---

## 6. Error Handling & Logging Design

- Centralized logging (`src/logging_config.py`) writes structured timestamped logs to both console and `logs/commerceiq.log` (rotating file handler: 5 MB × 3 backups).
- Pipeline modules validate inputs early and raise descriptive exceptions rather than silently dropping bad data.
- Data quality checks distinguish fatal schema errors (halt ETL) from non-fatal record anomalies (quarantine/flag and log to quality audit).
- Optional Streamlit Demo Mode requires explicit opt-in (`DEMO_MODE=true`) and displays a visible banner so synthetic test data can never be mistaken for real Olist results.
