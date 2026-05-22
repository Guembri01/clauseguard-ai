"""Authentication and user management schemas."""

from __future__ import annotations

import uuid
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """User registration payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: Optional[str] = Field(default=None, max_length=255)
    org_name: str = Field(min_length=2, max_length=255)
    org_domain: Optional[str] = Field(default=None, max_length=255)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        """Enforce minimum password complexity."""
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class LoginRequest(BaseModel):
    """User login payload."""

    email: EmailStr
    password: str = Field(min_length=1)
    mfa_code: Optional[str] = Field(default=None, min_length=6, max_length=6)


class TokenResponse(BaseModel):
    """JWT token pair returned after successful authentication."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    requires_mfa: bool = False
    user_id: str
    org_id: str
    role: str


class RefreshRequest(BaseModel):
    """Refresh token payload (sent via httpOnly cookie or body)."""

    refresh_token: Optional[str] = None


class MFASetupResponse(BaseModel):
    """TOTP setup response with QR code URI."""

    secret: str
    provisioning_uri: str
    qr_data_url: str


class MFAVerifyRequest(BaseModel):
    """TOTP verification payload."""

    code: str = Field(min_length=6, max_length=6)


class UserOut(BaseModel):
    """Public user representation."""

    id: uuid.UUID
    email: str
    full_name: Optional[str]
    role: str
    mfa_enabled: bool
    org_id: uuid.UUID
    is_active: bool

    model_config = {"from_attributes": True}


class ChangePasswordRequest(BaseModel):
    """Password change payload."""

    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)
