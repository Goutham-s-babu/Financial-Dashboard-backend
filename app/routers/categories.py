from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.schemas.category import CategoryOut, CategoryCreate, CategoryUpdate
from app.services.category_service import CategoryService
from app.models.user import User

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get(
    "/",
    response_model=list[CategoryOut],
    summary="List all categories (viewer+)",
)
def list_categories(
    current_user: User = Depends(require_role("viewer", "analyst", "admin")),
    db: Session = Depends(get_db),
):
    service = CategoryService(db)
    return service.list_categories()


@router.post(
    "/",
    response_model=CategoryOut,
    status_code=201,
    summary="Create a new category (admin only)",
)
def create_category(
    payload: CategoryCreate,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = CategoryService(db)
    return service.create_category(payload)


@router.put(
    "/{category_id}",
    response_model=CategoryOut,
    summary="Update a category (admin only)",
)
def update_category(
    category_id: UUID,
    payload: CategoryUpdate,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = CategoryService(db)
    return service.update_category(category_id, payload)


@router.delete(
    "/{category_id}",
    status_code=204,
    summary="Delete a category (admin only, no active records)",
)
def delete_category(
    category_id: UUID,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    service = CategoryService(db)
    service.delete_category(category_id)
