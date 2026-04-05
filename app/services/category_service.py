from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.category_repo import CategoryRepository
from app.core.exceptions import NotFoundError, ConflictError
from app.schemas.category import CategoryOut, CategoryCreate, CategoryUpdate


class CategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.category_repo = CategoryRepository(db)

    def list_categories(self) -> list[CategoryOut]:
        categories = self.category_repo.list_all()
        return [CategoryOut.model_validate(c) for c in categories]

    def create_category(self, payload: CategoryCreate) -> CategoryOut:
        existing = self.category_repo.get_by_name(payload.name)
        if existing:
            raise ConflictError(detail=f"Category '{payload.name}' already exists", code="CATEGORY_EXISTS")

        category = self.category_repo.create(name=payload.name, category_type=payload.type)
        return CategoryOut.model_validate(category)

    def update_category(self, category_id: UUID, payload: CategoryUpdate) -> CategoryOut:
        category = self.category_repo.get_by_id(category_id)
        if not category:
            raise NotFoundError(detail="Category not found", code="CATEGORY_NOT_FOUND")

        # Check for name conflict with other categories
        existing = self.category_repo.get_by_name(payload.name)
        if existing and existing.id != category_id:
            raise ConflictError(detail=f"Category name '{payload.name}' is already taken", code="CATEGORY_EXISTS")

        category = self.category_repo.update(category, name=payload.name, category_type=payload.type)
        return CategoryOut.model_validate(category)

    def delete_category(self, category_id: UUID) -> None:
        category = self.category_repo.get_by_id(category_id)
        if not category:
            raise NotFoundError(detail="Category not found", code="CATEGORY_NOT_FOUND")

        if self.category_repo.has_records(category_id):
            raise ConflictError(
                detail="Cannot delete category that has associated records",
                code="CATEGORY_IN_USE",
            )

        self.category_repo.delete(category)
