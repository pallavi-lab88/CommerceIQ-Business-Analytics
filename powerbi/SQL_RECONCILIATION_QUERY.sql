-- =============================================================================
-- CommerceIQ – Single-Shot SQL Reconciliation Query for Power BI Desktop
-- Run in pgAdmin / psql against PostgreSQL `commerceiq` with NO filters active.
-- Compare each row directly against the corresponding Power BI card in `_Measures`.
-- =============================================================================

WITH base_sales AS (
    SELECT
        COUNT(DISTINCT order_id) AS total_orders,
        COUNT(DISTINCT order_id) FILTER (WHERE items_total > 0) AS orders_with_items,
        ROUND(SUM(items_total), 2) AS total_item_gmv,
        ROUND(SUM(freight_total), 2) AS total_freight_charges,
        ROUND(SUM(gross_order_value), 2) AS gross_order_value,
        ROUND(SUM(payment_total), 2) AS total_payments,
        COUNT(DISTINCT customer_unique_id) AS unique_customers,
        COUNT(DISTINCT order_id) FILTER (WHERE is_canceled) AS canceled_orders,
        COUNT(DISTINCT order_id) FILTER (
            WHERE is_delivered
              AND order_delivered_customer_date IS NOT NULL
              AND order_estimated_delivery_date IS NOT NULL
        ) AS eligible_delivered_orders,
        COUNT(DISTINCT order_id) FILTER (
            WHERE is_delivered AND is_delivered_late IS FALSE
        ) AS on_time_orders,
        COUNT(DISTINCT order_id) FILTER (
            WHERE is_delivered AND is_delivered_late IS TRUE
        ) AS late_orders,
        ROUND(AVG(delivery_days) FILTER (WHERE is_delivered AND delivery_days IS NOT NULL)::NUMERIC, 2) AS avg_delivery_days,
        ROUND(AVG(avg_review_score)::NUMERIC, 2) AS avg_review_score
    FROM analytics.fact_orders
),
cust_freq AS (
    SELECT customer_unique_id, COUNT(DISTINCT order_id) AS order_cnt
    FROM analytics.fact_orders
    GROUP BY customer_unique_id
),
returning_kpi AS (
    SELECT COUNT(*) FILTER (WHERE order_cnt >= 2) AS returning_customers
    FROM cust_freq
),
pay_grain AS (
    SELECT ROUND(SUM(payment_value), 2) AS payments_grain_total
    FROM analytics.order_payments
),
item_grain AS (
    SELECT ROUND(SUM(price), 2) AS items_grain_gmv
    FROM analytics.order_items
)
SELECT '1. Total GMV (Item GMV)' AS powerbi_measure, b.total_item_gmv::TEXT AS sql_expected_value, 'FactOrders[items_total]' AS source_note FROM base_sales b
UNION ALL SELECT '2. Total Freight Charges', b.total_freight_charges::TEXT, 'FactOrders[freight_total]' FROM base_sales b
UNION ALL SELECT '3. Gross Order Value', b.gross_order_value::TEXT, 'items_total + freight_total' FROM base_sales b
UNION ALL SELECT '4. Item GMV (Item Grain)', i.items_grain_gmv::TEXT, 'Must match Total GMV (<=0.01)' FROM item_grain i
UNION ALL SELECT '5. Total Payments (Order Grain)', b.total_payments::TEXT, 'FactOrders[payment_total]' FROM base_sales b
UNION ALL SELECT '6. Total Payments (Payment Grain)', p.payments_grain_total::TEXT, 'Must match Order Grain (<=0.01)' FROM pay_grain p
UNION ALL SELECT '7. Total Orders', b.total_orders::TEXT, 'DISTINCTCOUNT(order_id)' FROM base_sales b
UNION ALL SELECT '8. Average Order Value', ROUND(b.total_item_gmv / NULLIF(b.orders_with_items, 0), 2)::TEXT, 'GMV / Orders With Items' FROM base_sales b
UNION ALL SELECT '9. Unique Customers', b.unique_customers::TEXT, 'DISTINCTCOUNT(customer_unique_id)' FROM base_sales b
UNION ALL SELECT '10. Returning Customers', r.returning_customers::TEXT, 'customer_unique_id with 2+ orders' FROM returning_kpi r
UNION ALL SELECT '11. Repeat Purchase Rate %', ROUND(100.0 * r.returning_customers / NULLIF(b.unique_customers, 0), 2)::TEXT, 'Returning / Unique' FROM base_sales b CROSS JOIN returning_kpi r
UNION ALL SELECT '12. Eligible Delivered Orders', b.eligible_delivered_orders::TEXT, 'SLA Denominator' FROM base_sales b
UNION ALL SELECT '13. On-Time Delivery Rate %', ROUND(100.0 * b.on_time_orders / NULLIF(b.eligible_delivered_orders, 0), 2)::TEXT, 'Eligible delivered only' FROM base_sales b
UNION ALL SELECT '14. Late Delivery Rate %', ROUND(100.0 * b.late_orders / NULLIF(b.eligible_delivered_orders, 0), 2)::TEXT, 'Eligible delivered only' FROM base_sales b
UNION ALL SELECT '15. Cancellation Rate %', ROUND(100.0 * b.canceled_orders / NULLIF(b.total_orders, 0), 2)::TEXT, 'Canceled + unavailable / Total' FROM base_sales b
UNION ALL SELECT '16. Average Delivery Days', b.avg_delivery_days::TEXT, 'Delivered orders only' FROM base_sales b
UNION ALL SELECT '17. Average Review Score', b.avg_review_score::TEXT, 'AVG(FactOrders[avg_review_score])' FROM base_sales b;
