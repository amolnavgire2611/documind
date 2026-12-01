# Author: Amol Navgire
# DocuMind AI API Reference

## API Request Flow

```mermaid
flowchart LR
    Client[Client App] -->|1. Auth| Auth[POST /auth/login|register]
    Auth -->|2. Token| Store[Store Access Token]
    Store -->|3. Bearer Auth| API[FastAPI /api/v1]
    API -->|4. Validate| AuthZ[Auth + Tenant Authorization]
    AuthZ -->|5. Route| Svc[Domain Service]
    Svc -->|6. Data| DB[(PostgreSQL / SQLite)]
    Svc -->|7. Response| Client
```

## Base URL

`/api/v1`

## Authentication

All endpoints require bearer access tokens unless otherwise stated.

### Token Types

- **Access JWT**: Short-lived (15-30 min), sent in `Authorization: Bearer <token>` header
- **Refresh Token**: Long-lived (14 days), obtained at login, rotated on use, hashed in storage

### Obtaining Tokens

```http
POST /api/v1/auth/register
{
  "email": "user@example.com",
  "full_name": "Test User",
  "password": "long-password-123"
}
# Response: 201, user object

POST /api/v1/auth/login
{
  "email": "user@example.com",
  "password": "long-password-123"
}
# Response: 200, { access_token, refresh_token, token_type }
```

### Revoking Tokens

```http
POST /api/v1/auth/logout
# Body: { "refresh_token": "..." }
# Response: 204 No Content
```

### Current User

```http
GET /api/v1/auth/me
# Response: 200, user object
```

## Endpoints

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register new account |
| POST | `/api/v1/auth/login` | Issue access and refresh tokens |
| POST | `/api/v1/auth/refresh` | Rotate refresh token |
| POST | `/api/v1/auth/logout` | Revoke refresh token |
| GET | `/api/v1/auth/me` | Return current user |

### Organizations and Workspaces

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET/POST | `/api/v1/organizations` | List memberships or create an organization |
| GET/PATCH | `/api/v1/organizations/{organization_id}` | Read or rename an organization |
| GET/POST | `/api/v1/organizations/{organization_id}/workspaces` | List accessible or create workspaces |
| GET/POST | `/api/v1/organizations/{organization_id}/departments` | List or create departments |
| GET | `/api/v1/organizations/{organization_id}/members` | List organization members |
| PATCH/DELETE | `/api/v1/organizations/{organization_id}/members/{member_id}` | Change or remove an organization member |
| POST | `/api/v1/organizations/{organization_id}/invitations` | Create an expiring invitation token |
| DELETE | `/api/v1/organizations/{organization_id}/invitations/{invitation_id}` | Revoke an invitation token |
| POST | `/api/v1/organizations/invitations/accept` | Accept a one-time token as the invited email |
| GET/POST | `/api/v1/organizations/{organization_id}/workspaces/{workspace_id}/members` | List or add workspace members |
| PATCH/DELETE | `/api/v1/organizations/{organization_id}/workspaces/{workspace_id}/members/{member_id}` | Change or remove workspace members |

### Documents

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents` | Upload and process PDF/TXT/DOCX/XLSX/CSV/PPTX/Markdown/HTML |
| GET | `/api/v1/documents` | List non-trashed private and accessible workspace documents |
| GET | `/api/v1/documents/trash` | List private trash and workspace trash the user can manage |
| GET | `/api/v1/documents/dashboard/statistics` | Aggregate statistics |
| GET | `/api/v1/documents/{document_id}` | Get document metadata |
| PATCH | `/api/v1/documents/{document_id}` | Update document metadata |
| GET | `/api/v1/documents/{document_id}/status` | Get processing status |
| GET | `/api/v1/documents/{document_id}/text` | Get extracted page text |
| GET | `/api/v1/documents/{document_id}/preview` | Stream authorized PDF inline |
| GET | `/api/v1/documents/{document_id}/download` | Download authorized PDF |
| DELETE | `/api/v1/documents/{document_id}` | Move document to trash |
| POST | `/api/v1/documents/{document_id}/restore` | Restore trashed document |
| DELETE | `/api/v1/documents/{document_id}/purge` | Permanently delete document |
| POST | `/api/v1/documents/{document_id}/analysis` | Generate and persist summary analysis |
| GET | `/api/v1/documents/{document_id}/analysis` | Read persisted analyses |

### Folders

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/folders` | Create owned folder |
| GET | `/api/v1/documents/folders` | List owned folders |

