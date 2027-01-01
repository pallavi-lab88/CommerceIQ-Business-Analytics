-- =============================================================================
-- CommerceIQ – PostgreSQL Business Analytics Query Library (Q01–Q34)
--
-- FINANCIAL TERMINOLOGY NOTE:
--   - Item GMV       = SUM(price)            (excludes freight)
--   - Freight        = SUM(freight_value)    (shipping charges)
--   - Gross Value    = items_total + freight_total
--   - Payments       = SUM(payment_value)    (actual checkout payments)
--   * GMV is NOT company profit or net revenue. Olist lacks COGS & OpEx.
--
-- RETENTION & RFM RULE:
--   Always use `customer_unique_id` (person-level), NEVER `customer_id`.
--
-- LOGISTICS DENOMINATOR RULE:
--   On-time / late rates evaluate ONLY delivered orders with non-null actual
--   and estimated delivery timestamps. Undelivered orders are excluded.
-- =============================================================================

-- =============================================================================
-- MODULE 1: SALES ANALYTICS (Q01–Q07)
-- =============================================================================

-- Q01: Executive Sales KPIs (strict 1-row-per-order_id grain from fact_orders)
-- Demonstrates: Conditional aggregation (FILTER), ROUND, NULLIF
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
    COUNT(*) FILTER (WHERE is_canceled) AS canceled_or_unavailable_orders,
    ROUND(SUM(items_total), 2) AS item_gmv,
    ROUND(SUM(freight_total), 2) AS freight_charges,
    ROUND(SUM(gross_order_value), 2) AS gross_order_value,
    ROUND(SUM(payment_total), 2) AS customer_payments,
    ROUND(SUM(payment_total) - SUM(gross_order_value), 2) AS payment_minus_gross_diff,
    ROUND(SUM(items_total) / NULLIF(COUNT(*) FILTER (WHERE items_total > 0), 0), 2) AS aov_item_gmv,
    ROUND(SUM(gross_order_value) / NULLIF(COUNT(*) FILTER (WHERE items_total > 0), 0), 2) AS aov_gross_order_value
FROM analytics.fact_orders;

-- Q02: Monthly Sales Trends with Running Total, MoM Growth, and Next-Month Lead
-- Demonstrates: CTE, Window Functions (LAG, LEAD, SUM OVER), DATE_TRUNC
WITH monthly_sales AS (
    SELECT
        DATE_TRUNC('month', order_purchase_timestamp)::DATE AS month_start,
        COUNT(*) AS total_orders,
        ROUND(SUM(items_total), 2) AS item_gmv,
        ROUND(SUM(freight_total), 2) AS freight_charges,
        ROUND(SUM(payment_total), 2) AS customer_payments
    FROM analytics.fact_orders
    GROUP BY 1
)
SELECT
    TO_CHAR(month_start, 'YYYY-MM') AS year_month,
    total_orders,
    item_gmv,
    freight_charges,
    customer_payments,
    SUM(item_gmv) OVER (ORDER BY month_start) AS cumulative_item_gmv,
    LAG(item_gmv) OVER (ORDER BY month_start) AS prev_month_item_gmv,
    LEAD(item_gmv) OVER (ORDER BY month_start) AS next_month_item_gmv,
    ROUND(
        100.0 * (item_gmv - LAG(item_gmv) OVER (ORDER BY month_start))
        / NULLIF(LAG(item_gmv) OVER (ORDER BY month_start), 0),
        2
    ) AS mom_gmv_growth_pct
FROM monthly_sales
ORDER BY month_start;

-- Q03: Exact Year-over-Year Monthly GMV Growth (NULL when prior year unavailable)
-- Demonstrates: CTE, LEFT JOIN on date offset, DATE_TRUNC, CASE WHEN
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', order_purchase_timestamp)::DATE AS month_start,
        SUM(items_total) AS item_gmv,
        COUNT(*) AS total_orders
    FROM analytics.fact_orders
    GROUP BY 1
)
SELECT
    TO_CHAR(curr.month_start, 'YYYY-MM') AS year_month,
    ROUND(curr.item_gmv, 2) AS curr_item_gmv,
    ROUND(prev.item_gmv, 2) AS prior_year_item_gmv,
    CASE
        WHEN prev.item_gmv IS NULL OR prev.item_gmv = 0 THEN NULL
        ELSE ROUND(100.0 * (curr.item_gmv - prev.item_gmv) / prev.item_gmv, 2)
    END AS yoy_gmv_growth_pct,
    curr.total_orders AS curr_orders,
    prev.total_orders AS prior_year_orders
FROM monthly curr
LEFT JOIN monthly prev
    ON prev.month_start = (curr.month_start - INTERVAL '1 year')::DATE
ORDER BY curr.month_start;

