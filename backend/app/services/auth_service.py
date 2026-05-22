"""Authentication service: registration, login, JWT, MFA, refresh tokens."""

from __future__ import annotations

import base64
import io
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional, Tuple

from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    verify_password,
    verify_totp,
)
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse

logger = logging.getLogger(__name__)


class AuthService:
    """Handles user registration, authentication, and token management."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def register(self, payload: RegisterRequest) -> User:
        """Register a new user and organisation.

        Creates the organisation first, then creates the user with the
        ORG_ADMIN role (first user of each org is an admin).

        Args:
            payload: Registration request data.

        Returns:
            Newly created User ORM object.

        Raises:
            ConflictError: If the email address is already registered.
        """
        # Check email uniqueness
        existing = await self.db.execute(select(User).where(User.email == payload.email))
        if existing.scalar_one_or_none():
            raise ConflictError(f"Email '{payload.email}' is already registered")

        # Create organisation
        org = Organization(
            name=payload.org_name,
            domain=payload.org_domain,
            plan="starter",
            jurisdiction_licenses={},
            contract_quota=10,
        )
        self.db.add(org)
        await self.db.flush()  # Get org.id

        # Create user
        user = User(
            org_id=org.id,
            email=payload.email,
            hashed_password=hash_password(payload.password),
            full_name=payload.full_name,
            role=UserRole.ORG_ADMIN,
            mfa_enabled=False,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)

        logger.info("Registered user %s in org %s", user.email, org.id)
        return user

    async def login(self, payload: LoginRequest) -> TokenResponse:
        """Authenticate a user with email/password and optional TOTP.

        Args:
            payload: Login credentials.

        Returns:
            Token pair (access + refresh) with metadata.

        Raises:
            UnauthorizedError: If credentials are invalid or MFA code is wrong.
        """
        result = await self.db.execute(select(User).where(User.email == payload.email))
        user = result.scalar_one_or_none()

        if not user or not verify_password(payload.password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedError("Account is disabled")

        # MFA check
        if user.mfa_enabled:
            if not payload.mfa_code:
                # Signal to frontend that MFA is required
                return TokenResponse(
                    access_token="",
                    expires_in=0,
                    requires_mfa=True,
                    user_id=str(user.id),
                    org_id=str(user.org_id),
                    role=user.role.value,
                )
            if not user.mfa_secret or not verify_totp(user.mfa_secret, payload.mfa_code):
                raise UnauthorizedError("Invalid MFA code")

        # Issue tokens
        extra = {"org_id": str(user.org_id), "role": user.role.value}
        access_token = create_access_token(str(user.id), extra_claims=extra)
        refresh_token = create_refresh_token(str(user.id))

        # Update last login
        user.last_login_at = datetime.now(timezone.utc)
        await self.db.flush()

        from app.config import settings
        return TokenResponse(
            access_token=access_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            requires_mfa=False,
            user_id=str(user.id),
            org_id=str(user.org_id),
            role=user.role.value,
        )

    async def refresh_access_token(self, refresh_token: str) -> str:
        """Issue a new access token from a valid refresh token.

        Args:
            refresh_token: The refresh JWT.

        Returns:
            New access token string.

        Raises:
            UnauthorizedError: If the refresh token is invalid or expired.
        """
        try:
            payload = decode_token(refresh_token)
        except JWTError as exc:
            raise UnauthorizedError("Invalid refresh token") from exc

        if payload.get("type") != "refresh":
            raise UnauthorizedError("Not a refresh token")

        user_id = payload.get("sub")
        result = await self.db.execute(select(User).where(User.id == uuid.UUID(user_id)))
        user = result.scalar_one_or_none()

        if not user or not user.is_active:
            raise UnauthorizedError("User not found or inactive")

        extra = {"org_id": str(user.org_id), "role": user.role.value}
        return create_access_token(str(user.id), extra_claims=extra)

    async def setup_mfa(self, user: User) -> dict:
        """Generate and store a TOTP secret for MFA enrollment.

        Args:
            user: The user enabling MFA.

        Returns:
            Dict with ``secret``, ``provisioning_uri``, ``qr_data_url``.
        """
        secret = generate_totp_secret()
        uri = get_totp_uri(secret, user.email)

        # Generate QR code as base64 data URL
        try:
            import qrcode  # type: ignore

            qr = qrcode.QRCode(box_size=6, border=2)
            qr.add_data(uri)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            qr_b64 = base64.b64encode(buf.getvalue()).decode()
            qr_data_url = f"data:image/png;base64,{qr_b64}"
        except ImportError:
            qr_data_url = f"data:text/plain;base64,{base64.b64encode(uri.encode()).decode()}"

        # Temporarily store secret (not enabled until verified)
        user.mfa_secret = secret
        await self.db.flush()

        return {"secret": secret, "provisioning_uri": uri, "qr_data_url": qr_data_url}

    async def confirm_mfa(self, user: User, code: str) -> bool:
        """Enable MFA after the user verifies the TOTP code.

        Args:
            user: The user confirming MFA.
            code: 6-digit TOTP code from the authenticator app.

        Returns:
            True if MFA was successfully enabled.

        Raises:
            UnauthorizedError: If the code is invalid.
        """
        if not user.mfa_secret or not verify_totp(user.mfa_secret, code):
            raise UnauthorizedError("Invalid MFA verification code")

        user.mfa_enabled = True
        await self.db.flush()
        logger.info("MFA enabled for user %s", user.id)
        return True
