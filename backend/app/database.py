"""SQLAlchemy 2.0 async engine and session factory."""

from __future__ import annotations

import uuid as _uuid
from typing import AsyncGenerator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models.

    Auto-populates UUID primary keys and other columns with callable
    defaults **at Python object instantiation time** (before the first
    flush), so that FK references to not-yet-flushed objects work
    correctly in tests.
    """


@event.listens_for(Base, "init", propagate=True)
def _set_pk_defaults(target, args, kwargs):  # noqa: ANN001
    """Populate columns with callable defaults when an ORM instance is created.

    SQLAlchemy normally calls column defaults at INSERT time.  This hook
    calls them immediately so that a primary-key UUID is available before
    the first flush — allowing child objects to reference the parent
    instance's PK in the same session without an intermediate flush.
    """
    mapper = target.__class__.__mapper__
    for col_attr in mapper.column_attrs:
        col = col_attr.columns[0]
        if col.default is not None and col.default.is_callable:
            for attr in col_attr.key, col.key:
                if attr not in kwargs and getattr(target, attr, None) is None:
                    val = col.default.arg(None)  # callable receives context=None
                    setattr(target, attr, val)
                    break


# Create async engine — pool tuning only for PostgreSQL (SQLite ignores it)
_is_sqlite = settings.DATABASE_URL.startswith("sqlite")
_engine_kwargs: dict = {"echo": settings.DEBUG}
if not _is_sqlite:
    _engine_kwargs.update({"pool_size": 10, "max_overflow": 20, "pool_pre_ping": True, "pool_recycle": 3600})
engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

# Session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency that provides an async database session.

    Yields an AsyncSession and ensures it is closed after use.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def create_all_tables() -> None:
    """Create all tables defined by ORM models (used in tests)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_all_tables() -> None:
    """Drop all tables (used in tests)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
