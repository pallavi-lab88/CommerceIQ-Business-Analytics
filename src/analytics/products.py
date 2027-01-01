"""Module 7: Product & Category Analytics (including Pareto 80/20 Analysis).

Joins `order_items` rolled up to `(entity, order_id)` against grain-safe
`fact_orders.avg_review_score` to avoid double-counting multi-item reviews.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _apply_pareto_classification(df: pd.DataFrame, gmv_col: str = "item_gmv") -> pd.DataFrame:
    """Sort descending by GMV and add sales share %, cumulative %, and ABC Pareto class."""
    out = df.sort_values(gmv_col, ascending=False).reset_index(drop=True)
    total = float(out[gmv_col].sum())
    if total <= 0:
        out["gmv_share_pct"] = 0.0
        out["cumulative_gmv_pct"] = 0.0
        out["pareto_class"] = "C (Bottom 5%)"
        return out

    out["gmv_share_pct"] = (out[gmv_col] / total * 100.0).round(2)
    out["cumulative_gmv_pct"] = (out[gmv_col].cumsum() / total * 100.0).round(2)

    # Prior cumulative share ensures the item that crosses 80% stays in Class A.
    prior_cum = (out[gmv_col].cumsum() - out[gmv_col]) / total * 100.0
    out["pareto_class"] = np.where(
        prior_cum < 80.0,
        "A (Top 80%)",
        np.where(prior_cum < 95.0, "B (80-95%)", "C (Bottom 5%)"),
    )
    return out


def compute_category_performance(
    order_items: pd.DataFrame,
    products: pd.DataFrame,
    fact_orders: pd.DataFrame,
) -> pd.DataFrame:
    """Compute category sales contribution, ASP, freight ratio, review, and Pareto class."""
    if order_items.empty or products.empty or fact_orders.empty:
        return pd.DataFrame()

    items = order_items.merge(
        products[["product_id", "category_name_en"]],
        on="product_id",
        how="left",
    )
    items["category_name_en"] = items["category_name_en"].fillna("unknown")

    cat_order = items.groupby(["category_name_en", "order_id"], as_index=False).agg(
        items_sold=("order_item_id", "count"),
        item_gmv=("price", "sum"),
        freight_charges=("freight_value", "sum"),
        unique_products=("product_id", "nunique"),
    )
    cat_order = cat_order.merge(
        fact_orders[["order_id", "avg_review_score", "is_canceled"]],
        on="order_id",
        how="inner",
    )

    cat = cat_order.groupby("category_name_en", as_index=False).agg(
        orders_count=("order_id", "nunique"),
        items_sold=("items_sold", "sum"),
        item_gmv=("item_gmv", "sum"),
        freight_charges=("freight_charges", "sum"),
        avg_review_score=("avg_review_score", "mean"),
        canceled_orders=("is_canceled", lambda s: int(s.fillna(False).astype(bool).sum())),
    )
    cat["item_gmv"] = cat["item_gmv"].round(2)
    cat["freight_charges"] = cat["freight_charges"].round(2)
    cat["avg_selling_price"] = (cat["item_gmv"] / cat["items_sold"].replace(0, np.nan)).round(2)
    cat["freight_to_gmv_pct"] = (
        cat["freight_charges"] / cat["item_gmv"].replace(0, np.nan) * 100.0
    ).round(2)
    cat["cancellation_rate_pct"] = (
        cat["canceled_orders"] / cat["orders_count"].replace(0, np.nan) * 100.0
    ).round(2)
    cat["avg_review_score"] = cat["avg_review_score"].round(2)

    return _apply_pareto_classification(cat, gmv_col="item_gmv")


def compute_product_performance(
    order_items: pd.DataFrame,
    products: pd.DataFrame,
    fact_orders: pd.DataFrame,
) -> pd.DataFrame:
    """Compute SKU-level GMV, ASP, sales contribution, reviews, and Pareto ABC class."""
    if order_items.empty or products.empty or fact_orders.empty:
        return pd.DataFrame()

    prod_order = order_items.groupby(["product_id", "order_id"], as_index=False).agg(
        items_sold=("order_item_id", "count"),
        item_gmv=("price", "sum"),
        freight_charges=("freight_value", "sum"),
    )
    prod_order = prod_order.merge(
        fact_orders[["order_id", "avg_review_score"]],
        on="order_id",
        how="inner",
    )

    agg = prod_order.groupby("product_id", as_index=False).agg(
        orders_count=("order_id", "nunique"),
        items_sold=("items_sold", "sum"),
        item_gmv=("item_gmv", "sum"),
        freight_charges=("freight_charges", "sum"),
        avg_review_score=("avg_review_score", "mean"),
    )
    agg = agg.merge(
        products[["product_id", "category_name_en"]],
        on="product_id",
        how="left",
    )
    agg["category_name_en"] = agg["category_name_en"].fillna("unknown")
    agg["item_gmv"] = agg["item_gmv"].round(2)
    agg["freight_charges"] = agg["freight_charges"].round(2)
    agg["avg_selling_price"] = (agg["item_gmv"] / agg["items_sold"].replace(0, np.nan)).round(2)
    agg["avg_review_score"] = agg["avg_review_score"].round(2)

    return _apply_pareto_classification(agg, gmv_col="item_gmv")


def get_top_and_bottom_products(
    product_perf: pd.DataFrame,
    n: int = 10,
    min_items_for_bottom: int = 1,
) -> dict[str, pd.DataFrame]:
    """Return top-N and bottom-N products by Item GMV."""
    if product_perf.empty:
        return {"top": pd.DataFrame(), "bottom": pd.DataFrame()}

    top_df = product_perf.head(n).reset_index(drop=True)
    eligible_bottom = product_perf[product_perf["items_sold"] >= min_items_for_bottom]
    bottom_df = (
        eligible_bottom.sort_values(["item_gmv", "items_sold"], ascending=[True, True])
        .head(n)
        .reset_index(drop=True)
    )
    return {"top": top_df, "bottom": bottom_df}
