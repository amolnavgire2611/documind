# Author: Amol Navgire
# Architecture

DocuMind AI uses a modular monolith. FastAPI routes handle HTTP, services/providers isolate PDF/AI behavior, SQLAlchemy models persist data, and Pydantic schemas validate contracts. React owns presentation and talks only through `/api/v1`.

## Architecture Overview

```mermaid
flowchart LR
    Client[React 19 + TypeScript SPA] -->|HTTP / SSE| API[FastAPI /api/v1]
    API --> Auth[JWT Auth & Tenant Authz]
    API --> Svc[Domain Services]
    Svc --> DB[(PostgreSQL / SQLite)]
    Svc --> FS[(File Storage)]
    Svc --> Providers[Embedding + LLM Providers]
    API --> Cache[(Redis)]
    Cache --> Worker[Celery Worker]
    Worker --> DB
```

### Component Interaction Diagram

```mermaid
flowchart TD
    Client[React SPA] -->|Axios| Gateway[Axios Client]
    Gateway -->|Bearer Auth| API[FastAPI Route]
    API -->|JWT Validate| Auth[Auth Dependency]
    Auth -->|Scope Check| Svc[Domain Service]
    Svc -->|Query| DB[(PostgreSQL / SQLite)]
    Svc -->|Embed| Providers[AI Providers]
    Svc -->|Store| FS[(File Storage)]
    API -->|Response| Gateway
    Gateway -->|Parsed Data| Client
```

### Component Diagram

```mermaid
componentDiagram
    component "React SPA" as UI
    component "Axios Client" as AX
    component "FastAPI Routes" as API
    component "Auth Dependency" as AUTH
    component "Domain Services" as SVC
    component "SQLAlchemy DB" as DB
    component "File Storage" as FS
    component "AI Providers" as PROV
    component "Redis" as REDIS
    component "Celery Worker" as WORKER

    UI --> AX : HTTP / SSE
    AX --> API : Bearer Token
    API --> AUTH : Validate JWT
    AUTH --> SVC : Authorized Context
    SVC --> DB : Read / Write
    SVC --> FS : Store / Retrieve
    SVC --> PROV : Embedding / LLM
    API --> REDIS : Rate Limit
    REDIS --> WORKER : Broker
    WORKER --> DB : Persist State
```

Document flow: upload → owned storage → PyMuPDF page extraction → normalized chunks → provider embeddings → pgvector persistence → authorized retrieval → bounded context → validated LLM JSON → persisted message/citations.
