let
    Raw = File.Contents(SourcePath),
    Rows = Csv.Document(Raw, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Rows, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Headers, {{"method", type text}, {"sku", type text}, {"n", type number}, {"units", type number}, {"absolute_error", type number}, {"squared_error", type number}, {"net_error", type number}, {"filled", type number}, {"lost", type number}, {"holding", type number}, {"lost_margin", type number}, {"ordering", type number}, {"mean_stock", type number}, {"mae", type number}, {"rmse", type number}, {"wape", type number}, {"bias", type number}, {"fill", type number}, {"cost", type number}}, "en-NZ")
in
    Typed