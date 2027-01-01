"""Cached data loading, consistent filtering, and export helpers for Streamlit."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from src.analytics import AnalyticsDataset, load_analytics_dataset
from src.config import load_settings
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.preprocessing.cleaners import clean_all_tables


@dataclass
class FilteredView:
    """Synchronized slice of warehouse tables after global UI filters."""

    fact_orders: pd.DataFrame
    order_items: pd.DataFrame
    order_payments: pd.DataFrame
    order_reviews: pd.DataFrame
    dim_products: pd.DataFrame
    dim_sellers: pd.DataFrame
    date_range_text: str


@st.cache_data(ttl=600, show_spinner=False)
def load_cached_dataset(use_demo_mode: bool = False) -> AnalyticsDataset:
    """Load processed real data (Parquet/PostgreSQL/SQLite) or explicit synthetic demo data."""
    settings = load_settings()
    if use_demo_mode:
        bundle = clean_all_tables(generate_synthetic_olist_tables(n_orders=300, seed=settings.random_seed))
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
            backend="in_memory_demo",
        )
    return load_analytics_dataset(source="auto", settings=settings)


@st.cache_data(ttl=300, show_spinner=False)
def load_json_if_exists(path_str: str) -> dict[str, Any] | None:
    """Load a local JSON artifact if present."""
    path = Path(path_str)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def get_filter_bounds(dataset: AnalyticsDataset) -> tuple[date, date, list[str], list[str]]:
    """Compute available date, category, and state options directly from loaded data."""
    fact = dataset["fact_orders"]
    categories = sorted(
        dataset["dim_products"]["category_name_en"].dropna().astype(str).unique().tolist()
    )
    if fact.empty or fact["order_purchase_timestamp"].isna().all():
        today = date.today()
        return today, today, categories, []
    min_dt = fact["order_purchase_timestamp"].min().date()
    max_dt = fact["order_purchase_timestamp"].max().date()
    states = sorted(fact["customer_state"].dropna().astype(str).unique().tolist())
    return min_dt, max_dt, categories, states


def apply_global_filters(
    dataset: AnalyticsDataset,
    start_date: date,
    end_date: date,
    selected_categories: list[str],
    selected_states: list[str],
) -> FilteredView:
    """Filter all warehouse tables consistently without introducing join fan-out."""
    fact = dataset["fact_orders"].copy()
    items = dataset["order_items"].copy()
    payments = dataset["order_payments"].copy()
    reviews = dataset["order_reviews"].copy()
    products = dataset["dim_products"]
    sellers = dataset["dim_sellers"]

    ts_dates = fact["order_purchase_timestamp"].dt.date
    mask = (ts_dates >= start_date) & (ts_dates <= end_date)
    if selected_states:
        mask &= fact["customer_state"].isin(selected_states)
    fact = fact.loc[mask].copy()

    # Category filter restricts items to chosen categories and orders containing >=1 matching item.
    if selected_categories:
        matching_products = set(
            products.loc[products["category_name_en"].isin(selected_categories), "product_id"]
        )
        items = items[items["product_id"].isin(matching_products)].copy()
        matching_order_ids = set(items["order_id"])
        fact = fact[fact["order_id"].isin(matching_order_ids)].copy()

    valid_order_ids = set(fact["order_id"])
    items = items[items["order_id"].isin(valid_order_ids)].copy()
    payments = payments[payments["order_id"].isin(valid_order_ids)].copy()
    reviews = reviews[reviews["order_id"].isin(valid_order_ids)].copy()

    if not fact.empty:
        actual_min = fact["order_purchase_timestamp"].min().date()
        actual_max = fact["order_purchase_timestamp"].max().date()
        date_text = f"{actual_min} to {actual_max}"
    else:
        date_text = f"{start_date} to {end_date} (no matching records)"

    return FilteredView(
        fact_orders=fact,
        order_items=items,
        order_payments=payments,
        order_reviews=reviews,
        dim_products=products,
        dim_sellers=sellers,
        date_range_text=date_text,
    )


def render_csv_download(df: pd.DataFrame, filename: str, label: str = "Export CSV") -> None:
    """Render a UTF-8 CSV download button for any non-empty table."""
    if df.empty:
        return
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=label,
        data=csv_bytes,
        file_name=filename,
        mime="text/csv",
        use_container_width=False,
    )


def render_empty_state(message: str = "No records match the selected filters.") -> None:
    """Display a clear empty-state message with guidance to reset filters."""
    st.info(f"{message} Try expanding the date range or clicking **Reset Filters** in the sidebar.")
