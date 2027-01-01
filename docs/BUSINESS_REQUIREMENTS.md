# CommerceIQ – Business Requirements Document (BRD)

**Project:** CommerceIQ – AI-Powered E-Commerce Business Intelligence
**Author:** Pallavi B R ([github.com/pallavi-lab88](https://github.com/pallavi-lab88))
**Target Audience:** E-Commerce Leadership, Category Managers, Operations/Logistics Leads, Marketplace Seller Success, Analytics Hiring Teams

---

## 1. Business Context & Problem Statement

E-commerce marketplaces generate fragmented transactional data across orders, line items, multi-method payments, product catalogs, sellers, geolocation coordinates, and customer reviews. Without unified data engineering and BI governance, decision-makers encounter:
- **Double-counted revenue** caused by joining multi-item orders directly to split payments or multiple reviews.
- **Misleading retention KPIs** caused by grouping per-order `customer_id` instead of person-level `customer_unique_id`.
- **Distorted delivery SLA metrics** when undelivered or canceled orders are mixed into late-delivery denominators.
- **Confused financial terminology** when gross item sales (GMV) are treated as net revenue or profit despite missing cost structures.
- **Reactive planning** without reproducible, leak-free sales forecasting or prioritized executive recommendations.

---

## 2. Project Objectives

1. Build an automated, reproducible, idempotent ETL pipeline transforming the real Olist Brazilian E-Commerce dataset into a grain-safe PostgreSQL star schema (with lightweight SQLite/CSV fallback).
2. Answer **10 core e-commerce business problems** using both PostgreSQL (`34` documented queries + `9` views) and modular Python analytics.
3. Deliver explainable, leak-free machine learning modules (sales forecasting, K-Means RFM segmentation, pre-dispatch delivery delay risk) benchmarked honestly against simple baselines.
4. Provide two stakeholder-ready BI surfaces: an **8-page Streamlit + Plotly app** and a **Git-friendly Power BI implementation package** (`dax_measures.dax`, Power Query M scripts, theme, model & layout specs).
5. Enforce strong software & analytics engineering hygiene: automated tests, CI/CD, zero hardcoded secrets, zero paid dependencies, and honest reporting of limitations.

---

## 3. Core Business Requirements (FR-01 to FR-10)

| ID | Business Domain | Stakeholder Question | Acceptance Criterion |
|---|---|---|---|
| FR-01 | Sales Performance | What are Item GMV, freight, gross order value, payments, AOV, MoM & YoY trends? | Distinct financial totals; YoY computed only when exact prior year exists |
| FR-02 | Customer Behavior | Who buys, how frequently, via which payment methods, and where? | Grouped strictly by `customer_unique_id` |
| FR-03 | Customer Retention | How many buyers return, and how do cohorts retain over time? | Monthly cohort matrix keeps future unobservable months `NULL`/`NaN` |
| FR-04 | Seller Performance | Which sellers drive GMV, deliver reliably, and earn strong reviews? | Anti-fan-out `(seller_id, order_id)` rollup; multi-seller orders flagged |
| FR-05 | Delivery Performance | Are orders arriving on time vs. estimated dates by state & seller? | SLA denominator uses eligible delivered orders only |
| FR-06 | Order Cancellations | What share of orders are canceled or unavailable, and in which segments? | Separate `canceled` and `unavailable` tracking |
| FR-07 | Sales Forecasting | What is near-term Item GMV with quantified uncertainty? | Chronological splits, baseline comparison, 80%/95% intervals |
| FR-08 | Product Performance | Which categories/SKUs drive 80% of GMV (Pareto) or carry high freight burden? | ABC Pareto classification, ASP, freight-to-GMV ratio |
| FR-09 | Customer Satisfaction | How do review scores relate to delivery outcomes? | Non-causal observational comparisons (`on-time` vs. `late` vs. `canceled`) |
| FR-10 | Data Quality | Can stakeholders trust the numbers? | Automated PK/FK/numeric/timeline audits + reconciliation report |

---

## 4. Non-Functional Requirements

- **Zero Paid Services:** 100% free and open-source stack (no paid LLM APIs or cloud hosting required).
- **Hardware Efficiency:** Runs smoothly on a Windows 11 laptop with Intel i5 CPU and 8 GB RAM.
- **Security & Privacy:** Environment-variable credentials only (`DB_*`), password masking in logs, `.env`/raw-data excluded from Git, anonymized customer identifiers only.
- **Reproducibility & Idempotency:** Rerunning ETL produces identical warehouse counts with zero duplicates.
- **Transparency:** Never fabricate metrics, accuracy scores, or screenshots; clearly separate `SYNTHETIC_DEMO` mode from `OLIST_REAL` data.

---

## 5. Out of Scope

- Profit, margin, EBITDA, or customer lifetime *profit* calculations (Olist lacks COGS, commissions, refunds, and operating costs).
- Real-time streaming ingestion (Kafka/Spark) — batch analytical architecture matches historical order analytics cleanly.
- Redistribution of the raw third-party Olist dataset inside the Git repository.
