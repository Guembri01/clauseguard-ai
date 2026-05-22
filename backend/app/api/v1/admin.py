"""Admin API endpoints (platform admin only)."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.jurisdiction import Jurisdiction, JurisdictionRule
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.schemas.jurisdiction import JurisdictionOut, JurisdictionRuleOut
from app.services.jurisdiction_service import JurisdictionService

router = APIRouter()

_admin_dep = require_role(UserRole.ORG_ADMIN)


@router.get("/jurisdictions")
async def admin_list_jurisdictions(
    include_inactive: bool = Query(default=False),
    _: User = Depends(_admin_dep),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """List all jurisdictions with rule counts (admin view, optionally includes inactive).

    Returns the same shape as the public ``/jurisdictions`` endpoint
    (``{items: [...], total: N}``) so the Admin Jurisdiction Library page
    and the public jurisdiction picker share one data contract.
    """
    service = JurisdictionService(db)
    items, total = await service.list_jurisdictions(active_only=not include_inactive)
    return {"items": items, "total": total}


@router.post("/jurisdictions", response_model=JurisdictionOut, status_code=201)
async def create_jurisdiction(
    payload: dict = Body(...),
    _: User = Depends(_admin_dep),
    db: AsyncSession = Depends(get_db),
) -> Jurisdiction:
    """Create a new jurisdiction (admin only)."""
    from datetime import date

    j = Jurisdiction(
        name=payload["name"],
        code=payload.get("code", ""),
        region=payload.get("region", ""),
        version=payload.get("version", "1.0"),
        effective_date=date.fromisoformat(payload["effective_date"]) if payload.get("effective_date") else None,
        description=payload.get("description"),
        is_active=payload.get("is_active", True),
    )
    db.add(j)
    await db.flush()
    await db.refresh(j)
    return j


class JurisdictionPatchRequest(BaseModel):
    is_active: bool | None = None


@router.patch("/jurisdictions/{jurisdiction_id}", tags=["Admin"])
async def patch_jurisdiction(
    jurisdiction_id: uuid.UUID,
    body: JurisdictionPatchRequest,
    _: User = Depends(_admin_dep),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Toggle jurisdiction active status."""
    from app.services.jurisdiction_service import JurisdictionService

    service = JurisdictionService(db)
    if body.is_active is not None:
        return await service.toggle_active(jurisdiction_id, body.is_active)
    return {"detail": "No changes"}


@router.get("/tenants")
async def list_tenants(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(_admin_dep),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """List all organisations (platform-level admin view)."""
    from sqlalchemy import func as sql_func
    from app.models.contract import Contract
    from app.models.user import User as UserModel

    count_result = await db.execute(select(sql_func.count(Organization.id)))
    total = count_result.scalar_one()

    result = await db.execute(
        select(Organization)
        .order_by(Organization.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    orgs = result.scalars().all()

    # Batch-load contract and user counts per org
    org_ids = [o.id for o in orgs]
    contract_counts: dict = {}
    user_counts: dict = {}

    if org_ids:
        cc_result = await db.execute(
            select(Contract.org_id, sql_func.count(Contract.id))
            .where(Contract.org_id.in_(org_ids), Contract.is_deleted.is_(False))
            .group_by(Contract.org_id)
        )
        contract_counts = {row[0]: row[1] for row in cc_result}

        uc_result = await db.execute(
            select(UserModel.org_id, sql_func.count(UserModel.id))
            .where(UserModel.org_id.in_(org_ids))
            .group_by(UserModel.org_id)
        )
        user_counts = {row[0]: row[1] for row in uc_result}

    items = [
        {
            "id": str(o.id),
            "name": o.name,
            "domain": o.domain or "",
            "plan": o.plan,
            "contract_quota": o.contract_quota,
            "contract_count": contract_counts.get(o.id, 0),
            "user_count": user_counts.get(o.id, 0),
            "is_active": o.is_active,
            "created_at": o.created_at.isoformat() if o.created_at else None,
        }
        for o in orgs
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.patch("/tenants/{org_id}/quota")
async def update_quota(
    org_id: uuid.UUID,
    payload: dict,
    _: User = Depends(_admin_dep),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Update an organisation's contract quota and licensed jurisdictions."""
    from app.core.exceptions import NotFoundError

    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization", str(org_id))

    if "contract_quota" in payload:
        org.contract_quota = int(payload["contract_quota"])
    if "jurisdiction_licenses" in payload:
        org.jurisdiction_licenses = payload["jurisdiction_licenses"]
    if "plan" in payload:
        org.plan = payload["plan"]

    await db.flush()
    return {"org_id": str(org_id), "contract_quota": org.contract_quota, "plan": org.plan}
