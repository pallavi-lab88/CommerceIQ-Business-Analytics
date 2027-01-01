"""Unit tests for environment-driven configuration and logging setup.

Uses synthetic test environment values only (no real credentials or dataset records).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.config import load_settings, mask_database_url
from src.logging_config import setup_logging


def test_load_settings_builds_database_url_from_db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_HOST", "localhost")
    monkeypatch.setenv("DB_PORT", "5432")
    monkeypatch.setenv("DB_NAME", "commerceiq_test")
    monkeypatch.setenv("DB_USER", "test_user")
    monkeypatch.setenv("DB_PASSWORD", "test@pass")

    settings = load_settings()
    url = settings.get_database_url()

    assert url == "postgresql+psycopg2://test_user:test%40pass@localhost:5432/commerceiq_test"
    assert "test%40pass" not in mask_database_url(url)
    assert "***" in mask_database_url(url)


def test_get_database_url_raises_without_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_PASSWORD", "")

    settings = load_settings()
    with pytest.raises(ValueError, match="DB_PASSWORD"):
        settings.get_database_url()


def test_get_sqlite_url_creates_parent_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "nested" / "demo.db"
    monkeypatch.setenv("SQLITE_DEMO_PATH", str(target))
    settings = load_settings()

    url = settings.get_sqlite_url()
    assert url.startswith("sqlite:///")
    assert target.parent.exists()


def test_invalid_integer_env_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CSV_CHUNK_SIZE", "not_a_number")

    with pytest.raises(ValueError, match="CSV_CHUNK_SIZE"):
        load_settings()


def test_setup_logging_creates_rotating_log_file(tmp_path: Path) -> None:
    logger = setup_logging(log_level="INFO", log_dir=tmp_path, log_filename="unit_test.log")
    logger.info("Foundation logging smoke test.")

    log_file = tmp_path / "unit_test.log"
    assert log_file.exists()
    assert "Foundation logging smoke test." in log_file.read_text(encoding="utf-8")

    # Release file handle cleanly on Windows before pytest removes tmp_path.
    for handler in logger.handlers[:]:
        handler.close()
        logger.removeHandler(handler)
