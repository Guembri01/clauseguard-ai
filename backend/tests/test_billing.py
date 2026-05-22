"""Billing service and endpoint tests."""

from __future__ import annotations

import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import Subscription, SubscriptionStatus
from app.models.organization import Organization
from app.models.user import User
from app.services.billing_service import BillingService


class TestBillingService:
    """Unit tests for BillingService."""

    @pytest.mark.asyncio
    async def test_get_usage_returns_correct_shape(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """get_usage returns all expected keys."""
        service = BillingService(db_session)
        usage = await service.get_usage(test_org.id)

        assert "org_id" in usage
        assert "plan" in usage
        assert "contract_count" in usage
        assert "contract_quota" in usage
        assert usage["plan"] == "professional"
        assert usage["contract_count"] == 0

    @pytest.mark.asyncio
    async def test_get_usage_quota_reflects_org(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """get_usage.contract_quota matches the org's current quota."""
        test_org.contract_quota = 42
        await db_session.flush()

        service = BillingService(db_session)
        usage = await service.get_usage(test_org.id)
        assert usage["contract_quota"] == 42

    @pytest.mark.asyncio
    async def test_create_subscription_no_stripe_key(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """create_subscription without Stripe key updates plan locally."""
        with patch("app.services.billing_service.settings") as mock_settings:
            mock_settings.STRIPE_SECRET_KEY = ""
            service = BillingService(db_session)
            result = await service.create_subscription(
                org_id=test_org.id,
                plan_name="professional",
            )

        assert result["plan"] == "professional"
        assert result["status"] == "active"
        # Plan and quota should be updated on org
        await db_session.refresh(test_org)
        assert test_org.plan == "professional"
        assert test_org.contract_quota == 100

    @pytest.mark.asyncio
    async def test_create_subscription_unknown_plan_raises(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """create_subscription with unknown plan raises ValueError."""
        service = BillingService(db_session)
        with pytest.raises(ValueError, match="Unknown plan"):
            await service.create_subscription(
                org_id=test_org.id,
                plan_name="ultra_mega_plan",
            )

    @pytest.mark.asyncio
    async def test_handle_invoice_paid_creates_invoice(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """_handle_invoice_paid creates an Invoice record."""
        from app.models.billing import Invoice

        # Seed a subscription
        sub = Subscription(
            org_id=test_org.id,
            stripe_subscription_id="sub_test_001",
            stripe_customer_id="cus_test_001",
            plan_name="professional",
            status=SubscriptionStatus.ACTIVE,
        )
        db_session.add(sub)
        await db_session.flush()

        service = BillingService(db_session)
        invoice_data = {
            "id": "in_test_001",
            "customer": "cus_test_001",
            "amount_paid": 4900,
            "currency": "usd",
            "hosted_invoice_url": "https://stripe.com/invoice/in_test_001",
        }
        await service._handle_invoice_paid(invoice_data)

        from sqlalchemy import select
        result = await db_session.execute(
            select(Invoice).where(Invoice.stripe_invoice_id == "in_test_001")
        )
        invoice = result.scalar_one_or_none()
        assert invoice is not None
        assert invoice.amount_cents == 4900
        assert invoice.currency == "usd"
        assert invoice.status == "paid"

    @pytest.mark.asyncio
    async def test_handle_subscription_canceled(
        self, db_session: AsyncSession, test_org: Organization
    ) -> None:
        """_handle_subscription_canceled marks subscription as CANCELED."""
        sub = Subscription(
            org_id=test_org.id,
            stripe_subscription_id="sub_cancel_001",
            stripe_customer_id="cus_cancel_001",
            plan_name="professional",
            status=SubscriptionStatus.ACTIVE,
        )
        db_session.add(sub)
        await db_session.flush()

        service = BillingService(db_session)
        await service._handle_subscription_canceled({"id": "sub_cancel_001"})

        await db_session.refresh(sub)
        assert sub.status == SubscriptionStatus.CANCELED


class TestBillingEndpoints:
    """HTTP-level tests for /billing/* endpoints."""

    @pytest.mark.asyncio
    async def test_get_usage(self, client: AsyncClient) -> None:
        """GET /billing/usage returns 200 with usage data."""
        response = await client.get("/api/v1/billing/usage")
        assert response.status_code == 200
        data = response.json()
        assert "plan" in data
        assert "contract_count" in data
        assert "contract_quota" in data

    @pytest.mark.asyncio
    async def test_subscribe_dev_mode(self, client: AsyncClient) -> None:
        """POST /billing/subscribe succeeds without Stripe key (dev mode)."""
        with patch("app.services.billing_service.settings") as mock_settings:
            mock_settings.STRIPE_SECRET_KEY = ""
            response = await client.post(
                "/api/v1/billing/subscribe",
                json={"plan_name": "professional"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["plan"] == "professional"
        assert data["status"] == "active"

    @pytest.mark.asyncio
    async def test_subscribe_invalid_plan(self, client: AsyncClient) -> None:
        """POST /billing/subscribe with invalid plan returns 422."""
        response = await client.post(
            "/api/v1/billing/subscribe",
            json={"plan_name": "free_forever"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_subscribe_enterprise_plan(self, client: AsyncClient) -> None:
        """POST /billing/subscribe accepts enterprise plan."""
        with patch("app.services.billing_service.settings") as mock_settings:
            mock_settings.STRIPE_SECRET_KEY = ""
            response = await client.post(
                "/api/v1/billing/subscribe",
                json={"plan_name": "enterprise"},
            )
        assert response.status_code == 200
        assert response.json()["plan"] == "enterprise"

    @pytest.mark.asyncio
    async def test_webhook_invalid_signature(self, client: AsyncClient) -> None:
        """POST /billing/webhooks/stripe with bad signature returns 400."""
        import stripe

        with patch.object(
            stripe.Webhook,
            "construct_event",
            side_effect=stripe.error.SignatureVerificationError("bad sig", "sig"),
        ):
            response = await client.post(
                "/api/v1/billing/webhooks/stripe",
                content=b'{"type": "invoice.payment_succeeded"}',
                headers={"stripe-signature": "invalid"},
            )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_usage_unauthenticated(self, db_session: AsyncSession) -> None:
        """GET /billing/usage without auth returns 401."""
        from app.core.dependencies import get_db
        from app.main import app
        import httpx

        async def override_db():
            yield db_session

        app.dependency_overrides[get_db] = override_db
        async with AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as ac:
            response = await ac.get("/api/v1/billing/usage")
        app.dependency_overrides.clear()
        assert response.status_code == 401
