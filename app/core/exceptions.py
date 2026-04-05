from fastapi import HTTPException, status


class NotFoundError(HTTPException):
    def __init__(self, detail: str = "Resource not found", code: str = "NOT_FOUND"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": detail, "code": code},
        )


class ConflictError(HTTPException):
    def __init__(self, detail: str = "Conflict", code: str = "CONFLICT"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": detail, "code": code},
        )


class ForbiddenError(HTTPException):
    def __init__(self, detail: str = "Forbidden", code: str = "FORBIDDEN"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"detail": detail, "code": code},
        )


class UnauthorizedError(HTTPException):
    def __init__(self, detail: str = "Unauthorized", code: str = "UNAUTHORIZED"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"detail": detail, "code": code},
            headers={"WWW-Authenticate": "Bearer"},
        )


class AppValidationError(HTTPException):
    def __init__(self, detail: str = "Validation error", code: str = "VALIDATION_ERROR"):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": detail, "code": code},
        )
