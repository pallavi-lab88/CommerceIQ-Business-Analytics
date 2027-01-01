# CommerceIQ – Model Cards & Automated BI Documentation

> **Evaluation Status:** Verified real Olist evaluation metrics were generated on `2027-01-01` (`data/processed/`, `99,441` orders). Key findings:
> - **Sales Forecasting (`W-MON`, Train `63` / Val `14` / Test `14`):** `naive_baseline` won validation MAE (`19,832.79`, WAPE `8.50%`), while `hist_gradient_boosting` achieved lowest held-out test MAE (`33,341.48`, WAPE `16.61%`, R² `0.1653`).
> - **K-Means Segmentation (`94,990` unique buyers):** `k=2` achieved highest silhouette (`0.701`), cleanly separating single-order (`96.96%`) vs. repeat buyers (`3.04%`); ARI vs. rule-based RFM = `0.012`.
> - **Delivery Delay Prediction (`order_approved_at`, `96,456` orders):** `logistic_regression` won validation F1 (`0.1960`, ROC-AUC `0.7692`); on test (`6.61%` late), `hist_gradient_boosting` achieved F1 `0.1982` / ROC-AUC `0.7023` vs. `logistic_regression` F1 `0.1790` / recall `0.8568` (both beat majority baseline F1 `0.0`).

---

## 1. Sales Forecasting (`src/forecasting/sales_forecasting.py`)

| Attribute | Detail |
|---|---|
| **Objective** | Forecast near-term Item GMV (`SUM(order_items.price)`, excluding freight; NOT profit/net revenue). |
| **Training Data** | Non-canceled orders aggregated to a continuous weekly (`W-MON`) or daily (`D`) time series from `analytics.fact_orders`. |
| **Missing & Edge Handling** | Reindexes onto a full continuous calendar grid, logs zero-order gaps, and optionally trims incomplete leading/trailing periods (`active_days < 7` for weekly or order count `< 20%` of median). |
| **Features (Leak-Free)** | Lags (`lag_1`, `lag_2`, `lag_4`), shifted rolling mean/std over strictly past observations (`history[:idx]`), calendar (`month`, `quarter`, `week_of_year` or `day_of_week`/`is_weekend`), and cyclical `sin`/`cos` seasonality when series length supports it (`>= 26` weeks / `>= 60` days). |
| **Candidate Models** | 1. Naive baseline (`y_{t-1}`), 2. Seasonal naive baseline (`y_{t-s}`, `s=52` when `n>=60` else `4` weeks / `7` days), 3. `RandomForestRegressor` (`n_jobs=1`, `max_depth=8`), 4. `HistGradientBoostingRegressor` (`max_depth=5`, `lr=0.05`). |
| **Evaluation Method** | Chronological 70% / 15% / 15% train / validation / test split plus expanding-window `TimeSeriesSplit` CV on train+validation. Metrics: `MAE`, `RMSE`, `WAPE` (when `SUM|y| > 0`), and `R²` with plain-English interpretation. |
| **Model Selection Rule** | Lowest **validation MAE** — **baselines are fully eligible to win** if ML models do not outperform them. |
| **Uncertainty Method** | Empirical residual normal approximation from validation residuals scaled by $\sqrt{h}$ for horizon step $h$ (`80%` and `95%` intervals, clipped at `0`). |
| **Limitations** | Does not model promotions, macroeconomics, marketing spend, or seller stockouts. Recursive multi-step forecasts compound early errors. Short histories (~2 years in Olist) limit reliable annual seasonality estimation. |
| **Intended Use** | Directional inventory/capacity planning and portfolio demonstration of leak-free time-series evaluation. Not intended for audited financial reporting. |

---

## 2. K-Means Customer Segmentation (`src/forecasting/customer_segmentation.py`)

