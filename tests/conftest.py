"""
Test configuration using SQLite in-memory database.
SQLite does not support ARRAY, UUID natively, or PostgreSQL-specific types,
so we use String columns for those and override get_db + create_engine.
"""
import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, String, Date, Numeric
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.core.dependencies import get_db
from app.core.security import create_access_token, create_refresh_token, hash_password
from app.main import app

# ─── SQLite-compatible engine ────────────────────────────────────────────────

SQLITE_URL = "sqlite://"

engine = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

# SQLite doesn't enforce foreign keys by default
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ─── SQLite-compatible model overrides ──────────────────────────────────────
# We re-declare the tables using SQLite-compatible types in Base.metadata
# by importing all models and then swapping column types via event listeners.
# The simpler approach: use the same models but map UUID->String for SQLite.

# Patch UUID columns to String for SQLite
from sqlalchemy.dialects.postgresql import UUID as PGUUID, ARRAY as PGARRAY
from sqlalchemy import TypeDecorator, String as SAString

class UUIDStr(TypeDecorator):
    """Stores UUID as string in SQLite, as native UUID in Postgres."""
    impl = SAString
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return uuid.UUID(str(value))
        except (ValueError, AttributeError):
            return value


class ArrayStr(TypeDecorator):
    """Stores list as comma-separated string in SQLite."""
    impl = SAString
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return ""
        if isinstance(value, list):
            return ",".join(value)
        return value

    def process_result_value(self, value, dialect):
        if not value:
            return []
        return value.split(",")


# Override model column types before creating tables
import app.models.role as role_mod
import app.models.user as user_mod
import app.models.category as cat_mod
import app.models.record as rec_mod

from sqlalchemy import Column, Boolean, DateTime, Enum as SAEnum, text

from app.models.role import Role
from app.models.user import User
from app.models.category import Category
from app.models.record import FinancialRecord, TokenBlocklist


def _patch_column(table_class, col_name, new_type):
    """Replace the type of a mapped column for SQLite compatibility."""
    col = table_class.__table__.c[col_name]
    col.type = new_type


# Patch UUID columns
for model_cls, col_name in [
    (Role, "id"),
    (User, "id"), (User, "role_id"),
    (Category, "id"),
    (FinancialRecord, "id"), (FinancialRecord, "user_id"), (FinancialRecord, "category_id"),
    (TokenBlocklist, "id"),
]:
    _patch_column(model_cls, col_name, UUIDStr())

# Patch ARRAY column
_patch_column(Role, "permissions", ArrayStr())

# Patch Enum columns to String for SQLite (SQLite doesn't have native Enum)
_patch_column(Category, "type", SAString())
_patch_column(FinancialRecord, "type", SAString())

# Patch server_default on DateTime columns - SQLite uses CURRENT_TIMESTAMP not now()
# IMPORTANT: Use raw strings (not text()), SQLAlchemy's FetchedValue check works with strings.
from sqlalchemy.sql.schema import ColumnDefault

def _patch_server_default(table_class, col_name, new_default_str):
    col = table_class.__table__.c[col_name]
    # Replace with a ColumnDefault constructed from a string so bool() doesn't raise
    col.server_default = new_default_str  # raw SQL string, accepted by SQLite

for model_cls, col_name in [
    (Role, "created_at"),
    (User, "created_at"),
    (Category, "created_at"),
    (FinancialRecord, "created_at"),
    (TokenBlocklist, "created_at"),
]:
    _patch_server_default(model_cls, col_name, "CURRENT_TIMESTAMP")

# Also set Python-side default so INSERT works without relying on SQLite server default
from datetime import datetime

def _patch_python_default(table_class, col_name):
    col = table_class.__table__.c[col_name]
    col.default = ColumnDefault(datetime.utcnow)

for model_cls, col_name in [
    (Role, "created_at"),
    (User, "created_at"),
    (Category, "created_at"),
    (FinancialRecord, "created_at"),
    (TokenBlocklist, "created_at"),
]:
    _patch_python_default(model_cls, col_name)

# updated_at columns - remove server_default and set Python-side default for SQLite
for model_cls, col_name in [
    (User, "updated_at"),
    (FinancialRecord, "updated_at"),
]:
    col = model_cls.__table__.c[col_name]
    col.server_default = None
    col.server_onupdate = None
    col.onupdate = None          # ← removes text('now()') from UPDATE statements
    col.nullable = True          # Allow NULL in SQLite since no ON UPDATE trigger
    col.default = ColumnDefault(datetime.utcnow)  # Python-side default for INSERT


