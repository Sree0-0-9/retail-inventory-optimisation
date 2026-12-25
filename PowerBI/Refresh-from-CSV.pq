let
    Raw = File.Contents(SourcePath),
    Rows = Csv.Document(Raw, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Rows, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"sku", type text}, {"demand", type number}, {"filled", type number}, {"missed_units", type number}, {"mean_stock", type number}, {"holding", type number}, {"lost_margin", type number}, {"ordering", type number}, {"fill", type number}, {"cost", type number}, {"buffer", type text}}, "en-NZ")
in
    Typed