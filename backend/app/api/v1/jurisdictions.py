"""Jurisdictions API endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.jurisdiction import (
    JurisdictionListOut,
    JurisdictionOut,
    JurisdictionRuleListOut,
)
from app.services.jurisdiction_service import JurisdictionService

router = APIRouter()


@router.get("", response_model=JurisdictionListOut)
async def list_jurisdictions(
    active_only: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JurisdictionListOut:
    """List available compliance jurisdictions with rule counts."""
    service = JurisdictionService(db)
    items, total = await service.list_jurisdictions(active_only=active_only)
    return JurisdictionListOut(items=[JurisdictionOut(**item) for item in items], total=total)


@router.get("/{jurisdiction_id}", response_model=JurisdictionOut)
async def get_jurisdiction(
    jurisdiction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JurisdictionOut:
    """Retrieve a single jurisdiction by ID."""
    service = JurisdictionService(db)
    return await service.get_jurisdiction(jurisdiction_id)


@router.get("/{jurisdiction_id}/rules", response_model=JurisdictionRuleListOut)
async def get_jurisdiction_rules(
    jurisdiction_id: uuid.UUID,
    clause_type: Optional[str] = Query(default=None),
    mandatory_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JurisdictionRuleListOut:
    """Retrieve compliance rules for a jurisdiction.

    Optionally filter by clause_type and/or mandatory status.
    """
    service = JurisdictionService(db)
    rules, total = await service.get_rules(
        jurisdiction_id=jurisdiction_id,
        clause_type=clause_type,
        mandatory_only=mandatory_only,
    )
    jurisdiction = await service.get_jurisdiction(jurisdiction_id)
    return JurisdictionRuleListOut(
        items=rules, jurisdiction=jurisdiction, total=total
    )
