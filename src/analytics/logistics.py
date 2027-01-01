"""Module 6: Logistics & Delivery Performance Analytics.

STRICT DENOMINATOR DISCIPLINE:
- Delivery duration, on-time rate, late rate, and delay days ONLY evaluate
  orders where `order_status == 'delivered'` AND both actual delivery and
  estimated delivery timestamps are non-null (`eligible_delivered_orders`).
- Undelivered orders (`shipped`, `processing`, `invoiced`, `canceled`,
  `unavailable`, etc.) are NEVER classified as late delivered orders.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _eligible_delivered_mask(fact_orders: pd.DataFrame) -> pd.Series:
    return (
        fact_orders["is_delivered"].fillna(False).astype(bool)
        & fact_orders["order_delivered_customer_date"].notna()
        & fact_orders["order_estimated_delivery_date"].notna()
    )


def compute_logistics_summary(fact_orders: pd.DataFrame) -> dict[str, float | int]:
    """Compute platform-wide delivery SLA and cancellation KPIs."""
    if fact_orders.empty:
        return {
            "total_orders": 0,
            "eligible_delivered_orders": 0,
            "undelivered_excluded_from_sla": 0,
            "on_time_delivered_orders": 0,
            "late_delivered_orders": 0,
            "on_time_delivery_rate_pct": 0.0,
            "late_delivery_rate_pct": 0.0,
            "avg_delivery_days": 0.0,
            "median_delivery_days": 0.0,
            "avg_estimated_delivery_days": 0.0,
            "avg_delay_days_all_delivered": 0.0,
            "avg_delay_days_late_only": 0.0,
            "canceled_orders": 0,
            "unavailable_orders": 0,
            "cancellation_plus_unavailable_rate_pct": 0.0,
        }

    total_orders = int(len(fact_orders))
    elig_mask = _eligible_delivered_mask(fact_orders)
    elig = fact_orders.loc[elig_mask]
    elig_count = int(len(elig))

    late_mask = elig["is_delivered_late"].fillna(False).astype(bool)
    late_df = elig.loc[late_mask]
    late_count = int(len(late_df))
    ontime_count = elig_count - late_count

    canceled = int((fact_orders["order_status"] == "canceled").sum())
    unavailable = int((fact_orders["order_status"] == "unavailable").sum())

    return {
        "total_orders": total_orders,
        "eligible_delivered_orders": elig_count,
        "undelivered_excluded_from_sla": total_orders - elig_count,
        "on_time_delivered_orders": ontime_count,
        "late_delivered_orders": late_count,
        "on_time_delivery_rate_pct": round(100.0 * ontime_count / elig_count, 2)
        if elig_count
        else 0.0,
        "late_delivery_rate_pct": round(100.0 * late_count / elig_count, 2)
        if elig_count
        else 0.0,
        "avg_delivery_days": round(float(elig["delivery_days"].mean()), 2) if elig_count else 0.0,
        "median_delivery_days": round(float(elig["delivery_days"].median()), 2)
        if elig_count
        else 0.0,
        "avg_estimated_delivery_days": round(float(elig["estimated_delivery_days"].mean()), 2)
        if elig_count
        else 0.0,
        "avg_delay_days_all_delivered": round(float(elig["delivery_delay_days"].mean()), 2)
        if elig_count
        else 0.0,
        "avg_delay_days_late_only": round(float(late_df["delivery_delay_days"].mean()), 2)
        if late_count
        else 0.0,
        "canceled_orders": canceled,
        "unavailable_orders": unavailable,
        "cancellation_plus_unavailable_rate_pct": round(
            100.0 * (canceled + unavailable) / total_orders, 2
        )
        if total_orders
        else 0.0,
    }


def compute_delivery_by_state(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Compute eligible delivered SLA metrics grouped by customer state."""
    if fact_orders.empty:
        return pd.DataFrame(
            columns=[
                "customer_state",
                "eligible_delivered_orders",
                "on_time_orders",
                "late_orders",
                "on_time_delivery_rate_pct",
                "late_delivery_rate_pct",
                "avg_delivery_days",
                "avg_estimated_days",
                "avg_delay_days_all_delivered",
                "avg_delay_days_late_only",
            ]
        )

    elig = fact_orders.loc[_eligible_delivered_mask(fact_orders)].copy()
    if elig.empty:
        return pd.DataFrame()

    elig["is_late_bool"] = elig["is_delivered_late"].fillna(False).astype(bool)
    elig["delay_late_only"] = np.where(elig["is_late_bool"], elig["delivery_delay_days"], np.nan)

    by_state = elig.groupby("customer_state", as_index=False).agg(
        eligible_delivered_orders=("order_id", "count"),
        late_orders=("is_late_bool", lambda s: int(s.sum())),
        avg_delivery_days=("delivery_days", "mean"),
        avg_estimated_days=("estimated_delivery_days", "mean"),
        avg_delay_days_all_delivered=("delivery_delay_days", "mean"),
        avg_delay_days_late_only=("delay_late_only", "mean"),
    )
    by_state["on_time_orders"] = by_state["eligible_delivered_orders"] - by_state["late_orders"]
    denom = by_state["eligible_delivered_orders"].replace(0, np.nan)
    by_state["on_time_delivery_rate_pct"] = (by_state["on_time_orders"] / denom * 100.0).round(2)
    by_state["late_delivery_rate_pct"] = (by_state["late_orders"] / denom * 100.0).round(2)
    for col in (
        "avg_delivery_days",
        "avg_estimated_days",
        "avg_delay_days_all_delivered",
        "avg_delay_days_late_only",
    ):
        by_state[col] = by_state[col].round(2)

    return by_state.sort_values("late_delivery_rate_pct", ascending=False).reset_index(drop=True)


