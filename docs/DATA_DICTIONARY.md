# CommerceIQ – Data Dictionary & Cleaning Decisions Log

> **Profiling Status:** Actual row counts, date ranges, null percentages, and duplicate counts for the real Olist dataset are **PENDING** until the 9 CSV files are downloaded into `data/raw/` and `python -m src.ingestion.pipeline` is executed. Generated numbers will be written to `reports/data_quality_report.md` without fabrication.

Source Dataset: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/olistbr/brazilian-ecommerce)

---

## 1. Raw Olist Source Tables (9 Expected CSV Files)

### 1.1 `olist_customers_dataset.csv` -> `dim_customers`
| Column | Type | Key | Description |
|---|---|---|---|
| `customer_id` | VARCHAR(64) | PK | Per-order customer identifier (unique per order) |
| `customer_unique_id` | VARCHAR(64) | IDX | Person-level identifier — **mandatory for retention, cohort, and RFM analysis** |
| `customer_zip_code_prefix` | VARCHAR(5) | Soft FK | First 5 digits of Brazilian CEP, zero-padded as text |
| `customer_city` | VARCHAR(100) | — | Customer city (normalized Title Case) |
| `customer_state` | VARCHAR(5) | IDX | 2-letter Brazilian state code (UPPERCASE) |

### 1.2 `olist_orders_dataset.csv` -> `orders`
| Column | Type | Key | Description |
|---|---|---|---|
| `order_id` | VARCHAR(64) | PK | Unique order identifier |
| `customer_id` | VARCHAR(64) | FK | References `dim_customers(customer_id)` |
| `order_status` | VARCHAR(20) | IDX | `created`, `approved`, `invoiced`, `processing`, `shipped`, `delivered`, `unavailable`, `canceled` |
| `order_purchase_timestamp` | TIMESTAMP | NOT NULL | When the order was placed |
| `order_approved_at` | TIMESTAMP | NULL | Payment approval timestamp |
| `order_delivered_carrier_date` | TIMESTAMP | NULL | Handoff timestamp to logistics carrier |
| `order_delivered_customer_date` | TIMESTAMP | NULL | Actual customer delivery timestamp (legitimately NULL for non-delivered orders) |
| `order_estimated_delivery_date` | TIMESTAMP | NULL | Estimated delivery date shown at checkout |
| *`has_timeline_anomaly`* | BOOLEAN | Derived | TRUE if timestamp sequence reverses (flagged, not dropped) |
| *`delivery_days`* | DOUBLE | Derived | `(delivered_customer - purchase)` in days |
| *`estimated_delivery_days`* | DOUBLE | Derived | `(estimated_delivery - purchase)` in days |
| *`delivery_delay_days`* | DOUBLE | Derived | `(delivered_customer - estimated_delivery)` in days (`>0` = late) |
| *`is_delivered_late`* | BOOLEAN | Derived | Nullable boolean (`NULL` when delivery/estimate date is missing) |

### 1.3 `olist_order_items_dataset.csv` -> `order_items`
| Column | Type | Key | Description |
|---|---|---|---|
| `order_id` | VARCHAR(64) | PK, FK | References `orders(order_id)` |
| `order_item_id` | INTEGER | PK | Sequential item number inside an order (`>= 1`) |
| `product_id` | VARCHAR(64) | FK | References `dim_products(product_id)` |
| `seller_id` | VARCHAR(64) | FK | References `dim_sellers(seller_id)` |
| `shipping_limit_date` | TIMESTAMP | NULL | Seller dispatch deadline |
| `price` | NUMERIC(12,2) | NOT NULL | Item price (`>= 0`) |
| `freight_value` | NUMERIC(12,2) | NOT NULL | Shipping cost (`>= 0`; `0` allowed for free shipping) |
| *`item_gross_value`* | NUMERIC(12,2) | Derived | `price + freight_value` |

### 1.4 `olist_order_payments_dataset.csv` -> `order_payments`
| Column | Type | Key | Description |
|---|---|---|---|
| `order_id` | VARCHAR(64) | PK, FK | References `orders(order_id)` |
| `payment_sequential` | INTEGER | PK | Sequence number when order uses multiple payment methods |
| `payment_type` | VARCHAR(30) | IDX | `credit_card`, `boleto`, `voucher`, `debit_card`, `not_defined` |
| `payment_installments` | INTEGER | NULL | Number of installments (`>= 0`) |
| `payment_value` | NUMERIC(12,2) | NOT NULL | Transaction amount (`>= 0`; zero-value vouchers audited as info) |

### 1.5 `olist_order_reviews_dataset.csv` -> `order_reviews`
| Column | Type | Key | Description |
|---|---|---|---|
| `review_id` | VARCHAR(64) | PK | Review identifier (can occasionally be shared across multiple orders) |
| `order_id` | VARCHAR(64) | PK, FK | References `orders(order_id)` |
| `review_score` | INTEGER | NOT NULL | Customer satisfaction score (`1`–`5`) |
| `review_comment_title` | TEXT | NULL | Optional review title (casing preserved) |
| `review_comment_message` | TEXT | NULL | Optional review text (casing preserved) |
| `review_creation_date` | TIMESTAMP | NULL | When satisfaction survey was sent |
| `review_answer_timestamp` | TIMESTAMP | NULL | When customer submitted survey |
| *`has_comment`* | BOOLEAN | Derived | TRUE if `review_comment_message` is non-null |

