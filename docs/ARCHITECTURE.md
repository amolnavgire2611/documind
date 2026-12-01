# Author: Amol Navgire
# DocuMind AI Architecture

## Runtime Shape

DocuMind is a modular monolith with a React/TypeScript single-page app, a versioned FastAPI API, SQLAlchemy domain persistence, local file storage, PostgreSQL/pgvector for deployment, and a Celery worker using Redis. SQLite remains available for supported local development. The client and API communicate under `/api/v1` through nginx in the Compose profile.

## Runtime Architecture Diagram

```mermaid
flowchart TD
    subgraph Client["Client Layer"]
        U[User Browser] --> F[React / TypeScript SPA]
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
    end

    subgraph Data["Data Layer"]
        Ingest --> DB[(PostgreSQL 16 + pgvector<br/>SQLite for local dev)]
        Retrieval --> DB
        Studio --> DB
        Conv --> DB
        DB --> Cache[(Redis)]
        Cache --> Worker[Celery Worker]
        Worker --> DB
        Worker --> FS[(File Storage: UUID uploads)]
        Ingest --> FS
    end

    subgraph Providers["AI Providers"]
        Retrieval -->|Embeddings| EP[Embedding Provider<br/>mock / OpenAI-compatible]
        Studio -->|LLM| LP[LLM Provider<br/>mock / OpenAI-compatible]
    end

    style Client fill:#e1f5fe,stroke:#01579b,stroke-width:2px
    style Edge fill:#fff3e0,stroke:#e65100,stroke-width:2px
    style API fill:#f3e5f5,stroke:#4a148c,stroke-width:2px
    style Processing fill:#e8f5e9,stroke:#1b5e20,stroke-width:2px
    style Data fill:#fce4ec,stroke:#880e4f,stroke-width:2px
    style Providers fill:#f1f8e9,stroke:#33691e,stroke-width:2px
```

## Backend Boundaries

- `app/api/routes`: HTTP validation, response status, dependency wiring, and serialization.
- `app/api/dependencies.py`, `app/auth`, `app/security`, and `app/services/authorization.py`: bearer authentication, JWT validation, session revocation, request security headers, rate limiting, and role-aware tenant policies.
- `app/services` and `app/repositories`: document, conversation, usage, audit, authentication, retrieval, and background-job business logic and persistence queries.
- `app/models` and `app/schemas`: SQLAlchemy entities and Pydantic API contracts.
- `app/pdf`: PDF/TXT/DOCX/XLSX/CSV/PPTX/Markdown/HTML extraction, normalization, source page/sheet/slide metadata, archive limits, and chunking. OCR is optional at runtime and requires external packages and the Tesseract executable.
- `app/providers`: embedding and LLM provider selection. Mock providers are deterministic development/testing options and are shown as mocks in the UI. Production configuration rejects them.
- `workers.py`: Celery ingestion and analysis tasks. Ingestion checks ownership, retries failures, and stores generic public error messages.
- `app/middleware`: request correlation and Redis-backed rate limiting with a logged process-local fallback.

## Frontend Boundaries

`App.tsx` owns the shell and router. Dashboard, documents, search, settings, notifications, chat, and help are separate lazy-loaded page modules. Shared dialogs, document rows, toasts, citations, and empty states live in `components/ui.tsx`; `api.ts` centralizes authenticated requests, one-flight token refresh, typed API records, and SSE parsing. `custom.css` and `advanced.css` share color, spacing, and responsive tokens.

## Document Lifecycle

1. The API reads multipart data in bounded chunks and enforces configured byte limits.
2. The service validates the format and Office ZIP package structure, computes SHA-256, rejects duplicates within the private/workspace collection, stores a generated filename, and writes document/job records.
3. Celery processes the queued document: extract page text, enforce page limits, normalize/chunk text, batch-embed content, and persist page/chunk/provider metadata.
4. The worker records `QUEUED`, `PROCESSING`, `COMPLETED`, `FAILED`, or `CANCELLED` state and retry errors. In development only, if Redis/Celery is unavailable, FastAPI schedules the same task in its in-process background runner; production still reports broker outages instead of pretending work was scheduled.
5. After text extraction, the universal intelligence foundation deterministically classifies the document and executes matching extraction templates. Classification and field evidence are persisted with confidence and review status; human corrections update the record and audit trail.

