"""Shared Redis client helpers."""
from functools import lru_cache

import redis
from fastapi import HTTPException

from app.config import settings


@lru_cache
def get_redis() -> redis.Redis:
    return redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
    )


def require_redis() -> redis.Redis:
    client = get_redis()
    try:
        client.ping()
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail=f"Redis unavailable: {exc}") from exc
    return client
