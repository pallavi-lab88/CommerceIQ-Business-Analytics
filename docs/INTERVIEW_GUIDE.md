# CommerceIQ – Technical Interview & Portfolio Walkthrough Guide

Prepared for **Pallavi B R** — targeting **Data Analyst**, **Business Intelligence Analyst**, **Product Analyst**, and **Analytics Engineer** roles (2027 graduates).

---

## 1. 60-Second Project Pitch

> "I built **CommerceIQ**, an end-to-end e-commerce BI platform on the real Olist Brazilian marketplace dataset (~100k orders). It goes from chunked CSV ingestion, automated data-quality auditing, and an idempotent PostgreSQL star schema (`13` tables, `9` views, `34` analytical SQL queries) to modular Python KPIs, leak-free Scikit-learn forecasting and delay-risk models, a deterministic rule-based executive insights engine, an 8-page Streamlit/Plotly app, and a Power BI implementation package with `15+` DAX measures — all running free and locally on an 8 GB RAM Windows laptop."

---

## 2. High-Impact Engineering Decisions to Highlight

| Topic | Question You May Get | Strong Answer Grounded in CommerceIQ |
|---|---|---|
| **Data Modeling / Grain** | *"How did you avoid double counting revenue?"* | "In Olist, one order can have multiple items, multiple split payments, and multiple reviews. Joining raw tables creates a Cartesian fan-out. I pre-aggregated items, payments, and reviews to `order_id` grain inside `fact_orders`, and verified reconciliation (`SUM(price) == SUM(items_total)` within `0.01`) after every ETL run." |
| **Customer Retention** | *"What trap exists in Olist customer retention?"* | "`customer_id` is regenerated on every order! Grouping by `customer_id` falsely reports 0% repeat buyers. I preserved both IDs in `dim_customers` and enforced person-level `customer_unique_id` across SQL views, Python KPIs, RFM, cohorts, and DAX." |
| **Cohort Analysis** | *"How did you handle recent cohorts?"* | "Recent cohorts haven't lived through month +3 or +6 yet. Plotting unobservable future months as `0%` makes retention look artificially worse. Both `compute_cohort_retention()` and Power BI's `[Cohort Retention %]` return `NaN`/`BLANK()` for unobservable periods." |
| **Logistics Denominators** | *"How did you compute late delivery rate?"* | "Only delivered orders with non-null actual and estimated timestamps enter the denominator. Undelivered orders (`shipped`, `processing`, `canceled`, `unavailable`) are never classified as late delivered — and I caught/fixed missing `is_delivered` guards across 3 SQL views during my Phase 7 audit." |
| **Financial Honesty** | *"Did you calculate profit?"* | "No — Olist has no COGS, commissions, refunds, marketing, or operating costs. I explicitly separated Item GMV, Freight Charges, Gross Order Value, and Customer Payments and documented that GMV ≠ profit." |
| **ML Anti-Leakage** | *"How did you prevent data leakage?"* | "Two ways: (1) For sales forecasting, lags and rolling means use strictly past observations (`history[:idx]`) on chronological 70/15/15 splits with `TimeSeriesSplit` CV — and baselines are eligible to win. (2) For delivery delay prediction, prediction time is explicitly `order_approved_at`; post-approval timestamps and reviews are banned by a runtime assertion and unit test." |
| **Power BI Architecture** | *"Why single-direction relationships + `TREATAS`?"* | "Bi-directional cross-filtering creates ambiguity and performance overhead. I kept all active relationships `1:*` single-direction, made `DimGeography → DimSeller` inactive (role-playing), and bridged seller review/SLA metrics safely via `TREATAS(VALUES(FactOrderItems[order_id]), FactOrders[order_id])`." |
| **Hardware Optimization** | *"How does this run on 8 GB RAM?"* | "Chunked CSV ingestion (`50k` rows), string ZIP prefixes, Parquet intermediates, geolocation median compression per ZIP prefix, PostgreSQL bind-parameter-safe batching, bounded K-Means silhouette sampling (`<= 5,000`), `n_jobs=1` Random Forest, and `@st.cache_data` in Streamlit." |
| **Idempotency & CI** | *"What happens if the ETL runs twice?"* | "PostgreSQL loads run `TRUNCATE ... CASCADE` + chunked inserts inside a single atomic transaction, then verify `SELECT COUNT(*)` per table. GitHub Actions CI spins up PostgreSQL 16, runs the ETL twice, and executes all `34` SQL queries with `ON_ERROR_STOP=1`." |

---

## 3. Role-Specific Emphasis

- **Data Analyst:** `Q01`–`Q34` SQL library, Pareto 80/20, cohort observability, denominator hygiene, non-causal executive insights.
- **BI Analyst:** Power BI star schema, `dax_measures.dax`, Power Query M parameters, SQL-to-Power-BI 17-metric reconciliation, Streamlit UX.
- **Product Analyst:** `customer_unique_id` retention, RFM segment trade-offs (rule-based vs. K-Means silhouette), delivery delay vs. review association, experiment ideas.
- **Analytics Engineer:** Schema contracts, idempotent transactional ETL, grain discipline, `etl_runs` + `data_quality_audit` tables, automated Pytest + PostgreSQL 16 CI.

---

## 4. Honest Questions to Be Ready For

- *"What would you improve next?"* — Add dbt for SQL lineage/testing, automate incremental CDC ingestion, add live anomaly alerting on delivery SLA spikes, deploy read-only demo to free Streamlit Community Cloud (synthetic or licensed subset), and run A/B-testable retention interventions rather than observational correlations.
- *"Why didn't you use Prophet or an LLM?"* — Prophet requires heavy CmdStan builds on Windows, and paid LLM APIs violate the zero-cost constraint and risk hallucinated numbers. Scikit-learn + deterministic templates are faster, reproducible, auditable, and free.
