# Author: Amol Navgire
# DocuMind AI — User Guide

DocuMind AI is a document intelligence workspace for uploading and searching documents, asking grounded questions, and reviewing page- or section-level source references.

- **Backend**: Python 3.12 + FastAPI + SQLAlchemy 2 + PyMuPDF (Uvicorn server)
- **Frontend**: React 19 + TypeScript + Vite
- **Database**: SQLite (local dev) or PostgreSQL 16 + pgvector (Docker)
- **AI providers**: Mock (dev, no credentials) or OpenAI-compatible (real models)

## User Journey

```mermaid
flowchart LR
    J1[Register / Login] --> J2[Upload Document]
    J2 --> J3[Processing: Extract & Embed]
    J3 --> J4[Search or Chat]
    J4 --> J5[Review Answers with Citations]
    J5 --> J6[Export or Organize]
    J6 --> J7[Manage Workspaces (optional)]
    
    style J1 fill:#e1f5fe
    style J2 fill:#fff3e0
    style J3 fill:#f3e5f5
    style J4 fill:#e8f5e9
    style J5 fill:#fce4ec
    style J6 fill:#f1f8e9
    style J7 fill:#f5f5f5
```

---

## 1. Running the Frontend and Backend

### Deployment Decision Matrix

| Scenario | Recommended Approach | When to Use |
|---|---|---|
| Local development (no Docker) | Option A: Backend + Frontend directly | Development, testing, quick iterations |
| Full stack with Docker | Option B: Docker Compose | Production-like environment, team sharing |
| Production deployment | Docker Compose + Production overrides | Production workloads, real AI providers |

### Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.12+ |
| Node.js | 24+ |
| npm | 11+ |
| Git | any |

### Option A: Run Locally (no Docker)

#### Backend

1. Open a terminal in `/home/anishka/documind/backend`
2. Activate the virtual environment (already created):
   ```bash
   cd /home/anishka/documind/backend
   source .venv/bin/activate
   ```
3. Install dependencies (if not already installed):
   ```bash
   pip install -e '.[dev]'
   ```
4. Ensure `.env` exists at the project root (`/home/anishka/documind/.env`) with `JWT_SECRET` set:
   ```bash
   cp ../.env.example ../.env   # from backend/
   # Edit .env and set a strong JWT_SECRET, e.g.:
   # JWT_SECRET=$(openssl rand -hex 32)
   ```
5. Run the database migrations (SQLite dev database at `backend/documind.db`):
   ```bash
   alembic upgrade head
   ```
   Back up any existing database before changing migration history. Do not stamp a revision to bypass a migration failure; inspect the schema and resolve the migration issue against a disposable copy first.
6. Start Uvicorn:
   ```bash
   .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

Backend is now running at **`http://localhost:8000`**
- API docs: `http://localhost:8000/api/docs`
- Health: `http://localhost:8000/api/v1/health`

#### Frontend

1. Open a second terminal in `/home/anishka/documind/frontend`
2. Install dependencies (if not already installed):
   ```bash
   cd /home/anishka/documind/frontend
   npm install
   ```
3. Start Vite dev server:
   ```bash
   npm run dev
   ```

Frontend is now running at **`http://localhost:5173`**
- The Vite config proxies `/api` requests to `http://localhost:8000`

### Option B: Run with Docker Compose

1. Copy `.env.example` to `.env` and set a persistent random `JWT_SECRET`:
   ```bash
   cp .env.example .env
   JWT_SECRET=$(openssl rand -hex 32)
   # Edit .env and paste the JWT_SECRET value
   ```
2. Start the full stack (PostgreSQL, Redis, Backend, Celery worker, Frontend/nginx):
   ```bash
   docker compose up --build
   ```
3. Run migrations inside the backend container:
   ```bash
   docker compose exec backend alembic upgrade head
   ```
4. View logs:
   ```bash
   docker compose logs -f
   ```
