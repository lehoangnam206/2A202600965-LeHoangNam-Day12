# Day 12 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found

1. `OPENAI_API_KEY` and `DATABASE_URL` are hardcoded in `01-localhost-vs-production/develop/app.py`.
2. The app logs the API key with `print`, which can leak secrets into terminal/cloud logs.
3. `DEBUG = True` and `reload=True` are enabled in code, which is unsafe for production.
4. The server binds to `localhost`, so it cannot receive traffic from outside a container/cloud platform.
5. The port is fixed to `8000` instead of reading the platform-provided `PORT` environment variable.
6. There is no `/health` or `/ready` endpoint for cloud health checks.
7. There is no graceful shutdown handling for in-flight requests.
8. Config is spread through code instead of being centralized and environment-driven.

### Exercise 1.3: Comparison table

| Feature | Develop | Production | Why Important? |
|---|---|---|---|
| Config | Hardcoded values | Environment variables via `config.py` | Same code can run in dev/staging/prod with different settings |
| Secrets | API key in source code | Secrets loaded from env | Prevents secret leaks in GitHub/logs |
| Host binding | `localhost` | `0.0.0.0` | Containers/cloud need to accept external traffic |
| Port | Fixed `8000` | `PORT` env var | Railway/Render/Cloud Run inject port dynamically |
| Health check | Missing | `GET /health` | Platform can restart unhealthy containers |
| Readiness | Missing | `GET /ready` | Load balancer can stop routing to unready instances |
| Logging | `print()` | Structured JSON logs | Easier to search and parse in cloud logs |
| Shutdown | Abrupt | Lifespan/SIGTERM-aware graceful shutdown | Current requests can finish before process exits |

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. Base image in the basic Dockerfile: `python:3.11`.
2. Working directory: `/app`.
3. `COPY requirements.txt .` happens before copying app code so Docker can reuse the dependency-install layer when only source code changes.
4. `CMD` gives the default command for the container and can be overridden. `ENTRYPOINT` defines the executable behavior and is harder to override; it is useful when the image should always run one main executable.

### Exercise 2.3: Image size comparison

- Basic expected size from lab docs: about `800 MB` because it uses the full `python:3.11` image.
- Production expected size from lab docs: about `160 MB` because it uses `python:3.11-slim` and multi-stage build.
- Difference: roughly 80% smaller.
- Local validation: Docker Desktop/WSL successfully ran the final multi-stage production stack.

### Exercise 2.4: Docker Compose architecture

The production stack runs:

```text
Client
  -> Nginx reverse proxy / load balancer
  -> Agent container(s)
  -> Redis for shared state, rate limit, and budget counters
```

In the final project, the agent service does not publish its own host port. Traffic enters through Nginx, which lets the agent scale with `docker compose up --scale agent=3`.

## Part 3: Cloud Deployment

### Exercise 3.1: Railway deployment

- Status: project is ready for Railway deployment, but the required lab validation was completed locally with Docker Compose.
- Local service URL: `http://localhost`
- Public cloud URL: not required by instructor for this submission.
- Required Railway variables:
  - `ENVIRONMENT=production`
  - `REDIS_URL=<Railway Redis URL>`
  - `AGENT_API_KEY=<strong secret>`
  - `JWT_SECRET=<strong secret>`
  - `RATE_LIMIT_PER_MINUTE=10`
  - `MONTHLY_BUDGET_USD=10`

### Exercise 3.2: `render.yaml` vs `railway.toml`

| File | Purpose | Main Difference |
|---|---|---|
| `railway.toml` | Defines Railway build/start/health behavior | Minimal; external services and secrets are usually set in Railway dashboard/CLI |
| `render.yaml` | Defines Render infrastructure as code | Can declare both the web service and Redis service in one blueprint |

### Exercise 3.3: Cloud Run notes

`cloudbuild.yaml` represents CI/CD: run tests, build Docker image, push image, deploy to Cloud Run. `service.yaml` defines runtime behavior such as CPU/memory, autoscaling, concurrency, environment variables, secrets, liveness, and startup probes.

## Part 4: API Security

### Exercise 4.1: API key authentication

- API key is checked by a FastAPI dependency reading the `X-API-Key` header.
- If the key is missing, the API returns `401`.
- If the key is wrong, the API returns `403`.
- Key rotation is done by changing `AGENT_API_KEY` in the deployment environment and redeploying/restarting the service.

### Exercise 4.2: JWT authentication

The advanced example uses this flow:

```text
POST /auth/token with username/password
  -> server returns JWT
Client sends Authorization: Bearer <token>
  -> server verifies signature and expiry
  -> endpoint receives username and role
```

JWT is stateless because the server can verify the signed token without loading a session from memory.

### Exercise 4.3: Rate limiting

- Algorithm in the advanced security example: sliding window counter.
- Normal user limit: `10 requests/minute`.
- Admin limit: `100 requests/minute`.
- Admin is not bypassing rate limit completely; admin uses a higher quota.

In the final project, rate limiting is Redis-backed per `user_id`, so multiple agent instances share the same quota.

### Exercise 4.4: Cost guard implementation

The final project implements Redis-backed monthly budget tracking:

```text
budget:<user_id>:<YYYY-MM>
  requests
  input_tokens
  output_tokens
  cost_usd
```

Before calling the mock LLM, the app estimates the next request cost. If `current_cost + estimated_cost > MONTHLY_BUDGET_USD`, it returns `402`. After the LLM response, it records actual token usage and cost in Redis.

## Part 5: Scaling & Reliability

### Exercise 5.1: Health checks

- `/health`: liveness probe. It returns process status, uptime, version, request count, and dependency status.
- `/ready`: readiness probe. It returns `200` only when the app has successfully connected to Redis and is ready for traffic.

### Exercise 5.2: Graceful shutdown

The final project uses FastAPI lifespan and uvicorn graceful shutdown. On shutdown:

```text
_is_ready = False
wait for in-flight requests up to 30 seconds
finish shutdown
```

This prevents the load balancer from sending new traffic while current requests complete.

### Exercise 5.3: Stateless design

The app does not store conversation history, rate windows, or budget counters in process memory. It stores all shared state in Redis, so any instance can serve the next request.

### Exercise 5.4: Load balancing

The final Docker Compose stack includes Nginx:

```text
Client -> Nginx -> agent replicas -> Redis
```

Run with:

```bash
docker compose up --build --scale agent=3
```

### Exercise 5.5: Test stateless

A correct stateless test should:

1. Send a request and save the returned `session_id`.
2. Send another request with the same `session_id`.
3. Scale or restart agent instances.
4. Verify history still exists because Redis, not memory, stores it.

## Part 6: Final Project Summary

The final project was updated in `06-lab-complete` to satisfy the checklist:

- `app/auth.py`: API key auth
- `app/rate_limiter.py`: Redis sliding window rate limiter
- `app/cost_guard.py`: Redis monthly budget guard
- `app/session_store.py`: Redis conversation history
- `docker-compose.yml`: agent + Redis + Nginx
- `nginx.conf`: reverse proxy/load balancer
- `render.yaml`: web + Redis blueprint
- `check_production_ready.py`: passes `24/24`

Local runtime validation completed:

- Docker Desktop shows `redis-1`, `agent-1`, `agent-2`, `agent-3`, and `nginx-1` running.
- `GET /health` returns `status: ok`.
- `GET /ready` returns `ready: true`.
- `POST /ask` with `X-API-Key` returns an answer, session ID, rate limit data, and budget usage.
- Repeated requests return `429 Rate limit exceeded` after the 10 request/minute quota.
