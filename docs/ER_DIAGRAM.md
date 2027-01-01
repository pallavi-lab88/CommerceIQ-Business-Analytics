# CommerceIQ – Entity-Relationship (ER) Diagram & Grain Contract

This document describes the relational PostgreSQL `analytics` schema defined in [01_schema_postgres.sql](../sql/01_schema_postgres.sql) and its companion reporting views in [02_analytical_views_postgres.sql](../sql/02_analytical_views_postgres.sql).

---

## 1. Warehouse ER Diagram

```mermaid
erDiagram
    DIM_CATEGORY_TRANSLATION ||--o{ DIM_PRODUCTS : "category lookup (normalized)"
    DIM_GEOLOCATION ||--o{ DIM_CUSTOMERS : "soft zip_prefix"
    DIM_GEOLOCATION ||--o{ DIM_SELLERS : "soft zip_prefix"
    DIM_CUSTOMERS ||--o{ ORDERS : "customer_id (FK)"
    ORDERS ||--|{ ORDER_ITEMS : "order_id (FK)"
    DIM_PRODUCTS ||--o{ ORDER_ITEMS : "product_id (FK)"
    DIM_SELLERS ||--o{ ORDER_ITEMS : "seller_id (FK)"
    ORDERS ||--o{ ORDER_PAYMENTS : "order_id (FK)"
    ORDERS ||--o{ ORDER_REVIEWS : "order_id (FK)"

    ORDERS ||--|| FACT_ORDERS : "order_id (1:1 reporting grain)"
    DIM_CUSTOMERS ||--o{ FACT_ORDERS : "customer_id (FK)"
    DIM_DATE ||--o{ FACT_ORDERS : "purchase_date_key (FK)"

    ETL_RUNS ||--o{ DATA_QUALITY_AUDIT : "run_id (FK)"

    DIM_CUSTOMERS {
        varchar customer_id PK
        varchar customer_unique_id "Indexed – retention & RFM key"
        varchar customer_zip_code_prefix
        varchar customer_city
        varchar customer_state
    }

    DIM_SELLERS {
        varchar seller_id PK
        varchar seller_zip_code_prefix
        varchar seller_city
        varchar seller_state
    }

    DIM_PRODUCTS {
        varchar product_id PK
        varchar product_category_name
        varchar category_name_en "Indexed"
        boolean category_is_translated
        integer product_photos_qty
        double product_weight_g
    }

    DIM_GEOLOCATION {
        varchar geolocation_zip_code_prefix PK "5-digit zero-padded"
        double geolocation_lat "Median lat"
        double geolocation_lng "Median lng"
        varchar geolocation_city "Modal city"
        varchar geolocation_state "Modal state"
        integer coordinate_sample_count
    }

    DIM_CATEGORY_TRANSLATION {
        varchar product_category_name PK
        varchar product_category_name_english
    }

    DIM_DATE {
        integer date_key PK "YYYYMMDD"
        date full_date UK
        integer year
        integer quarter
        integer month
        varchar year_month
        boolean is_weekend
    }

    ORDERS {
        varchar order_id PK
        varchar customer_id FK
        varchar order_status
        timestamp order_purchase_timestamp
        timestamp order_approved_at
        timestamp order_delivered_carrier_date
        timestamp order_delivered_customer_date
        timestamp order_estimated_delivery_date
        boolean has_timeline_anomaly
        double delivery_days
        double delivery_delay_days
        boolean is_delivered_late
    }

    ORDER_ITEMS {
        varchar order_id PK, FK
        integer order_item_id PK
        varchar product_id FK
        varchar seller_id FK
        timestamp shipping_limit_date
        numeric price
        numeric freight_value
        numeric item_gross_value
    }

    ORDER_PAYMENTS {
        varchar order_id PK, FK
        integer payment_sequential PK
        varchar payment_type
        integer payment_installments
        numeric payment_value
    }

    ORDER_REVIEWS {
        varchar review_id PK
        varchar order_id PK, FK
        integer review_score "CHECK 1..5"
        text review_comment_title
        text review_comment_message
        timestamp review_creation_date
        timestamp review_answer_timestamp
        boolean has_comment
    }

    FACT_ORDERS {
        varchar order_id PK, FK
        varchar customer_id FK
        varchar customer_unique_id "Indexed"
        integer purchase_date_key FK
        varchar purchase_year_month
        varchar cohort_year_month
        varchar order_status
        integer items_count
        numeric items_total
        numeric freight_total
        numeric gross_order_value
        integer payments_count
        numeric payment_total
        numeric payment_diff
        varchar primary_payment_type
        integer review_count
        numeric avg_review_score
        integer latest_review_score
        integer customer_order_seq
        boolean is_repeat_customer_order
        boolean is_canceled
        boolean is_delivered
    }

    ETL_RUNS {
        varchar run_id PK
        timestamp run_timestamp
        varchar data_source "OLIST_REAL or SYNTHETIC_DEMO"
        varchar status
        integer orders_loaded
        boolean is_reconciled
        double duration_seconds
    }

    DATA_QUALITY_AUDIT {
        bigserial audit_id PK
        varchar run_id FK
        varchar table_name
        varchar check_name
        varchar status "PASS | WARN | FAIL"
        varchar metric_value
        varchar threshold
        text details
    }
```

