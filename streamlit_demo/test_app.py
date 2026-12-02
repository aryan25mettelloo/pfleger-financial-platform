from datetime import date
from decimal import Decimal
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from dashboard_data import filter_sales_data, load_sales_data, summarize_sales

APP_FILE = Path(__file__).with_name("streamlit_app.py")


class DashboardDataTests(unittest.TestCase):
    def test_synthetic_sample_totals_are_exact(self) -> None:
        summary = summarize_sales(load_sales_data())

        self.assertEqual(summary["total_amount"], Decimal("2065.0"))
        self.assertEqual(summary["invoice_count"], 2)
        self.assertEqual(summary["customer_count"], 2)
        self.assertEqual(summary["product_count"], 2)

    def test_date_filter_includes_start_and_end_dates(self) -> None:
        sales = load_sales_data()

        filtered = filter_sales_data(sales, date(2026, 1, 5), date(2026, 1, 5))

        self.assertEqual(len(filtered), 1)
        self.assertEqual(summarize_sales(filtered)["total_amount"], Decimal("1180.0"))

    def test_reversed_date_filter_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Start date"):
            filter_sales_data(load_sales_data(), date(2026, 1, 19), date(2026, 1, 5))


class DashboardAppTests(unittest.TestCase):
    def test_app_renders_synthetic_notice_and_dashboard(self) -> None:
        app = AppTest.from_file(str(APP_FILE)).run()

        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.title[0].value, "Pfleger Financial Dashboard")
        self.assertEqual(len(app.metric), 4)
        self.assertIn("₹2,065.00", [metric.value for metric in app.metric])
        self.assertTrue(
            any("synthetic" in warning.value.lower() for warning in app.warning)
        )

    def test_date_filter_updates_metrics(self) -> None:
        app = AppTest.from_file(str(APP_FILE)).run()
        app.date_input[0].set_value((date(2026, 1, 5), date(2026, 1, 5))).run()

        self.assertEqual(len(app.exception), 0)
        self.assertIn("₹1,180.00", [metric.value for metric in app.metric])
        self.assertIn("1", [metric.value for metric in app.metric])


if __name__ == "__main__":
    unittest.main()
