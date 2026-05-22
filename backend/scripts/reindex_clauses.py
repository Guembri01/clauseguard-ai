"""Reindex all contract clauses from PostgreSQL into Qdrant."""

from __future__ import annotations

import asyncio
import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


async def main() -> None:
    """Fetch all clauses and upsert into Qdrant."""
    import uuid
    from sqlalchemy import select

    # Must be run inside backend Docker container so imports work
    sys.path.insert(0, "/app")

    from app.database import AsyncSessionLocal
    from app.models.clause import ContractClause
    from app.models.contract import Contract
    from app.utils.openai_client import embed_text
    from app.utils.qdrant_client import ensure_collection, upsert_batch

    await ensure_collection()
    logger.info("Qdrant collection ready")

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ContractClause, Contract)
            .join(Contract, ContractClause.contract_id == Contract.id)
            .where(Contract.is_deleted.is_(False))
            .order_by(Contract.id, ContractClause.page_number)
        )
        rows = result.all()
        logger.info("Found %d clauses to index", len(rows))

        vectors = []
        for clause, contract in rows:
            if not clause.clause_text or len(clause.clause_text.strip()) < 10:
                continue
            try:
                embedding = await embed_text(clause.clause_text)
                vectors.append({
                    "id": str(clause.id),
                    "values": embedding,
                    "metadata": {
                        "contract_id": str(contract.id),
                        "org_id": str(contract.org_id),
                        "clause_type": clause.clause_type.value,
                        "clause_text": clause.clause_text[:500],
                        "page_number": clause.page_number or 0,
                    },
                })
            except Exception as exc:
                logger.warning("Embedding failed for clause %s: %s", clause.id, exc)
                continue

        logger.info("Embedding done, upserting %d vectors...", len(vectors))
        if vectors:
            await upsert_batch(vectors, batch_size=50)
        logger.info("Reindex complete")


if __name__ == "__main__":
    asyncio.run(main())
