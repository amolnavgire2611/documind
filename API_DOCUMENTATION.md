# Author: Amol Navgire
# DocuMind AI API Documentation

Authentication endpoints require bearer access tokens unless otherwise stated.

## API Request Flow

```mermaid
flowchart LR
    Client[Client App] -->|1. Login / Register| Auth[POST /api/v1/auth/login|register]
    Auth -->|2. Receive Access Token| Store[Store JWT in localStorage]
    Store -->|3. Bearer Token on Request| API[FastAPI /api/v1]
    API -->|4. Validate JWT + Ownership| AuthZ[Auth & Tenant Authorization]
    AuthZ -->|5. Route to Service| Svc[Domain Service]
    Svc -->|6. Read/Write DB| DB[(PostgreSQL / SQLite)]
    Svc -->|7. Return Response| Client
```

## Authentication

- `POST /api/v1/auth/register` - Register with email, full name, and password.
- `POST /api/v1/auth/login` - Return access and refresh tokens.
- `POST /api/v1/auth/refresh` - Rotate a refresh token.
- `POST /api/v1/auth/logout` - Revoke a refresh token.
- `GET /api/v1/auth/me` - Return current user.
- `PATCH /api/v1/auth/me` - Update the display name.
- `DELETE /api/v1/auth/me` - Delete the current account after password confirmation; private files are removed and shared workspace records are handed to an active organization admin.
- `POST /api/v1/auth/password/change` - Change password and revoke all sessions.
- `GET /api/v1/auth/sessions` / `DELETE /api/v1/auth/sessions` - List active sessions or revoke all sessions.
- `POST /api/v1/auth/password-reset/request` - Returns `503` until email delivery is configured; no reset is claimed to have been sent.

## Organizations and Workspaces

```mermaid
flowchart TD
    Org[Organization] -->|has many| Dept[Departments]
    Org -->|has many| WS[Workspaces]
    WS -->|has many| WSM[Workspace Memberships]
    Org -->|has many| OM[Organization Memberships]
    Org -->|has many| Inv[Invitations]
    WS -->|scoped| Docs[Workspace Documents]
    WS -->|scoped| Conv[Workspace Conversations]
    User[User] -->|member of| OM
    User -->|member of| WSM
```

- `POST /api/v1/organizations` / `GET /api/v1/organizations` - Create an organization or list the current user's memberships.
- `GET /api/v1/organizations/{organization_id}` / `PATCH /api/v1/organizations/{organization_id}` - Read or rename an organization; rename requires an organization admin.
- `GET|POST /api/v1/organizations/{organization_id}/departments` - List departments or create one as an organization admin.
- `GET|POST /api/v1/organizations/{organization_id}/workspaces` - List workspaces visible to the member or create one as an organization admin. A new workspace gives its creator workspace-admin access.
- `GET /api/v1/organizations/{organization_id}/members` - List organization members as an organization admin.
- `PATCH /api/v1/organizations/{organization_id}/members/{member_id}` - Change an org role (`org_admin`, `manager`, `employee`, or `viewer`). The last active organization admin cannot be removed by account deletion.
- `DELETE /api/v1/organizations/{organization_id}/members/{member_id}` - Remove an organization member and revoke all their workspace memberships in that organization. The last organization admin cannot be removed.
- `POST /api/v1/organizations/{organization_id}/invitations` - Create an expiring invitation for a normalized email and organization role. The response includes a raw one-time token; share it with the recipient through a trusted channel. The database stores only its SHA-256 hash; email delivery is not configured.
- `DELETE /api/v1/organizations/{organization_id}/invitations/{invitation_id}` - Revoke an invitation that has not already been accepted.
- `POST /api/v1/organizations/invitations/accept` - Accept a token while authenticated as the invited email address.
- `GET|POST /api/v1/organizations/{organization_id}/workspaces/{workspace_id}/members` - List/add workspace members. A user must first belong to the organization.
- `PATCH|DELETE /api/v1/organizations/{organization_id}/workspaces/{workspace_id}/members/{member_id}` - Change or remove a workspace role.

