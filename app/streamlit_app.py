"""CommerceIQ – Enterprise E-Commerce Business Intelligence Web Application.

Optimized for free-tier hosting (Streamlit Community Cloud) & 8 GB RAM laptops:
- Loads ONLY the currently selected page module via lazy imports.
- Reuses immutable dataset objects via `@st.cache_resource`.
- Caches filtered views, insights, and CSV bytes via `@st.cache_data`.

Launch locally (Windows PowerShell):
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import importlib
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st  # noqa: E402

from app.data_service import (  # noqa: E402
    apply_global_filters,
    get_filter_bounds,
    load_cached_dataset,
)
from app.ui_theme import inject_custom_css  # noqa: E402
from src.config import load_settings  # noqa: E402

# Map page titles to (module_path, function_name) for true lazy imports.
PAGE_SPECS: dict[str, tuple[str, str]] = {
    "Executive Overview": ("app.pages_views.executive_overview", "render_executive_overview"),
    "Sales Intelligence": ("app.pages_views.sales_intelligence", "render_sales_intelligence"),
    "Customer Intelligence": (
        "app.pages_views.customer_intelligence",
        "render_customer_intelligence",
    ),
    "Seller Intelligence": ("app.pages_views.seller_intelligence", "render_seller_intelligence"),
    "Logistics Intelligence": (
        "app.pages_views.logistics_intelligence",
        "render_logistics_intelligence",
    ),
    "AI Forecasting": ("app.pages_views.ai_forecasting", "render_ai_forecasting"),
    "Data Quality": ("app.pages_views.data_quality", "render_data_quality"),
    "Business Recommendations": (
        "app.pages_views.business_recommendations",
        "render_business_recommendations",
    ),
}


def _load_page_renderer(page_name: str) -> Callable[[Any, Any], None]:
    """Import and return ONLY the selected dashboard page renderer."""
    module_path, func_name = PAGE_SPECS[page_name]
    module = importlib.import_module(module_path)
    return getattr(module, func_name)


# Lazy registry kept exported for test/inspection compatibility.
PAGES: dict[str, Callable[[Any, Any], None]] = {
    name: (lambda view, ds, _n=name: _load_page_renderer(_n)(view, ds)) for name in PAGE_SPECS
}


def main() -> None:
    st.set_page_config(
        page_title="CommerceIQ – E-Commerce BI",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()
    settings = load_settings()

    with st.sidebar:
        st.markdown("## CommerceIQ")
        st.caption("AI-Powered E-Commerce Business Intelligence")
        st.markdown("---")

        selected_page = st.radio(
            "Navigation",
            options=list(PAGE_SPECS.keys()),
            index=0,
        )
        st.markdown("---")

        use_demo = st.toggle(
            "Preview Synthetic Demo Mode",
            value=settings.demo_mode,
            help=(
                "Explicitly opt in to clearly labeled synthetic demo data when real Olist "
                "processed tables or PostgreSQL are unavailable."
            ),
        )

    # Load immutable dataset once per process via @st.cache_resource
    try:
        with st.spinner("Loading CommerceIQ warehouse data..."):
            dataset = load_cached_dataset(use_demo_mode=use_demo)
    except FileNotFoundError as exc:
        st.error(f"Dataset not found: {exc}")
        st.markdown(
            """
            ### How to Load Real Data
            1. Download the [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/olistbr/brazilian-ecommerce) and extract all 9 CSV files into `data/raw/`.
            2. Run: `python -m src.ingestion.pipeline` (PostgreSQL) or `python -m src.ingestion.pipeline --skip-db` (Parquet).
            3. Refresh this page.

            *Or enable **Preview Synthetic Demo Mode** in the left sidebar to inspect the UI with clearly labeled synthetic records.*
            """
        )
        return
    except Exception as exc:
        st.error(f"Unable to load analytics data: {exc}")
        return

    min_dt, max_dt, all_categories, all_states = get_filter_bounds(dataset)

    filter_signature = f"{dataset.data_source}_{min_dt}_{max_dt}"
    if st.session_state.get("ciq_filter_sig") != filter_signature:
        st.session_state["ciq_filter_sig"] = filter_signature
        st.session_state["ciq_date_range"] = (min_dt, max_dt)
        st.session_state["ciq_categories"] = []
        st.session_state["ciq_states"] = []

    with st.sidebar:
        st.markdown("### Global Filters")
        if st.button("Reset Filters", use_container_width=True):
            st.session_state["ciq_date_range"] = (min_dt, max_dt)
            st.session_state["ciq_categories"] = []
            st.session_state["ciq_states"] = []
            st.rerun()

        date_val = st.date_input(
            "Purchase Date Range",
            min_value=min_dt,
            max_value=max_dt,
            key="ciq_date_range",
        )
        if isinstance(date_val, tuple) and len(date_val) == 2:
            start_dt, end_dt = date_val
        elif isinstance(date_val, tuple) and len(date_val) == 1:
            start_dt, end_dt = date_val[0], date_val[0]
        else:
            start_dt, end_dt = date_val, date_val

        selected_categories = st.multiselect(
            "Product Categories",
            options=all_categories,
            key="ciq_categories",
            placeholder="All categories",
        )
        selected_states = st.multiselect(
            "Customer States",
            options=all_states,
            key="ciq_states",
            placeholder="All states",
        )

        st.markdown("---")
        st.caption(f"Backend: `{dataset.backend}`")
        st.caption(f"Source: `{dataset.data_source}`")
        st.caption("Developer: Pallavi B R")

    filtered_view = apply_global_filters(
        dataset=dataset,
        start_date=start_dt,
        end_date=end_dt,
        selected_categories=selected_categories,
        selected_states=selected_states,
    )

    # Import and render ONLY the selected page module
    _load_page_renderer(selected_page)(filtered_view, dataset)


if __name__ == "__main__":
    main()
