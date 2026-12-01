# Author: Amol Navgire
# DocuMind AI Database Design

## Database Design Overview

```mermaid
erDiagram
    USER ||--o{ DOCUMENT : owns
    USER ||--o{ REFRESH_TOKEN : owns
    USER ||--o{ USER_SESSION : has
    USER ||--o{ CONVERSATION : owns
    USER ||--o{ ACTIVITY : produces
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

    CONVERSATION ||--o{ MESSAGE : contains
    MESSAGE ||--o{ MESSAGE_CITATION : references

    style USER fill:#e1f5fe,stroke:#01579b
    style ORGANIZATION fill:#fff3e0,stroke:#e65100
    style WORKSPACE fill:#f3e5f5,stroke:#4a148c
    style DOCUMENT fill:#e8f5e9,stroke:#1b5e20
    style CONVERSATION fill:#fce4ec,stroke:#880e4f
```

## Database Modes

### Local Development (SQLite)

- `DATABASE_URL=sqlite:///./documind.db`
- Schema changes managed through Alembic
- SQLite vector operations via Python cosine similarity
- Designed for development and testing only

### Production (PostgreSQL with pgvector)

- `DATABASE_URL=postgresql+psycopg://user:password@host:5432/documind`
- Requires `vector` extension: `CREATE EXTENSION IF NOT EXISTS vector`
- pgvector native cosine distance for efficient similarity search
- Designed for production workloads

## Tables

### `users`

Primary account data: UUID primary key, unique email, name, Argon2 password hash, active flag, timestamps.
- Indexes: `ix_users_email` (unique)

### `refresh_tokens`

Hashed refresh token (SHA-256), owner foreign key, expiration, revocation timestamp, creation timestamp.
- Indexes: `ix_refresh_tokens_token_hash` (unique), `ix_refresh_tokens_user_id`
- Security: tokens never stored plaintext

### `user_sessions`

Active login session records with session identifier, owner, expiration, and timestamps.

### `document_folders`

Owned folders with name and timestamps.
- Foreign key to users with on-delete CASCADE
- Indexes: `ix_document_folders_owner_id`

### `documents`

Owner, optional workspace, source filename, generated storage filename, MIME type, size, SHA-256 hash, status, page count, metadata, processing error, folder, tags, category, favorite flag, deleted timestamp, last-accessed timestamp, and timestamps.
- Foreign key to folders with on-delete SET NULL
- Indexes: `ix_documents_owner_id`, `ix_documents_file_sha256`, `ix_documents_folder_id`
- Soft deletion: `deleted_at` sets instead of remove

### `document_pages`

Document foreign key, page number, extracted text, and unique document/page constraint.
- Unique constraint: `uq_document_page_number` (document_id, page_number)
- Indexes: `ix_document_pages_document_id`

### `document_versions`

Stored versions for a document: version number, size, hash, storage name, and creation timestamp.
- Unique constraint: `uq_document_version` (document_id, version_number)
- Indexes: `ix_document_versions_document_id`

### `document_chunks`

Document and owner foreign keys, stable chunk index, text, page numbers, provider/model metadata, and 384/768/1536-dimension vector.
- Unique constraint: `uq_document_chunk_index` (document_id, chunk_index)
- Indexes: `ix_document_chunks_document_id`, `ix_document_chunks_owner_id`
- pgvector column with ivfflat or hnsw index for production

### `document_analyses`

Document foreign key, analysis type, JSON content, and creation timestamp.
- Unique constraint: `uq_document_analysis_type` (document_id, analysis_type)
- Indexes: `ix_document_analyses_document_id`

### `activities`

User foreign key, action, resource type and ID, JSON details, and creation timestamp.
- Indexes: `ix_activities_user_id`

### `conversations`

Owner, optional workspace, title, pinned flag, and timestamps.
- Foreign key to users with on-delete CASCADE
- Indexes: `ix_conversations_owner_id`
- `is_pinned` flag for conversation prioritization

### `messages`

Conversation foreign key, role, content, JSON metadata/citations, and creation timestamp.
- Indexes: `ix_messages_conversation_id`
- Cascades delete on conversation removal

### `organizations`, `organization_memberships`, `departments`, `workspaces`, `workspace_memberships`, `organization_invitations`

Organization records have admin/member roles. Workspaces belong to an organization and may belong to a department. Membership roles are checked by the API and database. Invitations store token hashes, invited email, role, expiration, and acceptance time; the raw token is returned once by the API. Invitation delivery is not configured.

