"""Redis-backed monthly LLM budget protection."""
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import HTTPException
from redis import Redis

from app.config import settings
from app.redis_client import require_redis


@dataclass(frozen=True)
class UsageSummary:
    user_id: str
    month: str
    requests: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    budget_usd: float

    @property
    def remaining_usd(self) -> float:
        return max(0.0, self.budget_usd - self.cost_usd)


def current_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    input_cost = (input_tokens / 1000) * settings.input_price_per_1k_tokens
    output_cost = (output_tokens / 1000) * settings.output_price_per_1k_tokens
    return round(input_cost + output_cost, 8)


def _usage_key(user_id: str, month: str | None = None) -> str:
    return f"budget:{user_id}:{month or current_month()}"


def get_usage(user_id: str, redis_client: Redis | None = None) -> UsageSummary:
    client = redis_client or require_redis()
    month = current_month()
    raw = client.hgetall(_usage_key(user_id, month))
    return UsageSummary(
        user_id=user_id,
        month=month,
        requests=int(raw.get("requests", 0) or 0),
        input_tokens=int(raw.get("input_tokens", 0) or 0),
        output_tokens=int(raw.get("output_tokens", 0) or 0),
        cost_usd=float(raw.get("cost_usd", 0) or 0),
        budget_usd=settings.monthly_budget_usd,
    )


def check_budget(user_id: str, estimated_cost_usd: float, redis_client: Redis | None = None) -> UsageSummary:
    """Raise 402 when the next LLM call would exceed the monthly budget."""
    usage = get_usage(user_id, redis_client)
    if usage.cost_usd + estimated_cost_usd > settings.monthly_budget_usd:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "Monthly budget exceeded",
                "used_usd": round(usage.cost_usd, 6),
                "estimated_next_cost_usd": round(estimated_cost_usd, 6),
                "budget_usd": settings.monthly_budget_usd,
                "resets_at": "next UTC month",
            },
        )
    return usage


def record_usage(
    user_id: str,
    input_tokens: int,
    output_tokens: int,
    redis_client: Redis | None = None,
) -> UsageSummary:
    client = redis_client or require_redis()
    cost = estimate_cost(input_tokens, output_tokens)
    key = _usage_key(user_id)

    pipe = client.pipeline()
    pipe.hincrby(key, "requests", 1)
    pipe.hincrby(key, "input_tokens", input_tokens)
    pipe.hincrby(key, "output_tokens", output_tokens)
    pipe.hincrbyfloat(key, "cost_usd", cost)
    pipe.expire(key, 45 * 24 * 60 * 60)
    pipe.execute()
    return get_usage(user_id, client)
