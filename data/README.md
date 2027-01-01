# Data Directory Guide

> **Strict Data Integrity Policy:** Do NOT commit raw or processed Olist CSV/Parquet files to Git, and do NOT fabricate or substitute synthetic data as real e-commerce records. Synthetic data is allowed **only** inside unit tests (`tests/`) and an explicitly labeled UI Demo Mode.

## Directory Layout

- `data/raw/` — Place the **9 original CSV files** downloaded from the [Olist Brazilian E-Commerce dataset on Kaggle](https://www.kaggle.com/olistbr/brazilian-ecommerce). Ignored by Git.
- `data/processed/` — Cleaned, typed Parquet files generated reproducibly by the ETL pipeline (Phase 2). Ignored by Git.
- `data/sample/` — Reserved for documentation or clearly labeled tiny synthetic fixtures (if needed for demo mode).

## Expected Raw Files (`data/raw/`)

1. `olist_customers_dataset.csv`
2. `olist_geolocation_dataset.csv`
3. `olist_orders_dataset.csv`
4. `olist_order_items_dataset.csv`
5. `olist_order_payments_dataset.csv`
6. `olist_order_reviews_dataset.csv`
7. `olist_products_dataset.csv`
8. `olist_sellers_dataset.csv`
9. `product_category_name_translation.csv`

Exact row counts, date ranges, and null profiles will be recorded in `docs/DATA_DICTIONARY.md` during Phase 1 after inspecting the real downloaded files.
