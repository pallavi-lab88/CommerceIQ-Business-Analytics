"""Page 3: Customer Intelligence (customer_unique_id grain)."""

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
from src.analytics import (
    AnalyticsDataset,
    compute_cohort_retention,
    compute_customer_lifetime_table,
    compute_customer_summary,
    compute_monthly_acquisition_and_retention,
    compute_purchase_frequency_distribution,
    compute_rfm_scores,
    summarize_rfm_segments,
)


def render_customer_intelligence(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Render RFM segmentation, new vs returning trends, cohort heatmap, and spend analysis."""
    render_page_header(
        title="Customer Intelligence",
        subtitle="Person-level retention, RFM segmentation, acquisition, and cohort heatmap strictly using customer_unique_id.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    if view.fact_orders.empty:
        render_empty_state()
        return

    cust_summary = compute_customer_summary(view.fact_orders)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Unique Customers", f"{cust_summary['total_unique_customers']:,}", "customer_unique_id", accent="indigo")
    with k2:
        render_kpi_card(
            "Returning Customers",
            f"{cust_summary['returning_customers']:,}",
            f"{cust_summary['repeat_purchase_rate_pct']:.2f}% repeat rate",
            accent="teal",
        )
    with k3:
        render_kpi_card(
            "Avg Orders / Buyer",
            f"{cust_summary['avg_orders_per_customer']:.3f}",
            "Historical observed window",
            accent="navy",
        )
    with k4:
        render_kpi_card(
            "Median Lifetime GMV",
            f"R$ {cust_summary['median_lifetime_item_gmv']:,.2f}",
            f"Mean: R$ {cust_summary['avg_lifetime_item_gmv']:,.2f}",
            accent="indigo",
        )

    st.write("")
    tab_rfm, tab_acq, tab_cohort, tab_spend = st.tabs(
        ["RFM Segmentation", "New vs. Returning", "Cohort Heatmap", "Spending Analysis"]
    )

    with tab_rfm:
        rfm_df, as_of_date = compute_rfm_scores(view.fact_orders)
        rfm_summary = summarize_rfm_segments(rfm_df)
        st.caption(f"RFM Snapshot Reference Date: **{as_of_date.date()}** (canceled orders excluded)")
        if not rfm_summary.empty:
            c1, c2 = st.columns(2)
            with c1:
                fig_cnt = px.bar(
                    rfm_summary,
                    x="segment",
                    y="customer_count",
                    color="customer_share_pct",
                    title="Customer Count by RFM Segment",
                    labels={"segment": "", "customer_count": "Customers"},
                    color_continuous_scale=["#EEF2FF", INDIGO, NAVY],
                )
                st.plotly_chart(style_plotly_fig(fig_cnt, height=350), use_container_width=True)
            with c2:
                fig_gmv = px.bar(
                    rfm_summary,
                    x="segment",
                    y="total_monetary_item_gmv",
                    title="Historical Item GMV by RFM Segment",
                    labels={"segment": "", "total_monetary_item_gmv": "Item GMV (R$)"},
                    color_discrete_sequence=[TEAL],
                )
                st.plotly_chart(style_plotly_fig(fig_gmv, height=350), use_container_width=True)

            st.dataframe(rfm_summary, use_container_width=True, hide_index=True)
            render_csv_download(rfm_summary, "commerceiq_rfm_segments.csv")
        else:
            render_empty_state()

    with tab_acq:
        acq_df = compute_monthly_acquisition_and_retention(view.fact_orders)
        if not acq_df.empty:
            acq_long = acq_df.melt(
                id_vars=["year_month"],
                value_vars=["new_customers", "returning_customers"],
                var_name="Type",
                value_name="Customers",
            )
            acq_long["Customers"] = acq_long["Customers"].astype(float)
            fig_acq = px.bar(
                acq_long,
                x="year_month",
                y="Customers",
                color="Type",
                barmode="stack",
                title="Monthly Active Customers: Newly Acquired vs. Returning",
                labels={"year_month": "Month", "Customers": "Unique Customers"},
                color_discrete_map={"new_customers": INDIGO, "returning_customers": TEAL},
            )
            st.plotly_chart(style_plotly_fig(fig_acq, height=370), use_container_width=True)
            freq_df = compute_purchase_frequency_distribution(view.fact_orders)
            st.markdown("**Purchase Frequency Distribution**")
            st.dataframe(freq_df, use_container_width=True, hide_index=True)
            render_csv_download(acq_df, "commerceiq_monthly_acquisition.csv")
        else:
            render_empty_state()

    with tab_cohort:
        cohort_long, cohort_matrix = compute_cohort_retention(view.fact_orders)
        if not cohort_matrix.empty:
            # Cap visual width at 12 months by default for readability
            cols_to_show = [c for c in cohort_matrix.columns if int(c) <= 12]
            mat_display = cohort_matrix[cols_to_show]
            fig_hm = px.imshow(
                mat_display,
                text_auto=".1f",
                aspect="auto",
                color_continuous_scale=["#F8FAFC", "#99F6E4", TEAL, NAVY],
                labels=dict(x="Months Since First Purchase", y="Acquisition Cohort", color="Retention %"),
                title="Monthly Cohort Retention % (Unobservable Future Periods Left Blank)",
            )
            st.plotly_chart(style_plotly_fig(fig_hm, height=440), use_container_width=True)
            st.caption("Blank cells represent future unobservable periods — they are NOT treated as 0% retention.")
            render_csv_download(cohort_long, "commerceiq_cohort_retention.csv")
        else:
            render_empty_state()

    with tab_spend:
        lt_df = compute_customer_lifetime_table(view.fact_orders)
        if not lt_df.empty:
            # Clip display histogram at 99th percentile so extreme outliers don't squash bars
            p99 = float(lt_df["lifetime_item_gmv"].quantile(0.99))
            hist_df = lt_df[lt_df["lifetime_item_gmv"] <= max(p99, 1.0)]
            fig_hist = px.histogram(
                hist_df,
                x="lifetime_item_gmv",
                nbins=40,
                title="Customer Historical Item GMV Distribution (up to 99th percentile)",
                labels={"lifetime_item_gmv": "Lifetime Item GMV (R$)"},
                color_discrete_sequence=[INDIGO],
            )
            st.plotly_chart(style_plotly_fig(fig_hist, height=340), use_container_width=True)
            st.markdown("**Top 100 Customers by Historical Item GMV**")
            st.dataframe(lt_df.head(100), use_container_width=True, hide_index=True)
            render_csv_download(lt_df.head(500), "commerceiq_top_customers.csv", label="Export Top 500 Customers CSV")
        else:
            render_empty_state()

    render_financial_disclaimer()
