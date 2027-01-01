"""Page 7: Data Quality & Pipeline Status."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.data_service import FilteredView, load_json_if_exists, render_csv_download
from app.ui_theme import render_kpi_card, render_page_header
from src.analytics import AnalyticsDataset
from src.config import load_settings


def render_data_quality(view: FilteredView, dataset: AnalyticsDataset) -> None:
    """Display data quality report summary, missing values, duplicates, validation & pipeline status."""
    render_page_header(
        title="Data Quality & Pipeline Status",
        subtitle="Audit trail from raw CSV ingestion through validation, FK checks, and grain reconciliation.",
        data_source=dataset.data_source,
        date_range_text=view.date_range_text,
        filtered_orders_count=len(view.fact_orders),
    )

    settings = load_settings()
    report_filename = (
        "demo_data_quality_report.json"
        if dataset.data_source == "SYNTHETIC_DEMO"
        else "data_quality_report.json"
    )
    report = load_json_if_exists(str(settings.reports_dir / report_filename))

    if report is None:
        st.warning(
            f"No saved report found at `reports/{report_filename}`. "
            "Run `python -m src.ingestion.pipeline` (or `--demo`) to persist a full ETL quality audit."
        )
        st.markdown("### Live Loaded Table Health (In-Memory Check)")
        live_rows = []
        for tbl_name, df in dataset.tables.items():
            live_rows.append(
                {
                    "table": tbl_name,
                    "rows": len(df),
                    "columns": df.shape[1],
                    "null_cells": int(df.isna().sum().sum()),
                    "exact_duplicates": int(df.duplicated().sum()),
                }
            )
        live_df = pd.DataFrame(live_rows)
        st.dataframe(live_df, use_container_width=True, hide_index=True)
        render_csv_download(live_df, "commerceiq_live_table_health.csv")
        return

    summary = report["summary"]
    recon = report["reconciliation"]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Pipeline Status", "RECONCILED" if summary["reconciled"] else "CHECK", f"Run: {report['run_id']}", accent="teal" if summary["reconciled"] else "amber")
    with c2:
        render_kpi_card("Checks Passed", str(summary["passed"]), f"of {summary['total_checks']} total", accent="indigo")
    with c3:
        render_kpi_card("Warnings", str(summary["warnings"]), "Review recommended", accent="amber")
    with c4:
        render_kpi_card("Failures", str(summary["failed"]), "Must be 0", accent="navy" if summary["failed"] == 0 else "amber")

    st.write("")
    st.markdown("### Financial & Order Count Reconciliation")
    recon_df = pd.DataFrame([recon])
    st.dataframe(recon_df, use_container_width=True, hide_index=True)

    st.markdown("### Row Counts, Missing Values & Duplicates per Table")
    table_rows = []
    for name, info in report["tables"].items():
        missing_before = sum(info["missing_values_before"].values())
        missing_after = sum(info["missing_values_after"].values())
        table_rows.append(
            {
                "table": name,
                "original_rows": info["original_rows"],
                "processed_rows": info["processed_rows"],
                "excluded_or_collapsed": info["total_excluded"],
                "exact_dups_removed": info["exact_duplicates_removed"],
                "key_dups_removed": info["key_duplicates_removed"],
                "missing_cells_before": missing_before,
                "missing_cells_after": missing_after,
            }
        )
    tbl_df = pd.DataFrame(table_rows)
    st.dataframe(tbl_df, use_container_width=True, hide_index=True)
    render_csv_download(tbl_df, "commerceiq_dq_table_summary.csv")

    st.markdown("### Automated Validation Check Results")
    checks_df = pd.DataFrame(report["quality_checks"])
    st.dataframe(checks_df, use_container_width=True, hide_index=True)
    render_csv_download(checks_df, "commerceiq_dq_checks.csv")

    with st.expander("Unmatched Foreign Keys (Pre-Enforcement) & Methodology Notes"):
        st.json(report["unmatched_foreign_keys"])
        for note in report.get("notes", []):
            st.write(f"- {note}")
