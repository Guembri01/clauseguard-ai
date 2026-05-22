"""Pinecone vector database client: upsert and query clause embeddings."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from pinecone import Pinecone, ServerlessSpec

from app.config import settings

logger = logging.getLogger(__name__)

_pc: Optional[Pinecone] = None
_index = None


def _get_index():
    """Lazy-initialise and return the Pinecone index."""
    global _pc, _index
    if _index is not None:
        return _index

    _pc = Pinecone(api_key=settings.PINECONE_API_KEY)

    existing = [idx.name for idx in _pc.list_indexes()]
    if settings.PINECONE_INDEX_NAME not in existing:
        _pc.create_index(
            name=settings.PINECONE_INDEX_NAME,
            dimension=1536,  # text-embedding-3-small output dimension
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        logger.info("Created Pinecone index: %s", settings.PINECONE_INDEX_NAME)

    _index = _pc.Index(settings.PINECONE_INDEX_NAME)
    return _index


async def upsert_clause(
    vector_id: str,
    embedding: List[float],
    metadata: Dict[str, Any],
) -> None:
    """Upsert a single clause embedding into Pinecone.

    Args:
        vector_id: Unique identifier for this vector (typically the clause UUID).
        embedding: Dense embedding vector (1536 dims).
        metadata: Associated metadata stored alongside the vector:
            ``contract_id``, ``clause_type``, ``clause_text`` (truncated),
            ``page_number``, ``org_id``.
    """
    try:
        index = _get_index()
        # Truncate long text in metadata (Pinecone metadata value limit: 40KB)
        meta = {**metadata}
        if "clause_text" in meta:
            meta["clause_text"] = meta["clause_text"][:1000]

        index.upsert(vectors=[{"id": vector_id, "values": embedding, "metadata": meta}])
        logger.debug("Upserted vector %s to Pinecone", vector_id)
    except Exception as exc:
        logger.error("Pinecone upsert failed for %s: %s", vector_id, exc, exc_info=True)
        raise


async def upsert_batch(
    vectors: List[Dict[str, Any]],
    batch_size: int = 100,
) -> None:
    """Upsert multiple clause vectors in batches.

    Args:
        vectors: List of dicts with keys ``id``, ``values``, ``metadata``.
        batch_size: Number of vectors per upsert call (default 100).
    """
    try:
        index = _get_index()
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i : i + batch_size]
            for v in batch:
                if "metadata" in v and "clause_text" in v["metadata"]:
                    v["metadata"]["clause_text"] = v["metadata"]["clause_text"][:1000]
            index.upsert(vectors=batch)
            logger.debug("Upserted batch %d–%d to Pinecone", i, i + len(batch))
    except Exception as exc:
        logger.error("Pinecone batch upsert failed: %s", exc, exc_info=True)
        raise


async def query_similar(
    embedding: List[float],
    top_k: int = 5,
    filter_metadata: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Query Pinecone for the most similar clause vectors.

    Args:
        embedding: Query embedding vector.
        top_k: Number of results to return (max 20).
        filter_metadata: Optional metadata filter dict for namespace scoping
            (e.g., ``{"contract_id": "uuid"}``).

    Returns:
        List of match dictionaries with ``id``, ``score``, and ``metadata``.
    """
    try:
        index = _get_index()
        query_kwargs: Dict[str, Any] = {
            "vector": embedding,
            "top_k": min(top_k, 20),
            "include_metadata": True,
        }
        if filter_metadata:
            query_kwargs["filter"] = filter_metadata

        result = index.query(**query_kwargs)
        matches = []
        for match in result.matches:
            matches.append(
                {
                    "id": match.id,
                    "score": match.score,
                    "metadata": match.metadata or {},
                }
            )
        logger.debug("Pinecone query returned %d matches", len(matches))
        return matches
    except Exception as exc:
        logger.error("Pinecone query failed: %s", exc, exc_info=True)
        return []


async def delete_vectors(vector_ids: List[str]) -> None:
    """Delete vectors from Pinecone by ID.

    Args:
        vector_ids: List of vector IDs to delete.
    """
    try:
        index = _get_index()
        index.delete(ids=vector_ids)
        logger.info("Deleted %d vectors from Pinecone", len(vector_ids))
    except Exception as exc:
        logger.error("Pinecone delete failed: %s", exc, exc_info=True)
        raise
