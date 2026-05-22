"""Contract clauses API endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.core.exceptions import NotFoundError
from app.models.clause import ContractClause
from app.models.contract import Contract
from app.models.user import User
from app.schemas.clause import ClauseListOut, ClauseOut

router = APIRouter()


@router.get("/{contract_id}/clauses", response_model=ClauseListOut)
async def get_clauses(
    contract_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    clause_type: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClauseListOut:
    """Retrieve extracted clauses for a contract.

    Supports filtering by clause_type. Returns paginated results.
    """
    # Verify contract access
    c_result = await db.execute(
        select(Contract).where(
            Contract.id == contract_id,
            Contract.org_id == current_user.org_id,
            Contract.is_deleted.is_(False),
        )
    )
    if not c_result.scalar_one_or_none():
        raise NotFoundError("Contract", str(contract_id))

    query = select(ContractClause).where(ContractClause.contract_id == contract_id)
    if clause_type:
        query = query.where(ContractClause.clause_type == clause_type)

    total = (
        await db.execute(select(func.count()).select_from(query.subquery()))
    ).scalar_one()

    query = (
        query.order_by(ContractClause.page_number, ContractClause.paragraph_index)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = (await db.execute(query)).scalars().all()

    return ClauseListOut(items=list(items), total=total, page=page, page_size=page_size)