-- Q04: Quarterly Sales Performance & Revenue Share
-- Demonstrates: Date functions (EXTRACT), Window Function (SUM OVER)
SELECT
    EXTRACT(YEAR FROM order_purchase_timestamp)::INT AS sales_year,
    EXTRACT(QUARTER FROM order_purchase_timestamp)::INT AS sales_quarter,
    COUNT(*) AS total_orders,
    ROUND(SUM(items_total), 2) AS item_gmv,
    ROUND(
        100.0 * SUM(items_total) / NULLIF(SUM(SUM(items_total)) OVER (), 0),
        2
    ) AS share_of_total_gmv_pct
FROM analytics.fact_orders
GROUP BY 1, 2
ORDER BY 1, 2;

-- Q05: Top 10 Product Categories by Item GMV
-- Demonstrates: INNER JOIN, DENSE_RANK, SUM OVER
SELECT
    p.category_name_en,
    COUNT(DISTINCT oi.order_id) AS orders_count,
    COUNT(*) AS items_sold,
    ROUND(SUM(oi.price), 2) AS item_gmv,
    ROUND(SUM(oi.freight_value), 2) AS freight_charges,
    ROUND(100.0 * SUM(oi.price) / NULLIF(SUM(SUM(oi.price)) OVER (), 0), 2) AS gmv_share_pct,
    DENSE_RANK() OVER (ORDER BY SUM(oi.price) DESC) AS gmv_rank
FROM analytics.order_items oi
INNER JOIN analytics.dim_products p
    ON oi.product_id = p.product_id
GROUP BY p.category_name_en
ORDER BY item_gmv DESC
LIMIT 10;

-- Q06: Regional Sales Performance by Customer State
-- Demonstrates: Window Functions (RANK, SUM OVER)
SELECT
    customer_state,
    COUNT(*) AS total_orders,
    COUNT(DISTINCT customer_unique_id) AS unique_customers,
    ROUND(SUM(items_total), 2) AS item_gmv,
    ROUND(SUM(freight_total), 2) AS freight_charges,
    ROUND(SUM(payment_total), 2) AS customer_payments,
    ROUND(AVG(items_total), 2) AS aov_item_gmv,
    ROUND(100.0 * SUM(items_total) / NULLIF(SUM(SUM(items_total)) OVER (), 0), 2) AS gmv_share_pct,
    RANK() OVER (ORDER BY SUM(items_total) DESC) AS state_gmv_rank
FROM analytics.fact_orders
GROUP BY customer_state
ORDER BY item_gmv DESC;

-- Q07: Payment Method Distribution & Share
-- Demonstrates: SQL View (vw_payment_summary), Window Function (SUM OVER)
SELECT
    payment_type,
    payment_records,
    unique_orders,
    total_payment_value,
    avg_payment_value,
    avg_installments,
    ROUND(
        100.0 * total_payment_value / NULLIF(SUM(total_payment_value) OVER (), 0),
        2
    ) AS payment_share_pct
FROM analytics.vw_payment_summary
ORDER BY total_payment_value DESC;

-- =============================================================================
-- MODULE 2: CUSTOMER ANALYTICS (Q08–Q13)
-- =============================================================================

-- Q08: Total Unique Customers, Returning Customers & Repeat Purchase Rate
-- Demonstrates: CTE, Conditional Aggregation, customer_unique_id discipline
WITH customer_orders AS (
    SELECT
        customer_unique_id,
        COUNT(*) AS order_count,
        SUM(items_total) AS lifetime_item_gmv
    FROM analytics.fact_orders
    GROUP BY customer_unique_id
)
SELECT
    COUNT(*) AS total_unique_customers,
    COUNT(*) FILTER (WHERE order_count = 1) AS single_order_customers,
    COUNT(*) FILTER (WHERE order_count >= 2) AS returning_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE order_count >= 2) / NULLIF(COUNT(*), 0), 2) AS repeat_purchase_rate_pct,
    ROUND(AVG(order_count)::NUMERIC, 4) AS avg_orders_per_customer,
    ROUND(AVG(lifetime_item_gmv), 2) AS avg_lifetime_item_gmv
FROM customer_orders;

-- Q09: Top 20 Customers by Historical Lifetime Spending
-- Demonstrates: SQL View (vw_customer_retention), ROW_NUMBER
SELECT
    ROW_NUMBER() OVER (ORDER BY lifetime_gross_value DESC) AS buyer_rank,
    customer_unique_id,
    cohort_year_month,
    total_orders,
    is_repeat_customer,
    lifetime_gross_value,
    lifetime_payments,
    avg_order_value,
    latest_state
FROM analytics.vw_customer_retention
ORDER BY lifetime_gross_value DESC
LIMIT 20;

