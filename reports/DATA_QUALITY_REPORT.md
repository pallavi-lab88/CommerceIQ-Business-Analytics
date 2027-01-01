# CommerceIQ – Data Quality & Reconciliation Report

- **Run ID:** `688039e3e33c`
- **Generated (UTC):** `2027-01-01T16:47:24.947904+00:00`
- **Data Source:** `OLIST_REAL`
- **Checks Summary:** `25 PASS` · `4 WARN` · `0 FAIL`
- **Financial & Grain Reconciliation:** `RECONCILED`

---

## 1. Row Counts & Exclusion Summary

| Table | Original Rows | Processed Rows | Excluded / Collapsed | Exact Dups | Key Dups |
|---|---:|---:|---:|---:|---:|
| `category_translation` | 71 | 71 | 0 | 0 | 0 |
| `customers` | 99,441 | 99,441 | 0 | 0 | 0 |
| `sellers` | 3,095 | 3,095 | 0 | 0 | 0 |
| `geolocation` | 1,000,163 | 19,010 | 981,153 | 261,831 | 719,289 |
| `products` | 32,951 | 32,951 | 0 | 0 | 0 |
| `orders` | 99,441 | 99,441 | 0 | 0 | 0 |
| `order_items` | 112,650 | 112,650 | 0 | 0 | 0 |
| `order_payments` | 103,886 | 103,886 | 0 | 0 | 0 |
| `order_reviews` | 99,224 | 99,224 | 0 | 0 | 0 |

## 2. Financial & Order Count Reconciliation

| Metric | Transactional Grain | Reporting Grain (`fact_orders`) | Status |
|---|---:|---:|---|
| Order Count | 99,441 | 99,441 | PASS |
| Item Price Total | 13,591,643.70 | 13,591,643.70 | PASS |
| Freight Total | 2,251,909.54 | 2,251,909.54 | PASS |
| Payment Total | 16,008,872.12 | 16,008,872.12 | PASS |

- **Gross Order Value (`items + freight`):** `15,843,553.24`
- **Payment − Gross Difference (vouchers/rounding/canceled):** `165,318.88`

## 3. Unmatched Foreign Keys (Pre-Enforcement)

| Relationship | Unmatched Count |
|---|---:|
| `orders.customer_id -> customers.customer_id` | 0 |
| `order_items.order_id -> orders.order_id` | 0 |
| `order_items.product_id -> products.product_id` | 0 |
| `order_items.seller_id -> sellers.seller_id` | 0 |
| `order_payments.order_id -> orders.order_id` | 0 |
| `order_reviews.order_id -> orders.order_id` | 0 |
| `customers.zip_prefix -> geolocation.zip_prefix (soft)` | 279 |
| `sellers.zip_prefix -> geolocation.zip_prefix (soft)` | 7 |

## 4. Missing Values, Invalid Records & Exclusions

### `category_translation`
- **Missing (Before):** `None`
- **Missing (After):** `None`
- **Invalid / Flagged Records:** `None`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Normalized Portuguese and English category names to lowercase snake_case.
  - Removed exact and duplicate category key rows.
  - Filled missing English translations with normalized Portuguese name (if any).

### `customers`
- **Missing (Before):** `None`
- **Missing (After):** `None`
- **Invalid / Flagged Records:** `None`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Trimmed and validated customer_id and customer_unique_id (preserved both for retention modeling).
  - Zero-padded customer_zip_code_prefix to 5-digit string.
  - Standardized customer_city (Title Case) and customer_state (UPPERCASE).

### `sellers`
- **Missing (Before):** `None`
- **Missing (After):** `None`
- **Invalid / Flagged Records:** `None`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Trimmed and validated seller_id.
  - Zero-padded seller_zip_code_prefix to 5-digit string.
  - Standardized seller_city (Title Case) and seller_state (UPPERCASE).

### `geolocation`
- **Missing (Before):** `None`
- **Missing (After):** `None`
- **Invalid / Flagged Records:** `{'outside_brazil_bounding_box': 33}`
- **Excluded Reasons:** `{'exact_duplicate_coordinate_row': 261831, 'outside_brazil_bounding_box': 33, 'collapsed_to_zip_prefix_median': 719289}`
- **Cleaning Actions:**
  - Zero-padded geolocation_zip_code_prefix to 5-digit string.
  - Removed coordinates outside global [-90..90, -180..180] and Brazil bounding box.
  - Aggregated duplicate coordinates to 1 median (lat, lng) row per ZIP prefix to prevent join fan-out and minimize RAM usage.

