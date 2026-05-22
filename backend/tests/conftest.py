"""Pytest fixtures: test DB, async HTTP client, mock users."""
import os
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-ci-minimum-32-chars-ok!")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")


import uuid
from typing import AsyncGenerator

# Override DATABASE_URL before any app module is imported so database.py
# uses aiosqlite instead of asyncpg (which requires a running Postgres).

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.database import Base
from app.main import app
from app.models.organization import Organization
from app.models.user import User, UserRole

# Use SQLite in-memory for tests (asyncpg not available in test env without Postgres)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop_policy():
    """Use default asyncio event loop policy."""
    import asyncio
    return asyncio.DefaultEventLoopPolicy()


@pytest_asyncio.fixture(scope="function")
async def test_engine():
    """Create a per-test SQLite async engine with all tables."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a test database session scoped to each test function."""
    session_factory = async_sessionmaker(
        bind=test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@pytest_asyncio.fixture(scope="function")
async def test_org(db_session: AsyncSession) -> Organization:
    """Create and persist a test organisation."""
    org = Organization(
        name="Test Corp",
        domain="testcorp.com",
        plan="professional",
        jurisdiction_licenses={"GDPR": True, "HIPAA": True},
        contract_quota=100,
    )
    db_session.add(org)
    await db_session.flush()
    return org


@pytest_asyncio.fixture(scope="function")
async def test_user(db_session: AsyncSession, test_org: Organization) -> User:
    """Create and persist a test admin user."""
    user = User(
        org_id=test_org.id,
        email="admin@testcorp.com",
        hashed_password=hash_password("SecurePass1"),
        full_name="Test Admin",
        role=UserRole.ORG_ADMIN,
        mfa_enabled=False,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest_asyncio.fixture(scope="function")
async def test_reviewer(db_session: AsyncSession, test_org: Organization) -> User:
    """Create and persist a test reviewer user."""
    user = User(
        org_id=test_org.id,
        email="reviewer@testcorp.com",
        hashed_password=hash_password("SecurePass1"),
        full_name="Test Reviewer",
        role=UserRole.REVIEWER,
        mfa_enabled=False,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()
    return user


@pytest_asyncio.fixture(scope="function")
async def auth_headers(test_user: User) -> dict:
    """Return Authorization headers for the test admin user."""
    from app.core.security import create_access_token

    token = create_access_token(
        str(test_user.id),
        extra_claims={
            "org_id": str(test_user.org_id),
            "role": test_user.role.value,
        },
    )
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession, auth_headers: dict) -> AsyncGenerator[AsyncClient, None]:
    """Provide an authenticated async HTTP test client.

    Overrides the get_db dependency to use the test session.
    """
    from app.core.dependencies import get_db

    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        ac.headers.update(auth_headers)
        yield ac

    app.dependency_overrides.clear()
