from typing import Generator, Callable

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError
from sqlalchemy.orm import Session

from app.database import get_session_factory
from app.core.security import decode_token
from app.core.exceptions import UnauthorizedError, ForbiddenError
from app.models.user import User
from app.models.record import TokenBlocklist

http_bearer = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(http_bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise UnauthorizedError(detail="Missing authentication token", code="MISSING_TOKEN")

    token = credentials.credentials

    # Check if token is in blocklist
    blocked = db.query(TokenBlocklist).filter(TokenBlocklist.token == token).first()
    if blocked:
        raise UnauthorizedError(detail="Token has been revoked", code="TOKEN_REVOKED")

    try:
        payload = decode_token(token)
    except JWTError:
        raise UnauthorizedError(detail="Invalid or expired token", code="INVALID_TOKEN")

    if payload.get("type") != "access":
        raise UnauthorizedError(detail="Invalid token type", code="INVALID_TOKEN_TYPE")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError(detail="Invalid token payload", code="INVALID_TOKEN")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise UnauthorizedError(detail="User not found", code="USER_NOT_FOUND")

    if not user.is_active:
        raise UnauthorizedError(detail="Account is deactivated", code="ACCOUNT_INACTIVE")

    return user


def require_role(*allowed_roles: str) -> Callable:
    """Returns a dependency that enforces role-based access control."""
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.name not in allowed_roles:
            raise ForbiddenError(
                detail=f"Access denied. Required roles: {', '.join(allowed_roles)}",
                code="INSUFFICIENT_PERMISSIONS",
            )
        return current_user

    return role_checker
