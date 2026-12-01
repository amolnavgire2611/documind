# Author: Amol Navgire
# Deployment

## Deployment Topology

```mermaid
flowchart LR
    subgraph Host["Host Machine"]
        subgraph Compose["Docker Compose"]
            PG[(PostgreSQL 16 + pgvector)]
            REDIS[(Redis)]
            API[FastAPI API]
            WORKER[Celery Worker]
            NGINX[nginx Frontend]
        end
    end

    User[User Browser] --> NGINX
    NGINX -->|Proxy /api| API
    API --> PG
    API --> REDIS
    REDIS --> WORKER
    WORKER --> PG
    WORKER --> Vol[(Upload Volume)]
    PG --> Vol
```

## Local Compose

Requirements: Docker Compose v2. Copy the environment template, generate a persistent JWT secret, then start the stack:

```bash
cp .env.example .env
openssl rand -hex 32
# Put the generated value in JWT_SECRET in .env.
docker compose up --build -d
docker compose ps
docker compose logs -f backend worker
```

The development stack uses explicit mock embedding/LLM providers, pgvector PostgreSQL, Redis, the API, Celery worker, and nginx frontend. Open `http://localhost:5173`. It persists PostgreSQL, Redis, and document files in named volumes. `docker compose down -v` deletes these volumes and their data.

The backend container runs `alembic upgrade head` before Uvicorn. The worker starts after API readiness and uses the same database, Redis, and upload volume. Health checks use the database/Redis readiness endpoint.

## Production Compose

Set these values in the deployment environment or `.env`:

- A persistent random `JWT_SECRET` (at least 32 characters).
- A strong `POSTGRES_PASSWORD` and optionally database/user names.
- `APP_ENV=production`.
- `EMBEDDING_PROVIDER=openai-compatible` and `LLM_PROVIDER=openai-compatible`.
- `EMBEDDING_API_KEY`, `LLM_API_KEY`, model names, and dimensions that match the provider.
- `CORS_ORIGINS` for the browser origin.
- `FRONTEND_HOST`/`FRONTEND_PORT` appropriate to the host.
- `NGINX_MAX_BODY_SIZE` at least 1 MB above `MAX_UPLOAD_SIZE_MB` for multipart overhead.

Then start the production overlay:

```bash
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```

Production settings reject mock providers, missing provider keys, and missing JWT secrets. Store secrets in the deployment secret manager rather than source control. The Compose frontend serves HTTP; terminate TLS at a trusted external proxy/load balancer. The nginx config forwards proxy headers, and the API honors them only when `TRUST_PROXY_HEADERS=true`; set that flag only behind a proxy that overwrites client-supplied forwarded headers.

## Services and Ports

| Service | Internal Port | Published | Notes |
|---|---|---|---|
| Frontend/nginx | Configured by `FRONTEND_PORT` (default 5173) | Yes | Bound to loopback by default |
| API | 8000 | No | Not published directly in Compose |
| PostgreSQL | 5432 | No | Not published by default |
| Redis | 6379 | No | With AOF persistence enabled |
| Celery worker | — | No | Shared upload volume, Redis broker/result backend |

## Nginx Behavior

`frontend/nginx.conf` serves the SPA fallback, caches fingerprinted assets, limits request bodies to the configured deployment ceiling, and disables proxy/request buffering for the API so SSE responses can stream. API proxy timeouts permit long-running model responses. Security headers are configured at server and location scope.

## Health and Operations

- `/api/v1/health/live`: process liveness.
- `/api/v1/health/db`: database probe.
- `/api/v1/health/redis`: Redis probe.
- `/api/v1/health/ready`: database + Redis readiness.

Back up PostgreSQL and the document volume together. Redis contains queue/rate-limit state and uses persistence, but PostgreSQL remains the source of truth for documents and jobs. Monitor worker logs for failed jobs and provider errors. API responses avoid returning internal exception details.

### CI/CD Pipeline Flow

```mermaid
flowchart LR
    Code[Code Commit] --> Lint[Lint & Static Analysis]
    Lint --> Test[Backend + Frontend Tests]
    Test --> Build[Build Docker Images]
    Build --> Scan[Vulnerability Scan]
    Scan --> Deploy[Deploy to Staging]
    Deploy --> Verify[Integration Tests]
    Verify --> Prod[Deploy to Production]

    style Code fill:#e1f5fe
    style Prod fill:#e8f5e9,stroke:#1b5e20
    style Scan fill:#fff3e0,stroke:#e65100
```

## Environment-Specific Verification

This repository's available verification used SQLite and mock providers. Run the migration graph and backend suite before building:

```bash
cd backend
.venv/bin/alembic heads
.venv/bin/pytest
cd ../frontend
npm run build
```

Before production use, execute a clean Compose startup, verify Alembic against PostgreSQL 16/pgvector, check worker ingestion and Redis recovery, test SSE through nginx, and validate the real embedding/LLM provider configuration. These runtime checks could not be performed on the current host because Docker and provider credentials are unavailable.
