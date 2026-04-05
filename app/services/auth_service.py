from sqlalchemy.orm import Session
from jose import JWTError

from app.repositories.user_repo import UserRepository
from app.repositories.record_repo import RecordRepository
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.core.exceptions import ConflictError, UnauthorizedError
from app.schemas.auth import RegisterRequest, LoginRequest, TokenResponse, MessageResponse
from app.schemas.user import UserOut
from app.models.user import User


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.record_repo = RecordRepository(db)

    def _build_token_response(self, user: User) -> TokenResponse:
        access_token = create_access_token(
            user_id=str(user.id),
            role=user.role.name,
            email=user.email,
        )
        refresh_token = create_refresh_token(
            user_id=str(user.id),
            role=user.role.name,
            email=user.email,
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            user=UserOut.model_validate(user),
        )

    def register(self, payload: RegisterRequest) -> TokenResponse:
        existing = self.user_repo.get_by_email(payload.email)
        if existing:
            raise ConflictError(detail="Email is already registered", code="EMAIL_CONFLICT")

        role = self.user_repo.get_role_by_name("viewer")
        if not role:
            raise UnauthorizedError(detail="Default role not configured", code="ROLE_NOT_FOUND")

        hashed = hash_password(payload.password)
        user = self.user_repo.create(
            email=payload.email,
            hashed_password=hashed,
            full_name=payload.full_name,
            role_id=role.id,
        )
        # Refresh to load role relationship
        self.db.refresh(user)
        return self._build_token_response(user)

    def login(self, payload: LoginRequest) -> TokenResponse:
        user = self.user_repo.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.hashed_password):
            raise UnauthorizedError(detail="Invalid email or password", code="INVALID_CREDENTIALS")

        if not user.is_active:
            raise UnauthorizedError(detail="Account is deactivated", code="ACCOUNT_INACTIVE")

        return self._build_token_response(user)

    def refresh(self, refresh_token: str) -> TokenResponse:
        # Check blocklist
        if self.record_repo.is_token_blocked(refresh_token):
            raise UnauthorizedError(detail="Token has been revoked", code="TOKEN_REVOKED")

        try:
            payload = decode_token(refresh_token)
        except JWTError:
            raise UnauthorizedError(detail="Invalid or expired refresh token", code="INVALID_TOKEN")

        if payload.get("type") != "refresh":
            raise UnauthorizedError(detail="Invalid token type", code="INVALID_TOKEN_TYPE")

        user_id = payload.get("sub")
        user = self.user_repo.get_by_id(user_id)
        if not user:
            raise UnauthorizedError(detail="User not found", code="USER_NOT_FOUND")

        if not user.is_active:
            raise UnauthorizedError(detail="Account is deactivated", code="ACCOUNT_INACTIVE")

        # Rotate: invalidate old refresh token
        self.record_repo.add_to_blocklist(refresh_token)

        return self._build_token_response(user)

    def logout(self, refresh_token: str) -> MessageResponse:
        # Validate token is a real refresh token before adding to blocklist
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") != "refresh":
                raise UnauthorizedError(detail="Invalid token type", code="INVALID_TOKEN_TYPE")
        except JWTError:
            raise UnauthorizedError(detail="Invalid token", code="INVALID_TOKEN")

        if not self.record_repo.is_token_blocked(refresh_token):
            self.record_repo.add_to_blocklist(refresh_token)

        return MessageResponse(message="Logged out successfully")
