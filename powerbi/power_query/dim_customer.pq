// Query Name: DimCustomer
// Grain: 1 row per customer_id (preserves person-level customer_unique_id for retention)
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="dim_customers"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\customers.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"customer_id", type text},
            {"customer_unique_id", type text},
            {"customer_zip_code_prefix", type text},
            {"customer_city", type text},
            {"customer_state", type text}
        },
        "en-US"
    ),
    PaddedZip = Table.TransformColumns(
        Typed,
        {{"customer_zip_code_prefix", each if _ = null then null else Text.PadStart(Text.Trim(_), 5, "0"), type text}}
    ),
    Deduped = Table.Distinct(PaddedZip, {"customer_id"})
in
    Deduped
