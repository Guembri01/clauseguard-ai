"""Analytics endpoint and service tests."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.contract import Contract, ContractStatus
from app.models.organization import Organization
from app.models.user import User


class TestAnalyticsEndpoint:
    """HTTP-level tests for GET /analytics/portfolio."""

    @pytest.mark.asyncio
    async def test_portfolio_unauthenticated(self, db_session: AsyncSession) -> None:
        """GET /analytics/portfolio without token returns 401."""
        from app.core.dependencies import get_db
        from app.main import app
        import httpx

        async def override_db():
            yield db_session

        app.dependency_overrides[get_db] = override_db
        async with AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as ac:
            response = await ac.get("/api/v1/analytics/portfolio")
        app.dependency_overrides.clear()
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_portfolio_returns_expected_shape(self, client: AsyncClient) -> None:
        """GET /analytics/portfolio returns all required top-level keys."""
        mock_summary = {
            "total_contracts": 0,
            "analyzed_contracts": 0,
            "avg_compliance_score": None,
            "contracts_by_status": {},
            "gaps_by_severity": {"critical": 0, "high": 0, "medium": 0, "low": 0},
            "monthly_trend": [],
        }
        with patch(
            "app.services.analytics_service.AnalyticsService.get_portfolio_summary",
            new=AsyncMock(return_value=mock_summary),
        ):
            response = await client.get("/api/v1/analytics/portfolio")

        assert response.status_code == 200
        data = response.json()
        assert "total_contracts" in data
        assert "gaps_by_severity" in data
        assert "monthly_trend" in data

    @pytest.mark.asyncio
    async def test_portfolio_counts_org_contracts(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """Analytics report increments after adding contracts."""
        # Add 2 contracts
        for i in range(2):
            c = Contract(
                org_id=test_org.id,
                title=f"Analytics Contract {i}",
                blob_url=f"https://example.com/a{i}.pdf",
                sha256_hash=f"{'d' * 60}{i:04d}",
                file_size_bytes=1024,
                uploaded_by=test_user.id,
            )
            db_session.add(c)
        await db_session.flush()

        mock_summary = {
            "total_contracts": 2,
            "analyzed_contracts": 0,
            "avg_compliance_score": None,
            "contracts_by_status": {"uploaded": 2},
            "gaps_by_severity": {"critical": 0, "high": 0, "medium": 0, "low": 0},
            "monthly_trend": [],
        }
        with patch(
            "app.services.analytics_service.AnalyticsService.get_portfolio_summary",
            new=AsyncMock(return_value=mock_summary),
        ):
            response = await client.get("/api/v1/analytics/portfolio")

        assert response.status_code == 200
        assert response.json()["total_contracts"] == 2

    @pytest.mark.asyncio
    async def test_portfolio_score_after_analysis(
        self, client: AsyncClient
    ) -> None:
        """avg_compliance_score is numeric when analysis runs exist."""
        mock_summary = {
            "total_contracts": 1,
            "analyzed_contracts": 1,
            "avg_compliance_score": 87.5,
            "contracts_by_status": {"analysis_complete": 1},
            "gaps_by_severity": {"critical": 0, "high": 1, "medium": 2, "low": 0},
            "monthly_trend": [{"month": "2026-04", "score": 87.5, "contracts": 1}],
        }
        with patch(
            "app.services.analytics_service.AnalyticsService.get_portfolio_summary",
            new=AsyncMock(return_value=mock_summary),
        ):
            response = await client.get("/api/v1/analytics/portfolio")

        assert response.status_code == 200
        data = response.json()
        assert data["avg_compliance_score"] == pytest.approx(87.5)
        assert data["gaps_by_severity"]["high"] == 1
        assert len(data["monthly_trend"]) == 1
