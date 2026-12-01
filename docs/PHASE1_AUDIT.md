# Author: Amol Navgire
# Phase 1: Repository Audit

Audit date: 2026-11-27

## Audit Workflow

```mermaid
flowchart TD
    Start[Audit Start] --> Structure[Inspect Repository Structure]
    Structure --> Backend[Inspect Backend Modules]
    Structure --> Frontend[Inspect Frontend Modules]
    Structure --> DB[Inspect Database Models & Migrations]
    Structure --> Auth[Inspect Auth & Authorization]
    Structure --> Ingest[Inspect Document Ingestion]
    Structure --> AI[Inspect AI Providers & RAG]
    Structure --> Docker[Inspect Docker & Config]
    Backend --> Gaps[Identify Gaps & Risks]
    Frontend --> Gaps
    DB --> Gaps
    Auth --> Gaps
    Ingest --> Gaps
    AI --> Gaps
    Docker --> Gaps
    Gaps --> Plan[Prioritized Implementation Plan]
    Plan --> Verify[Verify Build/Test/Migration]
    Verify --> Done[Phase 1 Complete]

    style Start fill:#e1f5fe,stroke:#01579b
    style Done fill:#e8f5e9,stroke:#1b5e20
    style Gaps fill:#fff3e0,stroke:#e65100
```

## Existing Architecture

DocuMind is a small modular monolith. The React 19/TypeScript/Vite client lives in `frontend/src`; the FastAPI application, SQLAlchemy models, Alembic migrations, providers, services, repositories, and Celery tasks live under `backend`. The API is mounted at `/api/v1`. SQLite is used for local development and PostgreSQL/pgvector is the intended deployment database. Uploaded files use local disk storage. The frontend calls the versioned API through Axios and stores access and refresh tokens in local storage.

The main workflows already present are registration/login, authenticated document upload and processing, document listing and metadata, trash/restore, preview/download, semantic search, conversations, RAG answers with persisted citations, and a dashboard. PDF, TXT, and DOCX extraction is present. Celery task definitions and provider interfaces exist, as do usage/audit/session/job models. `docker-compose.yml`, nginx configuration, API documentation, and a backend test suite are present.

## Current Gaps and Risks

| Priority | Finding | Evidence / Impact |
|---|---|---|
| P0 | Alembic reports two heads. | `0002_advanced_document_intelligence` and `0002_document_intelligence` contain near-duplicate schema changes; `0003_enterprise_entities` follows only one. Fresh installs and upgrades can diverge or attempt duplicate DDL. |
| P0 | Unsafe JWT fallback and deployment secret. | `Settings.jwt_secret` defaults to `development-only-change-me`; Compose supplies a publicly predictable placeholder. A deployment started without replacing it can mint/accept forgeable tokens. |
| P0 | Database health checks fail under SQLAlchemy 2. | `/health/db` and `/health/ready` pass a raw string to `Session.execute`; use `text("SELECT 1")`. |
| P1 | Dashboard statistics endpoint raises at runtime. | It calls `func.count()` without importing `func`; dashboard then silently falls back to empty statistics. |
| P1 | Retrieval fusion does not use rank. | Reciprocal-rank fusion adds `1/k` for every result regardless of rank; equal-scoring results can be ordered arbitrarily. PostgreSQL full-text failures are swallowed. |
| P1 | Stream endpoint does not stream the configured provider. | The OpenAI-compatible provider completes a normal request and tokenizes the finished text; there is no upstream streaming or cancellation. The chat screen uses the non-streaming endpoint. |
| P1 | Upload limits are checked after reading the whole request. | The route calls `UploadFile.read()` before enforcing the configured byte limit. Large bodies can consume memory first. |
| P1 | Celery is not runnable from Compose. | There is no Redis or worker service, while upload always enqueues with `.delay()`. The configured broker defaults to localhost, so the production Compose upload path cannot process jobs. |
| P1 | Frontend has no token refresh flow. | Refresh tokens are issued and stored but Axios does not refresh on 401; expired sessions fail in place. Tokens are held in local storage. |
| P1 | Document/conversation list responses discard pagination totals. | Endpoints calculate a total but return only arrays; the UI has no next-page control and computes some counts from a capped list. |
| P2 | Frontend shell is still a single large component. | `App.tsx` combines auth, shell, dashboard, library, chat, dialogs, and API handling; several state values are typed as `any`. React Query is installed but not used. |
| P2 | Most requested product screens are absent. | No settings, notification center, global search UI, workspace switcher, responsive drawer, activity timeline, or usage charts are exposed in navigation. |
| P2 | Upload and chat controls are incomplete. | The UI accepts one file at a time, has no cancel action, uses substring-only local filtering, and calls synchronous chat. Several action states are not consistently surfaced. |
| P2 | Infrastructure is development-only. | Compose uses fixed credentials and has no worker/Redis, backend health check, or production split. Nginx lacks streaming proxy settings, upload sizing, and security headers. |
| P2 | Documentation overstates implementation in places. | Roadmap/security/deployment docs label planned controls as present while the current routes/configuration do not provide them. `docs/development-status.md` has prior verification notes that need to be refreshed against this checkout. |