Organization admins can access and administer all workspaces in their organization. Workspace admins and managers can manage shared documents and conversations; employees can upload, view, download, chat, and use AI Studio; viewers can view/download documents and use chat. Private documents remain visible only to their owner. Workspace IDs on documents and conversations are nullable so legacy data remains private.

## Documents

```mermaid
flowchart LR
    Upload[POST /documents] --> Validate[Validate Type/Size/Signature]
    Validate --> Dup[SHA-256 Duplicate Check]
    Dup --> Store[Store UUID Filename]
    Store --> Queue[Create Job Record]
    Queue --> Process[Celery / In-process Worker]
    Process --> Extract[Extract Pages/Sheets/Slides]
    Extract --> Chunk[Chunk & Embed]
    Chunk --> Persist[Persist Vectors + Metadata]
    Persist --> Done[Status: COMPLETED]
```

- `POST /api/v1/documents` - Multipart upload of PDF, TXT, DOCX, XLSX, CSV, PPTX, Markdown, or HTML. Optional `workspace_id` places the upload in a workspace where the caller has upload permission; omitting it keeps the file private.
- `GET /api/v1/documents/limits` - Read configured upload/page limits and supported file types; authentication is not required.
- `GET /api/v1/documents` - List non-trashed private documents and documents in accessible workspaces. Optional `workspace_id` narrows the list.
- `GET /api/v1/documents/trash` - List trashed documents the caller owns or can manage in a workspace.
- `GET /api/v1/documents/dashboard/statistics` - Return aggregate document, storage, category, and conversation statistics.
- `GET /api/v1/documents/categories` / `GET /api/v1/documents/tags` - List categories/tags currently used by the authenticated user's active documents.
- `GET /api/v1/documents/{document_id}` - Get metadata and mark as recently accessed.
- `PATCH /api/v1/documents/{document_id}` - Rename, categorize, tag, favorite, or move a document.
- `GET /api/v1/documents/{document_id}/status` - Get processing status.
- `GET /api/v1/documents/{document_id}/text` - Get extracted text by page or section.
- `GET /api/v1/documents/{document_id}/preview` - Stream an owned file inline.
- `GET /api/v1/documents/{document_id}/download` - Download an owned file.
- `DELETE /api/v1/documents/{document_id}` - Move document to trash.
- `POST /api/v1/documents/{document_id}/restore` - Restore a trashed document.
- `DELETE /api/v1/documents/{document_id}/purge` - Permanently delete a trashed document.
- `POST /api/v1/documents/{document_id}/analysis` - Generate and persist rule-based text/entity/action signals (does not call an LLM).
- `GET /api/v1/documents/{document_id}/analysis` - Read persisted analyses.
- `POST /api/v1/documents/bulk/delete` - Trash selected owned documents.
- `POST /api/v1/documents/bulk/update` - Apply folder/category/favorite updates to selected owned documents.
- `POST /api/v1/documents/bulk/download` - Download selected owned originals as a ZIP (200 MB total size limit).

## Universal Document Intelligence

- `POST /api/v1/intelligence/documents/{document_id}/classification` - Generate a deterministic classification for a completed document.
- `GET /api/v1/intelligence/documents/{document_id}/classification` - Read the persisted classification.
- `PATCH /api/v1/intelligence/documents/{document_id}/classification` - Correct a classification. Requires document update permission.
- `GET /api/v1/intelligence/templates` - List private and accessible workspace extraction templates.
- `POST /api/v1/intelligence/templates` - Create a configurable extraction template with field keys, aliases, types, and required flags.
- `PATCH /api/v1/intelligence/templates/{template_id}` - Update name, category, extraction fields, validation rules, approval configuration, AI configuration, active status, or lifecycle status.
- `POST /api/v1/intelligence/templates/{template_id}/duplicate` - Duplicate an accessible template.
- `POST /api/v1/intelligence/templates/{template_id}/archive` - Archive a template and disable future extraction.
- `POST /api/v1/intelligence/documents/{document_id}/extract/{template_id}` - Run deterministic field extraction and persist source quotes.
- `GET /api/v1/intelligence/documents/{document_id}/extractions` - List persisted extraction records.
- `PATCH /api/v1/intelligence/documents/{document_id}/extractions/{extraction_id}` - Correct extracted fields. Requires document update permission.

