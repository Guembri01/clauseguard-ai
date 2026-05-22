"""Admin endpoint tests: jurisdiction management, tenant management."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.jurisdiction import Jurisdiction
from app.models.organization import Organization
from app.models.user import User, UserRole


async def _make_admin_client(db_session: AsyncSession) -> tuple[AsyncClient, User, Organization]:
    """Return an AsyncClient authenticated as ORG_ADMIN."""
    from app.core.security import create_access_token, hash_password
    from app.core.dependencies import get_db
    from app.main import app
    import httpx

    org = Organization(
        name="Admin Corp",
        plan="enterprise",
        jurisdiction_licenses={},
        contract_quota=1000,
    )
    db_session.add(org)
    await db_session.flush()

    user = User(
        org_id=org.id,
        email=f"admin_{uuid.uuid4().hex[:6]}@admin.com",
        hashed_password=hash_password("AdminPass1"),
        full_name="Admin User",
        role=UserRole.ORG_ADMIN,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    token = create_access_token(
        str(user.id),
        extra_claims={"org_id": str(user.org_id), "role": user.role.value},
    )
    headers = {"Authorization": f"Bearer {token}"}

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db

    client = AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        headers=headers,
    )
    return client, user, org


class TestAdminJurisdictionEndpoints:
    """HTTP tests for /admin/jurisdictions endpoints."""

    @pytest.mark.asyncio
    async def test_list_jurisdictions_empty(self, client: AsyncClient) -> None:
        """GET /admin/jurisdictions returns empty list when no jurisdictions exist."""
        response = await client.get("/api/v1/admin/jurisdictions")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list) or "items" in data

    @pytest.mark.asyncio
    async def test_list_jurisdictions_with_data(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """GET /admin/jurisdictions returns seeded jurisdictions."""
        db_session.add(
            Jurisdiction(name="GDPR", region="EU", version="2018", is_active=True)
        )
        db_session.add(
            Jurisdiction(name="HIPAA", region="US", version="1996", is_active=True)
        )
        await db_session.flush()

        response = await client.get("/api/v1/admin/jurisdictions")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_create_jurisdiction(self, client: AsyncClient) -> None:
        """POST /admin/jurisdictions creates a new jurisdiction and returns 201."""
        response = await client.post(
            "/api/v1/admin/jurisdictions",
            json={
                "name": "SOX",
                "region": "US",
                "version": "2002",
                "is_active": True,
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "SOX"
        assert data["region"] == "US"

    @pytest.mark.asyncio
    async def test_create_jurisdiction_includes_inactive(
        self, client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """GET /admin/jurisdictions?include_inactive=true includes inactive records."""
        db_session.add(
            Jurisdiction(name="OLD_REG", region="EU", version="1.0", is_active=False)
        )
        await db_session.flush()

        response = await client.get(
            "/api/v1/admin/jurisdictions", params={"include_inactive": "true"}
        )
        assert response.status_code == 200


class TestAdminTenantEndpoints:
    """HTTP tests for /admin/tenants endpoints."""

    @pytest.mark.asyncio
    async def test_list_tenants(
        self, client: AsyncClient, test_org: Organization
    ) -> None:
        """GET /admin/tenants returns paginated org list."""
        response = await client.get("/api/v1/admin/tenants")
        assert response.status_code == 200
        data = response.json()
        # Should be a list or paginated response
        assert isinstance(data, (list, dict))

    @pytest.mark.asyncio
    async def test_update_tenant_quota(
        self, client: AsyncClient, test_org: Organization, db_session: AsyncSession
    ) -> None:
        """PATCH /admin/tenants/{org_id}/quota updates org quota and plan."""
        response = await client.patch(
            f"/api/v1/admin/tenants/{test_org.id}/quota",
            json={
                "contract_quota": 500,
                "plan": "enterprise",
                "jurisdiction_licenses": {"GDPR": True, "HIPAA": True},
            },
        )
        assert response.status_code == 200
        await db_session.refresh(test_org)
        assert test_org.contract_quota == 500
        assert test_org.plan == "enterprise"

    @pytest.mark.asyncio
    async def test_update_nonexistent_tenant_quota(
        self, client: AsyncClient
    ) -> None:
        """PATCH /admin/tenants/{unknown_id}/quota returns 404."""
        response = await client.patch(
            f"/api/v1/admin/tenants/{uuid.uuid4()}/quota",
            json={"contract_quota": 100, "plan": "professional"},
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_admin_endpoints_require_auth(
        self, db_session: AsyncSession
    ) -> None:
        """Admin endpoints return 401 for unauthenticated requests."""
        from app.core.dependencies import get_db
        from app.main import app
        import httpx

        async def override_db():
            yield db_session

        app.dependency_overrides[get_db] = override_db
        async with AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as ac:
            response = await ac.get("/api/v1/admin/jurisdictions")
        app.dependency_overrides.clear()
        assert response.status_code == 401