### Supporting Tables

`message_citations`, `usage_records`, `audit_logs`, `notifications`, `background_jobs`, `categories`

These supporting entities track validated message citations, provider usage, security-relevant activity, notification records, asynchronous processing jobs, and document categories.

## Indexes

### Vector Indexes (Production)

| Index Type | Description | Use Case |
|---|---|---|
| **ivfflat** | Approximate nearest neighbor, requires `lists` parameter | Large datasets, faster build |
| **hnsw** | Hierarchical Navigable Small World | Better precision at higher recall |

Index creation:
```sql
CREATE INDEX CONCURRENTLY ON document_chunks USING ivfflat (embedding) WITH (lists = 100);
```

Tune `lists` based on dataset size: ~10 lists per million vectors.

### B-Tree Indexes

- `ix_users_email` - unique email lookup
- `ix_refresh_tokens_token_hash` - unique token verification
- `ix_documents_file_sha256` - duplicate detection
- `ix_document_pages_document_id` - page queries
- `ix_document_chunks_document_id` - chunk queries per document
- `ix_document_chunks_owner_id` - owner-scoped chunk queries
- `ix_conversations_owner_id` - user conversation listing
- `ix_messages_conversation_id` - message history loading

## Trash and Restore

Document deletion sets `deleted_at` timestamp instead of removing the record. Normal list queries exclude trashed records (`deleted_at IS NULL`). `/trash` endpoint lists only trashed records (`deleted_at IS NOT NULL`). Restore clears `deleted_at` to nil. Purge permanently deletes the record and associated storage file.

## Migration Commands

```bash
cd backend
.venv/bin/alembic upgrade head    # Apply all pending migrations
.venv/bin/alembic revision --autogenerate -m "describe change"  # Create new migration
.venv/bin/alembic downgrade -1    # Revert last migration
.venv/bin/alembic current         # Show current revision
.venv/bin/alembic heads           # Show migration heads
```

## Backup

- PostgreSQL: use `pg_dump` and encrypted storage for backups.
- Upload volume: back up the configured `UPLOAD_DIR` with point-in-time database backups aligned where possible.
- SQLite: stop the app and copy `backend/documind.db` plus `backend/uploads` for local-only backups.

### Data Normalization Flow

```mermaid
flowchart LR
    Raw[Raw Uploaded File] --> Validate[Validate Type & Size]
    Validate --> Hash[Compute SHA-256 Hash]
    Hash --> Store[Store with UUID Name]
    Store --> Extract[Extract Text by Page/Sheet/Slide]
    Extract --> Chunk[Chunk Text 1200/150 chars]
    Chunk --> Embed[Generate Embeddings]
    Embed --> Persist[Persist Vectors + Metadata]
    Persist --> Index[Create Vector Index]
    Index --> Query[Authorized Retrieval]

    style Raw fill:#e1f5fe
    style Query fill:#e8f5e9,stroke:#1b5e20
```

### Index Selection Guide

| Query Pattern | Recommended Index | Rationale |
|---|---|---|
| Email lookup | B-Tree on `users.email` | Unique constraint, equality lookup |
| Token verification | B-Tree on `refresh_tokens.token_hash` | Unique hash lookup |
| Duplicate detection | B-Tree on `documents.file_sha256` | Hash-based dedup |
| Page queries | B-Tree on `document_pages.document_id` | Join with document |
| Chunk retrieval | B-Tree on `document_chunks.document_id` | Get chunks per document |
| Owner-scoped chunks | B-Tree on `document_chunks.owner_id` | Filter by owner |
| Vector similarity | HNSW or IVFFlat on `document_chunks.embedding` | Approximate nearest neighbor |
| Conversation listing | B-Tree on `conversations.owner_id` | User's conversations |
| Message history | B-Tree on `messages.conversation_id` | Get messages per conversation |

## Configuration Notes

- Local SQLite mode must be migrated through Alembic; import/startup does not alter the schema. It does not exercise the PostgreSQL Alembic path.
- The vector dimension is provider-specific. Keep `EMBEDDING_DIMENSIONS`, the embedding model, and PostgreSQL migration state aligned.
- Usage, audit, session, notification, and background-job models are present. Workspace membership is supported; per-user quota enforcement and notification preferences remain absent.
