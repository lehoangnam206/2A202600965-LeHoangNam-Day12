# Day 12 Delivery Report

> **Student Name:** Lê Hoàng Nam  
> **Student ID:** 2A202600965  
> **Date:** 2026-06-12

## Submission Summary

This repository contains the completed Day 12 deployment lab.

Files included for submission:

- `MISSION_ANSWERS.md`: answers for lab Parts 1-5 and final project notes.
- `DEPLOYMENT.md`: local deployment and test report.
- `06-lab-complete/`: final production-ready AI agent source code.

## Mission Answers

Status: Completed.

Covered sections:

- Part 1: Localhost vs Production anti-patterns and comparison table.
- Part 2: Dockerfile, Docker build strategy, multi-stage builds, Docker Compose architecture.
- Part 3: Railway, Render, and Cloud Run deployment notes.
- Part 4: API key authentication, JWT flow, rate limiting, and cost guard.
- Part 5: health checks, readiness checks, graceful shutdown, stateless Redis design, and load balancing.
- Part 6: final production-ready project implementation summary.

## Final Project Source Code

Location:

```text
06-lab-complete/
```

Implemented files:

- `app/main.py`: FastAPI application entry point.
- `app/config.py`: environment-based configuration.
- `app/auth.py`: API key authentication.
- `app/rate_limiter.py`: Redis-backed sliding window rate limiting.
- `app/cost_guard.py`: Redis-backed monthly budget protection.
- `app/session_store.py`: Redis-backed conversation history.
- `app/redis_client.py`: shared Redis connection helper.
- `utils/mock_llm.py`: mock LLM used for offline/local testing.
- `Dockerfile`: multi-stage production image with non-root user.
- `docker-compose.yml`: full stack with agent, Redis, and Nginx.
- `nginx.conf`: reverse proxy and load balancer.
- `.env.example`: safe environment template.
- `.dockerignore`: excludes secrets, cache, and unnecessary files.
- `railway.toml`: optional Railway deployment config.
- `render.yaml`: optional Render deployment config.

## Requirements Checklist

- [x] All code runs without errors.
- [x] Multi-stage Dockerfile.
- [x] API key authentication.
- [x] Rate limiting: 10 requests/minute per user.
- [x] Cost guard: 10 USD/month per user.
- [x] Health check endpoint: `GET /health`.
- [x] Readiness endpoint: `GET /ready`.
- [x] Graceful shutdown.
- [x] Stateless design with Redis.
- [x] No hardcoded real secrets.
- [x] Structured JSON logging.
- [x] Docker Compose stack with Redis and Nginx.

## Local Runtime Validation

Platform:

```text
Docker Desktop + WSL + Docker Compose
```

Command used:

```bash
cd /mnt/c/Users/naml4/day12_ha-tang-cloud_va_deployment/06-lab-complete
docker compose up --build --scale agent=3
```

Running containers verified in Docker Desktop:

- `redis-1`
- `agent-1`
- `agent-2`
- `agent-3`
- `nginx-1`

This confirms the intended production-like architecture:

```text
Client -> Nginx -> 3 Agent instances -> Redis
```

## Endpoint Tests

### Health Check

Command:

```bash
curl http://localhost/health
```

Observed result:

```text
"status":"ok"
"checks":{"redis":"ok","llm":"mock"}
```

### Readiness Check

Command:

```bash
curl http://localhost/ready
```

Observed result:

```text
"ready":true
```

### Authentication Required

Command:

```bash
curl http://localhost/ask
```

Observed result:

```text
401 Unauthorized
```

### API Call With Authentication

Command:

```bash
curl -X POST http://localhost/ask \
  -H "X-API-Key: dev-key-change-me" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test","question":"What is Docker?"}'
```

Observed result:

```text
The response includes answer, session_id, rate_limit, usage, and budget_remaining_usd.
```

### Rate Limiting

Command:

```bash
for i in {1..15}; do
  curl -s -X POST http://localhost/ask \
    -H "X-API-Key: dev-key-change-me" \
    -H "Content-Type: application/json" \
    -d "{\"user_id\":\"rate-test\",\"question\":\"test $i\"}"
  echo
done
```

Observed result:

```text
Requests 1-10 succeed.
Request 11+ returns "Rate limit exceeded" with HTTP 429.
```

## Production Readiness Checker

Command:

```bash
python3 check_production_ready.py
```

Result:

```text
24/24 checks passed (100%)
```

Validated items:

- Required files exist.
- `.env` is ignored.
- No hardcoded real secrets.
- `/health` endpoint exists.
- `/ready` endpoint exists.
- Authentication is implemented.
- Rate limiting is implemented.
- Redis-backed stateless design is implemented.
- Graceful shutdown with `SIGTERM` is implemented.
- Structured JSON logging is implemented.
- Docker multi-stage build is implemented.
- Non-root Docker user is configured.
- Docker `HEALTHCHECK` is configured.
- Slim base image is used.
- `.dockerignore` covers `.env` and `__pycache__`.

## Deployment Status

Required validation was completed locally using Docker Compose.

Local service URL:

```text
http://localhost
```

Cloud deployment is optional for this submission. The repository still includes Railway and Render config files if a public URL is needed later.

## Final Submission Notes

The project is ready to submit.

Before final submission, fill in:

- Student Name
- Student ID
- GitHub repository URL, if required by the instructor
