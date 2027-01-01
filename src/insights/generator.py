"""Deterministic, rule-based Executive Business Insights generator (Module 4).

Every generated insight strictly includes 5 structured fields:
  - metric
  - time_period
  - supporting_value
  - comparison_or_evidence
  - suggested_business_action

Observational correlations are framed carefully ("is associated with",
"coincides with") without asserting causation. Requires NO paid LLM APIs.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.analytics import (
    AnalyticsDataset,
    compute_cancellation_analysis,
    compute_category_performance,
    compute_cohort_retention,
    compute_customer_summary,
    compute_delivery_by_state,
    compute_logistics_summary,
    compute_monthly_sales_trends,
    compute_payment_distribution,
    compute_product_performance,
    compute_regional_sales,
    compute_rfm_scores,
    compute_sales_summary,
    compute_satisfaction_by_delivery_outcome,
    compute_seller_performance,
    load_analytics_dataset,
    summarize_rfm_segments,
)
from src.config import load_settings
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.logging_config import setup_logging
from src.preprocessing.cleaners import clean_all_tables

logger = logging.getLogger(__name__)


def _build_structured_insights(
    sales_summary: dict[str, Any],
    monthly_sales: pd.DataFrame,
    customer_summary: dict[str, Any],
    rfm_summary: pd.DataFrame,
    logistics_summary: dict[str, Any],
    delivery_by_state: pd.DataFrame,
    satisfaction: pd.DataFrame,
    category_perf: pd.DataFrame,
    seller_perf: pd.DataFrame,
    date_range_label: str,
) -> list[dict[str, str]]:
    """Generate deterministic evidence-based insights with all 5 required fields."""
    insights: list[dict[str, str]] = []

    # 1. Sales period-over-period change (latest month with comparable MoM)
    comparable_mom = monthly_sales[monthly_sales["mom_gmv_growth_pct"].notna()]
    if not comparable_mom.empty:
        latest = comparable_mom.iloc[-1]
        pct = float(latest["mom_gmv_growth_pct"])
        direction = "increased" if pct >= 0 else "decreased"
        insights.append(
            {
                "priority": "HIGH" if abs(pct) >= 15.0 else "MEDIUM",
                "metric": "Monthly Item GMV (MoM Change)",
                "time_period": str(latest["year_month"]),
                "supporting_value": f"{latest['item_gmv']:,.2f} ({pct:+.2f}% MoM)",
                "comparison_or_evidence": (
                    f"Item GMV {direction} by {abs(pct):.2f}% compared with the preceding consecutive "
                    f"month across {int(latest['total_orders']):,} orders. "
                    "(Check whether the final month is a partial calendar month before acting.)"
                ),
                "suggested_business_action": (
                    "Investigate category-level order volume and marketing calendar changes for the "
                    "observed month; confirm full-month completeness before adjusting inventory targets."
                ),
            }
        )

    # 2. Category GMV share & Pareto concentration
    if not category_perf.empty:
        top_cat = category_perf.iloc[0]
        class_a_count = int((category_perf["pareto_class"] == "A (Top 80%)").sum())
        high_freight = category_perf.sort_values("freight_to_gmv_pct", ascending=False).iloc[0]
        insights.append(
            {
                "priority": "MEDIUM",
                "metric": "Category Item GMV Share (Pareto Concentration)",
                "time_period": date_range_label,
                "supporting_value": (
                    f"{top_cat['category_name_en']}: {top_cat['item_gmv']:,.2f} "
                    f"({top_cat['gmv_share_pct']:.2f}% share)"
                ),
                "comparison_or_evidence": (
                    f"{class_a_count} of {len(category_perf)} categories account for ~80% of Item GMV. "
                    f"By comparison, '{high_freight['category_name_en']}' shows the highest "
                    f"freight-to-GMV ratio at {high_freight['freight_to_gmv_pct']:.2f}%."
                ),
                "suggested_business_action": (
                    "Prioritize catalog depth and seller SLA tracking in Pareto Class A categories, "
                    "and evaluate shipping bundles or regional fulfillment options for high freight-ratio categories."
                ),
            }
        )

    # 3. Delivery delays associated with lower customer reviews (non-causal wording)
    late_rate = float(logistics_summary["late_delivery_rate_pct"])
    on_time = satisfaction[satisfaction["delivery_outcome"] == "Delivered On Time"]
    late_out = satisfaction[satisfaction["delivery_outcome"] == "Delivered Late"]
    if not on_time.empty and not late_out.empty:
        ot_rev = on_time.iloc[0]["avg_review_score"]
        lt_rev = late_out.iloc[0]["avg_review_score"]
        rev_evidence = (
            f"Average review score is {ot_rev:.2f} for on-time delivered orders versus {lt_rev:.2f} "
            f"for late delivered orders — delivery delays are associated with lower review scores "
            "(observational correlation; does not establish sole causation)."
        )
    else:
        rev_evidence = (
            f"{logistics_summary['late_delivered_orders']:,} of "
            f"{logistics_summary['eligible_delivered_orders']:,} eligible delivered orders arrived late."
        )

    state_clause = ""
    if not delivery_by_state.empty:
        worst = delivery_by_state.iloc[0]
        state_clause = (
            f" Highest observed delay rate is state {worst['customer_state']} at "
            f"{worst['late_delivery_rate_pct']:.2f}% ({int(worst['eligible_delivered_orders']):,} eligible orders)."
        )

    insights.append(
        {
            "priority": "HIGH" if late_rate >= 5.0 else "MEDIUM",
            "metric": "Late Delivery Rate & Review Score Association",
            "time_period": date_range_label,
            "supporting_value": f"{late_rate:.2f}% late ({logistics_summary['late_delivered_orders']:,} / {logistics_summary['eligible_delivered_orders']:,} eligible delivered)",
            "comparison_or_evidence": rev_evidence + state_clause,
            "suggested_business_action": (
                "Audit carrier transit times and seller dispatch windows in high-delay states, "
                "and test more conservative estimated delivery dates where late arrivals frequently coincide with low ratings."
            ),
        }
    )

    # 4. Customer repeat purchase rate & low-repeat segments
    repeat_rate = float(customer_summary["repeat_purchase_rate_pct"])
    insights.append(
        {
            "priority": "HIGH" if repeat_rate < 10.0 else "MEDIUM",
            "metric": "Repeat Purchase Rate (customer_unique_id)",
            "time_period": date_range_label,
            "supporting_value": f"{repeat_rate:.2f}% ({customer_summary['returning_customers']:,} / {customer_summary['total_unique_customers']:,} unique buyers)",
            "comparison_or_evidence": (
                f"Average historical orders per unique buyer is {customer_summary['avg_orders_per_customer']:.4f}; "
                "the majority of observed buyers placed only a single order during the tracked window."
            ),
            "suggested_business_action": (
                "Test post-delivery follow-up campaigns and targeted second-order incentives "
                "for high-monetary first-time buyers ('Potential Loyalists' and 'New Customers' segments)."
            ),
        }
    )

    # 5. At-risk & Hibernating RFM segment concentration
    if not rfm_summary.empty:
        low_rec = rfm_summary[rfm_summary["segment"].isin(["At Risk", "Hibernating Customers"])]
        if not low_rec.empty:
            cust_share = float(low_rec["customer_share_pct"].sum())
            gmv_share = float(low_rec["gmv_share_pct"].sum())
            avg_freq = float(
                (low_rec["avg_frequency"] * low_rec["customer_count"]).sum()
                / max(int(low_rec["customer_count"].sum()), 1)
            )
            insights.append(
                {
                    "priority": "MEDIUM",
                    "metric": "At-Risk & Hibernating RFM Segments",
                    "time_period": date_range_label,
                    "supporting_value": f"{cust_share:.2f}% of customers ({gmv_share:.2f}% of historical Item GMV)",
                    "comparison_or_evidence": (
                        f"These lower-recency segments average {avg_freq:.2f} orders per customer, "
                        "indicating low repeat activity within the observed window."
                    ),
                    "suggested_business_action": (
                        "Run controlled win-back experiments focused on higher-spend 'At Risk' buyers "
                        "and measure incremental return rate before expanding discounts to hibernating cohorts."
                    ),
                }
            )

    # 6. Order cancellations & unavailability
    cancel_rate = float(logistics_summary["cancellation_plus_unavailable_rate_pct"])
    insights.append(
        {
            "priority": "HIGH" if cancel_rate >= 3.0 else "LOW",
            "metric": "Order Cancellation & Unavailability Rate",
            "time_period": date_range_label,
            "supporting_value": f"{cancel_rate:.2f}% ({logistics_summary['canceled_orders']:,} canceled, {logistics_summary['unavailable_orders']:,} unavailable)",
            "comparison_or_evidence": (
                f"Computed across {sales_summary['total_orders']:,} total orders; "
                "undelivered orders are tracked separately from delivered SLA late-rate calculations."
            ),
            "suggested_business_action": (
                "Monitor stock-sync delays among sellers with elevated unavailability counts "
                "and review cancellation reasons prior to checkout fulfillment handoff."
            ),
        }
    )

    # 7. Seller ecosystem concentration
    if not seller_perf.empty:
        total_gmv = float(seller_perf["item_gmv"].sum())
        top10_share = (
            100.0 * float(seller_perf.head(10)["item_gmv"].sum()) / total_gmv if total_gmv > 0 else 0.0
        )
        top_seller = seller_perf.iloc[0]
        insights.append(
            {
                "priority": "LOW",
                "metric": "Top-10 Seller GMV Concentration",
                "time_period": date_range_label,
                "supporting_value": f"{top10_share:.2f}% of Item GMV across {len(seller_perf):,} active sellers",
                "comparison_or_evidence": (
                    f"Largest observed seller ({top_seller['seller_id']}) processed "
                    f"{int(top_seller['total_orders']):,} orders using anti-fan-out order-seller aggregation."
                ),
                "suggested_business_action": (
                    "Adopt tiered seller scorecards tracking on-time delivery %, cancellation %, "
                    "and average review score (separating multi-seller orders)."
                ),
            }
        )

    return insights


def generate_executive_insights(dataset: AnalyticsDataset) -> dict[str, Any]:
    """Run all 7 analytics modules and emit structured evidence-based insights."""
    fact_orders = dataset["fact_orders"]
    order_items = dataset["order_items"]
    order_payments = dataset["order_payments"]
    products = dataset["dim_products"]
    sellers = dataset["dim_sellers"]

    sales_summary = compute_sales_summary(fact_orders)
    monthly_sales = compute_monthly_sales_trends(fact_orders)
    regional_sales = compute_regional_sales(fact_orders)
    payments = compute_payment_distribution(order_payments)

    customer_summary = compute_customer_summary(fact_orders)
    rfm_df, as_of_date = compute_rfm_scores(fact_orders)
    rfm_summary = summarize_rfm_segments(rfm_df)

    _, cohort_matrix = compute_cohort_retention(fact_orders)
    m1_avg_retention = (
        round(float(cohort_matrix[1].dropna().mean()), 2)
        if not cohort_matrix.empty and 1 in cohort_matrix.columns and cohort_matrix[1].notna().any()
        else None
    )

    seller_perf = compute_seller_performance(order_items, sellers, fact_orders)
    logistics_summary = compute_logistics_summary(fact_orders)
    delivery_by_state = compute_delivery_by_state(fact_orders)
    cancellations = compute_cancellation_analysis(fact_orders)
    satisfaction = compute_satisfaction_by_delivery_outcome(fact_orders)

    category_perf = compute_category_performance(order_items, products, fact_orders)
    product_perf = compute_product_performance(order_items, products, fact_orders)

    date_min = (
        str(fact_orders["order_purchase_timestamp"].min().date())
        if not fact_orders.empty and fact_orders["order_purchase_timestamp"].notna().any()
        else "N/A"
    )
    date_max = (
        str(fact_orders["order_purchase_timestamp"].max().date())
        if not fact_orders.empty and fact_orders["order_purchase_timestamp"].notna().any()
        else "N/A"
    )
    date_range_label = f"{date_min} to {date_max}"

    structured_insights = _build_structured_insights(
        sales_summary=sales_summary,
        monthly_sales=monthly_sales,
        customer_summary=customer_summary,
        rfm_summary=rfm_summary,
        logistics_summary=logistics_summary,
        delivery_by_state=delivery_by_state,
        satisfaction=satisfaction,
        category_perf=category_perf,
        seller_perf=seller_perf,
        date_range_label=date_range_label,
    )

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_source": dataset.data_source,
        "backend": dataset.backend,
        "observed_date_range": {"start": date_min, "end": date_max},
        "rfm_reference_date": str(as_of_date.date()),
        "financial_disclaimer": (
            "Item GMV (SUM of product prices), Freight Charges, Gross Order Value (Items + Freight), "
            "and Customer Payments are reported separately. GMV is NOT company profit or net revenue "
            "because the Olist dataset does not include COGS, commissions, refunds, marketing, or operating costs."
        ),
        "sales_summary": sales_summary,
        "customer_summary": customer_summary,
        "cohort_month1_avg_retention_pct": m1_avg_retention,
        "logistics_summary": logistics_summary,
        "top_categories": category_perf.head(5).to_dict(orient="records"),
        "top_states": regional_sales.head(5).to_dict(orient="records"),
        "payment_distribution": payments.to_dict(orient="records"),
        "rfm_segments": rfm_summary.to_dict(orient="records"),
        "worst_delivery_states": delivery_by_state.head(5).to_dict(orient="records"),
        "satisfaction_by_outcome": satisfaction.to_dict(orient="records"),
        "monthly_sales_months_count": int(len(monthly_sales)),
        "active_sellers_count": int(len(seller_perf)),
        "active_products_count": int(len(product_perf)),
        "peak_cancellation_month": (
            cancellations["by_month"].sort_values("combined_loss_rate_pct", ascending=False).iloc[0].to_dict()
            if not cancellations["by_month"].empty
            else None
        ),
        "insights": structured_insights,
        # Backwards-compatible alias for downstream readers
        "recommendations": structured_insights,
    }


def render_insights_markdown(payload: dict[str, Any]) -> str:
    """Format executive insights payload into a polished Markdown report."""
    s = payload["sales_summary"]
    c = payload["customer_summary"]
    lg = payload["logistics_summary"]
    dr = payload["observed_date_range"]

    banner = (
        "\n> **SYNTHETIC DEMO NOTICE:** Generated from clearly labeled synthetic demo records — "
        "NOT real Olist business results.\n"
        if payload["data_source"] == DEMO_SOURCE_LABEL
        else ""
    )

    lines = [
        "# CommerceIQ – Executive Business Insights Report",
        banner,
        f"- **Generated (UTC):** `{payload['generated_at_utc']}`",
        f"- **Data Source:** `{payload['data_source']}` (backend: `{payload['backend']}`)",
        f"- **Observed Order Window:** `{dr['start']}` to `{dr['end']}`",
        f"- **RFM Reference Date:** `{payload['rfm_reference_date']}`",
        "",
        f"> **Financial Disclaimer:** {payload['financial_disclaimer']}",
        "",
        "---",
        "",
        "## 1. Headline Sales Snapshot",
        "",
        "| Metric | Computed Value |",
        "|---|---:|",
        f"| Total Orders | {s['total_orders']:,} |",
        f"| Delivered Orders | {s['delivered_orders']:,} |",
        f"| Canceled / Unavailable Orders | {s['canceled_or_unavailable_orders']:,} |",
        f"| Item GMV (Excl. Freight) | {s['item_gmv']:,.2f} |",
        f"| Freight Charges | {s['freight_charges']:,.2f} ({s['freight_share_of_gross_pct']:.2f}% of gross) |",
        f"| Gross Order Value (Items + Freight) | {s['gross_order_value']:,.2f} |",
        f"| Customer Payments | {s['customer_payments']:,.2f} |",
        f"| Payment − Gross Difference | {s['payment_minus_gross_diff']:,.2f} |",
        f"| Average Order Value (Item GMV) | {s['aov_item_gmv']:,.2f} |",
        f"| Average Order Value (Gross Value) | {s['aov_gross_order_value']:,.2f} |",
        "",
        "## 2. Customer Retention & RFM Highlights",
        "",
        f"- **Total Unique Customers (`customer_unique_id`):** {c['total_unique_customers']:,}",
        f"- **Returning Customers (2+ orders):** {c['returning_customers']:,} ({c['repeat_purchase_rate_pct']:.2f}%)",
        f"- **Avg Orders per Customer:** {c['avg_orders_per_customer']:.4f}",
        f"- **Avg Historical Item GMV / Customer:** {c['avg_lifetime_item_gmv']:,.2f} (median: {c['median_lifetime_item_gmv']:,.2f})",
        f"- **Avg Observable Month-1 Cohort Retention:** `{payload['cohort_month1_avg_retention_pct']}%`"
        if payload["cohort_month1_avg_retention_pct"] is not None
        else "- **Avg Observable Month-1 Cohort Retention:** `N/A (insufficient observable window)`",
        "",
        "| RFM Segment | Customers | Share % | Avg Recency (d) | Avg Freq | Total Item GMV | GMV Share % |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for seg in payload["rfm_segments"]:
        lines.append(
            f"| {seg['segment']} | {seg['customer_count']:,} | {seg['customer_share_pct']:.2f}% | "
            f"{seg['avg_recency_days']:.1f} | {seg['avg_frequency']:.2f} | "
            f"{seg['total_monetary_item_gmv']:,.2f} | {seg['gmv_share_pct']:.2f}% |"
        )

    lines.extend(
        [
            "",
            "## 3. Logistics SLA & Customer Satisfaction",
            "",
            f"- **Eligible Delivered Orders (SLA Denominator):** {lg['eligible_delivered_orders']:,} "
            f"*(undelivered excluded: {lg['undelivered_excluded_from_sla']:,})*",
            f"- **On-Time Delivery Rate:** {lg['on_time_delivery_rate_pct']:.2f}% ({lg['on_time_delivered_orders']:,} orders)",
            f"- **Late Delivery Rate:** {lg['late_delivery_rate_pct']:.2f}% ({lg['late_delivered_orders']:,} orders)",
            f"- **Avg / Median Delivery Duration:** {lg['avg_delivery_days']:.2f} / {lg['median_delivery_days']:.2f} days",
            f"- **Avg Delay (Late Orders Only):** {lg['avg_delay_days_late_only']:.2f} days",
            f"- **Canceled + Unavailable Rate:** {lg['cancellation_plus_unavailable_rate_pct']:.2f}% "
            f"({lg['canceled_orders']:,} canceled, {lg['unavailable_orders']:,} unavailable)",
            "",
            "| Delivery Outcome | Orders | Reviewed | Avg Review | Low Score (1–2) % | 5-Star % |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for row in payload["satisfaction_by_outcome"]:
        avg_rev = f"{row['avg_review_score']:.2f}" if pd.notna(row["avg_review_score"]) else "N/A"
        low_pct = f"{row['low_score_pct']:.2f}%" if pd.notna(row["low_score_pct"]) else "N/A"
        five_pct = f"{row['five_star_pct']:.2f}%" if pd.notna(row["five_star_pct"]) else "N/A"
        lines.append(
            f"| {row['delivery_outcome']} | {row['total_orders']:,} | {row['reviewed_orders']:,} | "
            f"{avg_rev} | {low_pct} | {five_pct} |"
        )

    lines.extend(["", "## 4. Structured Evidence-Based Insights", ""])
    for idx, ins in enumerate(payload["insights"], start=1):
        lines.append(f"### {idx}. [{ins['priority']}] {ins['metric']}")
        lines.append(f"- **Time Period:** {ins['time_period']}")
        lines.append(f"- **Supporting Value:** {ins['supporting_value']}")
        lines.append(f"- **Comparison / Evidence:** {ins['comparison_or_evidence']}")
        lines.append(f"- **Suggested Business Action:** {ins['suggested_business_action']}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def write_insights_reports(
    payload: dict[str, Any],
    reports_dir: Path,
    filename_prefix: str = "executive_insights_report",
) -> tuple[Path, Path]:
    """Persist JSON and Markdown executive insights reports."""
    reports_dir.mkdir(parents=True, exist_ok=True)
    json_path = reports_dir / f"{filename_prefix}.json"
    md_path = reports_dir / f"{filename_prefix}.md"
    json_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    md_path.write_text(render_insights_markdown(payload), encoding="utf-8")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate CommerceIQ Executive Business Insights Report.")
    parser.add_argument(
        "--source",
        choices=("auto", "postgres", "sqlite", "parquet", "demo"),
        default="auto",
        help="Backend source to analyze ('demo' uses clearly labeled synthetic records).",
    )
    args = parser.parse_args(argv)

    settings = load_settings()
    settings.ensure_directories()
    setup_logging(log_level=settings.log_level, log_dir=settings.logs_dir)

    if args.source == "demo":
        logger.warning("Generating insights from SYNTHETIC_DEMO data (NOT real Olist records).")
        bundle = clean_all_tables(generate_synthetic_olist_tables(seed=settings.random_seed))
        dataset = AnalyticsDataset(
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
            backend="in_memory_demo",
        )
        prefix = "demo_executive_insights_report"
    else:
        dataset = load_analytics_dataset(source=args.source, settings=settings)
        prefix = (
            "demo_executive_insights_report"
            if dataset.data_source == DEMO_SOURCE_LABEL
            else "executive_insights_report"
        )

    payload = generate_executive_insights(dataset)
    json_path, md_path = write_insights_reports(payload, settings.reports_dir, filename_prefix=prefix)
    logger.info("Executive Insights Report written to %s and %s", md_path, json_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
