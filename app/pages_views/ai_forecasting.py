"""Page 6: AI Forecasting & Explainable ML (CPU-optimized for free-tier hosting).

Key optimizations:
- Uses an on-demand mode selector (`st.radio`) instead of eager `st.tabs` so
  ONLY the selected ML analysis runs (cuts Page 6 CPU time dramatically).
- Uses `@st.cache_resource` keyed on lightweight immutable filter signatures so
  trained models are NEVER retrained on page refresh or unrelated UI clicks.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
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
from src.analytics import AnalyticsDataset


@st.cache_resource(max_entries=4, show_spinner=False)
def _cached_forecast(
    cache_key: tuple[Any, ...],
    _fact_orders: pd.DataFrame,
    freq: str,
    horizon: int,
) -> dict[str, Any]:
    """Train & cache sales forecast model once per filter/freq/horizon signature."""
    del cache_key
    from src.forecasting.sales_forecasting import run_sales_forecasting

    return run_sales_forecasting(_fact_orders, freq=freq, horizon=horizon)


@st.cache_resource(max_entries=4, show_spinner=False)
def _cached_segmentation(
    cache_key: tuple[Any, ...],
    _fact_orders: pd.DataFrame,
) -> dict[str, Any]:
    """Train & cache K-Means RFM clustering once per filter signature."""
    del cache_key
    from src.forecasting.customer_segmentation import run_customer_segmentation

    return run_customer_segmentation(_fact_orders)


@st.cache_resource(max_entries=4, show_spinner=False)
def _cached_delay_model(
    cache_key: tuple[Any, ...],
    _fact_orders: pd.DataFrame,
    _order_items: pd.DataFrame,
    _products: pd.DataFrame,
    _sellers: pd.DataFrame,
) -> dict[str, Any]:
    """Train & cache leak-free delay-risk classifier once per filter signature."""
    del cache_key
    from src.forecasting.delivery_delay import run_delivery_delay_prediction

    return run_delivery_delay_prediction(_fact_orders, _order_items, _products, _sellers)


def render_ai_forecasting(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Render sales forecasting, K-Means clustering, or delay risk on demand."""
    render_page_header(
        title="AI Forecasting & Explainable ML",
        subtitle="Chronological train/validation/test evaluation with honest baseline eligibility and zero target leakage.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    if view.fact_orders.empty:
        render_empty_state()
        return

    # Run ONLY the selected ML workflow to prevent unnecessary CPU spikes on free tiers.
    selected_analysis = st.radio(
        "Select ML Analysis",
        options=["Sales Forecasting", "K-Means Clustering", "Delivery Delay Risk"],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.markdown("---")

    base_key = (view.filter_key, len(view.fact_orders))

    if selected_analysis == "Sales Forecasting":
        c_cfg1, c_cfg2 = st.columns([1, 1])
        with c_cfg1:
            freq = st.selectbox("Aggregation Frequency", options=["W-MON", "D"], index=0)
        with c_cfg2:
            horizon = st.slider("Future Forecast Horizon (Periods)", min_value=4, max_value=16, value=8)

        with st.spinner("Evaluating forecasting baselines and ML models chronologically..."):
            fc_res = _cached_forecast(
                (base_key, freq, horizon), view.fact_orders, freq=freq, horizon=horizon
            )

        if fc_res.get("status") != "COMPLETED":
            st.warning(fc_res.get("reason", "Insufficient data for sales forecasting."))
        else:
            test_df = pd.DataFrame(fc_res["test_metrics"])
            val_df = pd.DataFrame(fc_res["validation_metrics"])
            sel_test = test_df[test_df["model_name"] == fc_res["selected_model"]].iloc[0]

            k1, k2, k3, k4 = st.columns(4)
            with k1:
                render_kpi_card("Selected Model", fc_res["selected_model"], "Lowest val MAE", accent="indigo")
            with k2:
                render_kpi_card(
                    "Test MAE",
                    f"R$ {sel_test['mae']:,.2f}",
                    f"RMSE: R$ {sel_test['rmse']:,.2f}",
                    accent="teal",
                )
            with k3:
                wape_txt = f"{sel_test['wape_pct']:.2f}%" if sel_test["wape_pct"] is not None else "N/A"
                render_kpi_card("Test WAPE", wape_txt, "Weighted Abs % Error", accent="navy")
            with k4:
                r2_txt = f"{sel_test['r2']:.3f}" if sel_test["r2"] is not None else "N/A"
                render_kpi_card("Test R²", r2_txt, "See interpretation below", accent="indigo")

            st.caption(f"**R² Interpretation:** {sel_test['r2_interpretation']}")

            hist_df = fc_res["history_df"]
            pred_test_df = pd.DataFrame(fc_res["test_actual_vs_predicted"])
            future_df = pd.DataFrame(fc_res["future_forecast"])

            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=hist_df["period_start"],
                    y=hist_df["item_gmv"],
                    name="Historical Actual GMV",
                    line=dict(color=NAVY, width=2),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=pred_test_df["period_start"],
                    y=pred_test_df["predicted_item_gmv"],
                    name=f"Test Predicted ({fc_res['selected_model']})",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=future_df["period_start"],
                    y=future_df["forecast_item_gmv"],
                    name="Future Forecast",
                    mode="lines+markers",
                    line=dict(color=INDIGO, width=2.5, dash="dash"),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=pd.concat([future_df["period_start"], future_df["period_start"][::-1]]),
                    y=pd.concat([future_df["upper_95"], future_df["lower_95"][::-1]]),
                    fill="toself",
                    fillcolor="rgba(79, 70, 229, 0.14)",
                    line=dict(color="rgba(255,255,255,0)"),
                    name="95% Prediction Interval",
                )
            )
            fig.update_layout(
                title="Historical Sales, Test Actual vs. Predicted & Future Forecast",
                xaxis_title="Period Start",
                yaxis_title="Item GMV (R$, excl. freight)",
            )
            st.plotly_chart(style_plotly_fig(fig, height=410), use_container_width=True)

            col_l, col_r = st.columns(2)
            with col_l:
                st.markdown("**Validation Split Model Comparison**")
                st.dataframe(val_df, use_container_width=True, hide_index=True)
            with col_r:
                st.markdown("**Test Split Model Comparison**")
                st.dataframe(test_df, use_container_width=True, hide_index=True)

            st.markdown("**Future Forecast Table (with 80% & 95% Uncertainty Bands)**")
            st.dataframe(future_df, use_container_width=True, hide_index=True)
            render_csv_download(future_df, "commerceiq_sales_forecast.csv")

            with st.expander("Forecast Assumptions, Diagnostics & Limitations"):
                st.write(f"- **Uncertainty Method:** {fc_res['uncertainty_method']}")
                st.write(f"- **Selection Criterion:** {fc_res['selection_criterion']}")
                st.write(f"- **Split Sizes:** `{fc_res['split_sizes']}`")
                st.write(f"- **Time-Series Diagnostics:** `{fc_res['timeseries_diagnostics']}`")
                st.write(
                    "- **Key Limitations:** Does not incorporate promotions, marketing spend, "
                    "macroeconomic shifts, or stockouts. Multi-step recursive forecasts compound errors."
                )

    elif selected_analysis == "K-Means Clustering":
        with st.spinner("Evaluating K-Means clusters with silhouette score..."):
            km_res = _cached_segmentation(base_key, view.fact_orders)
        if km_res.get("status") != "COMPLETED":
            st.warning(km_res.get("reason", "Insufficient customers for clustering."))
        else:
            st.info(km_res["quality_interpretation"])
            c1, c2, c3 = st.columns(3)
            with c1:
                render_kpi_card("Optimal k", str(km_res["selected_k"]), "Max silhouette score", accent="indigo")
            with c2:
                render_kpi_card("Silhouette Score", f"{km_res['best_silhouette_score']:.3f}", "Range: -1 to +1", accent="teal")
            with c3:
                render_kpi_card("ARI vs. Rule RFM", f"{km_res['adjusted_rand_index_vs_rule_rfm']:.3f}", "Agreement index", accent="navy")

            eval_df = pd.DataFrame(km_res["k_evaluation"])
            fig_sil = px.line(
                eval_df,
                x="k",
                y="silhouette_score",
                markers=True,
                title="Silhouette Score by Candidate Cluster Count (k)",
                color_discrete_sequence=[INDIGO],
            )
            st.plotly_chart(style_plotly_fig(fig_sil, height=320), use_container_width=True)

            st.markdown("**Cluster Profiles (Derived from Actual Medians)**")
            clusters_df = pd.DataFrame(km_res["cluster_summary"])
            st.dataframe(clusters_df, use_container_width=True, hide_index=True)
            st.markdown("**Cross-Tabulation: K-Means Clusters vs. Rule-Based RFM Segments**")
            st.dataframe(pd.DataFrame(km_res["crosstab_vs_rule_rfm"]), use_container_width=True, hide_index=True)
            render_csv_download(clusters_df, "commerceiq_kmeans_clusters.csv")

    else:
        with st.spinner("Evaluating leak-free pre-dispatch delay prediction..."):
            delay_res = _cached_delay_model(
                base_key,
                view.fact_orders,
                view.order_items,
                view.dim_products,
                view.dim_sellers,
            )
        if delay_res.get("status") != "COMPLETED":
            st.warning(f"Prediction skipped ({delay_res.get('status')}): {delay_res.get('reason')}")
        else:
            st.write(f"**Prediction Time:** {delay_res['prediction_time']}")
            st.write(
                f"**Selected Model:** `{delay_res['selected_model']}` | "
                f"**Beats Baseline (Val F1):** `{delay_res['beats_baseline_on_val_f1']}`"
            )
            test_d = pd.DataFrame(delay_res["test_metrics"])
            melted = test_d.melt(
                id_vars=["model_name"],
                value_vars=["precision", "recall", "f1_score", "roc_auc"],
                var_name="metric",
                value_name="score",
            ).dropna(subset=["score"])
            melted["score"] = melted["score"].astype(float)
            fig_d = px.bar(
                melted,
                x="metric",
                y="score",
                color="model_name",
                barmode="group",
                title="Chronological Test Metrics (Pre-Dispatch Late Delivery Risk)",
            )
            st.plotly_chart(style_plotly_fig(fig_d, height=350), use_container_width=True)
            st.dataframe(test_d, use_container_width=True, hide_index=True)
            with st.expander("Excluded Post-Approval / Leaky Columns"):
                st.write(delay_res["excluded_leaky_columns"])

    render_financial_disclaimer()
