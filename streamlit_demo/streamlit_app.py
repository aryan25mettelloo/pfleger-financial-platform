from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard_data import filter_sales_data, format_inr, load_sales_data, summarize_sales

st.set_page_config(
    page_title="Pfleger Financial Dashboard — Demo",
    page_icon="📊",
    layout="wide",
)

st.title("Pfleger Financial Dashboard")
st.caption("Read-only demo · synthetic sample data")
st.warning(
    "DEMO ONLY — every displayed record is synthetic. This dashboard contains no "
    "Pfleger company figures, real customer records, bank data, or upload feature."
)

try:
    sales = load_sales_data()
except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
    st.error(f"Unable to load the bundled synthetic sample: {error}")
    st.stop()

minimum_date = sales["Date"].min().date()
maximum_date = sales["Date"].max().date()

with st.sidebar:
    st.header("Demo filters")
    selected_dates = st.date_input(
        "Transaction date range",
        value=(minimum_date, maximum_date),
        min_value=minimum_date,
        max_value=maximum_date,
    )
    st.caption("The filter applies to every KPI, chart, and table.")
    st.divider()
    st.caption("Source: `samples/marg_sales_synthetic.csv`")

if not isinstance(selected_dates, tuple) or len(selected_dates) != 2:
    st.info("Select both a start date and an end date to view the sample.")
    filtered_sales = sales.iloc[0:0].copy()
else:
    start_date, end_date = selected_dates
    if start_date > end_date:
        st.error("The start date must be on or before the end date.")
        filtered_sales = sales.iloc[0:0].copy()
    else:
        filtered_sales = filter_sales_data(sales, start_date, end_date)

summary = summarize_sales(filtered_sales)
st.subheader("Sales overview")
st.caption(
    "Sales amount is the sum of the sample file’s `Amount` column; no returns, "
    "costs, or profit figures are included."
)

kpi_columns = st.columns(4)
kpi_columns[0].metric(
    "Total sales amount",
    format_inr(summary["total_amount"]),
    border=True,
)
kpi_columns[1].metric("Invoices", f"{summary['invoice_count']:,}", border=True)
kpi_columns[2].metric("Customers", f"{summary['customer_count']:,}", border=True)
kpi_columns[3].metric("Products", f"{summary['product_count']:,}", border=True)

if filtered_sales.empty:
    st.info("No synthetic sample transactions fall within the selected date range.")
else:
    chart_columns = st.columns(2)

    with chart_columns[0]:
        st.subheader("Sales by transaction date")
        by_date = (
            filtered_sales.assign(
                **{"Transaction date": filtered_sales["Date"].dt.strftime("%Y-%m-%d")}
            )
            .groupby("Transaction date", as_index=False)["Amount"]
            .sum()
            .rename(columns={"Amount": "Amount (INR)"})
        )
        st.echarts_chart(
            {
                "dataset": {"source": by_date},
                "tooltip": {"trigger": "axis"},
                "xAxis": {"type": "time"},
                "yAxis": {"type": "value", "name": "INR"},
                "series": [
                    {
                        "type": "line",
                        "name": "Sales amount",
                        "encode": {"x": "Transaction date", "y": "Amount (INR)"},
                        "showSymbol": True,
                    }
                ],
            },
            height=300,
            alt="Synthetic sales amount by transaction date for the selected date range.",
        )

    with chart_columns[1]:
        st.subheader("Sales by product")
        by_product = (
            filtered_sales.groupby("Product Name", as_index=False)["Amount"]
            .sum()
            .rename(columns={"Amount": "Amount (INR)"})
        )
        st.echarts_chart(
            {
                "dataset": {"source": by_product},
                "tooltip": {"trigger": "axis"},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value", "name": "INR"},
                "series": [
                    {
                        "type": "bar",
                        "name": "Sales amount",
                        "encode": {"x": "Product Name", "y": "Amount (INR)"},
                    }
                ],
            },
            height=300,
            alt="Synthetic sales amount grouped by product for the selected date range.",
        )

    st.subheader("Sample transactions")
    display_sales = filtered_sales.copy()
    display_sales["Date"] = display_sales["Date"].dt.date
    st.dataframe(
        display_sales,
        hide_index=True,
        width="stretch",
        alt="Synthetic sales transactions for the selected date range.",
        column_config={
            "Date": st.column_config.DateColumn("Date", format="DD MMM YYYY"),
            "Taxable Amount": st.column_config.NumberColumn(
                "Taxable amount (INR)", format="₹%.2f"
            ),
            "Tax Amount": st.column_config.NumberColumn(
                "Tax amount (INR)", format="₹%.2f"
            ),
            "Amount": st.column_config.NumberColumn(
                "Invoice amount (INR)", format="₹%.2f"
            ),
        },
    )

st.divider()
st.caption(
    "This demo does not calculate profit, bank balances, outstanding, inventory "
    "valuation, GST liability, or cash forecasts. Those values are not present "
    "in the synthetic source data."
)
