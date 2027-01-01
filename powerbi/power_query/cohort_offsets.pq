// Query Name: CohortOffsets
// Disconnected helper table (0..11 months since acquisition) for [Cohort Retention %] matrix
let
    Source = List.Numbers(0, 12, 1),
    ToTable = Table.FromList(Source, Splitter.SplitByNothing(), {"month_offset"}, null, ExtraValues.Error),
    Typed = Table.TransformColumnTypes(ToTable, {{"month_offset", Int64.Type}})
in
    Typed