| Attribute | Detail |
|---|---|
| **Objective** | Discover unsupervised behavioral customer clusters from RFM variables and compare them against the rule-based 6-segment RFM model. |
| **Training Data** | Customer-level table strictly keyed by `customer_unique_id` (excluding canceled orders by default). |
| **Features & Scaling** | `recency_days`, `log1p(frequency)`, `log1p(monetary_item_gmv)` standardized via `StandardScaler`. Log transform compresses right skew in repeat frequency and spend. |
| **Evaluation Method** | Evaluates `k ∈ {2, 3, 4, 5, 6}` via **silhouette score** (bounded `sample_size=5,000` with fixed seed when `N > 5,000` to keep memory safe on 8 GB RAM) plus inertia. Compares selected clusters to rule-based RFM segments using a cross-tabulation matrix and **Adjusted Rand Index (ARI)**. |
| **Limitations** | Marketplace datasets where most customers buy only once produce sparse frequency variance; if silhouette `< 0.25`, rule-based RFM segments are explicitly recommended as more actionable than K-Means. |
| **Intended Use** | Exploratory customer profiling and retention targeting alongside deterministic RFM segments. |

---

## 3. Delivery Delay Prediction (`src/forecasting/delivery_delay.py`)

| Attribute | Detail |
|---|---|
| **Objective** | Predict whether a completed order will arrive **after** its estimated delivery date (`order_delivered_customer_date > order_estimated_delivery_date`). |
| **Prediction Time** | **`order_approved_at`** (immediately after payment approval, **before** carrier dispatch or delivery). |
| **Training Data** | Eligible completed delivered orders with non-null `order_approved_at`, `order_delivered_customer_date`, and `order_estimated_delivery_date`. |
| **Allowed Features** | `approval_lag_hours`, `estimated_delivery_days_at_approval`, `purchase_month`, `purchase_dayofweek`, `is_weekend`, `items_count`, `unique_products_count`, `unique_sellers_count`, `items_total`, `freight_total`, `freight_to_item_ratio`, `total_weight_g`, `total_volume_cm3`, `max_shipping_limit_days`, `same_state_seller_customer`, `customer_state`, `primary_payment_type`. |
| **Explicitly Excluded (Leakage)** | `order_delivered_carrier_date`, `order_delivered_customer_date`, `delivery_days`, `delivery_delay_days`, `is_delivered_late`, `review_score`, `review_count`, `order_status`. Enforced by runtime assertion and unit test. |
| **Candidate Models** | 1. Majority-class `DummyClassifier` baseline, 2. `LogisticRegression` (`class_weight='balanced'`), 3. `HistGradientBoostingClassifier` (`class_weight='balanced'`). |
| **Feasibility Gate** | Refuses to fit and returns `status='INFEASIBLE'` if fewer than `100` eligible orders exist or fewer than `5` late positives appear in any chronological split. |
| **Evaluation Method** | Chronological 70% / 15% / 15% split ordered by `order_purchase_timestamp`. Reports `precision`, `recall`, `F1-score`, `ROC-AUC`, `PR-AUC`, confusion matrix, and explicit `beats_baseline_on_val_f1` flag. |
| **Limitations** | Carrier congestion, weather, strikes, and real-time traffic are unobserved at payment approval. Class imbalance means accuracy alone is misleading; rely on PR-AUC, F1, precision/recall trade-offs, and honest baseline comparison. |
| **Intended Use** | Pre-dispatch SLA risk flagging for seller/customer ops monitoring (not automated order cancellation). |

---

## 4. Automated Business Insights Engine (`src/insights/generator.py`)

| Attribute | Detail |
|---|---|
| **Architecture** | Deterministic, rule-based Python engine requiring **zero paid LLM APIs**. |
| **Output Contract** | Every insight emits 5 mandatory fields: `metric`, `time_period`, `supporting_value`, `comparison_or_evidence`, `suggested_business_action` (plus `priority`). |
| **Causal Integrity** | Observational relationships (e.g., late deliveries coinciding with lower reviews) use strictly non-causal language (*"is associated with"*, *"coincides with"*). |
| **Limitations** | Rule thresholds are transparent heuristics rather than causal inference models; analysts should verify partial calendar months and seasonal context before taking operational action. |
