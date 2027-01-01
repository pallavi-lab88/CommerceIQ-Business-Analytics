"""Resource-efficient cached data loading, filtering, insights & export helpers.

Free-tier optimization design (Streamlit Community Cloud / 8 GB RAM laptops):
- `@st.cache_resource` holds the immutable base dataset ONCE per process (zero
  pickling, copying, or repeated synthetic data generation across sessions).
- `@st.cache_data` caches filtered slices, insights payloads, and CSV bytes
  keyed on lightweight immutable filter signatures (leading `_` prevents
  expensive DataFrame hashing on every widget interaction).
"""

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


@dataclass(frozen=True)
class FilteredView:
    """Synchronized slice of warehouse tables after global UI filters."""

    fact_orders: pd.DataFrame
    order_items: pd.DataFrame
    order_payments: pd.DataFrame
    order_reviews: pd.DataFrame
    dim_products: pd.DataFrame
    dim_sellers: pd.DataFrame
    date_range_text: str
    filter_key: tuple[Any, ...] = ()


def build_dataset_cache_key(dataset: AnalyticsDataset) -> tuple[str, str, int]:
    """Return a tiny immutable identifier for a loaded AnalyticsDataset."""
    return (dataset.data_source, dataset.backend, len(dataset["fact_orders"]))


@st.cache_resource(show_spinner=False)
def load_cached_dataset(use_demo_mode: bool = False) -> AnalyticsDataset:
    """Load real processed data or generate synthetic demo data ONCE per process."""
    settings = load_settings()
    if use_demo_mode:
        bundle = clean_all_tables(
            generate_synthetic_olist_tables(n_orders=300, seed=settings.random_seed)
        )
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


@st.cache_data(max_entries=16, show_spinner=False)
def load_json_if_exists(path_str: str) -> dict[str, Any] | None:
    """Load a local JSON artifact if present."""
    path = Path(path_str)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@st.cache_data(max_entries=4, show_spinner=False)
def _get_filter_bounds_cached(
    _dataset_key: tuple[str, str, int],
    _dataset: AnalyticsDataset,
) -> tuple[date, date, list[str], list[str]]:
    fact = _dataset["fact_orders"]
    categories = sorted(
        _dataset["dim_products"]["category_name_en"].dropna().astype(str).unique().tolist()
    )
    if fact.empty or fact["order_purchase_timestamp"].isna().all():
        today = date.today()
        return today, today, categories, []
    min_dt = fact["order_purchase_timestamp"].min().date()
    max_dt = fact["order_purchase_timestamp"].max().date()
    states = sorted(fact["customer_state"].dropna().astype(str).unique().tolist())
    return min_dt, max_dt, categories, states


def get_filter_bounds(dataset: AnalyticsDataset) -> tuple[date, date, list[str], list[str]]:
    """Compute available date, category, and state options (cached cleanly)."""
    key = build_dataset_cache_key(dataset)
    if st.runtime.exists():
        return _get_filter_bounds_cached(key, dataset)
    return _get_filter_bounds_cached.__wrapped__(key, dataset)


