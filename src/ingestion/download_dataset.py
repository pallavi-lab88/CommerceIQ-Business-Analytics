"""Dataset verification and optional Kaggle CLI download helper.

Never reads, prints, or exposes Kaggle credentials.
Supports manual download/extraction into `data/raw/` as the primary workflow.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from src.ingestion.schemas import KAGGLE_DATASET_SLUG, KAGGLE_DATASET_URL, RAW_TABLE_SPECS

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DatasetAvailability:
    """Status of required raw Olist CSV files in `data/raw/`."""

    raw_dir: Path
    present_files: list[str]
    missing_files: list[str]

    @property
    def is_complete(self) -> bool:
        return len(self.missing_files) == 0


def check_raw_dataset(raw_dir: Path) -> DatasetAvailability:
    """Inspect `raw_dir` and report which expected Olist CSV files exist."""
    present: list[str] = []
    missing: list[str] = []
    for spec in RAW_TABLE_SPECS.values():
        if (raw_dir / spec.filename).is_file():
            present.append(spec.filename)
        else:
            missing.append(spec.filename)
    return DatasetAvailability(raw_dir=raw_dir, present_files=present, missing_files=missing)


def has_kaggle_credentials() -> bool:
    """Return True if Kaggle credentials appear configured without reading secret values."""
    kaggle_json = Path.home() / ".kaggle" / "kaggle.json"
    if kaggle_json.is_file():
        return True
    has_env_pair = bool(os.getenv("KAGGLE_USERNAME") and os.getenv("KAGGLE_KEY"))
    return has_env_pair


def format_manual_download_instructions(raw_dir: Path, missing_files: list[str]) -> str:
    """Return exact manual download instructions for the real Olist dataset."""
    file_lines = "\n".join(f"  - {name}" for name in missing_files)
    return (
        "Real Olist dataset execution is PENDING because required CSV files are missing.\n\n"
        "Manual Download Instructions:\n"
        f"  1. Open: {KAGGLE_DATASET_URL}\n"
        "  2. Sign in to Kaggle (free account) and click 'Download' to obtain the ZIP archive.\n"
        f"  3. Extract all CSV files directly into:\n       {raw_dir.resolve()}\n"
        "  4. Verify these files are present:\n"
        f"{file_lines}\n\n"
        "Optional Kaggle CLI (only if you already configured Kaggle credentials):\n"
        "  pip install kaggle\n"
        f"  kaggle datasets download -d {KAGGLE_DATASET_SLUG} -p \"{raw_dir.resolve()}\" --unzip\n\n"
        "Tip: To verify the pipeline without real data, run:\n"
        "  python -m src.ingestion.pipeline --demo"
    )


def download_via_kaggle_cli(raw_dir: Path) -> bool:
    """Attempt download using the official Kaggle CLI only if already configured.

    Returns:
        True if download succeeded and all 9 CSV files are present; False otherwise.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    kaggle_exe = shutil.which("kaggle")
    if not kaggle_exe:
        logger.warning("Kaggle CLI ('kaggle') is not installed on PATH. Skipping auto-download.")
        return False

    if not has_kaggle_credentials():
        logger.warning(
            "Kaggle credentials are not configured (~/.kaggle/kaggle.json or "
            "KAGGLE_USERNAME/KAGGLE_KEY). Skipping auto-download."
        )
        return False

    logger.info("Downloading dataset '%s' via official Kaggle CLI...", KAGGLE_DATASET_SLUG)
    command = [
        kaggle_exe,
        "datasets",
        "download",
        "-d",
        KAGGLE_DATASET_SLUG,
        "-p",
        str(raw_dir),
        "--unzip",
    ]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        logger.error("Failed to invoke Kaggle CLI: %s", exc)
        return False

    if result.returncode != 0:
        logger.error("Kaggle CLI exited with status %s.", result.returncode)
        if result.stderr:
            logger.error("Kaggle CLI error summary: %s", result.stderr.strip().splitlines()[-1])
        return False

    availability = check_raw_dataset(raw_dir)
    if availability.is_complete:
        logger.info("All %d Olist CSV files downloaded and verified.", len(RAW_TABLE_SPECS))
        return True

    logger.warning(
        "Kaggle download finished, but %d file(s) are still missing: %s",
        len(availability.missing_files),
        ", ".join(availability.missing_files),
    )
    return False
