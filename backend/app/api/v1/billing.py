"""Billing API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from sqlalchemy import select

from app.core.dependencies import get_current_user, get_db
from app.models.billing import Invoice
from app.models.user import User
from app.schemas.billing import UsageOut
from app.services.billing_service import BillingService

router = APIRouter()


class SubscribeRequest(BaseModel):
    """Stripe subscription creation payload."""

    plan_name: str = Field(pattern="^(professional|enterprise)$")
    payment_method_id: Optional[str] = Field(default=None, description="Stripe PaymentMethod ID")


@router.get("/usage", response_model=UsageOut)
async def get_usage(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UsageOut:
    """Return the current billing period usage summary."""
    service = BillingService(db)
    usage = await service.get_usage(current_user.org_id)
    return UsageOut(**usage)


@router.get("/invoices")
async def list_invoices(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return invoice list for the current organisation."""
    result = await db.execute(
        select(Invoice)
        .where(Invoice.org_id == current_user.org_id)
        .order_by(Invoice.created_at.desc())
        .limit(50)
    )
    invoices = result.scalars().all()
    items = [
        {
            "id": str(inv.id),
            "amount_cents": inv.amount_cents,
            "currency": inv.currency,
            "status": inv.status,
            "period_start": inv.created_at.isoformat() if inv.created_at else None,
            "period_end": inv.paid_at.isoformat() if inv.paid_at else None,
            "pdf_url": inv.invoice_url,
        }
        for inv in invoices
    ]
    return {"items": items}


@router.post("/subscribe", status_code=200)
async def subscribe(
    payload: SubscribeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Create or upgrade a Stripe subscription for the organisation.

    In development (no STRIPE_SECRET_KEY configured), the plan is updated
    locally without calling Stripe. In production, creates a real subscription.
    """
    service = BillingService(db)
    try:
        result = await service.create_subscription(
            org_id=current_user.org_id,
            plan_name=payload.plan_name,
            payment_method_id=payload.payment_method_id,
            user_email=current_user.email,
        )
        await db.commit()
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Stripe error: {exc}")


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(alias="stripe-signature"),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Handle inbound Stripe webhook events (payment, subscription lifecycle)."""
    payload = await request.body()
    service = BillingService(db)
    try:
        result = await service.handle_stripe_webhook(payload, stripe_signature)
        await db.commit()
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
