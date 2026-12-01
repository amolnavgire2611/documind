# Author: Amol Navgire
# DocuMind AI Database Documentation

## Database Modes

Local development uses SQLite through `DATABASE_URL=sqlite:///./documind.db`. Schema changes are managed through Alembic; importing the DB session module does not mutate the schema.

PostgreSQL with pgvector is the production database. The migration graph has one head, `0009_template_lifecycle`, following the merge of the two historical `0002` revision IDs and the existing `0003` branch. Revision `0005` aligns the vector column with `EMBEDDING_DIMENSIONS` only when no embeddings exist; changing dimensions with populated vectors requires re-embedding first. Revision `0006` adds tenant tables and nullable workspace links; old documents/conversations remain private. Revision `0008` adds configurable classification and extraction records. Revision `0009` adds extraction-template validation, approval, AI configuration, and lifecycle state. PostgreSQL migration execution has not been verified in this environment.

## Entity Relationship Diagram

```mermaid
erDiagram
    USER ||--o{ REFRESH_TOKEN : owns
    USER ||--o{ USER_SESSION : has
    USER ||--o{ DOCUMENT : owns
    USER ||--o{ DOCUMENT_FOLDER : owns
    USER ||--o{ CONVERSATION : owns
    USER ||--o{ ACTIVITY : produces
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ ORGANIZATION_MEMBERSHIP : member_of
    USER ||--o{ WORKSPACE_MEMBERSHIP : member_of

    ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : has
    ORGANIZATION ||--o{ DEPARTMENT : contains
    ORGANIZATION ||--o{ WORKSPACE : contains
    ORGANIZATION ||--o{ ORGANIZATION_INVITATION : issues

    WORKSPACE ||--o{ WORKSPACE_MEMBERSHIP : has
    WORKSPACE ||--o{ DOCUMENT : contains
    WORKSPACE ||--o{ CONVERSATION : contains
    DEPARTMENT ||--o{ WORKSPACE : includes

    DOCUMENT_FOLDER }o--|| DOCUMENT : contains
    DOCUMENT ||--o{ DOCUMENT_PAGE : contains
    DOCUMENT ||--o{ DOCUMENT_CHUNK : contains
    DOCUMENT ||--o{ DOCUMENT_VERSION : has
    DOCUMENT ||--o{ DOCUMENT_ANALYSIS : has
    DOCUMENT ||--o| DOCUMENT_CLASSIFICATION : classified_by
    DOCUMENT ||--o{ DOCUMENT_EXTRACTION : extracted_as
    EXTRACTION_TEMPLATE ||--o{ DOCUMENT_EXTRACTION : produces

    CONVERSATION ||--o{ MESSAGE : contains
    MESSAGE ||--o{ MESSAGE_CITATION : references

    style USER fill:#e1f5fe,stroke:#01579b
    style ORGANIZATION fill:#fff3e0,stroke:#e65100
    style WORKSPACE fill:#f3e5f5,stroke:#4a148c
    style DOCUMENT fill:#e8f5e9,stroke:#1b5e20
    style CONVERSATION fill:#fce4ec,stroke:#880e4f
```

## Tables

### `users`

Primary account data: UUID primary key, unique email, name, Argon2 password hash, active flag, timestamps.

### `organizations`, `organization_memberships`, `departments`, `workspaces`, `workspace_memberships`, `organization_invitations`

Organization records have admin/member roles. Workspaces belong to an organization and may belong to a department. Membership roles are checked by the API and database. Invitations store token hashes, invited email, role, expiration, and acceptance time; the raw token is returned once by the API. Invitation delivery is not configured.

### `refresh_tokens`

Hashed refresh token, owner foreign key, expiration, revocation timestamp, and creation timestamp.

### `user_sessions`

Active login session records with session identifier, owner, expiration, and timestamps.

### `document_folders`

Owned folders with name and timestamps. Folder deletion does not delete documents (`SET NULL`).

### `documents`

Owner, optional workspace, source filename, generated storage filename, MIME type, size, SHA-256 hash, status, page count, metadata, processing error, folder, tags, category, favorite flag, deleted timestamp, last-accessed timestamp, and timestamps. A null workspace means private owner-only access.

### `document_versions`

Stored versions for a document: version number, size, hash, storage name, and creation timestamp.

### `document_pages`

Document foreign key, page number, extracted text, and unique document/page constraint.

### `document_chunks`

Document and owner foreign keys, stable chunk index, text, page numbers, vector dimension configured by `EMBEDDING_DIMENSIONS`, provider/model metadata, and creation timestamp.

### `document_analyses`

Document foreign key, analysis type, JSON content, and creation timestamp. Unique document/analysis type prevents duplicate summary records.

### `document_classifications`