5. Stop:
   ```bash
   docker compose down
   ```

Frontend: `http://localhost:5173` | Backend: `http://localhost:8000`

### Resolving Port Conflicts

If either service fails to start because its port is already in use:

#### Check what is using a port

```bash
# Linux
sudo fuser -k 8000/tcp   # kills process on backend port
sudo fuser -k 5173/tcp   # kills process on frontend port

# Or check first without killing
sudo lsof -i :8000
sudo lsof -i :5173
```

#### Change the backend port

Edit `/home/anishka/documind/.env`:
```env
APP_PORT=8001
```
Then start the backend on the new port:
```bash
.venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```
Also update CORS_ORIGINS if needed.

#### Change the frontend port

```bash
cd /home/anishka/documind/frontend
npm run dev -- --port 5174
```
Or edit `vite.config.ts`:
```ts
server: {
  host: '0.0.0.0',
  port: 5174,
  proxy: { '/api': 'http://localhost:8000' },
},
```

If you change the frontend port, add it to `CORS_ORIGINS` in `.env`:
```env
CORS_ORIGINS=http://localhost:5173,http://localhost:5174
```

#### Verify Both Services Are Running

```bash
curl http://localhost:8000/api/v1/health
# Expected: {"status":"ok","service":"documind-ai",...}

curl -s -o /dev/null -w "%{http_code}" http://localhost:5173/
# Expected: 200
```

---

## 2. How to Upload a Document

### Step-by-Step (via the Web UI)

1. Open the frontend: **`http://localhost:5173`**
2. Register a new account or log in with existing credentials:
   - Use an account you control. Do not use credentials copied from example documentation.
3. After logging in, navigate to the **Documents** page.
4. Click the **Upload** button (or drop supported files into the upload zone).
5. Select files up to the configured size limit. PDFs use the configured page limit; XLSX sheets and PPTX slides retain sheet or slide references.
6. Wait for processing. The document status will move through:
   - `QUEUED` → `PROCESSING` → `COMPLETED` (or `FAILED` if the queue is down)

### Document Upload Flow

```mermaid
flowchart LR
    U1[Select File(s)] --> U2[Validate Type & Size]
    U2 --> U3[SHA-256 Duplicate Check]
    U3 --> U4[Store with UUID Name]
    U4 --> U5[Create Job Record]
    U5 --> U6[Worker Extracts Text]
    U6 --> U7[Chunk & Embed]
    U7 --> U8[Persist Vectors]
    U8 --> U9[Status: COMPLETED]
    
    style U9 fill:#e8f5e9,stroke:#1b5e20,stroke-width:2px
```

### Supported File Formats

| Format | Extension | MIME Type | Max Size |
|---|---|---|----------|
| PDF | `.pdf` | `application/pdf` | 25 MB |
| Text | `.txt` | `text/plain` | 25 MB |
| Word | `.docx` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | 25 MB |
| Spreadsheet | `.xlsx` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | 25 MB |
| CSV | `.csv` | `text/csv` | 25 MB |
| Presentation | `.pptx` | `application/vnd.openxmlformats-officedocument.presentationml.presentation` | 25 MB |
| Markdown | `.md`, `.markdown` | `text/markdown` | 25 MB |
| HTML | `.html`, `.htm` | `text/html` | 25 MB |

### Upload via API (curl)

```bash
# 1. Get an access token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"your-email@example.com","password":"your-password"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 2. Upload the document
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/your-document.pdf"
```

### What Happens After Upload

1. The file is stored with a generated UUID filename in the configured upload directory.
2. A background job (`document.process`) is created.
3. The ingestion parser extracts text with page references for PDFs, worksheet references for XLSX, slide references for PPTX, and a single source page for text-oriented formats.
4. Text is split into chunks (1200 chars, 150 char overlap).
5. Embeddings are generated (mock provider in dev; OpenAI-compatible in prod).
6. Chunks and embeddings are persisted for retrieval.
7. Status becomes `COMPLETED` — the document is now searchable and chat-ready.