-- Q10: Purchase Frequency Distribution
-- Demonstrates: CTE, CASE WHEN bucketing, SUM OVER
WITH freq AS (
    SELECT
        customer_unique_id,
        COUNT(*) AS orders_count
    FROM analytics.fact_orders
    GROUP BY customer_unique_id
),
bucketed AS (
    SELECT
        CASE
            WHEN orders_count = 1 THEN '1 order'
            WHEN orders_count = 2 THEN '2 orders'
            WHEN orders_count = 3 THEN '3 orders'
            ELSE '4+ orders'
        END AS frequency_bucket,
        CASE WHEN orders_count >= 4 THEN 4 ELSE orders_count END AS sort_key
    FROM freq
)
SELECT
    frequency_bucket,
    COUNT(*) AS customers_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS customer_share_pct
FROM bucketed
GROUP BY frequency_bucket, sort_key
ORDER BY sort_key;

-- Q11: Customer Geographical Distribution & State Repeat Rate
-- Demonstrates: LEFT JOIN, Conditional Aggregation (FILTER)
SELECT
    c.customer_state,
    COUNT(DISTINCT c.customer_unique_id) AS unique_customers,
    COUNT(f.order_id) AS total_orders,
    COUNT(DISTINCT c.customer_unique_id) FILTER (WHERE f.is_repeat_customer_order) AS repeat_customers,
    ROUND(
        100.0 * COUNT(DISTINCT c.customer_unique_id) FILTER (WHERE f.is_repeat_customer_order)
        / NULLIF(COUNT(DISTINCT c.customer_unique_id), 0),
        2
    ) AS repeat_rate_pct
FROM analytics.dim_customers c
LEFT JOIN analytics.fact_orders f
    ON c.customer_id = f.customer_id
GROUP BY c.customer_state
ORDER BY unique_customers DESC;

-- Q12: Monthly Customer Acquisition (First Observed Purchase) vs. Returning Active
-- Demonstrates: CTE, SUM(CASE WHEN ...) conditional aggregation
WITH cust_month AS (
    SELECT DISTINCT
        purchase_year_month,
        customer_unique_id,
        cohort_year_month
    FROM analytics.fact_orders
)
SELECT
    purchase_year_month AS year_month,
    COUNT(*) AS active_unique_customers,
    SUM(CASE WHEN purchase_year_month = cohort_year_month THEN 1 ELSE 0 END) AS newly_acquired_customers,
    SUM(CASE WHEN purchase_year_month > cohort_year_month THEN 1 ELSE 0 END) AS returning_customers,
    ROUND(
        100.0 * SUM(CASE WHEN purchase_year_month > cohort_year_month THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        2
    ) AS returning_share_pct
FROM cust_month
GROUP BY purchase_year_month
ORDER BY purchase_year_month;

-- Q13: High-Value Customers Exceeding Average Historical Spend
-- Demonstrates: Scalar Subquery
WITH buyer_spend AS (
    SELECT
        customer_unique_id,
        COUNT(*) AS total_orders,
        ROUND(SUM(items_total), 2) AS lifetime_item_gmv
    FROM analytics.fact_orders
    GROUP BY customer_unique_id
)
SELECT
    customer_unique_id,
    total_orders,
    lifetime_item_gmv
FROM buyer_spend
WHERE lifetime_item_gmv > (SELECT AVG(lifetime_item_gmv) FROM buyer_spend)
ORDER BY lifetime_item_gmv DESC
LIMIT 50;

-- =============================================================================
-- MODULE 3: RFM ANALYSIS (Q14–Q15)
-- =============================================================================

-- Q14: Customer-Level RFM Scoring (strictly customer_unique_id grain)
-- Demonstrates: CTE, Subquery (snapshot date), NTILE, CASE WHEN thresholds
WITH snapshot AS (
    SELECT MAX(order_purchase_timestamp) + INTERVAL '1 day' AS as_of_date
    FROM analytics.fact_orders
    WHERE NOT is_canceled
),
rfm_base AS (
    SELECT
        f.customer_unique_id,
        EXTRACT(DAY FROM (s.as_of_date - MAX(f.order_purchase_timestamp)))::INT AS recency_days,
        COUNT(DISTINCT f.order_id) AS frequency,
        ROUND(SUM(f.items_total), 2) AS monetary_item_gmv
    FROM analytics.fact_orders f
    CROSS JOIN snapshot s
    WHERE NOT f.is_canceled
    GROUP BY f.customer_unique_id, s.as_of_date
),
rfm_scores AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
        CASE WHEN frequency >= 5 THEN 5 ELSE frequency END AS f_score,
        NTILE(5) OVER (ORDER BY monetary_item_gmv ASC) AS m_score
    FROM rfm_base
)
SELECT
    customer_unique_id,
    recency_days,
    frequency,
    monetary_item_gmv,
    r_score,
    f_score,
    m_score,
    (r_score::TEXT || f_score::TEXT || m_score::TEXT) AS rfm_code,
    CASE
        WHEN r_score >= 4 AND f_score >= 2 AND m_score >= 4 THEN 'Champions'
        WHEN f_score >= 3 AND r_score >= 3 THEN 'Loyal Customers'
        WHEN r_score >= 4 AND (f_score = 2 OR (f_score = 1 AND m_score >= 4)) THEN 'Potential Loyalists'
        WHEN r_score >= 4 AND f_score = 1 THEN 'New Customers'
        WHEN r_score = 2 OR (r_score = 3 AND (f_score >= 2 OR m_score >= 3)) THEN 'At Risk'
        ELSE 'Hibernating Customers'
    END AS segment
