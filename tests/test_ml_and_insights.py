"""Unit tests for CommerceIQ ML modules & deterministic insights engine.

All fixtures are clearly labeled SYNTHETIC test records. No fake metrics are asserted.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.forecasting.customer_segmentation import (
    run_customer_segmentation,
    save_segmentation_artifacts,
)
from src.forecasting.delivery_delay import (
    FORBIDDEN_LEAKY_COLUMNS,
    build_delay_prediction_dataset,
    run_delivery_delay_prediction,
    save_delay_artifacts,
)
from src.forecasting.sales_forecasting import (
    build_supervised_features,
    prepare_sales_timeseries,
    run_sales_forecasting,
    save_forecast_artifacts,
)
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.insights.generator import generate_executive_insights, write_insights_reports
from src.preprocessing.cleaners import clean_all_tables


def _make_bundle(n_orders: int = 240, seed: int = 42):
    return clean_all_tables(generate_synthetic_olist_tables(n_orders=n_orders, seed=seed))


def test_sales_forecasting_features_use_strictly_past_observations() -> None:
    dates = pd.date_range("2018-01-01", periods=15, freq="7D")
    series_df = pd.DataFrame(
        {
            "period_start": dates,
            "item_gmv": [float((i + 1) * 10) for i in range(15)],
            "orders_count": [10] * 15,
            "active_days": [7] * 15,
        }
    )
    sup_df, feat_cols, _ = build_supervised_features(
        series_df, freq="W-MON", lags=(1, 2), rolling_windows=(4,)
    )
    # Row 0 of sup_df corresponds to index 4 (value 50.0). Its lag_1 MUST be 40.0 and roll_mean_4 MUST be mean(10,20,30,40)=25.0.
    assert sup_df.loc[0, "item_gmv"] == pytest.approx(50.0)
    assert sup_df.loc[0, "lag_1"] == pytest.approx(40.0)
    assert sup_df.loc[0, "lag_2"] == pytest.approx(30.0)
    assert sup_df.loc[0, "roll_mean_4"] == pytest.approx(25.0)
    assert "item_gmv" not in feat_cols


def test_sales_forecasting_end_to_end_and_artifacts(tmp_path: Path) -> None:
    bundle = _make_bundle(n_orders=260, seed=42)
    series_df, diag = prepare_sales_timeseries(bundle.tables["fact_orders"], freq="W-MON")
    assert not series_df.empty
    assert "missing_periods_filled_with_zero" in diag

    result = run_sales_forecasting(
        bundle.tables["fact_orders"], freq="W-MON", horizon=4, random_seed=42
    )
    assert result["status"] == "COMPLETED"
    assert len(result["future_forecast"]) == 4
    model_names = {m["model_name"] for m in result["validation_metrics"]}
    assert {"naive_baseline", "random_forest", "hist_gradient_boosting"}.issubset(model_names)
    assert result["selected_model"] in model_names
    for row in result["future_forecast"]:
        assert row["lower_95"] <= row["lower_80"] <= row["forecast_item_gmv"] <= row["upper_80"] <= row["upper_95"]

    paths = save_forecast_artifacts(result, tmp_path / "ml")
    assert Path(paths["metrics_json"]).is_file()
    assert Path(paths["forecast_csv"]).is_file()
    assert Path(paths["chart_html"]).is_file()


def test_customer_segmentation_evaluates_silhouette_and_compares_rfm(tmp_path: Path) -> None:
    bundle = _make_bundle(n_orders=120, seed=13)
    res = run_customer_segmentation(bundle.tables["fact_orders"], k_range=(2, 3, 4), random_seed=13)
    assert res["status"] == "COMPLETED"
    assert res["selected_k"] in {2, 3, 4}
    assert -1.0 <= res["best_silhouette_score"] <= 1.0
    assert len(res["k_evaluation"]) == 3
    assert len(res["crosstab_vs_rule_rfm"]) == res["selected_k"]

    paths = save_segmentation_artifacts(res, tmp_path / "seg")
    assert Path(paths["model_joblib"]).is_file()
    assert Path(paths["clusters_csv"]).is_file()
    assert Path(paths["crosstab_csv"]).is_file()


def test_delivery_delay_excludes_leaky_features_and_gates_small_samples(tmp_path: Path) -> None:
    # Small sample must return INFEASIBLE instead of fitting misleading classifier.
    tiny = _make_bundle(n_orders=25, seed=3)
    infeasible = run_delivery_delay_prediction(
        tiny.tables["fact_orders"],
        tiny.tables["order_items"],
        tiny.tables["products"],
        tiny.tables["sellers"],
        min_rows=100,
    )
    assert infeasible["status"] == "INFEASIBLE"

    # Larger synthetic sample verifies anti-leakage + baseline comparison + artifact save.
    bundle = _make_bundle(n_orders=300, seed=42)
    ds = build_delay_prediction_dataset(
        bundle.tables["fact_orders"],
        bundle.tables["order_items"],
        bundle.tables["products"],
        bundle.tables["sellers"],
    )
    assert set(ds.columns).isdisjoint(FORBIDDEN_LEAKY_COLUMNS)

    res = run_delivery_delay_prediction(
        bundle.tables["fact_orders"],
        bundle.tables["order_items"],
        bundle.tables["products"],
        bundle.tables["sellers"],
        min_rows=100,
        min_positives_per_split=2,
        random_seed=42,
    )
    assert res["status"] == "COMPLETED"
    assert set(res["feature_columns"]).isdisjoint(FORBIDDEN_LEAKY_COLUMNS)
    model_names = {m["model_name"] for m in res["test_metrics"]}
    assert model_names == {"majority_class_baseline", "logistic_regression", "hist_gradient_boosting"}
    paths = save_delay_artifacts(res, tmp_path / "delay")
    assert Path(paths["model_joblib"]).is_file()
    assert Path(paths["chart_html"]).is_file()


def test_automated_insights_contain_5_required_fields_and_non_causal_wording(tmp_path: Path) -> None:
    from src.analytics import AnalyticsDataset

    bundle = _make_bundle(n_orders=80, seed=21)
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
        backend="synthetic_unit_test",
    )
    payload = generate_executive_insights(ds)
    assert len(payload["insights"]) >= 5
    required_fields = {
        "metric",
        "time_period",
        "supporting_value",
        "comparison_or_evidence",
        "suggested_business_action",
    }
    for ins in payload["insights"]:
        assert required_fields.issubset(ins.keys())
        text_blob = " ".join(str(v) for v in ins.values()).lower()
        assert "causes " not in text_blob
        assert "caused by" not in text_blob

    json_path, md_path = write_insights_reports(payload, tmp_path, "test_insights")
    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(loaded["insights"]) == len(payload["insights"])
    assert "Structured Evidence-Based Insights" in md_path.read_text(encoding="utf-8")
