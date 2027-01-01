"""Idempotent database loader for PostgreSQL and lightweight SQLite demo mode.

Rerunning the loader replaces dimension/fact tables cleanly inside a transaction
so duplicate rows are never created, while preserving ETL run & DQ audit history.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

from database.connection import execute_sql_script
from src.config import PROJECT_ROOT
from src.preprocessing.cleaners import CleanedBundle
from src.validation.checks import QualityCheckResult, ReconciliationSummary

logger = logging.getLogger(__name__)

# Load order respects FK dependencies (dimensions -> orders -> children -> fact_orders).
TABLE_LOAD_ORDER: tuple[tuple[str, str], ...] = (
    ("category_translation", "dim_category_translation"),
    ("geolocation", "dim_geolocation"),
    ("customers", "dim_customers"),
    ("sellers", "dim_sellers"),
    ("products", "dim_products"),
    ("dim_date", "dim_date"),
    ("orders", "orders"),
    ("order_items", "order_items"),
    ("order_payments", "order_payments"),
    ("order_reviews", "order_reviews"),
    ("fact_orders", "fact_orders"),
)

# Reverse order used when truncating inside a single transaction.
TRUNCATE_ORDER_PG: tuple[str, ...] = (
    "fact_orders",
    "order_reviews",
    "order_payments",
    "order_items",
    "orders",
    "dim_date",
    "dim_products",
    "dim_sellers",
    "dim_customers",
    "dim_geolocation",
    "dim_category_translation",
)


def _prepare_df_for_sql(df: pd.DataFrame) -> pd.DataFrame:
    """Convert pandas nullable extension dtypes to SQLAlchemy-safe Python objects."""
    out = df.copy()
    for col in out.columns:
        dtype_str = str(out[col].dtype)
        if dtype_str == "string":
            out[col] = out[col].astype(object).where(out[col].notna(), None)
        elif dtype_str == "boolean":
            out[col] = out[col].astype(object).where(out[col].notna(), None)
        elif dtype_str == "Int64":
            out[col] = out[col].astype(object).where(out[col].notna(), None)
    return out


def _ensure_postgres_objects(engine: Engine) -> None:
    schema_sql = PROJECT_ROOT / "sql" / "01_schema_postgres.sql"
    views_sql = PROJECT_ROOT / "sql" / "02_analytical_views_postgres.sql"
    execute_sql_script(engine, schema_sql)
    execute_sql_script(engine, views_sql)


def _verify_loaded_counts(
    engine: Engine,
    bundle: CleanedBundle,
    schema: str | None,
) -> dict[str, tuple[int, int]]:
    """Verify DB row counts match cleaned DataFrame row counts exactly."""
    mismatches: dict[str, tuple[int, int]] = {}
    with engine.connect() as conn:
        for bundle_key, db_table in TABLE_LOAD_ORDER:
            qualified = f"{schema}.{db_table}" if schema else db_table
            actual = int(conn.execute(text(f"SELECT COUNT(*) FROM {qualified}")).scalar_one())
            expected = len(bundle.tables[bundle_key])
            if actual != expected:
                mismatches[qualified] = (expected, actual)
    return mismatches


def load_bundle_to_postgres(
    engine: Engine,
    bundle: CleanedBundle,
    checks: list[QualityCheckResult],
    reconciliation: ReconciliationSummary,
    run_id: str,
    data_source: str,
    duration_seconds: float,
    schema: str = "analytics",
    chunk_size: int = 10_000,
) -> dict[str, int]:
    """Idempotently load all cleaned tables, audit records, and verify counts in PostgreSQL."""
    _ensure_postgres_objects(engine)
    loaded_counts: dict[str, int] = {}

    with engine.begin() as conn:
        # Atomic truncate inside transaction ensures rerun idempotency with zero duplicates.
        truncate_targets = ", ".join(f"{schema}.{tbl}" for tbl in TRUNCATE_ORDER_PG)
        conn.execute(text(f"TRUNCATE TABLE {truncate_targets} CASCADE"))

        for bundle_key, db_table in TABLE_LOAD_ORDER:
            df = _prepare_df_for_sql(bundle.tables[bundle_key])
            if not df.empty:
                # Stay safely below PostgreSQL's 65,535 bind-parameter limit per statement.
                safe_chunk = max(1, min(chunk_size, 50_000 // max(1, len(df.columns))))
                df.to_sql(
                    name=db_table,
                    con=conn,
                    schema=schema,
                    if_exists="append",
                    index=False,
                    chunksize=safe_chunk,
                    method="multi",
                )
            loaded_counts[db_table] = len(df)
            logger.info("Loaded %s.%s: %d rows", schema, db_table, len(df))

        # Record ETL run & data quality audit history (append-only).
        conn.execute(
            text(
                f"""
                INSERT INTO {schema}.etl_runs (
                    run_id, data_source, status, orders_loaded, is_reconciled, duration_seconds
                ) VALUES (
                    :run_id, :data_source, :status, :orders_loaded, :is_reconciled, :duration_seconds
                )
                ON CONFLICT (run_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    orders_loaded = EXCLUDED.orders_loaded,
                    is_reconciled = EXCLUDED.is_reconciled,
                    duration_seconds = EXCLUDED.duration_seconds
                """
            ),
            {
                "run_id": run_id,
                "data_source": data_source,
                "status": "COMPLETED" if reconciliation.is_reconciled else "RECON_FAILED",
                "orders_loaded": len(bundle.tables["fact_orders"]),
                "is_reconciled": reconciliation.is_reconciled,
                "duration_seconds": round(duration_seconds, 2),
            },
        )
        conn.execute(
            text(f"DELETE FROM {schema}.data_quality_audit WHERE run_id = :run_id"),
            {"run_id": run_id},
        )
        for chk in checks:
            conn.execute(
                text(
                    f"""
                    INSERT INTO {schema}.data_quality_audit (
                        run_id, table_name, check_name, status, metric_value, threshold, details
                    ) VALUES (
                        :run_id, :table_name, :check_name, :status, :metric_value, :threshold, :details
                    )
                    """
                ),
                {
                    "run_id": run_id,
                    "table_name": chk.table_name,
                    "check_name": chk.check_name,
                    "status": chk.status,
                    "metric_value": chk.metric_value,
                    "threshold": chk.threshold,
                    "details": chk.details,
                },
            )

    mismatches = _verify_loaded_counts(engine, bundle, schema=schema)
    if mismatches:
        raise RuntimeError(f"PostgreSQL row-count reconciliation mismatch: {mismatches}")

    return loaded_counts


def load_bundle_to_sqlite(
    engine: Engine,
    bundle: CleanedBundle,
    checks: list[QualityCheckResult],
    reconciliation: ReconciliationSummary,
    run_id: str,
    data_source: str,
    duration_seconds: float,
    chunk_size: int = 5_000,
) -> dict[str, int]:
    """Idempotently load cleaned tables into lightweight SQLite demo/fallback DB."""
    loaded_counts: dict[str, int] = {}

    with engine.begin() as conn:
        for bundle_key, db_table in TABLE_LOAD_ORDER:
            df = _prepare_df_for_sql(bundle.tables[bundle_key])
            df.to_sql(
                name=db_table,
                con=conn,
                if_exists="replace",
                index=False,
                chunksize=chunk_size,
            )
            loaded_counts[db_table] = len(df)
            logger.info("Loaded SQLite table %s: %d rows", db_table, len(df))

        # Add lightweight indexes for responsive Streamlit filtering
        index_statements = [
            "CREATE INDEX IF NOT EXISTS idx_dim_customers_unique_id ON dim_customers(customer_unique_id)",
            "CREATE INDEX IF NOT EXISTS idx_fact_orders_unique_id ON fact_orders(customer_unique_id)",
            "CREATE INDEX IF NOT EXISTS idx_fact_orders_year_month ON fact_orders(purchase_year_month)",
            "CREATE INDEX IF NOT EXISTS idx_fact_orders_state ON fact_orders(customer_state)",
            "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id)",
            "CREATE INDEX IF NOT EXISTS idx_order_items_seller_id ON order_items(seller_id)",
            "CREATE INDEX IF NOT EXISTS idx_order_items_product_id ON order_items(product_id)",
        ]
        for stmt in index_statements:
            conn.execute(text(stmt))

        # Store audit metadata inside SQLite as well
        run_df = pd.DataFrame(
            [
                {
                    "run_id": run_id,
                    "data_source": data_source,
                    "status": "COMPLETED" if reconciliation.is_reconciled else "RECON_FAILED",
                    "orders_loaded": len(bundle.tables["fact_orders"]),
                    "is_reconciled": reconciliation.is_reconciled,
                    "duration_seconds": round(duration_seconds, 2),
                }
            ]
        )
        run_df.to_sql("etl_runs", con=conn, if_exists="replace", index=False)

        audit_rows = [
            {
                "run_id": run_id,
                "table_name": chk.table_name,
                "check_name": chk.check_name,
                "status": chk.status,
                "metric_value": chk.metric_value,
                "threshold": chk.threshold,
                "details": chk.details,
            }
            for chk in checks
        ]
        pd.DataFrame(audit_rows).to_sql("data_quality_audit", con=conn, if_exists="replace", index=False)

    mismatches = _verify_loaded_counts(engine, bundle, schema=None)
    if mismatches:
        raise RuntimeError(f"SQLite row-count reconciliation mismatch: {mismatches}")

    return loaded_counts


def save_processed_parquet(bundle: CleanedBundle, output_dir: Path) -> list[Path]:
    """Persist all cleaned tables as compressed Parquet files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for name, df in bundle.tables.items():
        path = output_dir / f"{name}.parquet"
        df.to_parquet(path, index=False, compression="snappy")
        saved.append(path)
        logger.info("Saved Parquet: %s (%d rows)", path.name, len(df))
    return saved


def export_reporting_csvs(bundle: CleanedBundle, output_dir: Path) -> list[Path]:
    """Export cleaned CSV files (useful for Power BI / lightweight CSV demo mode)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for name, df in bundle.tables.items():
        path = output_dir / f"{name}.csv"
        df.to_csv(path, index=False, encoding="utf-8")
        saved.append(path)
        logger.info("Exported CSV: %s (%d rows)", path.name, len(df))
    return saved
