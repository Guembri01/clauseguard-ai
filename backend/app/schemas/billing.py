"""Billing schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class UsageOut(BaseModel):
    """Current billing period usage summary."""

    org_id: uuid.UUID
    plan: str
    contract_count: int
    contract_quota: int
    analysis_runs_this_month: int
    voice_queries_this_month: int
    period_start: Optional[datetime]
    period_end: Optional[datetime]


class SubscribeRequest(BaseModel):
    """Request to create or update a Stripe subscription."""

    plan_name: str  # starter | professional | enterprise
    stripe_payment_method_id: str


class SubscriptionOut(BaseModel):
    """Subscription record representation."""

    id: uuid.UUID
    org_id: uuid.UUID
    stripe_subscription_id: str
    plan_name: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class InvoiceOut(BaseModel):
    """Invoice record representation."""

    id: uuid.UUID
    org_id: uuid.UUID
    stripe_invoice_id: str
    amount_cents: int
    currency: str
    status: str
    invoice_url: Optional[str]
    paid_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class InvoiceListOut(BaseModel):
    """Paginated invoice list."""

    items: List[InvoiceOut]
    total: int
