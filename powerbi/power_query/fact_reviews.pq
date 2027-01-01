// Query Name: FactReviews
// Grain: 1 row per (review_id, order_id)
// Note: Comment text columns are intentionally optional to reduce PBIX RAM footprint.
let
    Source =
        if pSourceMode = "PostgreSQL" then
            let
                Db = PostgreSQL.Database(pDbHost & ":" & Text.From(pDbPort), pDbName),
                Tbl = Db{[Schema="analytics", Item="order_reviews"]}[Data]
            in
                Tbl
        else
            let
                Raw = Csv.Document(File.Contents(pCsvFolder & "\order_reviews.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
                Promoted = Table.PromoteHeaders(Raw, [PromoteAllScalars=true])
            in
                Promoted,
    Selected = Table.SelectColumns(
        Source,
        {
            "review_id",
            "order_id",
            "review_score",
            "review_creation_date",
            "review_answer_timestamp",
            "has_comment"
        }
    ),
    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"review_id", type text},
            {"order_id", type text},
            {"review_score", Int64.Type},
            {"review_creation_date", type datetime},
            {"review_answer_timestamp", type datetime},
            {"has_comment", type logical}
        },
        "en-US"
    ),
    Deduped = Table.Distinct(Typed, {"review_id", "order_id"})
in
    Deduped
