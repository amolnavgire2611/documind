# Author: Amol Navgire
# Environment Setup

## Setup Flow

```mermaid
flowchart TD
    E1[Install Prerequisites: Python 3.12, Node 24+] --> E2[Backend: venv + pip install]
    E2 --> E3[Configure .env with JWT_SECRET]
    E3 --> E4[Run Alembic Migrations]
    E4 --> E5[Start Uvicorn API]
    E5 --> E6[Frontend: npm install + npm run dev]
    E6 --> E7[Verify Health at :8000 and :5173]
    E7 --> E8[Run Tests: pytest + build]
    E8 --> E9[Optional: Docker Compose Full Stack]

    style E1 fill:#e1f5fe
    style E2 fill:#fff3e0
    style E3 fill:#f3e5f5
    style E4 fill:#e8f5e9
    style E5 fill:#fce4ec
    style E6 fill:#f1f8e9
    style E7 fill:#e8f5e9,stroke:#1b5e20
    style E8 fill:#e8f5e9,stroke:#1b5e20
    style E9 fill:#fff3e0
```

## Prerequisites

- Python 3.12, Node 20+, (optional) Docker, Redis, PostgreSQL 16 + pgvector

## Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cp ../.env.example ../.env
# set JWT_SECRET: openssl rand -hex 32
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs: http://localhost:8000/api/docs

## Frontend

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

## Tests

```bash
cd backend && .venv/bin/pytest
cd frontend && npm run test && npm run build
```

## Docker (full stack)

```bash
cp .env.example .env
# set JWT_SECRET and POSTGRES_PASSWORD
docker compose up --build
```

Starts pgvector Postgres, Redis, API, Celery worker, frontend/nginx.

## Production

```bash
APP_ENV=production
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```

Rejects mock providers and missing keys; set CORS_ORIGINS, DB password, TLS upstream.

### Environment Decision Matrix

| Environment | Database | Providers | Queue | Use Case |
|---|---|---|---|---|
| Local Dev | SQLite | Mock | In-process fallback | Development & testing |
| Docker Compose | PostgreSQL + pgvector | Mock or Real | Redis + Celery | Staging & production |
| Production | PostgreSQL + pgvector | Real (required) | Redis + Celery | Production workloads |

### Environment Setup Flow

```mermaid
flowchart TD
    Prereq[Install Prerequisites] --> Backend[Backend Setup]
    Backend --> Env[Configure .env]
    Env --> Migrate[Alembic Migrations]
    Migrate --> Start[Start Uvicorn]
    Start --> Frontend[Frontend Setup]
    Frontend --> Verify[Verify Health Endpoints]
    Verify --> Test[Run Tests]
    Test --> Docker[Optional: Docker Compose]

    style Prereq fill:#e1f5fe
    style Verify fill:#e8f5e9,stroke:#1b5e20
    style Docker fill:#fce4ec,stroke:#880e4f
```

## Optional

- OCR: install Tesseract + Pillow + pytesseract
- Redis/Celery for durable async processing
- PostgreSQL/pgvector for production retrieval
