# Author: Amol Navgire
# DocuMind AI — Technical Execution Guide

Comprehensive step-by-step guide to install, configure, build, and run the DocuMind AI project locally and in production.

## Table of Contents
1. [Environment Setup](#1-environment-setup)
2. [Dependency Installation](#2-dependency-installation)
3. [Configuration Requirements](#3-configuration-requirements)
4. [Execution Instructions](#4-execution-instructions)
5. [Verification](#5-verification)
6. [Troubleshooting](#6-troubleshooting)

---

## 1. Environment Setup

Install the following system-level tools and runtimes before proceeding.

| Tool | Version | Purpose | Install Check |
|------|---------|---------|---------------|
| Python | 3.12 | Backend runtime | `python3 --version` |
| Node.js | 20+ | Frontend runtime | `node --version` |
| npm | Bundled with Node | Frontend package manager | `npm --version` |
| Git | 2.x | Version control | `git --version` |
| Docker | 24+ | Containerized deployment (optional) | `docker --version` |
| Docker Compose | v2 | Multi-container orchestration (optional) | `docker compose version` |
| Redis | 7+ | Celery broker / cache (production) | `redis-cli ping` |
| PostgreSQL | 16 | Production database | `psql --version` |
| pgvector extension | — | Vector search for PostgreSQL (production) | SQL: `CREATE EXTENSION vector;` |
| Tesseract OCR | 4+ | Scanned PDF OCR (optional) | `tesseract --version` |
| Pillow, pytesseract | Python | OCR image processing (optional) | via pip |

### Verify OS-level access
Ensure you can write to the project directory and bind to ports `8000` (backend) and `5173` (frontend).

---

## 2. Dependency Installation

### 2.1 Clone / Open the project
```bash
cd /home/anishka/documind
```

### 2.2 Backend dependencies
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
# On Windows use: .venv\Scripts\activate
pip install --upgrade pip
pip install -e '.[dev]'
```

This installs FastAPI, SQLAlchemy 2, Alembic, PyMuPDF, Argon2, python-jose, pytest, and other backend packages listed in `pyproject.toml` / `setup.py`.

### 2.3 Frontend dependencies
```bash
cd frontend
npm install
```

This installs React 19, TypeScript, Vite, React Router, Axios, Lucide, Zod, React Hook Form, Vitest, Testing Library, and jsdom.

### 2.4 Optional: OCR dependencies (scanned PDF support)
```bash
# Debian/Ubuntu
sudo apt-get install tesseract-ocr

# macOS
brew install tesseract

# Python OCR bridge (already in dev extras if listed)
pip install pytesseract Pillow
```

---

## 3. Configuration Requirements

### 3.1 Create the environment file
```bash
cd /home/anishka/documind
cp .env.example .env
```

### 3.2 Required `.env` variables

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `APP_ENV` | Yes | `development` or `production` | `development` |
| `JWT_SECRET` | Yes | Strong random secret for signing JWTs | `openssl rand -hex 32` |
| `DATABASE_URL` | Yes | Backend database connection string | `sqlite:///./documind.db` |
| `POSTGRES_DB` | Compose only | PostgreSQL database name | `documind` |
| `POSTGRES_USER` | Compose only | PostgreSQL username | `documind` |
| `POSTGRES_PASSWORD` | Compose only | PostgreSQL password | `changeme` |
| `MAX_UPLOAD_SIZE_MB` | No | Max upload size in MB | `25` |
| `MAX_DOCUMENT_PAGES` | No | Max pages per document | `500` |
| `NGINX_MAX_BODY_SIZE` | No | Nginx client max body size | `26m` |
| `WORKER_CONCURRENCY` | No | Celery worker concurrency | `2` |
| `EMBEDDING_PROVIDER` | No | `mock` or `openai-compatible` | `mock` |
| `EMBEDDING_MODEL` | No | Embedding model name | `mock-hash-384` |
| `EMBEDDING_DIMENSIONS` | No | Embedding vector dimensions | `384` |
| `EMBEDDING_API_KEY` | No | Embedding provider API key | `sk-...` |
| `EMBEDDING_API_BASE` | No | Embedding provider base URL | `https://api.openai.com/v1` |
| `LLM_PROVIDER` | No | `mock` or `openai-compatible` | `mock` |
| `LLM_MODEL` | No | LLM model name | `mock-local` |
| `LLM_API_KEY` | No | LLM provider API key | `sk-...` |
| `LLM_API_BASE` | No | LLM provider base URL | `https://api.openai.com/v1` |
| `CORS_ORIGINS` | No | Allowed browser origins (comma-separated) | `http://localhost:5173,http://localhost` |
| `TRUST_PROXY_HEADERS` | No | Trust `X-Forwarded-For` behind reverse proxy | `false` |
| `REDIS_URL` | No | Redis broker URL | `redis://localhost:6379/0` |
| `CELERY_BROKER_URL` | No | Celery broker URL | `redis://localhost:6379/0` |
| `CELERY_RESULT_BACKEND` | No | Celery result backend | `redis://localhost:6379/1` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Access token TTL | `30` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | Refresh token TTL | `14` |
| `RETRIEVAL_TOP_K` | No | Top-K chunks for retrieval | `5` |
| `SIMILARITY_THRESHOLD` | No | Minimum similarity score | `0.15` |
| `LOG_LEVEL` | No | Logging level | `INFO` |

### 3.3 Generate JWT_SECRET
```bash
openssl rand -hex 32
```
Paste the output into `JWT_SECRET=` in `.env`.

### 3.4 Production-specific notes
- Set `APP_ENV=production`
- Set `CORS_ORIGINS` to your public frontend domain
- Set non-mock `EMBEDDING_PROVIDER`/`LLM_PROVIDER` with real API keys
- Production rejects mock providers and missing keys
- Put TLS termination and a trusted reverse proxy in front of nginx
- Enable `TRUST_PROXY_HEADERS=true` only when a proxy overwrites forwarded client headers
- Keep `NGINX_MAX_BODY_SIZE` at least 1 MB above `MAX_UPLOAD_SIZE_MB`

---

## 4. Execution Instructions

### Option A: Local development (backend + frontend directly)

#### 4.1 Backend
```bash
cd /home/anishka/documind/backend
source .venv/bin/activate
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- `--reload` enables auto-restart on code changes (development only)
- API docs: `http://localhost:8000/api/docs`

#### 4.2 Frontend
```bash
cd /home/anishka/documind/frontend
npm run dev
```
- App: `http://localhost:5173`
- Vite proxies `/api` to `http://localhost:8000` automatically

#### 4.3 Run in parallel
Open two terminals and run the backend command in one, frontend command in the other.

### Option B: Docker Compose (full stack)

```bash
cd /home/anishka/documind
cp .env.example .env
# Edit .env: set JWT_SECRET and POSTGRES_PASSWORD
docker compose up --build
docker compose logs -f
# To stop
docker compose down
# To remove named volumes (database + uploads)
docker compose down -v
```

The development Compose stack starts:
- pgvector PostgreSQL
- Redis
- FastAPI API
- Celery worker
- React/nginx frontend

Uploaded files and database data use named volumes.

#### Production Compose
```bash
APP_ENV=production
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```

### Option C: Backend only (no frontend)
```bash
cd backend
source .venv/bin/activate
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Option D: Frontend only (against running backend)
```bash
cd frontend
npm install
npm run dev
```

---

## 5. Verification

### 5.1 Backend tests
```bash
cd backend
source .venv/bin/activate
.venv/bin/pytest -q
```
Expected: all tests pass (35+ tests).

### 5.2 Frontend build + tests
```bash
cd frontend
npm run build
npm run test
```
Expected: TypeScript project checks pass, Vite production build succeeds, Vitest tests pass.

### 5.3 Migrations
```bash
cd backend
source .venv/bin/activate
alembic heads
alembic upgrade head
```

### 5.4 Smoke test (manual)
1. Open `http://localhost:5173/login`
2. Register or log in
3. Upload a PDF/TXT/DOCX document
4. Wait for status `COMPLETED`
5. Open `http://localhost:5173/chat` and ask a question about the document
6. Open `http://localhost:5173/studio` and try a tool (summary, quiz, etc.)
7. Visit `http://localhost:8000/api/docs` to inspect the OpenAPI schema

---

## 6. Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| `JWT_SECRET` missing or weak | Auth fails at startup | Set a strong secret in `.env` |
| Port 8000 / 5173 already in use | Another process bound the port | Kill the process or change the port |
| Alembic migration fails on SQLite | pgvector DDL is PostgreSQL-only | Use SQLite locally; pgvector only in Compose/Postgres |
| Uploads stuck as `FAILED` | Redis/Celery unavailable | Local dev falls back to in-process task; production needs Redis + worker |
| AI Studio unavailable | Provider set to `mock` | Configure `LLM_PROVIDER=openai-compatible` with a real key |
| CORS errors in browser | Frontend origin not allowed | Add `http://localhost:5173` to `CORS_ORIGINS` |
| OCR not working | Tesseract not installed | Install Tesseract + Pillow + pytesseract |
| `npm run lint` crashes | oxlint binary incompatibility | Known host issue; skip lint, use `npm run build` instead |

---

**Supporting docs:** `README.md`, `PROJECT_DOCUMENTATION.md`, `docs/DEPLOYMENT.md`, `docs/ENVIRONMENT_SETUP.md`, `docs/STUDIO_SETUP.md`, `docs/AI_PROVIDER_SETUP.md`
