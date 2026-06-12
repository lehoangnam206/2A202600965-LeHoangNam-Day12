# Lab 12 - Complete Production Agent

Production-ready AI agent combining the Day 12 requirements:

- Docker multi-stage build
- Config from environment variables
- API key authentication
- Redis-backed rate limiting: 10 requests/minute/user
- Redis-backed cost guard: $10/month/user
- Redis-backed conversation history for stateless scaling
- Health and readiness endpoints
- Graceful shutdown through FastAPI lifespan/uvicorn
- Structured JSON logging
- Railway and Render deployment config

## Structure

```text
06-lab-complete/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── auth.py
│   ├── rate_limiter.py
│   ├── cost_guard.py
│   ├── redis_client.py
│   └── session_store.py
├── utils/
│   └── mock_llm.py
├── Dockerfile
├── docker-compose.yml
├── nginx.conf
├── railway.toml
├── render.yaml
├── .env.example
├── .dockerignore
└── requirements.txt
```

## Run Locally

```bash
cp .env.example .env
docker compose up --build --scale agent=3
```

The stack exposes Nginx on port 80:

```bash
curl http://localhost/health
curl http://localhost/ready
```

Test the protected agent endpoint:

```bash
curl -X POST http://localhost/ask \
  -H "X-API-Key: dev-key-change-me" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test-user","question":"What is Docker?"}'
```

Continue a conversation by reusing the returned `session_id`:

```bash
curl -X POST http://localhost/ask \
  -H "X-API-Key: dev-key-change-me" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test-user","session_id":"<SESSION_ID>","question":"Tell me more"}'
```

## Required Environment Variables

```text
PORT=8000
REDIS_URL=redis://redis:6379/0
AGENT_API_KEY=<strong-secret>
JWT_SECRET=<strong-secret>
RATE_LIMIT_PER_MINUTE=10
MONTHLY_BUDGET_USD=10.0
LOG_LEVEL=INFO
```

## Deploy Railway

1. Add a Redis service/plugin in Railway.
2. Set variables:

```bash
railway variables set ENVIRONMENT=production
railway variables set AGENT_API_KEY=<strong-secret>
railway variables set JWT_SECRET=<strong-secret>
railway variables set REDIS_URL=<railway-redis-url>
railway variables set RATE_LIMIT_PER_MINUTE=10
railway variables set MONTHLY_BUDGET_USD=10
```

3. Deploy:

```bash
railway up
railway domain
```

## Deploy Render

Use `render.yaml` as a Blueprint. It creates:

- Docker web service
- Redis service
- generated `AGENT_API_KEY`
- generated `JWT_SECRET`

After deploy, copy the generated API key from the Render dashboard for testing.

## Production Readiness Check

```bash
python check_production_ready.py
```
