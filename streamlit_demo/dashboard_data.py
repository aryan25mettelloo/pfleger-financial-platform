from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import TypedDict

import pandas as pd

SAMPLE_FILE = Path(__file__).resolve().parents[1] / "samples" / "marg_sales_synthetic.csv"
REQUIRED_COLUMNS = (
    "Date",
    "Invoice No",
    "Customer Name",
    "Product Name",
    "Quantity",
    "Taxable Amount",
    "Tax Amount",
    "Amount",
    "HQ",
)
NUMERIC_COLUMNS = ("Quantity", "Taxable Amount", "Tax Amount", "Amount")


class SalesSummary(TypedDict):
    total_amount: Decimal
    invoice_count: int
    customer_count: int
    product_count: int


def load_sales_data() -> pd.DataFrame:
    """Load and validate the bundled synthetic sales sample."""
    frame = pd.read_csv(SAMPLE_FILE)
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame]
    if missing_columns:
        raise ValueError(f"Missing required sample columns: {', '.join(missing_columns)}")
    if frame.empty:
        raise ValueError("The synthetic sales sample contains no rows.")

    frame = frame.loc[:, REQUIRED_COLUMNS].copy()
    parsed_dates = pd.to_datetime(frame["Date"], errors="coerce")
    if parsed_dates.isna().any():
        raise ValueError("The synthetic sales sample contains an invalid Date value.")
    frame["Date"] = parsed_dates

    for column in NUMERIC_COLUMNS:
        values = pd.to_numeric(frame[column], errors="coerce")
        if values.isna().any():
            raise ValueError(f"The synthetic sales sample contains an invalid {column} value.")
        frame[column] = values

    for column in ("Invoice No", "Customer Name", "Product Name", "HQ"):
        values = frame[column].astype("string")
        if values.isna().any() or values.str.strip().eq("").any():
            raise ValueError(f"The synthetic sales sample contains an empty {column} value.")
        frame[column] = values

    if frame["Amount"].lt(0).any():
        raise ValueError("Negative amounts are not supported in this sales-only demo.")

    return frame


def filter_sales_data(frame: pd.DataFrame, start_date: date, end_date: date) -> pd.DataFrame:
    """Return records on or between the selected dates, inclusive."""
    if start_date > end_date:
        raise ValueError("Start date must be on or before end date.")
    row_dates = frame["Date"].dt.date
    return frame.loc[row_dates.between(start_date, end_date)].copy()


def summarize_sales(frame: pd.DataFrame) -> SalesSummary:
    """Summarize only source amounts and counts present in the sample."""
    total_amount = sum(
        (Decimal(str(amount)) for amount in frame["Amount"]),
        start=Decimal("0.00"),
    )
    return {
        "total_amount": total_amount,
        "invoice_count": int(frame["Invoice No"].nunique()),
        "customer_count": int(frame["Customer Name"].nunique()),
        "product_count": int(frame["Product Name"].nunique()),
    }


def format_inr(amount: Decimal) -> str:
    return f"₹{amount:,.2f}"