FROM rfm_scores
ORDER BY monetary_item_gmv DESC
LIMIT 100;

-- Q15: RFM Segment Distribution & GMV Contribution
-- Demonstrates: Multi-CTE, NTILE, CASE WHEN, SUM OVER
WITH snapshot AS (
    SELECT MAX(order_purchase_timestamp) + INTERVAL '1 day' AS as_of_date
    FROM analytics.fact_orders
    WHERE NOT is_canceled
),
rfm_base AS (
    SELECT
        f.customer_unique_id,
        EXTRACT(DAY FROM (s.as_of_date - MAX(f.order_purchase_timestamp)))::INT AS recency_days,
        COUNT(DISTINCT f.order_id) AS frequency,
        SUM(f.items_total) AS monetary_item_gmv
    FROM analytics.fact_orders f
    CROSS JOIN snapshot s
    WHERE NOT f.is_canceled
    GROUP BY f.customer_unique_id, s.as_of_date
),
scored AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
        CASE WHEN frequency >= 5 THEN 5 ELSE frequency END AS f_score,
        NTILE(5) OVER (ORDER BY monetary_item_gmv ASC) AS m_score
    FROM rfm_base
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 4 AND f_score >= 2 AND m_score >= 4 THEN 'Champions'
            WHEN f_score >= 3 AND r_score >= 3 THEN 'Loyal Customers'
            WHEN r_score >= 4 AND (f_score = 2 OR (f_score = 1 AND m_score >= 4)) THEN 'Potential Loyalists'
            WHEN r_score >= 4 AND f_score = 1 THEN 'New Customers'
            WHEN r_score = 2 OR (r_score = 3 AND (f_score >= 2 OR m_score >= 3)) THEN 'At Risk'
            ELSE 'Hibernating Customers'
        END AS segment
    FROM scored
)
SELECT
    segment,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS customer_share_pct,
    ROUND(AVG(recency_days)::NUMERIC, 1) AS avg_recency_days,
    ROUND(AVG(frequency)::NUMERIC, 2) AS avg_frequency,
    ROUND(AVG(monetary_item_gmv), 2) AS avg_monetary_item_gmv,
    ROUND(SUM(monetary_item_gmv), 2) AS total_segment_gmv,
    ROUND(100.0 * SUM(monetary_item_gmv) / NULLIF(SUM(SUM(monetary_item_gmv)) OVER (), 0), 2) AS gmv_share_pct
FROM segmented
GROUP BY segment
ORDER BY total_segment_gmv DESC;

-- =============================================================================
-- MODULE 4: COHORT ANALYSIS (Q16–Q17)
-- =============================================================================

-- Q16: Observed Cohort Retention Rates (from analytical view)
-- Demonstrates: SQL View (vw_cohort_retention)
SELECT
    cohort_year_month,
    months_since_acquisition,
    cohort_size,
    active_customers,
    retention_pct
FROM analytics.vw_cohort_retention
ORDER BY cohort_year_month, months_since_acquisition;

