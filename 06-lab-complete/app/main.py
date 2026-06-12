"""
Production AI Agent: Day 12 final project.

Features:
  - 12-Factor config from environment variables
  - API key authentication
  - Redis-backed rate limiting: 10 req/min/user by default
  - Redis-backed monthly budget guard: $10/user/month by default
  - Redis-backed conversation history for stateless scaling
  - Health/readiness checks, structured logging, graceful shutdown
"""
import asyncio
import json
import logging
import signal
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import redis
import uvicorn

from app.auth import verify_api_key
from app.config import settings
from app.cost_guard import check_budget, estimate_cost, get_usage, record_usage
from app.rate_limiter import check_rate_limit
from app.redis_client import get_redis, require_redis
from app.session_store import (
    append_message,
    create_or_validate_session,
    delete_session,
    get_history,
)
from utils.mock_llm import ask as llm_ask


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
        }
        if isinstance(record.msg, dict):
            payload.update(record.msg)
        else:
            payload["message"] = record.getMessage()
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


handler = logging.StreamHandler()
handler.setFormatter(JSONFormatter())
root_logger = logging.getLogger()
root_logger.handlers.clear()
root_logger.addHandler(handler)
root_logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger(__name__)

START_TIME = time.time()
_is_ready = False
_in_flight_requests = 0
_request_count = 0
_error_count = 0


def _json_log(event: str, level: int = logging.INFO, **fields) -> None:
    logger.log(level, {"event": event, **fields})


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _is_ready
    _json_log(
        "startup",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )
    try:
        get_redis().ping()
        _is_ready = True
        _json_log("ready", redis="connected")
    except redis.RedisError as exc:
        _is_ready = False
        _json_log("startup_failed", level=logging.ERROR, redis_error=str(exc))

    yield

    _is_ready = False
    timeout_seconds = 30
    waited = 0
    while _in_flight_requests > 0 and waited < timeout_seconds:
        _json_log("shutdown_wait", in_flight_requests=_in_flight_requests)
        await asyncio.sleep(1)
        waited += 1
    _json_log("shutdown_complete", waited_seconds=waited)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def request_middleware(request: Request, call_next):
    global _in_flight_requests, _request_count, _error_count
    started = time.time()
    _in_flight_requests += 1
    _request_count += 1
    try:
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if "server" in response.headers:
            del response.headers["server"]
        _json_log(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.time() - started) * 1000, 1),
        )
        return response
    except Exception:
        _error_count += 1
        raise
    finally:
        _in_flight_requests -= 1


class AskRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=80)
    question: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=120)


class AskResponse(BaseModel):
    user_id: str
    session_id: str
    question: str
    answer: str
    model: str
    turn: int
    rate_limit: dict
    usage: dict
    timestamp: str


@app.get("/", tags=["Info"])
def root():
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "endpoints": {
            "ask": "POST /ask (requires X-API-Key)",
            "history": "GET /chat/{session_id}/history?user_id=<id>",
            "health": "GET /health",
            "ready": "GET /ready",
            "metrics": "GET /metrics (requires X-API-Key)",
        },
    }


@app.post("/ask", response_model=AskResponse, tags=["Agent"])
def ask_agent(body: AskRequest, request: Request, _api_key: str = Depends(verify_api_key)):
    """Ask the agent and persist conversation history in Redis."""
    if not _is_ready:
        raise HTTPException(status_code=503, detail="Agent is not ready")

    redis_client = require_redis()
    rate_info = check_rate_limit(body.user_id, redis_client)

    input_tokens = len(body.question.split()) * 2
    estimated_output_tokens = min(400, max(80, input_tokens * 4))
    estimated_cost = estimate_cost(input_tokens, estimated_output_tokens)
    check_budget(body.user_id, estimated_cost, redis_client)

    session_id = create_or_validate_session(body.user_id, body.session_id, redis_client)
    history_before = get_history(session_id, redis_client)
    append_message(session_id, "user", body.question, redis_client)

    _json_log(
        "agent_call",
        user_id=body.user_id,
        session_id=session_id,
        question_length=len(body.question),
        client_ip=str(request.client.host) if request.client else "unknown",
    )

    answer = llm_ask(body.question)
    append_message(session_id, "assistant", answer, redis_client)

    output_tokens = len(answer.split()) * 2
    usage = record_usage(body.user_id, input_tokens, output_tokens, redis_client)
    turn = len([msg for msg in history_before if msg.get("role") == "user"]) + 1

    return AskResponse(
        user_id=body.user_id,
        session_id=session_id,
        question=body.question,
        answer=answer,
        model=settings.llm_model,
        turn=turn,
        rate_limit=rate_info,
        usage={
            "month": usage.month,
            "cost_usd": round(usage.cost_usd, 6),
            "budget_usd": usage.budget_usd,
            "budget_remaining_usd": round(usage.remaining_usd, 6),
        },
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/ask", tags=["Agent"])
def ask_requires_post(_api_key: str = Depends(verify_api_key)):
    raise HTTPException(status_code=405, detail="Use POST /ask with a JSON body")


@app.get("/chat/{session_id}/history", tags=["Agent"])
def chat_history(
    session_id: str,
    user_id: str = Query(..., min_length=1),
    _api_key: str = Depends(verify_api_key),
):
    redis_client = require_redis()
    create_or_validate_session(user_id, session_id, redis_client)
    messages = get_history(session_id, redis_client)
    return {"session_id": session_id, "user_id": user_id, "messages": messages, "count": len(messages)}


@app.delete("/chat/{session_id}", tags=["Agent"])
def remove_chat(
    session_id: str,
    user_id: str = Query(..., min_length=1),
    _api_key: str = Depends(verify_api_key),
):
    delete_session(user_id, session_id)
    return {"deleted": session_id, "user_id": user_id}


@app.get("/health", tags=["Operations"])
def health():
    redis_status = "unknown"
    try:
        get_redis().ping()
        redis_status = "ok"
    except redis.RedisError:
        redis_status = "degraded"

    return {
        "status": "ok",
        "version": settings.app_version,
        "environment": settings.environment,
        "uptime_seconds": round(time.time() - START_TIME, 1),
        "total_requests": _request_count,
        "checks": {
            "redis": redis_status,
            "llm": "mock" if not settings.openai_api_key else settings.llm_model,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/ready", tags=["Operations"])
def ready():
    if not _is_ready:
        raise HTTPException(status_code=503, detail="Agent not ready")
    require_redis()
    return {"ready": True, "in_flight_requests": _in_flight_requests}


@app.get("/metrics", tags=["Operations"])
def metrics(user_id: str = Query("default"), _api_key: str = Depends(verify_api_key)):
    usage = get_usage(user_id)
    return {
        "uptime_seconds": round(time.time() - START_TIME, 1),
        "total_requests": _request_count,
        "error_count": _error_count,
        "in_flight_requests": _in_flight_requests,
        "user_usage": {
            "user_id": user_id,
            "month": usage.month,
            "requests": usage.requests,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "cost_usd": round(usage.cost_usd, 6),
            "budget_usd": usage.budget_usd,
            "budget_remaining_usd": round(usage.remaining_usd, 6),
        },
    }


def _handle_signal(signum, _frame):
    _json_log("signal_received", signal=signum)


if __name__ == "__main__":
    _json_log("server_start", host=settings.host, port=settings.port)
    signal.signal(signal.SIGTERM, _handle_signal)
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        timeout_graceful_shutdown=30,
    )
