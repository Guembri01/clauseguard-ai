"""Redis cache client with TTL-based get/set/delete helpers."""

from __future__ import annotations

import json
import logging
from typing import Any, Optional

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)

_redis_pool: Optional[aioredis.Redis] = None


def get_redis() -> aioredis.Redis:
    """Return a shared async Redis connection pool instance."""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_pool


async def cache_get(key: str) -> Optional[Any]:
    """Retrieve a JSON-serialised value from Redis cache.

    Args:
        key: Cache key string.

    Returns:
        Deserialised Python object, or None if the key does not exist.
    """
    try:
        redis = get_redis()
        raw = await redis.get(key)
        if raw is None:
            return None
        return json.loads(raw)
    except Exception as exc:
        logger.warning("Cache GET failed for key %s: %s", key, exc)
        return None


async def cache_set(key: str, value: Any, ttl_seconds: int = 300) -> None:
    """Store a JSON-serialisable value in Redis with a TTL.

    Args:
        key: Cache key string.
        value: JSON-serialisable value to store.
        ttl_seconds: Time-to-live in seconds (default 5 minutes).
    """
    try:
        redis = get_redis()
        await redis.setex(key, ttl_seconds, json.dumps(value, default=str))
    except Exception as exc:
        logger.warning("Cache SET failed for key %s: %s", key, exc)


async def cache_delete(key: str) -> None:
    """Delete a key from the Redis cache.

    Args:
        key: Cache key to remove.
    """
    try:
        redis = get_redis()
        await redis.delete(key)
    except Exception as exc:
        logger.warning("Cache DELETE failed for key %s: %s", key, exc)


async def cache_delete_pattern(pattern: str) -> int:
    """Delete all keys matching a glob pattern.

    Args:
        pattern: Redis glob pattern (e.g., ``"contract:*"``).

    Returns:
        Number of keys deleted.
    """
    try:
        redis = get_redis()
        keys = await redis.keys(pattern)
        if keys:
            return await redis.delete(*keys)
        return 0
    except Exception as exc:
        logger.warning("Cache DELETE PATTERN failed for %s: %s", pattern, exc)
        return 0


async def close_redis() -> None:
    """Close the Redis connection pool (call on application shutdown)."""
    global _redis_pool
    if _redis_pool:
        await _redis_pool.aclose()
        _redis_pool = None
        logger.info("Redis connection pool closed")