### Troubleshooting Uploads

| Error | Cause | Fix |
|-------|-------|-----|
| `400 This document has already been uploaded` | Duplicate SHA-256 hash | Upload a different file, or delete the existing document first |
| `400 File exceeds the maximum upload size` | File > 25 MB | Compress or split the PDF |
| `400 Invalid PDF file` | Not a real PDF | Provide a valid `.pdf` file |
| `503 Service Unavailable` | Queue unavailable outside the local development fallback | In local development, the API falls back to an in-process worker. For durable processing and production-like behavior, start Redis and the Celery worker using Docker Compose. In production, configure the broker and retry processing after it recovers. |
| `429 Rate limit exceeded` | Too many requests in 60s | Wait ~60 seconds, or increase rate limits in `backend/app/middleware/rate_limit.py` |

---

## 3. Organizations and Shared Workspaces

1. Open **Settings → Organizations & workspaces**.
2. Create an organization. You become its organization admin.
3. Create a workspace under that organization.
4. To invite a teammate, enter their email and organization role, then create an invitation. DocuMind displays a one-time token; copy it and send it to the invited person through a trusted channel. Invitation email delivery is not configured.
5. The teammate signs in with the invited email, pastes the token into **Accept an invitation token**, and accepts. An organization admin can then add them to a workspace and choose their workspace role.
6. On **Documents**, choose **Save new uploads to** before uploading to a shared workspace. The default is **Personal library**. Existing personal documents are not moved or shared automatically.
7. In **AI Assistant**, choose **New chat in** before creating the conversation. A workspace conversation searches only documents in that workspace. A personal conversation can search the user's private documents and other workspaces they can access.
8. Organization admins can change or remove organization members and revoke an unused invite token. Removing an organization member also removes their memberships in that organization's workspaces.

### Workspace Roles

| Role | Capabilities |
|------|-------------|
| **Workspace admin** | Manage workspace members and shared documents/conversations. |
| **Manager** | Upload, edit, delete, download, and use AI on workspace documents; manage shared conversations. |
| **Employee** | Upload, view, download, chat, and use AI Studio. |
| **Viewer** | View/download documents and use document chat; cannot upload, edit, delete, or run AI Studio tools. |

Organization admins can see and manage every workspace in their organization. Private documents remain visible only to their owner. Deleting an account removes private files and transfers shared workspace records to an active organization admin. An organization must retain another active admin before one can delete their account.

---

## 4. Search and Chat

### Asking a Question

1. Navigate to **AI Assistant** (chat).
2. Create a new conversation or select an existing one.
3. Optionally select specific documents to search within.
4. Type your question and press Enter.
5. The answer streams in with citations showing source document and page numbers.

### Chat Flow

```mermaid
sequenceDiagram
    participant User
    participant UI as Chat UI
    participant API as FastAPI API
    participant Ret as Retrieval Service
    participant DB as Database
    participant LLM as LLM Provider

    User->>UI: Type question
    UI->>API: POST /conversations/{id}/messages
    API->>Ret: Retrieve authorized chunks
    Ret->>DB: Query vector + full-text
    DB-->>Ret: Return ranked chunks
    Ret->>LLM: Send evidence + question
    LLM-->>API: Stream answer (SSE)
    API->>DB: Persist answer + citations
    API-->>UI: Stream tokens to user
    UI-->>User: Display answer with citations
```

---

## 5. AI Studio

AI Studio (summaries, comparison, quiz, flashcards, table extraction, mind maps) requires a **real LLM provider**. In mock mode it returns "unavailable".

### Setup

1. Configure provider in `.env`:
   ```
   LLM_PROVIDER=openai-compatible
   LLM_MODEL=gpt-4o-mini
   LLM_API_KEY=sk-...
   LLM_API_BASE=https://api.openai.com/v1
   EMBEDDING_PROVIDER=openai-compatible
   EMBEDDING_MODEL=text-embedding-3-small
   EMBEDDING_DIMENSIONS=1536
   EMBEDDING_API_KEY=sk-...
   EMBEDDING_API_BASE=https://api.openai.com/v1
   ```
