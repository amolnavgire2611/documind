# Author: Amol Navgire
# DocuMind AI Project Guide

> **Version:** 2.0 · **Last Updated:** 2026-11-30 · **Migration Head:** `0006_organizations_workspaces`

DocuMind AI is a React/TypeScript and FastAPI document workspace with upload processing, authorized search, and evidence-linked chat. This guide summarizes implemented behavior and links to the more detailed reference pages.

## Documentation Map

```mermaid
mindmap
  root((DocuMind AI))
    Core
      Project Guide
      README
      User Guide
      Developer Guide
    Reference
      API Documentation
      Database Documentation
      System Architecture
    Operations
      Deployment
      Security Review
      Testing
    Audit & Tracking
      Audit Report
      Feature Verification
      Implementation Report
      Test Report
      UI Completion Report
      UI Recovery Report
```

## Product Capabilities

```mermaid
flowchart LR
    subgraph Auth["Authentication & Account"]
        A1[Register / Login]
        A2[JWT Access + Refresh Tokens]
        A3[Refresh Rotation & Reuse Revocation]
        A4[Profile / Password Changes]
        A5[Account Deletion (password-confirmed)]
    end

    subgraph Ingest["Document Ingestion"]
        I1[Upload: PDF, TXT, DOCX, XLSX, CSV, PPTX, MD, HTML]
        I2[Duplicate Detection (SHA-256)]
        I3[Page / Sheet / Slide Extraction]
        I4[Chunking & Embeddings]
        I5[Background Processing & Retry]
        I6[Preview, Download, Trash, Restore]
    end

    subgraph Search["Search & Chat"]
        S1[Hybrid Retrieval: Vector + Full-Text]
        S2[Rank Fusion (PostgreSQL)]
        S3[Grounded Answers with Citations]
        S4[SSE Streaming Chat]
        S5[Conversation History & Management]
    end

    subgraph Studio["AI Studio"]
        ST1[Summaries]
        ST2[Two-Document Comparison]
        ST3[Quiz & Flashcards]
        ST4[Table Extraction]
        ST5[Mind Maps]
    end

    subgraph Tenant["Organizations & Workspaces"]
        T1[Organizations & Departments]
        T2[Workspaces & Memberships]
        T3[Roles: Admin / Manager / Employee / Viewer]
        T4[Expirable, Hashed Invitations]
        T5[Workspace-Scoped Docs & Chat]
    end

    Auth --> Ingest
    Ingest --> Search
    Search --> Studio
    Studio --> Tenant

    style Auth fill:#e1f5fe,stroke:#01579b
    style Ingest fill:#fff3e0,stroke:#e65100
    style Search fill:#f3e5f5,stroke:#4a148c
    style Studio fill:#e8f5e9,stroke:#1b5e20
    style Tenant fill:#fce4ec,stroke:#880e4f
```

### Authentication & Account

- Registration/login with bearer access tokens, refresh rotation and reuse revocation
- Profile and password changes, active session controls
- Password-confirmed account deletion with shared-data handoff to an active organization admin

### Document Upload & Processing

- PDF/TXT/DOCX/XLSX/CSV/PPTX/Markdown/HTML upload with configurable size/page limits
- Duplicate detection, page extraction, chunking, embeddings, background processing, retry
- Preview, download, trash, restore, and metadata editing

### Dashboard & Library

- Database-backed dashboard aggregates and category chart
- Document date/type/category/status filters, sorting, pagination, retry
- Document-content search and source-page navigation
- List/grid library views, exact tag filters, secure ZIP download
- Extracted-text JSON/CSV/print-to-PDF exports

### Search & RAG Chat

- Private-owner and workspace-role scoped vector retrieval
- PostgreSQL full-text retrieval and rank fusion
- Responses persist with citations derived from retrieved authorized chunks
- SSE chat streaming, context-document selection, conversation history, rename, pin, export, delete

### AI Studio

- Provider-backed summaries, two-document comparison, quiz/flashcard generation
- Table extraction and mind maps with verified page citations
- Partial-context indicator; requires a configured non-mock LLM

### Voice & Accessibility

- Voice input and read-aloud controls in chat (browser speech APIs)
- Usage summary, dark/light theme, responsive navigation
- Status/loading/error feedback

### Tenancy & Teams

- User-scoped notification center and recent audit activity timeline
- Organizations, departments, workspace memberships and roles
- Revocable expiring invitation tokens, workspace-scoped documents/conversations
- Settings controls for team access

### Enterprise Automation UI

- Premium grouped shell with organization/workspace context, breadcrumbs, command search, notifications, theme controls, and mobile navigation.
- Documents page with upload progress/cancel, recent documents, list/grid layout, advanced filters, bulk operations, preview/export, metadata, trash, and restore.
- Live Automation Overview and Analytics using document dashboard, activity, notification, and usage APIs.
- Document Intelligence and Template Gallery connected to classification, extraction template, extraction, and correction APIs.
- Workflow Builder provides browser-local drafts only. Approvals and Tasks are development states until workflow/approval/task backend APIs exist.

### Capability Flow

```mermaid
flowchart LR
    subgraph UI["Frontend Capabilities"]
        UI1[Responsive Shell]
        UI2[Document Library]
        UI3[Chat Interface]
        UI4[AI Studio]
        UI5[Settings & Tenancy]
        UI6[Automation Dashboard]
    end

    subgraph API["Backend APIs"]
        A1[Auth & Sessions]
        A2[Documents & Folders]
        A3[Search & RAG]
        A4[Conversations]
        A5[AI Studio & Intelligence]
        A6[Notifications & Activity]
    end

    UI --> API
    API --> DB[(PostgreSQL / SQLite)]
    DB --> API

    style UI fill:#e1f5fe,stroke:#01579b
    style API fill:#fff3e0,stroke:#e65100
    style DB fill:#e8f5e9,stroke:#1b5e20
```

## Development Providers

The local configuration uses deterministic mock providers. Mock embeddings are not semantic vectors; mock chat quotes retrieved excerpts without calling a language model. The Search and Chat screens label mock mode. Production config rejects mocks and requires configured provider keys.

## Setup

See [README](README.md) for local development and Compose setup. Use a persistent random `JWT_SECRET`; configure `NGINX_MAX_BODY_SIZE` at least 1 MB above `MAX_UPLOAD_SIZE_MB` when changing upload limits.

## Reference Documentation

- [Architecture and current boundaries](docs/ARCHITECTURE.md)
- [API routes and contracts](API_DOCUMENTATION.md)
- [Database entities and migrations](DATABASE_DOCUMENTATION.md)
- [Deployment configuration](docs/DEPLOYMENT.md)
- [Security controls and limitations](docs/SECURITY.md)
- [Testing coverage and production verification plan](docs/TESTING.md)
- [Phase 1 audit and implementation checklist](docs/PHASE1_AUDIT.md)
- [Current development status](docs/development-status.md)

## Not Implemented in This Release

Workspace deletion, shared knowledge bases, invitation email delivery, notification preferences, conversation archive, message feedback/regeneration, reranking, per-user quotas, and native `.xlsx` generation are not implemented. Email verification and password-reset delivery are not configured; password reset currently returns HTTP 503. AI Studio rejects mock mode; its output quality requires real-provider evaluation. PostgreSQL/pgvector, Redis/Celery, nginx streaming, and Docker startup require environment-level verification.