Classification and extraction do not infer missing values or fabricate evidence. Missing required fields remain `null` with required/not-found evidence. Human corrections are versioned in the record through status, confidence, correction actor, and timestamp fields.

Document listing accepts `page`, `page_size` (maximum 100), `search`, `status`, `category`, `tag`, `folder_id`, `mime_type`, `workspace_id`, `created_after`, `created_before`, `sort_by`, and `sort_order` filters. Responses remain arrays for compatibility and include `X-Total-Count`, `X-Page`, and `X-Page-Size` headers.

When running with `APP_ENV=development`, if the Redis/Celery broker is unavailable, upload and retry use a FastAPI in-process background task as a local fallback. Production has no in-process fallback and returns a service error if enqueueing fails. The Documents screen refreshes while files remain queued or processing.

The frontend also offers extracted-text JSON/CSV downloads and a browser print view that can be saved as PDF. CSV opens in Excel, but native `.xlsx` file generation is not implemented.

### Document Update Body

```json
{
  "title": "Project Contract",
  "original_filename": "contract.pdf",
  "category": "Contracts",
  "tags": ["legal", "2026"],
  "is_favorite": true,
  "folder_id": "folder-uuid"
}
```

### Bulk Update Body

```json
{
  "document_ids": ["document-uuid"],
  "folder_id": "folder-uuid",
  "category": "Contracts",
  "is_favorite": true
}
```

## Folders

- `POST /api/v1/documents/folders` - Create owned folder.
- `GET /api/v1/documents/folders` - List owned folders.

Folder body:

```json
{"name":"Research"}
```

## Search

- `POST /api/v1/search` - Perform authorized vector retrieval and PostgreSQL full-text hybrid retrieval. SQLite development uses vector similarity only. Mock embeddings are deterministic test fixtures, not semantic retrieval.

```json
{
  "query": "migration budget",
  "document_ids": ["document-uuid"],
  "top_k": 5
}
```

## AI Studio

- `POST /api/v1/ai/tools` - Generate a grounded summary, document comparison, quiz, flashcards, table extraction, or mind map. Requires a configured non-mock LLM and AI Studio permission on every selected document. The endpoint accepts one or two completed documents, limits source context to 60,000 characters, validates the returned structure, and only returns citations matching supplied document pages.

```json
{
  "tool": "summary",
  "document_ids": ["document-uuid"],
  "focus": "deadlines and action items"
}
```

The response contains `result`, validated page-level `citations`, and a `coverage` object. A partial coverage flag is returned when the context limit omits extracted pages. Mock mode returns `503` instead of displaying a deterministic quote as generated analysis.

## Conversations

- `POST /api/v1/conversations` - Create a private conversation, or include optional `workspace_id` to create a shared workspace conversation.
- `GET /api/v1/conversations` - List private and accessible workspace conversations; optional `search` matches titles and message text, with `page`/`page_size` pagination.
- `GET /api/v1/conversations/{conversation_id}` - Get history.
- `PATCH /api/v1/conversations/{conversation_id}` - Rename or pin conversation.
- `DELETE /api/v1/conversations/{conversation_id}` - Delete conversation and messages.
- `GET /api/v1/conversations/{conversation_id}/export` - Download conversation as text.
- `POST /api/v1/conversations/{conversation_id}/messages` - Ask a grounded RAG question.
- `POST /api/v1/conversations/{conversation_id}/stream` - Stream provider output as server-sent events and persist the completed answer and citations.

Question body:

```json
{
  "question": "What is the deployment date?",
  "document_ids": ["document-uuid"]
}
```

For a workspace conversation, selected document IDs must belong to that same workspace. Without an explicit selection, retrieval searches only that workspace. A private conversation may use the caller's private documents and other workspaces the caller can access.

## Health

- `GET /api/v1/health` - Liveness-independent application status and configured provider names (no credentials).
- `GET /api/v1/health/live` - Liveness probe.
- `GET /api/v1/health/db`, `/api/v1/health/redis`, `/api/v1/health/ready` - Dependency health and readiness probes.
- `GET /api/v1/usage` - Authenticated aggregate usage summary.
- `GET /api/v1/activity?limit=10` - Recent current-user audit activity (maximum 50).
- `GET /api/v1/notifications?unread_only=false&limit=30` - List current-user notifications.
- `PATCH /api/v1/notifications/{notification_id}` - Mark a current-user notification read/unread.
- `DELETE /api/v1/notifications/{notification_id}` - Delete a current-user notification.

