let
    FilePath = "C:\Users\Aryan\Downloads\ITOME PARTYWISE SALES 26-27.xlsx",
    Workbook = Excel.Workbook(File.Contents(FilePath), null, true),
    Worksheets = Table.SelectRows(Workbook, each [Kind] = "Sheet"),
    SheetData = Worksheets{0}[Data],
    FirstColumn = Table.ColumnNames(SheetData){0},
    Lines = List.Transform(
        Table.Column(SheetData, FirstColumn),
        each if _ = null then "" else Text.From(_)
    ),
    DataLines = List.Select(List.Skip(Lines, 2), each Text.Trim(_) <> ""),
    FieldNames = {
        "Item Name",
        "Party Name",
        "Transaction Date",
        "Invoice No.",
        "Batch No.",
        "Exp. Date",
        "Type",
        "Quantity",
        "Free",
        "M.R.P.",
        "Sale Price",
        "Tax %age",
        "Sale Amount",
        "Tax Amount"
    },
    Starts = {0, 31, 61, 73, 85, 98, 105, 121, 135, 144, 155, 162, 171, 181},
    Widths = {31, 30, 12, 12, 13, 7, 16, 14, 9, 11, 7, 9, 10, 7},
    SplitLine = (line as text) as list =>
        List.Transform(
            List.Positions(FieldNames),
            (position) => Text.Trim(Text.Middle(line, Starts{position}, Widths{position}))
        ),
    RawRows = Table.FromRows(List.Transform(DataLines, each SplitLine(_)), FieldNames),
    ParseNumber = (value as nullable text) as nullable number =>
        let
            TextValue = if value = null then "" else Text.Trim(value),
            IsPlaceholder = List.Contains({"", "-", "–", "—"}, TextValue),
            IsParenthesized = Text.StartsWith(TextValue, "(") and Text.EndsWith(TextValue, ")"),
            IsTrailingNegative = Text.EndsWith(TextValue, "-"),
            UnsignedText =
                if IsParenthesized then Text.Middle(TextValue, 1, Text.Length(TextValue) - 2)
                else if IsTrailingNegative then Text.Start(TextValue, Text.Length(TextValue) - 1)
                else TextValue,
            Cleaned = Text.Remove(UnsignedText, {",", "₹", " "}),
            Parsed = if IsPlaceholder then null else try Number.FromText(Cleaned, "en-US") otherwise null,
            Result =
                if Parsed = null then null
                else if IsParenthesized or IsTrailingNegative then -Number.Abs(Parsed)
                else Parsed
        in
            Result,
    TypedRows = Table.TransformColumns(
        RawRows,
        {
            {
                "Transaction Date",
                each if _ = null or Text.Trim(_) = "" then null else try Date.FromText(_, [Culture = "en-GB"]) otherwise null,
                type date
            },
            {"Exp. Date", each if _ = null or Text.Trim(_) = "" then null else try Date.FromText(_, [Culture = "en-GB"]) otherwise null, type date},
            {"Quantity", each ParseNumber(_), type number},
            {"Free", each ParseNumber(_), type number},
            {"M.R.P.", each ParseNumber(_), type number},
            {"Sale Price", each ParseNumber(_), type number},
            {"Tax %age", each ParseNumber(_), type number},
            {"Sale Amount", each ParseNumber(_), type number},
            {"Tax Amount", each ParseNumber(_), type number}
        }
    ),
    CategorizedRows = Table.AddColumn(
        TypedRows,
        "Import Category",
        each
            if Text.Equals(Text.Trim(Record.Field(_, "Type")), "Sales", Comparer.OrdinalIgnoreCase) then "sales"
            else if Text.Equals(Text.Trim(Record.Field(_, "Type")), "Sale Return", Comparer.OrdinalIgnoreCase) then "sales_returns"
            else if Text.Equals(Text.Trim(Record.Field(_, "Type")), "Wastage", Comparer.OrdinalIgnoreCase) then "wastage_review"
            else "needs_review",
        type text
    ),
    WithNetSalesImpact = Table.AddColumn(
        CategorizedRows,
        "Net Sales Impact",
        each
            if Record.Field(_, "Import Category") = "sales" and Record.Field(_, "Sale Amount") <> null
            then Number.Abs(Record.Field(_, "Sale Amount"))
            else if Record.Field(_, "Import Category") = "sales_returns" and Record.Field(_, "Sale Amount") <> null
            then -Number.Abs(Record.Field(_, "Sale Amount"))
            else null,
        type number
    )
in
    WithNetSalesImpact
