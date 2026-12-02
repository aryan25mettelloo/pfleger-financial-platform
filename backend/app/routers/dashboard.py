from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select

from app.dependencies import DbSession, current_user
from app.models import FinancialTransaction, ImportBatch, User
from app.schemas import DashboardRead, MonthlySales

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardRead)
def dashboard_summary(
    db: DbSession,
    user: Annotated[User, Depends(current_user)],
    start_date: date = Query(default=date(date.today().year, 1, 1)),
    end_date: date = Query(default=date.today()),
) -> DashboardRead:
    if start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")
    if user.role not in {"administrator", "finance_employee"}:
        raise HTTPException(status_code=403, detail="Company financial dashboard access is restricted")

    approved = ImportBatch.status == "approved"
    transactions = FinancialTransaction
    totals = db.execute(
        select(transactions.dataset_type, func.coalesce(func.sum(transactions.source_amount), 0))
        .join(ImportBatch, transactions.batch_id == ImportBatch.id)
        .where(
            approved,
            transactions.transaction_date >= start_date,
            transactions.transaction_date <= end_date,
        )
        .group_by(transactions.dataset_type)
    ).all()
    amounts = {
        dataset_type: abs(amount) if dataset_type in {"sales_returns", "purchase_returns"} else amount
        for dataset_type, amount in totals
    }

    month_expr = func.to_char(transactions.transaction_date, "YYYY-MM")
    if db.bind and db.bind.dialect.name == "sqlite":
        month_expr = func.strftime("%Y-%m", transactions.transaction_date)
    monthly_rows = db.execute(
        select(month_expr, func.sum(transactions.source_amount))
        .join(ImportBatch, transactions.batch_id == ImportBatch.id)
        .where(
            approved,
            transactions.dataset_type == "sales",
            transactions.transaction_date >= start_date,
            transactions.transaction_date <= end_date,
        )
        .group_by(month_expr)
        .order_by(month_expr)
    ).all()
    pending_count = db.scalar(
        select(func.count()).select_from(ImportBatch).where(ImportBatch.status == "pending_review")
    ) or 0
    approved_count = db.scalar(
        select(func.count()).select_from(ImportBatch).where(ImportBatch.status == "approved")
    ) or 0
    sales = amounts.get("sales", Decimal("0.00"))
    returns = amounts.get("sales_returns", Decimal("0.00"))
    return DashboardRead(
        sales_total=sales,
        net_sales=sales - returns,
        purchases_total=amounts.get("purchases", Decimal("0.00")),
        sales_returns_total=returns,
        purchase_returns_total=amounts.get("purchase_returns", Decimal("0.00")),
        approved_import_count=approved_count,
        pending_import_count=pending_count,
        monthly_sales=[MonthlySales(month=str(month), amount=amount) for month, amount in monthly_rows],
        unavailable_metrics=[
            "Gross profit and margin (product cost data not yet reconciled)",
            "Bank balances and available cash (bank import not implemented)",
            "Customer and supplier outstanding (receivables/payables not implemented)",
            "Physical inventory valuation (stock-count module not implemented)",
            "GST position and cash forecast (tax and commitment modules not implemented)",
        ],
        period_start=start_date,
        period_end=end_date,
    )
