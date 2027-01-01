# CommerceIQ – Power BI Desktop Setup & Build Guide

> **Desktop Execution Status (Honest Reporting):** Microsoft Power BI Desktop (`PBIDesktop.exe`) was not detected in standard Program Files paths and cannot be operated interactively inside this headless build environment. **No fake `.pbix` file has been created.** All model specifications, Power Query M scripts, DAX measures, JSON theme, and exact build steps below are ready for you to build an authentic **Power BI Project (`.pbip`)** in free Power BI Desktop on Windows 11.

---

## 1. Prerequisites

- Windows 11 with free **Microsoft Power BI Desktop** (Microsoft Store or official download).
- Either:
  - **PostgreSQL 16** running locally with the CommerceIQ ETL loaded (`python -m src.ingestion.pipeline`) + **Npgsql** driver installed (included in newer Power BI Desktop releases; if prompted, install Npgsql compatible with your Desktop version), **OR**
  - **Exported CSVs** generated via `python -m src.ingestion.pipeline --export-csv` (uses `data/processed/csv/` — zero PostgreSQL driver needed!).

---

## 2. Create a Git-Friendly Power BI Project (PBIP)

1. Open **Power BI Desktop**.
2. Go to **File → Options and settings → Options → Preview features** and enable **Power BI Project (.pbip) save option**.
3. Save the file immediately into `powerbi/CommerceIQ.pbip` (this keeps metadata text-based and clean for Git instead of a giant opaque binary `.pbix`).

---

## 3. Configure Power Query Parameters & Import All Tables

1. Open **Home → Transform data** (Power Query Editor).
2. Create these **5 Parameters** (**Manage Parameters → New Parameter**):
   - `pSourceMode` (`Text`): `"PostgreSQL"` or `"CSV"`
   - `pDbHost` (`Text`): `"localhost"`
   - `pDbPort` (`Decimal/Whole Number`): `5432`
   - `pDbName` (`Text`): `"commerceiq"`
   - `pCsvFolder` (`Text`): full path to `...\CommerceIQ-Business-Analytics\data\processed\csv`
   *(Never put `DB_PASSWORD` into Power Query! When connecting to PostgreSQL, choose **Database** authentication in Power BI Desktop's secure credential dialog.)*
3. For each `.pq` file in `powerbi/power_query/` (`dim_date.pq`, `dim_customer.pq`, `dim_product.pq`, `dim_seller.pq`, `dim_geography.pq`, `fact_orders.pq`, `fact_order_items.pq`, `fact_payments.pq`, `fact_reviews.pq`, `cohort_offsets.pq`):
   - Click **New Source → Blank Query → Advanced Editor**.
   - Paste the exact contents of the `.pq` file and rename the query to match its header comment (`DimDate`, `DimCustomer`, `DimProduct`, `DimSeller`, `DimGeography`, `FactOrders`, `FactOrderItems`, `FactPayments`, `FactReviews`, `CohortOffsets`).
4. Click **Close & Apply**.

---

## 4. Build the Star-Schema Model & Mark Date Table

1. Switch to **Model View**.
2. Verify/create the exact relationships listed in [model_diagram.md](model_diagram.md) — confirm **all are `1:*` Single-direction** and `DimGeography → DimSeller` is set to **Inactive**.
3. Select `DimDate` → **Table tools → Mark as date table → `full_date`**.
4. Hide technical join keys from Report View (`date_key`, `purchase_date_key`, `customer_id`, etc.) to keep the field list clean for business users.

---

## 5. Apply Theme & Load DAX Measures

1. Go to **View → Themes → Browse for themes** → select `powerbi/theme.json`.
2. Create an empty measure container table: **Home → Enter data** → name it `_Measures`, load it.
3. Open `powerbi/dax_measures.dax` and add each measure to `_Measures` (**New measure**), setting the documented number format (`"R$" #,##0.00`, `0.00%`, `#,##0`, `0.00`).
4. Hide the dummy `Column1` in `_Measures` so the icon turns into a clean calculator symbol.

---

## 6. Build the 6 Dashboard Pages

Follow the exact layout, visual mappings, color tokens, and subtitle rules in [dashboard_layout.md](dashboard_layout.md):
1. Executive Overview
2. Sales Performance
3. Customer Segmentation
4. Customer Retention
5. Seller and Logistics Performance
6. Sales Forecasting

Save screenshots of the completed real-data pages into `screenshots/`.

---

## 7. SQL-to-Power-BI KPI Reconciliation Checklist

After loading the real Olist dataset (with all slicers cleared), every Power BI card MUST match the corresponding PostgreSQL query in [03_business_queries_postgres.sql](../sql/03_business_queries_postgres.sql):

| Power BI Measure | SQL Reconciliation Query | Expected Tolerance | Verified? |
|---|---|---|---|
| `[Total GMV]` | `Q01` (`item_gmv`) | `<= 0.01` | `[ ] Pending real build` |
| `[Total Freight Charges]` | `Q01` (`freight_charges`) | `<= 0.01` | `[ ] Pending real build` |
| `[Gross Order Value]` | `Q01` (`gross_order_value`) | `<= 0.01` | `[ ] Pending real build` |
| `[Total Payments]` | `Q01` (`customer_payments`) & `[Total Payments (Payment Grain)]` | `<= 0.01` | `[ ] Pending real build` |
| `[Total Orders]` | `Q01` (`total_orders`) & `Q33` | Exact match | `[ ] Pending real build` |
| `[Average Order Value]` | `Q01` (`aov_item_gmv`) | `<= 0.01` | `[ ] Pending real build` |
| `[Month-over-Month Growth]` | `Q02` (`mom_gmv_growth_pct`) | `<= 0.01 pp` | `[ ] Pending real build` |
| `[Year-over-Year Growth]` | `Q03` (`yoy_gmv_growth_pct`) | `<= 0.01 pp` | `[ ] Pending real build` |
| `[Unique Customers]` | `Q08` (`total_unique_customers`) | Exact match | `[ ] Pending real build` |
| `[Returning Customers]` | `Q08` (`returning_customers`) | Exact match | `[ ] Pending real build` |
| `[Repeat Purchase Rate]` | `Q08` (`repeat_purchase_rate_pct`) | `<= 0.01 pp` | `[ ] Pending real build` |
| `[On-Time Delivery Rate]` | `Q23` (`on_time_delivery_rate_pct`) | `<= 0.01 pp` | `[ ] Pending real build` |
| `[Late Delivery Rate]` | `Q23` (`late_delivery_rate_pct`) | `<= 0.01 pp` | `[ ] Pending real build` |
| `[Cancellation Rate]` | `Q01` (`canceled_or_unavailable_orders / total_orders`) | `<= 0.01 pp` | `[ ] Pending real build` |
| `[Average Delivery Days]` | `Q23` (`avg_delivery_days`) | `<= 0.01` | `[ ] Pending real build` |
| `[Average Review Score]` | `Q27` / `AVG(fact_orders.avg_review_score)` | `<= 0.01` | `[ ] Pending real build` |
| `[Category Sales Contribution]` | `Q05` / `Q29` (`gmv_share_pct`) | `<= 0.01 pp` | `[ ] Pending real build` |
