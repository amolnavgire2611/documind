# Author: Amol Navgire
# Development Status

Last updated: 2026-11-28

## Implementation Progress

```mermaid
flowchart TD
    subgraph Completed["Completed in This Pass"]
    C1[Repository audit & plan]
    C2[Backend security & configuration]
    C3[Document ingestion: all formats]
    C4[SQLite migration fixes]
    C5[Dev queue fallback]
    C6[Retrieval/chat: scoped vector + full-text]
    C7[Tenant phase: orgs, workspaces, RBAC]
    C8[Tenant UI: Settings, upload/chat workspace selectors]
    C9[Frontend: lazy-loaded pages, themed shell]
    C10[Notification center + activity timeline]
    C11[AI Studio page + structured API]
    C12[Voice input + read-aloud]
    C13[List/grid library, tag filters, ZIP download]
    C14[Compose: pgvector, Redis, API, worker, nginx]
    end

    subgraph Remaining["Remaining Work"]
    R1[Notification preferences, conversation archive, feedback]
    R2[Email transport, password reset, verification]
    R3[Quotas: document, storage, pages, AI, tokens]
    R4[Native XLSX export, follow-up suggestions]
    R5[Workspace deletion, shared knowledge bases]
    R6[OCR, object storage, reranking]
    R7[Browser/component tests, CI configuration]
    R8[Real-provider AI Studio verification]
    R9[PostgreSQL migration + Redis/Celery verification]
    end

    style Completed fill:#e8f5e9,stroke:#1b5e20
    style Remaining fill:#fff3e0,stroke:#e65100
```

## Implemented in This Pass

- Repository audit and prioritized plan recorded in [`PHASE1_AUDIT.md`](PHASE1_AUDIT.md).
- Backend security/configuration: random development JWT default, explicit stable production JWT requirement, production non-mock provider/key requirement, ownership checks, refresh-token rotation/reuse revocation, password-change session revocation, proxy-aware rate limiting, and Redis-backed shared limits with logged fallback.
- Document ingestion: bounded upload reads, configurable byte/page limits, duplicate detection, file signature checks, generated storage names, queue error handling, retry state handling, and document-limit endpoint.
- Ingestion now accepts PDF/TXT/DOCX/XLSX/CSV/PPTX/Markdown/HTML. Spreadsheet worksheet and presentation slide indices are retained as source pages; Office archives have bounded expansion and relationship-path validation.
- Removed SQLite schema mutation during module import. Existing historical Alembic revisions are now SQLite-compatible and were exercised against disposable fresh and legacy-data databases.
- Local development upload/retry now falls back to an in-process FastAPI background task if Redis/Celery is unavailable; production remains broker-required. The library polls while processing states are active and automatically retries a stored document once when its prior error specifically says the queue was unavailable.
- Retrieval/chat: private-owner and workspace-role scoped vector retrieval, PostgreSQL full-text retrieval and rank fusion, selected-document authorization, provider SSE, answer persistence, citation validation, and development mock disclosure.
- Conversation search now matches both titles and message contents within the authenticated user's conversation scope.
- Tenant phase: migration `0006_organizations_workspaces`, organization/workspace memberships and roles, expiring hashed/revocable invitations, private-by-default legacy records, workspace-scoped documents/chat/retrieval, permission checks, member removal revocation, and account deletion handoff to an active organization admin.
- Tenant UI: Settings creates organizations/workspaces and manages roles/invites/members; Documents and Chat choose workspace destinations.
- Frontend: responsive themed shell, database-backed dashboard aggregates and clickable category chart, document upload progress/multiple files/cancel, date/type/category/status filters, sorting/pagination, metadata editing, retry, preview/download/trash, settings for profile/password/sessions/usage/theme/account deletion, content search, conversation management, streaming chat, and source navigation.
- Frontend dashboard, documents, global search, settings, chat, and guide are separate lazy-loaded page modules. `App.tsx` is now the shell/router, shared UI lives in `components/ui.tsx`, and API errors are normalized in `utils/errors.ts`.
- Notification center with read/unread/delete actions, document-processing notifications, and a user-scoped audit activity timeline on the dashboard.
- AI Studio page and authenticated structured-provider API for document summaries, two-document comparisons, quizzes, flashcards, table extraction, and mind maps. Requests enforce tenant permission, require completed files, cap context, validate output shapes, and return only verified page references. Mock mode explicitly returns 503.
- Chat voice input and answer read-aloud through browser speech APIs, with unsupported-browser and microphone errors surfaced.
- Document library list/grid modes, exact tag filtering, selected-file ZIP download with ownership checks and a 200 MB limit, page navigation and highlighted extracted-text search beside PDF preview, plus text JSON/CSV exports and a browser print view.
- Compose defines pgvector PostgreSQL, Redis, API, Celery worker, frontend, health checks, and named volumes; production overrides require production configuration.
- Nginx supports SPA routes and SSE, request-size limits, asset caching, and security headers.
- Documentation updated for architecture, API, database, deployment, provider limitations, and outstanding work.