## Verification at Audit Start

- Frontend production build: passed.
- Backend suite: 7 passed, 1 failed. `test_folder_trash_restore_and_cross_user` received no access token at login. The in-memory rate limiter is process-global and currently enabled in the test process, so this failure appears consistent with rate-limit state leaking between tests; confirm and fix the test/runtime boundary.
- `alembic heads`: returned two heads.
- Docker and PostgreSQL availability have not been established in this pass.

## Prioritized Implementation Plan

1. **Stabilize deployment and security defaults:** validate secrets/configuration, fix DB probes, make rate limiting deterministic and proxy-aware, bound uploads before buffering, improve session refresh/reuse handling.
2. **Repair schema/retrieval correctness:** reconcile migration history without dropping either known migration ID; correct rank fusion, remove silent retrieval fallback, and validate document selections against the active user's accessible set.
3. **Make asynchronous processing deployable:** wire Redis and a worker into Compose, health checks and timeouts, and ensure provider errors leave observable job/document state.
4. **Complete working chat flow:** have the UI consume SSE with cancellation and persisted citations; add clear empty/error states and preserve the synchronous endpoint for compatibility.
5. **Upgrade the highest-traffic frontend surfaces:** split the shell into reusable components, use typed API data, add searchable/sortable/paginated document handling, upload multiple files with cancel/progress, and improve dashboard metrics from server aggregates.
6. **Infrastructure and docs:** configure nginx for uploads/SSE/security headers, distinguish local and production configuration, and align setup/security/architecture docs with verified behavior.
7. **Verification:** run backend tests, frontend type/build checks, lint where the host supports it, migration graph checks, and available HTTP workflows. Mark PostgreSQL/Docker/provider behavior explicitly if the environment cannot execute those dependencies.

## Phase 2: Architecture Decisions

- Preserve the existing modular monolith, `/api/v1` contracts, SQLAlchemy entities, SQLite local mode, and the two historical Alembic revision IDs.
- Keep domain operations in services/repositories, with ownership enforced in queries and selected-document scope validation before retrieval.
- Retain array response shapes for existing list APIs; add pagination totals through response headers for compatibility.
- Use Redis as the shared rate-limit store and Celery broker/backend; retain a logged local limiter fallback if Redis is down.
- Keep mock providers for development/testing, disclose mock mode in the UI, and reject mock providers in production settings.
- Add `0004` as a merge revision and `0005` for configurable vector dimensions; populated vectors require re-embedding before dimension changes.
- Split shell, dashboard, document management, global search, settings, chat, and guide into focused lazy-loaded page modules; share common UI and error helpers.
- See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the resulting boundaries, data flows, compatibility decisions, and remaining scope.

### Risk Heatmap

