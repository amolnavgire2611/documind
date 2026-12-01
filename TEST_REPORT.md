# Author: Amol Navgire
# Test Report

**Run date:** 2026-11-28

## Test Execution Pipeline

```mermaid
flowchart TD
    T1[Backend Pytest Suite] --> T2[Alembic Migration Checks]
    T2 --> T3[Python Compile Check]
    T3 --> T4[Frontend Production Build]
    T4 --> T5[Frontend Lint (blocked)]
    T5 --> T6[Local API Smoke Test]
    T6 --> T7[PostgreSQL/pgvector (blocked)]
    T7 --> T8[Redis/Celery (blocked)]
    T8 --> T9[Live AI Provider (blocked)]
    T9 --> T10[Frontend Component Tests (not implemented)]

    style T1 fill:#e8f5e9,stroke:#1b5e20
    style T2 fill:#e8f5e9,stroke:#1b5e20
    style T3 fill:#e8f5e9,stroke:#1b5e20
    style T4 fill:#e8f5e9,stroke:#1b5e20
    style T5 fill:#fff3e0,stroke:#e65100
    style T6 fill:#e8f5e9,stroke:#1b5e20
    style T7 fill:#ffebee,stroke:#b71c1c
    style T8 fill:#ffebee,stroke:#b71c1c
    style T9 fill:#ffebee,stroke:#b71c1c
    style T10 fill:#ffebee,stroke:#b71c1c
```

## Results

## Premium UI Verification — 2026-11-30

| Command / Check | Result | Notes |
|---|---|---|
| `cd frontend && npm run build` | PASS | 2,398 modules transformed; TypeScript and Vite production build passed. |
| `cd frontend && npm test -- --run` | PASS | 1 Vitest smoke test passed. |
| `cd backend && .venv/bin/python -m pytest -o addopts='' -q` | PASS | 39 tests passed; one Starlette/httpx deprecation warning. |
| Chromium route check | PASS | Login and `/documents`, `/automation`, `/intelligence`, `/templates`, `/workflows`, `/approvals`, `/tasks`, `/analytics` returned HTTP 200 from Vite. |
| Desktop/mobile Chromium screenshots | PARTIAL | Login and 390 px mobile login viewport screenshots were captured. Authenticated session viewport automation was not configured. |

| Command / Check | Result | Notes |
|---|---|---|
| `cd backend && .venv/bin/python -m pytest -q` | PASS — 35 passed | One upstream Starlette/httpx deprecation warning. Includes auth, tenant/RBAC, account handoff, document, chat, AI tool, queue fallback, format extraction/security, migration preservation, and conversation-content search isolation tests. |
| `cd frontend && npm run build` | PASS | TypeScript project check and Vite production build completed after workspace UI integration. |
| `cd backend && .venv/bin/python -m compileall -q app tests` | PASS | Python syntax compilation. |
| `cd backend && .venv/bin/alembic heads` | PASS | One head: `0006_organizations_workspaces`. |
| Disposable SQLite `alembic upgrade head` | PASS | Added six tenant tables and reached revision `0006_organizations_workspaces`; did not touch a project database. |
| Disposable SQLite legacy-data migration | PASS | A seeded user and failed document remained present; the legacy document kept `workspace_id = NULL` and default metadata populated. This is covered by an automated test. |
| Local API PDF smoke test (preceding session) | PASS | Temporary account: upload, local queue fallback, extraction (2 pages), download, page-cited search, SSE chat, and ready notification. Mock providers only. |
| `cd frontend && npm run lint` | BLOCKED | `oxlint` exits 132 with `Illegal instruction` on this host. |
| PostgreSQL/pgvector migration and retrieval | BLOCKED | No PostgreSQL 16/pgvector service available. |
| Redis/Celery worker integration | BLOCKED | Redis and Docker are unavailable; unit tests exercise broker failure fallback, not a live worker. |
| Live embedding/LLM and AI Studio quality | BLOCKED BY CONFIGURATION | `.env` selects mock providers and no real provider calls were made. AI Studio returns a clear 503 in mock mode. |
| Frontend component/Playwright tests | NOT IMPLEMENTED | No Vitest, React Testing Library, or Playwright suite is configured. |

## Test Status Distribution

```mermaid
pie title Test Results by Status
    "PASS" : 6
    "BLOCKED" : 3
    "BLOCKED BY CONFIGURATION" : 1
    "NOT IMPLEMENTED" : 1
```

### Test Coverage Flow

```mermaid
flowchart TD
    C1[Code Commit] --> C2[Pre-commit Lint]
    C2 --> C3[Backend Unit Tests]
    C3 --> C4[Backend Integration Tests]
    C4 --> C5[Frontend TypeScript Check]
    C5 --> C6[Frontend Production Build]
    C6 --> C7[Frontend Vitest Smoke]
    C7 --> C8[Chromium Route Sweep]
    C8 --> C9[PostgreSQL Migration Check]
    C9 --> C10[Redis/Celery Integration]
    C10 --> C11[Live AI Provider Eval]
    C11 --> C12[Release Ready]

    style C1 fill:#e1f5fe
    style C12 fill:#e8f5e9,stroke:#1b5e20
    style C9 fill:#fff3e0,stroke:#e65100
    style C10 fill:#fff3e0,stroke:#e65100
    style C11 fill:#fff3e0,stroke:#e65100
```

## Automated Coverage in This Run

- Auth lifecycle, token/session behavior, profile/password updates, and account deletion behavior.
- User-level document and conversation authorization, organization/workspace invitation/revocation and membership roles/removal, private-by-default migration behavior, cross-tenant document/conversation denial, viewer mutation/AI denial, account-deletion shared-data handoff, upload limits, queue fallback/retry, dashboard aggregates, filters, tags, downloads, and previews.
- Conversation search across titles/messages with cross-user result isolation.
- Retrieval fusion, RAG persistence/streaming/citations, notifications/activity, and AI tool validation/provider request formatting.
- CSV upload/save behavior, Markdown/HTML/XLSX/PPTX extraction, malformed XLSX rejection, and archive traversal rejection.
- Fresh SQLite migration and preservation of a pre-existing user/document row during migration.

### Coverage by Test Type

```mermaid
pie title Test Coverage Distribution
    "Backend Unit/Integration" : 35
    "Frontend Build/TypeScript" : 1
    "Vitest Smoke Test" : 1
    "Chromium Route Checks" : 1
    "Blocked / Not Verified" : 5
    "Not Implemented" : 1
```

## Not Verified

- Real-browser accessibility, keyboard and responsive behavior.
- Live PostgreSQL/pgvector, Redis/Celery, worker retry/idempotency under redelivery, nginx/SSE proxying, and Docker deployment.
- Real-provider RAG factuality, structured AI quality, multilingual/long-document handling, timeout/retry behavior, and token/cost accounting.
- Organization/workspace UI behavior in a real browser; API behavior is covered with FastAPI tests and the UI passes the production TypeScript/Vite build.
- PostgreSQL enforcement of new foreign keys, constraints, and access queries.
