"""SQLAlchemy engine factories for PostgreSQL and lightweight SQLite demo mode."""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError

from src.config import Settings, mask_database_url

logger = logging.getLogger(__name__)


def create_postgres_engine(settings: Settings) -> Engine:
    """Create a pooled SQLAlchemy engine for PostgreSQL using env vars."""
    url = settings.get_database_url()
    logger.info("Connecting to PostgreSQL at %s", mask_database_url(url))
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=2,
        future=True,
    )


def create_sqlite_engine(db_path: Path) -> Engine:
    """Create a SQLAlchemy SQLite engine with foreign key enforcement enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite:///{db_path.resolve().as_posix()}"
    logger.info("Using SQLite database at %s", db_path)
    engine = create_engine(url, future=True)

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def test_connection(engine: Engine) -> bool:
    """Return True if a lightweight SELECT 1 health check succeeds."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as exc:
        logger.error("Database connectivity check failed: %s", exc)
        return False


def execute_sql_script(engine: Engine, sql_path: Path) -> None:
    """Execute a SQL DDL/view script file against PostgreSQL inside a transaction."""
    if not sql_path.is_file():
        raise FileNotFoundError(f"SQL script not found: {sql_path}")
    sql_text = sql_path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.exec_driver_sql(sql_text)
    logger.info("Executed SQL script: %s", sql_path.name)
