"""Automated data cleaning, standardization, and reporting-grain builders.

Every cleaning decision is explicitly recorded in `TableCleaningSummary` so the
Data Quality Report documents original counts, processed counts, missing stats,
duplicate counts, invalid values, excluded records, and exact reasons.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.ingestion.schemas import (
    ALLOWED_ORDER_STATUSES,
    ALLOWED_PAYMENT_TYPES,
    BRAZIL_LAT_RANGE,
    BRAZIL_LNG_RANGE,
    PRODUCT_COLUMN_RENAMES,
    STATUSES_ALLOWING_NULL_DELIVERY,
)

logger = logging.getLogger(__name__)


@dataclass
class TableCleaningSummary:
    """Structured audit summary produced while cleaning one raw dataset table."""

    table_name: str
    original_rows: int
    processed_rows: int
    exact_duplicates_removed: int = 0
    key_duplicates_removed: int = 0
    missing_values_before: dict[str, int] = field(default_factory=dict)
    missing_values_after: dict[str, int] = field(default_factory=dict)
    invalid_records: dict[str, int] = field(default_factory=dict)
    excluded_reasons: dict[str, int] = field(default_factory=dict)
    cleaning_actions: list[str] = field(default_factory=list)

    @property
    def total_excluded(self) -> int:
        return self.original_rows - self.processed_rows


@dataclass
class CleanedBundle:
    """Container for all cleaned dimension, transactional, and reporting tables."""

    tables: dict[str, pd.DataFrame]
    summaries: dict[str, TableCleaningSummary]
    unmatched_foreign_keys: dict[str, int]
    notes: list[str] = field(default_factory=list)


def _missing_counts(df: pd.DataFrame) -> dict[str, int]:
    """Return non-zero null/empty counts per column."""
    counts: dict[str, int] = {}
    for col in df.columns:
        nulls = int(df[col].isna().sum())
        if nulls > 0:
            counts[col] = nulls
    return counts


def _record_exclusion(summary: TableCleaningSummary, reason: str, count: int) -> None:
    if count > 0:
        summary.excluded_reasons[reason] = summary.excluded_reasons.get(reason, 0) + count


def _clean_identifier(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").str.strip()
    cleaned = cleaned.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "null": pd.NA})
    return cleaned


def _normalize_zip_prefix(series: pd.Series) -> pd.Series:
    cleaned = _clean_identifier(series)
    cleaned = cleaned.str.replace(r"\.0$", "", regex=True)
    cleaned = cleaned.str.replace(r"\D+", "", regex=True)
    cleaned = cleaned.replace({"": pd.NA})
    return cleaned.str.zfill(5)


def _normalize_text(series: pd.Series, case: str = "title") -> pd.Series:
    cleaned = series.astype("string").str.strip()
    cleaned = cleaned.str.replace(r"\s+", " ", regex=True)
    cleaned = cleaned.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    if case == "upper":
        return cleaned.str.upper()
    if case == "lower":
        return cleaned.str.lower()
    if case == "title":
        return cleaned.str.title()
    return cleaned


def _normalize_category_token(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").str.strip().str.lower()
    cleaned = cleaned.apply(
        lambda val: re.sub(r"[^a-z0-9]+", "_", str(val)).strip("_")
        if pd.notna(val) and str(val).strip()
        else pd.NA
    )
    cleaned = cleaned.astype("string").replace({"": pd.NA})
    return cleaned


def _parse_timestamps(
    df: pd.DataFrame,
    columns: list[str],
    summary: TableCleaningSummary,
) -> pd.DataFrame:
    for col in columns:
        raw_non_null = int(df[col].notna().sum())
        df[col] = pd.to_datetime(df[col], errors="coerce", format="mixed")
        parsed_non_null = int(df[col].notna().sum())
        unparseable = raw_non_null - parsed_non_null
        if unparseable > 0:
            summary.invalid_records[f"unparseable_timestamp_{col}"] = unparseable
    return df


def _drop_exact_duplicates(df: pd.DataFrame, summary: TableCleaningSummary) -> pd.DataFrame:
    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        df = df.drop_duplicates().reset_index(drop=True)
        summary.exact_duplicates_removed += dup_count
        _record_exclusion(summary, "exact_duplicate_row", dup_count)
    return df


def _clean_category_translation(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="category_translation",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["product_category_name"] = _normalize_category_token(df["product_category_name"])
    df["product_category_name_english"] = _normalize_category_token(
        df["product_category_name_english"]
    )
    df = _drop_exact_duplicates(df, summary)

    invalid_pk = int(df["product_category_name"].isna().sum())
    if invalid_pk:
        df = df[df["product_category_name"].notna()].copy()
        summary.invalid_records["missing_product_category_name"] = invalid_pk
        _record_exclusion(summary, "missing_category_key", invalid_pk)

    missing_en = int(df["product_category_name_english"].isna().sum())
    if missing_en:
        df["product_category_name_english"] = df["product_category_name_english"].fillna(
            df["product_category_name"]
        )
        summary.invalid_records["missing_english_translation_filled_with_pt"] = missing_en

    key_dups = int(df.duplicated(subset=["product_category_name"]).sum())
    if key_dups:
        df = df.drop_duplicates(subset=["product_category_name"], keep="first")
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_category_key", key_dups)

    summary.cleaning_actions.extend(
        [
            "Normalized Portuguese and English category names to lowercase snake_case.",
            "Removed exact and duplicate category key rows.",
            "Filled missing English translations with normalized Portuguese name (if any).",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _clean_customers(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="customers",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["customer_id"] = _clean_identifier(df["customer_id"])
    df["customer_unique_id"] = _clean_identifier(df["customer_unique_id"])
    df["customer_zip_code_prefix"] = _normalize_zip_prefix(df["customer_zip_code_prefix"])
    df["customer_city"] = _normalize_text(df["customer_city"], case="title")
    df["customer_state"] = _normalize_text(df["customer_state"], case="upper")
    df = _drop_exact_duplicates(df, summary)

    bad_id = df["customer_id"].isna() | df["customer_unique_id"].isna()
    bad_id_count = int(bad_id.sum())
    if bad_id_count:
        df = df[~bad_id].copy()
        summary.invalid_records["missing_customer_identifiers"] = bad_id_count
        _record_exclusion(summary, "missing_customer_id_or_unique_id", bad_id_count)

    key_dups = int(df.duplicated(subset=["customer_id"]).sum())
    if key_dups:
        df = df.drop_duplicates(subset=["customer_id"], keep="first")
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_customer_id", key_dups)

    bad_state = df["customer_state"].notna() & (df["customer_state"].str.len() != 2)
    bad_state_count = int(bad_state.sum())
    if bad_state_count:
        summary.invalid_records["non_2char_customer_state"] = bad_state_count

    summary.cleaning_actions.extend(
        [
            "Trimmed and validated customer_id and customer_unique_id (preserved both for retention modeling).",
            "Zero-padded customer_zip_code_prefix to 5-digit string.",
            "Standardized customer_city (Title Case) and customer_state (UPPERCASE).",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _clean_sellers(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="sellers",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["seller_id"] = _clean_identifier(df["seller_id"])
    df["seller_zip_code_prefix"] = _normalize_zip_prefix(df["seller_zip_code_prefix"])
    df["seller_city"] = _normalize_text(df["seller_city"], case="title")
    df["seller_state"] = _normalize_text(df["seller_state"], case="upper")
    df = _drop_exact_duplicates(df, summary)

    bad_pk = int(df["seller_id"].isna().sum())
    if bad_pk:
        df = df[df["seller_id"].notna()].copy()
        summary.invalid_records["missing_seller_id"] = bad_pk
        _record_exclusion(summary, "missing_seller_id", bad_pk)

    key_dups = int(df.duplicated(subset=["seller_id"]).sum())
    if key_dups:
        df = df.drop_duplicates(subset=["seller_id"], keep="first")
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_seller_id", key_dups)

    summary.cleaning_actions.extend(
        [
            "Trimmed and validated seller_id.",
            "Zero-padded seller_zip_code_prefix to 5-digit string.",
            "Standardized seller_city (Title Case) and seller_state (UPPERCASE).",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _clean_geolocation(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="geolocation",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["geolocation_zip_code_prefix"] = _normalize_zip_prefix(df["geolocation_zip_code_prefix"])
    df["geolocation_lat"] = pd.to_numeric(df["geolocation_lat"], errors="coerce")
    df["geolocation_lng"] = pd.to_numeric(df["geolocation_lng"], errors="coerce")
    df["geolocation_city"] = _normalize_text(df["geolocation_city"], case="title")
    df["geolocation_state"] = _normalize_text(df["geolocation_state"], case="upper")

    exact_dups = int(df.duplicated().sum())
    if exact_dups:
        df = df.drop_duplicates().reset_index(drop=True)
        summary.exact_duplicates_removed += exact_dups
        _record_exclusion(summary, "exact_duplicate_coordinate_row", exact_dups)

    bad_zip = int(df["geolocation_zip_code_prefix"].isna().sum())
    if bad_zip:
        df = df[df["geolocation_zip_code_prefix"].notna()].copy()
        summary.invalid_records["missing_zip_prefix"] = bad_zip
        _record_exclusion(summary, "missing_zip_prefix", bad_zip)

    # Global coordinate bounds check
    bad_global_coord = (
        df["geolocation_lat"].isna()
        | df["geolocation_lng"].isna()
        | ~df["geolocation_lat"].between(-90.0, 90.0)
        | ~df["geolocation_lng"].between(-180.0, 180.0)
    )
    bad_global_count = int(bad_global_coord.sum())
    if bad_global_count:
        df = df[~bad_global_coord].copy()
        summary.invalid_records["invalid_global_lat_lng"] = bad_global_count
        _record_exclusion(summary, "invalid_lat_lng_bounds", bad_global_count)

    # Brazil bounding-box filter (flag & remove obvious geocoding outliers before median)
    outside_brazil = ~df["geolocation_lat"].between(*BRAZIL_LAT_RANGE) | ~df[
        "geolocation_lng"
    ].between(*BRAZIL_LNG_RANGE)
    outside_count = int(outside_brazil.sum())
    if outside_count:
        summary.invalid_records["outside_brazil_bounding_box"] = outside_count
        df = df[~outside_brazil].copy()
        _record_exclusion(summary, "outside_brazil_bounding_box", outside_count)

    # Aggregate to unique ZIP-prefix grain (prevents many-to-many join explosion & saves RAM)
    pre_agg_rows = len(df)
    if df.empty:
        agg = pd.DataFrame(
            columns=[
                "geolocation_zip_code_prefix",
                "geolocation_lat",
                "geolocation_lng",
                "geolocation_city",
                "geolocation_state",
                "coordinate_sample_count",
            ]
        )
    else:
        grouped = df.groupby("geolocation_zip_code_prefix", as_index=False).agg(
            geolocation_lat=("geolocation_lat", "median"),
            geolocation_lng=("geolocation_lng", "median"),
            geolocation_city=("geolocation_city", lambda s: s.mode().iloc[0] if not s.mode().empty else pd.NA),
            geolocation_state=("geolocation_state", lambda s: s.mode().iloc[0] if not s.mode().empty else pd.NA),
            coordinate_sample_count=("geolocation_lat", "size"),
        )
        agg = grouped

    collapsed = pre_agg_rows - len(agg)
    if collapsed > 0:
        summary.key_duplicates_removed += collapsed
        _record_exclusion(summary, "collapsed_to_zip_prefix_median", collapsed)

    summary.cleaning_actions.extend(
        [
            "Zero-padded geolocation_zip_code_prefix to 5-digit string.",
            "Removed coordinates outside global [-90..90, -180..180] and Brazil bounding box.",
            "Aggregated duplicate coordinates to 1 median (lat, lng) row per ZIP prefix to prevent join fan-out and minimize RAM usage.",
        ]
    )
    summary.processed_rows = len(agg)
    summary.missing_values_after = _missing_counts(agg)
    return agg.reset_index(drop=True), summary


def _clean_products(
    raw: pd.DataFrame,
    cat_translation: pd.DataFrame,
) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="products",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy().rename(columns=PRODUCT_COLUMN_RENAMES)
    df["product_id"] = _clean_identifier(df["product_id"])
    df["product_category_name"] = _normalize_category_token(df["product_category_name"])

    numeric_cols = [
        "product_name_length",
        "product_description_length",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        neg_count = int((df[col] < 0).sum())
        if neg_count:
            summary.invalid_records[f"negative_{col}"] = neg_count
            df.loc[df[col] < 0, col] = np.nan

    df = _drop_exact_duplicates(df, summary)

    bad_pk = int(df["product_id"].isna().sum())
    if bad_pk:
        df = df[df["product_id"].notna()].copy()
        summary.invalid_records["missing_product_id"] = bad_pk
        _record_exclusion(summary, "missing_product_id", bad_pk)

    key_dups = int(df.duplicated(subset=["product_id"]).sum())
    if key_dups:
        df = df.drop_duplicates(subset=["product_id"], keep="first")
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_product_id", key_dups)

    # Track and fill missing category names with explicit 'unknown' sentinel
    missing_cat = int(df["product_category_name"].isna().sum())
    if missing_cat:
        df["product_category_name"] = df["product_category_name"].fillna("unknown")
        summary.invalid_records["missing_category_filled_unknown"] = missing_cat

    lookup = cat_translation.set_index("product_category_name")["product_category_name_english"]
    df["category_name_en"] = df["product_category_name"].map(lookup)
    unmapped_mask = (df["product_category_name"] != "unknown") & df["category_name_en"].isna()
    unmapped_count = int(unmapped_mask.sum())
    if unmapped_count:
        summary.invalid_records["untranslated_category_name"] = unmapped_count
    df["category_is_translated"] = df["category_name_en"].notna()
    df["category_name_en"] = df["category_name_en"].fillna(df["product_category_name"])

    # Convert integer count columns safely using nullable Int64
    for col in ("product_name_length", "product_description_length", "product_photos_qty"):
        df[col] = df[col].round().astype("Int64")

    summary.cleaning_actions.extend(
        [
            "Fixed raw column typos: product_name_lenght -> product_name_length, product_description_lenght -> product_description_length.",
            "Normalized category names to lowercase snake_case and filled missing with 'unknown'.",
            "Mapped Portuguese category names to English using product_category_name_translation (with fallback & category_is_translated flag).",
            "Coerced negative physical dimension/weight values to NULL rather than dropping valid products.",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _clean_orders(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="orders",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["order_id"] = _clean_identifier(df["order_id"])
    df["customer_id"] = _clean_identifier(df["customer_id"])
    df["order_status"] = _normalize_text(df["order_status"], case="lower")
    df = _parse_timestamps(
        df,
        [
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ],
        summary,
    )
    df = _drop_exact_duplicates(df, summary)

    bad_pk = df["order_id"].isna() | df["customer_id"].isna() | df["order_purchase_timestamp"].isna()
    bad_pk_count = int(bad_pk.sum())
    if bad_pk_count:
        df = df[~bad_pk].copy()
        summary.invalid_records["missing_order_id_customer_id_or_purchase_ts"] = bad_pk_count
        _record_exclusion(summary, "missing_required_order_key_or_purchase_ts", bad_pk_count)

    key_dups = int(df.duplicated(subset=["order_id"]).sum())
    if key_dups:
        df = df.sort_values("order_purchase_timestamp").drop_duplicates(
            subset=["order_id"], keep="last"
        )
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_order_id", key_dups)

    invalid_status = ~df["order_status"].isin(ALLOWED_ORDER_STATUSES)
    invalid_status_count = int(invalid_status.sum())
    if invalid_status_count:
        summary.invalid_records["unexpected_order_status"] = invalid_status_count

    # Nullable delivery date check: delivered orders should have a delivered timestamp;
    # non-delivered orders (canceled, unavailable, shipped, etc.) legitimately have NULL.
    delivered_missing_date = (df["order_status"] == "delivered") & df[
        "order_delivered_customer_date"
    ].isna()
    delivered_missing_count = int(delivered_missing_date.sum())
    if delivered_missing_count:
        summary.invalid_records["delivered_order_missing_delivery_date"] = delivered_missing_count

    expected_null_delivery = (
        df["order_status"].isin(STATUSES_ALLOWING_NULL_DELIVERY)
        & df["order_delivered_customer_date"].isna()
    )
    summary.cleaning_actions.append(
        f"Preserved {int(expected_null_delivery.sum())} non-delivered orders with legitimate NULL delivery dates."
    )

    # Delivery timeline anomaly flags (flagged, NOT dropped, to preserve revenue reconciliation)
    approved_before_purchase = df["order_approved_at"].notna() & (
        df["order_approved_at"] < df["order_purchase_timestamp"]
    )
    carrier_before_purchase = df["order_delivered_carrier_date"].notna() & (
        df["order_delivered_carrier_date"] < df["order_purchase_timestamp"]
    )
    delivered_before_purchase = df["order_delivered_customer_date"].notna() & (
        df["order_delivered_customer_date"] < df["order_purchase_timestamp"]
    )
    delivered_before_carrier = (
        df["order_delivered_customer_date"].notna()
        & df["order_delivered_carrier_date"].notna()
        & (df["order_delivered_customer_date"] < df["order_delivered_carrier_date"])
    )

    for label, mask in (
        ("approved_before_purchase", approved_before_purchase),
        ("carrier_before_purchase", carrier_before_purchase),
        ("delivered_before_purchase", delivered_before_purchase),
        ("delivered_before_carrier", delivered_before_carrier),
    ):
        count = int(mask.sum())
        if count:
            summary.invalid_records[label] = count

    df["has_timeline_anomaly"] = (
        approved_before_purchase
        | carrier_before_purchase
        | delivered_before_purchase
        | delivered_before_carrier
    )

    # Derived delivery duration metrics (NaN when delivery date is legitimately NULL)
    df["delivery_days"] = (
        (df["order_delivered_customer_date"] - df["order_purchase_timestamp"]).dt.total_seconds()
        / 86400.0
    ).round(2)
    df["estimated_delivery_days"] = (
        (df["order_estimated_delivery_date"] - df["order_purchase_timestamp"]).dt.total_seconds()
        / 86400.0
    ).round(2)
    df["delivery_delay_days"] = (
        (df["order_delivered_customer_date"] - df["order_estimated_delivery_date"]).dt.total_seconds()
        / 86400.0
    ).round(2)
    has_delivery_dates = (
        df["order_delivered_customer_date"].notna() & df["order_estimated_delivery_date"].notna()
    )
    is_late = pd.Series(pd.NA, index=df.index, dtype="boolean")
    is_late.loc[has_delivery_dates] = (
        df.loc[has_delivery_dates, "order_delivered_customer_date"]
        > df.loc[has_delivery_dates, "order_estimated_delivery_date"]
    ).astype("boolean")
    df["is_delivered_late"] = is_late

    summary.cleaning_actions.extend(
        [
            "Parsed 5 order timestamp columns safely with errors='coerce'.",
            "Excluded only rows missing order_id, customer_id, or order_purchase_timestamp.",
            "Flagged delivery timeline inversions via has_timeline_anomaly without dropping financial records.",
            "Computed delivery_days, estimated_delivery_days, delivery_delay_days, and nullable boolean is_delivered_late.",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _clean_order_items(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="order_items",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["order_id"] = _clean_identifier(df["order_id"])
    df["product_id"] = _clean_identifier(df["product_id"])
    df["seller_id"] = _clean_identifier(df["seller_id"])
    df["order_item_id"] = pd.to_numeric(df["order_item_id"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce").round(2)
    df["freight_value"] = pd.to_numeric(df["freight_value"], errors="coerce").round(2)
    df = _parse_timestamps(df, ["shipping_limit_date"], summary)
    df = _drop_exact_duplicates(df, summary)

    bad_keys = (
        df["order_id"].isna()
        | df["product_id"].isna()
        | df["seller_id"].isna()
        | df["order_item_id"].isna()
        | (df["order_item_id"] < 1)
        | (df["order_item_id"] % 1 != 0)
    )
    bad_key_count = int(bad_keys.sum())
    if bad_key_count:
        df = df[~bad_keys].copy()
        summary.invalid_records["missing_order_item_identifiers"] = bad_key_count
        _record_exclusion(summary, "missing_order_item_identifiers", bad_key_count)

    df["order_item_id"] = df["order_item_id"].astype("int64")

    key_dups = int(df.duplicated(subset=["order_id", "order_item_id"]).sum())
    if key_dups:
        df = df.drop_duplicates(subset=["order_id", "order_item_id"], keep="first")
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_order_item_pk", key_dups)

    invalid_price = df["price"].isna() | (df["price"] < 0)
    invalid_price_count = int(invalid_price.sum())
    if invalid_price_count:
        summary.invalid_records["invalid_or_negative_price"] = invalid_price_count
        df = df[~invalid_price].copy()
        _record_exclusion(summary, "invalid_or_negative_price", invalid_price_count)

    invalid_freight = df["freight_value"].isna() | (df["freight_value"] < 0)
    invalid_freight_count = int(invalid_freight.sum())
    if invalid_freight_count:
        summary.invalid_records["invalid_or_negative_freight"] = invalid_freight_count
        df = df[~invalid_freight].copy()
        _record_exclusion(summary, "invalid_or_negative_freight", invalid_freight_count)

    zero_freight_count = int((df["freight_value"] == 0).sum())
    if zero_freight_count:
        summary.invalid_records["zero_freight_info_free_shipping"] = zero_freight_count

    df["item_gross_value"] = (df["price"] + df["freight_value"]).round(2)

    summary.cleaning_actions.extend(
        [
            "Validated composite PK (order_id, order_item_id) and foreign keys product_id/seller_id.",
            "Excluded rows with NULL or negative price or freight_value.",
            "Preserved zero freight_value rows (valid free-shipping promotions) and logged count.",
            "Added item_gross_value = price + freight_value.",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _clean_order_payments(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="order_payments",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["order_id"] = _clean_identifier(df["order_id"])
    df["payment_sequential"] = pd.to_numeric(df["payment_sequential"], errors="coerce")
    df["payment_type"] = _normalize_text(df["payment_type"], case="lower").fillna("not_defined")
    df["payment_installments"] = pd.to_numeric(df["payment_installments"], errors="coerce")
    df["payment_value"] = pd.to_numeric(df["payment_value"], errors="coerce").round(2)
    df = _drop_exact_duplicates(df, summary)

    bad_keys = (
        df["order_id"].isna()
        | df["payment_sequential"].isna()
        | (df["payment_sequential"] < 1)
        | (df["payment_sequential"] % 1 != 0)
    )
    bad_key_count = int(bad_keys.sum())
    if bad_key_count:
        df = df[~bad_keys].copy()
        summary.invalid_records["missing_payment_pk"] = bad_key_count
        _record_exclusion(summary, "missing_payment_pk", bad_key_count)

    df["payment_sequential"] = df["payment_sequential"].astype("int64")

    key_dups = int(df.duplicated(subset=["order_id", "payment_sequential"]).sum())
    if key_dups:
        df = df.drop_duplicates(subset=["order_id", "payment_sequential"], keep="first")
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_order_payment_pk", key_dups)

    invalid_type = ~df["payment_type"].isin(ALLOWED_PAYMENT_TYPES)
    invalid_type_count = int(invalid_type.sum())
    if invalid_type_count:
        summary.invalid_records["unexpected_payment_type"] = invalid_type_count

    invalid_value = df["payment_value"].isna() | (df["payment_value"] < 0)
    invalid_value_count = int(invalid_value.sum())
    if invalid_value_count:
        summary.invalid_records["invalid_or_negative_payment_value"] = invalid_value_count
        df = df[~invalid_value].copy()
        _record_exclusion(summary, "invalid_or_negative_payment_value", invalid_value_count)

    zero_value_count = int((df["payment_value"] == 0).sum())
    if zero_value_count:
        summary.invalid_records["zero_payment_value_info"] = zero_value_count

    neg_installments = df["payment_installments"].notna() & (df["payment_installments"] < 0)
    neg_inst_count = int(neg_installments.sum())
    if neg_inst_count:
        summary.invalid_records["negative_payment_installments"] = neg_inst_count
        df.loc[neg_installments, "payment_installments"] = np.nan

    df["payment_installments"] = df["payment_installments"].round().astype("Int64")

    summary.cleaning_actions.extend(
        [
            "Validated composite PK (order_id, payment_sequential).",
            "Normalized payment_type to lowercase; filled missing with 'not_defined'.",
            "Excluded rows with NULL or negative payment_value; preserved zero-value voucher/free records as informational.",
            "Coerced negative payment_installments to NULL.",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _clean_order_reviews(raw: pd.DataFrame) -> tuple[pd.DataFrame, TableCleaningSummary]:
    summary = TableCleaningSummary(
        table_name="order_reviews",
        original_rows=len(raw),
        processed_rows=0,
        missing_values_before=_missing_counts(raw),
    )
    df = raw.copy()
    df["review_id"] = _clean_identifier(df["review_id"])
    df["order_id"] = _clean_identifier(df["order_id"])
    df["review_score"] = pd.to_numeric(df["review_score"], errors="coerce")
    df["review_comment_title"] = _normalize_text(df["review_comment_title"], case="preserve")
    df["review_comment_message"] = _normalize_text(df["review_comment_message"], case="preserve")
    df = _parse_timestamps(df, ["review_creation_date", "review_answer_timestamp"], summary)
    df = _drop_exact_duplicates(df, summary)

    bad_keys = df["review_id"].isna() | df["order_id"].isna()
    bad_key_count = int(bad_keys.sum())
    if bad_key_count:
        df = df[~bad_keys].copy()
        summary.invalid_records["missing_review_or_order_id"] = bad_key_count
        _record_exclusion(summary, "missing_review_or_order_id", bad_key_count)

    # Deduplicate composite PK (review_id, order_id) keeping the latest answer timestamp
    key_dups = int(df.duplicated(subset=["review_id", "order_id"]).sum())
    if key_dups:
        df = df.sort_values(
            ["review_answer_timestamp", "review_creation_date"],
            na_position="first",
        ).drop_duplicates(subset=["review_id", "order_id"], keep="last")
        summary.key_duplicates_removed += key_dups
        _record_exclusion(summary, "duplicate_review_id_order_id", key_dups)

    invalid_score = df["review_score"].isna() | ~df["review_score"].between(1, 5)
    invalid_score_count = int(invalid_score.sum())
    if invalid_score_count:
        summary.invalid_records["invalid_review_score_out_of_1_5"] = invalid_score_count
        df = df[~invalid_score].copy()
        _record_exclusion(summary, "invalid_review_score", invalid_score_count)

    df["review_score"] = df["review_score"].round().astype("int64")
    df["has_comment"] = df["review_comment_message"].notna()

    # Keep track of shared review_id across multiple orders (known Olist quirk)
    shared_review_ids = int(df["review_id"].duplicated(keep=False).sum())
    if shared_review_ids:
        summary.invalid_records["shared_review_id_across_orders_info"] = shared_review_ids

    summary.cleaning_actions.extend(
        [
            "Used composite PK (review_id, order_id) to preserve valid reviews shared across multiple orders.",
            "Kept latest record by review_answer_timestamp when duplicate (review_id, order_id) rows occurred.",
            "Validated review_score within [1, 5] and added boolean has_comment flag.",
        ]
    )
    summary.processed_rows = len(df)
    summary.missing_values_after = _missing_counts(df)
    return df.reset_index(drop=True), summary


def _build_dim_date(orders: pd.DataFrame) -> pd.DataFrame:
    """Create a contiguous calendar dimension spanning all order purchase dates."""
    if orders.empty or orders["order_purchase_timestamp"].isna().all():
        return pd.DataFrame(
            columns=[
                "date_key",
                "full_date",
                "year",
                "quarter",
                "month",
                "month_name",
                "year_month",
                "week_of_year",
                "day_of_month",
                "day_of_week",
                "day_name",
                "is_weekend",
            ]
        )

    min_date = orders["order_purchase_timestamp"].min().normalize()
    max_date = orders["order_purchase_timestamp"].max().normalize()
    if orders["order_delivered_customer_date"].notna().any():
        max_date = max(max_date, orders["order_delivered_customer_date"].max().normalize())
    if orders["order_estimated_delivery_date"].notna().any():
        max_date = max(max_date, orders["order_estimated_delivery_date"].max().normalize())

    dates = pd.date_range(start=min_date, end=max_date, freq="D")
    dim = pd.DataFrame({"full_date": dates})
    dim["date_key"] = dim["full_date"].dt.strftime("%Y%m%d").astype("int64")
    dim["year"] = dim["full_date"].dt.year.astype("int64")
    dim["quarter"] = dim["full_date"].dt.quarter.astype("int64")
    dim["month"] = dim["full_date"].dt.month.astype("int64")
    dim["month_name"] = dim["full_date"].dt.strftime("%B")
    dim["year_month"] = dim["full_date"].dt.strftime("%Y-%m")
    dim["week_of_year"] = dim["full_date"].dt.isocalendar().week.astype("int64")
    dim["day_of_month"] = dim["full_date"].dt.day.astype("int64")
    dim["day_of_week"] = dim["full_date"].dt.dayofweek.astype("int64")  # 0=Mon, 6=Sun
    dim["day_name"] = dim["full_date"].dt.strftime("%A")
    dim["is_weekend"] = dim["day_of_week"] >= 5
    dim["full_date"] = dim["full_date"].dt.date
    return dim


def _build_fact_orders(
    orders: pd.DataFrame,
    customers: pd.DataFrame,
    order_items: pd.DataFrame,
    order_payments: pd.DataFrame,
    order_reviews: pd.DataFrame,
) -> pd.DataFrame:
    """Build reporting table `fact_orders` at strict 1-row-per-order_id grain.

    Pre-aggregates order_items, order_payments, and order_reviews to `order_id`
    BEFORE joining to eliminate duplicated financial totals (fan-out).
    Computes repeat-customer sequencing strictly on `customer_unique_id`.
    """
    if orders.empty:
        return pd.DataFrame(
            columns=[
                "order_id",
                "customer_id",
                "customer_unique_id",
                "customer_zip_code_prefix",
                "customer_city",
                "customer_state",
                "purchase_date_key",
                "purchase_year_month",
                "cohort_year_month",
                "order_status",
                "order_purchase_timestamp",
                "order_approved_at",
                "order_delivered_carrier_date",
                "order_delivered_customer_date",
                "order_estimated_delivery_date",
                "has_timeline_anomaly",
                "delivery_days",
                "estimated_delivery_days",
                "delivery_delay_days",
                "is_delivered_late",
                "is_canceled",
                "is_delivered",
                "items_count",
                "unique_products_count",
                "unique_sellers_count",
                "items_total",
                "freight_total",
                "gross_order_value",
                "payments_count",
                "payment_total",
                "payment_diff",
                "max_installments",
                "primary_payment_type",
                "review_count",
                "avg_review_score",
                "latest_review_score",
                "customer_order_seq",
                "is_repeat_customer_order",
            ]
        )

    # 1. Aggregate items to order_id grain
    items_agg = (
        order_items.groupby("order_id", as_index=False)
        .agg(
            items_count=("order_item_id", "count"),
            unique_products_count=("product_id", "nunique"),
            unique_sellers_count=("seller_id", "nunique"),
            items_total=("price", "sum"),
            freight_total=("freight_value", "sum"),
        )
        if not order_items.empty
        else pd.DataFrame(
            columns=[
                "order_id",
                "items_count",
                "unique_products_count",
                "unique_sellers_count",
                "items_total",
                "freight_total",
            ]
        )
    )

    # 2. Aggregate payments to order_id grain
    if not order_payments.empty:
        payments_agg = order_payments.groupby("order_id", as_index=False).agg(
            payments_count=("payment_sequential", "count"),
            payment_total=("payment_value", "sum"),
            max_installments=("payment_installments", "max"),
        )
        primary_payment = (
            order_payments.sort_values(["order_id", "payment_value", "payment_sequential"], ascending=[True, False, True])
            .drop_duplicates(subset=["order_id"], keep="first")[["order_id", "payment_type"]]
            .rename(columns={"payment_type": "primary_payment_type"})
        )
        payments_agg = payments_agg.merge(primary_payment, on="order_id", how="left")
    else:
        payments_agg = pd.DataFrame(
            columns=[
                "order_id",
                "payments_count",
                "payment_total",
                "max_installments",
                "primary_payment_type",
            ]
        )

    # 3. Aggregate reviews to order_id grain
    if not order_reviews.empty:
        reviews_agg = order_reviews.groupby("order_id", as_index=False).agg(
            review_count=("review_id", "count"),
            avg_review_score=("review_score", "mean"),
        )
        latest_review = (
            order_reviews.sort_values(
                ["order_id", "review_answer_timestamp", "review_creation_date"],
                ascending=[True, True, True],
                na_position="first",
            )
            .drop_duplicates(subset=["order_id"], keep="last")[["order_id", "review_score"]]
            .rename(columns={"review_score": "latest_review_score"})
        )
        reviews_agg = reviews_agg.merge(latest_review, on="order_id", how="left")
    else:
        reviews_agg = pd.DataFrame(
            columns=["order_id", "review_count", "avg_review_score", "latest_review_score"]
        )

    # 4. Assemble strictly at order_id grain
    fact = orders.merge(
        customers[["customer_id", "customer_unique_id", "customer_city", "customer_state", "customer_zip_code_prefix"]],
        on="customer_id",
        how="left",
    )
    fact = fact.merge(items_agg, on="order_id", how="left")
    fact = fact.merge(payments_agg, on="order_id", how="left")
    fact = fact.merge(reviews_agg, on="order_id", how="left")

    fact["purchase_date_key"] = fact["order_purchase_timestamp"].dt.strftime("%Y%m%d").astype("int64")
    fact["purchase_year_month"] = fact["order_purchase_timestamp"].dt.strftime("%Y-%m")

    for col in ("items_count", "unique_products_count", "unique_sellers_count", "payments_count", "review_count"):
        fact[col] = fact[col].fillna(0).astype("int64")

    for col in ("items_total", "freight_total", "payment_total"):
        fact[col] = fact[col].fillna(0.0).round(2)

    fact["gross_order_value"] = (fact["items_total"] + fact["freight_total"]).round(2)
    fact["payment_diff"] = (fact["payment_total"] - fact["gross_order_value"]).round(2)
    fact["avg_review_score"] = fact["avg_review_score"].round(2)
    fact["max_installments"] = fact["max_installments"].astype("Int64")
    fact["latest_review_score"] = fact["latest_review_score"].astype("Int64")
    fact["primary_payment_type"] = fact["primary_payment_type"].fillna("none")

    fact["is_canceled"] = fact["order_status"].isin(["canceled", "unavailable"])
    fact["is_delivered"] = fact["order_status"] == "delivered"

    # Repeat customer sequencing strictly by customer_unique_id
    fact = fact.sort_values(["customer_unique_id", "order_purchase_timestamp", "order_id"]).reset_index(drop=True)
    fact["customer_order_seq"] = fact.groupby("customer_unique_id").cumcount() + 1
    fact["is_repeat_customer_order"] = fact["customer_order_seq"] > 1
    first_purchase_month = fact.groupby("customer_unique_id")["purchase_year_month"].transform("min")
    fact["cohort_year_month"] = first_purchase_month

    return fact.sort_values("order_purchase_timestamp").reset_index(drop=True)


def _compute_unmatched_fks(tables: dict[str, pd.DataFrame]) -> dict[str, int]:
    """Count unmatched foreign keys across cleaned tables (before filtering)."""
    orders = tables["orders"]
    customers = tables["customers"]
    order_items = tables["order_items"]
    order_payments = tables["order_payments"]
    order_reviews = tables["order_reviews"]
    products = tables["products"]
    sellers = tables["sellers"]
    geo = tables["geolocation"]

    customer_ids = set(customers["customer_id"])
    order_ids = set(orders["order_id"])
    product_ids = set(products["product_id"])
    seller_ids = set(sellers["seller_id"])
    zip_prefixes = set(geo["geolocation_zip_code_prefix"])

    return {
        "orders.customer_id -> customers.customer_id": int((~orders["customer_id"].isin(customer_ids)).sum()),
        "order_items.order_id -> orders.order_id": int((~order_items["order_id"].isin(order_ids)).sum()),
        "order_items.product_id -> products.product_id": int((~order_items["product_id"].isin(product_ids)).sum()),
        "order_items.seller_id -> sellers.seller_id": int((~order_items["seller_id"].isin(seller_ids)).sum()),
        "order_payments.order_id -> orders.order_id": int((~order_payments["order_id"].isin(order_ids)).sum()),
        "order_reviews.order_id -> orders.order_id": int((~order_reviews["order_id"].isin(order_ids)).sum()),
        "customers.zip_prefix -> geolocation.zip_prefix (soft)": int(
            (
                customers["customer_zip_code_prefix"].notna()
                & ~customers["customer_zip_code_prefix"].isin(zip_prefixes)
            ).sum()
        ),
        "sellers.zip_prefix -> geolocation.zip_prefix (soft)": int(
            (
                sellers["seller_zip_code_prefix"].notna()
                & ~sellers["seller_zip_code_prefix"].isin(zip_prefixes)
            ).sum()
        ),
    }


def _enforce_hard_foreign_keys(
    tables: dict[str, pd.DataFrame],
    summaries: dict[str, TableCleaningSummary],
) -> None:
    """Exclude orphan child rows that violate hard FK constraints before DB load."""
    customer_ids = set(tables["customers"]["customer_id"])
    orphan_orders = int((~tables["orders"]["customer_id"].isin(customer_ids)).sum())
    if orphan_orders:
        tables["orders"] = tables["orders"][tables["orders"]["customer_id"].isin(customer_ids)].reset_index(drop=True)
        summaries["orders"].processed_rows = len(tables["orders"])
        _record_exclusion(summaries["orders"], "orphan_customer_id_fk", orphan_orders)

    order_ids = set(tables["orders"]["order_id"])
    product_ids = set(tables["products"]["product_id"])
    seller_ids = set(tables["sellers"]["seller_id"])

    items = tables["order_items"]
    valid_items_mask = (
        items["order_id"].isin(order_ids)
        & items["product_id"].isin(product_ids)
        & items["seller_id"].isin(seller_ids)
    )
    orphan_items = int((~valid_items_mask).sum())
    if orphan_items:
        tables["order_items"] = items[valid_items_mask].reset_index(drop=True)
        summaries["order_items"].processed_rows = len(tables["order_items"])
        _record_exclusion(summaries["order_items"], "orphan_order_product_or_seller_fk", orphan_items)

    payments = tables["order_payments"]
    orphan_payments = int((~payments["order_id"].isin(order_ids)).sum())
    if orphan_payments:
        tables["order_payments"] = payments[payments["order_id"].isin(order_ids)].reset_index(drop=True)
        summaries["order_payments"].processed_rows = len(tables["order_payments"])
        _record_exclusion(summaries["order_payments"], "orphan_order_id_fk", orphan_payments)

    reviews = tables["order_reviews"]
    orphan_reviews = int((~reviews["order_id"].isin(order_ids)).sum())
    if orphan_reviews:
        tables["order_reviews"] = reviews[reviews["order_id"].isin(order_ids)].reset_index(drop=True)
        summaries["order_reviews"].processed_rows = len(tables["order_reviews"])
        _record_exclusion(summaries["order_reviews"], "orphan_order_id_fk", orphan_reviews)


def clean_all_tables(raw_tables: dict[str, pd.DataFrame]) -> CleanedBundle:
    """Run full cleaning, FK enforcement, and star-schema construction."""
    cat_df, cat_summary = _clean_category_translation(raw_tables["category_translation"])
    cust_df, cust_summary = _clean_customers(raw_tables["customers"])
    sell_df, sell_summary = _clean_sellers(raw_tables["sellers"])
    geo_df, geo_summary = _clean_geolocation(raw_tables["geolocation"])
    prod_df, prod_summary = _clean_products(raw_tables["products"], cat_df)
    ord_df, ord_summary = _clean_orders(raw_tables["orders"])
    item_df, item_summary = _clean_order_items(raw_tables["order_items"])
    pay_df, pay_summary = _clean_order_payments(raw_tables["order_payments"])
    rev_df, rev_summary = _clean_order_reviews(raw_tables["order_reviews"])

    cleaned: dict[str, pd.DataFrame] = {
        "category_translation": cat_df,
        "customers": cust_df,
        "sellers": sell_df,
        "geolocation": geo_df,
        "products": prod_df,
        "orders": ord_df,
        "order_items": item_df,
        "order_payments": pay_df,
        "order_reviews": rev_df,
    }
    summaries: dict[str, TableCleaningSummary] = {
        "category_translation": cat_summary,
        "customers": cust_summary,
        "sellers": sell_summary,
        "geolocation": geo_summary,
        "products": prod_summary,
        "orders": ord_summary,
        "order_items": item_summary,
        "order_payments": pay_summary,
        "order_reviews": rev_summary,
    }

    # Measure unmatched foreign keys BEFORE hard FK filtering so audit report shows exact raw gaps.
    unmatched_fks = _compute_unmatched_fks(cleaned)
    _enforce_hard_foreign_keys(cleaned, summaries)

    # Build reporting dimension & order-grain fact table after FK enforcement.
    dim_date = _build_dim_date(cleaned["orders"])
    fact_orders = _build_fact_orders(
        cleaned["orders"],
        cleaned["customers"],
        cleaned["order_items"],
        cleaned["order_payments"],
        cleaned["order_reviews"],
    )

    cleaned["dim_date"] = dim_date
    cleaned["fact_orders"] = fact_orders

    notes = [
        "Original raw CSV files inside data/raw/ were never modified.",
        "Customer retention & repeat-order sequencing use customer_unique_id (not per-order customer_id).",
        "order_items, order_payments, and order_reviews were aggregated to order_id grain before joining into fact_orders to prevent financial double-counting.",
        "Soft ZIP-prefix mismatches against geolocation are reported for transparency and do NOT exclude valid customers or sellers.",
    ]
    return CleanedBundle(
        tables=cleaned,
        summaries=summaries,
        unmatched_foreign_keys=unmatched_fks,
        notes=notes,
    )
