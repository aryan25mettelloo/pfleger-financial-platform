import hashlib
import io
import re
import unicodedata
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import pandas as pd
from openpyxl import load_workbook


ALIASES: dict[str, tuple[str, ...]] = {
    "transaction_date": ("invoice date", "transaction date", "bill date", "voucher date", "date"),
    "document_number": ("invoice number", "invoice no", "bill no", "document number", "voucher no"),
    "party_name": ("party name", "party", "customer name", "customer", "supplier", "vendor", "ledger name"),
    "product_name": ("product name", "product", "item name", "item", "stock item"),
    "hq_name": ("headquarters", "headquarter", "hq", "sales territory", "area"),
    "quantity": ("quantity", "qty", "bill quantity", "units"),
    "taxable_amount": ("taxable amount", "taxable value", "assessable value"),
    "tax_amount": ("tax amount", "gst amount", "total gst", "tax"),
    "source_amount": ("sale amount", "net amount", "invoice amount", "invoice value", "total amount", "bill amount", "grand total", "amount", "value"),
    "transaction_type": ("transaction type", "voucher type", "type"),
}
REQUIRED_FIELDS = {"transaction_date", "source_amount"}
MAX_ROWS = 100_000
MARG_PARTYWISE_COLUMNS = (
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
    "Tax Amount",
)
MARG_PARTYWISE_SPECS = (
    (0, 31),
    (31, 61),
    (61, 73),
    (73, 85),
    (85, 98),
    (98, 105),
    (105, 121),
    (121, 135),
    (135, 144),
    (144, 155),
    (155, 162),
    (162, 171),
    (171, 181),
    (181, 188),
)


class ImportValidationError(Exception):
    def __init__(self, errors: list[dict[str, Any]], mapping: dict[str, str]):
        self.errors = errors
        self.mapping = mapping
        super().__init__("Import contains invalid rows")


def normalize_header(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value)).strip().casefold()
    return re.sub(r"[^\w]+", " ", text, flags=re.UNICODE).strip()


def _read_marg_partywise_xlsx(content: bytes) -> pd.DataFrame | None:
    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        worksheet = workbook.active
        if worksheet.max_column != 1:
            return None
        source_rows = worksheet.iter_rows(values_only=True)
        first_header = next(source_rows, None)
        second_header = next(source_rows, None)
        if first_header is None or second_header is None:
            return None
        header_top = normalize_header(first_header[0] or "")
        header_bottom = normalize_header(second_header[0] or "")
        if not (
            "item name" in header_top
            and "party name" in header_top
            and "transaction" in header_top
            and "date" in header_bottom
            and "sale" in header_top
            and "amount" in header_bottom
        ):
            return None

        values: list[list[str]] = []
        source_row_numbers: list[int] = []
        for row_number, row in enumerate(source_rows, start=3):
            line = str(row[0] or "")
            if not line.strip():
                continue
            values.append(
                [line[start:end].strip() for start, end in MARG_PARTYWISE_SPECS]
            )
            source_row_numbers.append(row_number)
            if len(values) > MAX_ROWS:
                raise ValueError(f"Reports are limited to {MAX_ROWS:,} rows per upload")
        frame = pd.DataFrame(values, columns=MARG_PARTYWISE_COLUMNS, dtype=str)
        frame.attrs["source_row_numbers"] = source_row_numbers
        return frame
    finally:
        workbook.close()


def read_source_file(filename: str, content: bytes) -> pd.DataFrame:
    suffix = Path(filename).suffix.casefold()
    try:
        if suffix == ".csv":
            frame = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False)
        elif suffix in {".xlsx", ".xlsm"}:
            frame = _read_marg_partywise_xlsx(content)
            if frame is None:
                frame = pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False)
        else:
            raise ValueError("Upload a .csv or .xlsx file")
    except (pd.errors.ParserError, UnicodeDecodeError, ValueError, OSError, BadZipFile) as exc:
        raise ValueError(f"Unable to read the uploaded report: {exc}") from exc
    if frame.empty:
        raise ValueError("The uploaded report has no transaction rows")
    if len(frame.index) > MAX_ROWS:
        raise ValueError(f"Reports are limited to {MAX_ROWS:,} rows per upload")
    if frame.columns.duplicated().any():
        raise ValueError("The report contains duplicate column names")
    normalized_columns = [normalize_header(column) for column in frame.columns]
    if len(set(normalized_columns)) != len(normalized_columns):
        raise ValueError("The report contains ambiguous column names after normalization")
    return frame


def detect_mapping(columns: list[Any], dataset_type: str | None = None) -> dict[str, str]:
    normalized = {normalize_header(column): str(column) for column in columns}
    mapping: dict[str, str] = {}
    for field, aliases in ALIASES.items():
        candidates = aliases
        if field == "party_name" and dataset_type in {"purchases", "purchase_returns"}:
            candidates = ("supplier", "vendor", "party name", "party", "customer name", "customer", "ledger name")
        match = next((normalized[alias] for alias in candidates if alias in normalized), None)
        if match is not None:
            mapping[field] = match
    return mapping