## Grounded Retrieval and Chat

Every retrieval query constrains chunks through private-owner or authorized workspace document rows and excludes trashed documents. Selected context IDs are validated against that scope; workspace conversations are restricted to their own workspace. PostgreSQL combines cosine-distance candidates with English full-text matches through rank fusion; SQLite local mode uses cosine similarity. The configured LLM receives retrieved evidence, and citations are selected from the authorized retrieved chunks and persisted with the answer. The streaming endpoint sends server-sent events while retaining the synchronous endpoint for API compatibility.

Mock embeddings are deterministic hashes, not semantic embeddings. Mock chat returns retrieved excerpts without calling a language model. The frontend discloses both development modes.

## Authentication and Tenant Isolation

Passwords use Argon2. Refresh tokens are stored as hashes, rotated on refresh, and reuse revokes the user's sessions. New access tokens include a session identifier checked on each authenticated request. Private rows are owner-scoped; shared rows require organization/workspace membership and role permission. Invitation tokens are hashed, expiring, email-bound, and revocable. Removing an organization member also removes their workspace memberships. Inaccessible resources return 404.

Access and refresh tokens remain in browser local storage in this implementation. HttpOnly cookie delivery, email verification, and a working password-reset delivery path are not included. Account deletion requires the current password, removes private files, and hands shared workspace records to an active organization admin. Deletion is blocked if an organization would lose its last active administrator.

## Database Migration Strategy

The Alembic graph retains both historical `0002` revision IDs, joins them at `0004_merge_document_intelligence_heads`, and has a single `0006_organizations_workspaces` head. `0005` changes the pgvector column size only when no stored vectors exist. `0006` adds organizations, workspaces, memberships, invitations, and nullable workspace links; existing records remain private. Run migrations before starting API/worker processes in deployment. PostgreSQL migration execution and pgvector queries still require integration verification with a real PostgreSQL 16/pgvector service.

### Tenant Authorization Flow

```mermaid
sequenceDiagram
    participant Client as Frontend Client
    participant API as FastAPI API
    participant Auth as Auth Dependency
    participant DB as Database

    Client->>API: Request + Bearer Token
    API->>Auth: Decode JWT, extract user ID
    Auth->>DB: Query resource + ownership/scope
    DB-->>Auth: Resource record
    Auth->>Auth: Check owner OR workspace role
    Auth-->>API: Authorized or 403/404
    API-->>Client: Resource data or error
```

### Deployment Sequence Diagram

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Git as Git Repository
    participant CI as CI Pipeline
    participant Reg as Container Registry
    participant Host as Target Host
    participant Compose as Docker Compose
    participant PG as PostgreSQL
    participant API as FastAPI API
    participant Worker as Celery Worker
    participant Nginx as nginx Frontend

    Dev->>Git: Push code
    Git->>CI: Trigger pipeline
    CI->>CI: Run tests & lint
    CI->>Reg: Build & push images
    Host->>Compose: docker compose up
    Compose->>PG: Start PostgreSQL
    Compose->>API: Start FastAPI
    Compose->>Worker: Start Celery Worker
    Compose->>Nginx: Start nginx
    API->>PG: alembic upgrade head
    Nginx-->>User: Serve SPA

    style Dev fill:#e1f5fe
    style CI fill:#fff3e0,stroke:#e65100
    style Compose fill:#f3e5f5,stroke:#4a148c
```

## Operations and Known Scope

Compose defines PostgreSQL, Redis, API, worker, and nginx frontend services with health checks and named volumes. Nginx disables proxy buffering for SSE, supports SPA routing, caps request bodies, and applies security headers. API health includes database, Redis, readiness, and liveness probes.

This release only provides OCR when optional Pillow, pytesseract, and Tesseract runtime components are installed; OCR is not guaranteed by the default environment. Conversation feedback/regeneration/archive, notification preferences, workspace deletion, shared knowledge bases, invitation email delivery, email verification, password-reset email delivery, quota enforcement, and a reranking provider remain unimplemented. Account deletion, notification center, and activity timeline are implemented; notifications currently cover document-processing completion/failure. Usage records exist, but provider token/cost reporting depends on provider usage responses and configuration. Docker, PostgreSQL, and real provider integration need environment-level verification before deployment claims are made.
