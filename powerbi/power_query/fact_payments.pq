// Query Name: FactPayments
// Grain: 1 row per (order_id, payment_sequential)
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="order_payments"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\order_payments.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"order_id", type text},
            {"payment_sequential", Int64.Type},
            {"payment_type", type text},
            {"payment_installments", Int64.Type},
            {"payment_value", Currency.Type}
        },
        "en-US"
    ),
    CleanPaymentType = Table.TransformColumns(
        Typed,
        {{"payment_type", each Text.Proper(Text.Replace(Text.Trim(_ ?? "not_defined"), "_", " ")), type text}}
    ),
    Deduped = Table.Distinct(CleanPaymentType, {"order_id", "payment_sequential"})
in
    Deduped
