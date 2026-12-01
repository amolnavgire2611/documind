# Author: Amol Navgire
# DocuMind AI Frontend

React 19 + TypeScript + Vite frontend for the DocuMind AI document intelligence application. The frontend is a single-page application that communicates exclusively with the FastAPI backend through `/api/v1` using Axios.

## Frontend Architecture

```mermaid
flowchart TD
    subgraph Client["Client Layer"]
        Browser[User Browser]
    end

    subgraph App["React Application"]
        Router[React Router]
        Shell[App.tsx Shell/Router]
        Pages[Lazy-Loaded Pages]
        UI[Shared UI Components]
    end

    subgraph API["API Layer"]
        Axios[Axios Client + Token Refresh]
        SSE[SSE Event Parser]
    end

    subgraph Backend["Backend (FastAPI)"]
        API[FastAPI /api/v1]
    end

    Browser --> Router
    Router --> Shell
    Shell --> Pages
    Pages --> UI
    Pages --> Axios
    UI --> Axios
    Axios --> API
    Axios --> SSE

    style Browser fill:#e1f5fe,stroke:#01579b
    style App fill:#fff3e0,stroke:#e65100
    style API fill:#f3e5f5,stroke:#4a148c
    style Backend fill:#e8f5e9,stroke:#1b5e20
```

## Pages

- **Authentication**: Login, registration
- **Dashboard**: Document statistics, usage, activity timeline
- **Documents**: Upload, library (list/grid), metadata, trash, preview, download
- **Search**: Semantic and hybrid search with filters
- **Chat**: Conversations, streaming RAG chat, citations
- **AI Studio**: Summaries, comparison, quiz, flashcards, table extraction, mind maps
- **Notifications**: Notification center, read/unread/delete
- **Settings**: Profile, password, sessions, organizations, workspaces, invitations
- **Help**: Documentation and support

## Tech Stack

- React 19
- TypeScript
- Vite
- React Router
- Axios
- Lucide icons
- Custom CSS design system

## Development

```bash
cd frontend
npm install
npm run dev
```

Frontend: `http://localhost:5173`

The Vite config proxies `/api` requests to `http://localhost:8000`.

## Production Build

```bash
cd frontend
npm run build
npm run lint
```

Serve `frontend/dist` through Nginx or a CDN. Configure `/api/` to proxy to FastAPI.

## Project Structure

```
frontend/
├── src/
│   ├── App.tsx           # Routed application screens and components
│   ├── api.ts            # Axios client and shared frontend types
│   └── custom.css        # Application design system
├── index.html
├── vite.config.ts        # Vite dev server + /api proxy to :8000
├── package.json
├── tsconfig.json
├── nginx.conf            # Production frontend server
└── Dockerfile
```

## Authentication Flow

```mermaid
sequenceDiagram
    participant User
    participant UI as React UI
    participant Axios as Axios Client
    participant API as FastAPI API

    User->>UI: Enter credentials
    UI->>Axios: POST /auth/login
    Axios->>API: Send login request
    API-->>Axios: Return access + refresh tokens
    Axios-->>UI: Store tokens in localStorage
    User->>UI: Access protected page
    UI->>Axios: Request with Bearer token
    Axios->>API: API call with Authorization header
    API-->>Axios: Return data (or 401 if expired)
    Axios->>API: POST /auth/refresh (on 401)
    API-->>Axios: New access token
    Axios-->>UI: Retry original request
```
