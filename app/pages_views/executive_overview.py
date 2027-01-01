"""Page 1: Executive Overview."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from app.data_service import FilteredView, render_empty_state
from app.ui_theme import (
    INDIGO,
    NAVY,
    TEAL,
    render_financial_disclaimer,
    render_kpi_card,
    render_page_header,
    style_plotly_fig,
)
from src.analytics import (
    AnalyticsDataset,
    compute_customer_summary,
    compute_logistics_summary,
    compute_monthly_sales_trends,
    compute_sales_summary,
    compute_top_categories,
)
from src.insights.generator import generate_executive_insights


def render_executive_overview(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Render Executive Overview KPIs, sales trend, category chart, and key insights."""
    render_page_header(
        title="Executive Overview",
        subtitle="Real-time snapshot across sales, customers, delivery SLA, satisfaction, and automated findings.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    if view.fact_orders.empty:
        render_empty_state()
        return

    with st.spinner("Computing executive KPIs..."):
        sales = compute_sales_summary(view.fact_orders)
        cust = compute_customer_summary(view.fact_orders)
        logistics = compute_logistics_summary(view.fact_orders)
        avg_review_series = view.fact_orders["avg_review_score"].dropna()
        avg_review = float(avg_review_series.mean()) if not avg_review_series.empty else None

    # KPI Row 1
    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card(
            "Total Item GMV",
            f"R$ {sales['item_gmv']:,.2f}",
            f"Freight: R$ {sales['freight_charges']:,.2f} | Payments: R$ {sales['customer_payments']:,.2f}",
            accent="indigo",
        )
    with c2:
        render_kpi_card(
            "Total Orders",
            f"{sales['total_orders']:,}",
            f"Delivered: {sales['delivered_orders']:,} | Lost: {sales['canceled_or_unavailable_orders']:,}",
            accent="navy",
        )
    with c3:
        render_kpi_card(
            "Unique Customers",
            f"{cust['total_unique_customers']:,}",
            f"Repeat Rate: {cust['repeat_purchase_rate_pct']:.2f}% (customer_unique_id)",
            accent="teal",
        )

    st.write("")

    # KPI Row 2
    c4, c5, c6 = st.columns(3)
    with c4:
        render_kpi_card(
            "Average Order Value (GMV)",
            f"R$ {sales['aov_item_gmv']:,.2f}",
            f"Gross AOV (incl. freight): R$ {sales['aov_gross_order_value']:,.2f}",
            accent="indigo",
        )
    with c5:
        render_kpi_card(
            "On-Time Delivery Rate",
            f"{logistics['on_time_delivery_rate_pct']:.2f}%",
            f"Eligible delivered: {logistics['eligible_delivered_orders']:,} orders",
            accent="teal" if logistics["on_time_delivery_rate_pct"] >= 90 else "amber",
        )
    with c6:
        rev_display = f"{avg_review:.2f} / 5.00" if avg_review is not None else "N/A"
        render_kpi_card(
            "Average Review Score",
            rev_display,
            f"{len(avg_review_series):,} reviewed orders",
            accent="navy",
        )

    st.write("")

    # Charts Row
    left, right = st.columns([3, 2])
    with left:
        monthly = compute_monthly_sales_trends(view.fact_orders)
        trend_long = monthly.melt(
            id_vars=["year_month"],
            value_vars=["item_gmv", "customer_payments"],
            var_name="Metric",
            value_name="Amount",
        )
        trend_long["Amount"] = trend_long["Amount"].astype(float)
        fig_trend = px.line(
            trend_long,
            x="year_month",
            y="Amount",
            color="Metric",
            markers=True,
            title="Monthly Sales Trend (Item GMV vs. Customer Payments)",
            labels={"year_month": "Month", "Amount": "Amount (R$)"},
            color_discrete_map={"item_gmv": INDIGO, "customer_payments": TEAL},
        )
        fig_trend = style_plotly_fig(fig_trend, height=370)
        st.plotly_chart(fig_trend, use_container_width=True)

    with right:
        top_cats = compute_top_categories(view.order_items, view.dim_products, top_n=8)
        if not top_cats.empty:
            fig_cat = px.bar(
                top_cats.sort_values("item_gmv", ascending=True),
                x="item_gmv",
                y="category_name_en",
                orientation="h",
                title="Top Product Categories (Item GMV)",
                labels={"item_gmv": "Item GMV (R$)", "category_name_en": ""},
                color_discrete_sequence=[NAVY],
            )
            fig_cat = style_plotly_fig(fig_cat, height=370)
            st.plotly_chart(fig_cat, use_container_width=True)
        else:
            render_empty_state("No category data available for this selection.")

    # Business Insights Highlight
    st.markdown("### Key Automated Insights")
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
    insights_payload = generate_executive_insights(filtered_ds)
    for ins in insights_payload["insights"][:4]:
        st.markdown(
            f"""
            <div class="ciq-insight-card">
                <span class="ciq-badge ciq-badge-{ins['priority']}">{ins['priority']}</span>
                <strong>{ins['metric']}</strong> &nbsp;·&nbsp;
                <span style="color:#475569;font-size:0.85rem;">{ins['time_period']}</span>
                <div style="margin-top:0.35rem;font-size:0.93rem;"><strong>{ins['supporting_value']}</strong> — {ins['comparison_or_evidence']}</div>
                <div style="margin-top:0.25rem;font-size:0.85rem;color:#0D9488;"><strong>Action:</strong> {ins['suggested_business_action']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    render_financial_disclaimer()
