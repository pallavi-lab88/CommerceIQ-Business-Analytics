"""Environment-driven configuration for CommerceIQ.

Loads settings from `.env` (never committed) and environment variables.
Uses DB_HOST, DB_PORT, DB_NAME, DB_USER, and DB_PASSWORD for PostgreSQL,
plus an optional SQLite path for lightweight demo mode.
No credentials or passwords are hardcoded in this module.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus, urlsplit, urlunsplit

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Load `.env` from repository root if present; existing env vars take precedence.
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _resolve_path(value: str | None, default_relative: str) -> Path:
    raw = (value or default_relative).strip()
    path = Path(raw)
    return path if path.is_absolute() else PROJECT_ROOT / path


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(name: str, value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    try:
        parsed = int(value.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {value!r}.") from exc
    if parsed <= 0:
        raise ValueError(f"Environment variable {name} must be positive, got {parsed}.")
    return parsed


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    app_env: str
    app_name: str
    log_level: str
    demo_mode: bool

    data_raw_dir: Path
    data_processed_dir: Path
    data_sample_dir: Path
    reports_dir: Path
    logs_dir: Path

    csv_chunk_size: int
    db_insert_chunk_size: int

    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    db_schema_raw: str
    db_schema_analytics: str
    database_url_override: str | None
    sqlite_demo_path: Path

    forecast_horizon_weeks: int
    random_seed: int

    def get_database_url(self) -> str:
        """Build a SQLAlchemy PostgreSQL URL without hardcoding credentials.

        Raises:
            ValueError: If neither DATABASE_URL nor DB_PASSWORD is provided.
        """
        if self.database_url_override:
            return self.database_url_override
        if not self.db_password:
            raise ValueError(
                "Database password is not set. Copy `.env.example` to `.env` and configure "
                "DB_PASSWORD (or set DATABASE_URL)."
            )
        encoded_user = quote_plus(self.db_user)
        encoded_password = quote_plus(self.db_password)
        return (
            f"postgresql+psycopg2://{encoded_user}:{encoded_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    def get_sqlite_url(self, db_path: Path | None = None) -> str:
        """Build a SQLAlchemy SQLite URL for lightweight demo/fallback mode."""
        target = (db_path or self.sqlite_demo_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{target.as_posix()}"

    def ensure_directories(self) -> None:
        """Create runtime output directories if they do not exist."""
        for directory in (
            self.data_raw_dir,
            self.data_processed_dir,
            self.data_sample_dir,
            self.reports_dir,
            self.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


def mask_database_url(url: str) -> str:
    """Return a database URL with the password redacted for safe logging."""
    parts = urlsplit(url)
    if parts.password is None:
        return url
    host_port = f"{parts.hostname or ''}"
    if parts.port is not None:
        host_port = f"{host_port}:{parts.port}"
    username = parts.username or ""
    netloc = f"{username}:***@{host_port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def load_settings() -> Settings:
    """Load Settings from the current process environment."""
    database_url = os.getenv("DATABASE_URL")
    return Settings(
        app_env=os.getenv("APP_ENV", "development").strip(),
        app_name=os.getenv("APP_NAME", "CommerceIQ").strip(),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        demo_mode=_parse_bool(os.getenv("DEMO_MODE"), default=False),
        data_raw_dir=_resolve_path(os.getenv("DATA_RAW_DIR"), "data/raw"),
        data_processed_dir=_resolve_path(os.getenv("DATA_PROCESSED_DIR"), "data/processed"),
        data_sample_dir=_resolve_path(os.getenv("DATA_SAMPLE_DIR"), "data/sample"),
        reports_dir=_resolve_path(os.getenv("REPORTS_DIR"), "reports"),
        logs_dir=_resolve_path(os.getenv("LOGS_DIR"), "logs"),
        csv_chunk_size=_parse_int("CSV_CHUNK_SIZE", os.getenv("CSV_CHUNK_SIZE"), 50_000),
        db_insert_chunk_size=_parse_int(
            "DB_INSERT_CHUNK_SIZE", os.getenv("DB_INSERT_CHUNK_SIZE"), 10_000
        ),
        db_host=os.getenv("DB_HOST", "localhost").strip(),
        db_port=_parse_int("DB_PORT", os.getenv("DB_PORT"), 5432),
        db_name=os.getenv("DB_NAME", "commerceiq").strip(),
        db_user=os.getenv("DB_USER", "commerceiq_user").strip(),
        db_password=os.getenv("DB_PASSWORD", ""),
        db_schema_raw=os.getenv("DB_SCHEMA_RAW", "raw").strip(),
        db_schema_analytics=os.getenv("DB_SCHEMA_ANALYTICS", "analytics").strip(),
        database_url_override=database_url.strip() if database_url and database_url.strip() else None,
        sqlite_demo_path=_resolve_path(
            os.getenv("SQLITE_DEMO_PATH"), "data/sample/commerceiq_demo.db"
        ),
        forecast_horizon_weeks=_parse_int(
            "FORECAST_HORIZON_WEEKS", os.getenv("FORECAST_HORIZON_WEEKS"), 12
        ),
        random_seed=_parse_int("RANDOM_SEED", os.getenv("RANDOM_SEED"), 42),
    )
