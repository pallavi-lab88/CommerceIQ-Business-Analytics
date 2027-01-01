"""Page 8: Business Recommendations & Limitations."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.data_service import FilteredView, render_csv_download, render_empty_state
from app.ui_theme import render_financial_disclaimer, render_page_header
from src.analytics import AnalyticsDataset
from src.insights.generator import generate_executive_insights


def render_business_recommendations(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Render all structured 5-field deterministic insights, evidence, actions & limitations."""
    render_page_header(
        title="Business Recommendations",
        subtitle="Deterministic, evidence-based observations generated from filtered processed data — zero paid LLM APIs.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    if view.fact_orders.empty:
        render_empty_state()
        return

    filtered_ds = AnalyticsDataset(
        tables={
            "dim_customers": dataset["dim_customers"],
            "dim_sellers": view.dim_sellers,
            "dim_products": view.dim_products,
            "dim_date": dataset["dim_date"],
            "orders": dataset["orders"],
            "order_items": view.order_items,
            "order_payments": view.order_payments,
            "order_reviews": view.order_reviews,
            "fact_orders": view.fact_orders,
        },
        data_source=dataset.data_source,
        backend=dataset.backend,
    )
    payload = generate_executive_insights(filtered_ds)
    insights = payload["insights"]

    priority_filter = st.multiselect(
        "Filter by Priority",
        options=["HIGH", "MEDIUM", "LOW"],
        default=["HIGH", "MEDIUM", "LOW"],
    )
    shown = [ins for ins in insights if ins["priority"] in priority_filter]

    if not shown:
        render_empty_state("No insights match the selected priority levels.")
        return

    for idx, ins in enumerate(shown, start=1):
        st.markdown(
            f"""
            <div class="ciq-insight-card">
                <div style="margin-bottom:0.35rem;">
                    <span class="ciq-badge ciq-badge-{ins['priority']}">{ins['priority']}</span>
                    <strong style="font-size:1.02rem;">{idx}. {ins['metric']}</strong>
                    <span style="color:#475569;font-size:0.84rem;"> &nbsp;·&nbsp; Period: {ins['time_period']}</span>
                </div>
                <div style="font-size:0.93rem;margin-bottom:0.25rem;">
                    <strong>Supporting Value:</strong> {ins['supporting_value']}
                </div>
                <div style="font-size:0.9rem;color:#334155;margin-bottom:0.3rem;">
                    <strong>Evidence / Comparison:</strong> {ins['comparison_or_evidence']}
                </div>
                <div style="font-size:0.9rem;color:#0F766E;">
                    <strong>Recommended Action:</strong> {ins['suggested_business_action']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    export_df = pd.DataFrame(shown)
    render_csv_download(export_df, "commerceiq_recommendations.csv", label="Export Recommendations CSV")

    st.markdown("### Data & Analytical Limitations")
    st.markdown(
        """
        - **No Profit / Margin Data:** Olist provides Item GMV, freight charges, and customer payments — it does **not** include product COGS, commissions, refunds, marketing spend, or operating expenses.
        - **Observational Correlation Only:** Relationships such as late deliveries coinciding with lower review scores are observational associations, not controlled causal experiments.
        - **Partial Edge Periods:** The earliest and latest observed calendar months in historical exports may contain fewer than 28–31 days of activity; verify full-month coverage before interpreting MoM swings.
        - **Marketplace Repeat Frequency:** Because most Olist buyers placed a single observed order, customer acquisition trends represent *first observed purchases* rather than verified lifetime first purchases.
        """
    )
    render_financial_disclaimer()
