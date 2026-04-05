from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.record_repo import RecordRepository
from app.repositories.category_repo import CategoryRepository
from app.core.exceptions import NotFoundError, ForbiddenError, AppValidationError
from app.schemas.record import RecordOut, RecordCreate, RecordUpdate
from app.schemas.dashboard import PaginatedResponse
from app.models.user import User


class RecordService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.record_repo = RecordRepository(db)
        self.category_repo = CategoryRepository(db)

    def list_records(
        self,
        page: int = 1,
        size: int = 20,
        record_type: Optional[str] = None,
        category_id: Optional[UUID] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        search: Optional[str] = None,
    ) -> PaginatedResponse:
        skip = (page - 1) * size
        records, total = self.record_repo.list_records(
            skip=skip,
            limit=size,
            record_type=record_type,
            category_id=category_id,
            date_from=date_from,
            date_to=date_to,
            search=search,
        )
        pages = max(1, (total + size - 1) // size)
        return PaginatedResponse(
            items=[RecordOut.model_validate(r) for r in records],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )

    def create_record(self, payload: RecordCreate, current_user: User) -> RecordOut:
        category = self.category_repo.get_by_id(payload.category_id)
        if not category:
            raise NotFoundError(detail="Category not found", code="CATEGORY_NOT_FOUND")

        if category.type != payload.type:
            raise AppValidationError(
                detail=f"Category type '{category.type}' does not match record type '{payload.type}'",
                code="CATEGORY_TYPE_MISMATCH",
            )

        record = self.record_repo.create(
            user_id=current_user.id,
            category_id=payload.category_id,
            amount=payload.amount,
            record_type=payload.type,
            description=payload.description,
            record_date=payload.date,
        )
        self.db.refresh(record)
        return RecordOut.model_validate(record)

    def update_record(self, record_id: UUID, payload: RecordUpdate, current_user: User) -> RecordOut:
        record = self.record_repo.get_by_id(record_id)
        if not record or record.is_deleted:
            raise NotFoundError(detail="Record not found", code="RECORD_NOT_FOUND")

        # Analysts can only update their own records
        if current_user.role.name == "analyst" and record.user_id != current_user.id:
            raise ForbiddenError(
                detail="Analysts can only update their own records",
                code="INSUFFICIENT_PERMISSIONS",
            )

        # Validate category type match if changing category
        new_category_id = payload.category_id
        if new_category_id:
            category = self.category_repo.get_by_id(new_category_id)
            if not category:
                raise NotFoundError(detail="Category not found", code="CATEGORY_NOT_FOUND")
            # Use existing record type unless the record type changes (it doesn't change on update)
            if category.type != record.type:
                raise AppValidationError(
                    detail=f"Category type '{category.type}' does not match record type '{record.type}'",
                    code="CATEGORY_TYPE_MISMATCH",
                )

        update_fields = {}
        if payload.amount is not None:
            update_fields["amount"] = payload.amount
        if payload.description is not None:
            update_fields["description"] = payload.description
        if payload.date is not None:
            update_fields["date"] = payload.date
        if payload.category_id is not None:
            update_fields["category_id"] = payload.category_id

        record = self.record_repo.update(record, **update_fields)
        self.db.refresh(record)
        return RecordOut.model_validate(record)

    def soft_delete_record(self, record_id: UUID) -> RecordOut:
        record = self.record_repo.get_by_id(record_id)
        if not record:
            raise NotFoundError(detail="Record not found", code="RECORD_NOT_FOUND")

        record = self.record_repo.soft_delete(record)
        self.db.refresh(record)
        return RecordOut.model_validate(record)

    def restore_record(self, record_id: UUID) -> RecordOut:
        record = self.record_repo.get_by_id(record_id)
        if not record:
            raise NotFoundError(detail="Record not found", code="RECORD_NOT_FOUND")

        record = self.record_repo.restore(record)
        self.db.refresh(record)
        return RecordOut.model_validate(record)
