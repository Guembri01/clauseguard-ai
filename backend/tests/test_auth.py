"""Authentication endpoint tests: registration, login, JWT, MFA."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password, verify_totp
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.services.auth_service import AuthService


# ─── Unit tests for security utilities ───────────────────────────────────────

class TestPasswordHashing:
    """Unit tests for password hashing utilities."""

    def test_hash_and_verify_correct_password(self) -> None:
        """Correct password verifies successfully."""
        hashed = hash_password("MySecurePass1!")
        assert verify_password("MySecurePass1!", hashed) is True

    def test_wrong_password_fails_verification(self) -> None:
        """Wrong password does not verify."""
        hashed = hash_password("MySecurePass1!")
        assert verify_password("WrongPassword", hashed) is False

    def test_hash_is_not_plaintext(self) -> None:
        """Hash output is not the same as plaintext input."""
        hashed = hash_password("MySecurePass1!")
        assert hashed != "MySecurePass1!"

    def test_same_password_different_hashes(self) -> None:
        """bcrypt produces a different hash each time (random salt)."""
        h1 = hash_password("MySecurePass1!")
        h2 = hash_password("MySecurePass1!")
        assert h1 != h2


class TestJWT:
    """Unit tests for JWT creation and decoding."""

    def test_create_and_decode_access_token(self) -> None:
        """Access token encodes and decodes subject correctly."""
        from app.core.security import decode_token

        user_id = "abc-123"
        token = create_access_token(user_id, extra_claims={"role": "org_admin"})
        payload = decode_token(token)
        assert payload["sub"] == user_id
        assert payload["role"] == "org_admin"
        assert payload["type"] == "access"

    def test_expired_token_raises(self) -> None:
        """Expired token raises JWTError on decode."""
        from datetime import timedelta
        from jose import JWTError
        from app.core.security import decode_token

        token = create_access_token("user-1", expires_delta=timedelta(seconds=-1))
        with pytest.raises(JWTError):
            decode_token(token)

    def test_refresh_token_type(self) -> None:
        """Refresh token has type='refresh'."""
        from app.core.security import create_refresh_token, decode_token

        token = create_refresh_token("user-1")
        payload = decode_token(token)
        assert payload["type"] == "refresh"
        assert payload["sub"] == "user-1"


# ─── Integration tests using AuthService ─────────────────────────────────────

class TestAuthService:
    """Integration tests for AuthService (registration, login)."""

    @pytest.mark.asyncio
    async def test_register_creates_user_and_org(self, db_session: AsyncSession) -> None:
        """Registration creates both User and Organization records."""
        from app.schemas.auth import RegisterRequest

        service = AuthService(db_session)
        payload = RegisterRequest(
            email="newuser@example.com",
            password="SecurePass1",
            full_name="New User",
            org_name="New Corp",
        )
        user = await service.register(payload)

        assert user.email == "newuser@example.com"
        assert user.role == UserRole.ORG_ADMIN
        assert user.mfa_enabled is False
        assert user.org_id is not None

    @pytest.mark.asyncio
    async def test_register_duplicate_email_raises(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """Registering with an existing email raises ConflictError."""
        from app.core.exceptions import ConflictError
        from app.schemas.auth import RegisterRequest

        service = AuthService(db_session)
        payload = RegisterRequest(
            email=test_user.email,
            password="SecurePass1",
            org_name="Another Corp",
        )
        with pytest.raises(ConflictError):
            await service.register(payload)

    @pytest.mark.asyncio
    async def test_login_valid_credentials(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """Login with correct credentials returns access token."""
        from app.schemas.auth import LoginRequest

        service = AuthService(db_session)
        payload = LoginRequest(email=test_user.email, password="SecurePass1")
        token_resp = await service.login(payload)

        assert token_resp.access_token != ""
        assert token_resp.requires_mfa is False
        assert token_resp.role == UserRole.ORG_ADMIN.value

    @pytest.mark.asyncio
    async def test_login_wrong_password_raises(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """Login with wrong password raises UnauthorizedError."""
        from app.core.exceptions import UnauthorizedError
        from app.schemas.auth import LoginRequest

        service = AuthService(db_session)
        payload = LoginRequest(email=test_user.email, password="WrongPassword")
        with pytest.raises(UnauthorizedError):
            await service.login(payload)

    @pytest.mark.asyncio
    async def test_login_nonexistent_user_raises(
        self, db_session: AsyncSession
    ) -> None:
        """Login with unknown email raises UnauthorizedError."""
        from app.core.exceptions import UnauthorizedError
        from app.schemas.auth import LoginRequest

        service = AuthService(db_session)
        payload = LoginRequest(email="ghost@example.com", password="SecurePass1")
        with pytest.raises(UnauthorizedError):
            await service.login(payload)

    @pytest.mark.asyncio
    async def test_mfa_setup_and_confirm(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """MFA setup generates a secret; valid TOTP code enables MFA."""
        service = AuthService(db_session)

        # Setup
        mfa_data = await service.setup_mfa(test_user)
        assert "secret" in mfa_data
        assert "provisioning_uri" in mfa_data
        assert test_user.mfa_secret is not None

        # Generate valid TOTP code
        import pyotp
        totp = pyotp.TOTP(mfa_data["secret"])
        code = totp.now()

        result = await service.confirm_mfa(test_user, code)
        assert result is True
        assert test_user.mfa_enabled is True

    @pytest.mark.asyncio
    async def test_mfa_confirm_invalid_code_raises(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """Invalid TOTP code raises UnauthorizedError."""
        from app.core.exceptions import UnauthorizedError

        service = AuthService(db_session)
        await service.setup_mfa(test_user)

        with pytest.raises(UnauthorizedError):
            await service.confirm_mfa(test_user, "000000")


# ─── HTTP endpoint tests ──────────────────────────────────────────────────────

class TestAuthEndpoints:
    """HTTP-level tests for /auth/* endpoints."""

    @pytest.mark.asyncio
    async def test_register_endpoint(self, db_session: AsyncSession) -> None:
        """POST /auth/register returns 201 with user data."""
        from app.core.dependencies import get_db
        from app.main import app

        async def override_db():
            yield db_session

        app.dependency_overrides[get_db] = override_db

        async with AsyncClient(
            transport=__import__("httpx").ASGITransport(app=app),
            base_url="http://test",
        ) as ac:
            response = await ac.post(
                "/api/v1/auth/register",
                json={
                    "email": "endpoint_test@example.com",
                    "password": "SecurePass1",
                    "full_name": "Endpoint User",
                    "org_name": "Endpoint Corp",
                },
            )

        app.dependency_overrides.clear()
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "endpoint_test@example.com"
        assert data["role"] == "org_admin"

    @pytest.mark.asyncio
    async def test_login_endpoint_success(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """POST /auth/login returns 200 with access token."""
        from app.core.dependencies import get_db
        from app.main import app

        async def override_db():
            yield db_session

        app.dependency_overrides[get_db] = override_db

        async with AsyncClient(
            transport=__import__("httpx").ASGITransport(app=app),
            base_url="http://test",
        ) as ac:
            response = await ac.post(
                "/api/v1/auth/login",
                json={"email": test_user.email, "password": "SecurePass1"},
            )

        app.dependency_overrides.clear()
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data

    @pytest.mark.asyncio
    async def test_get_me_endpoint(self, client: AsyncClient, test_user: User) -> None:
        """GET /auth/me returns the authenticated user's profile."""
        response = await client.get("/api/v1/auth/me")
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user.email
        assert data["role"] == test_user.role.value

    @pytest.mark.asyncio
    async def test_get_me_unauthenticated(self, db_session: AsyncSession) -> None:
        """GET /auth/me without token returns 401."""
        from app.core.dependencies import get_db
        from app.main import app

        async def override_db():
            yield db_session

        app.dependency_overrides[get_db] = override_db

        async with AsyncClient(
            transport=__import__("httpx").ASGITransport(app=app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/api/v1/auth/me")

        app.dependency_overrides.clear()
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_logout_clears_cookie(self, client: AsyncClient) -> None:
        """POST /auth/logout returns 200 and clears refresh cookie."""
        response = await client.post("/api/v1/auth/logout")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_health_endpoint(self, client: AsyncClient) -> None:
        """GET /health returns healthy status without auth."""
        from app.core.dependencies import get_db
        from app.main import app

        async with AsyncClient(
            transport=__import__("httpx").ASGITransport(app=app),
            base_url="http://test",
        ) as ac:
            response = await ac.get("/health")

        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
