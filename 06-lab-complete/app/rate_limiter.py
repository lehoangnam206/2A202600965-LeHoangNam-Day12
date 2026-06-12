"""Redis-backed sliding window rate limiting."""
import time
import uuid

from fastapi import HTTPException
from redis import Redis

from app.config import settings
from app.redis_client import require_redis


def check_rate_limit(user_id: str, redis_client: Redis | None = None) -> dict:
    """Allow at most RATE_LIMIT_PER_MINUTE requests per user per window."""
    client = redis_client or require_redis()
    now = time.time()
    window_start = now - settings.rate_limit_window_seconds
    key = f"rate:{user_id}"

    pipe = client.pipeline()
    pipe.zremrangebyscore(key, 0, window_start)
    pipe.zcard(key)
    _, current_count = pipe.execute()

    if int(current_count) >= settings.rate_limit_per_minute:
        oldest = client.zrange(key, 0, 0, withscores=True)
        retry_after = settings.rate_limit_window_seconds
        if oldest:
            retry_after = max(1, int(oldest[0][1] + settings.rate_limit_window_seconds - now) + 1)
        raise HTTPException(
            status_code=429,
            detail={
                "error": "Rate limit exceeded",
                "limit": settings.rate_limit_per_minute,
                "window_seconds": settings.rate_limit_window_seconds,
                "retry_after_seconds": retry_after,
            },
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(settings.rate_limit_per_minute),
                "X-RateLimit-Remaining": "0",
            },
        )

    member = f"{now}:{uuid.uuid4().hex}"
    pipe = client.pipeline()
    pipe.zadd(key, {member: now})
    pipe.expire(key, settings.rate_limit_window_seconds * 2)
    pipe.execute()

    remaining = settings.rate_limit_per_minute - int(current_count) - 1
    return {
        "limit": settings.rate_limit_per_minute,
        "remaining": max(0, remaining),
        "window_seconds": settings.rate_limit_window_seconds,
    }