-- Q17: Cohort Retention Grid Preserving NULL for Unobservable Future Months
-- Demonstrates: CTE, GENERATE_SERIES / Date functions, LEFT JOIN, CASE WHEN
WITH bounds AS (
    SELECT
        MIN(DATE_TRUNC('month', order_purchase_timestamp)::DATE) AS min_month,
        MAX(DATE_TRUNC('month', order_purchase_timestamp)::DATE) AS max_month
    FROM analytics.fact_orders
),
cohorts AS (
    SELECT
        TO_DATE(cohort_year_month || '-01', 'YYYY-MM-DD') AS cohort_month,
        COUNT(DISTINCT customer_unique_id) AS cohort_size
    FROM analytics.fact_orders
    GROUP BY 1
),
offsets AS (
    SELECT GENERATE_SERIES(0, 11) AS month_offset
),
observed AS (
    SELECT
        TO_DATE(cohort_year_month || '-01', 'YYYY-MM-DD') AS cohort_month,
        (
            (EXTRACT(YEAR FROM TO_DATE(purchase_year_month || '-01', 'YYYY-MM-DD'))::INT
             - EXTRACT(YEAR FROM TO_DATE(cohort_year_month || '-01', 'YYYY-MM-DD'))::INT) * 12
            + (EXTRACT(MONTH FROM TO_DATE(purchase_year_month || '-01', 'YYYY-MM-DD'))::INT
               - EXTRACT(MONTH FROM TO_DATE(cohort_year_month || '-01', 'YYYY-MM-DD'))::INT)
        ) AS month_offset,
        COUNT(DISTINCT customer_unique_id) AS active_customers
    FROM analytics.fact_orders
    GROUP BY 1, 2
)
SELECT
    TO_CHAR(c.cohort_month, 'YYYY-MM') AS cohort_year_month,
    o.month_offset,
    c.cohort_size,
    CASE
        WHEN (c.cohort_month + (o.month_offset || ' months')::INTERVAL)::DATE > b.max_month THEN NULL
        ELSE ROUND(100.0 * COALESCE(obs.active_customers, 0) / NULLIF(c.cohort_size, 0), 2)
    END AS retention_pct_observable_only
FROM cohorts c
CROSS JOIN offsets o
CROSS JOIN bounds b
LEFT JOIN observed obs
    ON c.cohort_month = obs.cohort_month
   AND o.month_offset = obs.month_offset
ORDER BY c.cohort_month, o.month_offset;

-- =============================================================================
-- MODULE 5: SELLER ANALYTICS (Q18–Q22)
-- =============================================================================

-- Q18: Seller Scorecard (avoids double-counting multi-seller reviews/orders)
-- Demonstrates: Multi-CTE rollup, INNER JOIN, RANK, DENSE_RANK, FILTER
WITH order_seller_count AS (
    SELECT order_id, COUNT(DISTINCT seller_id) AS sellers_in_order
    FROM analytics.order_items
    GROUP BY order_id
),
seller_order_grain AS (
    SELECT
        oi.seller_id,
        oi.order_id,
        COUNT(*) AS items_sold,
        SUM(oi.price) AS item_gmv,
        SUM(oi.freight_value) AS freight_charges,
        osc.sellers_in_order
    FROM analytics.order_items oi
    INNER JOIN order_seller_count osc
        ON oi.order_id = osc.order_id
    GROUP BY oi.seller_id, oi.order_id, osc.sellers_in_order
)
SELECT
    s.seller_id,
    s.seller_state,
    COUNT(DISTINCT sog.order_id) AS total_orders,
    COUNT(DISTINCT sog.order_id) FILTER (WHERE sog.sellers_in_order > 1) AS multi_seller_orders,
    SUM(sog.items_sold) AS total_items_sold,
    ROUND(SUM(sog.item_gmv), 2) AS seller_item_gmv,
    ROUND(AVG(f.avg_review_score), 2) AS avg_review_score,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.is_delivered AND f.is_delivered_late IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE f.is_delivered AND f.is_delivered_late IS NOT NULL), 0),
        2
    ) AS late_delivery_rate_pct,
    ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_canceled) / NULLIF(COUNT(*), 0), 2) AS cancellation_rate_pct,
    RANK() OVER (ORDER BY SUM(sog.item_gmv) DESC) AS gmv_rank,
    DENSE_RANK() OVER (ORDER BY COUNT(DISTINCT sog.order_id) DESC) AS order_volume_rank
FROM seller_order_grain sog
INNER JOIN analytics.dim_sellers s ON sog.seller_id = s.seller_id
INNER JOIN analytics.fact_orders f ON sog.order_id = f.order_id
GROUP BY s.seller_id, s.seller_state
ORDER BY seller_item_gmv DESC;

-- Q19: Top 3 Sellers per State by Item GMV
-- Demonstrates: CTE, ROW_NUMBER() PARTITION BY
WITH seller_state_gmv AS (
    SELECT
        s.seller_state,
        s.seller_id,
        COUNT(DISTINCT oi.order_id) AS total_orders,
        ROUND(SUM(oi.price), 2) AS item_gmv
    FROM analytics.order_items oi
    INNER JOIN analytics.dim_sellers s ON oi.seller_id = s.seller_id
    GROUP BY s.seller_state, s.seller_id
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY seller_state ORDER BY item_gmv DESC) AS state_rank
    FROM seller_state_gmv
)
SELECT seller_state, state_rank, seller_id, total_orders, item_gmv
FROM ranked
WHERE state_rank <= 3
ORDER BY seller_state, state_rank;

