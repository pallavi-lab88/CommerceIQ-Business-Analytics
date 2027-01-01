"""Automated unit tests for CommerceIQ analytics modules, insights engine & SQL library.

All test data in this file consists of clearly labeled SYNTHETIC fixtures.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from src.analytics import (
    AnalyticsDataset,
    assign_rfm_segment,
    compute_cancellation_analysis,
    compute_category_performance,
    compute_cohort_retention,
    compute_customer_summary,
    compute_delivery_by_state,
    compute_logistics_summary,
    compute_monthly_sales_trends,
    compute_product_performance,
    compute_rfm_scores,
    compute_sales_summary,
    compute_seller_performance,
    summarize_rfm_segments,
)
from src.config import PROJECT_ROOT
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.insights.generator import generate_executive_insights, write_insights_reports
from src.preprocessing.cleaners import clean_all_tables


def _make_demo_dataset(n_orders: int = 40, seed: int = 42) -> AnalyticsDataset:
    bundle = clean_all_tables(generate_synthetic_olist_tables(n_orders=n_orders, seed=seed))
    return AnalyticsDataset(
        tables={
            "dim_customers": bundle.tables["customers"],
            "dim_sellers": bundle.tables["sellers"],
            "dim_products": bundle.tables["products"],
            "dim_date": bundle.tables["dim_date"],
            "orders": bundle.tables["orders"],
            "order_items": bundle.tables["order_items"],
            "order_payments": bundle.tables["order_payments"],
            "order_reviews": bundle.tables["order_reviews"],
            "fact_orders": bundle.tables["fact_orders"],
        },
        data_source=DEMO_SOURCE_LABEL,
        backend="synthetic_unit_test",
    )


def test_sales_yoy_only_computed_for_comparable_periods() -> None:
    fact = pd.DataFrame(
        [
            {
                "order_id": "O1",
                "customer_unique_id": "U1",
                "purchase_year_month": "2017-03",
                "items_total": 100.0,
                "freight_total": 10.0,
                "gross_order_value": 110.0,
                "payment_total": 110.0,
                "is_delivered": True,
                "is_canceled": False,
            },
            {
                "order_id": "O2",
                "customer_unique_id": "U2",
                "purchase_year_month": "2017-04",
                "items_total": 200.0,
                "freight_total": 20.0,
                "gross_order_value": 220.0,
                "payment_total": 215.0,
                "is_delivered": True,
                "is_canceled": False,
            },
            {
                # Exact YoY match for 2017-03 (gap months missing -> MoM must be NaN!)
                "order_id": "O3",
                "customer_unique_id": "U1",
                "purchase_year_month": "2018-03",
                "items_total": 150.0,
                "freight_total": 15.0,
                "gross_order_value": 165.0,
                "payment_total": 165.0,
                "is_delivered": True,
                "is_canceled": False,
            },
        ]
    )

    summary = compute_sales_summary(fact)
    assert summary["item_gmv"] == pytest.approx(450.0)
    assert summary["freight_charges"] == pytest.approx(45.0)
    assert summary["gross_order_value"] == pytest.approx(495.0)
    assert summary["customer_payments"] == pytest.approx(490.0)
    assert summary["payment_minus_gross_diff"] == pytest.approx(-5.0)

    monthly = compute_monthly_sales_trends(fact).set_index("year_month")
    assert pd.isna(monthly.loc["2017-03", "yoy_gmv_growth_pct"])
    assert pd.isna(monthly.loc["2017-04", "yoy_gmv_growth_pct"])
    assert monthly.loc["2017-04", "mom_gmv_growth_pct"] == pytest.approx(100.0)
    assert pd.isna(monthly.loc["2018-03", "mom_gmv_growth_pct"])  # 2018-02 absent
    assert monthly.loc["2018-03", "yoy_gmv_growth_pct"] == pytest.approx(50.0)


def test_customer_metrics_use_customer_unique_id() -> None:
    fact = pd.DataFrame(
        [
            {
                "order_id": "O1",
                "customer_id": "C1",
                "customer_unique_id": "PERSON_A",
                "items_total": 100.0,
                "payment_total": 110.0,
            },
            {
                "order_id": "O2",
                "customer_id": "C2",
                "customer_unique_id": "PERSON_A",
                "items_total": 50.0,
                "payment_total": 60.0,
            },
            {
                "order_id": "O3",
                "customer_id": "C3",
                "customer_unique_id": "PERSON_B",
                "items_total": 80.0,
                "payment_total": 90.0,
            },
        ]
    )
    summary = compute_customer_summary(fact)
    assert summary["total_unique_customers"] == 2
    assert summary["returning_customers"] == 1
    assert summary["repeat_purchase_rate_pct"] == pytest.approx(50.0)


def test_rfm_segments_all_reachable_and_tie_safe() -> None:
    assert assign_rfm_segment(5, 3, 5) == "Champions"
    assert assign_rfm_segment(3, 3, 2) == "Loyal Customers"
    assert assign_rfm_segment(4, 2, 2) == "Potential Loyalists"
    assert assign_rfm_segment(4, 1, 2) == "New Customers"
    assert assign_rfm_segment(2, 1, 2) == "At Risk"
    assert assign_rfm_segment(1, 1, 1) == "Hibernating Customers"

    ds = _make_demo_dataset(n_orders=30, seed=11)
    rfm_df, _ = compute_rfm_scores(ds["fact_orders"])
    assert rfm_df["customer_unique_id"].is_unique
    summary = summarize_rfm_segments(rfm_df)
    assert summary["customer_count"].sum() == len(rfm_df)


def test_cohort_future_unobservable_periods_are_nan_not_zero() -> None:
    fact = pd.DataFrame(
        [
            {
                "customer_unique_id": "U1",
                "cohort_year_month": "2018-01",
                "purchase_year_month": "2018-01",
            },
            {
                "customer_unique_id": "U1",
                "cohort_year_month": "2018-01",
                "purchase_year_month": "2018-02",
            },
            {
                "customer_unique_id": "U2",
                "cohort_year_month": "2018-02",
                "purchase_year_month": "2018-02",
            },
            {
                "customer_unique_id": "U3",
                "cohort_year_month": "2018-03",
                "purchase_year_month": "2018-03",
            },
        ]
    )
    long_df, matrix = compute_cohort_retention(fact)
    assert matrix.loc["2018-01", 0] == pytest.approx(100.0)
    assert matrix.loc["2018-01", 1] == pytest.approx(100.0)
    assert matrix.loc["2018-01", 2] == pytest.approx(0.0)  # observable period with 0 returns
    # 2018-03 cohort only has offset 0 observable; offsets 1 and 2 are future -> MUST be NaN!
    assert pd.isna(matrix.loc["2018-03", 1])
    assert pd.isna(matrix.loc["2018-03", 2])
    assert not bool(
        long_df.loc[
            (long_df["cohort_year_month"] == "2018-03")
            & (long_df["months_since_acquisition"] == 1),
            "is_observable",
        ].iloc[0]
    )


def test_logistics_excludes_undelivered_from_late_denominator() -> None:
    fact = pd.DataFrame(
        [
            {
                "order_id": "O_ONTIME",
                "order_status": "delivered",
                "customer_state": "SP",
                "purchase_year_month": "2018-01",
                "is_delivered": True,
                "is_canceled": False,
                "is_delivered_late": False,
                "order_delivered_customer_date": pd.Timestamp("2018-01-10"),
                "order_estimated_delivery_date": pd.Timestamp("2018-01-15"),
                "delivery_days": 5.0,
                "estimated_delivery_days": 10.0,
                "delivery_delay_days": -5.0,
                "items_total": 100.0,
                "latest_review_score": 5,
                "avg_review_score": 5.0,
            },
            {
                "order_id": "O_LATE",
                "order_status": "delivered",
                "customer_state": "SP",
                "purchase_year_month": "2018-01",
                "is_delivered": True,
                "is_canceled": False,
                "is_delivered_late": True,
                "order_delivered_customer_date": pd.Timestamp("2018-01-20"),
                "order_estimated_delivery_date": pd.Timestamp("2018-01-15"),
                "delivery_days": 15.0,
                "estimated_delivery_days": 10.0,
                "delivery_delay_days": 5.0,
                "items_total": 80.0,
                "latest_review_score": 1,
                "avg_review_score": 1.0,
            },
            {
                "order_id": "O_SHIPPED",
                "order_status": "shipped",
                "customer_state": "SP",
                "purchase_year_month": "2018-01",
                "is_delivered": False,
                "is_canceled": False,
                "is_delivered_late": pd.NA,
                "order_delivered_customer_date": pd.NaT,
                "order_estimated_delivery_date": pd.Timestamp("2018-01-15"),
                "delivery_days": float("nan"),
                "estimated_delivery_days": 10.0,
                "delivery_delay_days": float("nan"),
                "items_total": 60.0,
                "latest_review_score": pd.NA,
                "avg_review_score": float("nan"),
            },
            {
                "order_id": "O_CANCELED",
                "order_status": "canceled",
                "customer_state": "SP",
                "purchase_year_month": "2018-01",
                "is_delivered": False,
                "is_canceled": True,
                "is_delivered_late": pd.NA,
                "order_delivered_customer_date": pd.NaT,
                "order_estimated_delivery_date": pd.Timestamp("2018-01-15"),
                "delivery_days": float("nan"),
                "estimated_delivery_days": 10.0,
                "delivery_delay_days": float("nan"),
                "items_total": 40.0,
                "latest_review_score": pd.NA,
                "avg_review_score": float("nan"),
            },
        ]
    )

    summary = compute_logistics_summary(fact)
    assert summary["total_orders"] == 4
    assert summary["eligible_delivered_orders"] == 2
    assert summary["undelivered_excluded_from_sla"] == 2
    assert summary["on_time_delivery_rate_pct"] == pytest.approx(50.0)
    assert summary["late_delivery_rate_pct"] == pytest.approx(50.0)
    assert summary["avg_delay_days_late_only"] == pytest.approx(5.0)
    assert summary["cancellation_plus_unavailable_rate_pct"] == pytest.approx(25.0)

    state_df = compute_delivery_by_state(fact)
    assert int(state_df.iloc[0]["eligible_delivered_orders"]) == 2
    cancels = compute_cancellation_analysis(fact)
    assert int(cancels["by_month"].iloc[0]["canceled_orders"]) == 1


def test_seller_multi_seller_order_not_double_counted_and_pareto() -> None:
    ds = _make_demo_dataset(n_orders=40, seed=5)
    sellers = compute_seller_performance(
        ds["order_items"], ds["dim_sellers"], ds["fact_orders"], min_orders_for_review_rank=1
    )
    assert sellers["item_gmv"].sum() == pytest.approx(ds["order_items"]["price"].sum(), abs=0.02)

    cats = compute_category_performance(ds["order_items"], ds["dim_products"], ds["fact_orders"])
    assert cats["cumulative_gmv_pct"].iloc[-1] == pytest.approx(100.0, abs=0.1)
    assert "A (Top 80%)" in set(cats["pareto_class"])

    prods = compute_product_performance(ds["order_items"], ds["dim_products"], ds["fact_orders"])
    assert prods["item_gmv"].sum() == pytest.approx(ds["order_items"]["price"].sum(), abs=0.02)


def test_insights_generator_writes_markdown_and_json_with_disclaimer(tmp_path: Path) -> None:
    ds = _make_demo_dataset(n_orders=35, seed=9)
    payload = generate_executive_insights(ds)
    json_path, md_path = write_insights_reports(payload, tmp_path, "demo_insights")

    assert json_path.is_file()
    assert md_path.is_file()
    md = md_path.read_text(encoding="utf-8")
    assert "GMV is NOT company profit or net revenue" in md
    assert "SYNTHETIC DEMO NOTICE" in md
    assert len(payload["recommendations"]) >= 4


def test_sql_business_query_library_has_30_plus_queries_and_required_features() -> None:
    sql_path = PROJECT_ROOT / "sql" / "03_business_queries_postgres.sql"
    assert sql_path.is_file()
    sql_text = sql_path.read_text(encoding="utf-8")

    query_ids = re.findall(r"--\s*Q(\d{2}):", sql_text)
    assert len(query_ids) >= 30, f"Expected >= 30 queries, found {len(query_ids)}"

    required_tokens = [
        "INNER JOIN",
        "LEFT JOIN",
        "WITH ",
        "ROW_NUMBER()",
        "RANK()",
        "DENSE_RANK()",
        "LAG(",
        "LEAD(",
        "OVER (",
        "CASE WHEN",
        "FILTER (WHERE",
        "DATE_TRUNC(",
        "EXTRACT(",
        "analytics.vw_",
        "SUM(",
        "EXISTS (",
    ]
    for token in required_tokens:
        assert token in sql_text, f"Required SQL feature missing: {token}"
