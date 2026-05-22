"""Report generation tests: PDF, DOCX, async queue endpoint."""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis import AnalysisRun, AnalysisStatus
from app.models.contract import Contract
from app.models.organization import Organization
from app.models.user import User
from app.services.report_service import ReportService


async def _seed_contract_and_run(
    db: AsyncSession, org: Organization, user: User
) -> tuple[Contract, AnalysisRun]:
    contract = Contract(
        org_id=org.id,
        title="Acme Supply Agreement",
        vendor_name="Acme Corp",
        blob_url="https://example.com/acme.pdf",
        sha256_hash="f" * 64,
        file_size_bytes=2048,
        uploaded_by=user.id,
    )
    db.add(contract)
    await db.flush()

    run = AnalysisRun(
        contract_id=contract.id,
        initiated_by=user.id,
        jurisdictions=["gdpr-eu"],
        status=AnalysisStatus.COMPLETE,
        rule_version_snapshot={},
    )
    db.add(run)
    await db.flush()
    return contract, run


class TestReportService:
    """Unit tests for ReportService PDF/DOCX generation."""

    @pytest.mark.asyncio
    async def test_generate_pdf_returns_bytes(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """generate_pdf returns non-empty bytes starting with PDF magic."""
        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)
        service = ReportService(db_session)
        pdf_bytes = await service.generate_pdf(
            contract_id=contract.id,
            analysis_run_id=run.id,
            org_id=test_org.id,
        )
        assert isinstance(pdf_bytes, bytes)
        assert len(pdf_bytes) > 0
        assert pdf_bytes[:4] == b"%PDF"

    @pytest.mark.asyncio
    async def test_generate_docx_returns_bytes(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """generate_docx returns non-empty bytes with DOCX ZIP magic."""
        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)
        service = ReportService(db_session)
        docx_bytes = await service.generate_docx(
            contract_id=contract.id,
            analysis_run_id=run.id,
            org_id=test_org.id,
        )
        assert isinstance(docx_bytes, bytes)
        assert len(docx_bytes) > 0
        # DOCX is a ZIP file; ZIP magic = PK
        assert docx_bytes[:2] == b"PK"

    @pytest.mark.asyncio
    async def test_generate_pdf_with_gaps(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """generate_pdf includes gap information when gaps exist."""
        from app.models.analysis import (
            ComplianceGap, GapStatus, GapType, RiskLevel,
        )
        from app.models.jurisdiction import Jurisdiction, JurisdictionRule

        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)

        j = Jurisdiction(name="GDPR", region="EU", version="2018", is_active=True)
        db_session.add(j)
        await db_session.flush()

        rule = JurisdictionRule(
            jurisdiction_id=j.id,
            article_ref="Art. 28",
            clause_types=["data_protection"],
            requirement_text="Data processing agreement required.",
            mandatory=True,
        )
        db_session.add(rule)
        await db_session.flush()

        gap = ComplianceGap(
            analysis_run_id=run.id,
            jurisdiction_id=j.id,
            rule_id=rule.id,
            gap_type=GapType.MISSING_CLAUSE,
            risk_level=RiskLevel.HIGH,
            gpt_explanation="Missing data processing agreement clause.",
            status=GapStatus.OPEN,
        )
        db_session.add(gap)
        await db_session.flush()

        service = ReportService(db_session)
        pdf_bytes = await service.generate_pdf(
            contract_id=contract.id,
            analysis_run_id=run.id,
            org_id=test_org.id,
        )
        assert len(pdf_bytes) > 500  # Non-trivial PDF with content

    @pytest.mark.asyncio
    async def test_generate_pdf_wrong_org_returns_empty(
        self, db_session: AsyncSession, test_org: Organization, test_user: User
    ) -> None:
        """generate_pdf for wrong org_id still returns a PDF (no error) with graceful handling."""
        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)
        service = ReportService(db_session)
        # Wrong org — contract won't load but report still generates gracefully
        pdf_bytes = await service.generate_pdf(
            contract_id=contract.id,
            analysis_run_id=run.id,
            org_id=uuid.uuid4(),
        )
        assert isinstance(pdf_bytes, bytes)
        assert pdf_bytes[:4] == b"%PDF"


class TestReportEndpoints:
    """HTTP-level tests for report download endpoints."""

    @pytest.mark.asyncio
    async def test_download_pdf_returns_pdf_content_type(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """GET /contracts/{id}/reports/pdf returns Content-Type application/pdf."""
        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)
        response = await client.get(
            f"/api/v1/contracts/{contract.id}/reports/pdf",
            params={"run_id": str(run.id)},
        )
        assert response.status_code == 200
        assert "application/pdf" in response.headers["content-type"]
        assert response.content[:4] == b"%PDF"

    @pytest.mark.asyncio
    async def test_download_docx_returns_docx_content_type(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """GET /contracts/{id}/reports/docx returns DOCX content-type."""
        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)
        response = await client.get(
            f"/api/v1/contracts/{contract.id}/reports/docx",
            params={"run_id": str(run.id)},
        )
        assert response.status_code == 200
        assert "wordprocessingml" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_queue_report_generation(
        self,
        client: AsyncClient,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """POST /contracts/{id}/reports/generate queues the task and returns task_id."""
        from unittest.mock import MagicMock, patch

        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)

        mock_task = MagicMock()
        mock_task.id = "celery-task-abc123"

        with patch(
            "app.api.v1.reports.generate_report"
        ) as mock_generate:
            mock_generate.delay = MagicMock(return_value=mock_task)
            response = await client.post(
                f"/api/v1/contracts/{contract.id}/reports/generate",
                params={"run_id": str(run.id), "format": "pdf"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "task_id" in data
        assert data["status"] == "queued"
        assert data["format"] == "pdf"

    @pytest.mark.asyncio
    async def test_download_pdf_unauthenticated(
        self,
        db_session: AsyncSession,
        test_org: Organization,
        test_user: User,
    ) -> None:
        """GET /contracts/{id}/reports/pdf without auth returns 401."""
        from app.core.dependencies import get_db
        from app.main import app
        import httpx

        contract, run = await _seed_contract_and_run(db_session, test_org, test_user)

        async def override_db():
            yield db_session

        app.dependency_overrides[get_db] = override_db
        async with AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as ac:
            response = await ac.get(
                f"/api/v1/contracts/{contract.id}/reports/pdf",
                params={"run_id": str(run.id)},
            )
        app.dependency_overrides.clear()
        assert response.status_code == 401
