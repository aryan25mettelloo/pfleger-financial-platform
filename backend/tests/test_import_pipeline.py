from decimal import Decimal
from io import BytesIO

import pandas as pd
import pytest
from openpyxl import Workbook

from app.imports import (
    MARG_PARTYWISE_SPECS,
    ImportValidationError,
    detect_mapping,
    normalized_rows,
    read_source_file,
    row_fingerprint,
)
from app.models import FinancialTransaction, ImportBatch, User
from app.security import hash_password


def admin_token(client) -> str:
    from app.database import get_db

    db = next(app_db for app_db in get_db())
    try:
        db.add(User(username="admin", password_hash=hash_password("safe-password-123"), role="administrator"))
        db.commit()
    finally:
        db.close()
    response = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "safe-password-123"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_column_detection_and_source_amount_are_stable():
    frame = pd.DataFrame(
        [{"Invoice Date": "01/04/2026", "Invoice No": "A-1", "Customer Name": "Synthetic", "Net Amount": "1,250.00"}]
    )
    mapping = detect_mapping(list(frame.columns))
    rows, warnings = normalized_rows(frame, mapping, "sales")
    assert rows[0]["source_amount"] == 1250
    assert rows[0]["transaction_date"].isoformat() == "2026-04-01"
    assert row_fingerprint(rows[0]) == row_fingerprint(rows[0])
    assert warnings == []
    equivalent_amount = {**rows[0], "source_amount": Decimal("1250.0")}
    assert row_fingerprint(equivalent_amount) == row_fingerprint(rows[0])


def test_column_mapping_prefers_specific_amount_and_supplier_fields():
    mapping = detect_mapping(
        ["Date", "Amount", "Net Amount", "Customer", "Supplier"],
        dataset_type="purchases",
    )
    assert mapping["source_amount"] == "Net Amount"
    assert mapping["party_name"] == "Supplier"


def test_bad_row_rejects_whole_import():
    frame = pd.DataFrame(
        [
            {"Date": "2026-01-03", "Amount": "100"},
            {"Date": "not-a-date", "Amount": "not-money"},
        ]
    )
    with pytest.raises(ImportValidationError) as error:
        normalized_rows(frame, detect_mapping(list(frame.columns)), "sales")
    assert {item["field"] for item in error.value.errors} == {"transaction_date", "source_amount"}


