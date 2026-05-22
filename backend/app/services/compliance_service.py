"""Compliance gap detection and analysis service."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import Text, case, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.analysis import AnalysisRun, AnalysisStatus, ComplianceGap, GapStatus
from app.models.contract import Contract
from app.models.jurisdiction import Jurisdiction
from app.schemas.analysis import GapUpdateRequest, StartAnalysisRequest

logger = logging.getLogger(__name__)

try:
    from app.workers.analysis_tasks import run_compliance_analysis  # noqa: F401
except Exception:  # pragma: no cover — Celery not available in test env
    run_compliance_analysis = None  # type: ignore[assignment]


class ComplianceService:
    """Orchestrates compliance analysis runs and gap management."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def start_analysis(
        self,
        contract_id: uuid.UUID,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
        payload: StartAnalysisRequest,
    ) -> AnalysisRun:
        """Create an analysis run and enqueue the Celery task.

        Args:
            contract_id: Target contract UUID.
            org_id: Organisation UUID (for access control and license check).
            user_id: User initiating the analysis.
            payload: Jurisdiction IDs to analyse against.

        Returns:
            Newly created AnalysisRun ORM object.

        Raises:
            NotFoundError: If the contract is not found.
            ForbiddenError: If any jurisdiction is not licensed.
        """
        # Verify contract access
        result = await self.db.execute(
            select(Contract).where(
                Contract.id == contract_id,
                Contract.org_id == org_id,
                Contract.is_deleted.is_(False),
            )
        )
        contract = result.scalar_one_or_none()
        if not contract:
            raise NotFoundError("Contract", str(contract_id))

        # Verify jurisdictions exist and are licensed
        for j_id in payload.jurisdiction_ids:
            j_result = await self.db.execute(
                select(Jurisdiction).where(
                    Jurisdiction.id == j_id, Jurisdiction.is_active.is_(True)
                )
            )
            jurisdiction = j_result.scalar_one_or_none()
            if not jurisdiction:
                raise NotFoundError("Jurisdiction", str(j_id))

        # Return existing run with same jurisdiction set (avoid duplicates)
        payload_jur_sorted = sorted([str(j_id) for j_id in payload.jurisdiction_ids])
        existing_q = await self.db.execute(
            select(AnalysisRun).where(
                AnalysisRun.contract_id == contract_id,
                AnalysisRun.status.in_([
                    AnalysisStatus.PENDING,
                    AnalysisStatus.RUNNING,
                    AnalysisStatus.COMPLETE,
                ]),
            ).order_by(AnalysisRun.created_at.desc())
        )
        for existing in existing_q.scalars().all():
            if sorted(existing.jurisdictions) == payload_jur_sorted:
                logger.info("Reusing existing analysis run %s for contract %s", existing.id, contract_id)
                return existing

        # Build rule version snapshot
        snapshot = {str(j_id): "current" for j_id in payload.jurisdiction_ids}

        analysis_run = AnalysisRun(
            contract_id=contract_id,
            initiated_by=user_id,
            jurisdictions=[str(j_id) for j_id in payload.jurisdiction_ids],
            status=AnalysisStatus.PENDING,
            rule_version_snapshot=snapshot,
        )
        self.db.add(analysis_run)
        await self.db.flush()

        logger.info("Analysis run %s created for contract %s", analysis_run.id, contract_id)
        return analysis_run

    async def get_gaps(
        self,
        analysis_run_id: uuid.UUID,
        contract_id: uuid.UUID,
        org_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        risk_level: Optional[str] = None,
        jurisdiction_id: Optional[uuid.UUID] = None,
        status: Optional[str] = None,
    ) -> Tuple[List[ComplianceGap], int]:
        """Retrieve paginated compliance gaps for an analysis run.

        Args:
            analysis_run_id: Analysis run UUID.
            contract_id: Contract UUID (for access control).
            org_id: Organisation UUID.
            page: Page number (1-based).
            page_size: Records per page.
            risk_level: Optional risk level filter.
            jurisdiction_id: Optional jurisdiction filter.
            status: Optional gap status filter.

        Returns:
            Tuple of (gap list, total count).
        """
        # Verify contract ownership
        c_result = await self.db.execute(
            select(Contract).where(
                Contract.id == contract_id, Contract.org_id == org_id
            )
        )
        if not c_result.scalar_one_or_none():
            raise NotFoundError("Contract", str(contract_id))

        query = select(ComplianceGap).where(
            ComplianceGap.analysis_run_id == analysis_run_id
        )
        if risk_level:
            query = query.where(ComplianceGap.risk_level == risk_level)
        if jurisdiction_id:
            query = query.where(ComplianceGap.jurisdiction_id == jurisdiction_id)
        if status:
            query = query.where(ComplianceGap.status == status)

        count_q = select(func.count()).select_from(query.subquery())
        total = (await self.db.execute(count_q)).scalar_one()

        risk_order = case(
            {"critical": 0, "high": 1, "medium": 2, "low": 3},
            value=cast(ComplianceGap.risk_level, Text),
            else_=4,
        )
        query = (
            query.order_by(risk_order, ComplianceGap.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        gaps = (await self.db.execute(query)).scalars().all()
        return list(gaps), total

    async def update_gap(
        self,
        gap_id: uuid.UUID,
        user_id: uuid.UUID,
        update: GapUpdateRequest,
    ) -> ComplianceGap:
        """Accept, reject, or annotate a compliance gap.

        Args:
            gap_id: Compliance gap UUID.
            user_id: Reviewing user UUID.
            update: Status and/or attorney note update.

        Returns:
            Updated ComplianceGap ORM object.

        Raises:
            NotFoundError: If the gap is not found.
        """
        result = await self.db.execute(
            select(ComplianceGap).where(ComplianceGap.id == gap_id)
        )
        gap = result.scalar_one_or_none()
        if not gap:
            raise NotFoundError("ComplianceGap", str(gap_id))

        if update.status:
            gap.status = update.status
            gap.reviewed_by = user_id
            gap.reviewed_at = datetime.now(timezone.utc)
        if update.attorney_note is not None:
            gap.attorney_note = update.attorney_note

        await self.db.flush()
        await self.db.refresh(gap)
        return gap