def parse_decimal(value: Any) -> Decimal | None:
    text = str(value).strip().replace(",", "").replace("₹", "").replace("INR", "").strip()
    if not text or text in {"-", "–", "—"}:
        return None
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    elif text.endswith("-"):
        negative = True
        text = text[:-1].strip()
    try:
        parsed = Decimal(text)
    except InvalidOperation:
        return None
    if not parsed.is_finite():
        return None
    return -parsed if negative else parsed


def parse_date(value: Any) -> date | None:
    text = str(value).strip()
    if not text:
        return None
    parsed = pd.to_datetime(text, errors="coerce", dayfirst=True)
    if pd.isna(parsed):
        return None
    return parsed.date()


def _optional_text(row: pd.Series, mapping: dict[str, str], field: str) -> str | None:
    if field not in mapping:
        return None
    value = str(row[mapping[field]]).strip()
    return value or None


def normalized_rows(
    frame: pd.DataFrame, mapping: dict[str, str], dataset_type: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    missing = REQUIRED_FIELDS - mapping.keys()
    if missing:
        raise ImportValidationError(
            [{"row": None, "field": field, "message": "Required column was not detected"} for field in sorted(missing)],
            mapping,
        )

    valid_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    excluded_types: Counter[str] = Counter()
    source_row_numbers = frame.attrs.get("source_row_numbers")
    for row_index, (index, row) in enumerate(frame.iterrows()):
        row_number = source_row_numbers[row_index] if source_row_numbers else int(index) + 2
        source_type = _optional_text(row, mapping, "transaction_type")
        row_dataset_type = dataset_type
        if source_type and dataset_type in {"sales", "sales_returns"}:
            source_type_normalized = normalize_header(source_type)
            if source_type_normalized in {"sales", "sale"}:
                row_dataset_type = "sales"
            elif source_type_normalized in {"sale return", "sales return", "sales returns"}:
                row_dataset_type = "sales_returns"
            elif source_type_normalized == "wastage":
                excluded_types["Wastage"] += 1
                continue
            else:
                errors.append(
                    {
                        "row": row_number,
                        "field": "transaction_type",
                        "message": f"Unsupported sales report transaction type: {source_type}",
                    }
                )
                continue

        transaction_date = parse_date(row[mapping["transaction_date"]])
        amount = parse_decimal(row[mapping["source_amount"]])
        row_errors = []
        if transaction_date is None:
            row_errors.append({"row": row_number, "field": "transaction_date", "message": "Invalid or missing date"})
        if amount is None:
            row_errors.append({"row": row_number, "field": "source_amount", "message": "Invalid or missing amount"})
        if row_errors:
            errors.extend(row_errors)
            continue

        quantity = parse_decimal(row[mapping["quantity"]]) if "quantity" in mapping else None
        taxable = parse_decimal(row[mapping["taxable_amount"]]) if "taxable_amount" in mapping else None
        tax = parse_decimal(row[mapping["tax_amount"]]) if "tax_amount" in mapping else None
        for field, parsed in (("quantity", quantity), ("taxable_amount", taxable), ("tax_amount", tax)):
            raw_value = str(row[mapping[field]]).strip() if field in mapping else ""
            if field in mapping and raw_value and raw_value not in {"-", "–", "—"} and parsed is None:
                errors.append({"row": row_number, "field": field, "message": "Invalid numeric value"})

        valid_rows.append(
            {
                "transaction_date": transaction_date,
                "document_number": _optional_text(row, mapping, "document_number"),
                "party_name": _optional_text(row, mapping, "party_name"),
                "product_name": _optional_text(row, mapping, "product_name"),
                "hq_name": _optional_text(row, mapping, "hq_name"),
                "quantity": quantity,
                "taxable_amount": taxable,
                "tax_amount": tax,
                "source_amount": amount,
                "dataset_type": row_dataset_type,
                "currency": "INR",
            }
        )
    if errors:
        raise ImportValidationError(errors[:500], mapping)
    warnings = [
        {
            "severity": "warning",
            "code": "unsupported_type_excluded",
            "source_type": source_type,
            "row_count": count,
            "message": (
                "Wastage rows are excluded from sales totals; inventory write-off "
                "tracking is not implemented yet."
            ),
        }
        for source_type, count in sorted(excluded_types.items())
    ]
    return valid_rows, warnings


def row_fingerprint(row: dict[str, Any], occurrence: int = 1) -> str:
    if occurrence < 1:
        raise ValueError("occurrence must be a positive integer")

    def canonical(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, Decimal):
            return format(value.normalize(), "f")
        return str(value)

    stable = "|".join(
        [
            row["dataset_type"],
            row["transaction_date"].isoformat(),
            canonical(row.get("document_number")).casefold(),
            canonical(row.get("party_name")).casefold(),
            canonical(row.get("product_name")).casefold(),
            canonical(row.get("hq_name")).casefold(),
            canonical(row.get("quantity")),
            canonical(row.get("taxable_amount")),
            canonical(row.get("tax_amount")),
            canonical(row.get("source_amount")),
        ]
    ).casefold()
    if occurrence > 1:
        stable = f"{stable}|occurrence:{occurrence}"
    return hashlib.sha256(stable.encode("utf-8")).hexdigest()