-- Q20: Highest-Rated Active Sellers (minimum 10 orders)
-- Demonstrates: SQL View (vw_seller_performance), DENSE_RANK
SELECT
    DENSE_RANK() OVER (ORDER BY avg_review_score DESC, total_orders DESC) AS rating_rank,
    seller_id,
    seller_state,
    total_orders,
    items_revenue AS seller_item_gmv,
    avg_review_score,
    late_delivery_pct,
    cancellation_pct
FROM analytics.vw_seller_performance
WHERE total_orders >= 10
  AND avg_review_score IS NOT NULL
ORDER BY rating_rank, items_revenue DESC
LIMIT 25;

-- Q21: Top Sellers Monthly GMV Trend (LAG & LEAD Momentum)
-- Demonstrates: CTE, Window Functions (LAG, LEAD), DATE_TRUNC
WITH top_sellers AS (
    SELECT seller_id
    FROM analytics.order_items
    GROUP BY seller_id
    ORDER BY SUM(price) DESC
    LIMIT 10
),
seller_monthly AS (
    SELECT
        oi.seller_id,
        DATE_TRUNC('month', f.order_purchase_timestamp)::DATE AS month_start,
        ROUND(SUM(oi.price), 2) AS monthly_item_gmv
    FROM analytics.order_items oi
    INNER JOIN top_sellers ts ON oi.seller_id = ts.seller_id
    INNER JOIN analytics.fact_orders f ON oi.order_id = f.order_id
    GROUP BY oi.seller_id, 2
)
SELECT
    seller_id,
    TO_CHAR(month_start, 'YYYY-MM') AS year_month,
    monthly_item_gmv,
    LAG(monthly_item_gmv) OVER (PARTITION BY seller_id ORDER BY month_start) AS prev_month_gmv,
    LEAD(monthly_item_gmv) OVER (PARTITION BY seller_id ORDER BY month_start) AS next_month_gmv
FROM seller_monthly
ORDER BY seller_id, month_start;

-- Q22: Sellers with Above-Average Cancellation Rate (min 10 orders)
-- Demonstrates: Subquery against SQL View
SELECT
    seller_id,
    seller_state,
    total_orders,
    items_revenue AS seller_item_gmv,
    cancellation_pct
FROM analytics.vw_seller_performance
WHERE total_orders >= 10
  AND cancellation_pct > (
      SELECT AVG(cancellation_pct)
      FROM analytics.vw_seller_performance
      WHERE total_orders >= 10
  )
ORDER BY cancellation_pct DESC, total_orders DESC;

-- =============================================================================
-- MODULE 6: LOGISTICS & CUSTOMER SATISFACTION ANALYTICS (Q23–Q28)
-- =============================================================================

-- Q23: Platform Delivery SLA (strictly eligible delivered orders as denominator)
-- Demonstrates: Conditional aggregation (FILTER), exclusion of undelivered orders
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE is_delivered
          AND order_delivered_customer_date IS NOT NULL
          AND order_estimated_delivery_date IS NOT NULL
    ) AS eligible_delivered_orders,
    COUNT(*) FILTER (WHERE NOT is_delivered) AS undelivered_excluded_from_sla,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS FALSE)
        / NULLIF(COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS NOT NULL), 0),
        2
    ) AS on_time_delivery_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS NOT NULL), 0),
        2
    ) AS late_delivery_rate_pct,
    ROUND(AVG(delivery_days) FILTER (WHERE is_delivered)::NUMERIC, 2) AS avg_delivery_days,
    ROUND(AVG(delivery_delay_days) FILTER (WHERE is_delivered AND is_delivered_late IS TRUE)::NUMERIC, 2) AS avg_delay_days_late_only
FROM analytics.fact_orders;

-- Q24: Delivery Performance by Customer State
-- Demonstrates: SQL View (vw_delivery_performance), RANK
SELECT
    customer_state,
    SUM(delivered_orders) AS eligible_delivered_orders,
    ROUND(
        (SUM(avg_delivery_days * delivered_orders) / NULLIF(SUM(delivered_orders), 0))::NUMERIC,
        2
    ) AS weighted_avg_delivery_days,
    SUM(late_orders) AS late_orders,
    ROUND(100.0 * SUM(late_orders) / NULLIF(SUM(delivered_orders), 0), 2) AS late_delivery_rate_pct,
    RANK() OVER (ORDER BY (SUM(late_orders)::NUMERIC / NULLIF(SUM(delivered_orders), 0)) DESC) AS delay_severity_rank
FROM analytics.vw_delivery_performance
WHERE delivered_orders > 0
GROUP BY customer_state
ORDER BY late_delivery_rate_pct DESC;