One classification per document. Stores category, subtype, industry, department, business function, sensitivity, language, confidence, source, review status, matched-term/snippet evidence, correction actor, and timestamps.

### `extraction_templates`

Owner, optional workspace, name, document category, active flag, lifecycle status, archived timestamp, JSON field-definition list, validation rules, approval configuration, and AI configuration. Each field definition may contain a key, label, aliases, type, required flag, and optional regex pattern.

### `document_extractions`

One extraction per document/template pair. Stores extracted field values, source quotes and methods, confidence, status, correction actor, and timestamps. Missing required values remain `null` and must not be treated as confirmed facts.

### `activities`

User foreign key, action, resource type and ID, JSON details, and creation timestamp.

### `conversations`

Owner, optional workspace, title, pinned flag, and timestamps. Workspace conversations are visible to workspace members; retrieval is restricted to the conversation's workspace.

### `messages`

Conversation foreign key, role, content, JSON metadata/citations, and creation timestamp.

### `message_citations`, `usage_records`, `audit_logs`, `notifications`, `background_jobs`, `categories`

These supporting entities track validated message citations, provider usage, security-relevant activity, notification records, asynchronous processing jobs, and document categories.

## Relationships

- One user has many refresh tokens, sessions, documents, folders, conversations, memberships, and activities.
- An organization has memberships, departments, workspaces, and invitations. A workspace has memberships, documents, and conversations.
- One folder contains many documents; folder deletion does not delete documents (`SET NULL`).
- One document has many pages, chunks, analyses, and versions.
- One conversation has many messages.
- Private owned records cascade on account deletion. Shared workspace documents, chunks, and conversations are reassigned to an active organization admin before the account is removed.

## Indexes

- Unique users.email
- Unique refresh_tokens.token_hash
- Document owner, workspace, hash, folder indexes
- Page/chunk owner/document indexes
- Folder/analysis/activity owner/document indexes
- Conversation owner and workspace indexes
- Message conversation index
- Session owner/token indexes and background-job status indexes

## Trash and Restore

Document deletion sets `deleted_at` instead of removing the record. Normal list queries exclude trashed records. `/trash` lists the caller's private trash and workspace trash they can manage. Restore clears `deleted_at`. Purge deletes the record and storage file.

### Data Write Flow

```mermaid
flowchart LR
    W1[Upload Request] --> W2[Validate Type & Size]
    W2 --> W3[Compute SHA-256 Hash]
    W3 --> W4[Check Duplicate]
    W4 -->|Duplicate| W5[Return Existing Document]
    W4 -->|Unique| W6[Generate UUID Filename]
    W6 --> W7[Store File on Disk]
    W7 --> W8[Create Document Record]
    W8 --> W9[Create Job Record]
    W9 --> W10[Celery Worker Processes]
    W10 --> W11[Extract Text by Page]
    W11 --> W12[Chunk & Embed]
    W12 --> W13[Persist Vectors + Metadata]
    W13 --> W14[Mark COMPLETED]

    style W1 fill:#e1f5fe
    style W5 fill:#fff3e0,stroke:#e65100
    style W14 fill:#e8f5e9,stroke:#1b5e20
```

### Migration Commands

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/alembic revision --autogenerate -m "describe change"
.venv/bin/alembic downgrade -1
.venv/bin/alembic current
.venv/bin/alembic heads
```

## Backup

- PostgreSQL: use `pg_dump` and encrypted storage for backups.
- Upload volume: back up the configured `UPLOAD_DIR` with point-in-time database backups aligned where possible.
- SQLite: stop the app and copy `backend/documind.db` plus `backend/uploads` for local-only backups.

### Migration State Flow

```mermaid
stateDiagram-v2
    [*] --> HEAD_0006: alembic upgrade head
    HEAD_0006 --> HEAD_0008: alembic upgrade head (intelligence)
    HEAD_0006 --> PREVIOUS: alembic downgrade -1
    HEAD_0008 --> HEAD_0006: alembic downgrade -1
    PREVIOUS --> [*]: Fresh database

    state HEAD_0006 {
        [*] --> TenantTables
        TenantTables --> WorkspaceLinks
    }

    state HEAD_0008 {
        [*] --> ClassificationTables
        ClassificationTables --> ExtractionTables
    }

    style [*] fill:#e8f5e9,stroke:#1b5e20
```

### Configuration Notes

- Local SQLite mode must be migrated through Alembic; import/startup does not alter the schema. It does not exercise the PostgreSQL Alembic path.
- The vector dimension is provider-specific. Keep `EMBEDDING_DIMENSIONS`, the embedding model, and PostgreSQL migration state aligned.
- Usage, audit, session, notification, and background-job models are present. Workspace membership is supported; per-user quota enforcement and notification preferences remain absent.
