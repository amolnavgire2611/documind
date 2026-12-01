# Author: Amol Navgire
# DocuMind AI Developer Guide

## Chapter 1: Introduction

DocuMind AI is a full-stack document intelligence application. A user registers, uploads a document, and asks questions that are answered using retrieved document evidence. It combines FastAPI, SQLAlchemy, PostgreSQL/SQLite, pgvector, PyMuPDF, React, and TypeScript.

The system solves the problem of locating and discussing information inside private document collections. It reduces manual page search and preserves source page citations.

## Development Workflow

```mermaid
flowchart LR
    Dev[Developer] -->|1. Clone| Repo[Repository]
    Repo -->|2. Backend Setup| BE[Python venv + pip install -e '.[dev]']
    BE -->|3. Migrations| Alembic[alembic upgrade head]
    Alembic -->|4. Start API| Uvicorn[uvicorn app.main:app]
    Repo -->|5. Frontend Setup| FE[npm install]
    FE -->|6. Start Dev Server| Vite[npm run dev]
    Uvicorn -->|7. API at :8000| Test[Test & Develop]
    Vite -->|8. App at :5173| Test
    Test -->|9. Run Tests| Pytest[.venv/bin/pytest]
    Test -->|10. Build| Build[npm run build]
```

## Chapter 2: Prerequisites

- Linux, macOS, or Windows with WSL
- Python 3.12+
- Node.js 24+
- npm 11+
- PostgreSQL 16 for native pgvector testing
- Docker and Docker Compose for the containerized stack
- Git
- VS Code with Python and Pylance extensions

## Chapter 3: Setup From Zero

```bash
git clone <repository-url>
cd documind
```

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -e '.[dev]'
cp ../.env.example ../.env
# Edit .env and set JWT_SECRET=$(openssl rand -hex 32)
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5174
```

### Health and Docs

- Frontend: `http://127.0.0.1:5174`
- Backend: `http://127.0.0.1:8000`
- OpenAPI: `http://127.0.0.1:8000/api/docs`

## Chapter 4: Folder Structure

```text
backend/app/api/routes/      HTTP route definitions
backend/app/api/dependencies.py  Authentication dependency
backend/app/auth/            Password and JWT utilities
backend/app/core/            Settings and application constants
backend/app/db/              SQLAlchemy engine and base
backend/app/models/          Database entities
backend/app/pdf/             PyMuPDF extraction and chunking
backend/app/providers/       Embedding and LLM implementations
backend/app/repositories/    Data access layer
backend/app/schemas/         Pydantic request/response types
backend/app/services/        Shared retrieval and domain helpers
backend/alembic/             Database migrations
backend/tests/               Pytest suite
backend/workers.py           Celery worker tasks (document ingestion)
frontend/src/App.tsx         Routed application screens and components
frontend/src/api.ts          Axios client and shared frontend types
frontend/src/custom.css      Application design system
bruno/                       API collection
docs/                        Supplementary architecture documentation
```

## Chapter 5: Architecture

```mermaid
flowchart LR
    Browser[React Browser] --> Axios[Axios API Client]
    Axios --> FastAPI[FastAPI Routes]
    FastAPI --> Auth[JWT and Ownership]
    FastAPI --> Services[PDF, Retrieval, RAG Services]
    Services --> DB[(SQLAlchemy Database)]
    Services --> Files[(UUID Storage)]
    Services --> Embed[Embedding Provider]
    Services --> LLM[LLM Provider]
    FastAPI --> Cache[(Redis)]
    Cache --> Worker[Celery Worker]
    Worker --> DB
```

The frontend does not access the database or upload directory directly. Every resource operation goes through FastAPI and bearer authentication.

### Startup Flow

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant Vite
    participant API as Uvicorn
    participant DB as SQLite/PostgreSQL
    participant Redis as Redis
    participant Worker as Celery Worker

    Dev->>API: Start Uvicorn
    API->>API: Load settings and create engine
    API->>DB: Initialize/local-create or accept migrations
    Dev->>Vite: Start Vite
    Vite->>Browser: Serve React application
    Browser->>API: Health/API calls
    API->>Redis: Rate limiting / broker
    Redis->>Worker: Ingestion jobs
    Worker->>DB: Persist processing state
