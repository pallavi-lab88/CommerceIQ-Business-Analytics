// Query Name: FactOrders
// Grain: STRICT 1 row per order_id (items, payments, and reviews pre-aggregated!)
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="fact_orders"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\fact_orders.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"order_id", type text},
            {"customer_id", type text},
            {"customer_unique_id", type text},
            {"customer_zip_code_prefix", type text},
            {"customer_city", type text},
            {"customer_state", type text},
            {"purchase_date_key", Int64.Type},
            {"purchase_year_month", type text},
            {"cohort_year_month", type text},
            {"order_status", type text},
            {"order_purchase_timestamp", type datetime},
            {"order_approved_at", type datetime},
            {"order_delivered_carrier_date", type datetime},
            {"order_delivered_customer_date", type datetime},
            {"order_estimated_delivery_date", type datetime},
            {"has_timeline_anomaly", type logical},
            {"delivery_days", type number},
            {"estimated_delivery_days", type number},
            {"delivery_delay_days", type number},
            {"is_delivered_late", type logical},
            {"is_canceled", type logical},
            {"is_delivered", type logical},
            {"items_count", Int64.Type},
            {"unique_products_count", Int64.Type},
            {"unique_sellers_count", Int64.Type},
            {"items_total", Currency.Type},
            {"freight_total", Currency.Type},
            {"gross_order_value", Currency.Type},
            {"payments_count", Int64.Type},
            {"payment_total", Currency.Type},
            {"payment_diff", Currency.Type},
            {"max_installments", Int64.Type},
            {"primary_payment_type", type text},
            {"review_count", Int64.Type},
            {"avg_review_score", type number},
            {"latest_review_score", Int64.Type},
            {"customer_order_seq", Int64.Type},
            {"is_repeat_customer_order", type logical}
        },
        "en-US"
    ),
    PaddedZip = Table.TransformColumns(
        Typed,
        {{"customer_zip_code_prefix", each if _ = null then null else Text.PadStart(Text.Trim(_), 5, "0"), type text}}
    ),
    Deduped = Table.Distinct(PaddedZip, {"order_id"})
in
    Deduped
