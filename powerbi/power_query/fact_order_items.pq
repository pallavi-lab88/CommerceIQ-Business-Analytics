// Query Name: FactOrderItems
// Grain: 1 row per (order_id, order_item_id)
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="order_items"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\order_items.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"order_id", type text},
            {"order_item_id", Int64.Type},
            {"product_id", type text},
            {"seller_id", type text},
            {"shipping_limit_date", type datetime},
            {"price", Currency.Type},
            {"freight_value", Currency.Type},
            {"item_gross_value", Currency.Type}
        },
        "en-US"
    ),
    Deduped = Table.Distinct(Typed, {"order_id", "order_item_id"})
in
    Deduped
