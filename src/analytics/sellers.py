"""Module 5: Seller Analytics.

Avoids double-counting reviews or order counts on multi-seller orders by rolling
up `order_items` to `(seller_id, order_id)` grain BEFORE joining order-level
attributes from `fact_orders` (1 row per `order_id`).
Delivery metrics use ONLY eligible delivered orders with non-null delivery and
estimated timestamps as denominators.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_seller_performance(
    order_items: pd.DataFrame,
    sellers: pd.DataFrame,
    fact_orders: pd.DataFrame,
    min_orders_for_review_rank: int = 10,
) -> pd.DataFrame:
    """Compute seller KPIs, delivery metrics, cancellation rate, and rankings."""
    if order_items.empty or sellers.empty or fact_orders.empty:
        return pd.DataFrame(
            columns=[
                "seller_id",
                "seller_city",
                "seller_state",
                "total_orders",
                "exclusive_orders",
                "multi_seller_orders",
                "total_items_sold",
                "item_gmv",
                "freight_charges",
                "avg_item_price",
                "eligible_delivered_orders",
                "on_time_delivery_rate_pct",
                "late_delivery_rate_pct",
                "avg_delivery_days",
                "avg_delay_days",
                "canceled_orders",
                "cancellation_rate_pct",
                "reviewed_orders",
                "avg_review_score",
                "gmv_rank",
                "order_volume_rank",
                "review_rank",
            ]
        )

    # Identify seller count per order so multi-seller orders are explicitly tracked.
    seller_count_per_order = (
        order_items.groupby("order_id")["seller_id"].nunique().rename("order_seller_count")
    )

    seller_order = order_items.groupby(["seller_id", "order_id"], as_index=False).agg(
        seller_items_in_order=("order_item_id", "count"),
        seller_item_gmv=("price", "sum"),
        seller_freight=("freight_value", "sum"),
    )
    seller_order = seller_order.merge(seller_count_per_order, on="order_id", how="left")
    seller_order["is_multi_seller_order"] = seller_order["order_seller_count"] > 1

    # Join grain-safe order-level outcomes from fact_orders (1 row per order_id).
    order_attrs = fact_orders[
        [
            "order_id",
            "is_delivered",
            "is_canceled",
            "delivery_days",
            "delivery_delay_days",
            "is_delivered_late",
            "avg_review_score",
            "review_count",
        ]
    ]
    merged = seller_order.merge(order_attrs, on="order_id", how="inner")

    merged["is_eligible_delivered"] = (
        merged["is_delivered"].fillna(False).astype(bool)
        & merged["is_delivered_late"].notna()
    )
    merged["is_late_delivered"] = merged["is_eligible_delivered"] & (
        merged["is_delivered_late"].fillna(False).astype(bool)
    )
    merged["is_ontime_delivered"] = merged["is_eligible_delivered"] & (
        ~merged["is_delivered_late"].fillna(True).astype(bool)
    )
    merged["is_canceled_bool"] = merged["is_canceled"].fillna(False).astype(bool)
    merged["has_review"] = merged["avg_review_score"].notna()

    # Keep delivery metrics restricted strictly to eligible delivered orders.
    merged["eligible_delivery_days"] = np.where(
        merged["is_eligible_delivered"], merged["delivery_days"], np.nan
    )
    merged["eligible_delay_days"] = np.where(
        merged["is_eligible_delivered"], merged["delivery_delay_days"], np.nan
    )

    agg = merged.groupby("seller_id", as_index=False).agg(
        total_orders=("order_id", "nunique"),
        multi_seller_orders=("is_multi_seller_order", lambda s: int(s.sum())),
        total_items_sold=("seller_items_in_order", "sum"),
        item_gmv=("seller_item_gmv", "sum"),
        freight_charges=("seller_freight", "sum"),
        eligible_delivered_orders=("is_eligible_delivered", lambda s: int(s.sum())),
        ontime_orders=("is_ontime_delivered", lambda s: int(s.sum())),
        late_orders=("is_late_delivered", lambda s: int(s.sum())),
        avg_delivery_days=("eligible_delivery_days", "mean"),
        avg_delay_days=("eligible_delay_days", "mean"),
        canceled_orders=("is_canceled_bool", lambda s: int(s.sum())),
        reviewed_orders=("has_review", lambda s: int(s.sum())),
        avg_review_score=("avg_review_score", "mean"),
    )

    agg["exclusive_orders"] = agg["total_orders"] - agg["multi_seller_orders"]
    agg["item_gmv"] = agg["item_gmv"].round(2)
    agg["freight_charges"] = agg["freight_charges"].round(2)
    agg["avg_item_price"] = (
        agg["item_gmv"] / agg["total_items_sold"].replace(0, np.nan)
    ).round(2)

    elig = agg["eligible_delivered_orders"].replace(0, np.nan)
    agg["on_time_delivery_rate_pct"] = (agg["ontime_orders"] / elig * 100.0).round(2)
    agg["late_delivery_rate_pct"] = (agg["late_orders"] / elig * 100.0).round(2)
    agg["cancellation_rate_pct"] = (
        agg["canceled_orders"] / agg["total_orders"].replace(0, np.nan) * 100.0
    ).round(2)
    agg["avg_delivery_days"] = agg["avg_delivery_days"].round(2)
    agg["avg_delay_days"] = agg["avg_delay_days"].round(2)
    agg["avg_review_score"] = agg["avg_review_score"].round(2)

    # Rankings
    agg["gmv_rank"] = agg["item_gmv"].rank(method="dense", ascending=False).astype("int64")
    agg["order_volume_rank"] = (
        agg["total_orders"].rank(method="dense", ascending=False).astype("int64")
    )
    eligible_for_review = agg["reviewed_orders"] >= min_orders_for_review_rank
    agg["review_rank"] = pd.Series(pd.NA, index=agg.index, dtype="Int64")
    if eligible_for_review.any():
        agg.loc[eligible_for_review, "review_rank"] = (
            agg.loc[eligible_for_review, "avg_review_score"]
            .rank(method="dense", ascending=False)
            .astype("Int64")
        )

    result = agg.merge(
        sellers[["seller_id", "seller_city", "seller_state"]],
        on="seller_id",
        how="left",
    ).drop(columns=["ontime_orders", "late_orders"])

    ordered_cols = [
        "seller_id",
        "seller_city",
        "seller_state",
        "total_orders",
        "exclusive_orders",
        "multi_seller_orders",
        "total_items_sold",
        "item_gmv",
        "freight_charges",
        "avg_item_price",
        "eligible_delivered_orders",
        "on_time_delivery_rate_pct",
        "late_delivery_rate_pct",
        "avg_delivery_days",
        "avg_delay_days",
        "canceled_orders",
        "cancellation_rate_pct",
        "reviewed_orders",
        "avg_review_score",
        "gmv_rank",
        "order_volume_rank",
        "review_rank",
    ]
    return result[ordered_cols].sort_values("item_gmv", ascending=False).reset_index(drop=True)
