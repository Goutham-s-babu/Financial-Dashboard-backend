from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.role import Role


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: UUID) -> Optional[User]:
        return self.db.query(User).filter(User.id == user_id).first()

    def get_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email).first()

    def create(
        self,
        email: str,
        hashed_password: str,
        full_name: str,
        role_id: UUID,
    ) -> User:
        user = User(
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
            role_id=role_id,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def list_users(
        self,
        skip: int = 0,
        limit: int = 20,
        is_active: Optional[bool] = None,
        role_name: Optional[str] = None,
    ) -> tuple[list[User], int]:
        query = self.db.query(User)
        if is_active is not None:
            query = query.filter(User.is_active == is_active)
        if role_name:
            query = query.join(Role).filter(Role.name == role_name)
        total = query.count()
        users = query.offset(skip).limit(limit).all()
        return users, total

    def update_role(self, user: User, role_id: UUID) -> User:
        user.role_id = role_id
        self.db.commit()
        self.db.refresh(user)
        return user

    def update_status(self, user: User, is_active: bool) -> User:
        user.is_active = is_active
        self.db.commit()
        self.db.refresh(user)
        return user

    def get_role_by_name(self, name: str) -> Optional[Role]:
        return self.db.query(Role).filter(Role.name == name).first()

    def get_all_roles(self) -> list[Role]:
        return self.db.query(Role).all()

    def create_role(self, name: str, permissions: list[str]) -> Role:
        role = Role(name=name, permissions=permissions)
        self.db.add(role)
        self.db.commit()
        self.db.refresh(role)
        return role
