// Query Name: DimGeography
// Grain: 1 row per 5-digit zero-padded geolocation_zip_code_prefix (median lat/lng)
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="dim_geolocation"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\geolocation.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"geolocation_zip_code_prefix", type text},
            {"geolocation_lat", type number},
            {"geolocation_lng", type number},
            {"geolocation_city", type text},
            {"geolocation_state", type text},
            {"coordinate_sample_count", Int64.Type}
        },
        "en-US"
    ),
    PaddedZip = Table.TransformColumns(
        Typed,
        {{"geolocation_zip_code_prefix", each if _ = null then null else Text.PadStart(Text.Trim(_), 5, "0"), type text}}
    ),
    Deduped = Table.Distinct(PaddedZip, {"geolocation_zip_code_prefix"})
in
    Deduped
