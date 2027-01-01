"""Schema contract for the 9 raw Olist Brazilian E-Commerce CSV files.

Single source of truth used by ingestion, cleaning, validation, and documentation.
"""

from __future__ import annotations

from dataclasses import dataclass

KAGGLE_DATASET_SLUG = "olistbr/brazilian-ecommerce"
KAGGLE_DATASET_URL = "https://www.kaggle.com/olistbr/brazilian-ecommerce"

ALLOWED_ORDER_STATUSES: frozenset[str] = frozenset(
    {
        "created",
        "approved",
        "invoiced",
        "processing",
        "shipped",
        "delivered",
        "unavailable",
        "canceled",
    }
)

# Statuses where a NULL order_delivered_customer_date is expected and valid.
STATUSES_ALLOWING_NULL_DELIVERY: frozenset[str] = frozenset(
    {
        "created",
        "approved",
        "invoiced",
        "processing",
        "shipped",
        "unavailable",
        "canceled",
    }
)

ALLOWED_PAYMENT_TYPES: frozenset[str] = frozenset(
    {"credit_card", "boleto", "voucher", "debit_card", "not_defined"}
)

# Approximate geographic bounding box for Brazil (for flagging outlier coordinates).
BRAZIL_LAT_RANGE = (-34.5, 5.5)
BRAZIL_LNG_RANGE = (-74.5, -34.0)


@dataclass(frozen=True)
class RawTableSpec:
    """Contract describing one raw Olist CSV file."""

    name: str
    filename: str
    required_columns: tuple[str, ...]
    id_columns: tuple[str, ...]
    timestamp_columns: tuple[str, ...]
    numeric_columns: tuple[str, ...]
    primary_key: tuple[str, ...]


RAW_TABLE_SPECS: dict[str, RawTableSpec] = {
    "customers": RawTableSpec(
        name="customers",
        filename="olist_customers_dataset.csv",
        required_columns=(
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ),
        id_columns=("customer_id", "customer_unique_id", "customer_zip_code_prefix"),
        timestamp_columns=(),
        numeric_columns=(),
        primary_key=("customer_id",),
    ),
    "orders": RawTableSpec(
        name="orders",
        filename="olist_orders_dataset.csv",
        required_columns=(
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
        id_columns=("order_id", "customer_id"),
        timestamp_columns=(
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
        numeric_columns=(),
        primary_key=("order_id",),
    ),
    "order_items": RawTableSpec(
        name="order_items",
        filename="olist_order_items_dataset.csv",
        required_columns=(
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ),
        id_columns=("order_id", "product_id", "seller_id"),
        timestamp_columns=("shipping_limit_date",),
        numeric_columns=("order_item_id", "price", "freight_value"),
        primary_key=("order_id", "order_item_id"),
    ),
    "order_payments": RawTableSpec(
        name="order_payments",
        filename="olist_order_payments_dataset.csv",
        required_columns=(
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ),
        id_columns=("order_id",),
        timestamp_columns=(),
        numeric_columns=("payment_sequential", "payment_installments", "payment_value"),
        primary_key=("order_id", "payment_sequential"),
    ),
    "order_reviews": RawTableSpec(
        name="order_reviews",
        filename="olist_order_reviews_dataset.csv",
        required_columns=(
            "review_id",
            "order_id",
            "review_score",
            "review_comment_title",
            "review_comment_message",
            "review_creation_date",
            "review_answer_timestamp",
        ),
        id_columns=("review_id", "order_id"),
        timestamp_columns=("review_creation_date", "review_answer_timestamp"),
        numeric_columns=("review_score",),
        primary_key=("review_id", "order_id"),
    ),
    "products": RawTableSpec(
        name="products",
        filename="olist_products_dataset.csv",
        required_columns=(
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        id_columns=("product_id",),
        timestamp_columns=(),
        numeric_columns=(
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        primary_key=("product_id",),
    ),
    "sellers": RawTableSpec(
        name="sellers",
        filename="olist_sellers_dataset.csv",
        required_columns=(
            "seller_id",
            "seller_zip_code_prefix",
            "seller_city",
            "seller_state",
        ),
        id_columns=("seller_id", "seller_zip_code_prefix"),
        timestamp_columns=(),
        numeric_columns=(),
        primary_key=("seller_id",),
    ),
    "geolocation": RawTableSpec(
        name="geolocation",
        filename="olist_geolocation_dataset.csv",
        required_columns=(
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ),
        id_columns=("geolocation_zip_code_prefix",),
        timestamp_columns=(),
        numeric_columns=("geolocation_lat", "geolocation_lng"),
        primary_key=("geolocation_zip_code_prefix",),
    ),
    "category_translation": RawTableSpec(
        name="category_translation",
        filename="product_category_name_translation.csv",
        required_columns=(
            "product_category_name",
            "product_category_name_english",
        ),
        id_columns=(),
        timestamp_columns=(),
        numeric_columns=(),
        primary_key=("product_category_name",),
    ),
}

# Note: Olist raw CSV intentionally spells `lenght` instead of `length`.
# We normalize those names in the cleaned products table while validating raw headers as-is.
PRODUCT_COLUMN_RENAMES: dict[str, str] = {
    "product_name_lenght": "product_name_length",
    "product_description_lenght": "product_description_length",
}
