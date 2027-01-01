"""Automated data quality checks and financial reconciliation validators."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from src.ingestion.schemas import ALLOWED_ORDER_STATUSES
from src.preprocessing.cleaners import CleanedBundle

MONETARY_TOLERANCE = 0.01


@dataclass(frozen=True)
class QualityCheckResult:
    """Result of a single data quality or reconciliation assertion."""

    check_name: str
    table_name: str
    status: str  # PASS | WARN | FAIL
    metric_value: str
    threshold: str
    details: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class ReconciliationSummary:
    """Order count and financial total reconciliation across grain levels."""

    orders_count_clean: int
    fact_orders_count: int
    items_total_raw_grain: float
    items_total_fact_grain: float
    freight_total_raw_grain: float
    freight_total_fact_grain: float
    payment_total_raw_grain: float
    payment_total_fact_grain: float
    gross_order_value_fact: float
    payment_vs_gross_diff: float
    is_reconciled: bool

    def to_dict(self) -> dict[str, int | float | bool]:
        return asdict(self)


def compute_reconciliation(bundle: CleanedBundle) -> ReconciliationSummary:
    """Compare totals at transactional grain against reporting `fact_orders` grain."""
    orders = bundle.tables["orders"]
    order_items = bundle.tables["order_items"]
    order_payments = bundle.tables["order_payments"]
    fact = bundle.tables["fact_orders"]

    items_total_raw = round(float(order_items["price"].sum()), 2) if not order_items.empty else 0.0
    items_total_fact = round(float(fact["items_total"].sum()), 2) if not fact.empty else 0.0
    freight_raw = round(float(order_items["freight_value"].sum()), 2) if not order_items.empty else 0.0
    freight_fact = round(float(fact["freight_total"].sum()), 2) if not fact.empty else 0.0
    pay_raw = round(float(order_payments["payment_value"].sum()), 2) if not order_payments.empty else 0.0
    pay_fact = round(float(fact["payment_total"].sum()), 2) if not fact.empty else 0.0
    gross_fact = round(float(fact["gross_order_value"].sum()), 2) if not fact.empty else 0.0

    reconciled = (
        len(orders) == len(fact)
        and abs(items_total_raw - items_total_fact) <= MONETARY_TOLERANCE
        and abs(freight_raw - freight_fact) <= MONETARY_TOLERANCE
        and abs(pay_raw - pay_fact) <= MONETARY_TOLERANCE
    )

    return ReconciliationSummary(
        orders_count_clean=len(orders),
        fact_orders_count=len(fact),
        items_total_raw_grain=items_total_raw,
        items_total_fact_grain=items_total_fact,
        freight_total_raw_grain=freight_raw,
        freight_total_fact_grain=freight_fact,
        payment_total_raw_grain=pay_raw,
        payment_total_fact_grain=pay_fact,
        gross_order_value_fact=gross_fact,
        payment_vs_gross_diff=round(pay_fact - gross_fact, 2),
        is_reconciled=reconciled,
    )


def _pk_check(df: pd.DataFrame, table_name: str, pk_cols: list[str]) -> QualityCheckResult:
    null_pk = int(df[pk_cols].isna().any(axis=1).sum())
    dup_pk = int(df.duplicated(subset=pk_cols).sum())
    issues = null_pk + dup_pk
    status = "PASS" if issues == 0 else "FAIL"
    return QualityCheckResult(
        check_name=f"pk_unique_not_null({', '.join(pk_cols)})",
        table_name=table_name,
        status=status,
        metric_value=f"nulls={null_pk}, dups={dup_pk}",
        threshold="0 nulls, 0 dups",
        details="Primary key columns must be non-null and unique.",
    )


def run_data_quality_checks(bundle: CleanedBundle) -> tuple[list[QualityCheckResult], ReconciliationSummary]:
    """Execute automated quality assertions and reconciliation across cleaned tables."""
    t = bundle.tables
    checks: list[QualityCheckResult] = [
        _pk_check(t["category_translation"], "category_translation", ["product_category_name"]),
        _pk_check(t["customers"], "customers", ["customer_id"]),
        _pk_check(t["sellers"], "sellers", ["seller_id"]),
        _pk_check(t["geolocation"], "geolocation", ["geolocation_zip_code_prefix"]),
        _pk_check(t["products"], "products", ["product_id"]),
        _pk_check(t["orders"], "orders", ["order_id"]),
        _pk_check(t["order_items"], "order_items", ["order_id", "order_item_id"]),
        _pk_check(t["order_payments"], "order_payments", ["order_id", "payment_sequential"]),
        _pk_check(t["order_reviews"], "order_reviews", ["review_id", "order_id"]),
        _pk_check(t["fact_orders"], "fact_orders", ["order_id"]),
    ]

    # Numeric validity checks
    neg_price = int((t["order_items"]["price"] < 0).sum()) if not t["order_items"].empty else 0
    neg_freight = (
        int((t["order_items"]["freight_value"] < 0).sum()) if not t["order_items"].empty else 0
    )
    neg_payment = (
        int((t["order_payments"]["payment_value"] < 0).sum())
        if not t["order_payments"].empty
        else 0
    )
    checks.extend(
        [
            QualityCheckResult(
                "non_negative_price",
                "order_items",
                "PASS" if neg_price == 0 else "FAIL",
                str(neg_price),
                "0",
                "Item prices must be >= 0.",
            ),
            QualityCheckResult(
                "non_negative_freight",
                "order_items",
                "PASS" if neg_freight == 0 else "FAIL",
                str(neg_freight),
                "0",
                "Freight values must be >= 0.",
            ),
            QualityCheckResult(
                "non_negative_payment",
                "order_payments",
                "PASS" if neg_payment == 0 else "FAIL",
                str(neg_payment),
                "0",
                "Payment values must be >= 0.",
            ),
        ]
    )

    # Review score domain check [1..5]
    bad_review = (
        int((~t["order_reviews"]["review_score"].between(1, 5)).sum())
        if not t["order_reviews"].empty
        else 0
    )
    checks.append(
        QualityCheckResult(
            "review_score_domain_1_5",
            "order_reviews",
            "PASS" if bad_review == 0 else "FAIL",
            str(bad_review),
            "0",
            "Review scores must be integers from 1 to 5.",
        )
    )

    # Order status enum check
    bad_status = (
        int((~t["orders"]["order_status"].isin(ALLOWED_ORDER_STATUSES)).sum())
        if not t["orders"].empty
        else 0
    )
    checks.append(
        QualityCheckResult(
            "allowed_order_statuses",
            "orders",
            "PASS" if bad_status == 0 else "WARN",
            str(bad_status),
            "0",
            "All order_status values should belong to documented Olist statuses.",
        )
    )

    # Delivery timeline anomaly awareness (WARN instead of FAIL; flagged in orders table)
    timeline_anomalies = (
        int(t["orders"]["has_timeline_anomaly"].sum()) if not t["orders"].empty else 0
    )
    checks.append(
        QualityCheckResult(
            "delivery_timeline_consistency",
            "orders",
            "PASS" if timeline_anomalies == 0 else "WARN",
            str(timeline_anomalies),
            "0 (flagged if > 0)",
            "Orders with reversed timestamps are preserved and flagged via has_timeline_anomaly.",
        )
    )

    # Delivered orders missing delivery timestamp
    deliv_missing = (
        int(
            (
                (t["orders"]["order_status"] == "delivered")
                & t["orders"]["order_delivered_customer_date"].isna()
            ).sum()
        )
        if not t["orders"].empty
        else 0
    )
    checks.append(
        QualityCheckResult(
            "delivered_orders_have_delivery_date",
            "orders",
            "PASS" if deliv_missing == 0 else "WARN",
            str(deliv_missing),
            "0",
            "Non-delivered orders legitimately allow NULL delivery dates; delivered ones are audited.",
        )
    )

    # Hard foreign key checks after enforcement
    for fk_label, unmatched_count in bundle.unmatched_foreign_keys.items():
        is_soft = "(soft)" in fk_label
        status = "PASS" if unmatched_count == 0 else "WARN"
        checks.append(
            QualityCheckResult(
                check_name=f"raw_fk_check: {fk_label}",
                table_name=fk_label.split(".")[0],
                status=status,
                metric_value=str(unmatched_count),
                threshold="0",
                details=(
                    "Soft ZIP-prefix gap retained for transparency."
                    if is_soft
                    else "Orphan child rows detected before hard FK exclusion."
                ),
            )
        )

    # Reconciliation checks
    recon = compute_reconciliation(bundle)
    checks.extend(
        [
            QualityCheckResult(
                "reconcile_order_count",
                "fact_orders",
                "PASS" if recon.orders_count_clean == recon.fact_orders_count else "FAIL",
                f"orders={recon.orders_count_clean}, fact={recon.fact_orders_count}",
                "exact match",
                "fact_orders must have exact 1:1 row grain with cleaned orders.",
            ),
            QualityCheckResult(
                "reconcile_items_total",
                "fact_orders",
                "PASS"
                if abs(recon.items_total_raw_grain - recon.items_total_fact_grain)
                <= MONETARY_TOLERANCE
                else "FAIL",
                f"items={recon.items_total_raw_grain:.2f}, fact={recon.items_total_fact_grain:.2f}",
                f"abs diff <= {MONETARY_TOLERANCE}",
                "Sum of item prices must match after order-grain aggregation.",
            ),
            QualityCheckResult(
                "reconcile_freight_total",
                "fact_orders",
                "PASS"
                if abs(recon.freight_total_raw_grain - recon.freight_total_fact_grain)
                <= MONETARY_TOLERANCE
                else "FAIL",
                f"freight={recon.freight_total_raw_grain:.2f}, fact={recon.freight_total_fact_grain:.2f}",
                f"abs diff <= {MONETARY_TOLERANCE}",
                "Sum of freight values must match after order-grain aggregation.",
            ),
            QualityCheckResult(
                "reconcile_payment_total",
                "fact_orders",
                "PASS"
                if abs(recon.payment_total_raw_grain - recon.payment_total_fact_grain)
                <= MONETARY_TOLERANCE
                else "FAIL",
                f"payments={recon.payment_total_raw_grain:.2f}, fact={recon.payment_total_fact_grain:.2f}",
                f"abs diff <= {MONETARY_TOLERANCE}",
                "Sum of payment values must match after order-grain aggregation.",
            ),
        ]
    )

    return checks, recon