2. Restart backend.
3. Log in at http://localhost:5173/login.
4. Upload a document and wait for status = COMPLETED.
5. Open Studio at http://localhost:5173/studio:
   - Select the document
   - Choose a tool (Summary, Compare, Quiz, Flashcards, Table extraction, Mind map)
   - For Compare, select two documents
   - Click Run; results render and can be exported as CSV/JSON or printed to PDF

---

## 6. Project Details

### Architecture

```mermaid
flowchart TD
    Browser[Browser: React/Vite] --> Axios[Axios API Client]
    Axios --> API[FastAPI Routes]
    API --> Auth[Auth: JWT + Ownership]
    Auth --> Svc[Services: PDF, Retrieval, RAG]
    Svc --> DB[(Database: SQLite / PostgreSQL + pgvector)]
    Svc --> FS[File Storage: UUID-named files]
    Svc --> EP[Embedding Provider: mock / OpenAI-compatible]
    Svc --> LP[LLM Provider: mock / OpenAI-compatible]
```

### Folder Structure

```
/home/anishka/documind/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # HTTP route definitions
│   │   ├── api/dependencies.py # Authentication dependency (JWT bearer)
│   │   ├── auth/              # Password hashing (Argon2) and JWT utilities
│   │   ├── core/              # Settings and application constants
│   │   ├── db/                # SQLAlchemy engine and base
│   │   ├── models/            # Database entities
│   │   ├── pdf/               # PyMuPDF extraction and chunking
│   │   ├── providers/         # Embedding and LLM implementations
│   │   ├── repositories/      # Data access layer
│   │   ├── schemas/           # Pydantic request/response types
│   │   ├── services/          # Shared retrieval and domain helpers
│   │   └── main.py            # FastAPI app entry point
│   ├── alembic/               # Database migrations
│   ├── tests/                 # Pytest suite
│   ├── workers.py             # Celery worker tasks (document ingestion)
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── documind.db            # SQLite dev database
├── frontend/
│   ├── src/
│   │   ├── App.tsx            # Routed application screens and components
│   │   ├── api.ts             # Axios client and shared frontend types
│   │   └── custom.css         # Application design system
│   ├── index.html
│   ├── vite.config.ts         # Vite dev server + /api proxy to :8000
│   ├── package.json
│   ├── tsconfig.json
│   ├── nginx.conf             # Production frontend server
│   └── Dockerfile
├── bruno/                     # API collection (Bruno client)
├── docs/                      # Supplementary architecture documentation
├── .env                       # Runtime environment variables
├── .env.example               # Template environment file
├── docker-compose.yml         # Local development stack
├── docker-compose.production.yml  # Production overrides
├── README.md
├── DEVELOPER_GUIDE.md
├── PROJECT_DOCUMENTATION.md
├── API_DOCUMENTATION.md
├── DATABASE_DOCUMENTATION.md
└── SYSTEM_ARCHITECTURE.md
```

### Key Features

| Feature | Description |
|---------|-------------|
| **Authentication** | Register/login with Argon2 password hashing + JWT access/refresh tokens |
| **Document Upload** | PDF/TXT/DOCX/XLSX/CSV/PPTX/Markdown/HTML upload, duplicate detection by SHA-256, generated storage names |
| **Document Extraction** | Page-, worksheet-, and slide-aware extraction; optional OCR when Tesseract dependencies are installed |
| **Chunking** | Configurable chunk size/overlap (default 1200/150 chars) |
| **Embeddings** | Mock (dev) or OpenAI-compatible vector embeddings |
| **Search & RAG** | Semantic search over document chunks with grounded answer generation |
| **Citations** | LLM answers revalidated against retrieved chunk IDs with page references |
| **Conversations** | Create, list, rename, delete chat conversations with message history |
| **Dashboard** | Document statistics, usage, notifications, activity feed |
| **AI Studio** | Summaries, comparisons, quizzes, flashcards, table extraction, mind maps (requires real LLM) |
| **Exports** | CSV, JSON, print-to-PDF |

