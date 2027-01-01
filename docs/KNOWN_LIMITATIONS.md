# CommerceIQ – Known Limitations & Design Trade-Offs

This document transparently lists analytical, modeling, data, environment, and operational limitations of CommerceIQ so stakeholders and reviewers interpret outputs accurately.

---

## 1. Financial & Dataset Limitations

- **GMV Is Not Profit or Net Revenue:** The public Olist dataset does not contain cost of goods sold (COGS), marketplace commission rates, refunds/chargebacks, payment processing fees, marketing spend, or operating expenses. Item GMV (`SUM(price)`), Freight Charges, Gross Order Value, and Customer Payments are therefore always reported separately.
- **Historical & Regional Scope:** Olist reflects Brazilian marketplace orders across a fixed historical window (~2016–2018); results do not generalize automatically to modern post-2020 e-commerce seasonality or non-Brazilian markets.
- **Partial Edge Periods:** Earliest and latest observed calendar weeks/months can contain sparse or partial days. Forecasting trims incomplete edges when enabled, and monthly MoM charts should be inspected for completeness.
- **Anonymized Customer Identity:** Only hashed `customer_unique_id` values are provided (good for privacy — no PII). Acquisition cohorts therefore reflect *first observed purchases* in the dataset rather than verified lifetime first purchases.
- **Low Repeat Purchase Variance:** Because most marketplace buyers in Olist purchase once, K-Means RFM clustering may show low silhouette separation (`< 0.25`); rule-based RFM segments are retained alongside K-Means for interpretability.
- **Category Filter Semantics in Streamlit:** On multi-category orders, filtering by Product Category restricts `order_items` to selected categories while keeping matching `fact_orders` rows intact (avoiding join fan-out, though full order-level payment totals still appear on order-level KPI cards).

---

## 2. Machine Learning & Causal Limitations

- **Sales Forecasting:** Univariate-lag + calendar ML models exclude unobserved drivers such as promotions, holidays beyond calendar encoding, ad spend, competitor pricing, and stockouts. Recursive multi-step forecasts compound early errors, and empirical residual intervals assume near-constant variance.
- **Delivery Delay Prediction:** Pre-dispatch prediction at `order_approved_at` cannot observe carrier strikes, weather, regional traffic, or warehouse backlogs. Imbalanced classes make raw accuracy misleading; rely on precision, recall, F1, PR-AUC, ROC-AUC, and honest baseline comparison.
- **Observational Correlation Only:** Insights linking late deliveries to lower review scores describe observational associations — they do **not** prove sole causation.

---

## 3. Infrastructure & Current Environment Limitations

- **Local Python Not Pre-Installed in Sandbox:** Running `pytest`, `ruff`, ETL, ML training, and Streamlit requires installing Python 3.11 locally (or running via GitHub Actions CI).
- **Real Olist Dataset Not Bundled:** The real dataset is intentionally git-ignored and must be downloaded manually from Kaggle into `data/raw/`.
- **Power BI Desktop Build Step:** Power BI Desktop is installed via Microsoft Store, and `.pbip` assembly/visual reconciliation must be performed interactively on Windows using `powerbi/POWER_BI_SETUP.md`.
- **OneDrive I/O Overhead:** Because this project resides under `OneDrive\Desktop`, pause OneDrive sync for `data/`, `.venv/`, and local DB files to avoid slow reads/writes or file locks.
- **Parent Git Repo Notice:** `C:\Users\npall\.git` exists above this workspace. Always initialize a standalone repository (`git init -b main`) inside `CommerceIQ-Business-Analytics` before committing locally.
- **Hardware Target (Intel i5 / 8 GB RAM):** ETL uses chunked I/O, Parquet compression, ZIP-prefix geolocation aggregation, bounded K-Means silhouette sampling (`<= 5,000`), and `n_jobs=1` Random Forest to stay comfortable in memory — trading peak multi-core training speed for reliability on 8 GB laptops.
