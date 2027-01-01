"""Page 5: Logistics Intelligence."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from app.data_service import FilteredView, render_csv_download, render_empty_state
from app.ui_theme import (
    AMBER,
    INDIGO,
    NAVY,
    ROSE,
    TEAL,
    render_financial_disclaimer,
    render_kpi_card,
    render_page_header,
    style_plotly_fig,
)
from src.analytics import (
    AnalyticsDataset,
    compute_cancellation_analysis,
    compute_delivery_by_state,
    compute_logistics_summary,
    compute_satisfaction_by_delivery_outcome,
)


def render_logistics_intelligence(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Render delivery SLA trends, late rates, cancellations, regional performance & satisfaction."""
    render_page_header(
        title="Logistics Intelligence",
        subtitle="Delivery SLA metrics evaluate ONLY eligible delivered orders; undelivered orders are never marked late.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    if view.fact_orders.empty:
        render_empty_state()
        return

    log_kpis = compute_logistics_summary(view.fact_orders)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "On-Time Delivery Rate",
            f"{log_kpis['on_time_delivery_rate_pct']:.2f}%",
            f"{log_kpis['on_time_delivered_orders']:,} of {log_kpis['eligible_delivered_orders']:,}",
            accent="teal",
        )
    with k2:
        render_kpi_card(
            "Late Delivery Rate",
            f"{log_kpis['late_delivery_rate_pct']:.2f}%",
            f"Avg delay (late only): {log_kpis['avg_delay_days_late_only']:.2f} d",
            accent="amber",
        )
    with k3:
        render_kpi_card(
            "Avg Delivery Duration",
            f"{log_kpis['avg_delivery_days']:.2f} d",
            f"Median: {log_kpis['median_delivery_days']:.2f} d | Est: {log_kpis['avg_estimated_delivery_days']:.2f} d",
            accent="indigo",
        )
    with k4:
        render_kpi_card(
            "Canceled + Unavailable",
            f"{log_kpis['cancellation_plus_unavailable_rate_pct']:.2f}%",
            f"{log_kpis['canceled_orders']:,} canceled | {log_kpis['unavailable_orders']:,} unavailable",
            accent="navy",
        )

    st.write("")
    # Monthly delivery time & late-rate trend
    elig = view.fact_orders[
        view.fact_orders["is_delivered"].fillna(False).astype(bool)
        & view.fact_orders["order_delivered_customer_date"].notna()
        & view.fact_orders["order_estimated_delivery_date"].notna()
    ].copy()
    if not elig.empty:
        elig["is_late_bool"] = elig["is_delivered_late"].fillna(False).astype(bool)
        monthly_sla = elig.groupby("purchase_year_month", as_index=False).agg(
            eligible_orders=("order_id", "count"),
            avg_delivery_days=("delivery_days", "mean"),
            avg_estimated_days=("estimated_delivery_days", "mean"),
            late_orders=("is_late_bool", lambda s: int(s.sum())),
        )
        monthly_sla["late_delivery_rate_pct"] = (
            monthly_sla["late_orders"] / monthly_sla["eligible_orders"] * 100.0
        ).round(2)
        monthly_sla["avg_delivery_days"] = monthly_sla["avg_delivery_days"].round(2)
        monthly_sla["avg_estimated_days"] = monthly_sla["avg_estimated_days"].round(2)

        left, right = st.columns(2)
        with left:
            dur_long = monthly_sla.melt(
                id_vars=["purchase_year_month"],
                value_vars=["avg_delivery_days", "avg_estimated_days"],
                var_name="Metric",
                value_name="Days",
            )
            dur_long["Days"] = dur_long["Days"].astype(float)
            fig_dur = px.line(
                dur_long,
                x="purchase_year_month",
                y="Days",
                color="Metric",
                markers=True,
                title="Actual vs. Estimated Delivery Duration (Days)",
                labels={"purchase_year_month": "Month"},
                color_discrete_map={"avg_delivery_days": INDIGO, "avg_estimated_days": TEAL},
            )
            st.plotly_chart(style_plotly_fig(fig_dur, height=340), use_container_width=True)
        with right:
            fig_late = px.line(
                monthly_sla,
                x="purchase_year_month",
                y="late_delivery_rate_pct",
                markers=True,
                title="Monthly Late Delivery Rate %",
                labels={"purchase_year_month": "Month", "late_delivery_rate_pct": "Late %"},
                color_discrete_sequence=[AMBER],
            )
            st.plotly_chart(style_plotly_fig(fig_late, height=340), use_container_width=True)

    tab_reg, tab_cancel, tab_sat = st.tabs(
        ["Regional SLA", "Cancellation Analysis", "Delivery vs. Reviews"]
    )

    with tab_reg:
        by_state = compute_delivery_by_state(view.fact_orders)
        if not by_state.empty:
            fig_st = px.bar(
                by_state.head(15),
                x="customer_state",
                y="late_delivery_rate_pct",
                color="avg_delivery_days",
                title="Top 15 States by Late Delivery Rate %",
                labels={"customer_state": "State", "late_delivery_rate_pct": "Late Rate %"},
                color_continuous_scale=["#CCFBF1", AMBER, ROSE],
            )
            st.plotly_chart(style_plotly_fig(fig_st, height=360), use_container_width=True)
            st.dataframe(by_state, use_container_width=True, hide_index=True)
            render_csv_download(by_state, "commerceiq_delivery_by_state.csv")
        else:
            render_empty_state()

    with tab_cancel:
        cancels = compute_cancellation_analysis(view.fact_orders)
        if not cancels["by_month"].empty:
            cancel_long = cancels["by_month"].melt(
                id_vars=["year_month"],
                value_vars=["canceled_orders", "unavailable_orders"],
                var_name="Status",
                value_name="Orders",
            )
            cancel_long["Orders"] = cancel_long["Orders"].astype(float)
            fig_c = px.bar(
                cancel_long,
                x="year_month",
                y="Orders",
                color="Status",
                barmode="stack",
                title="Monthly Canceled & Unavailable Orders",
                labels={"year_month": "Month"},
                color_discrete_map={"canceled_orders": ROSE, "unavailable_orders": AMBER},
            )
            st.plotly_chart(style_plotly_fig(fig_c, height=340), use_container_width=True)
            st.dataframe(cancels["by_state"], use_container_width=True, hide_index=True)
            render_csv_download(cancels["by_state"], "commerceiq_cancellations_by_state.csv")
        else:
            render_empty_state()

    with tab_sat:
        sat = compute_satisfaction_by_delivery_outcome(view.fact_orders)
        if not sat.empty:
            fig_s = px.bar(
                sat,
                x="delivery_outcome",
                y="avg_review_score",
                text="low_score_pct",
                title="Average Review Score by Delivery Outcome (Observational Association)",
                labels={"delivery_outcome": "", "avg_review_score": "Avg Review Score (1–5)"},
                color_discrete_sequence=[NAVY],
            )
            fig_s.update_traces(texttemplate="Low 1-2★: %{text}%", textposition="outside")
            st.plotly_chart(style_plotly_fig(fig_s, height=360), use_container_width=True)
            st.dataframe(sat, use_container_width=True, hide_index=True)
            render_csv_download(sat, "commerceiq_satisfaction_by_outcome.csv")
        else:
            render_empty_state()

    render_financial_disclaimer()
