-- =============================================================================
-- CommerceIQ – PostgreSQL Analytical Views
-- All financial rollups derive from grain-safe fact_orders or properly
-- pre-aggregated transactional CTEs to prevent double-counting.
-- Customer retention & cohorts strictly group by customer_unique_id.
-- =============================================================================

-- 1. Monthly Sales Performance
CREATE OR REPLACE VIEW analytics.vw_sales_monthly AS
SELECT
    purchase_year_month AS year_month,
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
    COUNT(*) FILTER (WHERE is_canceled) AS canceled_or_unavailable_orders,
    COUNT(DISTINCT customer_unique_id) AS unique_customers,
    ROUND(SUM(items_total), 2) AS items_revenue,
    ROUND(SUM(freight_total), 2) AS freight_revenue,
    ROUND(SUM(gross_order_value), 2) AS gross_order_value,
    ROUND(SUM(payment_total), 2) AS total_payments,
    ROUND(AVG(gross_order_value), 2) AS avg_order_value,
    ROUND(AVG(avg_review_score), 2) AS avg_review_score
FROM analytics.fact_orders
GROUP BY purchase_year_month
ORDER BY purchase_year_month;

-- 2. Customer Lifetime & Repeat Behavior (strictly customer_unique_id grain)
CREATE OR REPLACE VIEW analytics.vw_customer_retention AS
SELECT
    customer_unique_id,
    MIN(cohort_year_month) AS cohort_year_month,
    MIN(order_purchase_timestamp) AS first_order_at,
    MAX(order_purchase_timestamp) AS last_order_at,
    COUNT(*) AS total_orders,
    BOOL_OR(is_repeat_customer_order) AS is_repeat_customer,
    ROUND(SUM(gross_order_value), 2) AS lifetime_gross_value,
    ROUND(SUM(payment_total), 2) AS lifetime_payments,
    ROUND(AVG(gross_order_value), 2) AS avg_order_value,
    ROUND(AVG(avg_review_score), 2) AS avg_review_score,
    MAX(customer_state) AS latest_state
FROM analytics.fact_orders
GROUP BY customer_unique_id;

-- 3. Monthly Cohort Retention Matrix (using customer_unique_id)
CREATE OR REPLACE VIEW analytics.vw_cohort_retention AS
WITH cohort_orders AS (
    SELECT
        cohort_year_month,
        purchase_year_month,
        (
            (EXTRACT(YEAR FROM TO_DATE(purchase_year_month || '-01', 'YYYY-MM-DD'))::INT
             - EXTRACT(YEAR FROM TO_DATE(cohort_year_month || '-01', 'YYYY-MM-DD'))::INT) * 12
            + (EXTRACT(MONTH FROM TO_DATE(purchase_year_month || '-01', 'YYYY-MM-DD'))::INT
               - EXTRACT(MONTH FROM TO_DATE(cohort_year_month || '-01', 'YYYY-MM-DD'))::INT)
        ) AS months_since_acquisition,
        customer_unique_id
    FROM analytics.fact_orders
),
cohort_sizes AS (
    SELECT
        cohort_year_month,
        COUNT(DISTINCT customer_unique_id) AS cohort_size
    FROM cohort_orders
    WHERE months_since_acquisition = 0
    GROUP BY cohort_year_month
)
SELECT
    c.cohort_year_month,
    c.months_since_acquisition,
    cs.cohort_size,
    COUNT(DISTINCT c.customer_unique_id) AS active_customers,
    ROUND(100.0 * COUNT(DISTINCT c.customer_unique_id) / NULLIF(cs.cohort_size, 0), 2) AS retention_pct
FROM cohort_orders c
JOIN cohort_sizes cs
    ON c.cohort_year_month = cs.cohort_year_month
GROUP BY c.cohort_year_month, c.months_since_acquisition, cs.cohort_size
ORDER BY c.cohort_year_month, c.months_since_acquisition;

-- 4. Seller Performance Scorecard (joins grain-safe order metrics from fact_orders)
CREATE OR REPLACE VIEW analytics.vw_seller_performance AS
WITH seller_order_rollup AS (
    SELECT
        oi.seller_id,
        oi.order_id,
        COUNT(*) AS seller_items_in_order,
        SUM(oi.price) AS seller_items_revenue,
        SUM(oi.freight_value) AS seller_freight_total
    FROM analytics.order_items oi
    GROUP BY oi.seller_id, oi.order_id
)
SELECT
    s.seller_id,
    s.seller_city,
    s.seller_state,
    COUNT(DISTINCT sor.order_id) AS total_orders,
    SUM(sor.seller_items_in_order) AS total_items_sold,
    ROUND(SUM(sor.seller_items_revenue), 2) AS items_revenue,
    ROUND(SUM(sor.seller_freight_total), 2) AS freight_revenue,
    ROUND(AVG(f.avg_review_score), 2) AS avg_review_score,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.is_delivered AND f.is_delivered_late IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE f.is_delivered AND f.is_delivered_late IS NOT NULL), 0),
        2
    ) AS late_delivery_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.is_canceled)
        / NULLIF(COUNT(*), 0),
        2
    ) AS cancellation_pct,
    ROUND(AVG(f.delivery_days) FILTER (WHERE f.is_delivered)::NUMERIC, 2) AS avg_delivery_days
