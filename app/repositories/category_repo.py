from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.record import FinancialRecord


class CategoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, category_id: UUID) -> Optional[Category]:
        return self.db.query(Category).filter(Category.id == category_id).first()

    def get_by_name(self, name: str) -> Optional[Category]:
        return self.db.query(Category).filter(Category.name == name).first()

    def list_all(self) -> list[Category]:
        return self.db.query(Category).order_by(Category.type, Category.name).all()

    def create(self, name: str, category_type: str) -> Category:
        category = Category(name=name, type=category_type)
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def update(self, category: Category, name: str, category_type: str) -> Category:
        category.name = name
        category.type = category_type
        self.db.commit()
        self.db.refresh(category)
        return category

    def delete(self, category: Category) -> None:
        self.db.delete(category)
        self.db.commit()

    def has_records(self, category_id: UUID) -> bool:
        return (
            self.db.query(FinancialRecord)
            .filter(FinancialRecord.category_id == category_id)
            .first()
            is not None
        )