def _compute_filtered_view(
    dataset: AnalyticsDataset,
    start_date: date,
    end_date: date,
    selected_categories: tuple[str, ...],
    selected_states: tuple[str, ...],
) -> FilteredView:
    fact = dataset["fact_orders"]
    items = dataset["order_items"]
    payments = dataset["order_payments"]
    reviews = dataset["order_reviews"]
    products = dataset["dim_products"]
    sellers = dataset["dim_sellers"]

    # Fast path: when no category/state filters are active and full date span is selected,
    # avoid unnecessary full DataFrame copies!
    is_full_dates = False
    if not fact.empty and fact["order_purchase_timestamp"].notna().any():
        min_dt = fact["order_purchase_timestamp"].min().date()
        max_dt = fact["order_purchase_timestamp"].max().date()
        is_full_dates = (start_date <= min_dt) and (end_date >= max_dt)

    if is_full_dates and not selected_categories and not selected_states:
        date_text = f"{min_dt} to {max_dt}"
        fkey = (
            build_dataset_cache_key(dataset),
            str(start_date),
            str(end_date),
            selected_categories,
            selected_states,
        )
        return FilteredView(
            fact_orders=fact,
            order_items=items,
            order_payments=payments,
            order_reviews=reviews,
            dim_products=products,
            dim_sellers=sellers,
            date_range_text=date_text,
            filter_key=fkey,
        )

    ts_dates = fact["order_purchase_timestamp"].dt.date
    mask = (ts_dates >= start_date) & (ts_dates <= end_date)
    if selected_states:
        mask &= fact["customer_state"].isin(selected_states)
    fact_f = fact.loc[mask]

    if selected_categories:
        matching_products = set(
            products.loc[products["category_name_en"].isin(selected_categories), "product_id"]
        )
        items_f = items[items["product_id"].isin(matching_products)]
        matching_order_ids = set(items_f["order_id"])
        fact_f = fact_f[fact_f["order_id"].isin(matching_order_ids)]
    else:
        items_f = items

    valid_order_ids = set(fact_f["order_id"])
    items_f = items_f[items_f["order_id"].isin(valid_order_ids)]
    payments_f = payments[payments["order_id"].isin(valid_order_ids)]
    reviews_f = reviews[reviews["order_id"].isin(valid_order_ids)]

    if not fact_f.empty:
        actual_min = fact_f["order_purchase_timestamp"].min().date()
        actual_max = fact_f["order_purchase_timestamp"].max().date()
        date_text = f"{actual_min} to {actual_max}"
    else:
        date_text = f"{start_date} to {end_date} (no matching records)"

    fkey = (
        build_dataset_cache_key(dataset),
        str(start_date),
        str(end_date),
        selected_categories,
        selected_states,
    )
    return FilteredView(
        fact_orders=fact_f,
        order_items=items_f,
        order_payments=payments_f,
        order_reviews=reviews_f,
        dim_products=products,
        dim_sellers=sellers,
        date_range_text=date_text,
        filter_key=fkey,
    )


@st.cache_data(max_entries=16, show_spinner=False)
def _apply_global_filters_cached(
    cache_key: tuple[str, str, int],
    _dataset: AnalyticsDataset,
    start_date: date,
    end_date: date,
    selected_categories: tuple[str, ...],
    selected_states: tuple[str, ...],
) -> FilteredView:
    del cache_key
    return _compute_filtered_view(
        _dataset, start_date, end_date, selected_categories, selected_states
    )


def apply_global_filters(
    dataset: AnalyticsDataset,
    start_date: date,
    end_date: date,
    selected_categories: list[str],
    selected_states: list[str],
) -> FilteredView:
    """Filter all warehouse tables consistently (zero fan-out, cached by signature)."""
    cats_t = tuple(sorted(selected_categories))
    states_t = tuple(sorted(selected_states))
    if st.runtime.exists():
        return _apply_global_filters_cached(
            build_dataset_cache_key(dataset), dataset, start_date, end_date, cats_t, states_t
        )
    return _compute_filtered_view(dataset, start_date, end_date, cats_t, states_t)


@st.cache_data(max_entries=8, show_spinner=False)
def get_cached_insights_payload(
    filter_key: tuple[Any, ...],
    _view: FilteredView,
    _dataset: AnalyticsDataset,
) -> dict[str, Any]:
    """Cache all-7-module deterministic insights payload across reruns & Pages 1/8."""
    del filter_key
    from src.insights.generator import generate_executive_insights

    filtered_ds = AnalyticsDataset(
        tables={
            "dim_customers": _dataset["dim_customers"],
            "dim_sellers": _view.dim_sellers,
            "dim_products": _view.dim_products,
            "dim_date": _dataset["dim_date"],
            "orders": _dataset["orders"],
            "order_items": _view.order_items,
            "order_payments": _view.order_payments,
            "order_reviews": _view.order_reviews,
            "fact_orders": _view.fact_orders,
        },
        data_source=_dataset.data_source,
        backend=_dataset.backend,
    )
    return generate_executive_insights(filtered_ds)


@st.cache_data(max_entries=16, show_spinner=False)
def _encode_csv_cached(cache_key: str, _df: pd.DataFrame) -> bytes:
    del cache_key
    return _df.to_csv(index=False).encode("utf-8")


def render_csv_download(df: pd.DataFrame, filename: str, label: str = "Export CSV") -> None:
    """Render a UTF-8 CSV download button with cached byte serialization."""
    if df.empty:
        return
    csv_key = f"{filename}|{len(df)}|{tuple(df.columns)}"
    csv_bytes = _encode_csv_cached(csv_key, df)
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
