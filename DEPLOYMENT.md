# Deployment Information

## Service URL

Local Docker Compose service:

```text
http://localhost
```

Cloud public URL is not required by the instructor for this submission. Railway and Render configs are still included for cloud deployment:

- `06-lab-complete/railway.toml`
- `06-lab-complete/render.yaml`

## Platform

Docker Desktop + WSL + Docker Compose.

Runtime stack:

```text
Client -> Nginx -> 3 Agent instances -> Redis
```

Running containers verified in Docker Desktop:

- `redis-1`
- `agent-1`
- `agent-2`
- `agent-3`
- `nginx-1`

## Production Readiness

The project passed the production readiness checker:

```text
Result: 24/24 checks passed (100%)
```

## Environment Variables Set

Local `.env` is copied from `.env.example`.

Important values:

```text
ENVIRONMENT=development/staging
PORT=8000
REDIS_URL=redis://redis:6379/0
AGENT_API_KEY=dev-key-change-me
JWT_SECRET=dev-jwt-secret-change-in-production
RATE_LIMIT_PER_MINUTE=10
RATE_LIMIT_WINDOW_SECONDS=60
MONTHLY_BUDGET_USD=10.0
LOG_LEVEL=INFO
```

## Test Commands And Results

Start the stack:

```bash
cd /mnt/c/Users/naml4/day12_ha-tang-cloud_va_deployment/06-lab-complete
cp .env.example .env
docker compose up --build --scale agent=3
```

Health check:

```bash
curl http://localhost/health
```

Observed result:

```text
"status":"ok"
"checks":{"redis":"ok","llm":"mock"}
```

Readiness check:

```bash
curl http://localhost/ready
```

Observed result:

```text
"ready":true
```

Authentication required:

```bash
curl http://localhost/ask
```

Expected/observed result:

```text
401 Unauthorized
```

API test with authentication:

```bash
curl -X POST http://localhost/ask \
  -H "X-API-Key: dev-key-change-me" \
  -H "Content-Type: application/json" \
  -d '{"user_id":"test","question":"What is Docker?"}'
```

Observed result:

```text
Response includes answer, session_id, rate_limit, usage, and budget_remaining_usd.
```

Rate limiting:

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

## Optional Cloud Deploy Commands

Railway:

```bash
cd 06-lab-complete
railway login
railway init
railway variables set ENVIRONMENT=production
railway variables set REDIS_URL=<railway-redis-url>
railway variables set AGENT_API_KEY=<strong-secret>
railway variables set JWT_SECRET=<strong-secret>
railway variables set RATE_LIMIT_PER_MINUTE=10
railway variables set MONTHLY_BUDGET_USD=10
railway up
railway domain
```

Render:

1. Push this repository to GitHub.
2. Open Render Dashboard.
3. New -> Blueprint.
4. Select the repository.
5. Render reads `06-lab-complete/render.yaml`.
6. Deploy.
