from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase, Session

from app.config import settings


class Base(DeclarativeBase):
    pass


# These are populated lazily on first call to get_engine()
_engine = None
_SessionFactory = None


def get_engine():
    """Return (and lazily create) SQLAlchemy engine."""
    global _engine
    if _engine is None:
        kwargs = {
            "pool_pre_ping": True,
            "echo": False,
        }
        if settings.DATABASE_URL.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        else:
            kwargs["pool_size"] = 10
            kwargs["max_overflow"] = 20
            
        _engine = create_engine(settings.DATABASE_URL, **kwargs)
    return _engine


def get_session_factory():
    """Return (and lazily create) the sessionmaker factory."""
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine(),
        )
    return _SessionFactory