```

## Chapter 6: Application Flow

1. React renders protected or public routes.
2. A protected route checks for `documind.access` in local storage.
3. Axios adds the bearer access token.
4. FastAPI dependency decodes the JWT and loads the user.
5. Route validates request data and resolves owned resources.
6. Service logic modifies storage or database.
7. Pydantic response schemas serialize the result.
8. React updates state and displays success/error UI.

## Chapter 7: Feature Implementation

### Authentication

Frontend: `frontend/src/App.tsx` AuthPage.

Backend: `backend/app/api/routes/auth.py`, `backend/app/auth/security.py`, `backend/app/api/dependencies.py`.

Flow: Argon2 password hash -> login token pair -> bearer interceptor -> current-user dependency.

Modify credential rules in Pydantic schemas and `security.py`. Add refresh logout revocation tests alongside authentication tests.

### Documents

Frontend: Documents component in `frontend/src/App.tsx`.

Backend: `backend/app/api/routes/documents.py`, `backend/app/pdf/service.py`, `backend/app/models/models.py`.

Upload flow: multipart validation -> SHA-256 duplicate check -> UUID storage name -> database record -> PyMuPDF extraction -> chunk and embedding persistence.

View flow: `GET /api/v1/documents/{id}/preview` verifies owner, resolves stored filename, and returns `application/pdf` inline.

Download flow: the download endpoint uses `content-disposition: attachment` through `FileResponse`.

Delete flow: owner lookup -> cascade database deletion -> remove storage file. UI uses a confirmation dialog.

### Search and RAG

Frontend: send question in Chat component.

Backend: `backend/app/api/routes/search.py`, `backend/app/api/routes/conversations.py`, `backend/app/services/retrieval.py`, provider modules.

For SQLite, cosine similarity is calculated in Python. For PostgreSQL, pgvector cosine distance is used by SQLAlchemy. Evidence must pass ownership and threshold checks. LLM citations are revalidated against retrieved chunk IDs.

### Conversation Management

Frontend: chat sidebar search, rename controls, delete confirmation, active-conversation switching.

Backend: conversation routes support create/list/get/rename/delete and message send. Deletion cascades messages through SQLAlchemy and foreign-key relationships.

Modify the conversation model before adding pin/archive fields, and expose matching Pydantic and route fields together.

## Chapter 8: API Documentation

Include bearer authentication on every endpoint except registration/login and health.

Example document preview:

```http
GET /api/v1/documents/{document_id}/preview
Authorization: Bearer <access-token>
Accept: application/pdf
```

Responses:
- `200`: inline PDF.
- `401`: missing or invalid bearer token.
- `404`: document is missing or not owned by user.
- `413`: upload exceeds size limit.

Example chat delete:

```http
DELETE /api/v1/conversations/{conversation_id}
Authorization: Bearer <access-token>
```

Responses:
- `204`: deleted.
- `401`: missing/invalid token.
- `404`: conversation missing or not owned.

## Chapter 9: Database and ER Diagram

```mermaid
erDiagram
    USER ||--o{ DOCUMENT : owns
    USER ||--o{ CONVERSATION : owns
    USER ||--o{ REFRESH_TOKEN : has
    DOCUMENT ||--o{ DOCUMENT_PAGE : contains
    DOCUMENT ||--o{ DOCUMENT_CHUNK : contains
    CONVERSATION ||--o{ MESSAGE : contains

    USER { uuid id PK string email string password_hash }
    DOCUMENT { uuid id PK uuid owner_id FK string stored_filename enum status }
    DOCUMENT_PAGE { uuid id PK uuid document_id FK int page_number text text }
    DOCUMENT_CHUNK { uuid id PK uuid document_id FK uuid owner_id FK vector embedding }
    CONVERSATION { uuid id PK uuid owner_id FK string title }
    MESSAGE { uuid id PK uuid conversation_id FK string role text content }
```

The migration is `backend/alembic/versions/0001_initial.py`. PostgreSQL requires the `vector` extension.

## Chapter 10: Debugging and Troubleshooting

### Troubleshooting Decision Tree

```mermaid
flowchart TD
    T1[Issue Observed] --> T2[Backend or Frontend?]
    T2 -->|Backend| T3[Check Uvicorn Logs]
    T2 -->|Frontend| T4[Check Browser Console]
    T3 --> T5[Authentication Error?]
    T5 -->|Yes| T6[Verify JWT_SECRET & Tokens]
    T5 -->|No| T7[Database Error?]
    T7 -->|Yes| T8[Run alembic upgrade head]
    T7 -->|No| T9[Check API Routes]
    T4 --> T10[Network Tab: Failed Request?]
    T10 -->|Yes| T11[Check API Endpoint]
    T10 -->|No| T12[Check JavaScript Errors]
    T6 --> T13[Refresh Token / Re-login]
    T8 --> T13
    T9 --> T13
    T11 --> T13
    T12 --> T13

    style T1 fill:#e1f5fe
    style T13 fill:#e8f5e9,stroke:#1b5e20
```

### Backend

```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Inspect Uvicorn terminal output for SQL or route exceptions. Use FastAPI OpenAPI for request/response validation.

### Frontend

```bash
cd frontend
npm run dev
```

Open browser developer tools for network requests and console errors. Axios requests use bearer authorization and `/api/v1` base routing.

### Database

```bash
cd backend
.venv/bin/python -c "from app.db.session import engine; print(engine.url)"
```

### Common Fixes

| Issue | Fix |
|---|---|
| Authentication 401 | Refresh or clear stale local storage. |
| Cross-user 404 | Ownership checks are intentionally strict. |
| PDF preview blank | Verify the stored file exists and the route uses bearer auth. |
| SQLite vector syntax | Use the in-process retrieval branch. |
| PostgreSQL syntax | Use pgvector branch and valid database credentials. |
| Docker unavailable | Install Docker and verify the daemon. |

## Chapter 11: Testing

Run backend tests:

```bash
cd backend
.venv/bin/pytest
.venv/bin/pytest -q tests/test_api.py
```

Run frontend build:

```bash
cd frontend
npm run build
npm run lint
```

Manual end-to-end test:
1. Register and login.
2. Upload `/tmp/documind-sample.pdf` or another PDF.
3. Confirm completed status and 2-page extraction.
4. Open preview and download.
5. Create a conversation.
6. Ask a document question.
7. Verify citations and pages.
8. Rename the conversation.
9. Cancel and confirm deletion.
10. Log in as another user and verify 404 for private resources.

## Chapter 12: Production Deployment

### Required Preparation

- Set a long random `JWT_SECRET`.
- Set PostgreSQL `DATABASE_URL`.
- Set restrictive `CORS_ORIGINS`.
- Set mock or real AI providers.
- Configure persistent upload storage.
- Configure TLS/HTTPS.
- Run migrations.

### Docker Deployment

```bash
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose ps
docker compose logs -f backend frontend
docker compose down
```

### Production Build

```bash
cd frontend
npm ci
npm run build
```

Serve `frontend/dist` through Nginx or a CDN. Configure `/api/` to proxy to FastAPI. Run the backend with Uvicorn or Gunicorn plus Uvicorn workers behind a reverse proxy.

### Monitoring

- Expose health checks at `/api/v1/health`.
- Record request errors and provider failures without secrets or document text.
- Back up PostgreSQL and upload storage independently.
- Test restore procedures periodically.
- Restart/revoke refresh tokens if signing secrets rotate.

## Chapter 13: Code Execution Diagrams

### Overall Authentication Flow

```mermaid
flowchart TD
    A[Registration or Login] --> B[Validate Credentials]
    B --> C[Argon2 Password Check]
    C --> D[Create Access JWT]
    C --> E[Create Hashed Refresh Token]
    D --> F[Frontend Stores Access Token]
    E --> G[Database Stores Refresh Record]
    F --> H[Bearer API Dependency]
    H --> I[Load User and Apply Ownership]
```

### API Request Processing Sequence

```mermaid
sequenceDiagram
    participant Client as React Client
    participant Gateway as Axios Client
    participant API as FastAPI Route
    participant Auth as Auth Dependency
    participant Svc as Domain Service
    participant DB as SQLAlchemy DB

    Client->>Gateway: HTTP Request + Bearer Token
    Gateway->>API: Forward Request
    API->>Auth: Validate JWT + Session
    Auth->>DB: Load User & Scopes
    DB-->>Auth: User Record
    Auth-->>API: Authorized Context
    API->>Svc: Execute Business Logic
    Svc->>DB: Read/Write Records
    DB-->>Svc: Result
    Svc-->>API: Serialized Response
    API-->>Gateway: HTTP Response
    Gateway-->>Client: Parsed Data
```

### Document Management Flow

```mermaid
flowchart TD
    A[Upload PDF] --> B[Validate Extension Size and Header]
    B --> C[Hash and Detect Duplicate]
    C --> D[Generate UUID Filename]
    D --> E[Store File]
    E --> F[Extract Pages]
    F --> G[Create Chunks]
    G --> H[Generate Embeddings]
    H --> I[Persist Vectors and Metadata]
    I --> J[Mark Completed]
```

### Chat Creation and Deletion Flow

```mermaid
sequenceDiagram
    actor User
    participant UI
    participant API
    participant DB

    User->>UI: Create or select chat
    UI->>API: POST or GET conversation
    API->>DB: Enforce owner and persist/load
    User->>UI: Send question
    UI->>API: POST message
    API->>DB: Store question and answer
    User->>UI: Select delete chat
    UI->>User: Confirmation dialog
    User->>UI: Confirm
    UI->>API: DELETE conversation
    API->>DB: Cascade-delete conversation messages
    API-->>UI: 204
    UI->>UI: Remove active chat and select next chat
```

### Production Deployment Flow

```mermaid
flowchart LR
    Source[Source Repository] --> BuildFE[Build React Assets]
    Source --> BuildBE[Build FastAPI Image]
    BuildBE --> DBMigrate[Alembic Upgrade]
    DBMigrate --> DB[(PostgreSQL pgvector)]
    BuildBE --> Backend[FastAPI Backend]
    BuildFE --> CDN[Nginx/CDN]
    CDN --> HTTPS[HTTPS Domain]
    HTTPS --> Backend
    Backend --> Storage[Persistent Upload Volume]
```
