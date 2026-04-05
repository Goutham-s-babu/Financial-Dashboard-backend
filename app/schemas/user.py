from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr


class RoleOut(BaseModel):
    id: UUID
    name: str
    permissions: list[str]

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool
    role: RoleOut
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role_name: str = "viewer"


class PatchRoleRequest(BaseModel):
    role_name: str


class PatchStatusRequest(BaseModel):
    is_active: bool
