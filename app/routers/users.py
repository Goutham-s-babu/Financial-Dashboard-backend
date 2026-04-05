from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user, require_role
from app.schemas.user import UserOut, UserCreate, PatchRoleRequest, PatchStatusRequest
from app.schemas.dashboard import PaginatedResponse
from app.services.user_service import UserService
from app.models.user import User

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/me",
    response_model=UserOut,
    summary="Get current user profile",
)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    service = UserService(db)
    return service.get_me(current_user)


@router.get(
    "/",
    response_model=PaginatedResponse,
    summary="List all users (admin only)",
)
def list_users(
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    is_active: Optional[bool] = Query(default=None),
    role_name: Optional[str] = Query(default=None),
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = UserService(db)
    return service.list_users(page=page, size=size, is_active=is_active, role_name=role_name)


@router.post(
    "/",
    response_model=UserOut,
    status_code=201,
    summary="Create a new user (admin only)",
)
def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = UserService(db)
    return service.create_user(payload)


@router.get(
    "/{user_id}",
    response_model=UserOut,
    summary="Get user by ID (admin only)",
)
def get_user(
    user_id: UUID,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = UserService(db)
    return service.get_user(user_id)


@router.patch(
    "/{user_id}/role",
    response_model=UserOut,
    summary="Change user role (admin only)",
)
def change_role(
    user_id: UUID,
    payload: PatchRoleRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = UserService(db)
    return service.change_role(user_id, payload.role_name)


@router.patch(
    "/{user_id}/status",
    response_model=UserOut,
    summary="Activate or deactivate a user (admin only)",
)
def change_status(
    user_id: UUID,
    payload: PatchStatusRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = UserService(db)
    return service.change_status(user_id, payload.is_active)
