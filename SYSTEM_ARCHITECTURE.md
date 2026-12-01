# Author: Amol Navgire
# System Architecture

The detailed, current system design is maintained in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The production Compose topology is documented in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

At runtime, the React client calls FastAPI under `/api/v1`. FastAPI validates the user's session and resource ownership before invoking services. PostgreSQL/pgvector stores documents, page text, chunks, conversation history, and usage records. Redis backs Celery ingestion and shared rate limiting. The Celery worker reads uploaded files from the shared document volume, extracts/chunks text, creates embeddings, and persists processing state. Retrieval scopes chunks by owner and uses vector search; PostgreSQL also uses full-text matches and reciprocal-rank fusion. The configured LLM provider streams answer text, while citation records are selected from the retrieved authorized evidence.

SQLite and deterministic mock providers are for local development. The app labels mock mode; mock vectors are not semantic and mock chat does not call a model. Production configuration rejects mock providers. Docker/PostgreSQL/Redis and real provider integration still require environment-level verification.

## Runtime Architecture Diagram

```mermaid
flowchart TD
    subgraph Client["Client Layer"]
        U[User Browser] --> F[React / Vite SPA]
    end

    subgraph Edge["Edge Layer"]
        F -->|HTTP / SSE| N[nginx]
        N -->|Proxy /api| A[FastAPI API]
    end

    subgraph API["API Layer"]
        A --> Auth[Authentication & Tenant Authorization]
        Auth --> Routes[Route Controllers]
        Routes --> Services[Domain Services]
    end

    subgraph Processing["Processing Layer"]
        Services --> Ingest[Ingestion Service]
        Services --> Retrieval[Authorized Hybrid Retrieval]
        Services --> Studio[AI Studio Tools]
        Services --> Conv[Conversation Service]
    end

    subgraph Data["Data Layer"]
        Ingest --> DB[(PostgreSQL 16 + pgvector<br/>SQLite for local dev)]
        Retrieval --> DB
        Studio --> DB
        Conv --> DB
        DB --> Cache[(Redis)]
        Cache --> Worker[Celery Worker]
        Worker --> DB
        Worker --> FS[(File Storage: UUID uploads)]
        Ingest --> FS
    end

    subgraph Providers["AI Providers"]
        Retrieval -->|Embeddings| EP[Embedding Provider<br/>mock / OpenAI-compatible]
        Studio -->|LLM| LP[LLM Provider<br/>mock / OpenAI-compatible]
    end

    style Client fill:#e1f5fe,stroke:#01579b,stroke-width:2px
    style Edge fill:#fff3e0,stroke:#e65100,stroke-width:2px
    style API fill:#f3e5f5,stroke:#4a148c,stroke-width:2px
    style Processing fill:#e8f5e9,stroke:#1b5e20,stroke-width:2px
    style Data fill:#fce4ec,stroke:#880e4f,stroke-width:2px
    style Providers fill:#f1f8e9,stroke:#33691e,stroke-width:2px
```

## Data Flow: Document Ingestion

```mermaid
flowchart LR
    Upload[Upload File] --> Validate[Validate Type, Size, Signature]
    Validate --> Hash[SHA-256 Duplicate Check]
    Hash --> Store[Store with UUID Name]
    Store --> Queue[Create Job Record]
    Queue --> Extract[Extract Pages / Sheets / Slides]
    Extract --> Chunk[Chunk & Normalize Text]
    Chunk --> Embed[Generate Embeddings]
    Embed --> Persist[Persist Vectors + Metadata]
    Persist --> Complete[Mark COMPLETED]
```

## Data Flow: Grounded Retrieval & Chat

```mermaid
flowchart LR
    Q[User Question] --> EmbedQ[Embed Query]
    EmbedQ --> Retrieve[Retrieve Authorized Chunks]
    Retrieve --> Fuse[Vector + Full-Text Rank Fusion]
    Fuse --> Context[Build Evidence Context]
    Context --> LLM[Call LLM Provider]
    LLM --> ValidateCite[Validate Citations against Chunks]
    ValidateCite --> Persist[Persist Answer + Citations]
    Persist --> Stream[Stream SSE Response to Client]
```

## Deployment Modes

| Aspect | Local Development | Production |
|---|---|---|
| Database | SQLite | PostgreSQL 16 + pgvector |
| Embeddings | Mock (deterministic, non-semantic) | OpenAI-compatible |
| LLM | Mock (quotes excerpts) | OpenAI-compatible |
| Job Queue | In-process fallback (Redis unavailable) | Redis + Celery worker |
| Providers | Mock allowed, disclosed in UI | Mock rejected, keys required |

## Environment-Level Verification Still Required

- Docker, PostgreSQL 16/pgvector, Redis, Celery worker
- Real embedding and LLM provider integration
- Nginx streaming proxy and production startup

#### Domain Class Diagram

```mermaid
classDiagram
    class User {
        +UUID id
        +String email
        +String passwordHash
        +String fullName
        +Boolean isActive
        +DateTime createdAt
    }
    class Document {
        +UUID id
        +UUID ownerId
        +UUID? workspaceId
        +String originalFilename
        +String storedFilename
        +String mimeType
        +Int fileSize
        +String sha256Hash
        +Enum status
        +Int pageCount
        +DateTime deletedAt?
    }
    class DocumentChunk {
        +UUID id
        +UUID documentId
        +UUID ownerId
        +Int chunkIndex
        +String text
        +Vector embedding
        +Int[] pageNumbers
    }
    class Conversation {
        +UUID id
        +UUID ownerId
        +UUID? workspaceId
        +String title
        +Boolean isPinned
    }
    class Message {
        +UUID id
        +UUID conversationId
        +Enum role
        +String content
        +JSON metadata
    }
    class Organization {
        +UUID id
        +String name
        +DateTime createdAt
    }
    class Workspace {
        +UUID id
        +UUID organizationId
        +UUID? departmentId
        +String name
    }
    class OrganizationMembership {
        +UUID id
        +UUID userId
        +UUID organizationId
        +Enum role
    }
    class WorkspaceMembership {
        +UUID id
        +UUID userId
        +UUID workspaceId
        +Enum role
    }

    User "1" -- "*" Document : owns
    User "1" -- "*" Conversation : owns
    User "1" -- "*" OrganizationMembership : member_of
    User "1" -- "*" WorkspaceMembership : member_of
    Document "1" -- "*" DocumentChunk : contains
    Conversation "1" -- "*" Message : contains
    Organization "1" -- "*" Workspace : contains
    Organization "1" -- "*" OrganizationMembership : has
    Workspace "1" -- "*" WorkspaceMembership : has
    Workspace "1" -- "*" Document : scoped_to
```

```mermaid
sequenceDiagram
    participant User
    participant Frontend as React Frontend
    participant API as FastAPI API
    participant DB as Database

    User->>Frontend: Register or Login credentials
    Frontend->>API: POST /auth/login or /auth/register
    API->>DB: Validate credentials (Argon2)
    DB-->>API: User record
    API->>API: Issue access JWT + refresh token
    API-->>Frontend: Return tokens
    Frontend->>Frontend: Store in localStorage
    User->>Frontend: Make authenticated request
    Frontend->>API: Request with Bearer token
    API->>API: Decode JWT, check session
    API-->>Frontend: Return protected resource
```
