"""Unit tests for Streamlit filter logic & UI module importability.

Uses clearly labeled SYNTHETIC test records only.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.data_service import apply_global_filters, get_filter_bounds
from src.analytics import AnalyticsDataset
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.preprocessing.cleaners import clean_all_tables


def _make_dataset() -> AnalyticsDataset:
    bundle = clean_all_tables(generate_synthetic_olist_tables(n_orders=40, seed=42))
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
        backend="synthetic_unit_test",
    )


def test_global_filters_keep_tables_synchronized() -> None:
    ds = _make_dataset()
    min_dt, max_dt, categories, states = get_filter_bounds(ds)

    assert min_dt <= max_dt
    assert len(categories) > 0
    assert len(states) > 0

    chosen_cat = [categories[0]]
    chosen_state = [states[0]]
    view = apply_global_filters(
        dataset=ds,
        start_date=min_dt,
        end_date=max_dt,
        selected_categories=chosen_cat,
        selected_states=chosen_state,
    )

    valid_ids = set(view.fact_orders["order_id"])
    assert set(view.order_items["order_id"]).issubset(valid_ids)
    assert set(view.order_payments["order_id"]).issubset(valid_ids)
    assert set(view.order_reviews["order_id"]).issubset(valid_ids)
    if not view.fact_orders.empty:
        assert set(view.fact_orders["customer_state"]).issubset(set(chosen_state))


def test_global_filters_empty_date_window_returns_empty_safely() -> None:
    ds = _make_dataset()
    view = apply_global_filters(
        dataset=ds,
        start_date=date(2000, 1, 1),
        end_date=date(2000, 1, 2),
        selected_categories=[],
        selected_states=[],
    )
    assert view.fact_orders.empty
    assert view.order_items.empty
    assert view.order_payments.empty
    assert "no matching records" in view.date_range_text


def test_all_page_render_functions_importable() -> None:
    pytest.importorskip("streamlit")
    from app.streamlit_app import PAGES

    expected_pages = {
        "Executive Overview",
        "Sales Intelligence",
        "Customer Intelligence",
        "Seller Intelligence",
        "Logistics Intelligence",
        "AI Forecasting",
        "Data Quality",
        "Business Recommendations",
    }
    assert set(PAGES.keys()) == expected_pages
    for fn in PAGES.values():
        assert callable(fn)


def test_hosted_entrypoint_boots_and_renders_all_8_pages_without_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    from src.config import PROJECT_ROOT

    monkeypatch.setenv("DEMO_MODE", "true")
    app_path = str(PROJECT_ROOT / "streamlit_app.py")
    at = AppTest.from_file(app_path, default_timeout=60)
    at.run()
    assert not at.exception, f"Initial boot exception: {at.exception}"

    # Verify synthetic demo banner is clearly rendered on hosted entry point
    all_markdown = " ".join(m.value for m in at.markdown)
    assert "SYNTHETIC DEMO MODE ACTIVE" in all_markdown

    # Click through all 8 pages in sidebar radio and confirm zero runtime exceptions
    expected_pages = [
        "Executive Overview",
        "Sales Intelligence",
        "Customer Intelligence",
        "Seller Intelligence",
        "Logistics Intelligence",
        "AI Forecasting",
        "Data Quality",
        "Business Recommendations",
    ]
    for page_name in expected_pages:
        at.sidebar.radio[0].set_value(page_name).run()
        assert not at.exception, f"Page '{page_name}' raised exception: {at.exception}"
        if page_name == "AI Forecasting":
            # Verify all 3 on-demand ML views execute cleanly when selected
            for ml_mode in ("Sales Forecasting", "K-Means Clustering", "Delivery Delay Risk"):
                at.radio[0].set_value(ml_mode).run()
                assert not at.exception, f"AI Forecasting '{ml_mode}' raised: {at.exception}"