-- Q25: Monthly Late Delivery Rate Trend with MoM Change
-- Demonstrates: CTE, LAG, Conditional Aggregation
WITH monthly_sla AS (
    SELECT
        purchase_year_month AS year_month,
        COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS NOT NULL) AS eligible_delivered,
        ROUND(
            100.0 * COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS TRUE)
            / NULLIF(COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS NOT NULL), 0),
            2
        ) AS late_delivery_rate_pct
    FROM analytics.fact_orders
    GROUP BY purchase_year_month
)
SELECT
    year_month,
    eligible_delivered,
    late_delivery_rate_pct,
    ROUND(late_delivery_rate_pct - LAG(late_delivery_rate_pct) OVER (ORDER BY year_month), 2) AS mom_pp_change
FROM monthly_sla
ORDER BY year_month;

-- Q26: Monthly Order Cancellations & Unavailability
-- Demonstrates: SQL View (vw_order_cancellations)
SELECT
    year_month,
    SUM(total_orders) AS total_orders,
    SUM(canceled_orders) AS canceled_orders,
    SUM(unavailable_orders) AS unavailable_orders,
    ROUND(100.0 * SUM(total_lost_orders) / NULLIF(SUM(total_orders), 0), 2) AS combined_loss_rate_pct,
    ROUND(SUM(lost_gross_value), 2) AS lost_gross_value
FROM (
    SELECT year_month, total_orders, canceled_orders, unavailable_orders, total_lost_orders, lost_gross_value
    FROM analytics.vw_order_cancellations
) sub
GROUP BY year_month
ORDER BY year_month;

-- Q27: Customer Satisfaction by Delivery Outcome
-- Demonstrates: SQL View (vw_customer_satisfaction)
SELECT * FROM analytics.vw_customer_satisfaction;

-- Q28: Delay Severity Buckets & Impact on Review Scores
-- Demonstrates: CASE WHEN buckets, FILTER conditional avg
SELECT
    CASE
        WHEN delivery_delay_days <= -7 THEN '1. Early (7+ days)'
        WHEN delivery_delay_days <= 0 THEN '2. On Time (0-6 days early)'
        WHEN delivery_delay_days <= 7 THEN '3. Late (1-7 days)'
        WHEN delivery_delay_days <= 14 THEN '4. Late (8-14 days)'
        ELSE '5. Severely Late (15+ days)'
    END AS delay_bucket,
    COUNT(*) AS eligible_delivered_orders,
    ROUND(AVG(avg_review_score), 2) AS avg_review_score,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE latest_review_score <= 2)
        / NULLIF(COUNT(*) FILTER (WHERE latest_review_score IS NOT NULL), 0),
        2
    ) AS low_score_pct
FROM analytics.fact_orders
WHERE is_delivered
  AND delivery_delay_days IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- =============================================================================
-- MODULE 7: PRODUCT ANALYTICS & PARETO 80/20 (Q29–Q32)
-- =============================================================================

-- Q29: Category Performance & Pareto ABC Classification
-- Demonstrates: SQL View (vw_product_performance), SUM OVER, CASE WHEN
WITH cat_base AS (
    SELECT
        category_name_en,
        total_orders,
        total_items_sold,
        items_revenue AS item_gmv,
        freight_total,
        freight_to_price_pct,
        avg_review_score,
        ROUND(items_revenue / NULLIF(total_items_sold, 0), 2) AS avg_selling_price,
        SUM(items_revenue) OVER (ORDER BY items_revenue DESC) AS running_gmv,
        SUM(items_revenue) OVER () AS total_gmv
    FROM analytics.vw_product_performance
)
SELECT
    category_name_en,
    total_orders,
    total_items_sold,
    item_gmv,
    avg_selling_price,
    freight_to_price_pct,
    avg_review_score,
    ROUND(100.0 * item_gmv / NULLIF(total_gmv, 0), 2) AS gmv_share_pct,
    ROUND(100.0 * running_gmv / NULLIF(total_gmv, 0), 2) AS cumulative_gmv_pct,
    CASE
        WHEN 100.0 * (running_gmv - item_gmv) / NULLIF(total_gmv, 0) < 80 THEN 'A (Top 80%)'
        WHEN 100.0 * (running_gmv - item_gmv) / NULLIF(total_gmv, 0) < 95 THEN 'B (80-95%)'
        ELSE 'C (Bottom 5%)'
    END AS pareto_class
FROM cat_base
ORDER BY item_gmv DESC;

