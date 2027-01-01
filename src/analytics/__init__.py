"""Business analytics KPI modules across all 7 CommerceIQ analytical domains."""

from src.analytics.cohorts import compute_cohort_retention
from src.analytics.customers import (
    compute_customer_geography,
    compute_customer_lifetime_table,
    compute_customer_summary,
    compute_monthly_acquisition_and_retention,
    compute_purchase_frequency_distribution,
)
from src.analytics.data_loader import AnalyticsDataset, load_analytics_dataset
from src.analytics.logistics import (
    compute_cancellation_analysis,
    compute_delivery_by_state,
    compute_logistics_summary,
    compute_satisfaction_by_delivery_outcome,
)
from src.analytics.products import (
    compute_category_performance,
    compute_product_performance,
    get_top_and_bottom_products,
)
from src.analytics.rfm import (
    assign_rfm_segment,
    compute_rfm_scores,
    summarize_rfm_segments,
)
from src.analytics.sales import (
    compute_monthly_sales_trends,
    compute_payment_distribution,
    compute_regional_sales,
    compute_sales_summary,
    compute_top_categories,
)
from src.analytics.sellers import compute_seller_performance

__all__ = [
    "AnalyticsDataset",
    "assign_rfm_segment",
    "compute_cancellation_analysis",
    "compute_category_performance",
    "compute_cohort_retention",
    "compute_customer_geography",
    "compute_customer_lifetime_table",
    "compute_customer_summary",
    "compute_delivery_by_state",
    "compute_logistics_summary",
    "compute_monthly_acquisition_and_retention",
    "compute_monthly_sales_trends",
    "compute_payment_distribution",
    "compute_product_performance",
    "compute_purchase_frequency_distribution",
    "compute_regional_sales",
    "compute_rfm_scores",
    "compute_sales_summary",
    "compute_satisfaction_by_delivery_outcome",
    "compute_seller_performance",
    "compute_top_categories",
    "get_top_and_bottom_products",
    "load_analytics_dataset",
    "summarize_rfm_segments",
]
