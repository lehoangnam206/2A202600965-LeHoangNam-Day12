"""Redis-backed conversation history storage."""
import json
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from redis import Redis

from app.config import settings
from app.redis_client import require_redis


def _owner_key(session_id: str) -> str:
    return f"session:{session_id}:owner"


def _history_key(session_id: str) -> str:
    return f"session:{session_id}:history"


def create_or_validate_session(
    user_id: str,
    session_id: str | None,
    redis_client: Redis | None = None,
) -> str:
    client = redis_client or require_redis()
    if not session_id:
        session_id = str(uuid.uuid4())
        client.setex(_owner_key(session_id), settings.session_ttl_seconds, user_id)
        return session_id

    owner = client.get(_owner_key(session_id))
    if owner is None:
        client.setex(_owner_key(session_id), settings.session_ttl_seconds, user_id)
        return session_id
    if owner != user_id:
        raise HTTPException(status_code=403, detail="Session belongs to another user")

    client.expire(_owner_key(session_id), settings.session_ttl_seconds)
    client.expire(_history_key(session_id), settings.session_ttl_seconds)
    return session_id


def append_message(
    session_id: str,
    role: str,
    content: str,
    redis_client: Redis | None = None,
) -> None:
    client = redis_client or require_redis()
    message = {
        "role": role,
        "content": content,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    key = _history_key(session_id)
    pipe = client.pipeline()
    pipe.rpush(key, json.dumps(message, ensure_ascii=False))
    pipe.ltrim(key, -20, -1)
    pipe.expire(key, settings.session_ttl_seconds)
    pipe.execute()


def get_history(session_id: str, redis_client: Redis | None = None) -> list[dict]:
    client = redis_client or require_redis()
    messages = client.lrange(_history_key(session_id), 0, -1)
    return [json.loads(item) for item in messages]


def delete_session(user_id: str, session_id: str, redis_client: Redis | None = None) -> None:
    client = redis_client or require_redis()
    owner = client.get(_owner_key(session_id))
    if owner and owner != user_id:
        raise HTTPException(status_code=403, detail="Session belongs to another user")
    client.delete(_owner_key(session_id), _history_key(session_id))
