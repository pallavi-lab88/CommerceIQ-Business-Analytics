# CommerceIQ – Executive Business Insights Report

- **Generated (UTC):** `2027-01-01T16:47:56.489841+00:00`
- **Data Source:** `OLIST_REAL` (backend: `parquet`)
- **Observed Order Window:** `2016-09-04` to `2018-10-17`
- **RFM Reference Date:** `2018-09-04`

> **Financial Disclaimer:** Item GMV (SUM of product prices), Freight Charges, Gross Order Value (Items + Freight), and Customer Payments are reported separately. GMV is NOT company profit or net revenue because the Olist dataset does not include COGS, commissions, refunds, marketing, or operating costs.

---

## 1. Headline Sales Snapshot

| Metric | Computed Value |
|---|---:|
| Total Orders | 99,441 |
| Delivered Orders | 96,478 |
| Canceled / Unavailable Orders | 1,234 |
| Item GMV (Excl. Freight) | 13,591,643.70 |
| Freight Charges | 2,251,909.54 (14.21% of gross) |
| Gross Order Value (Items + Freight) | 15,843,553.24 |
| Customer Payments | 16,008,872.12 |
| Payment − Gross Difference | 165,318.88 |
| Average Order Value (Item GMV) | 137.75 |
| Average Order Value (Gross Value) | 160.58 |

## 2. Customer Retention & RFM Highlights

- **Total Unique Customers (`customer_unique_id`):** 96,096
- **Returning Customers (2+ orders):** 2,997 (3.12%)
- **Avg Orders per Customer:** 1.0348
- **Avg Historical Item GMV / Customer:** 141.44 (median: 89.00)
- **Avg Observable Month-1 Cohort Retention:** `4.57%`

| RFM Segment | Customers | Share % | Avg Recency (d) | Avg Freq | Total Item GMV | GMV Share % |
|---|---:|---:|---:|---:|---:|---:|
| Champions | 960 | 1.01% | 94.2 | 2.19 | 313,710.96 | 2.32% |
| Loyal Customers | 45 | 0.05% | 192.7 | 3.38 | 16,616.02 | 0.12% |
| Potential Loyalists | 14,997 | 15.79% | 97.0 | 1.02 | 3,970,249.25 | 29.42% |
| New Customers | 22,093 | 23.26% | 94.8 | 1.00 | 1,230,889.55 | 9.12% |
| At Risk | 30,463 | 32.07% | 285.6 | 1.04 | 4,999,421.76 | 37.05% |
| Hibernating Customers | 26,432 | 27.83% | 407.6 | 1.02 | 2,963,513.20 | 21.96% |

## 3. Logistics SLA & Customer Satisfaction

- **Eligible Delivered Orders (SLA Denominator):** 96,470 *(undelivered excluded: 2,971)*
- **On-Time Delivery Rate:** 91.89% (88,644 orders)
- **Late Delivery Rate:** 8.11% (7,826 orders)
- **Avg / Median Delivery Duration:** 12.56 / 10.22 days
- **Avg Delay (Late Orders Only):** 9.55 days
- **Canceled + Unavailable Rate:** 1.24% (625 canceled, 609 unavailable)

| Delivery Outcome | Orders | Reviewed | Avg Review | Low Score (1–2) % | 5-Star % |
|---|---:|---:|---:|---:|---:|
| Delivered On Time | 88,644 | 88,163 | 4.29 | 9.22% | 62.44% |
| Delivered Late | 7,826 | 7,661 | 2.57 | 54.07% | 22.23% |
| In Transit / Pending | 1,737 | 1,649 | 1.82 | 75.92% | 9.58% |
| Canceled / Unavailable | 1,234 | 1,200 | 1.67 | 80.83% | 8.50% |

## 4. Structured Evidence-Based Insights

### 1. [HIGH] Monthly Item GMV (MoM Change)
- **Time Period:** 2018-10
- **Supporting Value:** 0.00 (-100.00% MoM)
- **Comparison / Evidence:** Item GMV decreased by 100.00% compared with the preceding consecutive month across 4 orders. (Check whether the final month is a partial calendar month before acting.)
- **Suggested Business Action:** Investigate category-level order volume and marketing calendar changes for the observed month; confirm full-month completeness before adjusting inventory targets.

### 2. [MEDIUM] Category Item GMV Share (Pareto Concentration)
- **Time Period:** 2016-09-04 to 2018-10-17
- **Supporting Value:** health_beauty: 1,258,681.34 (9.26% share)
- **Comparison / Evidence:** 18 of 74 categories account for ~80% of Item GMV. By comparison, 'home_comfort_2' shows the highest freight-to-GMV ratio at 53.97%.
- **Suggested Business Action:** Prioritize catalog depth and seller SLA tracking in Pareto Class A categories, and evaluate shipping bundles or regional fulfillment options for high freight-ratio categories.

### 3. [HIGH] Late Delivery Rate & Review Score Association
- **Time Period:** 2016-09-04 to 2018-10-17
- **Supporting Value:** 8.11% late (7,826 / 96,470 eligible delivered)
- **Comparison / Evidence:** Average review score is 4.29 for on-time delivered orders versus 2.57 for late delivered orders — delivery delays are associated with lower review scores (observational correlation; does not establish sole causation). Highest observed delay rate is state AL at 23.93% (397 eligible orders).
- **Suggested Business Action:** Audit carrier transit times and seller dispatch windows in high-delay states, and test more conservative estimated delivery dates where late arrivals frequently coincide with low ratings.

### 4. [HIGH] Repeat Purchase Rate (customer_unique_id)
- **Time Period:** 2016-09-04 to 2018-10-17
- **Supporting Value:** 3.12% (2,997 / 96,096 unique buyers)
- **Comparison / Evidence:** Average historical orders per unique buyer is 1.0348; the majority of observed buyers placed only a single order during the tracked window.
- **Suggested Business Action:** Test post-delivery follow-up campaigns and targeted second-order incentives for high-monetary first-time buyers ('Potential Loyalists' and 'New Customers' segments).

### 5. [MEDIUM] At-Risk & Hibernating RFM Segments
- **Time Period:** 2016-09-04 to 2018-10-17
- **Supporting Value:** 59.90% of customers (59.01% of historical Item GMV)
- **Comparison / Evidence:** These lower-recency segments average 1.03 orders per customer, indicating low repeat activity within the observed window.
- **Suggested Business Action:** Run controlled win-back experiments focused on higher-spend 'At Risk' buyers and measure incremental return rate before expanding discounts to hibernating cohorts.

### 6. [LOW] Order Cancellation & Unavailability Rate
- **Time Period:** 2016-09-04 to 2018-10-17
- **Supporting Value:** 1.24% (625 canceled, 609 unavailable)
- **Comparison / Evidence:** Computed across 99,441 total orders; undelivered orders are tracked separately from delivered SLA late-rate calculations.
- **Suggested Business Action:** Monitor stock-sync delays among sellers with elevated unavailability counts and review cancellation reasons prior to checkout fulfillment handoff.

### 7. [LOW] Top-10 Seller GMV Concentration
- **Time Period:** 2016-09-04 to 2018-10-17
- **Supporting Value:** 13.15% of Item GMV across 3,095 active sellers
- **Comparison / Evidence:** Largest observed seller (4869f7a5dfa277a7dca6462dcf3b52b2) processed 1,132 orders using anti-fan-out order-seller aggregation.
- **Suggested Business Action:** Adopt tiered seller scorecards tracking on-time delivery %, cancellation %, and average review score (separating multi-seller orders).
