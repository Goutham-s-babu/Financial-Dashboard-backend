from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from fastapi.openapi.utils import get_openapi
from pydantic import ValidationError

from app.core.rate_limit import rate_limit_middleware
from app.core.exceptions import (
    NotFoundError,
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
    AppValidationError,
)
from app.routers import (
    auth_router,
    users_router,
    records_router,
    categories_router,
    dashboard_router,
)
from app.database import Base, get_session_factory
from app.models import Role, Category


# ─── Seed data ──────────────────────────────────────────────────────────────

ROLES_SEED = [
    {"name": "viewer", "permissions": ["read:records", "read:dashboard"]},
    {"name": "analyst", "permissions": ["read:records", "read:dashboard", "write:records", "read:trends"]},
    {"name": "admin", "permissions": ["*"]},
]

CATEGORIES_SEED = [
    {"name": "Salary", "type": "income"},
    {"name": "Freelance", "type": "income"},
    {"name": "Investment", "type": "income"},
    {"name": "Food", "type": "expense"},
    {"name": "Transport", "type": "expense"},
    {"name": "Utilities", "type": "expense"},
    {"name": "Healthcare", "type": "expense"},
    {"name": "Entertainment", "type": "expense"},
    {"name": "Other", "type": "expense"},
]


def seed_database() -> None:
    db = get_session_factory()()
    try:
        for role_data in ROLES_SEED:
            existing = db.query(Role).filter(Role.name == role_data["name"]).first()
            if not existing:
                role = Role(name=role_data["name"], permissions=role_data["permissions"])
                db.add(role)

        for cat_data in CATEGORIES_SEED:
            existing = db.query(Category).filter(Category.name == cat_data["name"]).first()
            if not existing:
                category = Category(name=cat_data["name"], type=cat_data["type"])
                db.add(category)

        db.commit()
    finally:
        db.close()


# ─── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.database import Base, get_engine
    Base.metadata.create_all(bind=get_engine())
    seed_database()
    yield


# ─── App factory ─────────────────────────────────────────────────────────────

tags_metadata = [
    {"name": "auth", "description": "Authentication: register, login, refresh tokens, logout"},
    {"name": "users", "description": "User management (admin only except /users/me)"},
    {"name": "categories", "description": "Financial categories management"},
    {"name": "records", "description": "Financial records CRUD with filtering"},
    {"name": "dashboard", "description": "Aggregated financial analytics"},
]

app = FastAPI(
    title="Finance Dashboard API",
    version="1.0.0",
    description="Role-based finance tracking backend",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_tags=tags_metadata,
    lifespan=lifespan,
)

# ─── Middleware ───────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def apply_rate_limiting(request: Request, call_next):
    return await rate_limit_middleware(request, call_next)


# ─── Global exception handlers ────────────────────────────────────────────────

@app.exception_handler(NotFoundError)
async def not_found_handler(request: Request, exc: NotFoundError):
    return JSONResponse(status_code=exc.status_code, content=exc.detail)


@app.exception_handler(ConflictError)
async def conflict_handler(request: Request, exc: ConflictError):
    return JSONResponse(status_code=exc.status_code, content=exc.detail)


@app.exception_handler(ForbiddenError)
async def forbidden_handler(request: Request, exc: ForbiddenError):
    return JSONResponse(status_code=exc.status_code, content=exc.detail)


@app.exception_handler(UnauthorizedError)
async def unauthorized_handler(request: Request, exc: UnauthorizedError):
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.detail,
        headers=exc.headers or {},
    )


@app.exception_handler(AppValidationError)
async def app_validation_handler(request: Request, exc: AppValidationError):
    return JSONResponse(status_code=exc.status_code, content=exc.detail)


@app.exception_handler(ValidationError)
async def pydantic_validation_handler(request: Request, exc: ValidationError):
    return JSONResponse(
        status_code=422,
        content={"detail": str(exc), "code": "VALIDATION_ERROR"},
    )


# ─── Routers ─────────────────────────────────────────────────────────────────

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(categories_router)
app.include_router(records_router)
app.include_router(dashboard_router)


# ─── Health check ────────────────────────────────────────────────────────────

@app.get("/health", tags=["health"], include_in_schema=False)
def health_check():
    return {"status": "ok", "version": "1.0.0"}


# ─── Custom OpenAPI schema with Bearer security scheme ───────────────────────

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
        tags=tags_metadata,
    )

    schema.setdefault("components", {}).setdefault("securitySchemes", {})["HTTPBearer"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
    }
    schema["security"] = [{"HTTPBearer": []}]

    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi
