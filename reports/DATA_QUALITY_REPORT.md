# CommerceIQ – Data Quality Audit Report

**Status:** **PENDING REAL-DATA EXECUTION**
**Last Checked:** 2027-01-01
**Raw CSV Files Present in `data/raw/`:** `0` of `9` expected Olist files

> **No Fabricated Statistics:** This file intentionally omits row counts, missing-value percentages, duplicate counts, outlier counts, and reconciliation totals until the real Olist CSV files are placed in `data/raw/` and processed by `python -m src.ingestion.pipeline`. Running the pipeline automatically overwrites `reports/data_quality_report.{md,json}` with verified, computed statistics.

---

## 1. Expected Raw Olist Tables (All Currently Pending)

| # | Expected CSV (`data/raw/`) | Present? | Original Rows | Processed Rows |
|---|---|---|---:|---:|
| 1 | `olist_customers_dataset.csv` | Missing | Pending | Pending |
| 2 | `olist_orders_dataset.csv` | Missing | Pending | Pending |
| 3 | `olist_order_items_dataset.csv` | Missing | Pending | Pending |
| 4 | `olist_order_payments_dataset.csv` | Missing | Pending | Pending |
| 5 | `olist_order_reviews_dataset.csv` | Missing | Pending | Pending |
| 6 | `olist_products_dataset.csv` | Missing | Pending | Pending |
| 7 | `olist_sellers_dataset.csv` | Missing | Pending | Pending |
| 8 | `olist_geolocation_dataset.csv` | Missing | Pending | Pending |
| 9 | `product_category_name_translation.csv` | Missing | Pending | Pending |

---

## 2. Implemented Automated Quality Rules (Audited & Ready)

1. **Schema Verification (`src/ingestion/loader.py`):** Exact required-column checks per CSV before reading; UTF-8 BOM-safe (`utf-8-sig`); ID and ZIP columns forced to `string` to preserve leading zeros.
2. **Missing & Invalid Identifiers:** Rows missing primary keys (`order_id`, `customer_id`, `customer_unique_id`, `product_id`, `seller_id`, `review_id`, `geolocation_zip_code_prefix`) or invalid sequence numbers (`< 1` or non-integer `order_item_id`, `payment_sequential`) are excluded with exact reasons logged.
3. **Duplicate Detection:** Tracks exact row duplicates and business-key duplicates separately across all 9 tables; preserves valid multi-order `review_id` rows via composite PK `(review_id, order_id)`.
4. **Numeric Bounds:** Excludes negative `price`, `freight_value`, and `payment_value` (and invalid non-numeric values coerced to `NaN`); preserves valid zero-value free-shipping/voucher events as informational; enforces `review_score` in `[1, 5]`.
5. **Timestamp & Delivery Rules:** Parses timestamps with `errors="coerce"`, logs unparseable counts, preserves legitimate `NULL` delivery dates on non-delivered orders, and flags timeline inversions via `has_timeline_anomaly` without dropping financial records.
6. **Geolocation Compression:** Removes coordinates outside global bounds and Brazil's bounding box, then aggregates to 1 median `(lat, lng)` row per 5-digit ZIP prefix.
7. **Referential Integrity:** Logs pre-enforcement unmatched FKs for every relationship (including soft ZIP-prefix gaps) and excludes hard orphan child rows before DB load.
8. **Financial & Grain Reconciliation:** Verifies `COUNT(orders) == COUNT(fact_orders)` and exact `<= 0.01` match between transactional totals (`order_items.price`, `freight_value`, `order_payments.payment_value`) and `fact_orders` order-grain totals.
9. **Post-Load DB Check:** Queries `SELECT COUNT(*)` for every loaded PostgreSQL/SQLite table and fails loudly on any mismatch.

---

## 3. Commands to Generate Real Statistics

```powershell
# Download from https://www.kaggle.com/olistbr/brazilian-ecommerce into data/raw/, then:
python -m src.ingestion.pipeline --export-csv
# Output files: reports/data_quality_report.md and reports/data_quality_report.json
```
