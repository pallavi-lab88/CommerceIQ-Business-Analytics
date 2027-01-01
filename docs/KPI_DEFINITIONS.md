# CommerceIQ – KPI Definitions, Formulas, Assumptions & SQL Index

> **Financial Terminology Disclaimer:**
> The Olist public dataset does **not** contain cost of goods sold (COGS), seller commissions, refunds/chargebacks, marketing spend, or operating expenses. Therefore:
> - **Item GMV** = `SUM(order_items.price)` (product sales before freight)
> - **Freight Charges** = `SUM(order_items.freight_value)` (shipping fees billed to customers)
> - **Gross Order Value** = `Item GMV + Freight Charges`
> - **Customer Payments** = `SUM(order_payments.payment_value)` (actual checkout payments across installments/vouchers)
>
> **GMV is NOT company profit or net revenue.**

---

## 1. KPI Definitions & Denominator Rules

### Module 1: Sales Analytics
| KPI | Formula | Grain | Notes / Exclusions |
|---|---|---|---|
| Item GMV | `SUM(fact_orders.items_total)` | `order_id` | Pre-aggregated from `order_items.price`; excludes freight |
| Freight Charges | `SUM(fact_orders.freight_total)` | `order_id` | Shipping fees only |
| Gross Order Value | `Item GMV + Freight Charges` | `order_id` | Equals `SUM(order_items.price + freight_value)` |
| Customer Payments | `SUM(fact_orders.payment_total)` | `order_id` | Pre-aggregated from `order_payments.payment_value` |
| Payment − Gross Diff | `Customer Payments − Gross Order Value` | `order_id` | Reflects rounding, vouchers, canceled orders, or zero-item orders |
| AOV (Item GMV) | `Item GMV / COUNT(orders with items_total > 0)` | `order_id` | Falls back to total orders if none > 0 |
| MoM GMV Growth % | `((GMV_t − GMV_{t-1}) / GMV_{t-1}) * 100` | `year_month` | `NULL` / `NaN` when prior consecutive month is missing |
| YoY GMV Growth % | `((GMV_t − GMV_{t-12}) / GMV_{t-12}) * 100` | `year_month` | `NULL` / `NaN` unless exact `year-1, month` exists |

### Module 2: Customer Analytics
| KPI | Formula | Grain | Notes |
|---|---|---|---|
| Unique Customers | `COUNT(DISTINCT customer_unique_id)` | Person | Never use per-order `customer_id` |
| Returning Customers | Customers with `COUNT(order_id) >= 2` | `customer_unique_id` | Person-level repeat buyers |
| Repeat Purchase Rate % | `100 * Returning Customers / Unique Customers` | Platform / State | Always grouped by `customer_unique_id` |
| Lifetime Historical Spend | `SUM(items_total)` (and `payment_total`) | `customer_unique_id` | Observed window only (not forward LTV forecast) |
| Newly Acquired Customers | Buyers where `purchase_year_month == cohort_year_month` | Month | First *observed* purchase in dataset |

### Module 3: RFM Scoring & Segment Definitions
Operates strictly on `customer_unique_id` (excluding canceled/unavailable orders by default).
- **Snapshot Date (`as_of_date`):** `MAX(order_purchase_timestamp) + 1 day` (configurable).
- **Recency (`R`, 1–5; 5 = most recent):** Percentile-rank quintiles of `recency_days` (lower days = higher score).
- **Frequency (`F`, 1–5; 5 = most frequent):** Deterministic business thresholds (avoids quantile collapse on tied 1-order buyers):
  - `1` order → `F = 1`
  - `2` orders → `F = 2`
  - `3` orders → `F = 3`
  - `4` orders → `F = 4`
  - `5+` orders → `F = 5`
- **Monetary (`M`, 1–5; 5 = highest spend):** Percentile-rank quintiles of historical Item GMV.

| Segment | Priority Rule | Business Action |
|---|---|---|
| **Champions** | `R >= 4 AND F >= 2 AND M >= 4` | Loyalty perks, early access, referral advocacy |
| **Loyal Customers** | `F >= 3 AND R >= 3` | Cross-sell higher-margin categories, VIP service |
| **Potential Loyalists** | `R >= 4 AND (F = 2 OR (F = 1 AND M >= 4))` | Second-purchase incentive within 30 days |
| **New Customers** | `R >= 4 AND F = 1 AND M <= 3` | Onboarding email flow, delivery follow-up |
| **At Risk** | `R = 2 OR (R = 3 AND (F >= 2 OR M >= 3))` | Targeted win-back offers |
| **Hibernating Customers** | All remaining (primarily `R = 1`) | Low-cost seasonal reactivation or suppress spend |

