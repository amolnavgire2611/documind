# Author: Amol Navgire
# Security

## Security Flow

```mermaid
flowchart LR
    User[User] -->|Login| Auth[Argon2 Verify + JWT Issue]
    Auth -->|Store| RT[(Refresh Token: SHA-256 Hashed)]
    Auth -->|Bearer Token| API[FastAPI /api/v1]
    API -->|Validate JWT + Session| AuthZ[Ownership & Tenant Authorization]
    AuthZ -->|Scope| Doc[Document / Conversation Access]
    Doc -->|Upload| Store[UUID Filename + Validation]
    Doc -->|Retrieve| RAG[RAG: Untrusted Text + Citations from Authorized Chunks]
    
    style Auth fill:#e1f5fe,stroke:#01579b
    style AuthZ fill:#fff3e0,stroke:#e65100
    style Store fill:#f3e5f5,stroke:#4a148c
    style RAG fill:#e8f5e9,stroke:#1b5e20
```

Passwords use Argon2. Access tokens are short-lived JWTs; refresh tokens are random, stored only as SHA-256 digests, and rotated/revocable. Private document and conversation queries include owner scope; shared resources require workspace membership and role permission. Upload names are generated UUIDs, files are validated, and stored content is never trusted as instructions.

The RAG prompt explicitly marks document text as untrusted and permits citations only from retrieved evidence. Invitations are hashed at rest, expiring, email-bound, and revocable. CORS is allowlist-based, API keys remain in environment variables, and error responses avoid stack traces. ### Encryption-at-Rest Flow

```mermaid
flowchart LR
    App[Application] -->|Plaintext| Encrypt[Encryption Layer]
    Encrypt -->|AES-256| KMS[Key Management Service]
    KMS -->|Data Key| Encrypt
    Encrypt -->|Ciphertext| Disk[(Persistent Volume)]
    Disk -->|Read Ciphertext| Decrypt[Decryption Layer]
    Decrypt -->|Data Key| KMS
    Decrypt -->|Plaintext| App
```

PostgreSQL tenant behavior and cookie/CSRF protections remain unverified or unimplemented.
