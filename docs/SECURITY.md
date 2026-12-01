# Author: Amol Navgire
# Security Controls and Limits

## Security Architecture

```mermaid
flowchart TD
    subgraph Identity["Identity & Auth"]
        I1[Argon2 Password Hashing]
        I2[JWT Access Tokens]
        I3[Refresh Tokens: Hashed + Rotated]
        I4[Session Server-Side Checks]
    end

    subgraph Authorization["Authorization & Tenancy"]
        A1[Owner-Scoped Resources]
        A2[Workspace Membership + Roles]
        A3[Org Admin / WS Admin / Manager / Employee / Viewer]
        A4[Hashed, Expiring, Revocable Invitations]
    end

    subgraph Data Protection["Data Protection"]
        D1[UUID Storage Filenames]
        D2[Upload Type/Size/Signature Validation]
        D3[Office ZIP Bounds & Traversal Rejection]
        D4[SHA-256 Duplicate Detection per Owner]
    end

    subgraph AI Safety["AI Safety"]
        AI1[RAG Prompt: Document Text = Untrusted]
        AI2[Citations from Authorized Chunks Only]
        AI3[AI Studio Rechecks Ownership & Scope]
    end

    subgraph Infrastructure["Infrastructure"]
        INF1[CORS Allowlists + Security Headers]
        INF2[Rate Limiting: Redis + Local Fallback]
        INF3[Production Rejects Mock Providers]
        INF4[No Secrets in Error Responses]
    end

    Identity --> Authorization
    Authorization --> Data Protection
    Data Protection --> AI Safety
    AI Safety --> Infrastructure

    style Identity fill:#e1f5fe,stroke:#01579b
    style Authorization fill:#fff3e0,stroke:#e65100
    style Data Protection fill:#f3e5f5,stroke:#4a148c
    style AI Safety fill:#e8f5e9,stroke:#1b5e20
    style Infrastructure fill:#fce4ec,stroke:#880e4f
```

## Controls Implemented

- Passwords are hashed with Argon2.
- Access tokens use a configured JWT secret. Development uses a random process-local default; production requires an explicit stable secret of at least 32 characters.
- Refresh tokens are stored as SHA-256 hashes, rotated on use, and reuse revokes the user's active refresh tokens and sessions.
- Authenticated access tokens include a session identifier checked against active, unexpired session records.
- Password changes revoke every session and refresh token for that account.
- Private resource queries scope documents and conversations to their owner. Shared workspace resources require membership and role checks. Selected document context is rechecked before retrieval; workspace conversations cannot select documents from another workspace. Inaccessible IDs return 404.
- Uploads accept PDF/TXT/DOCX/XLSX/CSV/PPTX/Markdown/HTML filename suffixes, validate PDF signatures and Office package structure, use generated storage names, enforce configured byte/page/sheet/slide limits, and reject duplicate file hashes within the private/workspace collection.
- OOXML processing bounds package entry count, expanded member and total sizes, and compression ratio; relationship paths are validated and no archive member is extracted to disk. PDF pages are checked against a configured limit.
- Rate limits use Redis where available. Client-supplied forwarded IP headers are ignored unless trusted-proxy mode is enabled.
- CORS uses configured origins. API and nginx responses set security headers; HTTPS requests receive HSTS from the API middleware.
- Production settings reject mock AI providers and missing provider API keys.
- Provider output is not allowed to author citation document/page references; persisted citations are drawn from authorized retrieved chunks.
- Structured AI tools load pages through the authenticated permission scope, return only page references included in the provider request, enforce a bounded prompt context, deny roles without AI Studio access, and do not invoke the mock model as if it generated analysis.
- Invitation tokens are SHA-256 hashed at rest, expire, must match the authenticated user's email, and can be revoked. Removing an organization member revokes workspace memberships too. Account deletion transfers shared workspace data to an active organization admin and blocks removal of the last active org admin.
- Bulk ZIP downloads validate ownership for every selected document, prefix archive names with a short document ID, reject paths that escape the configured upload directory, and cap source files at 200 MB total.

## Important Limitations

- Access and refresh tokens are stored in browser local storage, not HttpOnly cookies.
- There is no email transport, password-reset delivery, email verification, MFA, account lockout, or HttpOnly cookie/CSRF session design. Password-reset requests return 503 until delivery is configured.
- Authentication rate limits are per client IP, not per account. Redis failure falls back to a process-local limiter, which is not shared across API replicas.
- Upload validation does not include antivirus scanning. PDFs and DOCX files are parsed but not sandboxed in a separate worker container.
- File storage is local-volume based, without encryption-at-rest or object-store lifecycle controls.
- Generated AI content can still be incorrect or incomplete; source links and coverage metadata support review but are not a formal groundedness guarantee. AI Studio quality has not been evaluated against live providers in this environment.
- TLS termination is external to the Compose nginx service. Configure a trusted reverse proxy and enable forwarded-header trust only behind it.
- Current logs avoid tokens, keys, passwords, and document text, but audit and operational retention policies are not configured.
- Workspace API/UI behavior is SQLite-tested but PostgreSQL has not been integration-tested. Workspace deletion and shared knowledge bases are absent. Per-user quotas and notification preferences are not implemented. Account deletion preserves shared records but an OS-level private file removal failure is logged for operator cleanup. The notification center is user-scoped.

### Threat Model Matrix

```mermaid
flowchart TD
    subgraph Threats["Threat Vectors"]
    T1[Credential Theft]
    T2[Unauthorized Access]
    T3[Data Exfiltration]
    T4[Prompt Injection]
    T5[Service Disruption]
    end

    subgraph Controls["Security Controls"]
    C1[Argon2 + JWT]
    C2[Owner/Workspace RBAC]
    C3[Upload Validation]
    C4[RAG Citation Validation]
    C5[Rate Limiting]
    end

    T1 --> C1
    T2 --> C2
    T3 --> C3
    T4 --> C4
    T5 --> C5

    style Threats fill:#ffebee,stroke:#b71c1c
    style Controls fill:#e8f5e9,stroke:#1b5e20
```

## Production Setup

Use a secret manager for `JWT_SECRET`, provider API keys, and PostgreSQL credentials. Set a production CORS allowlist. Use TLS at the external ingress, persistent backed-up database and document volumes, and a trusted ingress that overwrites forwarded headers before setting `TRUST_PROXY_HEADERS=true`. Run PostgreSQL 16/pgvector migrations and verify the worker/provider paths in an isolated environment before accepting user documents.
