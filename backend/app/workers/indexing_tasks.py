"""Indexing Celery task: index_contract_clauses → Qdrant upsert."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.workers.indexing_tasks.index_contract_clauses",
    queue="indexing_queue",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def index_contract_clauses(self: Any, contract_id: str) -> None:
    """Embed and upsert all clauses of a contract into Qdrant.

    For each clause:
    1. Embed the clause text using OpenAI embeddings.
    2. Upsert the vector with metadata into Qdrant.

    Args:
        contract_id: Contract UUID string.
    """
    try:
        asyncio.run(_index_contract_clauses_async(contract_id))
    except Exception as exc:
        logger.error(
            "index_contract_clauses failed for %s: %s", contract_id, exc, exc_info=True
        )
        raise self.retry(exc=exc)


async def _index_contract_clauses_async(contract_id: str) -> None:
    """Async implementation of the indexing pipeline."""
    from sqlalchemy import select

    from app.database import AsyncSessionLocal
    from app.models.clause import ContractClause
    from app.models.contract import Contract
    from app.utils.openai_client import embed_text
    from app.utils.qdrant_client import upsert_batch

    async with AsyncSessionLocal() as db:
        try:
            # Fetch contract for org_id
            c_result = await db.execute(
                select(Contract).where(Contract.id == uuid.UUID(contract_id))
            )
            contract = c_result.scalar_one_or_none()
            if not contract:
                logger.error("Contract %s not found for indexing", contract_id)
                return

            # Fetch all clauses
            clauses_result = await db.execute(
                select(ContractClause).where(
                    ContractClause.contract_id == uuid.UUID(contract_id)
                )
            )
            clauses = clauses_result.scalars().all()
            logger.info("Indexing %d clauses for contract %s", len(clauses), contract_id)

            vectors = []
            clause_id_map = {}  # vector_id -> clause

            for clause in clauses:
                try:
                    embedding = await embed_text(clause.clause_text)
                    vector_id = str(clause.id)
                    vectors.append(
                        {
                            "id": vector_id,
                            "values": embedding,
                            "metadata": {
                                "contract_id": contract_id,
                                "org_id": str(contract.org_id),
                                "clause_type": clause.clause_type.value,
                                "clause_text": clause.clause_text[:500],
                                "page_number": clause.page_number,
                            },
                        }
                    )
                    clause_id_map[vector_id] = clause
                except Exception as embed_exc:
                    logger.warning(
                        "Embedding failed for clause %s: %s", clause.id, embed_exc
                    )
                    continue

            # Upsert into Qdrant
            if vectors:
                await upsert_batch(vectors)
                await db.commit()
                logger.info(
                    "Indexed %d vectors for contract %s into Qdrant", len(vectors), contract_id
                )

        except Exception as exc:
            await db.rollback()
            logger.error("Indexing error: %s", exc, exc_info=True)
            raise
