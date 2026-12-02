from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


Role = Literal["administrator", "finance_employee", "regular_employee"]
DatasetType = Literal["sales", "purchases", "sales_returns", "purchase_returns"]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=120, pattern=r"^[a-zA-Z0-9._-]+$")
    password: str = Field(min_length=12, max_length=256)
    role: Role


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: Role
    is_active: bool
    created_at: datetime


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ImportBatchRead(BaseModel):
    id: int
    source_filename: str
    dataset_type: DatasetType
    status: str
    uploaded_by: str
    approved_by: str | None
    uploaded_at: datetime
    approved_at: datetime | None
    row_count: int
    inserted_count: int
    duplicate_count: int
    excluded_count: int
    column_mapping: dict[str, str]
    validation_errors: list[dict[str, Any]]


class MonthlySales(BaseModel):
    month: str
    amount: Decimal


class DashboardRead(BaseModel):
    sales_total: Decimal
    net_sales: Decimal
    purchases_total: Decimal
    sales_returns_total: Decimal
    purchase_returns_total: Decimal
    approved_import_count: int
    pending_import_count: int
    monthly_sales: list[MonthlySales]
    unavailable_metrics: list[str]
    period_start: date
    period_end: date