---

## 2. Table Grain Contract

| Table | Primary Key | Exact Grain (1 Row Represents) |
|---|---|---|
| `dim_category_translation` | `product_category_name` | 1 normalized Portuguese category mapping |
| `dim_geolocation` | `geolocation_zip_code_prefix` | 1 median coordinate centroid per 5-digit Brazilian ZIP prefix |
| `dim_customers` | `customer_id` | 1 order-level customer record (multiple rows can share `customer_unique_id`) |
| `dim_sellers` | `seller_id` | 1 marketplace seller |
| `dim_products` | `product_id` | 1 unique product SKU |
| `dim_date` | `date_key` | 1 calendar day spanning the order date range |
| `orders` | `order_id` | 1 customer order (with delivery durations & anomaly flag) |
| `order_items` | `(order_id, order_item_id)` | 1 line item inside an order |
| `order_payments` | `(order_id, payment_sequential)` | 1 payment instrument / installment entry inside an order |
| `order_reviews` | `(review_id, order_id)` | 1 unique review–order association |
| `fact_orders` | `order_id` | 1 order pre-aggregated with item, payment, review, and repeat-customer metrics |
| `etl_runs` | `run_id` | 1 pipeline execution |
| `data_quality_audit` | `audit_id` | 1 automated quality/reconciliation check executed in a run |

---

## 3. Anti-Fan-Out & Join Safety Rules

1. **Never join `order_items`, `order_payments`, and `order_reviews` together directly.** Orders can have multiple items *and* multiple payment methods (e.g., voucher + credit card). Direct joins create a Cartesian fan-out that multiplies revenue.
2. **Use `fact_orders` for order-level KPIs:** Revenue, freight, payments, AOV, cancellation rates, delivery SLAs, and cohort retention all query `fact_orders` (1 row per `order_id`).
3. **Roll up before joining in item-grain views:** Views like `vw_seller_performance` and `vw_product_performance` aggregate `order_items` to `(seller_id, order_id)` or `(category_name_en, order_id)` before joining `fact_orders` for review scores or delivery outcomes.
4. **Always use `customer_unique_id` for retention & repeat purchase metrics:** In Olist, `customer_id` changes on every order. Grouping by `customer_id` wrongly yields a 0% repeat rate.
5. **Reconciliation invariant:** After every ETL run, `SUM(order_items.price) == SUM(fact_orders.items_total)`, `SUM(order_items.freight_value) == SUM(fact_orders.freight_total)`, `SUM(order_payments.payment_value) == SUM(fact_orders.payment_total)`, and `COUNT(orders) == COUNT(fact_orders)`.