### 1.6 `olist_products_dataset.csv` -> `dim_products`
| Column | Type | Key | Description |
|---|---|---|---|
| `product_id` | VARCHAR(64) | PK | Unique product identifier |
| `product_category_name` | VARCHAR(100) | NOT NULL | Normalized Portuguese name (`unknown` if NULL) |
| `category_name_en` | VARCHAR(100) | Derived, IDX | English translation (falls back to normalized PT name if unmapped) |
| `category_is_translated` | BOOLEAN | Derived | TRUE if matched in translation lookup table |
| `product_name_length` | INTEGER | NULL | Renamed from raw typo `product_name_lenght` |
| `product_description_length` | INTEGER | NULL | Renamed from raw typo `product_description_lenght` |
| `product_photos_qty` | INTEGER | NULL | Number of listing images (`>= 0`) |
| `product_weight_g` | DOUBLE | NULL | Product weight in grams (`>= 0`) |
| `product_length_cm` | DOUBLE | NULL | Length in cm (`>= 0`) |
| `product_height_cm` | DOUBLE | NULL | Height in cm (`>= 0`) |
| `product_width_cm` | DOUBLE | NULL | Width in cm (`>= 0`) |

### 1.7 `olist_sellers_dataset.csv` -> `dim_sellers`
| Column | Type | Key | Description |
|---|---|---|---|
| `seller_id` | VARCHAR(64) | PK | Unique seller identifier |
| `seller_zip_code_prefix` | VARCHAR(5) | Soft FK | 5-digit zero-padded Brazilian CEP prefix |
| `seller_city` | VARCHAR(100) | — | Seller city (Title Case) |
| `seller_state` | VARCHAR(5) | IDX | 2-letter state code (UPPERCASE) |

### 1.8 `olist_geolocation_dataset.csv` -> `dim_geolocation`
| Column | Type | Key | Description |
|---|---|---|---|
| `geolocation_zip_code_prefix` | VARCHAR(5) | PK | 5-digit zero-padded ZIP prefix |
| `geolocation_lat` | DOUBLE | NOT NULL | Median latitude across valid coordinates in Brazil bounds |
| `geolocation_lng` | DOUBLE | NOT NULL | Median longitude across valid coordinates in Brazil bounds |
| `geolocation_city` | VARCHAR(100) | — | Modal city name |
| `geolocation_state` | VARCHAR(5) | — | Modal 2-letter state code |
| *`coordinate_sample_count`* | INTEGER | Derived | Number of raw valid coordinate rows collapsed into this prefix |

### 1.9 `product_category_name_translation.csv` -> `dim_category_translation`
| Column | Type | Key | Description |
|---|---|---|---|
| `product_category_name` | VARCHAR(100) | PK | Normalized lowercase snake_case Portuguese category |
| `product_category_name_english` | VARCHAR(100) | NOT NULL | Normalized lowercase snake_case English category |

---

## 2. Reporting Fact Table (`analytics.fact_orders`)

Strict **1 row per `order_id`** reporting grain combining:
- Order keys, timestamps, delivery SLAs, status flags (`is_canceled`, `is_delivered`, `is_delivered_late`, `has_timeline_anomaly`)
- Customer snapshot (`customer_unique_id`, `customer_city`, `customer_state`, `customer_zip_code_prefix`)
- Date keys (`purchase_date_key`, `purchase_year_month`, `cohort_year_month`)
- Pre-aggregated items (`items_count`, `unique_products_count`, `unique_sellers_count`, `items_total`, `freight_total`, `gross_order_value`)
- Pre-aggregated payments (`payments_count`, `payment_total`, `payment_diff`, `max_installments`, `primary_payment_type`)
- Pre-aggregated reviews (`review_count`, `avg_review_score`, `latest_review_score`)
- Repeat-customer metrics strictly on `customer_unique_id` (`customer_order_seq`, `is_repeat_customer_order`)

---

## 3. Documented Cleaning Decisions Log

| Decision Area | Rule Applied | Rationale |
|---|---|---|
| Raw data immutability | Never modify files in `data/raw/` | Guarantees full reproducibility and auditability |
| ZIP prefixes | Read as string and zero-pad to 5 digits | Prevents numeric parsing from stripping leading zeros (e.g., São Paulo `01001`) |
| Product header typos | Rename `product_name_lenght` -> `product_name_length` and `product_description_lenght` -> `product_description_length` | Fixes raw Olist spelling errors while keeping raw header checks exact |
| Category names | Lowercase snake_case + translation lookup; missing -> `unknown` | Eliminates whitespace/case duplicates and preserves products lacking a category |
| Negative numeric values | Exclude negative `price`, `freight_value`, `payment_value`; coerce negative product dimensions/installments to `NULL` | Protects financial totals without discarding valid product catalog entries |
| Zero freight / payments | Preserve and report count as informational | Free-shipping and zero-value voucher adjustments are legitimate e-commerce events |
| Nullable delivery dates | Preserve non-delivered orders (`canceled`, `unavailable`, `shipped`, etc.) with `NULL` delivery timestamps | Dropping NULL delivery dates would hide cancellations and in-transit orders |
| Timeline anomalies | Flag via `has_timeline_anomaly` instead of dropping | Preserves revenue reconciliation while alerting analysts to reversed timestamps |
| Review duplicates | Composite PK `(review_id, order_id)`, keeping latest `review_answer_timestamp` | Respects valid multi-order reviews while preventing duplicate PK failures |
| Geolocation volume | Filter outside Brazil bounding box (`lat -34.5..5.5`, `lng -74.5..-34.0`), aggregate to median per ZIP prefix | Prevents many-to-many join explosion and keeps memory usage low on 8 GB RAM |
| Orphan foreign keys | Count pre-enforcement in report; exclude child orphans violating hard FKs | Guarantees strict PostgreSQL relational integrity and logs every exclusion |
| Soft ZIP FKs | Retain customers/sellers even when ZIP prefix lacks a geolocation row | Avoids dropping legitimate orders solely because a ZIP centroid is absent |
