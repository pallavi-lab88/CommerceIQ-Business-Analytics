"""Page 2: Sales Intelligence."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.data_service import FilteredView, render_csv_download, render_empty_state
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
    compute_category_performance,
    compute_monthly_sales_trends,
    compute_payment_distribution,
    compute_product_performance,
    compute_regional_sales,
    compute_sales_summary,
    get_top_and_bottom_products,
)


def render_sales_intelligence(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Render monthly sales, category Pareto, payments, states, and product rankings."""
    render_page_header(
        title="Sales Intelligence",
        subtitle="Distinguishes Item GMV, Freight Charges, Gross Order Value, and Customer Payments.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    if view.fact_orders.empty:
        render_empty_state()
        return

    sales = compute_sales_summary(view.fact_orders)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Item GMV", f"R$ {sales['item_gmv']:,.2f}", "Excludes freight", accent="indigo")
    with k2:
        render_kpi_card(
            "Freight Charges",
            f"R$ {sales['freight_charges']:,.2f}",
            f"{sales['freight_share_of_gross_pct']:.2f}% of gross value",
            accent="teal",
        )
    with k3:
        render_kpi_card("Gross Order Value", f"R$ {sales['gross_order_value']:,.2f}", "Items + Freight", accent="navy")
    with k4:
        render_kpi_card(
            "Customer Payments",
            f"R$ {sales['customer_payments']:,.2f}",
            f"Diff vs gross: R$ {sales['payment_minus_gross_diff']:,.2f}",
            accent="indigo",
        )

    st.write("")
    monthly = compute_monthly_sales_trends(view.fact_orders)
    monthly_long = monthly.melt(
        id_vars=["year_month"],
        value_vars=["item_gmv", "freight_charges"],
        var_name="Component",
        value_name="Amount",
    )
    monthly_long["Amount"] = monthly_long["Amount"].astype(float)
    fig_m = px.bar(
        monthly_long,
        x="year_month",
        y="Amount",
        color="Component",
        barmode="stack",
        title="Monthly Item GMV & Freight Charges",
        labels={"year_month": "Month", "Amount": "Amount (R$)"},
        color_discrete_map={"item_gmv": INDIGO, "freight_charges": TEAL},
    )
    st.plotly_chart(style_plotly_fig(fig_m, height=360), use_container_width=True)

    with st.expander("View Monthly Sales, MoM & YoY Growth Table"):
        st.dataframe(monthly, use_container_width=True, hide_index=True)
        render_csv_download(monthly, "commerceiq_monthly_sales.csv")

    tab_cat, tab_pay, tab_geo, tab_prod = st.tabs(
        ["Category Pareto", "Payment Methods", "State-wise Sales", "Product Rankings"]
    )

    with tab_cat:
        cat_perf = compute_category_performance(view.order_items, view.dim_products, view.fact_orders)
        if not cat_perf.empty:
            top_c = cat_perf.head(15)
            fig_pareto = go.Figure()
            fig_pareto.add_trace(
                go.Bar(x=top_c["category_name_en"], y=top_c["item_gmv"], name="Item GMV", marker_color=INDIGO)
            )
            fig_pareto.add_trace(
                go.Scatter(
                    x=top_c["category_name_en"],
                    y=top_c["cumulative_gmv_pct"],
                    name="Cumulative %",
                    yaxis="y2",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2.5),
                )
            )
            fig_pareto.update_layout(
                title="Category Pareto Analysis (Top 15 by Item GMV)",
                yaxis=dict(title="Item GMV (R$)"),
                yaxis2=dict(title="Cumulative GMV %", overlaying="y", side="right", range=[0, 105]),
            )
            st.plotly_chart(style_plotly_fig(fig_pareto, height=400), use_container_width=True)
            st.dataframe(cat_perf, use_container_width=True, hide_index=True)
            render_csv_download(cat_perf, "commerceiq_category_performance.csv")
        else:
            render_empty_state()

    with tab_pay:
        pay_df = compute_payment_distribution(view.order_payments)
        if not pay_df.empty:
            col_a, col_b = st.columns([1, 1])
            with col_a:
                fig_p = px.pie(
                    pay_df,
                    names="payment_type",
                    values="total_payment_value",
                    hole=0.45,
                    title="Payment Value Share by Method",
                )
                st.plotly_chart(style_plotly_fig(fig_p, height=340), use_container_width=True)
            with col_b:
                fig_inst = px.bar(
                    pay_df,
                    x="payment_type",
                    y="avg_installments",
                    title="Average Installments by Payment Type",
                    color_discrete_sequence=[NAVY],
                )
                st.plotly_chart(style_plotly_fig(fig_inst, height=340), use_container_width=True)
            st.dataframe(pay_df, use_container_width=True, hide_index=True)
            render_csv_download(pay_df, "commerceiq_payment_distribution.csv")
        else:
            render_empty_state()

    with tab_geo:
        reg_df = compute_regional_sales(view.fact_orders)
        if not reg_df.empty:
            fig_geo = px.bar(
                reg_df.head(15),
                x="customer_state",
                y="item_gmv",
                color="freight_charges",
                title="Top 15 States by Item GMV (colored by Freight Charges)",
                labels={"customer_state": "State", "item_gmv": "Item GMV (R$)"},
                color_continuous_scale=["#CCFBF1", TEAL, NAVY],
            )
            st.plotly_chart(style_plotly_fig(fig_geo, height=370), use_container_width=True)
            st.dataframe(reg_df, use_container_width=True, hide_index=True)
            render_csv_download(reg_df, "commerceiq_regional_sales.csv")
        else:
            render_empty_state()

    with tab_prod:
        prod_perf = compute_product_performance(view.order_items, view.dim_products, view.fact_orders)
        if not prod_perf.empty:
            n_show = st.slider("Number of Top/Bottom Products", min_value=5, max_value=25, value=10, step=5)
            ranks = get_top_and_bottom_products(prod_perf, n=n_show)
            left, right = st.columns(2)
            with left:
                st.markdown(f"**Top {n_show} Products by Item GMV**")
                st.dataframe(ranks["top"], use_container_width=True, hide_index=True)
            with right:
                st.markdown(f"**Bottom {n_show} Products by Item GMV**")
                st.dataframe(ranks["bottom"], use_container_width=True, hide_index=True)
            render_csv_download(prod_perf, "commerceiq_product_performance.csv", label="Export All Products CSV")
        else:
            render_empty_state()

    render_financial_disclaimer()