### Search

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/search` | Perform authorized semantic search |

### Conversations

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/conversations` | Create private or workspace conversation |
| GET | `/api/v1/conversations` | List accessible conversations; search titles and message contents |
| GET | `/api/v1/conversations/{conversation_id}` | Get conversation history |
| PATCH | `/api/v1/conversations/{conversation_id}` | Rename or pin conversation |
| DELETE | `/api/v1/conversations/{conversation_id}` | Delete conversation and messages |
| GET | `/api/v1/conversations/{conversation_id}/export` | Download conversation as text |
| POST | `/api/v1/conversations/{conversation_id}/messages` | Ask a grounded RAG question |
| POST | `/api/v1/conversations/{conversation_id}/stream` | Stream a grounded answer and persist citations |

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/health` | Application health status |
| GET | `/api/v1/health/live` | Liveness probe |
| GET | `/api/v1/health/db` | Database probe |
| GET | `/api/v1/health/redis` | Redis probe |
| GET | `/api/v1/health/ready` | Readiness probe |

## Common Request Schemas

### SearchRequest

```json
{
  "query": "migration budget",
  "document_ids": ["doc-uuid"],
  "top_k": 5
}
```

### QuestionRequest

```json
{
  "question": "What is the deployment date?",
  "document_ids": ["doc-uuid"]
}
```

### ConversationRename

```json
{
  "title": "Renamed chat",
  "is_pinned": false
}
```

### DocumentUpdate

```json
{
  "title": "Project Contract",
  "category": "Contracts",
  "tags": ["legal", "2026"],
  "is_favorite": true,
  "folder_id": "folder-uuid"
}
```

### BulkDocumentAction

```json
{
  "document_ids": ["doc-uuid-1", "doc-uuid-2"]
}
```

### BulkDocumentUpdate

```json
{
  "document_ids": ["doc-uuid-1"],
  "folder_id": "folder-uuid",
  "category": "Contracts",
  "is_favorite": true
}
```

## Common Response Schemas

### DocumentOut

```json
{
  "id": "uuid",
  "original_filename": "contract.pdf",
  "mime_type": "application/pdf",
  "file_size": 1024,
  "status": "COMPLETED",
  "page_count": 2,
  "title": "Sample Contract",
  "folder_id": null,
  "tags": ["legal", "2026"],
  "category": "General",
  "is_favorite": false,
  "deleted_at": null,
  "last_accessed_at": "2024-01-15T10:30:00Z",
  "created_at": "2024-01-15T10:00:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

### SearchResult

```json
{
  "chunk_id": "uuid",
  "document_id": "uuid",
  "document_name": "contract.pdf",
  "page_numbers": [1, 3],
  "text": " relevant text excerpt ",
  "score": 0.87
}
```

### AnswerOut

```json
{
  "answer": "The deployment date was June 15, 2026.",
  "insufficient_evidence": false,
  "citations": [
    {
      "document_id": "uuid",
      "document_name": "contract.pdf",
      "page_numbers": [1, 2],
      "chunk_id": "uuid",
      "excerpt": "The deployment is scheduled for June 15..."
    }
  ]
}
```

### Citation

```json
{
  "document_id": "uuid",
  "document_name": "contract.pdf",
  "page_numbers": [1, 2],
  "chunk_id": "uuid",
  "excerpt": "The deployment is scheduled for June 15..."
}
```

### ConversationOut

```json
{
  "id": "uuid",
  "title": "Discussion about contracts",
  "is_pinned": false,
  "created_at": "2024-01-15T10:00:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

### MessageOut

```json
{
  "id": "uuid",
  "role": "user",
  "content": "What is the deployment date?",
  "metadata": {
    "citations": [...],
    "insufficient_evidence": false
  },
  "created_at": "2024-01-15T10:00:00Z"
}
```

### Error Response Lifecycle

```mermaid
flowchart TD
    Request[Incoming Request] --> Validate[Validate Request]
    Validate -->|Invalid| Error400[400 Bad Request]
    Validate -->|Valid| Authenticate[Authenticate User]
    Authenticate -->|No Token| Error401[401 Unauthorized]
    Authenticate -->|Valid Token| Authorize[Authorize Resource Access]
    Authorize -->|Denied| Error403[403 Forbidden]
    Authorize -->|Not Found| Error404[404 Not Found]
    Authorize -->|Allowed| Process[Process Request]
    Process -->|Conflict| Error409[409 Conflict]
    Process -->|Too Large| Error413[413 Payload Too Large]
    Process -->|Success| Success[200 OK]

    style Request fill:#e1f5fe
    style Success fill:#e8f5e9,stroke:#1b5e20
    style Error400 fill:#fff3e0,stroke:#e65100
    style Error401 fill:#ffebee,stroke:#b71c1c
    style Error403 fill:#ffebee,stroke:#b71c1c
    style Error404 fill:#ffebee,stroke:#b71c1c
    style Error409 fill:#fff3e0,stroke:#e65100
    style Error413 fill:#fff3e0,stroke:#e65100
```

## Error Responses

### 400 Bad Request

```json
{ "detail": "Specific error message" }
```

### 401 Unauthorized

```json
{ "detail": "Missing bearer token" }
```
or
```json
{ "detail": "Invalid or expired access token" }
```

### 403 Forbidden / 404 Not Found (cross-user)

```json
{ "detail": "Document not found" }
```
(No difference between not found and forbidden for security)

### 409 Conflict

```json
{ "detail": "A user with this email already exists" }
```

### 413 Payload Too Large

```json
{ "detail": "PDF exceeds the maximum upload size" }
```

### 502 Bad Gateway

```json
{ "detail": "External AI provider request failed" }
```

### 503 Service Unavailable

```json
{ "detail": "Dependency unavailable or password reset email delivery not configured" }
```
