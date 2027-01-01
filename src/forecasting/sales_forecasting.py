"""Module 1: Explainable, Leak-Free Sales Forecasting (Item GMV).

Key design guarantees:
- Aggregates sales to a continuous weekly (`W-MON`) or daily (`D`) series.
- Explicitly logs missing dates/weeks and trims incomplete edge periods.
- Builds lag, shifted rolling-mean/std (past observations ONLY), and calendar features.
- Evaluates 4 models chronologically (train / validation / test + TimeSeriesSplit CV):
    1. Naive baseline (last value)
    2. Seasonal naive baseline (when history supports the seasonal period)
    3. Random Forest Regressor
    4. Histogram Gradient Boosting Regressor
- Reports MAE, RMSE, WAPE (when valid), and R² with plain-English interpretation.
- Selects the winning model strictly on measured validation MAE (baseline can win!).
- Produces recursive future forecasts with empirical residual uncertainty intervals.
"""

from __future__ import annotations

import logging
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import TimeSeriesSplit

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ForecastModelMetrics:
    """Evaluation metrics for one forecasting model on a split."""

    model_name: str
    split: str
    n_obs: int
    mae: float
    rmse: float
    wape_pct: float | None
    r2: float | None
    r2_interpretation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _interpret_r2(r2_val: float | None, n_obs: int) -> str:
    if r2_val is None or n_obs < 2:
        return "Insufficient observations (< 2) to compute meaningful R-squared."
    if r2_val < 0:
        return (
            f"Negative R² ({r2_val:.3f}): performs worse than predicting the constant split mean."
        )
    if r2_val < 0.3:
        return f"Low explanatory power (R²={r2_val:.3f}); variance is largely unexplained."
    if r2_val < 0.7:
        return f"Moderate explanatory power (R²={r2_val:.3f})."
    return f"Strong explanatory power (R²={r2_val:.3f}); validate against residual checks."