FROM seller_order_rollup sor
JOIN analytics.dim_sellers s
    ON sor.seller_id = s.seller_id
JOIN analytics.fact_orders f
    ON sor.order_id = f.order_id
GROUP BY s.seller_id, s.seller_city, s.seller_state;

-- 5. Delivery Performance by Month and Customer State
CREATE OR REPLACE VIEW analytics.vw_delivery_performance AS
SELECT
    purchase_year_month AS year_month,
    customer_state,
    COUNT(*) FILTER (WHERE is_delivered) AS delivered_orders,
    ROUND(AVG(delivery_days) FILTER (WHERE is_delivered)::NUMERIC, 2) AS avg_delivery_days,
    ROUND(AVG(estimated_delivery_days) FILTER (WHERE is_delivered)::NUMERIC, 2) AS avg_estimated_days,
    ROUND(AVG(delivery_delay_days) FILTER (WHERE is_delivered)::NUMERIC, 2) AS avg_delay_days,
    COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS TRUE) AS late_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS TRUE)
        / NULLIF(COUNT(*) FILTER (WHERE is_delivered AND is_delivered_late IS NOT NULL), 0),
        2
    ) AS late_delivery_pct
FROM analytics.fact_orders
GROUP BY purchase_year_month, customer_state
ORDER BY purchase_year_month, customer_state;

-- 6. Order Cancellations & Unavailability
CREATE OR REPLACE VIEW analytics.vw_order_cancellations AS
SELECT
    purchase_year_month AS year_month,
    customer_state,
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE order_status = 'canceled') AS canceled_orders,
    COUNT(*) FILTER (WHERE order_status = 'unavailable') AS unavailable_orders,
    COUNT(*) FILTER (WHERE is_canceled) AS total_lost_orders,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE is_canceled) / NULLIF(COUNT(*), 0),
        2
    ) AS cancellation_rate_pct,
    ROUND(SUM(gross_order_value) FILTER (WHERE is_canceled), 2) AS lost_gross_value
FROM analytics.fact_orders
GROUP BY purchase_year_month, customer_state
ORDER BY purchase_year_month, customer_state;

-- 7. Product Category Performance
CREATE OR REPLACE VIEW analytics.vw_product_performance AS
WITH order_category AS (
    SELECT
        p.category_name_en,
        oi.order_id,
        COUNT(*) AS items_sold,
        SUM(oi.price) AS category_revenue,
        SUM(oi.freight_value) AS category_freight
    FROM analytics.order_items oi
    JOIN analytics.dim_products p
        ON oi.product_id = p.product_id
    GROUP BY p.category_name_en, oi.order_id
)
SELECT
    oc.category_name_en,
    COUNT(DISTINCT oc.order_id) AS total_orders,
    SUM(oc.items_sold) AS total_items_sold,
    ROUND(SUM(oc.category_revenue), 2) AS items_revenue,
    ROUND(SUM(oc.category_freight), 2) AS freight_total,
    ROUND(
        100.0 * SUM(oc.category_freight) / NULLIF(SUM(oc.category_revenue), 0),
        2
    ) AS freight_to_price_pct,
    ROUND(AVG(f.avg_review_score), 2) AS avg_review_score,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.is_canceled) / NULLIF(COUNT(*), 0),
        2
    ) AS cancellation_rate_pct
FROM order_category oc
JOIN analytics.fact_orders f
    ON oc.order_id = f.order_id
GROUP BY oc.category_name_en
ORDER BY items_revenue DESC;

-- 8. Payment Summary
CREATE OR REPLACE VIEW analytics.vw_payment_summary AS
SELECT
    payment_type,
    COUNT(*) AS payment_records,
    COUNT(DISTINCT order_id) AS unique_orders,
    ROUND(SUM(payment_value), 2) AS total_payment_value,
    ROUND(AVG(payment_value), 2) AS avg_payment_value,
    ROUND(AVG(payment_installments)::NUMERIC, 2) AS avg_installments
FROM analytics.order_payments
GROUP BY payment_type
ORDER BY total_payment_value DESC;

-- 9. Customer Satisfaction vs. Delivery SLA
CREATE OR REPLACE VIEW analytics.vw_customer_satisfaction AS
SELECT
    CASE
        WHEN is_canceled THEN 'Canceled / Unavailable'
        WHEN is_delivered AND is_delivered_late IS TRUE THEN 'Delivered Late'
        WHEN is_delivered AND is_delivered_late IS FALSE THEN 'Delivered On Time'
        ELSE 'In Transit / Pending'
    END AS delivery_outcome,
    COUNT(*) AS orders_count,
    COUNT(*) FILTER (WHERE review_count > 0) AS reviewed_orders,
    ROUND(AVG(avg_review_score), 2) AS avg_review_score,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE latest_review_score <= 2)
        / NULLIF(COUNT(*) FILTER (WHERE latest_review_score IS NOT NULL), 0),
        2
    ) AS low_score_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE latest_review_score = 5)
        / NULLIF(COUNT(*) FILTER (WHERE latest_review_score IS NOT NULL), 0),
        2
    ) AS five_star_pct
FROM analytics.fact_orders
GROUP BY 1
ORDER BY orders_count DESC;
