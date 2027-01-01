"""Page 4: Seller Intelligence."""

from __future__ import annotations

import plotly.express as px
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
from src.analytics import AnalyticsDataset, compute_seller_performance


def render_seller_intelligence(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Render seller leaderboard, GMV share, delivery SLA, and review analysis."""
    render_page_header(
        title="Seller Intelligence",
        subtitle="Uses anti-fan-out (seller_id, order_id) aggregation so multi-seller reviews and orders are never double-counted.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    if view.fact_orders.empty or view.order_items.empty:
        render_empty_state()
        return

    min_orders = st.slider(
        "Minimum Orders Filter (Leaderboard & Charts)",
        min_value=1,
        max_value=50,
        value=1,
        step=1,
    )

    sellers_df = compute_seller_performance(
        view.order_items,
        view.dim_sellers,
        view.fact_orders,
        min_orders_for_review_rank=max(min_orders, 5),
    )
    filtered = sellers_df[sellers_df["total_orders"] >= min_orders].copy()

    if filtered.empty:
        render_empty_state("No sellers meet the selected minimum order threshold.")
        return

    total_gmv = float(sellers_df["item_gmv"].sum())
    top10_share = (
        100.0 * float(sellers_df.head(10)["item_gmv"].sum()) / total_gmv if total_gmv > 0 else 0.0
    )
    avg_late = filtered["late_delivery_rate_pct"].dropna().mean()
    avg_rev = filtered["avg_review_score"].dropna().mean()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Active Sellers", f"{len(filtered):,}", f"Min {min_orders} order(s)", accent="indigo")
    with c2:
        render_kpi_card("Top-10 GMV Share", f"{top10_share:.2f}%", "Concentration metric", accent="navy")
    with c3:
        late_txt = f"{avg_late:.2f}%" if avg_late == avg_late else "N/A"
        render_kpi_card("Mean Late Delivery %", late_txt, "Eligible delivered only", accent="amber")
    with c4:
        rev_txt = f"{avg_rev:.2f}" if avg_rev == avg_rev else "N/A"
        render_kpi_card("Mean Seller Review", rev_txt, "Out of 5.00", accent="teal")

    st.write("")
    left, right = st.columns(2)
    with left:
        top_12 = filtered.head(12).copy()
        top_12["seller_short"] = top_12["seller_id"].astype(str).str[:10] + "…"
        fig_gmv = px.bar(
            top_12.sort_values("item_gmv", ascending=True),
            x="item_gmv",
            y="seller_short",
            orientation="h",
            color="seller_state",
            title="Top Sellers by Item GMV Contribution",
            labels={"item_gmv": "Item GMV (R$)", "seller_short": "Seller ID"},
        )
        st.plotly_chart(style_plotly_fig(fig_gmv, height=380), use_container_width=True)

    with right:
        scat_df = filtered.dropna(subset=["late_delivery_rate_pct", "avg_review_score"]).head(250)
        if not scat_df.empty:
            fig_sc = px.scatter(
                scat_df,
                x="late_delivery_rate_pct",
                y="avg_review_score",
                size="total_orders",
                color="cancellation_rate_pct",
                hover_data=["seller_id", "seller_state", "item_gmv"],
                title="Delivery Late Rate vs. Average Review Score",
                labels={
                    "late_delivery_rate_pct": "Late Delivery Rate (%)",
                    "avg_review_score": "Avg Review Score",
                    "cancellation_rate_pct": "Cancel %",
                },
                color_continuous_scale=[TEAL, INDIGO, NAVY],
            )
            st.plotly_chart(style_plotly_fig(fig_sc, height=380), use_container_width=True)
        else:
            render_empty_state("Insufficient delivered + reviewed sellers for scatter view.")

    st.markdown("### Seller Performance Leaderboard")
    st.dataframe(filtered, use_container_width=True, hide_index=True)
    render_csv_download(filtered, "commerceiq_seller_leaderboard.csv")

    render_financial_disclaimer()
