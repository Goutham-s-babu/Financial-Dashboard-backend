from datetime import date
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user, require_role
from app.schemas.record import RecordOut, RecordCreate, RecordUpdate
from app.schemas.dashboard import PaginatedResponse
from app.services.record_service import RecordService
from app.models.user import User

router = APIRouter(prefix="/records", tags=["records"])


@router.get(
    "/",
    response_model=PaginatedResponse,
    summary="List financial records with filters (viewer+)",
)
def list_records(
    type: Optional[Literal["income", "expense"]] = Query(default=None),
    category_id: Optional[UUID] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None, description="Partial case-insensitive match on description"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_role("viewer", "analyst", "admin")),
    db: Session = Depends(get_db),
):
    service = RecordService(db)
    return service.list_records(
        page=page,
        size=size,
        record_type=type,
        category_id=category_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )


@router.post(
    "/",
    response_model=RecordOut,
    status_code=201,
    summary="Create a new financial record (analyst+)",
)
def create_record(
    payload: RecordCreate,
    current_user: User = Depends(require_role("analyst", "admin")),
    db: Session = Depends(get_db),
):
    service = RecordService(db)
    return service.create_record(payload, current_user)


@router.put(
    "/{record_id}",
    response_model=RecordOut,
    summary="Update a financial record (analyst can update own, admin can update any)",
)
def update_record(
    record_id: UUID,
    payload: RecordUpdate,
    current_user: User = Depends(require_role("analyst", "admin")),
    db: Session = Depends(get_db),
):
    service = RecordService(db)
    return service.update_record(record_id, payload, current_user)


@router.delete(
    "/{record_id}",
    response_model=RecordOut,
    summary="Soft delete a record (admin only)",
)
def delete_record(
    record_id: UUID,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = RecordService(db)
    return service.soft_delete_record(record_id)


@router.patch(
    "/{record_id}/restore",
    response_model=RecordOut,
    summary="Restore a soft-deleted record (admin only)",
)
def restore_record(
    record_id: UUID,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = RecordService(db)
    return service.restore_record(record_id)
