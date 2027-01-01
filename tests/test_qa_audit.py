"""QA Audit, Edge-Case, Security, Reproducibility & Clean-Install Smoke Tests.

Uses strictly small, clearly labeled SYNTHETIC fixtures — zero restricted
datasets or private credentials required.
"""

from __future__ import annotations

import re

import pandas as pd
import pytest
from sqlalchemy import create_engine

from app.data_service import get_filter_bounds
from database.connection import test_connection as check_db_connection
from src.analytics import AnalyticsDataset
from src.config import PROJECT_ROOT
from src.forecasting.customer_segmentation import (
    SILHOUETTE_MAX_SAMPLE,
    run_customer_segmentation,
)
from src.forecasting.delivery_delay import run_delivery_delay_prediction
from src.forecasting.sales_forecasting import run_sales_forecasting
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.ingestion.schemas import RAW_TABLE_SPECS
from src.preprocessing.cleaners import clean_all_tables
from src.validation.checks import run_data_quality_checks


def test_empty_datasets_clean_validate_and_filter_bounds_without_crash() -> None:
    empty_raw = {
        name: pd.DataFrame(columns=list(spec.required_columns))
        for name, spec in RAW_TABLE_SPECS.items()
    }
    bundle = clean_all_tables(empty_raw)
    checks, recon = run_data_quality_checks(bundle)

    assert len(bundle.tables["fact_orders"]) == 0
    assert recon.is_reconciled is True
    assert all(c.status != "FAIL" for c in checks)

    ds = AnalyticsDataset(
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
        backend="empty_unit_test",
    )
    min_dt, max_dt, cats, states = get_filter_bounds(ds)
    assert min_dt == max_dt
    assert cats == []
    assert states == []


def test_invalid_timestamps_and_invalid_numeric_types_are_handled() -> None:
    raw = generate_synthetic_olist_tables(n_orders=10, seed=1)
    # Inject invalid timestamp on purchase (must be excluded) & approved (counted as unparseable)
    bad_order = raw["orders"].iloc[0].to_dict()
    bad_order["order_id"] = "ORD_BAD_TS"
    bad_order["order_purchase_timestamp"] = "not-a-timestamp"
    bad_order["order_approved_at"] = "2099-99-99"
    raw["orders"] = pd.concat([raw["orders"], pd.DataFrame([bad_order])], ignore_index=True)

    # Inject invalid order_item_id (0, 1.5) & non-numeric price ("abc")
    base_item = raw["order_items"].iloc[0].to_dict()
    bad_items = pd.DataFrame(
        [
            {**base_item, "order_item_id": 0, "price": 50.0},
            {**base_item, "order_item_id": 1.5, "price": 50.0},
            {**base_item, "order_item_id": 99, "price": "abc"},
        ]
    )
    raw["order_items"] = pd.concat([raw["order_items"], bad_items], ignore_index=True)

    # Inject invalid payment_sequential (-1)
    base_pay = raw["order_payments"].iloc[0].to_dict()
    bad_pay = pd.DataFrame([{**base_pay, "payment_sequential": -1, "payment_value": 25.0}])
    raw["order_payments"] = pd.concat([raw["order_payments"], bad_pay], ignore_index=True)

    bundle = clean_all_tables(raw)
    assert "ORD_BAD_TS" not in set(bundle.tables["orders"]["order_id"])
    assert bundle.summaries["orders"].invalid_records.get("unparseable_timestamp_order_purchase_timestamp", 0) >= 1
    assert bundle.summaries["order_items"].invalid_records.get("missing_order_item_identifiers", 0) >= 2
    assert bundle.summaries["order_items"].invalid_records.get("invalid_or_negative_price", 0) >= 1
    assert bundle.summaries["order_payments"].invalid_records.get("missing_payment_pk", 0) >= 1


def test_database_connection_failure_returns_false_cleanly() -> None:
    pytest.importorskip("psycopg2")
    # Intentionally unreachable port on loopback fails fast without leaking credentials
    bad_engine = create_engine(
        "postgresql+psycopg2://nouser:nopass@127.0.0.1:1/nodb",
        connect_args={"connect_timeout": 1},
    )
    try:
        assert check_db_connection(bad_engine) is False
    finally:
        bad_engine.dispose()


def test_ml_modules_handle_empty_data_without_crashing() -> None:
    empty_raw = {
        name: pd.DataFrame(columns=list(spec.required_columns))
        for name, spec in RAW_TABLE_SPECS.items()
    }
    bundle = clean_all_tables(empty_raw)
    assert run_sales_forecasting(bundle.tables["fact_orders"])["status"] == "INSUFFICIENT_DATA"
    assert run_customer_segmentation(bundle.tables["fact_orders"])["status"] == "INSUFFICIENT_DATA"
    assert (
        run_delivery_delay_prediction(
            bundle.tables["fact_orders"],
            bundle.tables["order_items"],
            bundle.tables["products"],
            bundle.tables["sellers"],
        )["status"]
        == "INFEASIBLE"
    )


def test_ml_pipeline_is_reproducible_with_fixed_seed() -> None:
    bundle = clean_all_tables(generate_synthetic_olist_tables(n_orders=200, seed=42))
    fc1 = run_sales_forecasting(bundle.tables["fact_orders"], freq="W-MON", horizon=4, random_seed=42)
    fc2 = run_sales_forecasting(bundle.tables["fact_orders"], freq="W-MON", horizon=4, random_seed=42)
    assert fc1["selected_model"] == fc2["selected_model"]
    assert fc1["future_forecast"] == fc2["future_forecast"]

    km1 = run_customer_segmentation(bundle.tables["fact_orders"], k_range=(2, 3), random_seed=42)
    km2 = run_customer_segmentation(bundle.tables["fact_orders"], k_range=(2, 3), random_seed=42)
    assert km1["selected_k"] == km2["selected_k"]
    assert km1["best_silhouette_score"] == km2["best_silhouette_score"]


def test_security_hygiene_and_memory_guardrails() -> None:
    # No committed kaggle.json files inside repository root
    assert list(PROJECT_ROOT.rglob("kaggle.json")) == []

    # .gitignore protects secrets, raw data, and binaries
    gi = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    for token in (".env", "kaggle.json", "data/raw/*.csv", "data/processed/*.parquet", "*.joblib"):
        assert token in gi

    # Zero hardcoded password assignments in production code
    secret_re = re.compile(
        r"""(?i)(password\s*=\s*['"][^'"]+['"]|api_key\s*=\s*['"][^'"]+['"]|kaggle_key\s*=\s*['"][^'"]+['"])"""
    )
    for folder in ("src", "app", "database"):
        for path in (PROJECT_ROOT / folder).rglob("*.py"):
            content = path.read_text(encoding="utf-8")
            assert not secret_re.search(content), f"Potential hardcoded secret in {path}"

    # Memory guardrail for 8 GB RAM Windows laptop
    assert SILHOUETTE_MAX_SAMPLE <= 10_000


def test_project_has_clean_install_files() -> None:
    for rel in (
        "requirements.txt",
        "pyproject.toml",
        ".env.example",
        ".gitignore",
        "README.md",
        "LICENSE",
        ".github/workflows/ci.yml",
        "sql/01_schema_postgres.sql",
        "sql/02_analytical_views_postgres.sql",
        "sql/03_business_queries_postgres.sql",
        "app/streamlit_app.py",
    ):
        assert (PROJECT_ROOT / rel).is_file(), f"Missing clean-install file: {rel}"
