"""Automated unit tests for ingestion, cleaning, validation, reconciliation & SQLite idempotency.

All fixtures in this test module are clearly labeled SYNTHETIC test records.
No real Olist records are fabricated or modified here.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import text

from database.connection import create_sqlite_engine
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.ingestion.download_dataset import (
    check_raw_dataset,
    format_manual_download_instructions,
)
from src.ingestion.load_db import load_bundle_to_sqlite
from src.ingestion.loader import SchemaValidationError, read_raw_csv
from src.ingestion.schemas import RAW_TABLE_SPECS
from src.preprocessing.cleaners import clean_all_tables
from src.validation.checks import run_data_quality_checks
from src.validation.report import build_report_payload, write_quality_reports


def test_read_raw_csv_preserves_zip_leading_zeros(tmp_path: Path) -> None:
    csv_path = tmp_path / "olist_customers_dataset.csv"
    csv_path.write_text(
        "customer_id,customer_unique_id,customer_zip_code_prefix,customer_city,customer_state\n"
        "C1,U1,01001,sao paulo,sp\n",
        encoding="utf-8",
    )

    df = read_raw_csv(csv_path, RAW_TABLE_SPECS["customers"], chunk_size=10)
    assert len(df) == 1
    assert df.loc[0, "customer_zip_code_prefix"] == "01001"


def test_read_raw_csv_raises_on_missing_required_column(tmp_path: Path) -> None:
    csv_path = tmp_path / "olist_customers_dataset.csv"
    csv_path.write_text("customer_id,customer_city\nC1,sp\n", encoding="utf-8")

    with pytest.raises(SchemaValidationError, match="customer_unique_id"):
        read_raw_csv(csv_path, RAW_TABLE_SPECS["customers"])


def test_clean_pipeline_prevents_fanout_and_handles_edge_cases() -> None:
    raw = generate_synthetic_olist_tables(n_orders=20, seed=7)

    # Inject controlled synthetic edge cases:
    # 1. Exact duplicate customer row
    raw["customers"] = pd.concat([raw["customers"], raw["customers"].iloc[[0]]], ignore_index=True)

    # 2. Multi-item + split-payment order reconciliation check
    raw["customers"] = pd.concat(
        [
            raw["customers"],
            pd.DataFrame(
                [
                    {
                        "customer_id": "CUST_FANOUT_1",
                        "customer_unique_id": "UNIQ_REPEAT_X",
                        "customer_zip_code_prefix": "1001",
                        "customer_city": "sao paulo",
                        "customer_state": "sp",
                    },
                    {
                        "customer_id": "CUST_FANOUT_2",
                        "customer_unique_id": "UNIQ_REPEAT_X",
                        "customer_zip_code_prefix": "1001",
                        "customer_city": "sao paulo",
                        "customer_state": "sp",
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    raw["orders"] = pd.concat(
        [
            raw["orders"],
            pd.DataFrame(
                [
                    {
                        "order_id": "ORD_FANOUT",
                        "customer_id": "CUST_FANOUT_1",
                        "order_status": "delivered",
                        "order_purchase_timestamp": "2018-01-10 10:00:00",
                        "order_approved_at": "2018-01-10 11:00:00",
                        "order_delivered_carrier_date": "2018-01-12 09:00:00",
                        "order_delivered_customer_date": "2018-01-15 14:00:00",
                        "order_estimated_delivery_date": "2018-01-25 00:00:00",
                    },
                    {
                        # Repeat order with reversed delivery date anomaly
                        "order_id": "ORD_REPEAT_ANOMALY",
                        "customer_id": "CUST_FANOUT_2",
                        "order_status": "delivered",
                        "order_purchase_timestamp": "2018-02-10 10:00:00",
                        "order_approved_at": "2018-02-10 09:00:00",
                        "order_delivered_carrier_date": "2018-02-12 09:00:00",
                        "order_delivered_customer_date": "2018-02-15 14:00:00",
                        "order_estimated_delivery_date": "2018-02-20 00:00:00",
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    prod_id = str(raw["products"].loc[0, "product_id"])
    seller_id = str(raw["sellers"].loc[0, "seller_id"])
    raw["order_items"] = pd.concat(
        [
            raw["order_items"],
            pd.DataFrame(
                [
                    {
                        "order_id": "ORD_FANOUT",
                        "order_item_id": 1,
                        "product_id": prod_id,
                        "seller_id": seller_id,
                        "shipping_limit_date": "2018-01-14 00:00:00",
                        "price": 100.0,
                        "freight_value": 10.0,
                    },
                    {
                        "order_id": "ORD_FANOUT",
                        "order_item_id": 2,
                        "product_id": prod_id,
                        "seller_id": seller_id,
                        "shipping_limit_date": "2018-01-14 00:00:00",
                        "price": 50.0,
                        "freight_value": 0.0,  # valid free shipping
                    },
                    {
                        # Invalid negative price must be excluded
                        "order_id": "ORD_FANOUT",
                        "order_item_id": 3,
                        "product_id": prod_id,
                        "seller_id": seller_id,
                        "shipping_limit_date": "2018-01-14 00:00:00",
                        "price": -25.0,
                        "freight_value": 5.0,
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    raw["order_payments"] = pd.concat(
        [
            raw["order_payments"],
            pd.DataFrame(
                [
                    {
                        "order_id": "ORD_FANOUT",
                        "payment_sequential": 1,
                        "payment_type": "voucher",
                        "payment_installments": 1,
                        "payment_value": 60.0,
                    },
                    {
                        "order_id": "ORD_FANOUT",
                        "payment_sequential": 2,
                        "payment_type": "credit_card",
                        "payment_installments": 2,
                        "payment_value": 100.0,
                    },
                    {
                        # Invalid negative payment must be excluded
                        "order_id": "ORD_FANOUT",
                        "payment_sequential": 3,
                        "payment_type": "credit_card",
                        "payment_installments": 1,
                        "payment_value": -10.0,
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    # 3. Shared review_id across two orders must BOTH be retained
    raw["order_reviews"] = pd.concat(
        [
            raw["order_reviews"],
            pd.DataFrame(
                [
                    {
                        "review_id": "SHARED_REV",
                        "order_id": "ORD_FANOUT",
                        "review_score": 5,
                        "review_comment_title": "Great!",
                        "review_comment_message": "Fast delivery",
                        "review_creation_date": "2018-01-16 00:00:00",
                        "review_answer_timestamp": "2018-01-17 00:00:00",
                    },
                    {
                        "review_id": "SHARED_REV",
                        "order_id": "ORD_REPEAT_ANOMALY",
                        "review_score": 4,
                        "review_comment_title": None,
                        "review_comment_message": None,
                        "review_creation_date": "2018-02-16 00:00:00",
                        "review_answer_timestamp": "2018-02-17 00:00:00",
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    # 4. Out-of-Brazil geolocation outlier must be excluded
    raw["geolocation"] = pd.concat(
        [
            raw["geolocation"],
            pd.DataFrame(
                [
                    {
                        "geolocation_zip_code_prefix": "99999",
                        "geolocation_lat": 48.8566,
                        "geolocation_lng": 2.3522,
                        "geolocation_city": "Paris",
                        "geolocation_state": "XX",
                    }
                ]
            ),
        ],
        ignore_index=True,
    )

    bundle = clean_all_tables(raw)
    checks, recon = run_data_quality_checks(bundle)

    assert recon.is_reconciled is True
    assert bundle.summaries["customers"].exact_duplicates_removed == 1
    assert bundle.summaries["order_items"].invalid_records["invalid_or_negative_price"] == 1
    assert bundle.summaries["order_payments"].invalid_records["invalid_or_negative_payment_value"] == 1
    assert "99999" not in set(bundle.tables["geolocation"]["geolocation_zip_code_prefix"])

    # Anti-fan-out assertion on ORD_FANOUT
    fanout_row = bundle.tables["fact_orders"].loc[
        bundle.tables["fact_orders"]["order_id"] == "ORD_FANOUT"
    ].iloc[0]
    assert float(fanout_row["items_total"]) == pytest.approx(150.0)
    assert float(fanout_row["freight_total"]) == pytest.approx(10.0)
    assert float(fanout_row["payment_total"]) == pytest.approx(160.0)
    assert int(fanout_row["items_count"]) == 2
    assert int(fanout_row["payments_count"]) == 2

    # Shared review_id preserved on both orders; casing preserved
    shared_reviews = bundle.tables["order_reviews"].loc[
        bundle.tables["order_reviews"]["review_id"] == "SHARED_REV"
    ]
    assert len(shared_reviews) == 2
    assert (
        shared_reviews.loc[shared_reviews["order_id"] == "ORD_FANOUT", "review_comment_message"].iloc[0]
        == "Fast delivery"
    )

    # Repeat customer tracked via customer_unique_id + anomaly flag set
    repeat_row = bundle.tables["fact_orders"].loc[
        bundle.tables["fact_orders"]["order_id"] == "ORD_REPEAT_ANOMALY"
    ].iloc[0]
    assert bool(repeat_row["is_repeat_customer_order"]) is True
    assert int(repeat_row["customer_order_seq"]) == 2
    assert bool(repeat_row["has_timeline_anomaly"]) is True

    # Ensure zero FAIL checks
    assert all(c.status != "FAIL" for c in checks)


def test_sqlite_load_is_idempotent_and_writes_reports(tmp_path: Path) -> None:
    raw = generate_synthetic_olist_tables(n_orders=40, seed=42)
    bundle = clean_all_tables(raw)
    checks, recon = run_data_quality_checks(bundle)

    db_path = tmp_path / "demo.db"
    engine = create_sqlite_engine(db_path)

    # Run load twice to verify idempotency (zero duplicate rows on rerun)
    counts_first = load_bundle_to_sqlite(
        engine=engine,
        bundle=bundle,
        checks=checks,
        reconciliation=recon,
        run_id="test_run_1",
        data_source=DEMO_SOURCE_LABEL,
        duration_seconds=0.1,
    )
    counts_second = load_bundle_to_sqlite(
        engine=engine,
        bundle=bundle,
        checks=checks,
        reconciliation=recon,
        run_id="test_run_2",
        data_source=DEMO_SOURCE_LABEL,
        duration_seconds=0.1,
    )
    assert counts_first == counts_second

    with engine.connect() as conn:
        fact_count = int(conn.execute(text("SELECT COUNT(*) FROM fact_orders")).scalar_one())
    assert fact_count == len(bundle.tables["fact_orders"])
    engine.dispose()

    payload = build_report_payload(bundle, checks, recon, DEMO_SOURCE_LABEL, "test_run_2")
    json_path, md_path = write_quality_reports(payload, tmp_path / "reports", "demo_dq_report")
    assert json_path.is_file()
    assert md_path.is_file()
    md_text = md_path.read_text(encoding="utf-8")
    assert "Financial & Order Count Reconciliation" in md_text
    assert "Unmatched Foreign Keys" in md_text


def test_missing_dataset_reports_manual_instructions(tmp_path: Path) -> None:
    availability = check_raw_dataset(tmp_path)
    assert availability.is_complete is False
    assert len(availability.missing_files) == 9
    msg = format_manual_download_instructions(tmp_path, availability.missing_files)
    assert "https://www.kaggle.com/olistbr/brazilian-ecommerce" in msg
    assert "olist_orders_dataset.csv" in msg
