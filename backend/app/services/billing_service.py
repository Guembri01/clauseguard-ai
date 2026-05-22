"""Stripe billing lifecycle and usage tracking service."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List

import stripe
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.billing import Invoice, Subscription, SubscriptionStatus
from app.models.contract import Contract
from app.models.organization import Organization

logger = logging.getLogger(__name__)

stripe.api_key = settings.STRIPE_SECRET_KEY

PLAN_LIMITS = {
    "starter": {"contract_quota": 10, "jurisdiction_count": 2},
    "professional": {"contract_quota": 100, "jurisdiction_count": 10},
    "enterprise": {"contract_quota": 10000, "jurisdiction_count": 999},
}

# Stripe price IDs per plan — override in production via environment variables
PLAN_PRICE_IDS: Dict[str, str] = {
    "professional": getattr(settings, "STRIPE_PRICE_PROFESSIONAL", "price_professional_placeholder"),
    "enterprise": getattr(settings, "STRIPE_PRICE_ENTERPRISE", "price_enterprise_placeholder"),
}


class BillingService:
    """Manages Stripe subscriptions, invoices, and usage metering."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def get_usage(self, org_id: uuid.UUID) -> Dict[str, Any]:
        """Return current billing period usage summary for an organisation.

        Args:
            org_id: Organisation UUID.

        Returns:
            Usage summary dictionary.
        """
        org_result = await self.db.execute(
            select(Organization).where(Organization.id == org_id)
        )
        org = org_result.scalar_one_or_none()

        contract_count = (
            await self.db.execute(
                select(func.count(Contract.id)).where(
                    Contract.org_id == org_id, Contract.is_deleted.is_(False)
                )
            )
        ).scalar_one()

        sub_result = await self.db.execute(
            select(Subscription).where(
                Subscription.org_id == org_id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
        )
        subscription = sub_result.scalar_one_or_none()

        return {
            "org_id": str(org_id),
            "plan": org.plan if org else "starter",
            "contract_count": contract_count,
            "contract_quota": org.contract_quota if org else 10,
            "analysis_runs_this_month": 0,  # Extended in production
            "voice_queries_this_month": 0,
            "period_start": subscription.current_period_start if subscription else None,
            "period_end": subscription.current_period_end if subscription else None,
        }

    async def create_subscription(
        self,
        org_id: uuid.UUID,
        plan_name: str,
        payment_method_id: str | None = None,
        user_email: str | None = None,
    ) -> Dict[str, Any]:
        """Create or upgrade a Stripe subscription for an organisation.

        When Stripe is not configured (no STRIPE_SECRET_KEY), the plan is
        updated locally so the development workflow still works end-to-end.

        Args:
            org_id: Organisation UUID.
            plan_name: Target plan name ("professional" | "enterprise").
            payment_method_id: Stripe PaymentMethod ID to attach (optional).
            user_email: Admin email used when creating the Stripe customer.

        Returns:
            Subscription summary dict.

        Raises:
            ValueError: If plan_name is unknown.
        """
        if plan_name not in PLAN_LIMITS:
            raise ValueError(f"Unknown plan: {plan_name!r}")

        org_result = await self.db.execute(
            select(Organization).where(Organization.id == org_id)
        )
        org = org_result.scalar_one_or_none()
        if not org:
            raise ValueError("Organisation not found")

        plan_limits = PLAN_LIMITS[plan_name]

        # ── Dev/test mode: no Stripe key configured ───────────────────────
        if not settings.STRIPE_SECRET_KEY:
            org.plan = plan_name
            org.contract_quota = plan_limits["contract_quota"]
            await self.db.flush()
            logger.info(
                "Stripe not configured — plan updated locally for org %s → %s",
                org_id, plan_name,
            )
            return {
                "plan": plan_name,
                "status": "active",
                "subscription_id": None,
                "message": "Plan updated (Stripe not configured in this environment)",
            }

        # ── Production Stripe flow ────────────────────────────────────────
        # 1. Find existing subscription / customer
        sub_result = await self.db.execute(
            select(Subscription).where(
                Subscription.org_id == org_id,
                Subscription.status.in_([SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIALING]),
            )
        )
        existing_sub = sub_result.scalar_one_or_none()

        if existing_sub and existing_sub.stripe_customer_id:
            customer_id = existing_sub.stripe_customer_id
        else:
            customer = stripe.Customer.create(
                email=user_email or "",
                metadata={"org_id": str(org_id), "org_name": org.name},
            )
            customer_id = customer.id

        # 2. Attach payment method if supplied
        if payment_method_id:
            stripe.PaymentMethod.attach(payment_method_id, customer=customer_id)
            stripe.Customer.modify(
                customer_id,
                invoice_settings={"default_payment_method": payment_method_id},
            )

        # 3. Get price ID
        price_id = PLAN_PRICE_IDS.get(plan_name)
        if not price_id or "placeholder" in price_id:
            logger.warning("No real Stripe price ID configured for plan %r", plan_name)

        # 4. Create Stripe subscription
        stripe_sub = stripe.Subscription.create(
            customer=customer_id,
            items=[{"price": price_id}],
            expand=["latest_invoice.payment_intent"],
            metadata={"org_id": str(org_id), "plan": plan_name},
        )

        # 5. Upsert local Subscription record
        if existing_sub:
            existing_sub.stripe_subscription_id = stripe_sub.id
            existing_sub.stripe_customer_id = customer_id
            existing_sub.plan_name = plan_name
            existing_sub.status = SubscriptionStatus(stripe_sub.status)
        else:
            new_sub = Subscription(
                org_id=org_id,
                stripe_subscription_id=stripe_sub.id,
                stripe_customer_id=customer_id,
                plan_name=plan_name,
                status=SubscriptionStatus(stripe_sub.status),
            )
            self.db.add(new_sub)

        # 6. Update org plan & quota
        org.plan = plan_name
        org.contract_quota = plan_limits["contract_quota"]
        await self.db.flush()

        logger.info("Subscription created for org %s → plan=%s", org_id, plan_name)
        return {
            "subscription_id": stripe_sub.id,
            "customer_id": customer_id,
            "plan": plan_name,
            "status": stripe_sub.status,
        }

    async def handle_stripe_webhook(self, payload: bytes, sig_header: str) -> Dict[str, Any]:
        """Process an inbound Stripe webhook event.

        Args:
            payload: Raw webhook request body.
            sig_header: Stripe-Signature header value.

        Returns:
            Processing result summary.
        """
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        except stripe.error.SignatureVerificationError as exc:
            logger.warning("Invalid Stripe webhook signature: %s", exc)
            raise ValueError("Invalid webhook signature") from exc

        event_type = event["type"]
        logger.info("Processing Stripe webhook: %s", event_type)

        if event_type == "customer.subscription.updated":
            await self._handle_subscription_updated(event["data"]["object"])
        elif event_type == "invoice.payment_succeeded":
            await self._handle_invoice_paid(event["data"]["object"])
        elif event_type == "customer.subscription.deleted":
            await self._handle_subscription_canceled(event["data"]["object"])

        return {"received": True, "event_type": event_type}

    async def _handle_subscription_updated(self, sub_data: Dict[str, Any]) -> None:
        """Update local subscription record from Stripe data."""
        result = await self.db.execute(
            select(Subscription).where(
                Subscription.stripe_subscription_id == sub_data["id"]
            )
        )
        sub = result.scalar_one_or_none()
        if sub:
            sub.status = sub_data["status"]
            await self.db.flush()

    async def _handle_invoice_paid(self, invoice_data: Dict[str, Any]) -> None:
        """Record a paid invoice."""
        # Find org by stripe customer ID
        result = await self.db.execute(
            select(Subscription).where(
                Subscription.stripe_customer_id == invoice_data.get("customer")
            )
        )
        sub = result.scalar_one_or_none()
        if not sub:
            return

        invoice = Invoice(
            org_id=sub.org_id,
            stripe_invoice_id=invoice_data["id"],
            amount_cents=invoice_data.get("amount_paid", 0),
            currency=invoice_data.get("currency", "usd"),
            status="paid",
            invoice_url=invoice_data.get("hosted_invoice_url"),
        )
        self.db.add(invoice)
        await self.db.flush()

    async def _handle_subscription_canceled(self, sub_data: Dict[str, Any]) -> None:
        """Mark subscription as canceled."""
        result = await self.db.execute(
            select(Subscription).where(
                Subscription.stripe_subscription_id == sub_data["id"]
            )
        )
        sub = result.scalar_one_or_none()
        if sub:
            sub.status = SubscriptionStatus.CANCELED
            await self.db.flush()