### Module 4: Cohort Retention
- **Cohort Month:** First observed `purchase_year_month` per `customer_unique_id`.
- **Month Offset:** Months elapsed between `purchase_year_month` and `cohort_year_month`.
- **Retention %:** `100 * active_unique_customers_at_offset / cohort_size`.
- **Observability Rule:** If `cohort_month + offset > MAX(purchase_year_month)`, retention is **`NULL` / `NaN`** — **never `0%`**.

### Module 5: Seller Analytics
- Rolls `order_items` up to `(seller_id, order_id)` before joining `fact_orders` so multi-seller orders never double-count reviews or order-level totals.
- Separately reports `exclusive_orders` vs. `multi_seller_orders`.
- Review ranking enforces a minimum review count threshold (`default = 10` reviewed orders) to prevent 1-review outliers from dominating rankings.

### Module 6: Logistics & Satisfaction Analytics
- **Eligible Delivered Orders (SLA Denominator):** `order_status = 'delivered'` AND `order_delivered_customer_date IS NOT NULL` AND `order_estimated_delivery_date IS NOT NULL`.
- Undelivered orders (`shipped`, `processing`, `invoiced`, `canceled`, `unavailable`, etc.) are **excluded** from delivery SLA denominators and **never** classified as late delivered orders.
- Reports both `avg_delay_days_all_delivered` and `avg_delay_days_late_only`.
- Cancellation rate tracks `canceled` and `unavailable` separately as well as combined loss rate.

### Module 7: Product & Pareto (80/20) Analytics
- **Average Selling Price (ASP):** `item_gmv / items_sold`.
- **Freight-to-GMV %:** `100 * freight_charges / item_gmv`.
- **Pareto Classes (ABC):** Sorted descending by `item_gmv`:
  - `A (Top 80%)`: prior cumulative share `< 80%`
  - `B (80–95%)`: prior cumulative share `>= 80%` and `< 95%`
  - `C (Bottom 5%)`: prior cumulative share `>= 95%`

---

## 2. SQL Query Library Index ([03_business_queries_postgres.sql](../sql/03_business_queries_postgres.sql))

| Query Range | Module | Key SQL Features Demonstrated |
|---|---|---|
| `Q01`–`Q07` | Sales Analytics | `FILTER`, `CTE`, `LAG`, `LEAD`, `SUM OVER`, `LEFT JOIN`, `INNER JOIN`, `DATE_TRUNC`, `EXTRACT`, `RANK`, `DENSE_RANK`, `CASE WHEN`, `vw_payment_summary` |
| `Q08`–`Q13` | Customer Analytics | `customer_unique_id`, `CTE`, `ROW_NUMBER`, `CASE WHEN`, `LEFT JOIN`, `SUM(CASE WHEN ...)`, scalar subquery, `vw_customer_retention` |
| `Q14`–`Q15` | RFM Analysis | Multi-CTE, `NTILE(5)`, `CASE WHEN`, `CROSS JOIN` snapshot subquery, `SUM OVER` |
| `Q16`–`Q17` | Cohort Analysis | `vw_cohort_retention`, `GENERATE_SERIES`, `TO_DATE`, `EXTRACT`, `LEFT JOIN`, `NULL` for unobservable future months |
| `Q18`–`Q22` | Seller Analytics | Anti-fan-out `(seller_id, order_id)` CTE, `INNER JOIN`, `RANK`, `DENSE_RANK`, `ROW_NUMBER() PARTITION BY`, `LAG`, `LEAD`, subquery on `vw_seller_performance` |
| `Q23`–`Q28` | Logistics & Satisfaction | `FILTER` eligible denominators, `vw_delivery_performance`, `vw_order_cancellations`, `vw_customer_satisfaction`, `LAG`, `CASE WHEN` delay buckets |
| `Q29`–`Q32` | Products & Pareto | `vw_product_performance`, `SUM OVER` running total, `CASE WHEN` ABC classes, `ROW_NUMBER`, `UNION ALL`, subquery |
| `Q33`–`Q34` | Reconciliation & Audit | Scalar subqueries, `EXISTS`, `INNER JOIN`, `etl_runs`, `data_quality_audit` |
