"""Module 3: RFM (Recency, Frequency, Monetary) Analysis & Segmentation.

Strictly operates at `customer_unique_id` grain (NOT per-order `customer_id`).

SCORING THRESHOLDS (explicitly documented and deterministic):
- Recency Score (R, 1–5; 5 = most recent):
    Uses quantile quintiles across customers' recency_days (lower days = higher score).
    When sample size < 5 or quantile edges collapse, falls back to rank-based percentile bins.
- Frequency Score (F, 1–5; 5 = highest order count):
    Because most e-commerce marketplace buyers in Olist purchase once, quantile cuts
    collapse on ties. Therefore, explicit business thresholds are used:
      1 order -> F=1 | 2 orders -> F=2 | 3 orders -> F=3 | 4 orders -> F=4 | 5+ orders -> F=5
- Monetary Score (M, 1–5; 5 = highest historical Item GMV):
    Uses quantile quintiles across customers' historical Item GMV (higher GMV = higher score).

SEGMENT DEFINITIONS (evaluated in priority order):
- Champions:             R >= 4 AND F >= 2 AND M >= 4
- Loyal Customers:       F >= 3 AND R >= 3
- Potential Loyalists:   R >= 4 AND F == 2 (or R >= 4 AND F == 1 AND M >= 4)
- New Customers:         R >= 4 AND F == 1 AND M <= 3
- At Risk:               R == 2 OR (R == 3 AND (F >= 2 OR M >= 3))
- Hibernating Customers: All remaining low-recency / inactive customers (typically R == 1)
"""

from __future__ import annotations

import pandas as pd

RFM_SEGMENT_ORDER: tuple[str, ...] = (
    "Champions",
    "Loyal Customers",
    "Potential Loyalists",
    "New Customers",
    "At Risk",
    "Hibernating Customers",
)


def _score_quintile_rank(series: pd.Series, higher_is_better: bool) -> pd.Series:
    """Assign tie-safe quintile scores in [1, 5] using average percentile rank."""
    if series.empty:
        return pd.Series(dtype="int64")
    pct_rank = series.rank(method="average", pct=True)
    if not higher_is_better:
        pct_rank = 1.0 - pct_rank + (1.0 / max(len(series), 1))
    scores = pd.cut(
        pct_rank.clip(0.0, 1.0),
        bins=[0.0, 0.2, 0.4, 0.6, 0.8, 1.00001],
        labels=[1, 2, 3, 4, 5],
        include_lowest=True,
    )
    return scores.astype("int64")


def _score_frequency_threshold(frequency: pd.Series) -> pd.Series:
    """Deterministic business thresholds for marketplace repeat-order frequency."""
    return frequency.clip(lower=1, upper=5).astype("int64")


def assign_rfm_segment(r_score: int, f_score: int, m_score: int) -> str:
    """Map (R, F, M) integer scores in 1..5 to a named business segment."""
    if r_score >= 4 and f_score >= 2 and m_score >= 4:
        return "Champions"
    if f_score >= 3 and r_score >= 3:
        return "Loyal Customers"
    if r_score >= 4 and (f_score == 2 or (f_score == 1 and m_score >= 4)):
        return "Potential Loyalists"
    if r_score >= 4 and f_score == 1:
        return "New Customers"
    if r_score == 2 or (r_score == 3 and (f_score >= 2 or m_score >= 3)):
        return "At Risk"
    return "Hibernating Customers"


def compute_rfm_scores(
    fact_orders: pd.DataFrame,
    reference_date: pd.Timestamp | None = None,
    include_canceled: bool = False,
) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Compute customer-level RFM metrics, 1–5 scores, and business segments."""
    if fact_orders.empty:
        return (
            pd.DataFrame(
                columns=[
                    "customer_unique_id",
                    "recency_days",
                    "frequency",
                    "monetary_item_gmv",
                    "monetary_payments",
                    "r_score",
                    "f_score",
                    "m_score",
                    "rfm_code",
                    "segment",
                ]
            ),
            pd.Timestamp.today().normalize(),
        )

    df = fact_orders if include_canceled else fact_orders[~fact_orders["is_canceled"]].copy()
    if df.empty:
        df = fact_orders.copy()

    as_of = (
        pd.Timestamp(reference_date)
        if reference_date is not None
        else df["order_purchase_timestamp"].max() + pd.Timedelta(days=1)
    )

    rfm = df.groupby("customer_unique_id", as_index=False).agg(
        last_purchase_at=("order_purchase_timestamp", "max"),
        frequency=("order_id", "nunique"),
        monetary_item_gmv=("items_total", "sum"),
        monetary_payments=("payment_total", "sum"),
    )
    rfm["recency_days"] = (as_of - rfm["last_purchase_at"]).dt.days.clip(lower=0).astype("int64")
    rfm["monetary_item_gmv"] = rfm["monetary_item_gmv"].round(2)
    rfm["monetary_payments"] = rfm["monetary_payments"].round(2)

    rfm["r_score"] = _score_quintile_rank(rfm["recency_days"], higher_is_better=False)
    rfm["f_score"] = _score_frequency_threshold(rfm["frequency"])
    rfm["m_score"] = _score_quintile_rank(rfm["monetary_item_gmv"], higher_is_better=True)
    rfm["rfm_code"] = (
        rfm["r_score"].astype(str) + rfm["f_score"].astype(str) + rfm["m_score"].astype(str)
    )
    rfm["segment"] = [
        assign_rfm_segment(int(r), int(f), int(m))
        for r, f, m in zip(rfm["r_score"], rfm["f_score"], rfm["m_score"], strict=True)
    ]
    return rfm.sort_values(["m_score", "f_score", "r_score"], ascending=False).reset_index(drop=True), as_of


def summarize_rfm_segments(rfm_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize customer count, share %, average R/F/M, and historical GMV per segment."""
    if rfm_df.empty:
        return pd.DataFrame(
            columns=[
                "segment",
                "customer_count",
                "customer_share_pct",
                "avg_recency_days",
                "avg_frequency",
                "avg_monetary_item_gmv",
                "total_monetary_item_gmv",
                "gmv_share_pct",
            ]
        )

    summary = rfm_df.groupby("segment", as_index=False).agg(
        customer_count=("customer_unique_id", "count"),
        avg_recency_days=("recency_days", "mean"),
        avg_frequency=("frequency", "mean"),
        avg_monetary_item_gmv=("monetary_item_gmv", "mean"),
        total_monetary_item_gmv=("monetary_item_gmv", "sum"),
    )
    total_cust = int(summary["customer_count"].sum())
    total_gmv = float(summary["total_monetary_item_gmv"].sum())
    summary["customer_share_pct"] = (
        (summary["customer_count"] / total_cust * 100.0).round(2) if total_cust else 0.0
    )
    summary["gmv_share_pct"] = (
        (summary["total_monetary_item_gmv"] / total_gmv * 100.0).round(2) if total_gmv else 0.0
    )
    for col in ("avg_recency_days", "avg_frequency", "avg_monetary_item_gmv", "total_monetary_item_gmv"):
        summary[col] = summary[col].round(2)

    order_map = {seg: idx for idx, seg in enumerate(RFM_SEGMENT_ORDER)}
    summary["_sort"] = summary["segment"].map(order_map).fillna(99)
    return summary.sort_values("_sort").drop(columns=["_sort"]).reset_index(drop=True)
