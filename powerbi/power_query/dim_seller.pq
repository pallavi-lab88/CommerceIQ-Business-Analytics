// Query Name: DimSeller
// Grain: 1 row per seller_id
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="dim_sellers"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\sellers.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"seller_id", type text},
            {"seller_zip_code_prefix", type text},
            {"seller_city", type text},
            {"seller_state", type text}
        },
        "en-US"
    ),
    PaddedZip = Table.TransformColumns(
        Typed,
        {{"seller_zip_code_prefix", each if _ = null then null else Text.PadStart(Text.Trim(_), 5, "0"), type text}}
    ),
    Deduped = Table.Distinct(PaddedZip, {"seller_id"})
in
    Deduped
