-- =============================================================================
-- CommerceIQ – PostgreSQL 16 Warehouse Schema (Idempotent DDL)
-- Target: analytics schema (star schema + normalized transactional tables)
-- Grain discipline:
--   - orders / fact_orders: 1 row per order_id
--   - order_items:          1 row per (order_id, order_item_id)
--   - order_payments:       1 row per (order_id, payment_sequential)
--   - order_reviews:        1 row per (review_id, order_id)
--   - dim_customers:        1 row per customer_id (customer_unique_id indexed)
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS analytics;

-- -----------------------------------------------------------------------------
-- Dimensions
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS analytics.dim_category_translation (
    product_category_name          VARCHAR(100) PRIMARY KEY,
    product_category_name_english  VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics.dim_geolocation (
    geolocation_zip_code_prefix  VARCHAR(5) PRIMARY KEY,
    geolocation_lat              DOUBLE PRECISION NOT NULL CHECK (geolocation_lat BETWEEN -90 AND 90),
    geolocation_lng              DOUBLE PRECISION NOT NULL CHECK (geolocation_lng BETWEEN -180 AND 180),
    geolocation_city             VARCHAR(100),
    geolocation_state            VARCHAR(5),
    coordinate_sample_count      INTEGER NOT NULL CHECK (coordinate_sample_count >= 1)
);

CREATE TABLE IF NOT EXISTS analytics.dim_customers (
    customer_id               VARCHAR(64) PRIMARY KEY,
    customer_unique_id        VARCHAR(64) NOT NULL,
    customer_zip_code_prefix  VARCHAR(5),
    customer_city             VARCHAR(100),
    customer_state            VARCHAR(5)
);

CREATE TABLE IF NOT EXISTS analytics.dim_sellers (
    seller_id               VARCHAR(64) PRIMARY KEY,
    seller_zip_code_prefix  VARCHAR(5),
    seller_city             VARCHAR(100),
    seller_state            VARCHAR(5)
);

CREATE TABLE IF NOT EXISTS analytics.dim_products (
    product_id                  VARCHAR(64) PRIMARY KEY,
    product_category_name       VARCHAR(100) NOT NULL,
    category_name_en            VARCHAR(100) NOT NULL,
    category_is_translated      BOOLEAN NOT NULL DEFAULT FALSE,
    product_name_length         INTEGER CHECK (product_name_length IS NULL OR product_name_length >= 0),
    product_description_length  INTEGER CHECK (product_description_length IS NULL OR product_description_length >= 0),
    product_photos_qty          INTEGER CHECK (product_photos_qty IS NULL OR product_photos_qty >= 0),
    product_weight_g            DOUBLE PRECISION CHECK (product_weight_g IS NULL OR product_weight_g >= 0),
    product_length_cm           DOUBLE PRECISION CHECK (product_length_cm IS NULL OR product_length_cm >= 0),
    product_height_cm           DOUBLE PRECISION CHECK (product_height_cm IS NULL OR product_height_cm >= 0),
    product_width_cm            DOUBLE PRECISION CHECK (product_width_cm IS NULL OR product_width_cm >= 0)
);

CREATE TABLE IF NOT EXISTS analytics.dim_date (
    date_key      INTEGER PRIMARY KEY,
    full_date     DATE NOT NULL UNIQUE,
    year          INTEGER NOT NULL,
    quarter       INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month         INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name    VARCHAR(15) NOT NULL,
    year_month    VARCHAR(7) NOT NULL,
    week_of_year  INTEGER NOT NULL CHECK (week_of_year BETWEEN 1 AND 53),
    day_of_month  INTEGER NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    day_of_week   INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
    day_name      VARCHAR(15) NOT NULL,
    is_weekend    BOOLEAN NOT NULL
);

-- -----------------------------------------------------------------------------
-- Normalized Transactional Tables
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS analytics.orders (
    order_id                       VARCHAR(64) PRIMARY KEY,
    customer_id                    VARCHAR(64) NOT NULL REFERENCES analytics.dim_customers(customer_id),
    order_status                   VARCHAR(20) NOT NULL,
    order_purchase_timestamp       TIMESTAMP NOT NULL,
    order_approved_at              TIMESTAMP,
    order_delivered_carrier_date   TIMESTAMP,
    order_delivered_customer_date  TIMESTAMP,
    order_estimated_delivery_date  TIMESTAMP,
    has_timeline_anomaly           BOOLEAN NOT NULL DEFAULT FALSE,
    delivery_days                  DOUBLE PRECISION,
    estimated_delivery_days        DOUBLE PRECISION,
    delivery_delay_days            DOUBLE PRECISION,
    is_delivered_late              BOOLEAN
);

CREATE TABLE IF NOT EXISTS analytics.order_items (
    order_id             VARCHAR(64) NOT NULL REFERENCES analytics.orders(order_id) ON DELETE CASCADE,
    order_item_id        INTEGER NOT NULL CHECK (order_item_id >= 1),
    product_id           VARCHAR(64) NOT NULL REFERENCES analytics.dim_products(product_id),
    seller_id            VARCHAR(64) NOT NULL REFERENCES analytics.dim_sellers(seller_id),
    shipping_limit_date  TIMESTAMP,
    price                NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    freight_value        NUMERIC(12, 2) NOT NULL CHECK (freight_value >= 0),
    item_gross_value     NUMERIC(12, 2) NOT NULL CHECK (item_gross_value >= 0),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS analytics.order_payments (
    order_id              VARCHAR(64) NOT NULL REFERENCES analytics.orders(order_id) ON DELETE CASCADE,
    payment_sequential    INTEGER NOT NULL CHECK (payment_sequential >= 1),
    payment_type          VARCHAR(30) NOT NULL,
    payment_installments  INTEGER CHECK (payment_installments IS NULL OR payment_installments >= 0),
    payment_value         NUMERIC(12, 2) NOT NULL CHECK (payment_value >= 0),
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE IF NOT EXISTS analytics.order_reviews (
    review_id                VARCHAR(64) NOT NULL,
    order_id                 VARCHAR(64) NOT NULL REFERENCES analytics.orders(order_id) ON DELETE CASCADE,
    review_score             INTEGER NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title     TEXT,
    review_comment_message   TEXT,
    review_creation_date     TIMESTAMP,
    review_answer_timestamp  TIMESTAMP,
    has_comment              BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (review_id, order_id)
);

-- -----------------------------------------------------------------------------
-- Reporting Fact Table (Strict grain: 1 row per order_id)
-- Pre-aggregates items, payments, and reviews BEFORE joining to avoid fan-out.
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS analytics.fact_orders (
    order_id                       VARCHAR(64) PRIMARY KEY REFERENCES analytics.orders(order_id) ON DELETE CASCADE,
    customer_id                    VARCHAR(64) NOT NULL REFERENCES analytics.dim_customers(customer_id),
    customer_unique_id             VARCHAR(64) NOT NULL,
    customer_zip_code_prefix       VARCHAR(5),
    customer_city                  VARCHAR(100),
    customer_state                 VARCHAR(5),
    purchase_date_key              INTEGER NOT NULL REFERENCES analytics.dim_date(date_key),
    purchase_year_month            VARCHAR(7) NOT NULL,
    cohort_year_month              VARCHAR(7) NOT NULL,
    order_status                   VARCHAR(20) NOT NULL,
    order_purchase_timestamp       TIMESTAMP NOT NULL,
    order_approved_at              TIMESTAMP,
    order_delivered_carrier_date   TIMESTAMP,
    order_delivered_customer_date  TIMESTAMP,
    order_estimated_delivery_date  TIMESTAMP,
    has_timeline_anomaly           BOOLEAN NOT NULL DEFAULT FALSE,
    delivery_days                  DOUBLE PRECISION,
    estimated_delivery_days        DOUBLE PRECISION,
    delivery_delay_days            DOUBLE PRECISION,
    is_delivered_late              BOOLEAN,
    is_canceled                    BOOLEAN NOT NULL DEFAULT FALSE,
    is_delivered                   BOOLEAN NOT NULL DEFAULT FALSE,
    items_count                    INTEGER NOT NULL DEFAULT 0,
    unique_products_count          INTEGER NOT NULL DEFAULT 0,
    unique_sellers_count           INTEGER NOT NULL DEFAULT 0,
    items_total                    NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    freight_total                  NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    gross_order_value              NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    payments_count                 INTEGER NOT NULL DEFAULT 0,
    payment_total                  NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    payment_diff                   NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    max_installments               INTEGER,
    primary_payment_type           VARCHAR(30),
    review_count                   INTEGER NOT NULL DEFAULT 0,
    avg_review_score               NUMERIC(4, 2),
    latest_review_score            INTEGER,
    customer_order_seq             INTEGER NOT NULL CHECK (customer_order_seq >= 1),
    is_repeat_customer_order       BOOLEAN NOT NULL DEFAULT FALSE
);

-- -----------------------------------------------------------------------------
-- ETL Audit & Data Quality Tables (append-only run history)
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS analytics.etl_runs (
    run_id            VARCHAR(64) PRIMARY KEY,
    run_timestamp     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    data_source       VARCHAR(30) NOT NULL,
    status            VARCHAR(20) NOT NULL,
    orders_loaded     INTEGER NOT NULL DEFAULT 0,
    is_reconciled     BOOLEAN NOT NULL DEFAULT FALSE,
    duration_seconds  DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS analytics.data_quality_audit (
    audit_id      BIGSERIAL PRIMARY KEY,
    run_id        VARCHAR(64) NOT NULL REFERENCES analytics.etl_runs(run_id) ON DELETE CASCADE,
    checked_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    table_name    VARCHAR(64) NOT NULL,
    check_name    VARCHAR(150) NOT NULL,
    status        VARCHAR(10) NOT NULL CHECK (status IN ('PASS', 'WARN', 'FAIL')),
    metric_value  VARCHAR(150),
    threshold     VARCHAR(100),
    details       TEXT
);

-- -----------------------------------------------------------------------------
-- Performance Indexes
-- -----------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_dim_customers_unique_id
    ON analytics.dim_customers(customer_unique_id);
CREATE INDEX IF NOT EXISTS idx_dim_customers_state
    ON analytics.dim_customers(customer_state);
CREATE INDEX IF NOT EXISTS idx_dim_sellers_state
    ON analytics.dim_sellers(seller_state);
CREATE INDEX IF NOT EXISTS idx_dim_products_category_en
    ON analytics.dim_products(category_name_en);

CREATE INDEX IF NOT EXISTS idx_orders_customer_id
    ON analytics.orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_status
    ON analytics.orders(order_status);
CREATE INDEX IF NOT EXISTS idx_orders_purchase_ts
    ON analytics.orders(order_purchase_timestamp);

CREATE INDEX IF NOT EXISTS idx_order_items_product_id
    ON analytics.order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_order_items_seller_id
    ON analytics.order_items(seller_id);

CREATE INDEX IF NOT EXISTS idx_order_payments_type
    ON analytics.order_payments(payment_type);

CREATE INDEX IF NOT EXISTS idx_order_reviews_order_id
    ON analytics.order_reviews(order_id);
CREATE INDEX IF NOT EXISTS idx_order_reviews_score
    ON analytics.order_reviews(review_score);

CREATE INDEX IF NOT EXISTS idx_fact_orders_customer_unique_id
    ON analytics.fact_orders(customer_unique_id);
CREATE INDEX IF NOT EXISTS idx_fact_orders_purchase_date_key
    ON analytics.fact_orders(purchase_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_orders_year_month
    ON analytics.fact_orders(purchase_year_month);
CREATE INDEX IF NOT EXISTS idx_fact_orders_cohort_month
    ON analytics.fact_orders(cohort_year_month);
CREATE INDEX IF NOT EXISTS idx_fact_orders_state
    ON analytics.fact_orders(customer_state);
CREATE INDEX IF NOT EXISTS idx_fact_orders_status
    ON analytics.fact_orders(order_status);
