"""Authentication API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MFASetupResponse,
    MFAVerifyRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/register", response_model=UserOut, status_code=201)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Register a new user and organisation.

    Creates the organisation and the first user as ORG_ADMIN.
    """
    service = AuthService(db)
    return await service.register(payload)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate with email/password and optional TOTP MFA.

    On success, sets a httpOnly refresh token cookie and returns
    the access token in the response body.
    """
    service = AuthService(db)
    token_resp = await service.login(payload)

    if not token_resp.requires_mfa and token_resp.access_token:
        # Issue refresh token as httpOnly cookie
        from app.core.security import create_refresh_token
        from app.config import settings

        refresh = create_refresh_token(token_resp.user_id)
        response.set_cookie(
            key="refresh_token",
            value=refresh,
            httponly=True,
            secure=not settings.DEBUG,
            samesite="lax",
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        )

    return token_resp


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    response: Response,
    db: AsyncSession = Depends(get_db),
    refresh_token_cookie: str | None = Cookie(default=None, alias="refresh_token"),
) -> dict:
    """Exchange a refresh token for a new access token.

    Reads the refresh token from the httpOnly cookie.
    """
    from app.core.exceptions import UnauthorizedError

    if not refresh_token_cookie:
        raise UnauthorizedError("Refresh token missing")

    service = AuthService(db)
    new_access = await service.refresh_access_token(refresh_token_cookie)
    from app.config import settings

    return {
        "access_token": new_access,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "requires_mfa": False,
        "user_id": "",
        "org_id": "",
        "role": "",
    }


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)) -> User:
    """Return the currently authenticated user's profile."""
    return current_user


@router.post("/mfa/setup", response_model=MFASetupResponse)
async def mfa_setup(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Initiate MFA setup — generates TOTP secret and QR code."""
    service = AuthService(db)
    return await service.setup_mfa(current_user)


@router.post("/mfa/verify")
async def mfa_verify(
    payload: MFAVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Confirm TOTP code and enable MFA on the account."""
    service = AuthService(db)
    await service.confirm_mfa(current_user, payload.code)
    return {"message": "MFA enabled successfully"}


@router.post("/logout")
async def logout(response: Response) -> dict:
    """Clear the refresh token cookie to log out."""
    response.delete_cookie("refresh_token")
    return {"message": "Logged out successfully"}
