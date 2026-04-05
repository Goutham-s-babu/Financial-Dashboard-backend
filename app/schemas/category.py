from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class CategoryOut(BaseModel):
    id: UUID
    name: str
    type: Literal["income", "expense"]
    created_at: datetime

    model_config = {"from_attributes": True}


class CategoryCreate(BaseModel):
    name: str
    type: Literal["income", "expense"]


class CategoryUpdate(BaseModel):
    name: str
    type: Literal["income", "expense"]
