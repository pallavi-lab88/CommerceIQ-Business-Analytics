"""Module 1: Sales Analytics.

IMPORTANT FINANCIAL DISTINCTION:
- Item GMV (`items_total`): Sum of product item prices (`order_items.price`).
- Freight Charges (`freight_total`): Sum of shipping fees (`order_items.freight_value`).
- Gross Order Value (`gross_order_value`): Item GMV + Freight Charges.
- Customer Payments (`payment_total`): Sum of payment transactions (`order_payments.payment_value`).

GMV is NOT company profit or net revenue. The Olist dataset does not contain
COGS, marketplace commissions, refunds, marketing spend, or operating costs.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_sales_summary(fact_orders: pd.DataFrame) -> dict[str, float | int]:
    """Compute headline sales KPIs from grain-safe `fact_orders` (1 row per order_id)."""
    if fact_orders.empty:
        return {
            "total_orders": 0,
            "delivered_orders": 0,
            "canceled_or_unavailable_orders": 0,
            "item_gmv": 0.0,
            "freight_charges": 0.0,
            "gross_order_value": 0.0,
            "customer_payments": 0.0,
            "payment_minus_gross_diff": 0.0,
            "aov_item_gmv": 0.0,
            "aov_gross_order_value": 0.0,
            "freight_share_of_gross_pct": 0.0,
        }

    total_orders = int(len(fact_orders))
    delivered_orders = int(fact_orders["is_delivered"].fillna(False).astype(bool).sum())
    canceled_orders = int(fact_orders["is_canceled"].fillna(False).astype(bool).sum())
    item_gmv = round(float(fact_orders["items_total"].sum()), 2)
    freight = round(float(fact_orders["freight_total"].sum()), 2)
    gross_val = round(float(fact_orders["gross_order_value"].sum()), 2)
    payments = round(float(fact_orders["payment_total"].sum()), 2)

    orders_with_items = int((fact_orders["items_total"] > 0).sum())
    denom = orders_with_items if orders_with_items > 0 else total_orders

    return {
        "total_orders": total_orders,
        "delivered_orders": delivered_orders,
        "canceled_or_unavailable_orders": canceled_orders,
        "item_gmv": item_gmv,
        "freight_charges": freight,
        "gross_order_value": gross_val,
        "customer_payments": payments,
        "payment_minus_gross_diff": round(payments - gross_val, 2),
        "aov_item_gmv": round(item_gmv / denom, 2) if denom else 0.0,
        "aov_gross_order_value": round(gross_val / denom, 2) if denom else 0.0,
        "freight_share_of_gross_pct": round(100.0 * freight / gross_val, 2) if gross_val else 0.0,
    }


def compute_monthly_sales_trends(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Compute monthly GMV, freight, payments, orders, AOV, MoM and YoY growth.

    YoY growth is computed ONLY when the exact comparable period (year-1, month)
    exists in the dataset; otherwise it is left as NaN.
    """
    if fact_orders.empty:
        return pd.DataFrame(
            columns=[
                "year_month",
                "total_orders",
                "delivered_orders",
                "unique_customers",
                "item_gmv",
                "freight_charges",
                "gross_order_value",
                "customer_payments",
                "aov_item_gmv",
                "mom_gmv_growth_pct",
                "yoy_gmv_growth_pct",
            ]
        )

    monthly = (
        fact_orders.groupby("purchase_year_month", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            delivered_orders=("is_delivered", lambda s: int(s.fillna(False).astype(bool).sum())),
            unique_customers=("customer_unique_id", "nunique"),
            item_gmv=("items_total", "sum"),
            freight_charges=("freight_total", "sum"),
            gross_order_value=("gross_order_value", "sum"),
            customer_payments=("payment_total", "sum"),
        )
        .rename(columns={"purchase_year_month": "year_month"})
        .sort_values("year_month")
        .reset_index(drop=True)
    )

    for col in ("item_gmv", "freight_charges", "gross_order_value", "customer_payments"):
        monthly[col] = monthly[col].round(2)

    monthly["aov_item_gmv"] = (monthly["item_gmv"] / monthly["total_orders"].replace(0, np.nan)).round(2)

    # Exact month-over-month check using Period arithmetic so missing gap months stay NaN
    period_idx = pd.PeriodIndex(monthly["year_month"], freq="M")
    gmv_by_period = pd.Series(monthly["item_gmv"].to_numpy(), index=period_idx)

    prev_month_gmv = pd.Series(
        [gmv_by_period.get(p - 1, np.nan) for p in period_idx], index=monthly.index
    )
    prev_year_gmv = pd.Series(
        [gmv_by_period.get(p - 12, np.nan) for p in period_idx], index=monthly.index
    )

    monthly["mom_gmv_growth_pct"] = np.where(
        prev_month_gmv.notna() & (prev_month_gmv > 0),
        ((monthly["item_gmv"] - prev_month_gmv) / prev_month_gmv) * 100.0,
        np.nan,
    )
    monthly["yoy_gmv_growth_pct"] = np.where(
        prev_year_gmv.notna() & (prev_year_gmv > 0),
        ((monthly["item_gmv"] - prev_year_gmv) / prev_year_gmv) * 100.0,
        np.nan,
    )
    monthly["mom_gmv_growth_pct"] = monthly["mom_gmv_growth_pct"].round(2)
    monthly["yoy_gmv_growth_pct"] = monthly["yoy_gmv_growth_pct"].round(2)
    return monthly


