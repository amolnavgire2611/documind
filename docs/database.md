# Author: Amol Navgire
# Database Documentation

See the main [Database Documentation](../DATABASE_DOCUMENTATION.md) for database modes, entities, indexes, migrations, pgvector dimensions, and backup guidance.

## Database Overview

```mermaid
erDiagram
    USER ||--o{ DOCUMENT : owns
    USER ||--o{ CONVERSATION : owns
    USER ||--o{ ORGANIZATION_MEMBERSHIP : member_of
    USER ||--o{ WORKSPACE_MEMBERSHIP : member_of
    ORGANIZATION ||--o{ WORKSPACE : contains
    WORKSPACE ||--o{ DOCUMENT : contains
    WORKSPACE ||--o{ CONVERSATION : contains
    DOCUMENT ||--o{ DOCUMENT_CHUNK : contains
    CONVERSATION ||--o{ MESSAGE : contains

    style USER fill:#e1f5fe
    style ORGANIZATION fill:#fff3e0
    style WORKSPACE fill:#f3e5f5
    style DOCUMENT fill:#e8f5e9
    style CONVERSATION fill:#fce4ec
```

### Query Execution Flow

```mermaid
flowchart TD
    Q[Query Request] --> Auth[Authenticate User]
    Auth --> Scope[Apply Owner / Workspace Scope]
    Scope --> Vector[Vector Similarity Search]
    Vector -->|PostgreSQL| FullText[Full-Text Search (pgplainto_tsquery)]
    Vector -->|SQLite| VectorOnly[Cosine Similarity (Python)]
    FullText --> Fuse[Reciprocal Rank Fusion (RRF)]
    VectorOnly --> Fuse
    Fuse --> Rank[Rank & Filter by Threshold]
    Rank --> Return[Return Authorized Chunks]
    Return --> Citations[Validate Citations against Authorized Chunks]

    style Q fill:#e1f5fe
    style Return fill:#e8f5e9,stroke:#1b5e20
    style Citations fill:#fce4ec,stroke:#880e4f
```

The current Alembic graph has one head: `0006_organizations_workspaces`. SQLite development uses Alembic for schema changes and has a data-preservation test; PostgreSQL 16/pgvector migration and tenant retrieval behavior still need runtime integration verification. Legacy documents and conversations keep a null workspace ID and remain private.
