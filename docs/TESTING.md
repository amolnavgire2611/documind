# Author: Amol Navgire
# Testing Strategy and Current Coverage

## Test Pipeline

```mermaid
flowchart TD
    T1[Backend Pytest Suite] --> T2[Alembic Migration Check]
    T2 --> T3[Python Compileall]
    T3 --> T4[Frontend TypeScript Build]
    T4 --> T5[Frontend Vite Production Build]
    T5 --> T6[Frontend Lint: oxlint (blocked)]
    T6 --> T7[Local API Smoke Test]
    T7 --> T8[PostgreSQL/pgvector (blocked)]
    T8 --> T9[Redis/Celery (blocked)]
    T9 --> T10[Live AI Provider (blocked)]
    T10 --> T11[Frontend Component Tests (not implemented)]

    style T1 fill:#e8f5e9,stroke:#1b5e20
    style T2 fill:#e8f5e9,stroke:#1b5e20
    style T3 fill:#e8f5e9,stroke:#1b5e20
    style T4 fill:#e8f5e9,stroke:#1b5e20
    style T5 fill:#e8f5e9,stroke:#1b5e20
    style T6 fill:#fff3e0,stroke:#e65100
    style T7 fill:#e8f5e9,stroke:#1b5e20
    style T8 fill:#ffebee,stroke:#b71c1c
    style T9 fill:#ffebee,stroke:#b71c1c
    style T10 fill:#ffebee,stroke:#b71c1c
    style T11 fill:#ffebee,stroke:#b71c1c
```

## Commands

```bash
cd backend
.venv/bin/pytest
.venv/bin/alembic heads
cd ../frontend
npm run build
npm run lint
```

The frontend build runs TypeScript project checks before Vite production bundling. `npm run lint` runs oxlint; it currently exits with an illegal-instruction error on the development host.

## Current Automated Coverage

The pytest suite uses a SQLite test database and covers:

- Health and liveness/database probes.
- Registration, login, invalid credentials, refresh rotation/reuse revocation, profile/password changes, and active sessions.
- Production configuration rejecting development mock providers.
- Database-backed dashboard statistics and configured upload-limit reporting.
- Document category/type/date filtering, sorting, and pagination metadata.
- Exact tag filtering and user-scoped tag listing.
- Bulk ZIP download contents, filename safety, and cross-user denial.
- AI tool mock-provider rejection, owner isolation, source-page citation filtering, and coverage metadata using a controlled test provider.
- OpenAI-compatible structured provider request formatting using a controlled HTTP client (no live network call).
- Development upload/retry scheduling when the Celery broker is unreachable.
- CSV, Markdown, HTML, XLSX worksheet, and PPTX slide extraction; malformed and traversal-containing Office archives are rejected.
- CSV upload is accepted/stored and a malformed XLSX upload is rejected before persistence.
- Fresh SQLite Alembic upgrade and preservation of an existing user/document row during migration.
- Conversation search across message contents while preserving user-level result isolation.
- The Documents screen's one-time recovery for stored queue-unavailable errors (verified by build; no browser automation suite is installed).

The local running API was also exercised with a two-page PDF using a temporary account: upload fell back when Redis/Celery was absent, processing completed, extracted text was available, the original file downloaded, exact-content search returned page-cited results, SSE chat completed, and processing notification delivery worked. The temporary account and copy were removed after verification. This smoke test used deterministic mock embeddings/chat and did not validate live AI quality. New office/text format checks exercise extraction from synthetic bounded fixtures; a full browser upload/preview run for every format remains open.
- User-scoped notification list/read/delete and recent activity.
- Parameterized route rate-limit bucket normalization.
- Chunk normalization, chunking, deterministic embedding shape, and document-intelligence extraction.
- Reciprocal-rank fusion ordering.
- Conversation ownership, rename/delete, grounded answer persistence, citation persistence, and streaming response events.
- Document preview authorization and cross-user denial.

These tests do not exercise PostgreSQL/pgvector migrations, Redis rate limits, Celery worker execution, nginx proxying, or live AI provider APIs.

## Required Integration Work Before Production

- Run migrations against clean and previously migrated PostgreSQL 16/pgvector databases, including the vector-dimension transition.
- Verify vector/full-text retrieval ordering and owner isolation with separate users and documents.
- Start Redis and Celery; cover ingestion success, retry, final failure, queue outage, and idempotent repeated task delivery.
- Test provider timeouts, malformed output, non-retryable and retryable errors, and stream disconnect/cancellation.
- Exercise uploads at and beyond size/page limits, invalid signatures, duplicate files, malformed DOCX files, and corrupted PDFs.
- Test auth token refresh concurrency, logout, password revocation, proxy-header trust, and rate limit responses across replicas.
- Add React Testing Library tests for auth, upload cancellation, settings, chat streaming, citation navigation, and empty/error states.
- Add Playwright flows for register/login, upload/process, search, cited chat, session refresh, and cross-user denial.
- Add a CI workflow for backend tests, frontend build/lint, dependency scanning, migrations, and container scanning.

### Test Pyramid

```mermaid
flowchart TD
    subgraph E2E["E2E Tests (Few)"]
    E1[Playwright Browser Tests]
    end

    subgraph Integration["Integration Tests (Some)"]
    I1[FastAPI TestClient]
    I2[Database Migration Tests]
    end

    subgraph Unit["Unit Tests (Many)"]
    U1[Auth & Security]
    U2[Extraction & Parsing]
    U3[Retrieval & Fusion]
    U4[Migration Preservation]
    end

    E2E --> Integration
    Integration --> Unit

    style E2E fill:#ffebee,stroke:#b71c1c
    style Integration fill:#fff3e0,stroke:#e65100
    style Unit fill:#e8f5e9,stroke:#1b5e20
```

## Test Isolation

The FastAPI test fixture overrides the database session with SQLite and marks the app test state so rate limiting cannot leak between tests. Mock providers are explicit development/test defaults. Tests must not call external provider services or use production credentials.
