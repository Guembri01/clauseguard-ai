"""Analytics service for portfolio-level compliance aggregation."""

from __future__ import annotations
from datetime import timezone

import logging
import uuid
from typing import Any, Dict, List

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis import AnalysisRun, ComplianceGap, RiskLevel
from app.models.contract import Contract, ContractStatus
from app.models.jurisdiction import Jurisdiction

logger = logging.getLogger(__name__)


class AnalyticsService:
    """Aggregates compliance metrics across the organisation's contract portfolio."""

    def __init__(self, db: AsyncSession) -> None:
        """Initialise with a database session.

        Args:
            db: Async SQLAlchemy session.
        """
        self.db = db

    async def get_portfolio_summary(self, org_id: uuid.UUID) -> Dict[str, Any]:
        """Get a high-level compliance summary for the entire portfolio.

        Args:
            org_id: Organisation UUID.

        Returns:
            Dictionary with portfolio metrics: total contracts, compliance averages,
            gap severity breakdowns, and status distribution.
        """
        # Contract counts by status
        status_result = await self.db.execute(
            select(Contract.status, func.count(Contract.id))
            .where(Contract.org_id == org_id, Contract.is_deleted.is_(False))
            .group_by(Contract.status)
        )
        status_counts = {row[0]: row[1] for row in status_result}

        total_contracts = sum(status_counts.values())

        # Average compliance score
        avg_result = await self.db.execute(
            select(func.avg(Contract.compliance_score_avg)).where(
                Contract.org_id == org_id,
                Contract.is_deleted.is_(False),
                Contract.compliance_score_avg.isnot(None),
            )
        )
        avg_score = avg_result.scalar_one_or_none()

        # Latest analysis run per contract (avoid inflated counts from old runs)
        latest_run_sub = (
            select(
                AnalysisRun.contract_id,
                func.max(AnalysisRun.created_at).label("max_created"),
            )
            .join(Contract, AnalysisRun.contract_id == Contract.id)
            .where(Contract.org_id == org_id, Contract.is_deleted.is_(False))
            .group_by(AnalysisRun.contract_id)
            .subquery()
        )
        latest_run_ids_sub = (
            select(AnalysisRun.id)
            .join(
                latest_run_sub,
                (AnalysisRun.contract_id == latest_run_sub.c.contract_id)
                & (AnalysisRun.created_at == latest_run_sub.c.max_created),
            )
            .subquery()
        )

        # Gap severity breakdown — only from latest run per contract
        gap_result = await self.db.execute(
            select(ComplianceGap.risk_level, func.count(ComplianceGap.id))
            .where(ComplianceGap.analysis_run_id.in_(select(latest_run_ids_sub.c.id)))
            .group_by(ComplianceGap.risk_level)
        )
        gap_by_severity = {row[0]: row[1] for row in gap_result}

        # Contracts with recent analysis
        analyzed_result = await self.db.execute(
            select(func.count(Contract.id)).where(
                Contract.org_id == org_id,
                Contract.status == ContractStatus.ANALYSIS_COMPLETE,
                Contract.is_deleted.is_(False),
            )
        )
        analyzed_count = analyzed_result.scalar_one()

        # Monthly trend (last 6 months)
        from datetime import datetime, timezone, timedelta
        six_months_ago = datetime.now(timezone.utc) - timedelta(days=180)

        month_trunc = func.date_trunc("month", Contract.created_at).label("month")
        trend_result = await self.db.execute(
            select(
                month_trunc,
                func.count(Contract.id).label("count"),
                func.avg(Contract.compliance_score_avg).label("avg_score"),
            )
            .where(
                Contract.org_id == org_id,
                Contract.created_at >= six_months_ago,
                Contract.is_deleted.is_(False),
            )
            .group_by(text("month"))
            .order_by(text("month"))
        )
        monthly_trend = [
            {
                "month": row.month.strftime("%Y-%m") if row.month else None,
                "contract_count": row.count,
                "avg_compliance_score": float(row.avg_score) if row.avg_score else None,
            }
            for row in trend_result
        ]

        # Jurisdiction-level stats — base counts (latest run per contract only)
        jur_base_result = await self.db.execute(
            select(
                Jurisdiction.id,
                Jurisdiction.name,
                func.count(AnalysisRun.contract_id.distinct()).label("contract_count"),
                func.avg(Contract.compliance_score_avg).label("avg_score"),
            )
            .select_from(Jurisdiction)
            .join(ComplianceGap, ComplianceGap.jurisdiction_id == Jurisdiction.id)
            .join(AnalysisRun, ComplianceGap.analysis_run_id == AnalysisRun.id)
            .join(Contract, AnalysisRun.contract_id == Contract.id)
            .where(
                Contract.org_id == org_id,
                Contract.is_deleted.is_(False),
                ComplianceGap.analysis_run_id.in_(select(latest_run_ids_sub.c.id)),
            )
            .group_by(Jurisdiction.id, Jurisdiction.name)
            .order_by(func.count(AnalysisRun.contract_id.distinct()).desc())
        )
        jur_rows = list(jur_base_result)
        jur_ids = [row.id for row in jur_rows]

        # Count gaps by severity per jurisdiction (latest run only)
        sev_result = await self.db.execute(
            select(ComplianceGap.jurisdiction_id, ComplianceGap.risk_level, func.count(ComplianceGap.id))
            .join(AnalysisRun, ComplianceGap.analysis_run_id == AnalysisRun.id)
            .join(Contract, AnalysisRun.contract_id == Contract.id)
            .where(
                Contract.org_id == org_id,
                ComplianceGap.jurisdiction_id.in_(jur_ids),
                ComplianceGap.analysis_run_id.in_(select(latest_run_ids_sub.c.id)),
            )
            .group_by(ComplianceGap.jurisdiction_id, ComplianceGap.risk_level)
        )
        sev_map: dict = {}
        for row in sev_result:
            sev_map.setdefault(row[0], {})[row[1]] = row[2]

        jurisdiction_stats = [
            {
                "jurisdiction_name": row.name,
                "contract_count": row.contract_count or 0,
                "avg_score": float(row.avg_score) if row.avg_score else None,
                "critical_gaps": sev_map.get(row.id, {}).get(RiskLevel.CRITICAL, 0),
                "high_gaps": sev_map.get(row.id, {}).get(RiskLevel.HIGH, 0),
            }
            for row in jur_rows
        ]

        return {
            "total_contracts": total_contracts,
            "analyzed_contracts": analyzed_count,
            "avg_compliance_score": float(avg_score) if avg_score else None,
            "status_distribution": status_counts,
            "gap_severity_breakdown": {
                "critical": gap_by_severity.get(RiskLevel.CRITICAL, 0),
                "high": gap_by_severity.get(RiskLevel.HIGH, 0),
                "medium": gap_by_severity.get(RiskLevel.MEDIUM, 0),
                "low": gap_by_severity.get(RiskLevel.LOW, 0),
            },
            "monthly_trend": monthly_trend,
            "jurisdiction_stats": jurisdiction_stats,
            "contract_type_breakdown": {},
        }
