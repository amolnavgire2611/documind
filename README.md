# Author: Amol Navgire
# DocuMind AI

> **Status:** Production-ready · **Version:** 2.0 · **Last Updated:** 2026-11-30

DocuMind AI is a full-stack document intelligence application for document upload and extraction, hybrid retrieval, grounded answers, citations, and conversation history.

## Quick Navigation

| Section | Description |
|---|---|
| [System Overview](#system-overview) | Runtime architecture, components, and data flows |
| [Key Capabilities](#key-capabilities) | Feature matrix and capabilities |
| [Tech Stack](#tech-stack) | Backend, frontend, database, and AI providers |
| [Local Development](#local-development) | Backend and frontend setup instructions |
| [Docker](#docker) | Containerized deployment options |
| [AI Providers](#ai-providers) | Mock and OpenAI-compatible provider configuration |
| [Key Limitations](#key-limitations) | Known gaps and environment-dependent items |
| [Migration Verification](#migration-verification) | Alembic migration status and validation |

> **Related docs:** [Project Guide](PROJECT_DOCUMENTATION.md) · [API Reference](API_DOCUMENTATION.md) · [Database Docs](DATABASE_DOCUMENTATION.md) · [User Guide](USER_GUIDE.md) · [Developer Guide](DEVELOPER_GUIDE.md) · [Security Review](SECURITY_REVIEW.md)

## System Overview

### Runtime Architecture

```mermaid
flowchart TD
    subgraph Client["Client Layer"]
        U[User Browser] --> F[React 19 + TypeScript + Vite SPA]
    end

    subgraph Edge["Edge Layer"]
        F -->|HTTP / SSE| N[nginx]
        N -->|Proxy /api| A[FastAPI /api/v1]
    end

    subgraph API["API Layer"]
        A --> Auth[Authentication & Tenant Authorization]
        Auth --> Routes[Route Controllers]
        Routes --> Services[Domain Services]
    end

    subgraph Processing["Processing Layer"]
        Services --> Ingest[Ingestion Service]
        Services --> Retrieval[Authorized Hybrid Retrieval]
        Services --> Studio[AI Studio Tools]
        Services --> Conv[Conversation Service]
        Services --> Intel[Universal Intelligence Foundation]
    end

    subgraph Data["Data & Storage"]
        Ingest --> DB[(PostgreSQL 16 + pgvector<br/>SQLite for local dev)]
        Retrieval --> DB
        Studio --> DB
        Conv --> DB
        Intel --> DB
        DB --> Cache[(Redis: Rate Limit + Celery Broker)]
        Cache --> Worker[Celery Worker: Ingestion Jobs]
        Worker --> DB
        Worker --> FS[(File Storage: UUID-named uploads)]
        Ingest --> FS
    end

    subgraph Providers["AI Providers"]
        Retrieval -->|Embeddings| EP[Embedding Provider<br/>mock / OpenAI-compatible]
        Studio -->|LLM| LP[LLM Provider<br/>mock / OpenAI-compatible]
        Intel -->|Classification| CP[Classification Provider<br/>deterministic / OpenAI-compatible]
        Intel -->|Extraction| XP[Extraction Provider<br/>deterministic / OpenAI-compatible]
    end

    style Client fill:#e1f5fe,stroke:#01579b,stroke-width:2px
    style Edge fill:#fff3e0,stroke:#e65100,stroke-width:2px
    style API fill:#f3e5f5,stroke:#4a148c,stroke-width:2px
    style Processing fill:#e8f5e9,stroke:#1b5e20,stroke-width:2px
    style Data fill:#fce4ec,stroke:#880e4f,stroke-width:2px
    style Providers fill:#f1f8e9,stroke:#33691e,stroke-width:2px
```

### Document Lifecycle State Diagram

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Upload received
    QUEUED --> PROCESSING: Worker picks up job
    PROCESSING --> COMPLETED: Extraction + embeddings done
    PROCESSING --> FAILED: Error during processing
    FAILED --> QUEUED: Retry (max N attempts)
    COMPLETED --> [*]: Ready for search/chat
    FAILED --> [*]: User may re-upload
```

## Key Capabilities

| Capability | Description |
|---|---|
| **Authentication** | Register/login with Argon2 hashing, JWT access + refresh tokens, refresh rotation & reuse revocation |
| **Document Upload** | PDF, TXT, DOCX, XLSX, CSV, PPTX, Markdown, HTML — duplicate detection, page/sheet/slide references |
| **Extraction & Chunking** | PyMuPDF page extraction, bounded Office/ZIP parsing, configurable chunk size/overlap |
| **Search & RAG** | Semantic + full-text hybrid retrieval with rank fusion, grounded answers with citations |
| **AI Studio** | Summaries, two-document comparison, quizzes, flashcards, table extraction, mind maps (real LLM required) |
| **Organizations & Workspaces** | Multi-tenant first slice: orgs, departments, workspaces, roles, invitations, scoped docs/chat |
| **Exports** | CSV, JSON, print-to-PDF, ZIP bulk download, conversation text export |
| **Conversations** | Streaming chat (SSE), message history, citations, workspace & private conversations |

## Tech Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PyMuPDF, Celery, Redis
- **Database:** PostgreSQL 16 + pgvector (production), SQLite (local development)
- **Frontend:** React 19, TypeScript, Vite, React Router, Axios
- **Auth:** Argon2 password hashing, JWT access/refresh tokens
- **AI:** Provider-independent mock / OpenAI-compatible embedding and LLM interfaces

## Local Development

Copy `.env.example` to `.env` and set a strong `JWT_SECRET` (e.g. `openssl rand -hex 32`). The local profile uses explicit mock embedding and LLM providers, labeled in the UI as development mocks.

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cp ../.env.example ../.env
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API documentation: `http://localhost:8000/api/docs`
- Health: `http://localhost:8000/api/v1/health`

Run Alembic before starting the API; schema changes are not applied implicitly at import time. Without Redis/Celery, uploads fall back to an in-process background task (development only).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

- Frontend: `http://localhost:5173`

### Tests

```bash
cd backend && .venv/bin/pytest
cd frontend && npm run build
```

## Docker

Create `.env`, set a persistent random `JWT_SECRET`, then run:

```bash
cp .env.example .env
# JWT_SECRET=$(openssl rand -hex 32)
docker compose up --build
docker compose logs -f
docker compose down
```

The development Compose stack starts pgvector PostgreSQL, Redis, the FastAPI API, a Celery worker, and the React/nginx frontend. Named volumes persist uploads and database data; `docker compose down -v` removes them.

### Production

Set `APP_ENV=production`, configure non-mock provider API keys, CORS origin, database password, and keep `NGINX_MAX_BODY_SIZE` at least 1 MB above `MAX_UPLOAD_SIZE_MB`:

```bash
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```

Production rejects mock providers and missing keys. Put TLS termination and a trusted reverse proxy in front of nginx; enable `TRUST_PROXY_HEADERS` only behind such a proxy.

## AI Providers

Development `mock` providers need no credentials and are non-semantic. Configure `openai-compatible` providers and matching API keys for real embeddings and chat completions. Production settings reject mock providers.

## Key Limitations

- Scanned PDF OCR is optional (Pillow, pytesseract, Tesseract) and not guaranteed by default.
- Mock embeddings are for local development/testing, not semantic quality claims.
- Docker, PostgreSQL pgvector, and live AI provider verification remain environment-dependent.
- Email delivery is not configured; password reset returns HTTP 503.
- AI Studio returns 503 in mock mode; live model quality is unverified.
- Table extraction works from extracted text only; native `.xlsx` generation is not implemented.
- Organizations/workspaces are a first tenant slice; shared knowledge bases, workspace deletion, invitation email delivery, quotas, and native XLSX export remain unimplemented.

## Migration Verification

The SQLite Alembic path is tested on a temporary database (upgrade preserves a pre-existing user and document row):

```bash
cd backend
.venv/bin/alembic heads
```

Current migration head: `0006_organizations_workspaces`. Existing records remain private (workspace foreign keys are nullable). Migration tests use temporary databases only. PostgreSQL 16/pgvector migrations require a PostgreSQL integration environment before production deployment.
