"""Report generation Celery task."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.report_tasks.generate_report",
    queue="reports_queue",
    bind=True,
    max_retries=2,
)
def generate_report(
    self: Any,
    contract_id: str,
    analysis_run_id: str,
    org_id: str,
    format: str = "pdf",
    user_email: str = "",
) -> str:
    """Generate a compliance report and upload it to Azure Blob.

    Args:
        contract_id: Contract UUID string.
        analysis_run_id: Analysis run UUID string.
        org_id: Organisation UUID string.
        format: Report format ("pdf" or "docx").
        user_email: Email address to notify on completion.

    Returns:
        Blob URL of the generated report.
    """
    try:
        return asyncio.run(
            _generate_report_async(contract_id, analysis_run_id, org_id, format, user_email)
        )
    except Exception as exc:
        logger.error("generate_report failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc)


async def _generate_report_async(
    contract_id: str,
    analysis_run_id: str,
    org_id: str,
    format: str,
    user_email: str,
) -> str:
    """Async implementation: generate and upload report."""
    from app.database import AsyncSessionLocal
    from app.services.report_service import ReportService
    from app.utils.azure_blob import upload_file

    async with AsyncSessionLocal() as db:
        service = ReportService(db)

        if format == "docx":
            report_bytes = await service.generate_docx(
                uuid.UUID(contract_id),
                uuid.UUID(analysis_run_id),
                uuid.UUID(org_id),
            )
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ext = "docx"
        else:
            report_bytes = await service.generate_pdf(
                uuid.UUID(contract_id),
                uuid.UUID(analysis_run_id),
                uuid.UUID(org_id),
            )
            mime = "application/pdf"
            ext = "pdf"

        blob_name = f"reports/{org_id}/{analysis_run_id}_report.{ext}"
        blob_url = await upload_file(report_bytes, blob_name, mime)

        if user_email:
            from app.workers.notification_tasks import send_notification
            send_notification.delay(
                user_email=user_email,
                subject="Your Compliance Report is Ready",
                message=f"Your compliance report has been generated and is available for download.",
            )

        logger.info("Report generated for run %s: %s", analysis_run_id, blob_url)
        return blob_url