## Verification Results

- Backend: `.venv/bin/python -m pytest -o addopts='' -q` — 35 passed, 1 Starlette/httpx deprecation warning.
- Frontend: `npm run build` — TypeScript and Vite build passed; initial JS chunk is 336.89 kB, Chat chunk 129.72 kB, Documents chunk 25.27 kB, Settings chunk 18.83 kB, AI Studio chunk 13.26 kB, Notifications chunk 2.63 kB.
- Local API smoke test with the existing two-page `Registration Preview.pdf`: registration, upload, in-process queue fallback, processing, page extraction, original download, exact-content semantic search (2 page-cited results), streaming chat, ready notification, and explicit mock-mode AI Studio rejection passed. The temporary test account and uploaded copy were deleted.
- Alembic graph: `.venv/bin/alembic heads` — one head, `0006_organizations_workspaces`.
- Fresh and data-preserving SQLite migration rehearsal reached `0006_organizations_workspaces` using disposable databases; a seeded legacy document retained a null workspace ID; live project databases were not modified.
- Both `docker-compose.yml` and `docker-compose.production.yml` parse successfully.
- Lint: `npm run lint` — oxlint exits with `Illegal instruction` (exit 132) on this host.
- Docker executable is unavailable. `psql` is installed, but the local server has no `anishka` role; PostgreSQL/pgvector runtime and migrations were not verified in this pass.
- Real embedding and LLM credentials are not present; no provider API calls were made.

## Remaining Implementation Work

- Add notification preferences, conversation archive, and message feedback/regeneration.
- Add email transport and a real password reset/email verification flow. The existing reset request route explicitly returns 503 until delivery is configured.
- Add configured quotas for document count, storage, pages, AI requests, and tokens; current upload byte/page limits are enforced.
- Add native `.xlsx` export, follow-up suggestions, and richer citation evidence expansion.
- Add workspace deletion, shared knowledge bases, object storage, OCR, reranking, feedback tests, browser/component tests, and CI configuration.
- Verify the new AI Studio against a real provider and representative long, multilingual, and table-heavy documents; current API tests use a fake provider and do not claim model quality.
- Verify Alembic migrations, vector dimension changes, Redis/Celery, and real-provider streaming against a PostgreSQL 16/pgvector Docker environment.
- Validate production Compose and nginx behavior on a host with Docker and TLS termination.

### Implementation Progress Timeline

```mermaid
gantt
    title Implementation Timeline
    dateFormat  YYYY-MM-DD
    section Completed
    Repository Audit       :done, 2026-11-27, 1d
    Backend Security       :done, 2026-11-28, 1d
    Document Ingestion     :done, 2026-11-28, 1d
    SQLite Migrations      :done, 2026-11-28, 1d
    Tenant RBAC            :done, 2026-11-28, 1d
    Frontend Shell         :done, 2026-11-28, 1d
    section Remaining
    PostgreSQL Verification :2026-12-01, 3d
    Email Transport        :2026-12-04, 2d
    Frontend Tests         :2026-12-06, 3d
    Real Provider Eval     :2026-12-09, 5d
```

## Commands

- Backend tests: `cd backend && .venv/bin/pytest`
- Migration graph: `cd backend && .venv/bin/alembic heads`
- Frontend build: `cd frontend && npm run build`
- Frontend lint: `cd frontend && npm run lint` (currently blocked by this host's oxlint illegal-instruction crash)
- Backend API: `cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000`
- Frontend: `cd frontend && npm run dev`
