"""Qdrant vector database client — replaces Pinecone for clause embedding search."""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from app.config import settings

logger = logging.getLogger(__name__)

_client: Optional[AsyncQdrantClient] = None


def _get_client() -> AsyncQdrantClient:
    global _client
    if _client is None:
        _client = AsyncQdrantClient(url=settings.QDRANT_URL)
    return _client


async def ensure_collection() -> None:
    """Create the clause embeddings collection if it does not exist."""
    client = _get_client()
    try:
        existing = await client.get_collections()
        names = {c.name for c in existing.collections}
        if settings.QDRANT_COLLECTION not in names:
            await client.create_collection(
                collection_name=settings.QDRANT_COLLECTION,
                vectors_config=VectorParams(
                    size=settings.QDRANT_VECTOR_SIZE,
                    distance=Distance.COSINE,
                ),
            )
            logger.info("Created Qdrant collection '%s'", settings.QDRANT_COLLECTION)
    except Exception as exc:
        logger.error("Failed to ensure Qdrant collection: %s", exc)
        raise


async def upsert_clause(
    vector_id: str,
    embedding: List[float],
    metadata: Dict[str, Any],
) -> None:
    """Upsert a single clause vector into Qdrant."""
    client = _get_client()
    await ensure_collection()
    payload = {k: str(v) if not isinstance(v, (str, int, float, bool)) else v for k, v in metadata.items()}
    if "clause_text" in payload:
        payload["clause_text"] = str(payload["clause_text"])[:500]
    point = PointStruct(id=vector_id, vector=embedding, payload=payload)
    await client.upsert(collection_name=settings.QDRANT_COLLECTION, points=[point])


async def upsert_batch(
    vectors: List[Dict[str, Any]],
    batch_size: int = 100,
) -> None:
    """Batch upsert clause vectors into Qdrant.

    Each item in `vectors` must have keys: ``id``, ``values`` (embedding list),
    ``metadata`` (dict).
    """
    client = _get_client()
    await ensure_collection()

    points = []
    for v in vectors:
        payload = {
            k: str(val) if not isinstance(val, (str, int, float, bool)) else val
            for k, val in v.get("metadata", {}).items()
        }
        if "clause_text" in payload:
            payload["clause_text"] = str(payload["clause_text"])[:500]
        points.append(PointStruct(id=v["id"], vector=v["values"], payload=payload))

    for i in range(0, len(points), batch_size):
        batch = points[i : i + batch_size]
        await client.upsert(collection_name=settings.QDRANT_COLLECTION, points=batch)
        logger.debug("Upserted batch of %d vectors", len(batch))

    logger.info("Upserted %d total vectors into Qdrant", len(points))


async def query_similar(
    embedding: List[float],
    top_k: int = 5,
    filter_metadata: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Search Qdrant for the most similar clause vectors.

    Args:
        embedding: Query embedding vector.
        top_k: Number of results to return (capped at 20).
        filter_metadata: Optional dict of payload field → value filters.

    Returns:
        List of dicts with keys ``id``, ``score``, ``metadata``.
    """
    client = _get_client()
    top_k = min(top_k, 20)

    qdrant_filter: Optional[Filter] = None
    if filter_metadata:
        conditions = [
            FieldCondition(key=k, match=MatchValue(value=v))
            for k, v in filter_metadata.items()
        ]
        qdrant_filter = Filter(must=conditions)

    try:
        results = await client.search(
            collection_name=settings.QDRANT_COLLECTION,
            query_vector=embedding,
            query_filter=qdrant_filter,
            limit=top_k,
            with_payload=True,
        )
        return [
            {"id": str(r.id), "score": r.score, "metadata": r.payload or {}}
            for r in results
        ]
    except Exception as exc:
        logger.warning("Qdrant query failed: %s", exc)
        return []


async def delete_vectors(vector_ids: List[str]) -> None:
    """Delete vectors from Qdrant by ID."""
    client = _get_client()
    try:
        from qdrant_client.models import PointIdsList
        await client.delete(
            collection_name=settings.QDRANT_COLLECTION,
            points_selector=PointIdsList(points=vector_ids),
        )
    except Exception as exc:
        logger.error("Qdrant delete failed: %s", exc)
        raise