-- Q30: Top 15 and Bottom 15 Products by Item GMV
-- Demonstrates: CTE, ROW_NUMBER, UNION ALL
WITH product_sales AS (
    SELECT
        oi.product_id,
        p.category_name_en,
        COUNT(*) AS items_sold,
        ROUND(SUM(oi.price), 2) AS item_gmv,
        ROUND(AVG(oi.price), 2) AS avg_selling_price
    FROM analytics.order_items oi
    INNER JOIN analytics.dim_products p ON oi.product_id = p.product_id
    GROUP BY oi.product_id, p.category_name_en
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (ORDER BY item_gmv DESC) AS top_rk,
        ROW_NUMBER() OVER (ORDER BY item_gmv ASC, items_sold ASC) AS bottom_rk
    FROM product_sales
)
SELECT 'TOP_15' AS tier, product_id, category_name_en, items_sold, item_gmv, avg_selling_price
FROM ranked WHERE top_rk <= 15
UNION ALL
SELECT 'BOTTOM_15' AS tier, product_id, category_name_en, items_sold, item_gmv, avg_selling_price
FROM ranked WHERE bottom_rk <= 15
ORDER BY tier DESC, item_gmv DESC;

-- Q31: Product-Level Pareto 80/20 Concentration Summary
-- Demonstrates: CTE, SUM OVER, CASE WHEN, conditional count
WITH prod_gmv AS (
    SELECT
        product_id,
        SUM(price) AS item_gmv
    FROM analytics.order_items
    GROUP BY product_id
),
pareto AS (
    SELECT
        product_id,
        item_gmv,
        SUM(item_gmv) OVER (ORDER BY item_gmv DESC) - item_gmv AS prior_cum_gmv,
        SUM(item_gmv) OVER () AS total_gmv
    FROM prod_gmv
),
classed AS (
    SELECT
        *,
        CASE
            WHEN 100.0 * prior_cum_gmv / NULLIF(total_gmv, 0) < 80 THEN 'A (Top 80%)'
            WHEN 100.0 * prior_cum_gmv / NULLIF(total_gmv, 0) < 95 THEN 'B (80-95%)'
            ELSE 'C (Bottom 5%)'
        END AS pareto_class
    FROM pareto
)
SELECT
    pareto_class,
    COUNT(*) AS sku_count,
    ROUND(100.0 * COUNT(*) / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS sku_share_pct,
    ROUND(SUM(item_gmv), 2) AS class_item_gmv,
    ROUND(100.0 * SUM(item_gmv) / NULLIF(SUM(SUM(item_gmv)) OVER (), 0), 2) AS gmv_share_pct
FROM classed
GROUP BY pareto_class
ORDER BY pareto_class;

-- Q32: Categories with Freight-to-Price Ratio Above Platform Average
-- Demonstrates: SQL View + Subquery
SELECT
    category_name_en,
    total_orders,
    items_revenue AS item_gmv,
    freight_total,
    freight_to_price_pct,
    avg_review_score
FROM analytics.vw_product_performance
WHERE freight_to_price_pct > (
    SELECT ROUND(100.0 * SUM(freight_value) / NULLIF(SUM(price), 0), 2)
    FROM analytics.order_items
)
ORDER BY freight_to_price_pct DESC;

-- =============================================================================
-- DATA QUALITY & RECONCILIATION AUDIT (Q33–Q34)
-- =============================================================================

-- Q33: Financial Reconciliation Across Transactional vs Reporting Grains
-- Demonstrates: Scalar subqueries verifying zero fan-out
SELECT
    (SELECT COUNT(*) FROM analytics.orders) AS orders_table_count,
    (SELECT COUNT(*) FROM analytics.fact_orders) AS fact_orders_count,
    (SELECT ROUND(SUM(price), 2) FROM analytics.order_items) AS items_price_sum,
    (SELECT ROUND(SUM(items_total), 2) FROM analytics.fact_orders) AS fact_items_sum,
    (SELECT ROUND(SUM(freight_value), 2) FROM analytics.order_items) AS items_freight_sum,
    (SELECT ROUND(SUM(freight_total), 2) FROM analytics.fact_orders) AS fact_freight_sum,
    (SELECT ROUND(SUM(payment_value), 2) FROM analytics.order_payments) AS payments_sum,
    (SELECT ROUND(SUM(payment_total), 2) FROM analytics.fact_orders) AS fact_payments_sum;

-- Q34: Latest ETL Run Data Quality Audit Results
-- Demonstrates: CTE, ROW_NUMBER, EXISTS, INNER JOIN
WITH latest_run AS (
    SELECT run_id, run_timestamp, data_source, status, is_reconciled
    FROM analytics.etl_runs
    ORDER BY run_timestamp DESC
    LIMIT 1
)
SELECT
    lr.run_id,
    lr.data_source,
    lr.is_reconciled,
    a.table_name,
    a.check_name,
    a.status,
    a.metric_value,
    a.threshold
FROM analytics.data_quality_audit a
INNER JOIN latest_run lr
    ON a.run_id = lr.run_id
WHERE EXISTS (SELECT 1 FROM latest_run)
ORDER BY
    CASE a.status WHEN 'FAIL' THEN 1 WHEN 'WARN' THEN 2 ELSE 3 END,
    a.table_name,
    a.check_name;
