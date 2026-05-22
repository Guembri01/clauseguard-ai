"""FastAPI dependency injection: current user, role enforcement, DB session."""

from __future__ import annotations
from datetime import timezone

import uuid
from typing import AsyncGenerator, Optional

from fastapi import Depends, Header, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token, hash_api_key
from app.database import AsyncSessionLocal
from app.models.user import APIKey, User, UserRole

_bearer = HTTPBearer(auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Provide an async DB session for request-scoped operations."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def _get_user_from_token(
    credentials: Optional[HTTPAuthorizationCredentials],
    db: AsyncSession,
) -> User:
    """Decode JWT and load the User from DB.

    Raises:
        UnauthorizedError: If token is missing, invalid, or user not found.
    """
    if not credentials:
        raise UnauthorizedError("Missing authentication credentials")

    try:
        payload = decode_token(credentials.credentials)
    except JWTError as exc:
        raise UnauthorizedError("Invalid or expired token") from exc

    if payload.get("type") != "access":
        raise UnauthorizedError("Token is not an access token")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Token missing subject claim")

    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise UnauthorizedError("User not found or inactive")

    return user


async def _get_user_from_api_key(
    x_api_key: str,
    db: AsyncSession,
) -> User:
    """Validate an API key and load the associated User.

    Raises:
        UnauthorizedError: If the key is invalid or inactive.
    """
    key_hash = hash_api_key(x_api_key)
    result = await db.execute(
        select(APIKey).where(APIKey.key_hash == key_hash, APIKey.is_active.is_(True))
    )
    api_key_obj = result.scalar_one_or_none()

    if not api_key_obj:
        raise UnauthorizedError("Invalid API key")

    # Update last_used_at
    from datetime import datetime, timezone
    api_key_obj.last_used_at = datetime.now(timezone.utc)
    await db.flush()

    result2 = await db.execute(select(User).where(User.id == api_key_obj.user_id))
    user = result2.scalar_one_or_none()

    if not user or not user.is_active:
        raise UnauthorizedError("API key owner not found or inactive")

    return user


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Resolve the authenticated user from JWT or API key.

    Tries JWT bearer token first; falls back to X-API-Key header.
    """
    if x_api_key:
        return await _get_user_from_api_key(x_api_key, db)
    return await _get_user_from_token(credentials, db)


def require_role(*allowed_roles: UserRole):
    """Return a dependency that enforces one of the allowed roles.

    Usage::

        @router.get("/admin", dependencies=[Depends(require_role(UserRole.ORG_ADMIN))])
    """

    async def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise ForbiddenError(
                f"Role '{user.role}' not allowed. Required: "
                + ", ".join(r.value for r in allowed_roles)
            )
        return user

    return _check