```mermaid
flowchart TD
    subgraph High["High Risk"]
    H1[Alembic Duplicate Heads]
    H2[Unsafe JWT Default]
    H3[DB Health Check Failure]
    end

    subgraph Medium["Medium Risk"]
    M1[Dashboard Statistics Error]
    M2[Retrieval Fusion Ranking]
    M3[Stream Endpoint]
    M4[Upload Limit Check]
    end

    subgraph Low["Low Risk"]
    L1[Frontend Shell Size]
    L2[Missing Product Screens]
    L3[Upload Controls]
    end

    High --> Medium
    Medium --> Low

    style High fill:#ffebee,stroke:#b71c1c
    style Medium fill:#fff3e0,stroke:#e65100
    style Low fill:#e8f5e9,stroke:#1b5e20
```

### Implementation Checklist

- [x] Inspect repository structure, backend/frontend modules, API routes, model definitions, migration graph, tests, docs, and container configuration.
- [x] Record baseline build/test/migration results.
- [x] Define architecture boundaries, compatibility requirements, migration approach, and API changes.
- [x] Stabilize critical security/configuration and runtime correctness.
- [x] Repair the migration graph and document upgrade compatibility; PostgreSQL execution still needs verification.
- [x] Correct retrieval ranking/authorization and document-processing failure behavior.
- [x] Connect Redis/Celery worker services and health checks in Compose; runtime needs Docker verification.
- [x] Improve chat streaming, document-library, dashboard, search, and settings UX.
- [x] Update API, database, architecture, deployment, and developer status documentation.
- [x] Re-run backend/frontend/migration verification and record environment limitations.
- [x] Split dashboard, document library, global search, settings, chat, and guide into lazy-loaded pages with shared UI components.
- [x] Add account deletion, notification center, and document-processing activity notifications; add the audit activity timeline.
- [x] Add provider-backed structured AI document tools, page citations/coverage, browser speech controls, library list/grid, tag filters, bulk ZIP download, text exports, and page-linked PDF text search.
- [ ] Verify real-provider quality and native `.xlsx` export; add follow-up suggestions and expanded citation evidence presentation.
- [x] Add the first workspace membership/RBAC slice, invitation lifecycle, cross-tenant checks, and Settings/upload/chat controls; workspace deletion, shared collections, notification preferences, conversation feedback/archive, and quota enforcement remain open.
- [ ] Verify PostgreSQL/pgvector migrations, Redis/Celery runtime, nginx behavior, and real provider calls in Docker.
```

## Implementation Checklist

- [x] Inspect repository structure, backend/frontend modules, API routes, model definitions, migration graph, tests, docs, and container configuration.
- [x] Record baseline build/test/migration results.
- [x] Define architecture boundaries, compatibility requirements, migration approach, and API changes.
- [x] Stabilize critical security/configuration and runtime correctness.
- [x] Repair the migration graph and document upgrade compatibility; PostgreSQL execution still needs verification.
- [x] Correct retrieval ranking/authorization and document-processing failure behavior.
- [x] Connect Redis/Celery worker services and health checks in Compose; runtime needs Docker verification.
- [x] Improve chat streaming, document-library, dashboard, search, and settings UX.
- [x] Update API, database, architecture, deployment, and developer status documentation.
- [x] Re-run backend/frontend/migration verification and record environment limitations.
- [x] Split dashboard, document library, global search, settings, chat, and guide into lazy-loaded pages with shared UI components.
- [x] Add account deletion, notification center, and document-processing activity notifications; add the audit activity timeline.
- [x] Add provider-backed structured AI document tools, page citations/coverage, browser speech controls, library list/grid, tag filters, bulk ZIP download, text exports, and page-linked PDF text search.
- [ ] Verify real-provider quality and native `.xlsx` export; add follow-up suggestions and expanded citation evidence presentation.
- [x] Add the first workspace membership/RBAC slice, invitation lifecycle, cross-tenant checks, and Settings/upload/chat controls; workspace deletion, shared collections, notification preferences, conversation feedback/archive, and quota enforcement remain open.
- [ ] Verify PostgreSQL/pgvector migrations, Redis/Celery runtime, nginx behavior, and real provider calls in Docker.