### `products`
- **Missing (Before):** `{'product_category_name': 610, 'product_name_lenght': 610, 'product_description_lenght': 610, 'product_photos_qty': 610, 'product_weight_g': 2, 'product_length_cm': 2, 'product_height_cm': 2, 'product_width_cm': 2}`
- **Missing (After):** `{'product_name_length': 610, 'product_description_length': 610, 'product_photos_qty': 610, 'product_weight_g': 2, 'product_length_cm': 2, 'product_height_cm': 2, 'product_width_cm': 2}`
- **Invalid / Flagged Records:** `{'missing_category_filled_unknown': 610, 'untranslated_category_name': 13}`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Fixed raw column typos: product_name_lenght -> product_name_length, product_description_lenght -> product_description_length.
  - Normalized category names to lowercase snake_case and filled missing with 'unknown'.
  - Mapped Portuguese category names to English using product_category_name_translation (with fallback & category_is_translated flag).
  - Coerced negative physical dimension/weight values to NULL rather than dropping valid products.

### `orders`
- **Missing (Before):** `{'order_approved_at': 160, 'order_delivered_carrier_date': 1783, 'order_delivered_customer_date': 2965}`
- **Missing (After):** `{'order_approved_at': 160, 'order_delivered_carrier_date': 1783, 'order_delivered_customer_date': 2965, 'delivery_days': 2965, 'delivery_delay_days': 2965, 'is_delivered_late': 2965}`
- **Invalid / Flagged Records:** `{'delivered_order_missing_delivery_date': 8, 'carrier_before_purchase': 166, 'delivered_before_carrier': 23}`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Preserved 2957 non-delivered orders with legitimate NULL delivery dates.
  - Parsed 5 order timestamp columns safely with errors='coerce'.
  - Excluded only rows missing order_id, customer_id, or order_purchase_timestamp.
  - Flagged delivery timeline inversions via has_timeline_anomaly without dropping financial records.
  - Computed delivery_days, estimated_delivery_days, delivery_delay_days, and nullable boolean is_delivered_late.

### `order_items`
- **Missing (Before):** `None`
- **Missing (After):** `None`
- **Invalid / Flagged Records:** `{'zero_freight_info_free_shipping': 383}`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Validated composite PK (order_id, order_item_id) and foreign keys product_id/seller_id.
  - Excluded rows with NULL or negative price or freight_value.
  - Preserved zero freight_value rows (valid free-shipping promotions) and logged count.
  - Added item_gross_value = price + freight_value.

### `order_payments`
- **Missing (Before):** `None`
- **Missing (After):** `None`
- **Invalid / Flagged Records:** `{'zero_payment_value_info': 9}`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Validated composite PK (order_id, payment_sequential).
  - Normalized payment_type to lowercase; filled missing with 'not_defined'.
  - Excluded rows with NULL or negative payment_value; preserved zero-value voucher/free records as informational.
  - Coerced negative payment_installments to NULL.

### `order_reviews`
- **Missing (Before):** `{'review_comment_title': 87656, 'review_comment_message': 58247}`
- **Missing (After):** `{'review_comment_title': 87658, 'review_comment_message': 58274}`
- **Invalid / Flagged Records:** `{'shared_review_id_across_orders_info': 1603}`
- **Excluded Reasons:** `None`
- **Cleaning Actions:**
  - Used composite PK (review_id, order_id) to preserve valid reviews shared across multiple orders.
  - Kept latest record by review_answer_timestamp when duplicate (review_id, order_id) rows occurred.
  - Validated review_score within [1, 5] and added boolean has_comment flag.

## 5. Automated Data Quality Checks

