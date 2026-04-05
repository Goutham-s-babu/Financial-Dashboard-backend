from decimal import Decimal
from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int


class SummaryOut(BaseModel):
    total_income: Decimal
    total_expenses: Decimal
    net_balance: Decimal
    record_count: int
    income_count: int
    expense_count: int


class CategoryBreakdown(BaseModel):
    category_id: UUID
    category_name: str
    type: str
    total: Decimal
    count: int
    percentage: float


class TrendPeriod(BaseModel):
    period_label: str
    income: Decimal
    expenses: Decimal
    net: Decimal
    record_count: int
