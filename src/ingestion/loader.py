"""Memory-conscious chunked CSV loader for the Olist E-Commerce dataset.

Never modifies raw files inside `data/raw/`. Identifier and ZIP columns are
read as strings to preserve leading zeros (e.g., ZIP prefixes like '01001').
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.ingestion.schemas import RAW_TABLE_SPECS, RawTableSpec

logger = logging.getLogger(__name__)


class SchemaValidationError(ValueError):
    """Raised when a raw CSV file is missing required columns."""


def read_raw_csv(
    file_path: Path,
    spec: RawTableSpec,
    chunk_size: int = 50_000,
) -> pd.DataFrame:
    """Read one raw Olist CSV in chunks with safe dtypes and header verification.

    Args:
        file_path: Path to the raw CSV file.
        spec: Table schema specification.
        chunk_size: Number of rows per chunk (tuned for 8 GB RAM laptops).

    Returns:
        Concatenated raw DataFrame (identifier columns preserved as strings).

    Raises:
        FileNotFoundError: If the CSV does not exist.
        SchemaValidationError: If required columns are missing.
    """
    if not file_path.is_file():
        raise FileNotFoundError(f"Expected raw dataset file not found: {file_path}")

    # Validate header before reading full file into memory.
    header_df = pd.read_csv(file_path, nrows=0, encoding="utf-8-sig")
    actual_columns = [col.strip() for col in header_df.columns]
    missing_cols = [col for col in spec.required_columns if col not in actual_columns]
    if missing_cols:
        raise SchemaValidationError(
            f"File '{file_path.name}' is missing required column(s): {missing_cols}"
        )

    dtype_map = {col: "string" for col in spec.id_columns}

    chunks: list[pd.DataFrame] = []
    reader = pd.read_csv(
        file_path,
        dtype=dtype_map,
        chunksize=chunk_size,
        encoding="utf-8-sig",
        low_memory=False,
        keep_default_na=True,
    )
    total_rows = 0
    for chunk in reader:
        chunk.columns = [col.strip() for col in chunk.columns]
        # Keep only defined columns if unexpected trailing columns appear; log if extra.
        extra_cols = [col for col in chunk.columns if col not in spec.required_columns]
        if extra_cols and total_rows == 0:
            logger.warning("Ignoring extra column(s) in '%s': %s", file_path.name, extra_cols)
        chunks.append(chunk[list(spec.required_columns)])
        total_rows += len(chunk)

    if not chunks:
        logger.warning("Raw file '%s' contains zero data rows.", file_path.name)
        return pd.DataFrame(columns=list(spec.required_columns))

    df = pd.concat(chunks, ignore_index=True)
    logger.info("Loaded raw table '%s': %d rows from %s", spec.name, len(df), file_path.name)
    return df


def load_all_raw_tables(raw_dir: Path, chunk_size: int = 50_000) -> dict[str, pd.DataFrame]:
    """Load all 9 Olist raw CSV files from `raw_dir` into a dictionary."""
    tables: dict[str, pd.DataFrame] = {}
    for name, spec in RAW_TABLE_SPECS.items():
        tables[name] = read_raw_csv(raw_dir / spec.filename, spec, chunk_size=chunk_size)
    return tables
