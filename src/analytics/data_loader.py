"""Backend-agnostic data loader for the CommerceIQ analytics layer.

Supports loading cleaned warehouse tables from:
  1. PostgreSQL (`analytics` schema)
  2. SQLite (real fallback or clearly labeled `SYNTHETIC_DEMO` DB)
  3. Parquet (`data/processed/` or `data/sample/demo_processed/`)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from database.connection import create_postgres_engine, create_sqlite_engine, test_connection
from src.config import Settings, load_settings

logger = logging.getLogger(__name__)

ANALYTICS_TABLES: tuple[str, ...] = (
    "dim_customers",
    "dim_sellers",
    "dim_products",
    "dim_date",
    "orders",
    "order_items",
    "order_payments",
    "order_reviews",
    "fact_orders",
)

# Map warehouse table names back to parquet filenames produced by the ETL pipeline.
PARQUET_FILENAME_MAP: dict[str, str] = {
    "dim_customers": "customers.parquet",
    "dim_sellers": "sellers.parquet",
    "dim_products": "products.parquet",
    "dim_date": "dim_date.parquet",
    "orders": "orders.parquet",
    "order_items": "order_items.parquet",
    "order_payments": "order_payments.parquet",
    "order_reviews": "order_reviews.parquet",
    "fact_orders": "fact_orders.parquet",
}

TIMESTAMP_COLUMNS: dict[str, tuple[str, ...]] = {
    "orders": (
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ),
    "fact_orders": (
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ),
    "order_items": ("shipping_limit_date",),
    "order_reviews": ("review_creation_date", "review_answer_timestamp"),
}


@dataclass
class AnalyticsDataset:
    """In-memory container of warehouse tables for Python analytics modules."""

    tables: dict[str, pd.DataFrame]
    data_source: str  # OLIST_REAL | SYNTHETIC_DEMO | UNKNOWN
    backend: str  # postgres | sqlite | parquet

    def __getitem__(self, key: str) -> pd.DataFrame:
        return self.tables[key]


def _coerce_timestamps(df: pd.DataFrame, table_name: str) -> pd.DataFrame:
    for col in TIMESTAMP_COLUMNS.get(table_name, ()):
        if col in df.columns and not pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
    return df


def load_from_parquet(parquet_dir: Path, data_source: str = "OLIST_REAL") -> AnalyticsDataset:
    """Load analytics tables from Parquet files produced by the ETL pipeline."""
    tables: dict[str, pd.DataFrame] = {}
    for table_name, filename in PARQUET_FILENAME_MAP.items():
        path = parquet_dir / filename
        if not path.is_file():
            raise FileNotFoundError(f"Expected processed Parquet file not found: {path}")
        df = pd.read_parquet(path)
        tables[table_name] = _coerce_timestamps(df, table_name)
    logger.info("Loaded %d analytics tables from Parquet (%s).", len(tables), parquet_dir)
    return AnalyticsDataset(tables=tables, data_source=data_source, backend="parquet")


def load_from_postgres(settings: Settings | None = None) -> AnalyticsDataset:
    """Load analytics tables from PostgreSQL `analytics` schema."""
    cfg = settings or load_settings()
    engine = create_postgres_engine(cfg)
    if not test_connection(engine):
        raise ConnectionError("Cannot connect to PostgreSQL. Check DB_* variables in .env.")
    schema = cfg.db_schema_analytics
    tables: dict[str, pd.DataFrame] = {}
    try:
        with engine.connect() as conn:
            for table_name in ANALYTICS_TABLES:
                df = pd.read_sql_query(text(f"SELECT * FROM {schema}.{table_name}"), conn)
                tables[table_name] = _coerce_timestamps(df, table_name)
            run_row = conn.execute(
                text(f"SELECT data_source FROM {schema}.etl_runs ORDER BY run_timestamp DESC LIMIT 1")
            ).fetchone()
            source = str(run_row[0]) if run_row else "OLIST_REAL"
    finally:
        engine.dispose()
    logger.info("Loaded %d analytics tables from PostgreSQL (source=%s).", len(tables), source)
    return AnalyticsDataset(tables=tables, data_source=source, backend="postgres")


def load_from_sqlite(sqlite_path: Path) -> AnalyticsDataset:
    """Load analytics tables from SQLite fallback or demo database."""
    if not sqlite_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")
    engine = create_sqlite_engine(sqlite_path)
    tables: dict[str, pd.DataFrame] = {}
    try:
        with engine.connect() as conn:
            for table_name in ANALYTICS_TABLES:
                df = pd.read_sql_query(text(f"SELECT * FROM {table_name}"), conn)
                tables[table_name] = _coerce_timestamps(df, table_name)
            run_row = conn.execute(text("SELECT data_source FROM etl_runs LIMIT 1")).fetchone()
            source = str(run_row[0]) if run_row else "UNKNOWN"
    finally:
        engine.dispose()
    logger.info("Loaded %d analytics tables from SQLite (source=%s).", len(tables), source)
    return AnalyticsDataset(tables=tables, data_source=source, backend="sqlite")


def load_analytics_dataset(
    source: str = "auto",
    settings: Settings | None = None,
) -> AnalyticsDataset:
    """Load analytics dataset from the requested backend (`auto`, `postgres`, `sqlite`, `parquet`)."""
    cfg = settings or load_settings()
    if source == "postgres":
        return load_from_postgres(cfg)
    if source == "sqlite":
        return load_from_sqlite(cfg.sqlite_demo_path)
    if source == "parquet":
        return load_from_parquet(cfg.data_processed_dir, data_source="OLIST_REAL")

    # Auto mode: prefer real Parquet -> PostgreSQL -> SQLite demo (explicitly labeled)
    if (cfg.data_processed_dir / "fact_orders.parquet").is_file():
        return load_from_parquet(cfg.data_processed_dir, data_source="OLIST_REAL")
    if cfg.db_password or cfg.database_url_override:
        try:
            return load_from_postgres(cfg)
        except Exception as exc:
            logger.warning("PostgreSQL unavailable in auto mode (%s); checking SQLite.", exc)
    if cfg.sqlite_demo_path.is_file():
        return load_from_sqlite(cfg.sqlite_demo_path)
    raise FileNotFoundError(
        "No analytics data source found. Extract the Olist CSVs into data/raw/ and run "
        "`python -m src.ingestion.pipeline`, or run `python -m src.ingestion.pipeline --demo`."
    )