| Status | Table | Check | Metric | Threshold | Notes |
|---|---|---|---|---|---|
| **PASS** | `category_translation` | `pk_unique_not_null(product_category_name)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `customers` | `pk_unique_not_null(customer_id)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `sellers` | `pk_unique_not_null(seller_id)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `geolocation` | `pk_unique_not_null(geolocation_zip_code_prefix)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `products` | `pk_unique_not_null(product_id)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `orders` | `pk_unique_not_null(order_id)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `order_items` | `pk_unique_not_null(order_id, order_item_id)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `order_payments` | `pk_unique_not_null(order_id, payment_sequential)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `order_reviews` | `pk_unique_not_null(review_id, order_id)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `fact_orders` | `pk_unique_not_null(order_id)` | `nulls=0, dups=0` | `0 nulls, 0 dups` | Primary key columns must be non-null and unique. |
| **PASS** | `order_items` | `non_negative_price` | `0` | `0` | Item prices must be >= 0. |
| **PASS** | `order_items` | `non_negative_freight` | `0` | `0` | Freight values must be >= 0. |
| **PASS** | `order_payments` | `non_negative_payment` | `0` | `0` | Payment values must be >= 0. |
| **PASS** | `order_reviews` | `review_score_domain_1_5` | `0` | `0` | Review scores must be integers from 1 to 5. |
| **PASS** | `orders` | `allowed_order_statuses` | `0` | `0` | All order_status values should belong to documented Olist statuses. |
| **WARN** | `orders` | `delivery_timeline_consistency` | `189` | `0 (flagged if > 0)` | Orders with reversed timestamps are preserved and flagged via has_timeline_anomaly. |
| **WARN** | `orders` | `delivered_orders_have_delivery_date` | `8` | `0` | Non-delivered orders legitimately allow NULL delivery dates; delivered ones are audited. |
| **PASS** | `orders` | `raw_fk_check: orders.customer_id -> customers.customer_id` | `0` | `0` | Orphan child rows detected before hard FK exclusion. |
| **PASS** | `order_items` | `raw_fk_check: order_items.order_id -> orders.order_id` | `0` | `0` | Orphan child rows detected before hard FK exclusion. |
| **PASS** | `order_items` | `raw_fk_check: order_items.product_id -> products.product_id` | `0` | `0` | Orphan child rows detected before hard FK exclusion. |
| **PASS** | `order_items` | `raw_fk_check: order_items.seller_id -> sellers.seller_id` | `0` | `0` | Orphan child rows detected before hard FK exclusion. |
| **PASS** | `order_payments` | `raw_fk_check: order_payments.order_id -> orders.order_id` | `0` | `0` | Orphan child rows detected before hard FK exclusion. |
| **PASS** | `order_reviews` | `raw_fk_check: order_reviews.order_id -> orders.order_id` | `0` | `0` | Orphan child rows detected before hard FK exclusion. |
| **WARN** | `customers` | `raw_fk_check: customers.zip_prefix -> geolocation.zip_prefix (soft)` | `279` | `0` | Soft ZIP-prefix gap retained for transparency. |
| **WARN** | `sellers` | `raw_fk_check: sellers.zip_prefix -> geolocation.zip_prefix (soft)` | `7` | `0` | Soft ZIP-prefix gap retained for transparency. |
| **PASS** | `fact_orders` | `reconcile_order_count` | `orders=99441, fact=99441` | `exact match` | fact_orders must have exact 1:1 row grain with cleaned orders. |
| **PASS** | `fact_orders` | `reconcile_items_total` | `items=13591643.70, fact=13591643.70` | `abs diff <= 0.01` | Sum of item prices must match after order-grain aggregation. |
| **PASS** | `fact_orders` | `reconcile_freight_total` | `freight=2251909.54, fact=2251909.54` | `abs diff <= 0.01` | Sum of freight values must match after order-grain aggregation. |
| **PASS** | `fact_orders` | `reconcile_payment_total` | `payments=16008872.12, fact=16008872.12` | `abs diff <= 0.01` | Sum of payment values must match after order-grain aggregation. |

## 6. Methodology Notes

- Original raw CSV files inside data/raw/ were never modified.
- Customer retention & repeat-order sequencing use customer_unique_id (not per-order customer_id).
- order_items, order_payments, and order_reviews were aggregated to order_id grain before joining into fact_orders to prevent financial double-counting.
- Soft ZIP-prefix mismatches against geolocation are reported for transparency and do NOT exclude valid customers or sellers.