## Error Code Flow

```mermaid
flowchart TD
    Start[Request Received] --> Auth[Valid Bearer Token?]
    Auth -->|No| E401[401 Unauthorized]
    Auth -->|Yes| AuthZ[Authorized for Resource?]
    AuthZ -->|No| E403[403 Forbidden / 404 Not Found]
    AuthZ -->|Yes| Validate[Input Valid?]
    Validate -->|No| E400[400 Bad Request]
    Validate -->|Yes| Process[Process Request]
    Process -->|Success| Success[200 OK]
    Process -->|Conflict| E409[409 Conflict]
    Process -->|Too Large| E413[413 Payload Too Large]
    Process -->|Rate Limit| E429[429 Too Many Requests]
    Process -->|Dep Unavailable| E503[503 Service Unavailable]
    Process -->|Provider Fail| E502[502 Bad Gateway]

    style Start fill:#e1f5fe
    style Success fill:#e8f5e9,stroke:#1b5e20
    style E401 fill:#ffebee,stroke:#b71c1c
    style E403 fill:#ffebee,stroke:#b71c1c
    style E400 fill:#fff3e0,stroke:#e65100
    style E409 fill:#fff3e0,stroke:#e65100
    style E413 fill:#fff3e0,stroke:#e65100
    style E429 fill:#fff3e0,stroke:#e65100
    style E503 fill:#fce4ec,stroke:#880e4f
    style E502 fill:#fce4ec,stroke:#880e4f
```

### Endpoint State Diagram

```mermaid
stateDiagram-v2
    [*] --> UNAUTHENTICATED
    UNAUTHENTICATED --> AUTHENTICATED: Login / Register
    AUTHENTICATED --> TOKEN_EXPIRED: Access token expires
    TOKEN_EXPIRED --> AUTHENTICATED: Refresh token
    AUTHENTICATED --> DOCUMENT_LIST: GET /documents
    DOCUMENT_LIST --> DOCUMENT_DETAIL: GET /documents/{id}
    DOCUMENT_DETAIL --> DOCUMENT_PREVIEW: GET /preview
    DOCUMENT_DETAIL --> DOCUMENT_DOWNLOAD: GET /download
    DOCUMENT_DETAIL --> DOCUMENT_TRASH: DELETE
    DOCUMENT_TRASH --> DOCUMENT_RESTORED: POST /restore
    DOCUMENT_TRASH --> DOCUMENT_PURGED: DELETE /purge
    AUTHENTICATED --> CONVERSATION_LIST: GET /conversations
    CONVERSATION_LIST --> CONVERSATION_ACTIVE: POST /messages
    CONVERSATION_ACTIVE --> CONVERSATION_ENDED: DELETE
    AUTHENTICATED --> ORG_MEMBER: GET /organizations
    ORG_MEMBER --> WORKSPACE_MEMBER: GET /workspaces/{id}
    TOKEN_EXPIRED --> [*]: Logout
    DOCUMENT_RESTORED --> DOCUMENT_LIST
    DOCUMENT_PURGED --> [*]
    CONVERSATION_ENDED --> CONVERSATION_LIST

    style [*] fill:#e8f5e9,stroke:#1b5e20
    style UNAUTHENTICATED fill:#fff3e0,stroke:#e65100
    style AUTHENTICATED fill:#e1f5fe,stroke:#01579b
```

## Common Errors

- `400`: invalid input or unsupported file format.
- `401`: missing or invalid bearer token.
- `403`: the caller is authenticated but lacks the role required for this action.
- `404`: resource missing or outside the authenticated user's accessible tenant scope.
- `409`: duplicate document or folder/resource conflict.
- `413`: upload exceeds configured size.
- `429`: rate limit exceeded.
- `503`: dependency unavailable or password reset email delivery not configured.
- `502`: external AI provider failure.
