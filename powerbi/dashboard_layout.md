# CommerceIQ – Power BI Dashboard Design Specifications (6 Pages)

**Canvas:** 16:9 (`1280 × 720 px`), Theme: [theme.json](theme.json) (Navy `#0F172A`, Indigo `#4F46E5`, Teal `#0D9488`, Surface `#FFFFFF`, Background `#F8FAFC`).

**Shared Header & Slicers (All Pages):**
- Left-aligned Page Title + subtitle pill showing actual historical period (`MIN–MAX DimDate[full_date]`).
- Top-right slicer strip: `DimDate[year_month]`, `DimProduct[category_display]`, `FactOrders[customer_state]`.
- Bottom footer disclaimer: *"Item GMV excludes freight and is NOT company profit or net revenue. Retention uses customer_unique_id."*

---

## Page 1: Executive Overview
- **Top KPI Strip (6 Cards):**
  1. `[Total GMV]` *(Indigo accent)*
  2. `[Total Orders]` *(Navy)*
  3. `[Unique Customers]` *(Teal)*
  4. `[Average Order Value]` *(Indigo)*
  5. `[On-Time Delivery Rate]` *(Teal)*
  6. `[Average Review Score]` *(Navy)*
- **Middle Row (2 Visuals):**
  - Left (60%): Clustered Line Chart — Monthly `[Total GMV]` (Indigo) vs. `[Total Payments]` (Teal) over `DimDate[year_month]`.
  - Right (40%): Horizontal Bar Chart — Top 8 `DimProduct[category_display]` by `[Item GMV (Item Grain)]`.
- **Bottom Row:**
  - Compact Table: Regional snapshot (`FactOrders[customer_state]`, `[Total Orders]`, `[Total GMV]`, `[On-Time Delivery Rate]`, `[Cancellation Rate]`).
  - Dynamic Text Callout box summarizing period note & financial disclaimer.

---

## Page 2: Sales Performance
- **Top KPI Strip (5 Cards):** `[Total GMV]`, `[Total Freight Charges]`, `[Gross Order Value]`, `[Total Payments]`, `[Month-over-Month Growth]` (plus tooltip `[Year-over-Year Growth]`).
- **Visual Grid:**
  - Stacked Column Chart: Monthly `[Total GMV]` + `[Total Freight Charges]` across `DimDate[year_month]`.
  - Line Chart: `[Month-over-Month Growth]` & `[Year-over-Year Growth]` (showing blank where prior year unavailable).
  - Donut Chart: `[Total Payments (Payment Grain)]` by `FactPayments[payment_type]`.
  - Bar/Matrix Visual: `DimProduct[category_display]` with `[Item GMV (Item Grain)]`, `[Category Sales Contribution]`, `[Average Selling Price]`, `[Freight to GMV %]`.
- **Drillthrough / Table:** Product performance table (`DimProduct[product_id]`, `category_display`, `[Total Items Sold]`, `[Item GMV (Item Grain)]`, `[Average Selling Price]`).

---

## Page 3: Customer Segmentation
- **Top KPI Strip (4 Cards):** `[Unique Customers]`, `[Returning Customers]`, `[Repeat Purchase Rate]`, `[New Customers]`.
- **Optional Import:** Load `reports/ml/customer_segmentation_clusters.csv` (or RFM export CSV from Streamlit/Python) to display rule-based RFM segments and K-Means cluster comparison side by side.
- **Visual Grid:**
  - Bar Chart: Customer count by RFM segment (ordered: Champions → Loyal → Potential Loyalists → New → At Risk → Hibernating).
  - Stacked Column Chart: Historical Item GMV share % by RFM segment.
  - Bar Chart: `[Unique Customers]` by `FactOrders[customer_state]`.
  - Detail Matrix: RFM segment averages (Recency days, Frequency, Monetary GMV).

---

## Page 4: Customer Retention
- **Top KPI Strip (3 Cards):** `[Unique Customers]`, `[Returning Customers]`, `[Repeat Purchase Rate]`.
- **Primary Visual (60% height):**
  - **Cohort Retention Matrix Heatmap:**
    - Rows: `FactOrders[cohort_year_month]`
    - Columns: `CohortOffsets[month_offset]` (`0` to `11`)
    - Values: `[Cohort Retention %]`
    - Conditional Formatting: Background gradient `#F8FAFC` → `#99F6E4` → `#0D9488` → `#0F172A`; **leave `BLANK()` cells transparent/uncolored** (never replace with `0%`!).
- **Bottom Visuals:**
  - Stacked Column Chart: Monthly `[New Customers]` vs. `[Returning Customers]`.
  - Bar Chart: Customer count by `FactOrders[customer_order_seq]` (`1`, `2`, `3`, `4+`).

---

## Page 5: Seller and Logistics Performance
- **Top KPI Strip (5 Cards):** `[On-Time Delivery Rate]`, `[Late Delivery Rate]`, `[Average Delivery Days]`, `[Average Delay Days (Late Only)]`, `[Cancellation Rate]`.
- **Visual Grid:**
  - Dual Line Chart: Monthly `[Average Delivery Days]` vs. `AVERAGE(FactOrders[estimated_delivery_days])`.
  - Horizontal Bar Chart: Top 15 `FactOrders[customer_state]` by `[Late Delivery Rate]` (conditional Amber/Coral color scale).
  - Scatter Plot: Sellers (`DimSeller[seller_id]`, filtered `Seller Orders >= 10`) — X = `[Seller On-Time Delivery Rate]`, Y = `[Seller Avg Review Score]`, Bubble Size = `[Seller Orders]`.
  - Sortable Leaderboard Table: `seller_id`, `seller_state`, `[Seller Orders]`, `[Item GMV (Item Grain)]`, `[Seller On-Time Delivery Rate]`, `[Seller Cancellation Rate]`, `[Seller Avg Review Score]`.
- **Explicit Subtitle Note:** *"SLA rates exclude undelivered/canceled orders from denominators."*

---

## Page 6: Sales Forecasting
- **Data Source:** Import generated CSVs from Phase 4 ML pipeline (`reports/ml/sales_forecast_future.csv` and test actual-vs-predicted table from `sales_forecast_metrics.json` — or `reports/demo_ml/` explicitly labeled Demo Mode).
- **Top KPI Strip (4 Cards):** Selected Model Name, Test MAE, Test RMSE, Test WAPE (with R² note in caption — zero hardcoded values!).
- **Primary Visual:**
  - Combo Line + Error Band Chart: Historical Weekly Item GMV (Navy) + Test Predicted (Teal) + Future Forecast (Indigo dashed) + `lower_95` / `upper_95` uncertainty band.
- **Supporting Visuals:**
  - Model Comparison Table: `naive_baseline`, `seasonal_naive_baseline`, `random_forest`, `hist_gradient_boosting` (Validation & Test MAE, RMSE, WAPE, R²).
  - Forecast Table: `period_start`, `forecast_item_gmv`, `lower_80`, `upper_80`, `lower_95`, `upper_95`.
  - Limitations Callout Box: Recursive forecast compounding error, missing promotional/macro regressors, empirical residual interval assumption.
