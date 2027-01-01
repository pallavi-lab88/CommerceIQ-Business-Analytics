"""End-to-end CommerceIQ ingestion, cleaning, validation & database pipeline.

Usage examples (Windows PowerShell):
    # Real Olist dataset -> Parquet -> Data Quality Report -> PostgreSQL
    python -m src.ingestion.pipeline

    # Real Olist dataset -> validate & clean only (no database required yet)
    python -m src.ingestion.pipeline --skip-db

    # Clearly labeled synthetic demo mode -> SQLite DB + demo report
    python -m src.ingestion.pipeline --demo

    # Check/download via Kaggle CLI (only if credentials already configured)
    python -m src.ingestion.pipeline --download
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
import uuid
from pathlib import Path

from database.connection import create_postgres_engine, create_sqlite_engine, test_connection
from src.config import load_settings
from src.ingestion.demo_data import DEMO_SOURCE_LABEL, generate_synthetic_olist_tables
from src.ingestion.download_dataset import (
    check_raw_dataset,
    download_via_kaggle_cli,
    format_manual_download_instructions,
)
from src.ingestion.load_db import (
    export_reporting_csvs,
    load_bundle_to_postgres,
    load_bundle_to_sqlite,
    save_processed_parquet,
)
from src.ingestion.loader import load_all_raw_tables
from src.logging_config import setup_logging
from src.preprocessing.cleaners import clean_all_tables
from src.validation.checks import run_data_quality_checks
from src.validation.report import build_report_payload, write_quality_reports

logger = logging.getLogger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CommerceIQ ETL pipeline: ingest, clean, validate, reconcile, and load data."
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run using clearly labeled synthetic demo data (never mixed with real Olist data).",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Attempt optional Kaggle CLI download if credentials are already configured.",
    )
    parser.add_argument(
        "--target",
        choices=("postgres", "sqlite", "none"),
        default=None,
        help="Database target (defaults to 'sqlite' in --demo mode, 'postgres' otherwise).",
    )
    parser.add_argument(
        "--skip-db",
        action="store_true",
        help="Skip database load (still runs cleaning, Parquet export, and Data Quality Report).",
    )
    parser.add_argument(
        "--export-csv",
        action="store_true",
        help="Also export cleaned tables as CSVs (helpful for Power BI or CSV demo mode).",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help="Override raw CSV input directory (defaults to DATA_RAW_DIR in .env).",
    )
    parser.add_argument(
        "--sqlite-path",
        type=Path,
        default=None,
        help="Override SQLite database output path.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = load_settings()
    settings.ensure_directories()
    setup_logging(log_level=settings.log_level, log_dir=settings.logs_dir)

    start_time = time.perf_counter()
    run_id = uuid.uuid4().hex[:12]

    use_demo = bool(args.demo or settings.demo_mode)
    target = "none" if args.skip_db else (args.target or ("sqlite" if use_demo else "postgres"))
    raw_dir = (args.raw_dir or settings.data_raw_dir).resolve()

    if use_demo:
        logger.warning(
            "Running in SYNTHETIC DEMO MODE. Generated records are NOT real Olist data."
        )
        raw_tables = generate_synthetic_olist_tables(seed=settings.random_seed)
        data_source = DEMO_SOURCE_LABEL
        processed_dir = settings.data_sample_dir / "demo_processed"
        report_prefix = "demo_data_quality_report"
    else:
        availability = check_raw_dataset(raw_dir)
        if not availability.is_complete and args.download:
            download_via_kaggle_cli(raw_dir)
            availability = check_raw_dataset(raw_dir)

        if not availability.is_complete:
            instructions = format_manual_download_instructions(raw_dir, availability.missing_files)
            logger.error("Missing %d required Olist CSV file(s).", len(availability.missing_files))
            print(instructions)
            return 2

        logger.info("Loading real Olist CSV files from %s", raw_dir)
        raw_tables = load_all_raw_tables(raw_dir, chunk_size=settings.csv_chunk_size)
        data_source = "OLIST_REAL"
        processed_dir = settings.data_processed_dir
        report_prefix = "data_quality_report"

    # Clean, validate & reconcile
    bundle = clean_all_tables(raw_tables)
    checks, reconciliation = run_data_quality_checks(bundle)

    if not reconciliation.is_reconciled:
        logger.error("Reconciliation FAILED: %s", reconciliation.to_dict())

    # Save Parquet artifacts (and optional CSV exports)
    save_processed_parquet(bundle, processed_dir)
    if args.export_csv:
        csv_dir = processed_dir / "csv"
        export_reporting_csvs(bundle, csv_dir)

    duration = time.perf_counter() - start_time
    payload = build_report_payload(
        bundle=bundle,
        checks=checks,
        reconciliation=reconciliation,
        data_source=data_source,
        run_id=run_id,
    )
    json_report, md_report = write_quality_reports(
        payload, reports_dir=settings.reports_dir, filename_prefix=report_prefix
    )
    logger.info("Data Quality Report written: %s and %s", md_report, json_report)

    # Load into selected database target
    if target == "postgres":
        engine = create_postgres_engine(settings)
        if not test_connection(engine):
            logger.error(
                "PostgreSQL is unreachable. Start PostgreSQL or run with --target sqlite / --skip-db."
            )
            return 3
        load_bundle_to_postgres(
            engine=engine,
            bundle=bundle,
            checks=checks,
            reconciliation=reconciliation,
            run_id=run_id,
            data_source=data_source,
            duration_seconds=time.perf_counter() - start_time,
            schema=settings.db_schema_analytics,
            chunk_size=settings.db_insert_chunk_size,
        )
    elif target == "sqlite":
        sqlite_path = args.sqlite_path or settings.sqlite_demo_path
        engine = create_sqlite_engine(sqlite_path)
        load_bundle_to_sqlite(
            engine=engine,
            bundle=bundle,
            checks=checks,
            reconciliation=reconciliation,
            run_id=run_id,
            data_source=data_source,
            duration_seconds=time.perf_counter() - start_time,
        )
    else:
        logger.info("Database loading skipped (--skip-db / --target none).")

    summary = payload["summary"]
    logger.info(
        "ETL run %s finished (%s) | checks: %d PASS, %d WARN, %d FAIL | reconciled=%s",
        run_id,
        data_source,
        summary["passed"],
        summary["warnings"],
        summary["failed"],
        summary["reconciled"],
    )
    return 0 if summary["failed"] == 0 and summary["reconciled"] else 1


if __name__ == "__main__":
    sys.exit(main())
