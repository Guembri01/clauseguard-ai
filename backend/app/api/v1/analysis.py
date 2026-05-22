"""Compliance analysis API endpoints."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.core.exceptions import NotFoundError
from app.models.analysis import AnalysisRun, ComplianceGap
from app.models.user import User
from app.schemas.analysis import (
    AnalysisRunOut,
    GapListOut,
    GapUpdateRequest,
    ComplianceGapOut,
    StartAnalysisRequest,
)
from app.services.compliance_service import ComplianceService
from pydantic import BaseModel

router = APIRouter()


class RedlineResponse(BaseModel):
    gap_id: str
    redline_suggestion: str | None
    gpt_explanation: str | None


@router.get("/{contract_id}/analysis", response_model=list[AnalysisRunOut])
async def list_analysis_runs(
    contract_id: uuid.UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list:
    """List all analysis runs for a contract, most recent first."""
    from sqlalchemy import select
    from app.models.analysis import AnalysisRun
    from app.models.contract import Contract
    from app.models.jurisdiction import Jurisdiction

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

    result = await db.execute(
        select(AnalysisRun)
        .where(AnalysisRun.contract_id == contract_id)
        .order_by(AnalysisRun.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    runs = result.scalars().all()

    # Collect all jurisdiction UUIDs across all runs
    all_jur_ids: set[uuid.UUID] = set()
    for run in runs:
        for jid in (run.jurisdictions or []):
            try:
                all_jur_ids.add(uuid.UUID(jid))
            except (ValueError, AttributeError):
                pass

    jur_name_map: dict[str, str] = {}
    if all_jur_ids:
        jur_result = await db.execute(
            select(Jurisdiction.id, Jurisdiction.name).where(Jurisdiction.id.in_(all_jur_ids))
        )
        jur_name_map = {str(row[0]): row[1] for row in jur_result}

    enriched = []
    for run in runs:
        run_dict = {
            "id": run.id,
            "contract_id": run.contract_id,
            "initiated_by": run.initiated_by,
            "jurisdictions": run.jurisdictions,
            "jurisdiction_names": [
                jur_name_map.get(jid, jid) for jid in (run.jurisdictions or [])
            ],
            "status": run.status,
            "started_at": run.started_at,
            "completed_at": run.completed_at,
            "rule_version_snapshot": run.rule_version_snapshot or {},
            "error_message": run.error_message,
            "created_at": run.created_at,
        }
        enriched.append(AnalysisRunOut(**run_dict))
    return enriched


@router.post(
    "/{contract_id}/analysis",
    response_model=AnalysisRunOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_analysis(
    contract_id: uuid.UUID,
    payload: StartAnalysisRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AnalysisRun:
    """Initiate a compliance analysis for the specified jurisdictions.

    Validates that all requested jurisdictions are licensed for the org,
    then runs the analysis task via FastAPI BackgroundTasks (no Celery needed).
    """
    from app.workers.analysis_tasks import _run_compliance_analysis_async
    from app.models.analysis import AnalysisStatus

    service = ComplianceService(db)
    run = await service.start_analysis(
        contract_id=contract_id,
        org_id=current_user.org_id,
        user_id=current_user.id,
        payload=payload,
    )
    # Only queue background task for newly created (PENDING) runs — not for deduped COMPLETE ones
    if run.status == AnalysisStatus.PENDING:
        background_tasks.add_task(_run_compliance_analysis_async, str(run.id))
    return run


@router.get("/{contract_id}/analysis/{run_id}/gaps", response_model=GapListOut)
async def get_gaps(
    contract_id: uuid.UUID,
    run_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    risk_level: Optional[str] = Query(default=None),
    jurisdiction_id: Optional[uuid.UUID] = Query(default=None),
    gap_status: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GapListOut:
    """Retrieve paginated compliance gaps for an analysis run.

    Supports filtering by risk_level, jurisdiction_id, and status.
    """
    from sqlalchemy import select
    from app.models.clause import ContractClause
    from app.models.jurisdiction import Jurisdiction

    service = ComplianceService(db)
    items, total = await service.get_gaps(
        analysis_run_id=run_id,
        contract_id=contract_id,
        org_id=current_user.org_id,
        page=page,
        page_size=page_size,
        risk_level=risk_level,
        jurisdiction_id=jurisdiction_id,
        status=gap_status,
    )

    # Batch-load jurisdiction names
    jur_ids = {gap.jurisdiction_id for gap in items}
    jur_name_map: dict[uuid.UUID, str] = {}
    if jur_ids:
        jur_result = await db.execute(
            select(Jurisdiction.id, Jurisdiction.name).where(Jurisdiction.id.in_(jur_ids))
        )
        jur_name_map = {row[0]: row[1] for row in jur_result}

    # Batch-load clause texts for original_text
    clause_ids = {gap.clause_id for gap in items if gap.clause_id}
    clause_text_map: dict[uuid.UUID, str] = {}
    if clause_ids:
        clause_result = await db.execute(
            select(ContractClause.id, ContractClause.clause_text).where(ContractClause.id.in_(clause_ids))
        )
        clause_text_map = {row[0]: row[1] for row in clause_result}

    enriched = []
    for gap in items:
        gap_dict = {
            "id": gap.id,
            "analysis_run_id": gap.analysis_run_id,
            "clause_id": gap.clause_id,
            "jurisdiction_id": gap.jurisdiction_id,
            "jurisdiction_name": jur_name_map.get(gap.jurisdiction_id),
            "rule_id": gap.rule_id,
            "gap_type": gap.gap_type,
            "title": getattr(gap, "title", None),
            "risk_level": gap.risk_level,
            "gpt_explanation": gap.gpt_explanation,
            "original_text": clause_text_map.get(gap.clause_id) if gap.clause_id else None,
            "redline_suggestion": gap.redline_suggestion,
            "status": gap.status,
            "reviewed_by": gap.reviewed_by,
            "reviewed_at": gap.reviewed_at,
            "attorney_note": gap.attorney_note,
            "created_at": gap.created_at,
        }
        enriched.append(ComplianceGapOut(**gap_dict))

    return GapListOut(
        items=enriched,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(page * page_size) < total,
    )


@router.patch(
    "/{contract_id}/analysis/{run_id}/gaps/{gap_id}",
    response_model=ComplianceGapOut,
)
async def update_gap(
    contract_id: uuid.UUID,
    run_id: uuid.UUID,
    gap_id: uuid.UUID,
    update: GapUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ComplianceGap:
    """Accept, reject, or annotate a compliance gap."""
    service = ComplianceService(db)
    return await service.update_gap(gap_id, current_user.id, update)


@router.get(
    "/{contract_id}/analysis/{run_id}/gaps/{gap_id}/redline",
    response_model=RedlineResponse,
)
async def get_redline(
    contract_id: uuid.UUID,
    run_id: uuid.UUID,
    gap_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return the GPT-generated redline suggestion for a gap."""
    from sqlalchemy import select

    result = await db.execute(
        select(ComplianceGap).where(ComplianceGap.id == gap_id)
    )
    gap = result.scalar_one_or_none()
    if not gap:
        raise NotFoundError("ComplianceGap", str(gap_id))
    return {
        "gap_id": str(gap_id),
        "redline_suggestion": gap.redline_suggestion,
        "gpt_explanation": gap.gpt_explanation,
    }