def _compute_regression_metrics(
    model_name: str,
    split: str,
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> ForecastModelMetrics:
    n_obs = int(len(y_true))
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    denom = float(np.abs(y_true).sum())
    wape = round(100.0 * float(np.abs(y_true - y_pred).sum()) / denom, 2) if denom > 0 else None
    r2_val = float(r2_score(y_true, y_pred)) if n_obs >= 2 and np.var(y_true) > 0 else None
    return ForecastModelMetrics(
        model_name=model_name,
        split=split,
        n_obs=n_obs,
        mae=round(mae, 2),
        rmse=round(rmse, 2),
        wape_pct=wape,
        r2=round(r2_val, 4) if r2_val is not None else None,
        r2_interpretation=_interpret_r2(r2_val, n_obs),
    )


def prepare_sales_timeseries(
    fact_orders: pd.DataFrame,
    freq: str = "W-MON",
    exclude_canceled: bool = True,
    trim_incomplete_edges: bool = True,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Aggregate order-level Item GMV into a continuous daily or weekly series.

    Identifies missing periods and optionally trims partial leading/trailing periods.
    """
    if freq not in {"D", "W-MON"}:
        raise ValueError(f"Unsupported frequency {freq!r}. Choose 'D' or 'W-MON'.")

    df = fact_orders.copy()
    if exclude_canceled and "is_canceled" in df.columns:
        df = df[~df["is_canceled"].fillna(False).astype(bool)].copy()

    df["order_purchase_timestamp"] = pd.to_datetime(
        df["order_purchase_timestamp"], errors="coerce", format="mixed"
    )
    df = df[df["order_purchase_timestamp"].notna()].copy()
    if df.empty:
        return pd.DataFrame(columns=["period_start", "item_gmv", "orders_count"]), {
            "freq": freq,
            "raw_periods": 0,
            "missing_periods_filled": 0,
            "trimmed_leading_periods": [],
            "trimmed_trailing_periods": [],
        }

    min_ts = df["order_purchase_timestamp"].min().normalize()
    max_ts = df["order_purchase_timestamp"].max().normalize()

    if freq == "W-MON":
        # Anchor every timestamp to Monday of its week.
        df["period_start"] = df["order_purchase_timestamp"].dt.normalize() - pd.to_timedelta(
            df["order_purchase_timestamp"].dt.dayofweek, unit="D"
        )
        grid_start = min_ts - pd.Timedelta(days=int(min_ts.dayofweek))
        grid_end = max_ts - pd.Timedelta(days=int(max_ts.dayofweek))
        full_grid = pd.date_range(start=grid_start, end=grid_end, freq="7D")
    else:
        df["period_start"] = df["order_purchase_timestamp"].dt.normalize()
        full_grid = pd.date_range(start=min_ts, end=max_ts, freq="D")

    agg = df.groupby("period_start", as_index=False).agg(
        item_gmv=("items_total", "sum"),
        orders_count=("order_id", "count"),
        active_days=("order_purchase_timestamp", lambda s: int(s.dt.normalize().nunique())),
    )

    observed_periods = len(agg)
    full_df = pd.DataFrame({"period_start": full_grid}).merge(agg, on="period_start", how="left")
    missing_filled = int(full_df["orders_count"].isna().sum())
    full_df["item_gmv"] = full_df["item_gmv"].fillna(0.0).round(2)
    full_df["orders_count"] = full_df["orders_count"].fillna(0).astype("int64")
    full_df["active_days"] = full_df["active_days"].fillna(0).astype("int64")
    full_df["was_missing"] = full_df["orders_count"] == 0

    trimmed_leading: list[str] = []
    trimmed_trailing: list[str] = []

    if trim_incomplete_edges and len(full_df) > 10:
        median_orders = float(full_df.loc[full_df["orders_count"] > 0, "orders_count"].median())
        low_vol_threshold = max(1.0, 0.20 * median_orders)

        # Trim sparse/partial leading periods (e.g., partial first week or Olist 2016 ramp-up).
        while len(full_df) > 10:
            row = full_df.iloc[0]
            period_start = row["period_start"]
            is_partial_edge = freq == "W-MON" and min_ts > period_start
            if is_partial_edge or float(row["orders_count"]) < low_vol_threshold:
                trimmed_leading.append(str(period_start.date()))
                full_df = full_df.iloc[1:].reset_index(drop=True)
            else:
                break

        # Trim partial trailing period (e.g., partial last week in Olist export).
        while len(full_df) > 10:
            row = full_df.iloc[-1]
            period_start = row["period_start"]
            period_end = period_start + pd.Timedelta(days=6)
            is_partial_edge = freq == "W-MON" and max_ts < period_end
            if is_partial_edge or float(row["orders_count"]) < low_vol_threshold:
                trimmed_trailing.append(str(period_start.date()))
                full_df = full_df.iloc[:-1].reset_index(drop=True)
            else:
                break

    diagnostics = {
        "freq": freq,
        "exclude_canceled": exclude_canceled,
        "observed_periods_before_fill": observed_periods,
        "missing_periods_filled_with_zero": missing_filled,
        "final_periods_count": len(full_df),
        "trimmed_leading_periods_count": len(trimmed_leading),
        "trimmed_trailing_periods_count": len(trimmed_trailing),
        "trimmed_leading_sample": trimmed_leading[:5],
        "trimmed_trailing_sample": trimmed_trailing[:5],
        "start_date": str(full_df["period_start"].min().date()) if not full_df.empty else None,
        "end_date": str(full_df["period_start"].max().date()) if not full_df.empty else None,
    }
    return full_df, diagnostics


def _build_feature_row(
    target_date: pd.Timestamp,
    history: list[float],
    freq: str,
    lags: tuple[int, ...],
    rolling_windows: tuple[int, ...],
    use_seasonality: bool,
) -> dict[str, float]:
    """Construct ONE leak-free feature row using strictly past values in `history`."""
    row: dict[str, float] = {}
    for lag in lags:
        row[f"lag_{lag}"] = float(history[-lag]) if len(history) >= lag else float(np.nan)
    for win in rolling_windows:
        if len(history) >= win:
            past_slice = history[-win:]
            row[f"roll_mean_{win}"] = float(np.mean(past_slice))
            row[f"roll_std_{win}"] = float(np.std(past_slice, ddof=0))
        else:
            row[f"roll_mean_{win}"] = float(np.nan)
            row[f"roll_std_{win}"] = float(np.nan)

    row["month"] = float(target_date.month)
    row["quarter"] = float(target_date.quarter)
    if freq == "W-MON":
        woy = float(target_date.isocalendar().week)
        row["week_of_year"] = woy
        if use_seasonality:
            row["sin_annual"] = math.sin(2.0 * math.pi * woy / 52.0)
            row["cos_annual"] = math.cos(2.0 * math.pi * woy / 52.0)
    else:
        dow = float(target_date.dayofweek)
        row["day_of_week"] = dow
        row["is_weekend"] = 1.0 if dow >= 5 else 0.0
        if use_seasonality:
            row["sin_weekly"] = math.sin(2.0 * math.pi * dow / 7.0)
            row["cos_weekly"] = math.cos(2.0 * math.pi * dow / 7.0)
    return row


def build_supervised_features(
    series_df: pd.DataFrame,
    freq: str = "W-MON",
    lags: tuple[int, ...] = (1, 2, 4),
    rolling_windows: tuple[int, ...] = (4, 8),
) -> tuple[pd.DataFrame, list[str], bool]:
    """Create leak-free tabular feature matrix where every feature at t uses only < t."""
    n = len(series_df)
    use_seasonality = (freq == "W-MON" and n >= 26) or (freq == "D" and n >= 60)

    values = series_df["item_gmv"].astype(float).tolist()
    dates = pd.to_datetime(series_df["period_start"]).tolist()

    rows: list[dict[str, float]] = []
    for idx in range(n):
        feat = _build_feature_row(
            target_date=dates[idx],
            history=values[:idx],  # STRICTLY past observations only (< idx)
            freq=freq,
            lags=lags,
            rolling_windows=rolling_windows,
            use_seasonality=use_seasonality,
        )
        rows.append(feat)

    feat_df = pd.DataFrame(rows)
    feature_cols = list(feat_df.columns)
    combined = pd.concat([series_df.reset_index(drop=True), feat_df], axis=1)
    combined = combined.dropna(subset=feature_cols).reset_index(drop=True)
    return combined, feature_cols, use_seasonality


def _choose_seasonal_period(n_obs: int, freq: str) -> int | None:
    """Pick an appropriate seasonal lag supported by the observed series length."""
    if freq == "W-MON":
        if n_obs >= 60:
            return 52
        if n_obs >= 12:
            return 4
        return None
    if n_obs >= 14:
        return 7
    return None


def _forecast_recursive(
    model_name: str,
    model_obj: Any,
    history_values: list[float],
    last_date: pd.Timestamp,
    horizon: int,
    freq: str,
    lags: tuple[int, ...],
    rolling_windows: tuple[int, ...],
    use_seasonality: bool,
    seasonal_period: int | None,
    feature_cols: list[str],
    residual_std: float,
) -> pd.DataFrame:
    """Generate step-by-step future forecasts with horizon-scaled uncertainty intervals."""
    step_delta = pd.Timedelta(days=7 if freq == "W-MON" else 1)
    hist = list(history_values)
    rows: list[dict[str, Any]] = []

    for h in range(1, horizon + 1):
        target_date = last_date + h * step_delta
        if model_name == "naive_baseline":
            pred = float(hist[-1])
        elif model_name == "seasonal_naive_baseline" and seasonal_period is not None:
            pred = float(hist[-seasonal_period]) if len(hist) >= seasonal_period else float(hist[-1])
        else:
            feat = _build_feature_row(
                target_date=target_date,
                history=hist,
                freq=freq,
                lags=lags,
                rolling_windows=rolling_windows,
                use_seasonality=use_seasonality,
            )
            X_step = pd.DataFrame([feat])[feature_cols]
            pred = max(0.0, float(model_obj.predict(X_step)[0]))

        # Empirical residual uncertainty widens with sqrt(horizon step h).
        scale = math.sqrt(h)
        lower_80 = max(0.0, pred - 1.2816 * residual_std * scale)
        upper_80 = pred + 1.2816 * residual_std * scale
        lower_95 = max(0.0, pred - 1.96 * residual_std * scale)
        upper_95 = pred + 1.96 * residual_std * scale

        rows.append(
            {
                "period_start": str(target_date.date()),
                "horizon_step": h,
                "forecast_item_gmv": round(pred, 2),
                "lower_80": round(lower_80, 2),
                "upper_80": round(upper_80, 2),
                "lower_95": round(lower_95, 2),
                "upper_95": round(upper_95, 2),
            }
        )
        hist.append(pred)

    return pd.DataFrame(rows)


def run_sales_forecasting(
    fact_orders: pd.DataFrame,
    freq: str = "W-MON",
    horizon: int = 8,
    random_seed: int = 42,
    trim_incomplete_edges: bool = True,
) -> dict[str, Any]:
    """Train, chronologically validate/test, select best model, and forecast future Item GMV."""
    series_df, ts_diag = prepare_sales_timeseries(
        fact_orders, freq=freq, trim_incomplete_edges=trim_incomplete_edges
    )

    lags = (1, 2, 4)
    rolling_windows = (4, 8) if len(series_df) >= 24 else (4,)
    sup_df, feature_cols, use_seasonality = build_supervised_features(
        series_df, freq=freq, lags=lags, rolling_windows=rolling_windows
    )

    if len(sup_df) < 12:
        return {
            "status": "INSUFFICIENT_DATA",
            "reason": (
                f"Only {len(sup_df)} usable observations remain after building lag/rolling features "
                "(minimum 12 required for chronological train/val/test splits)."
            ),
            "timeseries_diagnostics": ts_diag,
        }

    n = len(sup_df)
    train_end = max(6, int(n * 0.70))
    val_end = max(train_end + 2, int(n * 0.85))
    if val_end >= n:
        val_end = n - 2
        train_end = max(4, val_end - 2)

    train_df = sup_df.iloc[:train_end].copy()
    val_df = sup_df.iloc[train_end:val_end].copy()
    test_df = sup_df.iloc[val_end:].copy()

    seasonal_period = _choose_seasonal_period(len(series_df), freq=freq)

    # Map every row index in `series_df` so seasonal naive uses strictly past actuals in eval.
    date_to_pos = {d: i for i, d in enumerate(series_df["period_start"].tolist())}
    raw_values = series_df["item_gmv"].astype(float).tolist()

    def _baseline_preds(split_df: pd.DataFrame, seasonal: bool) -> np.ndarray:
        preds: list[float] = []
        for d in split_df["period_start"].tolist():
            pos = date_to_pos[d]
            if seasonal and seasonal_period is not None and pos >= seasonal_period:
                preds.append(raw_values[pos - seasonal_period])
            else:
                preds.append(raw_values[pos - 1])
        return np.asarray(preds, dtype=float)

    X_train, y_train = train_df[feature_cols], train_df["item_gmv"].to_numpy(dtype=float)
    X_val, y_val = val_df[feature_cols], val_df["item_gmv"].to_numpy(dtype=float)
    X_test, y_test = test_df[feature_cols], test_df["item_gmv"].to_numpy(dtype=float)

    candidates: dict[str, Any] = {
        "naive_baseline": None,
    }
    if seasonal_period is not None:
        candidates["seasonal_naive_baseline"] = None

    candidates["random_forest"] = RandomForestRegressor(
        n_estimators=150,
        max_depth=8,
        min_samples_leaf=2,
        random_state=random_seed,
        n_jobs=1,  # Reproducible & low peak RAM on Windows 11 i5 / 8 GB
    )
    candidates["hist_gradient_boosting"] = HistGradientBoostingRegressor(
        max_iter=150,
        max_depth=5,
        learning_rate=0.05,
        min_samples_leaf=max(2, min(10, len(train_df) // 4)),
        random_state=random_seed,
    )

    val_metrics: list[ForecastModelMetrics] = []
    test_metrics: list[ForecastModelMetrics] = []
    val_residuals: dict[str, np.ndarray] = {}
    test_predictions: dict[str, np.ndarray] = {}
    cv_summary: dict[str, dict[str, float]] = {}

    # Expanding-window TimeSeriesSplit CV on train+val for ML models
    train_val_df = pd.concat([train_df, val_df], ignore_index=True)
    n_splits = min(4, max(2, len(train_val_df) // 8))
    tscv = TimeSeriesSplit(n_splits=n_splits) if len(train_val_df) >= 10 else None

    for name, model in candidates.items():
        if name == "naive_baseline":
            vp = _baseline_preds(val_df, seasonal=False)
            tp = _baseline_preds(test_df, seasonal=False)
        elif name == "seasonal_naive_baseline":
            vp = _baseline_preds(val_df, seasonal=True)
            tp = _baseline_preds(test_df, seasonal=True)
        else:
            model.fit(X_train, y_train)
            vp = np.clip(model.predict(X_val), 0.0, None)
            tp = np.clip(model.predict(X_test), 0.0, None)

            if tscv is not None:
                cv_maes: list[float] = []
                cv_rmses: list[float] = []
                X_tv = train_val_df[feature_cols]
                y_tv = train_val_df["item_gmv"].to_numpy(dtype=float)
                for tr_idx, va_idx in tscv.split(X_tv):
                    fold_model = (
                        RandomForestRegressor(
                            n_estimators=100, max_depth=8, min_samples_leaf=2, random_state=random_seed, n_jobs=1
                        )
                        if name == "random_forest"
                        else HistGradientBoostingRegressor(
                            max_iter=100,
                            max_depth=5,
                            learning_rate=0.05,
                            min_samples_leaf=max(2, min(10, len(tr_idx) // 4)),
                            random_state=random_seed,
                        )
                    )
                    fold_model.fit(X_tv.iloc[tr_idx], y_tv[tr_idx])
                    fp = np.clip(fold_model.predict(X_tv.iloc[va_idx]), 0.0, None)
                    cv_maes.append(float(mean_absolute_error(y_tv[va_idx], fp)))
                    cv_rmses.append(float(math.sqrt(mean_squared_error(y_tv[va_idx], fp))))
                cv_summary[name] = {
                    "n_folds": n_splits,
                    "cv_mae_mean": round(float(np.mean(cv_maes)), 2),
                    "cv_rmse_mean": round(float(np.mean(cv_rmses)), 2),
                }

        val_metrics.append(_compute_regression_metrics(name, "validation", y_val, vp))
        test_metrics.append(_compute_regression_metrics(name, "test", y_test, tp))
        val_residuals[name] = y_val - vp
        test_predictions[name] = tp

    # Select winning model strictly by LOWEST VALIDATION MAE (baseline can win!).
    best_val = min(val_metrics, key=lambda m: m.mae)
    selected_name = best_val.model_name
    selected_model = candidates[selected_name]

    # Refit selected ML model on ALL available supervised rows for future forecasting.
    if selected_model is not None:
        X_all = sup_df[feature_cols]
        y_all = sup_df["item_gmv"].to_numpy(dtype=float)
        selected_model.fit(X_all, y_all)

    residual_std = float(np.std(val_residuals[selected_name], ddof=1)) if len(val_residuals[selected_name]) > 1 else float(np.abs(val_residuals[selected_name]).mean())

    future_df = _forecast_recursive(
        model_name=selected_name,
        model_obj=selected_model,
        history_values=series_df["item_gmv"].astype(float).tolist(),
        last_date=pd.Timestamp(series_df["period_start"].max()),
        horizon=horizon,
        freq=freq,
        lags=lags,
        rolling_windows=rolling_windows,
        use_seasonality=use_seasonality,
        seasonal_period=seasonal_period,
        feature_cols=feature_cols,
        residual_std=residual_std,
    )

    test_plot_df = test_df[["period_start", "item_gmv"]].copy()
    test_plot_df["predicted_item_gmv"] = np.round(test_predictions[selected_name], 2)
    test_plot_df["period_start"] = test_plot_df["period_start"].dt.strftime("%Y-%m-%d")

    return {
        "status": "COMPLETED",
        "freq": freq,
        "horizon": horizon,
        "seasonal_period": seasonal_period,
        "use_seasonality_features": use_seasonality,
        "feature_columns": feature_cols,
        "split_sizes": {"train": len(train_df), "validation": len(val_df), "test": len(test_df)},
        "timeseries_diagnostics": ts_diag,
        "selected_model": selected_name,
        "selection_criterion": "Lowest validation MAE (strictly chronological; baseline eligible)",
        "validation_metrics": [m.to_dict() for m in val_metrics],
        "test_metrics": [m.to_dict() for m in test_metrics],
        "time_series_cv": cv_summary,
        "residual_std_validation": round(residual_std, 2),
        "uncertainty_method": (
            "Empirical residual normal approximation scaled by sqrt(horizon_step), clipped at 0. "
            "Assumes validation residual variance approximates near-term forecast error."
        ),
        "test_actual_vs_predicted": test_plot_df.to_dict(orient="records"),
        "future_forecast": future_df.to_dict(orient="records"),
        "model_object": selected_model,
        "history_df": series_df[["period_start", "item_gmv"]].assign(
            period_start=series_df["period_start"].dt.strftime("%Y-%m-%d")
        ),
    }


def save_forecast_artifacts(result: dict[str, Any], output_dir: Path, prefix: str = "sales_forecast") -> dict[str, str]:
    """Persist trained model, metrics JSON, forecast CSV, and Plotly HTML chart."""
    import json

    output_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}

    if result.get("status") != "COMPLETED":
        meta_path = output_dir / f"{prefix}_metrics.json"
        meta_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        return {"metrics_json": str(meta_path)}

    if result.get("model_object") is not None:
        model_path = output_dir / f"{prefix}_model.joblib"
        joblib.dump(result["model_object"], model_path)
        paths["model_joblib"] = str(model_path)

    forecast_df = pd.DataFrame(result["future_forecast"])
    csv_path = output_dir / f"{prefix}_future.csv"
    forecast_df.to_csv(csv_path, index=False)
    paths["forecast_csv"] = str(csv_path)

    # Save Plotly HTML chart (actuals + test prediction + future forecast with 95% band)
    hist_df = result["history_df"]
    test_df = pd.DataFrame(result["test_actual_vs_predicted"])
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(x=hist_df["period_start"], y=hist_df["item_gmv"], name="Actual Item GMV", mode="lines")
    )
    fig.add_trace(
        go.Scatter(
            x=test_df["period_start"],
            y=test_df["predicted_item_gmv"],
            name=f"Test Predicted ({result['selected_model']})",
            mode="lines+markers",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=forecast_df["period_start"],
            y=forecast_df["forecast_item_gmv"],
            name="Future Forecast",
            mode="lines+markers",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=pd.concat([forecast_df["period_start"], forecast_df["period_start"][::-1]]),
            y=pd.concat([forecast_df["upper_95"], forecast_df["lower_95"][::-1]]),
            fill="toself",
            fillcolor="rgba(31, 119, 180, 0.15)",
            line=dict(color="rgba(255,255,255,0)"),
            name="95% Prediction Interval",
        )
    )
    fig.update_layout(
        title=f"Item GMV Forecast ({result['selected_model']} – {result['freq']})",
        xaxis_title="Period Start",
        yaxis_title="Item GMV (excl. freight)",
        template="plotly_white",
    )
    html_path = output_dir / f"{prefix}_chart.html"
    fig.write_html(html_path, include_plotlyjs="cdn")
    paths["chart_html"] = str(html_path)

    serializable = {k: v for k, v in result.items() if k not in {"model_object", "history_df"}}
    meta_path = output_dir / f"{prefix}_metrics.json"
    meta_path.write_text(json.dumps(serializable, indent=2, default=str), encoding="utf-8")
    paths["metrics_json"] = str(meta_path)
    return paths