def compute_cancellation_analysis(fact_orders: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Break down canceled and unavailable orders by month and customer state."""
    if fact_orders.empty:
        empty = pd.DataFrame()
        return {"by_month": empty, "by_state": empty}

    df = fact_orders.copy()
    df["is_canceled_exact"] = df["order_status"] == "canceled"
    df["is_unavailable_exact"] = df["order_status"] == "unavailable"
    df["is_lost"] = df["is_canceled_exact"] | df["is_unavailable_exact"]
    df["lost_item_gmv"] = np.where(df["is_lost"], df["items_total"], 0.0)

    def _agg(group_col: str, rename_to: str) -> pd.DataFrame:
        out = df.groupby(group_col, as_index=False).agg(
            total_orders=("order_id", "count"),
            canceled_orders=("is_canceled_exact", lambda s: int(s.sum())),
            unavailable_orders=("is_unavailable_exact", lambda s: int(s.sum())),
            total_lost_orders=("is_lost", lambda s: int(s.sum())),
            lost_item_gmv=("lost_item_gmv", "sum"),
        )
        out["cancellation_rate_pct"] = (
            out["canceled_orders"] / out["total_orders"].replace(0, np.nan) * 100.0
        ).round(2)
        out["combined_loss_rate_pct"] = (
            out["total_lost_orders"] / out["total_orders"].replace(0, np.nan) * 100.0
        ).round(2)
        out["lost_item_gmv"] = out["lost_item_gmv"].round(2)
        return out.rename(columns={group_col: rename_to})

    by_month = _agg("purchase_year_month", "year_month").sort_values("year_month").reset_index(drop=True)
    by_state = (
        _agg("customer_state", "customer_state")
        .sort_values("combined_loss_rate_pct", ascending=False)
        .reset_index(drop=True)
    )
    return {"by_month": by_month, "by_state": by_state}


def compute_satisfaction_by_delivery_outcome(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Compare review scores across delivered on-time, delivered late, canceled, and pending."""
    if fact_orders.empty:
        return pd.DataFrame()

    df = fact_orders.copy()
    is_elig = _eligible_delivered_mask(df)
    conditions = [
        df["is_canceled"].fillna(False).astype(bool),
        is_elig & df["is_delivered_late"].fillna(False).astype(bool),
        is_elig & (~df["is_delivered_late"].fillna(True).astype(bool)),
    ]
    choices = ["Canceled / Unavailable", "Delivered Late", "Delivered On Time"]
    df["delivery_outcome"] = np.select(conditions, choices, default="In Transit / Pending")
    df["is_low_score"] = df["latest_review_score"].notna() & (df["latest_review_score"] <= 2)
    df["is_five_star"] = df["latest_review_score"].notna() & (df["latest_review_score"] == 5)
    df["has_latest_score"] = df["latest_review_score"].notna()

    out = df.groupby("delivery_outcome", as_index=False).agg(
        total_orders=("order_id", "count"),
        reviewed_orders=("has_latest_score", lambda s: int(s.sum())),
        avg_review_score=("avg_review_score", "mean"),
        low_score_orders=("is_low_score", lambda s: int(s.sum())),
        five_star_orders=("is_five_star", lambda s: int(s.sum())),
    )
    denom = out["reviewed_orders"].replace(0, np.nan)
    out["low_score_pct"] = (out["low_score_orders"] / denom * 100.0).round(2)
    out["five_star_pct"] = (out["five_star_orders"] / denom * 100.0).round(2)
    out["avg_review_score"] = out["avg_review_score"].round(2)
    return out.sort_values("total_orders", ascending=False).reset_index(drop=True)