# ─── Create tables ───────────────────────────────────────────────────────────

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)


# ─── Test DB dependency override ─────────────────────────────────────────────

def override_get_db() -> Generator[Session, None, None]:
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def db() -> Generator[Session, None, None]:
    """Clean database session per test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function", autouse=True)
def reset_rate_limiter():
    """Reset the in-memory rate-limit state between tests to prevent 429 interference."""
    from app.core.rate_limit import _windows
    _windows.clear()
    yield
    _windows.clear()


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session", autouse=True)
def seed_roles_and_categories():
    """Seed roles and categories once for the test session."""
    db = TestingSessionLocal()
    try:
        roles_data = [
            {"name": "viewer", "permissions": ["read:records", "read:dashboard"]},
            {"name": "analyst", "permissions": ["read:records", "read:dashboard", "write:records", "read:trends"]},
            {"name": "admin", "permissions": ["*"]},
        ]
        for rd in roles_data:
            if not db.query(Role).filter(Role.name == rd["name"]).first():
                db.add(Role(id=uuid.uuid4(), name=rd["name"], permissions=rd["permissions"]))

        cats_data = [
            ("Salary", "income"), ("Freelance", "income"), ("Investment", "income"),
            ("Food", "expense"), ("Transport", "expense"), ("Utilities", "expense"),
            ("Healthcare", "expense"), ("Entertainment", "expense"), ("Other", "expense"),
        ]
        for name, ctype in cats_data:
            if not db.query(Category).filter(Category.name == name).first():
                db.add(Category(id=uuid.uuid4(), name=name, type=ctype))

        db.commit()
    finally:
        db.close()


def _create_user_with_role(role_name: str, email: str, full_name: str) -> User:
    db = TestingSessionLocal()
    try:
        role = db.query(Role).filter(Role.name == role_name).first()
        user = User(
            id=uuid.uuid4(),
            email=email,
            hashed_password=hash_password("Password1"),
            full_name=full_name,
            role_id=role.id,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


def _get_token(user: User, role_name: str) -> str:
    return create_access_token(
        user_id=str(user.id),
        role=role_name,
        email=user.email,
    )


@pytest.fixture(scope="session")
def admin_user():
    return _create_user_with_role("admin", "admin@test.com", "Admin User")


@pytest.fixture(scope="session")
def analyst_user():
    return _create_user_with_role("analyst", "analyst@test.com", "Analyst User")


@pytest.fixture(scope="session")
def viewer_user():
    return _create_user_with_role("viewer", "viewer@test.com", "Viewer User")


@pytest.fixture(scope="session")
def admin_token(admin_user):
    return _get_token(admin_user, "admin")


@pytest.fixture(scope="session")
def analyst_token(analyst_user):
    return _get_token(analyst_user, "analyst")


@pytest.fixture(scope="session")
def viewer_token(viewer_user):
    return _get_token(viewer_user, "viewer")


@pytest.fixture(scope="session")
def income_category_id():
    db = TestingSessionLocal()
    try:
        cat = db.query(Category).filter(Category.type == "income").first()
        return str(cat.id)
    finally:
        db.close()


@pytest.fixture(scope="session")
def expense_category_id():
    db = TestingSessionLocal()
    try:
        cat = db.query(Category).filter(Category.type == "expense").first()
        return str(cat.id)
    finally:
        db.close()


@pytest.fixture(scope="session")
def sample_records(analyst_user, income_category_id, expense_category_id):
    """Create sample records for dashboard/listing tests."""
    db = TestingSessionLocal()
    try:
        today = date.today()
        records = [
            FinancialRecord(
                id=uuid.uuid4(),
                user_id=analyst_user.id,
                category_id=uuid.UUID(income_category_id),
                amount=Decimal("1000.00"),
                type="income",
                description="Monthly salary",
                date=today - timedelta(days=5),
            ),
            FinancialRecord(
                id=uuid.uuid4(),
                user_id=analyst_user.id,
                category_id=uuid.UUID(expense_category_id),
                amount=Decimal("200.00"),
                type="expense",
                description="Grocery shopping",
                date=today - timedelta(days=3),
            ),
            FinancialRecord(
                id=uuid.uuid4(),
                user_id=analyst_user.id,
                category_id=uuid.UUID(expense_category_id),
                amount=Decimal("50.00"),
                type="expense",
                description="Transport fare",
                date=today - timedelta(days=1),
                is_deleted=True,
            ),
        ]
        for r in records:
            db.add(r)
        db.commit()
        return [str(r.id) for r in records]
    finally:
        db.close()
