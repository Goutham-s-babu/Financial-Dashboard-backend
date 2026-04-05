from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, field_validator

from app.schemas.category import CategoryOut
from app.schemas.user import UserOut


class RecordCreate(BaseModel):
    amount: Decimal
    type: Literal["income", "expense"]
    category_id: UUID
    description: Optional[str] = None
    date: date

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Amount must be greater than 0")
        if abs(v.as_tuple().exponent) > 2:
            raise ValueError("Amount must have at most 2 decimal places")
        return v

    @field_validator("date")
    @classmethod
    def validate_date(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("Date cannot be in the future")
        return v


class RecordUpdate(BaseModel):
    amount: Optional[Decimal] = None
    description: Optional[str] = None
    date: Optional[date] = None
    category_id: Optional[UUID] = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is None:
            return v
        if v <= 0:
            raise ValueError("Amount must be greater than 0")
        if abs(v.as_tuple().exponent) > 2:
            raise ValueError("Amount must have at most 2 decimal places")
        return v

    @field_validator("date")
    @classmethod
    def validate_date(cls, v: Optional[date]) -> Optional[date]:
        if v is None:
            return v
        if v > date.today():
            raise ValueError("Date cannot be in the future")
        return v


class RecordOut(BaseModel):
    id: UUID
    user_id: UUID
    category_id: UUID
    amount: Decimal
    type: Literal["income", "expense"]
    description: Optional[str]
    date: date
    is_deleted: bool
    created_at: datetime
    updated_at: datetime
    category: CategoryOut

    model_config = {"from_attributes": True}
