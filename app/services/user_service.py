from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.user_repo import UserRepository
from app.core.security import hash_password
from app.core.exceptions import NotFoundError, ConflictError
from app.schemas.user import UserOut, UserCreate
from app.schemas.dashboard import PaginatedResponse
from app.models.user import User


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.user_repo = UserRepository(db)

    def get_me(self, user: User) -> UserOut:
        return UserOut.model_validate(user)

    def list_users(
        self,
        page: int = 1,
        size: int = 20,
        is_active: Optional[bool] = None,
        role_name: Optional[str] = None,
    ) -> PaginatedResponse:
        skip = (page - 1) * size
        users, total = self.user_repo.list_users(
            skip=skip,
            limit=size,
            is_active=is_active,
            role_name=role_name,
        )
        pages = max(1, (total + size - 1) // size)
        return PaginatedResponse(
            items=[UserOut.model_validate(u) for u in users],
            total=total,
            page=page,
            size=size,
            pages=pages,
        )

    def create_user(self, payload: UserCreate) -> UserOut:
        existing = self.user_repo.get_by_email(payload.email)
        if existing:
            raise ConflictError(detail="Email is already registered", code="EMAIL_CONFLICT")

        role = self.user_repo.get_role_by_name(payload.role_name)
        if not role:
            raise NotFoundError(detail=f"Role '{payload.role_name}' not found", code="ROLE_NOT_FOUND")

        hashed = hash_password(payload.password)
        user = self.user_repo.create(
            email=payload.email,
            hashed_password=hashed,
            full_name=payload.full_name,
            role_id=role.id,
        )
        self.db.refresh(user)
        return UserOut.model_validate(user)

    def get_user(self, user_id: UUID) -> UserOut:
        user = self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError(detail="User not found", code="USER_NOT_FOUND")
        return UserOut.model_validate(user)

    def change_role(self, user_id: UUID, role_name: str) -> UserOut:
        user = self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError(detail="User not found", code="USER_NOT_FOUND")

        role = self.user_repo.get_role_by_name(role_name)
        if not role:
            raise NotFoundError(detail=f"Role '{role_name}' not found", code="ROLE_NOT_FOUND")

        user = self.user_repo.update_role(user, role.id)
        self.db.refresh(user)
        return UserOut.model_validate(user)

    def change_status(self, user_id: UUID, is_active: bool) -> UserOut:
        user = self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError(detail="User not found", code="USER_NOT_FOUND")

        user = self.user_repo.update_status(user, is_active)
        self.db.refresh(user)
        return UserOut.model_validate(user)