### Database Tables

`users`, `refresh_tokens`, `user_sessions`, `documents`, `document_pages`, `document_chunks`, `document_folders`, `document_versions`, `document_analyses`, `conversations`, `messages`, `message_citations`, `audit_logs`, `notifications`, `background_jobs`, `categories`, `activities`

### Environment Variables (`.env`)

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | `development` | `development` or `production` |
| `APP_PORT` | `8000` | Backend port |
| `DATABASE_URL` | `sqlite:///./documind.db` | SQLAlchemy database URL |
| `JWT_SECRET` | *(required)* | Secret for signing JWTs (min 32 chars) |
| `UPLOAD_DIR` | `backend/uploads` | Directory for stored documents |
| `MAX_UPLOAD_SIZE_MB` | `25` | Max upload file size in MB |
| `MAX_DOCUMENT_PAGES` | `500` | Max pages per document |
| `EMBEDDING_PROVIDER` | `mock` | `mock` or `openai-compatible` |
| `LLM_PROVIDER` | `mock` | `mock` or `openai-compatible` |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed browser origins |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis for rate limiting + Celery |

### Running Tests

```bash
# Backend
cd backend
.venv/bin/pytest

# Frontend build + lint
cd frontend
npm run build
npm run lint
```

### Manual End-to-End Test

1. Register and log in.
2. Upload a PDF.
3. Confirm status becomes `COMPLETED` and text is extracted.
4. Open document preview and download.
5. Create a conversation.
6. Ask a question about the document.
7. Verify citations and page numbers.
8. Rename the conversation, then delete it.

### Support & Escalation Flow

```mermaid
flowchart TD
    Issue[User Encounters Issue] --> CheckDocs[Check Documentation]
    CheckDocs -->|Resolved| Done1[Issue Resolved]
    CheckDocs -->|Not Resolved| CheckLogs[Check Backend Logs]
    CheckLogs -->|Error Found| FixError[Fix Configuration]
    FixError --> Done2[Issue Resolved]
    CheckLogs -->|No Clear Error| FileIssue[File GitHub Issue]
    FileIssue -->|Maintainer Review| Triage[Triage & Prioritize]
    Triage --> Fix[Implement Fix]
    Fix --> Deploy[Deploy Patch]
    Deploy --> Done3[Issue Resolved]

    style Issue fill:#fff3e0,stroke:#e65100
    style Done1 fill:#e8f5e9,stroke:#1b5e20
    style Done2 fill:#e8f5e9,stroke:#1b5e20
    style Done3 fill:#e8f5e9,stroke:#1b5e20
    style FileIssue fill:#fce4ec,stroke:#880e4f
```

### Known Limitations (Development Mode)

- Mock embeddings/LLM: deterministic but non-semantic; no real AI answers without API keys.
- Redis/Celery not running locally: development uploads and retries run through an in-process background fallback; production requires a broker.
- OCR is optional and requires Pillow, pytesseract, and the Tesseract executable. Image-only PDF pages may have no extracted text when OCR is unavailable.
- Email delivery is not configured (password reset returns 503).
- PostgreSQL/pgvector migration and tenant-query behavior have not been verified in this environment. Workspace deletion, invitation email delivery, shared knowledge bases, team analytics, per-user quotas, and native XLSX export are not implemented.

### Stopping the Services

```bash
# Kill backend (Uvicorn)
pkill -f "uvicorn app.main:app"

# Kill frontend (Vite)
pkill -f "vite"
```

Or, if using Docker Compose:
```bash
docker compose down
```

---

*Document generated for DocuMind AI local development setup.*
