# Author: Amol Navgire
# API

## API Endpoint Overview

```mermaid
flowchart LR
    subgraph Auth["Authentication"]
    A1[POST /auth/register]
    A2[POST /auth/login]
    A3[POST /auth/refresh]
    A4[POST /auth/logout]
    A5[GET /auth/me]
    end

    subgraph Org["Organizations & Workspaces"]
    O1[GET/POST /organizations]
    O2[GET/PATCH /organizations/{id}]
    O3[GET/POST /organizations/{id}/workspaces]
    O4[POST /organizations/{id}/invitations]
    O5[POST /organizations/invitations/accept]
    end

    subgraph Docs["Documents"]
    D1[POST /documents]
    D2[GET /documents]
    D3[GET /documents/{id}]
    D4[GET /documents/{id}/download]
    D5[DELETE /documents/{id}]
    end

    subgraph Search["Search"]
    S1[POST /search]
    end

    subgraph Chat["Conversations"]
    C1[POST/GET /conversations]
    C2[GET/PATCH/DELETE /conversations/{id}]
    C3[POST /conversations/{id}/messages]
    C4[POST /conversations/{id}/stream]
    end

    subgraph Health["Health"]
    H1[GET /health]
    end

    Auth --> Org
    Org --> Docs
    Docs --> Search
    Search --> Chat
    Chat --> Health
```

Interactive OpenAPI: `http://localhost:8000/api/docs`

Core endpoints:

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `GET/POST /api/v1/organizations`
- `GET/POST /api/v1/organizations/{organization_id}/workspaces`
- `POST /api/v1/organizations/{organization_id}/invitations`
- `POST /api/v1/organizations/invitations/accept`
- `POST/GET /api/v1/documents`
- `GET /api/v1/documents/{id}`
- `GET /api/v1/documents/{id}/download`
- `GET /api/v1/documents/{id}/text`
- `GET /api/v1/documents/{id}/status`
- `DELETE /api/v1/documents/{id}`
- `POST /api/v1/search`
- `POST/GET /api/v1/conversations`
- `GET/PATCH/DELETE /api/v1/conversations/{id}`
- `POST /api/v1/conversations/{id}/messages`
- `GET /api/v1/health`
- `POST /api/v1/conversations/{id}/stream`

### API Endpoint Lifecycle

```mermaid
flowchart LR
    Client[Client Request] -->|HTTP Method| Route[Route Matching]
    Route -->|Auth Check| Auth[Authentication Dependency]
    Auth -->|Scope Check| AuthZ[Authorization Dependency]
    AuthZ -->|Business Logic| Service[Domain Service]
    Service -->|DB Query| DB[(Database)]
    DB -->|Result| Service
    Service -->|Serialize| Response[Pydantic Response]
    Response -->|HTTP Response| Client
```

See [the complete API documentation](../API_DOCUMENTATION.md) for role requirements, invitation management, request bodies, and response behavior.