def compute_top_categories(
    order_items: pd.DataFrame,
    products: pd.DataFrame,
    top_n: int = 10,
) -> pd.DataFrame:
    """Rank top product categories by Item GMV without duplicating order totals."""
    if order_items.empty or products.empty:
        return pd.DataFrame(
            columns=[
                "category_name_en",
                "orders_count",
                "items_sold",
                "item_gmv",
                "freight_charges",
                "gross_value",
                "gmv_share_pct",
            ]
        )

    merged = order_items.merge(
        products[["product_id", "category_name_en"]],
        on="product_id",
        how="left",
    )
    merged["category_name_en"] = merged["category_name_en"].fillna("unknown")

    grouped = (
        merged.groupby("category_name_en", as_index=False)
        .agg(
            orders_count=("order_id", "nunique"),
            items_sold=("order_item_id", "count"),
            item_gmv=("price", "sum"),
            freight_charges=("freight_value", "sum"),
        )
        .sort_values("item_gmv", ascending=False)
        .reset_index(drop=True)
    )
    grouped["gross_value"] = (grouped["item_gmv"] + grouped["freight_charges"]).round(2)
    grouped["item_gmv"] = grouped["item_gmv"].round(2)
    grouped["freight_charges"] = grouped["freight_charges"].round(2)
    total_gmv = float(grouped["item_gmv"].sum())
    grouped["gmv_share_pct"] = (
        (grouped["item_gmv"] / total_gmv * 100.0).round(2) if total_gmv > 0 else 0.0
    )
    return grouped.head(top_n).reset_index(drop=True)


def compute_regional_sales(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sales performance by customer state."""
    if fact_orders.empty:
        return pd.DataFrame(
            columns=[
                "customer_state",
                "total_orders",
                "unique_customers",
                "item_gmv",
                "freight_charges",
                "gross_order_value",
                "customer_payments",
                "aov_item_gmv",
                "gmv_share_pct",
            ]
        )

    regional = (
        fact_orders.groupby("customer_state", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            unique_customers=("customer_unique_id", "nunique"),
            item_gmv=("items_total", "sum"),
            freight_charges=("freight_total", "sum"),
            gross_order_value=("gross_order_value", "sum"),
            customer_payments=("payment_total", "sum"),
        )
        .sort_values("item_gmv", ascending=False)
        .reset_index(drop=True)
    )
    for col in ("item_gmv", "freight_charges", "gross_order_value", "customer_payments"):
        regional[col] = regional[col].round(2)
    regional["aov_item_gmv"] = (
        regional["item_gmv"] / regional["total_orders"].replace(0, np.nan)
    ).round(2)
    total_gmv = float(regional["item_gmv"].sum())
    regional["gmv_share_pct"] = (
        (regional["item_gmv"] / total_gmv * 100.0).round(2) if total_gmv > 0 else 0.0
    )
    return regional


def compute_payment_distribution(order_payments: pd.DataFrame) -> pd.DataFrame:
    """Summarize payment methods, shares, and average installments."""
    if order_payments.empty:
        return pd.DataFrame(
            columns=[
                "payment_type",
                "payment_records",
                "unique_orders",
                "total_payment_value",
                "avg_payment_value",
                "avg_installments",
                "payment_share_pct",
            ]
        )

    payments = (
        order_payments.groupby("payment_type", as_index=False)
        .agg(
            payment_records=("order_id", "count"),
            unique_orders=("order_id", "nunique"),
            total_payment_value=("payment_value", "sum"),
            avg_payment_value=("payment_value", "mean"),
            avg_installments=("payment_installments", "mean"),
        )
        .sort_values("total_payment_value", ascending=False)
        .reset_index(drop=True)
    )
    payments["total_payment_value"] = payments["total_payment_value"].round(2)
    payments["avg_payment_value"] = payments["avg_payment_value"].round(2)
    payments["avg_installments"] = payments["avg_installments"].round(2)
    total_paid = float(payments["total_payment_value"].sum())
    payments["payment_share_pct"] = (
        (payments["total_payment_value"] / total_paid * 100.0).round(2) if total_paid > 0 else 0.0
    )
    return payments
