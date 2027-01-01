// Query Name: DimProduct
// Grain: 1 row per product_id
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="dim_products"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\products.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"product_id", type text},
            {"product_category_name", type text},
            {"category_name_en", type text},
            {"category_is_translated", type logical},
            {"product_name_length", Int64.Type},
            {"product_description_length", Int64.Type},
            {"product_photos_qty", Int64.Type},
            {"product_weight_g", type number},
            {"product_length_cm", type number},
            {"product_height_cm", type number},
            {"product_width_cm", type number}
        },
        "en-US"
    ),
    DisplayCat = Table.AddColumn(
        Typed,
        "category_display",
        each Text.Proper(Text.Replace([category_name_en], "_", " ")),
        type text
    ),
    Deduped = Table.Distinct(DisplayCat, {"product_id"})
in
    Deduped
