"""Compliance service tests: gap detection, redline, jurisdiction logic."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis import AnalysisRun, AnalysisStatus
from app.models.contract import Contract
from app.models.jurisdiction import Jurisdiction, JurisdictionRule
from app.models.organization import Organization
from app.models.user import User
from app.services.compliance_service import ComplianceService


class TestComplianceService:
    """Unit tests for ComplianceService."""

    @pytest.mark.asyncio
    async def test_start_analysis_contract_not_found(
        self, db_session: AsyncSession, test_user: User
    ) -> None:
        """Starting analysis on a non-existent contract raises NotFoundError."""
        from app.core.exceptions import NotFoundError
        from app.schemas.analysis import StartAnalysisRequest

        service = ComplianceService(db_session)
        with pytest.raises(NotFoundError):
            await service.start_analysis(
                contract_id=uuid.uuid4(),
                org_id=test_user.org_id,
                user_id=test_user.id,
                payload=StartAnalysisRequest(jurisdiction_ids=[uuid.uuid4()]),
            )

    @pytest.mark.asyncio
    async def test_start_analysis_creates_run(
        self,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """Starting analysis creates an AnalysisRun with PENDING status."""
        from app.schemas.analysis import StartAnalysisRequest

        # Setup contract and jurisdiction
        contract = Contract(
            org_id=test_org.id,
            title="Test Contract",
            blob_url="https://example.com/test.pdf",
            sha256_hash="a" * 64,
            file_size_bytes=1024,
            uploaded_by=test_user.id,
        )
        db_session.add(contract)

        j_id = uuid.uuid4()
        jurisdiction = Jurisdiction(
            id=j_id,
            name="TEST_JURISDICTION",
            region="TEST",
            version="1.0",
            is_active=True,
        )
        db_session.add(jurisdiction)
        await db_session.flush()

        service = ComplianceService(db_session)

        with patch("app.services.compliance_service.run_compliance_analysis") as mock_task:
            mock_task.delay = AsyncMock()
            run = await service.start_analysis(
                contract_id=contract.id,
                org_id=test_org.id,
                user_id=test_user.id,
                payload=StartAnalysisRequest(jurisdiction_ids=[j_id]),
            )

        assert run.status == AnalysisStatus.PENDING
        assert str(j_id) in run.jurisdictions

    @pytest.mark.asyncio
    async def test_get_gaps_empty(
        self,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """Retrieving gaps for a new analysis run returns empty list."""
        contract = Contract(
            org_id=test_org.id,
            title="Gap Test Contract",
            blob_url="https://example.com/gap.pdf",
            sha256_hash="b" * 64,
            file_size_bytes=512,
            uploaded_by=test_user.id,
        )
        db_session.add(contract)

        run = AnalysisRun(
            contract_id=contract.id,
            initiated_by=test_user.id,
            jurisdictions=[],
            status=AnalysisStatus.COMPLETE,
            rule_version_snapshot={},
        )
        db_session.add(run)
        await db_session.flush()

        service = ComplianceService(db_session)
        gaps, total = await service.get_gaps(
            analysis_run_id=run.id,
            contract_id=contract.id,
            org_id=test_org.id,
        )
        assert total == 0
        assert gaps == []

    @pytest.mark.asyncio
    async def test_update_gap_accept(
        self,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """Accepting a gap updates its status and reviewed_by."""
        from app.models.analysis import ComplianceGap, GapStatus, GapType, RiskLevel
        from app.schemas.analysis import GapUpdateRequest

        contract = Contract(
            org_id=test_org.id,
            title="Update Gap Contract",
            blob_url="https://example.com/ug.pdf",
            sha256_hash="c" * 64,
            file_size_bytes=512,
            uploaded_by=test_user.id,
        )
        db_session.add(contract)

        j = Jurisdiction(name="J_TEST", region="EU", version="1.0", is_active=True)
        db_session.add(j)

        rule = JurisdictionRule(
            jurisdiction_id=j.id if hasattr(j, "id") else uuid.uuid4(),
            article_ref="Art. 99",
            clause_types=["data_protection"],
            requirement_text="Test requirement",
            mandatory=True,
        )
        db_session.add(rule)

        run = AnalysisRun(
            contract_id=contract.id,
            initiated_by=test_user.id,
            jurisdictions=[],
            status=AnalysisStatus.COMPLETE,
            rule_version_snapshot={},
        )
        db_session.add(run)
        await db_session.flush()

        gap = ComplianceGap(
            analysis_run_id=run.id,
            jurisdiction_id=j.id,
            rule_id=rule.id,
            gap_type=GapType.MISSING_CLAUSE,
            risk_level=RiskLevel.HIGH,
            gpt_explanation="Missing data protection clause",
            status=GapStatus.OPEN,
        )
        db_session.add(gap)
        await db_session.flush()

        service = ComplianceService(db_session)
        updated = await service.update_gap(
            gap_id=gap.id,
            user_id=test_user.id,
            update=GapUpdateRequest(
                status="accepted", attorney_note="Acknowledged by legal team"
            ),
        )
        assert updated.status == GapStatus.ACCEPTED
        assert updated.reviewed_by == test_user.id
        assert updated.attorney_note == "Acknowledged by legal team"
