"""Module 3: Leak-Free Delivery Delay Prediction.

PREDICTION PROBLEM:
    Predict whether a completed order will arrive AFTER its estimated delivery date.

EXPLICIT PREDICTION TIME:
    `order_approved_at` (immediately after payment approval, before carrier
    pickup or delivery).

STRICT ANTI-LEAKAGE ALLOWLIST:
    Only attributes available at or before `order_approved_at` are used:
      - Approval lag (`order_approved_at - order_purchase_timestamp`)
      - Estimated delivery window (`order_estimated_delivery_date - order_approved_at`)
      - Calendar features of approval/purchase timestamp
      - Order basket totals (items_count, unique_products, unique_sellers,
        items_total, freight_total, freight_to_item_ratio)
      - Product physical totals (total_weight_g, total_volume_cm3) known from catalog
      - Seller shipping limit buffer (`max(shipping_limit_date) - order_approved_at`)
      - Same-state seller/customer indicator & customer_state & primary_payment_type

EXPLICITLY EXCLUDED (post-approval / target-leaking):
    `order_delivered_carrier_date`, `order_delivered_customer_date`,
    `delivery_days`, `delivery_delay_days`, `is_delivered_late` (target only),
    `review_score`, `review_comment_*`, `order_status`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

logger = logging.getLogger(__name__)

NUMERIC_FEATURES: tuple[str, ...] = (
    "approval_lag_hours",
    "estimated_delivery_days_at_approval",
    "purchase_month",
    "purchase_dayofweek",
    "is_weekend",
    "items_count",
    "unique_products_count",
    "unique_sellers_count",
    "items_total",
    "freight_total",
    "freight_to_item_ratio",
    "total_weight_g",
    "total_volume_cm3",
    "max_shipping_limit_days",
    "same_state_seller_customer",
)

CATEGORICAL_FEATURES: tuple[str, ...] = (
    "customer_state",
    "primary_payment_type",
)

FORBIDDEN_LEAKY_COLUMNS: frozenset[str] = frozenset(
    {
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "delivery_days",
        "delivery_delay_days",
        "is_delivered_late",
        "avg_review_score",
        "latest_review_score",
        "review_score",
        "review_count",
        "order_status",
    }
)


def build_delay_prediction_dataset(
    fact_orders: pd.DataFrame,
    order_items: pd.DataFrame,
    products: pd.DataFrame,
    sellers: pd.DataFrame,
) -> pd.DataFrame:
    """Assemble strictly pre-dispatch features at `order_approved_at` prediction time."""
    # Eligible completed orders only (non-null approval, actual delivery, estimated delivery)
    df = fact_orders[
        fact_orders["is_delivered"].fillna(False).astype(bool)
        & fact_orders["order_approved_at"].notna()
        & fact_orders["order_delivered_customer_date"].notna()
        & fact_orders["order_estimated_delivery_date"].notna()
    ].copy()

    if df.empty:
        return pd.DataFrame()

    # Aggregate catalog physical dimensions & seller state/shipping deadline per order
    items = order_items.copy()
    if not items.empty:
        prod_dims = products[
            [
                "product_id",
                "product_weight_g",
                "product_length_cm",
                "product_height_cm",
                "product_width_cm",
            ]
        ].copy()
        prod_dims["unit_volume_cm3"] = (
            prod_dims["product_length_cm"].astype(float)
            * prod_dims["product_height_cm"].astype(float)
            * prod_dims["product_width_cm"].astype(float)
        )
        items = items.merge(
            prod_dims[["product_id", "product_weight_g", "unit_volume_cm3"]],
            on="product_id",
            how="left",
        )
        items = items.merge(
            sellers[["seller_id", "seller_state"]],
            on="seller_id",
            how="left",
        )
        items["shipping_limit_date"] = pd.to_datetime(
            items["shipping_limit_date"], errors="coerce", format="mixed"
        )
        item_agg = items.groupby("order_id", as_index=False).agg(
            total_weight_g=("product_weight_g", lambda s: s.sum(min_count=1)),
            total_volume_cm3=("unit_volume_cm3", lambda s: s.sum(min_count=1)),
            max_shipping_limit_date=("shipping_limit_date", "max"),
            primary_seller_state=("seller_state", lambda s: s.mode().iloc[0] if not s.mode().empty else pd.NA),
        )
        df = df.merge(item_agg, on="order_id", how="left")
    else:
        df["total_weight_g"] = np.nan
        df["total_volume_cm3"] = np.nan
        df["max_shipping_limit_date"] = pd.NaT
        df["primary_seller_state"] = pd.NA

    # Strictly pre-dispatch features relative to order_approved_at
    df["approval_lag_hours"] = (
        (df["order_approved_at"] - df["order_purchase_timestamp"]).dt.total_seconds() / 3600.0
    ).clip(lower=0.0)
    df["estimated_delivery_days_at_approval"] = (
        (df["order_estimated_delivery_date"] - df["order_approved_at"]).dt.total_seconds() / 86400.0
    )
    df["max_shipping_limit_days"] = (
        (df["max_shipping_limit_date"] - df["order_approved_at"]).dt.total_seconds() / 86400.0
    )
    df["purchase_month"] = df["order_purchase_timestamp"].dt.month.astype(float)
    df["purchase_dayofweek"] = df["order_purchase_timestamp"].dt.dayofweek.astype(float)
    df["is_weekend"] = (df["purchase_dayofweek"] >= 5).astype(float)
    df["freight_to_item_ratio"] = np.where(
        df["items_total"] > 0, df["freight_total"] / df["items_total"], np.nan
    )
    df["same_state_seller_customer"] = np.where(
        df["primary_seller_state"].notna() & df["customer_state"].notna(),
        (df["primary_seller_state"] == df["customer_state"]).astype(float),
        np.nan,
    )
    df["customer_state"] = df["customer_state"].fillna("UNKNOWN").astype(str)
    df["primary_payment_type"] = df["primary_payment_type"].fillna("UNKNOWN").astype(str)

    # Target variable (STRICTLY separated from feature matrix)
    df["target_is_late"] = (
        df["order_delivered_customer_date"] > df["order_estimated_delivery_date"]
    ).astype(int)

    keep_cols = (
        ["order_id", "order_purchase_timestamp", "target_is_late"]
        + list(NUMERIC_FEATURES)
        + list(CATEGORICAL_FEATURES)
    )
    return df[keep_cols].sort_values("order_purchase_timestamp").reset_index(drop=True)


def _evaluate_binary_classifier(
    model_name: str,
    split: str,
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray | None,
) -> dict[str, Any]:
    has_both_classes = len(set(y_true)) == 2
    roc = (
        round(float(roc_auc_score(y_true, y_prob)), 4)
        if has_both_classes and y_prob is not None
        else None
    )
    pr_auc = (
        round(float(average_precision_score(y_true, y_prob)), 4)
        if has_both_classes and y_prob is not None
        else None
    )
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "model_name": model_name,
        "split": split,
        "n_obs": int(len(y_true)),
        "positive_rate_pct": round(100.0 * float(y_true.mean()), 2) if len(y_true) else 0.0,
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": roc,
        "pr_auc": pr_auc,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def run_delivery_delay_prediction(
    fact_orders: pd.DataFrame,
    order_items: pd.DataFrame,
    products: pd.DataFrame,
    sellers: pd.DataFrame,
    min_rows: int = 100,
    min_positives_per_split: int = 5,
    random_seed: int = 42,
) -> dict[str, Any]:
    """Train and chronologically evaluate leak-free late-delivery classifiers."""
    dataset = build_delay_prediction_dataset(fact_orders, order_items, products, sellers)
    feature_cols = list(NUMERIC_FEATURES) + list(CATEGORICAL_FEATURES)

    # Assert zero leakage columns appear in the feature list
    leaked = set(feature_cols).intersection(FORBIDDEN_LEAKY_COLUMNS)
    if leaked:
        raise AssertionError(f"Data leakage detected in feature list: {leaked}")

    if len(dataset) < min_rows:
        return {
            "status": "INFEASIBLE",
            "prediction_time": "order_approved_at",
            "reason": (
                f"Only {len(dataset)} eligible completed orders with approval timestamps "
                f"(minimum {min_rows} required for reliable chronological evaluation)."
            ),
            "feature_columns": feature_cols,
            "excluded_leaky_columns": sorted(FORBIDDEN_LEAKY_COLUMNS),
        }

    n = len(dataset)
    train_end = int(n * 0.70)
    val_end = int(n * 0.85)
    train_df = dataset.iloc[:train_end]
    val_df = dataset.iloc[train_end:val_end]
    test_df = dataset.iloc[val_end:]

    pos_train = int(train_df["target_is_late"].sum())
    pos_val = int(val_df["target_is_late"].sum())
    pos_test = int(test_df["target_is_late"].sum())
    if (
        pos_train < min_positives_per_split
        or pos_val < min_positives_per_split
        or pos_test < min_positives_per_split
    ):
        return {
            "status": "INFEASIBLE",
            "prediction_time": "order_approved_at",
            "reason": (
                f"Insufficient late-delivery positives across chronological splits "
                f"(train={pos_train}, val={pos_val}, test={pos_test}; need >= {min_positives_per_split} each). "
                "Skipping model fit rather than reporting misleading classification accuracy."
            ),
            "split_sizes": {"train": len(train_df), "validation": len(val_df), "test": len(test_df)},
            "feature_columns": feature_cols,
            "excluded_leaky_columns": sorted(FORBIDDEN_LEAKY_COLUMNS),
        }

    X_train, y_train = train_df[feature_cols], train_df["target_is_late"].to_numpy()
    X_val, y_val = val_df[feature_cols], val_df["target_is_late"].to_numpy()
    X_test, y_test = test_df[feature_cols], test_df["target_is_late"].to_numpy()

    preprocessor_linear = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]),
                list(NUMERIC_FEATURES),
            ),
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                list(CATEGORICAL_FEATURES),
            ),
        ]
    )

    preprocessor_tree = ColumnTransformer(
        transformers=[
            ("num", SimpleImputer(strategy="median"), list(NUMERIC_FEATURES)),
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                list(CATEGORICAL_FEATURES),
            ),
        ]
    )

    models: dict[str, Pipeline] = {
        "majority_class_baseline": Pipeline(
            [("clf", DummyClassifier(strategy="most_frequent"))]
        ),
        "logistic_regression": Pipeline(
            [
                ("prep", preprocessor_linear),
                ("clf", LogisticRegression(max_iter=500, class_weight="balanced", random_state=random_seed)),
            ]
        ),
        "hist_gradient_boosting": Pipeline(
            [
                ("prep", preprocessor_tree),
                (
                    "clf",
                    HistGradientBoostingClassifier(
                        max_iter=150,
                        max_depth=5,
                        learning_rate=0.05,
                        class_weight="balanced",
                        random_state=random_seed,
                    ),
                ),
            ]
        ),
    }

    val_metrics: list[dict[str, Any]] = []
    test_metrics: list[dict[str, Any]] = []

    for name, pipe in models.items():
        pipe.fit(X_train, y_train)
        vp = pipe.predict(X_val)
        tp = pipe.predict(X_test)
        v_prob = pipe.predict_proba(X_val)[:, 1] if hasattr(pipe, "predict_proba") else None
        t_prob = pipe.predict_proba(X_test)[:, 1] if hasattr(pipe, "predict_proba") else None

        val_metrics.append(_evaluate_binary_classifier(name, "validation", y_val, vp, v_prob))
        test_metrics.append(_evaluate_binary_classifier(name, "test", y_test, tp, t_prob))

    # Select winner strictly by validation PR-AUC (fallback to F1) — baseline eligible.
    best_val = max(
        val_metrics,
        key=lambda m: (m["f1_score"], m["roc_auc"] if m["roc_auc"] is not None else -1.0),
    )
    selected_name = str(best_val["model_name"])
    baseline_val = next(m for m in val_metrics if m["model_name"] == "majority_class_baseline")
    beats_baseline = best_val["f1_score"] > baseline_val["f1_score"]

    return {
        "status": "COMPLETED",
        "prediction_time": "order_approved_at (payment approval; pre-dispatch)",
        "target_definition": "order_delivered_customer_date > order_estimated_delivery_date",
        "feature_columns": feature_cols,
        "excluded_leaky_columns": sorted(FORBIDDEN_LEAKY_COLUMNS),
        "split_sizes": {"train": len(train_df), "validation": len(val_df), "test": len(test_df)},
        "positive_counts": {"train": pos_train, "validation": pos_val, "test": pos_test},
        "selected_model": selected_name,
        "selection_criterion": "Highest validation F1-score (tie-break: ROC-AUC); baseline eligible",
        "beats_baseline_on_val_f1": bool(beats_baseline),
        "validation_metrics": val_metrics,
        "test_metrics": test_metrics,
        "model_object": models[selected_name],
    }


def save_delay_artifacts(
    result: dict[str, Any],
    output_dir: Path,
    prefix: str = "delivery_delay",
) -> dict[str, str]:
    """Persist trained model, metrics JSON, and model-comparison chart."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}

    if result.get("status") != "COMPLETED":
        meta_path = output_dir / f"{prefix}_metrics.json"
        meta_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        return {"metrics_json": str(meta_path)}

    model_path = output_dir / f"{prefix}_model.joblib"
    joblib.dump(result["model_object"], model_path)
    paths["model_joblib"] = str(model_path)

    test_df = pd.DataFrame(result["test_metrics"])
    chart_df = test_df.melt(
        id_vars=["model_name"],
        value_vars=["precision", "recall", "f1_score", "roc_auc"],
        var_name="metric",
        value_name="score",
    ).dropna(subset=["score"])
    fig = px.bar(
        chart_df,
        x="metric",
        y="score",
        color="model_name",
        barmode="group",
        title="Delivery Delay Prediction – Chronological Test Metrics",
        template="plotly_white",
    )
    html_path = output_dir / f"{prefix}_chart.html"
    fig.write_html(html_path, include_plotlyjs="cdn")
    paths["chart_html"] = str(html_path)

    serializable = {k: v for k, v in result.items() if k != "model_object"}
    meta_path = output_dir / f"{prefix}_metrics.json"
    meta_path.write_text(json.dumps(serializable, indent=2, default=str), encoding="utf-8")
    paths["metrics_json"] = str(meta_path)
    return paths
