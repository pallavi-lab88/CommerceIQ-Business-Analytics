"""Unified CLI runner for CommerceIQ ML modules (Forecasting, Segmentation, Delay Prediction).

Usage:
    python -m src.forecasting.pipeline --source postgres
    python -m src.forecasting.pipeline --source parquet
    python -m src.forecasting.pipeline --source demo
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone

from src.analytics.data_loader import AnalyticsDataset, load_analytics_dataset
from src.config import load_settings
from src.forecasting.customer_segmentation import (
    run_customer_segmentation,
    save_segmentation_artifacts,
)
from src.forecasting.delivery_delay import (
    run_delivery_delay_prediction,
    save_delay_artifacts,
)
from src.forecasting.sales_forecasting import (
    run_sales_forecasting,
    save_forecast_artifacts,
)
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.logging_config import setup_logging
from src.preprocessing.cleaners import clean_all_tables

logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run CommerceIQ ML training & evaluation pipeline.")
    parser.add_argument(
        "--source",
        choices=("auto", "postgres", "sqlite", "parquet", "demo"),
        default="auto",
    )
    parser.add_argument("--freq", choices=("W-MON", "D"), default="W-MON")
    parser.add_argument("--horizon", type=int, default=8)
    args = parser.parse_args(argv)

    settings = load_settings()
    settings.ensure_directories()
    setup_logging(log_level=settings.log_level, log_dir=settings.logs_dir)

    if args.source == "demo":
        logger.warning("Running ML pipeline on SYNTHETIC_DEMO data (NOT real Olist records).")
        bundle = clean_all_tables(generate_synthetic_olist_tables(n_orders=300, seed=settings.random_seed))
        dataset = AnalyticsDataset(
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
            backend="in_memory_demo",
        )
        out_dir = settings.reports_dir / "demo_ml"
    else:
        dataset = load_analytics_dataset(source=args.source, settings=settings)
        out_dir = (
            settings.reports_dir / "demo_ml"
            if dataset.data_source == DEMO_SOURCE_LABEL
            else settings.reports_dir / "ml"
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Starting ML pipeline (source=%s, output=%s)", dataset.data_source, out_dir)

    forecast_res = run_sales_forecasting(
        dataset["fact_orders"],
        freq=args.freq,
        horizon=args.horizon,
        random_seed=settings.random_seed,
    )
    forecast_paths = save_forecast_artifacts(forecast_res, out_dir)

    seg_res = run_customer_segmentation(
        dataset["fact_orders"],
        random_seed=settings.random_seed,
    )
    seg_paths = save_segmentation_artifacts(seg_res, out_dir)

    delay_res = run_delivery_delay_prediction(
        dataset["fact_orders"],
        dataset["order_items"],
        dataset["dim_products"],
        dataset["dim_sellers"],
        random_seed=settings.random_seed,
    )
    delay_paths = save_delay_artifacts(delay_res, out_dir)

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_source": dataset.data_source,
        "backend": dataset.backend,
        "sales_forecasting": {
            "status": forecast_res.get("status"),
            "selected_model": forecast_res.get("selected_model"),
            "artifacts": forecast_paths,
        },
        "customer_segmentation": {
            "status": seg_res.get("status"),
            "selected_k": seg_res.get("selected_k"),
            "best_silhouette_score": seg_res.get("best_silhouette_score"),
            "artifacts": seg_paths,
        },
        "delivery_delay_prediction": {
            "status": delay_res.get("status"),
            "selected_model": delay_res.get("selected_model"),
            "beats_baseline_on_val_f1": delay_res.get("beats_baseline_on_val_f1"),
            "artifacts": delay_paths,
        },
    }
    summary_path = out_dir / "ml_run_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("ML pipeline complete. Summary saved to %s", summary_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