def test_import_deduplicates_and_requires_admin_approval(client):
    token = admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    content = b"Date,Invoice No,Customer,Amount\n2026-01-05,INV-1,Synthetic customer,500.00\n"
    first = client.post(
        "/api/imports?dataset_type=sales",
        headers=headers,
        files={"file": ("sample.csv", BytesIO(content), "text/csv")},
    )
    assert first.status_code == 201
    assert first.json()["status"] == "pending_review"
    assert first.json()["inserted_count"] == 1

    summary = client.get("/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31", headers=headers)
    assert summary.status_code == 200
    assert Decimal(summary.json()["sales_total"]) == Decimal("0")

    second = client.post(
        "/api/imports?dataset_type=sales",
        headers=headers,
        files={"file": ("sample.csv", BytesIO(content), "text/csv")},
    )
    assert second.status_code == 201
    assert second.json()["inserted_count"] == 0
    assert second.json()["duplicate_count"] == 1

    approved = client.post(f"/api/imports/{first.json()['id']}/approve", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    summary = client.get("/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31", headers=headers)
    assert Decimal(summary.json()["sales_total"]) == Decimal("500")

    returns = b"Date,Invoice No,Customer,Amount\n2026-01-06,CRN-1,Synthetic customer,-50.00\n"
    return_import = client.post(
        "/api/imports?dataset_type=sales_returns",
        headers=headers,
        files={"file": ("returns.csv", BytesIO(returns), "text/csv")},
    )
    assert return_import.status_code == 201
    assert client.post(f"/api/imports/{return_import.json()['id']}/approve", headers=headers).status_code == 200
    summary = client.get("/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31", headers=headers)
    assert Decimal(summary.json()["sales_returns_total"]) == Decimal("50")
    assert Decimal(summary.json()["net_sales"]) == Decimal("450")


def test_identical_rows_in_one_file_are_preserved_but_reimport_is_deduplicated(client):
    token = admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    content = (
        b"Date,Invoice No,Customer,Amount\n"
        b"2026-01-05,INV-1,Synthetic customer,500.00\n"
        b"2026-01-05,INV-1,Synthetic customer,500.00\n"
    )

    first = client.post(
        "/api/imports?dataset_type=sales",
        headers=headers,
        files={"file": ("sample.csv", BytesIO(content), "text/csv")},
    )
    assert first.status_code == 201
    assert first.json()["inserted_count"] == 2
    assert first.json()["duplicate_count"] == 0

    assert client.post(f"/api/imports/{first.json()['id']}/approve", headers=headers).status_code == 200
    summary = client.get(
        "/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31",
        headers=headers,
    )
    assert Decimal(summary.json()["sales_total"]) == Decimal("1000")

    repeated = client.post(
        "/api/imports?dataset_type=sales",
        headers=headers,
        files={"file": ("sample.csv", BytesIO(content), "text/csv")},
    )
    assert repeated.status_code == 201
    assert repeated.json()["inserted_count"] == 0
    assert repeated.json()["duplicate_count"] == 2


def test_xlsx_import_is_processed_and_mapping_is_returned(client):
    token = admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    workbook = BytesIO()
    pd.DataFrame([{"Invoice Date": "2026-03-08", "Invoice No": "X-1", "Amount": "275.50"}]).to_excel(
        workbook, index=False
    )
    result = client.post(
        "/api/imports?dataset_type=purchases",
        headers=headers,
        files={
            "file": (
                "marg-purchases.xlsx",
                BytesIO(workbook.getvalue()),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert result.status_code == 201
    assert result.json()["status"] == "pending_review"
    assert result.json()["column_mapping"]["source_amount"] == "Amount"
    assert result.json()["inserted_count"] == 1


def test_marg_fixed_width_xlsx_routes_returns_and_excludes_wastage(client):
    workbook = Workbook()
    worksheet = workbook.active

    def fixed_width_line(values: list[str]) -> str:
        characters = [" "] * MARG_PARTYWISE_SPECS[-1][1]
        for (start, end), value in zip(MARG_PARTYWISE_SPECS, values, strict=True):
            text = str(value)
            assert len(text) <= end - start
            characters[start : start + len(text)] = text
        return "".join(characters)

    header_top = [
        "Item Name", "Party Name", "Transaction", "Invoice", "Batch", "Exp.",
        "Type", "Quantity", "Free", "M.R.P.", "Sale", "Tax", "Sale", "Tax",
    ]
    header_bottom = [
        "", "", "Date", "No.", "No.", "Date", "", "", "", "",
        "Price", "%age", "Amount", "Amount",
    ]
    worksheet.append([fixed_width_line(header_top)])
    worksheet.append([fixed_width_line(header_bottom)])
    worksheet.append(
        [
            fixed_width_line(
                [
                    "Synthetic item", "Synthetic customer", "02-04-2026", "INV-1",
                    "B-1", "06-2027", "Sales", "2", "-", "100.00", "80.00",
                    "5.00", "160.00", "8.00",
                ]
            )
        ]
    )
    worksheet.append(
        [
            fixed_width_line(
                [
                    "Synthetic item", "Synthetic customer", "03-04-2026", "CRN-1",
                    "B-1", "06-2027", "Sale Return", "-", "-", "100.00", "80.00",
                    "5.00", "20.00-", "1.00-",
                ]
            )
        ]
    )
    worksheet.append(
        [
            fixed_width_line(
                [
                    "Synthetic item", "Synthetic customer", "04-04-2026", "WST-1",
                    "B-1", "06-2027", "Wastage", "1", "-", "100.00", "80.00",
                    "5.00", "10.00", "0.50",
                ]
            )
        ]
    )
    content = BytesIO()
    workbook.save(content)
    frame = read_source_file("marg-partywise.xlsx", content.getvalue())
    mapping = detect_mapping(list(frame.columns), "sales")
    assert mapping["source_amount"] == "Sale Amount"
    assert mapping["transaction_type"] == "Type"
    token = admin_token(client)
    result = client.post(
        "/api/imports?dataset_type=sales",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "marg-partywise.xlsx",
                BytesIO(content.getvalue()),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert result.status_code == 201
    batch = result.json()
    assert batch["row_count"] == 3
    assert batch["inserted_count"] == 2
    assert batch["excluded_count"] == 1
    assert batch["validation_errors"][0]["source_type"] == "Wastage"

    headers = {"Authorization": f"Bearer {token}"}
    pending_summary = client.get(
        "/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31",
        headers=headers,
    )
    assert Decimal(pending_summary.json()["sales_total"]) == Decimal("0")
    assert client.post(f"/api/imports/{batch['id']}/approve", headers=headers).status_code == 200
    approved_summary = client.get(
        "/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31",
        headers=headers,
    ).json()
    assert Decimal(approved_summary["sales_total"]) == Decimal("160")
    assert Decimal(approved_summary["sales_returns_total"]) == Decimal("20")
    assert Decimal(approved_summary["net_sales"]) == Decimal("140")


def test_finance_user_cannot_approve_import(client):
    from app.database import get_db

    db = next(app_db for app_db in get_db())
    admin = User(username="approver", password_hash=hash_password("safe-password-456"), role="administrator")
    finance = User(username="finance", password_hash=hash_password("safe-password-789"), role="finance_employee")
    db.add_all([admin, finance])
    db.commit()
    db.refresh(admin)
    batch = ImportBatch(
        source_filename="sample.csv",
        dataset_type="sales",
        status="pending_review",
        uploaded_by_id=admin.id,
        row_count=0,
    )
    db.add(batch)
    db.commit()
    batch_id = batch.id
    db.close()

    response = client.post(
        "/api/auth/login",
        data={"username": "finance", "password": "safe-password-789"},
    )
    token = response.json()["access_token"]
    result = client.post(f"/api/imports/{batch_id}/approve", headers={"Authorization": f"Bearer {token}"})
    assert result.status_code == 403
    dashboard = client.get(
        "/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dashboard.status_code == 200


def test_regular_employee_cannot_view_company_dashboard(client):
    from app.database import get_db

    db = next(get_db())
    db.add(User(username="staff", password_hash=hash_password("safe-password-987"), role="regular_employee"))
    db.commit()
    db.close()
    response = client.post(
        "/api/auth/login",
        data={"username": "staff", "password": "safe-password-987"},
    )
    token = response.json()["access_token"]
    result = client.get(
        "/api/dashboard/summary?start_date=2026-01-01&end_date=2026-12-31",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert result.status_code == 403
