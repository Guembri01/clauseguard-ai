"""OCR Celery tasks: extract_contract_clauses → Azure OCR → GPT classify."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.ocr_tasks.extract_contract_clauses",
    queue="ocr_queue",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def extract_contract_clauses(self: Any, contract_id: str) -> None:
    """Extract and classify contract clauses via Azure OCR and GPT.

    Steps:
    1. Fetch contract from DB and get blob_url.
    2. Call Azure Document Intelligence OCR.
    3. For each paragraph, call GPT classify_clause.
    4. Batch-insert clauses to DB.
    5. Update contract status to ocr_complete.
    6. Trigger index_contract_clauses.delay(contract_id).
    7. Notify the uploading user.

    Args:
        contract_id: Contract UUID string.
    """
    try:
        asyncio.run(_extract_contract_clauses_async(contract_id))
    except Exception as exc:
        logger.error(
            "extract_contract_clauses failed for %s: %s", contract_id, exc, exc_info=True
        )
        raise self.retry(exc=exc)


async def _extract_contract_clauses_async(contract_id: str) -> None:
    """Async implementation of clause extraction."""
    from sqlalchemy import select

    from app.database import AsyncSessionLocal
    from app.models.clause import ContractClause, ClauseType
    from app.models.contract import Contract, ContractStatus
    from app.models.user import User
    from app.utils.azure_ocr import extract_document_content
    from app.utils.openai_client import classify_clause
    from app.workers.indexing_tasks import index_contract_clauses

    async with AsyncSessionLocal() as db:
        try:
            # 1. Fetch contract
            result = await db.execute(
                select(Contract).where(Contract.id == uuid.UUID(contract_id))
            )
            contract = result.scalar_one_or_none()
            if not contract:
                logger.error("Contract %s not found for OCR", contract_id)
                return

            # Update status
            contract.status = ContractStatus.OCR_PROCESSING
            await db.flush()

            # 2. Azure OCR
            ocr_result = await extract_document_content(contract.blob_url)
            paragraphs = ocr_result.get("paragraphs", [])
            logger.info("OCR: %d paragraphs for contract %s", len(paragraphs), contract_id)

            # 3 & 4. Classify and insert clauses
            batch_size = 10
            clauses_to_insert = []

            for i, para in enumerate(paragraphs):
                text = para.get("text", "").strip()
                if len(text) < 20:  # Skip very short snippets
                    continue

                classification = await classify_clause(text)

                try:
                    clause_type = ClauseType(classification["clause_type"])
                except ValueError:
                    clause_type = ClauseType.OTHER

                clause = ContractClause(
                    contract_id=uuid.UUID(contract_id),
                    contract_version=contract.current_version,
                    clause_type=clause_type,
                    clause_text=text,
                    page_number=para.get("page_number"),
                    paragraph_index=para.get("paragraph_index", i),
                    ocr_confidence=para.get("confidence"),
                    classification_confidence=classification.get("confidence"),
                )
                clauses_to_insert.append(clause)

                # Batch insert every batch_size items
                if len(clauses_to_insert) >= batch_size:
                    db.add_all(clauses_to_insert)
                    await db.flush()
                    clauses_to_insert = []

            if clauses_to_insert:
                db.add_all(clauses_to_insert)
                await db.flush()

            # 5. Update contract status
            contract.status = ContractStatus.OCR_COMPLETE
            await db.commit()
            logger.info(
                "OCR complete for contract %s: %d clauses extracted", contract_id, len(paragraphs)
            )

            # 6. Trigger indexing
            index_contract_clauses.delay(contract_id)

            # 7. Notify user
            user_result = await db.execute(
                select(User).where(User.id == contract.uploaded_by)
            )
            user = user_result.scalar_one_or_none()
            if user:
                from app.workers.notification_tasks import send_notification
                send_notification.delay(
                    user_email=user.email,
                    subject="OCR Complete",
                    message=f"OCR processing for '{contract.title}' is complete.",
                )

        except Exception as exc:
            await db.rollback()
            logger.error("OCR task error: %s", exc, exc_info=True)
            raise
