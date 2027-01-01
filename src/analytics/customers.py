"""Module 2: Customer Analytics.

ALL customer counts, repeat purchase rates, lifetime spending, and acquisition
trends strictly group by `customer_unique_id` (person-level identifier),
NEVER by per-order `customer_id`.
"""

from __future__ import annotations

import pandas as pd


def compute_customer_summary(fact_orders: pd.DataFrame) -> dict[str, float | int]:
    """Compute headline customer KPIs strictly at `customer_unique_id` grain."""
    if fact_orders.empty:
        return {
            "total_unique_customers": 0,
            "new_only_customers": 0,
            "returning_customers": 0,
            "repeat_purchase_rate_pct": 0.0,
            "avg_orders_per_customer": 0.0,
            "avg_lifetime_item_gmv": 0.0,
            "median_lifetime_item_gmv": 0.0,
            "avg_lifetime_payments": 0.0,
        }

    cust = fact_orders.groupby("customer_unique_id", as_index=False).agg(
        total_orders=("order_id", "count"),
        lifetime_item_gmv=("items_total", "sum"),
        lifetime_payments=("payment_total", "sum"),
    )
    total_unique = int(len(cust))
    returning = int((cust["total_orders"] >= 2).sum())
    new_only = total_unique - returning

    return {
        "total_unique_customers": total_unique,
        "new_only_customers": new_only,
        "returning_customers": returning,
        "repeat_purchase_rate_pct": round(100.0 * returning / total_unique, 2) if total_unique else 0.0,
        "avg_orders_per_customer": round(float(cust["total_orders"].mean()), 4),
        "avg_lifetime_item_gmv": round(float(cust["lifetime_item_gmv"].mean()), 2),
        "median_lifetime_item_gmv": round(float(cust["lifetime_item_gmv"].median()), 2),
        "avg_lifetime_payments": round(float(cust["lifetime_payments"].mean()), 2),
    }


def compute_customer_lifetime_table(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Build per-customer historical lifetime summary keyed by `customer_unique_id`."""
    if fact_orders.empty:
        return pd.DataFrame(
            columns=[
                "customer_unique_id",
                "first_order_at",
                "last_order_at",
                "acquisition_month",
                "total_orders",
                "is_returning_customer",
                "lifetime_item_gmv",
                "lifetime_freight",
                "lifetime_gross_value",
                "lifetime_payments",
                "avg_order_item_gmv",
                "customer_state",
            ]
        )

    ordered = fact_orders.sort_values(["customer_unique_id", "order_purchase_timestamp"])
    lt = ordered.groupby("customer_unique_id", as_index=False).agg(
        first_order_at=("order_purchase_timestamp", "min"),
        last_order_at=("order_purchase_timestamp", "max"),
        acquisition_month=("cohort_year_month", "min"),
        total_orders=("order_id", "count"),
        lifetime_item_gmv=("items_total", "sum"),
        lifetime_freight=("freight_total", "sum"),
        lifetime_gross_value=("gross_order_value", "sum"),
        lifetime_payments=("payment_total", "sum"),
        customer_state=("customer_state", "last"),
    )
    lt["is_returning_customer"] = lt["total_orders"] >= 2
    for col in ("lifetime_item_gmv", "lifetime_freight", "lifetime_gross_value", "lifetime_payments"):
        lt[col] = lt[col].round(2)
    lt["avg_order_item_gmv"] = (lt["lifetime_item_gmv"] / lt["total_orders"]).round(2)
    return lt.sort_values("lifetime_item_gmv", ascending=False).reset_index(drop=True)


def compute_purchase_frequency_distribution(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Return distribution of customer purchase frequencies (1, 2, 3, 4+ orders)."""
    if fact_orders.empty:
        return pd.DataFrame(columns=["order_count_bucket", "customer_count", "customer_share_pct"])

    counts = fact_orders.groupby("customer_unique_id")["order_id"].count()
    buckets = counts.apply(lambda n: str(n) if n <= 3 else "4+")
    dist = (
        buckets.value_counts()
        .rename_axis("order_count_bucket")
        .reset_index(name="customer_count")
    )
    order_map = {"1": 1, "2": 2, "3": 3, "4+": 4}
    dist["_sort"] = dist["order_count_bucket"].map(order_map)
    dist = dist.sort_values("_sort").drop(columns=["_sort"]).reset_index(drop=True)
    total = int(dist["customer_count"].sum())
    dist["customer_share_pct"] = (dist["customer_count"] / total * 100.0).round(2) if total else 0.0
    return dist


def compute_customer_geography(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Customer distribution and historical spend by Brazilian state."""
    if fact_orders.empty:
        return pd.DataFrame(
            columns=[
                "customer_state",
                "unique_customers",
                "customer_share_pct",
                "total_orders",
                "returning_customers",
                "repeat_purchase_rate_pct",
                "state_item_gmv",
            ]
        )

    cust_state = (
        fact_orders.sort_values("order_purchase_timestamp")
        .groupby("customer_unique_id", as_index=False)
        .agg(
            customer_state=("customer_state", "last"),
            orders_count=("order_id", "count"),
            lifetime_item_gmv=("items_total", "sum"),
        )
    )
    geo = (
        cust_state.groupby("customer_state", as_index=False)
        .agg(
            unique_customers=("customer_unique_id", "count"),
            total_orders=("orders_count", "sum"),
            returning_customers=("orders_count", lambda s: int((s >= 2).sum())),
            state_item_gmv=("lifetime_item_gmv", "sum"),
        )
        .sort_values("unique_customers", ascending=False)
        .reset_index(drop=True)
    )
    total_cust = int(geo["unique_customers"].sum())
    geo["customer_share_pct"] = (
        (geo["unique_customers"] / total_cust * 100.0).round(2) if total_cust else 0.0
    )
    geo["repeat_purchase_rate_pct"] = (
        (geo["returning_customers"] / geo["unique_customers"].replace(0, pd.NA) * 100.0).round(2)
    )
    geo["state_item_gmv"] = geo["state_item_gmv"].round(2)
    return geo


def compute_monthly_acquisition_and_retention(fact_orders: pd.DataFrame) -> pd.DataFrame:
    """Monthly active, newly acquired (first observed purchase), and returning customers."""
    if fact_orders.empty:
        return pd.DataFrame(
            columns=[
                "year_month",
                "active_unique_customers",
                "new_customers",
                "returning_customers",
                "returning_share_pct",
            ]
        )

    cust_month = fact_orders.groupby(
        ["purchase_year_month", "customer_unique_id"], as_index=False
    ).agg(cohort_year_month=("cohort_year_month", "min"))

    cust_month["is_new"] = cust_month["purchase_year_month"] == cust_month["cohort_year_month"]

    monthly = (
        cust_month.groupby("purchase_year_month", as_index=False)
        .agg(
            active_unique_customers=("customer_unique_id", "count"),
            new_customers=("is_new", lambda s: int(s.sum())),
            returning_customers=("is_new", lambda s: int((~s).sum())),
        )
        .rename(columns={"purchase_year_month": "year_month"})
        .sort_values("year_month")
        .reset_index(drop=True)
    )
    monthly["returning_share_pct"] = (
        monthly["returning_customers"] / monthly["active_unique_customers"].replace(0, pd.NA) * 100.0
    ).round(2)
    return monthly
