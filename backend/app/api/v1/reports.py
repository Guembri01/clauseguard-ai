"""Reports API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.services.report_service import ReportService

try:
    from app.workers.report_tasks import generate_report  # noqa: F401
except Exception:  # pragma: no cover — Celery broker not required at import time
    generate_report = None  # type: ignore[assignment]

router = APIRouter()


@router.get("/{contract_id}/reports/pdf")
async def download_pdf_report(
    contract_id: uuid.UUID,
    run_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Download a PDF compliance report for an analysis run."""
    service = ReportService(db)
    pdf_bytes = await service.generate_pdf(
        contract_id=contract_id,
        analysis_run_id=run_id,
        org_id=current_user.org_id,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=compliance_report_{run_id}.pdf"
        },
    )


@router.get("/{contract_id}/reports/docx")
async def download_docx_report(
    contract_id: uuid.UUID,
    run_id: uuid.UUID = Query(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Download a DOCX compliance report for an analysis run."""
    service = ReportService(db)
    docx_bytes = await service.generate_docx(
        contract_id=contract_id,
        analysis_run_id=run_id,
        org_id=current_user.org_id,
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f"attachment; filename=compliance_report_{run_id}.docx"
        },
    )


@router.post("/{contract_id}/reports/generate")
async def queue_report_generation(
    contract_id: uuid.UUID,
    run_id: uuid.UUID = Query(...),
    format: str = Query(default="pdf", pattern="^(pdf|docx)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Queue asynchronous report generation (returns task ID)."""
    task = generate_report.delay(
        contract_id=str(contract_id),
        analysis_run_id=str(run_id),
        org_id=str(current_user.org_id),
        format=format,
        user_email=current_user.email,
    )
    return {"task_id": task.id, "status": "queued", "format": format}
